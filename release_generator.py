import re
from datetime import date
import anthropic
from pathlib import Path
from config import Config
from jira_client import JiraClient
from adf_converter import adf_to_text, ADFConverter
from screenshot_handler import build_markdown_image_refs, build_markdown_pdf_refs
from validator import Validator

_SYSTEM_PROMPT = """\
You are a professional technical writer. Convert Jira sprint data into polished \
client-facing release notes.
Rules:
- Use plain business language, no jargon or ticket IDs
- Group under three sections: ## Highlights, ## Key Updates, ## Bug Fixes
- For each story use the provided readme_notes as the source of truth
- Only include bugs explicitly provided, do not invent any
- Do not mention customer names, internal team names, or sprint numbers
- Keep each item to 1-2 sentences max
- Return valid Markdown only"""


def generate_release_notes(
    stories: list[dict],
    bugs: list[dict],
    sprint_name: str,
    ai_mode: bool = False,
    fmt: str = "md",
) -> str:
    safe_name = re.sub(r"[^\w\-]", "_", sprint_name)

    if fmt == "docx":
        _build_docx(stories, bugs, sprint_name, safe_name)
        return ""

    if ai_mode:
        markdown = _call_claude(_build_prompt(stories, bugs))
        mode_label = "AI-polished"
    else:
        markdown = _build_simple_markdown(stories, bugs)
        mode_label = "simple"

    output_path = Path(f"release_notes_{safe_name}.md")
    output_path.write_text(markdown, encoding="utf-8")
    print(f"[OK] Release notes saved to {output_path} ({mode_label} mode)")

    return markdown


def _get_field(issue: dict, field_id: str) -> object:
    return (issue.get("fields") or {}).get(field_id)


def _extract_story_parts(story: dict) -> tuple[str, str, str, str, list[str], list[str]]:
    fields = story.get("fields") or {}
    issue_key: str = story.get("key", "")
    summary: str = fields.get("summary", "")

    readme_raw = _get_field(story, Config.CUSTOM_FIELD_README_NOTES)
    readme_notes = adf_to_text(readme_raw).strip() if readme_raw else ""
    content = readme_notes or summary

    qa_raw = _get_field(story, Config.CUSTOM_FIELD_QA_CERTIFIED)
    if isinstance(qa_raw, list):
        qa_certified = qa_raw[0].get("value", "No") if qa_raw else "No"
    elif isinstance(qa_raw, dict):
        qa_certified = qa_raw.get("value", "No")
    elif isinstance(qa_raw, bool):
        qa_certified = "Yes" if qa_raw else "No"
    elif qa_raw:
        qa_certified = str(qa_raw)
    else:
        qa_certified = "No"

    local_paths: list[str] = story.get("_screenshot_paths", [])
    image_refs = build_markdown_image_refs(issue_key, local_paths)

    pdf_paths: list[str] = story.get("_pdf_paths", [])
    pdf_refs = build_markdown_pdf_refs(pdf_paths)

    return issue_key, summary, content, qa_certified, image_refs, pdf_refs


def _is_included_in_readme(bug: dict) -> bool:
    raw = _get_field(bug, Config.CUSTOM_FIELD_INCLUDE_IN_README)
    if isinstance(raw, list):
        return bool(raw) and raw[0].get("value", "").lower() == "yes"
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        return raw.lower() == "yes"
    return False


def _included_bugs(bugs: list[dict]) -> list[dict]:
    return [b for b in bugs if _is_included_in_readme(b)]


def _bug_line(bug: dict) -> str:
    summary = (bug.get("fields") or {}).get("summary", "")
    tag = " [NEEDS REVIEW]" if bug.get("_needs_review") else ""
    return f"- {summary}{tag}"


# ── Simple mode ───────────────────────────────────────────────────────────────

def _build_simple_markdown(stories: list[dict], bugs: list[dict]) -> str:
    lines: list[str] = []

    lines.append("## Highlights\n")
    for story in stories:
        issue_key, summary, content, qa_certified, image_refs, pdf_refs = _extract_story_parts(story)
        lines.append(f"### {summary}\n")
        if content and content != summary:
            lines.append(f"{content}\n")
        lines.append(f"*QA Certified: {qa_certified}*\n")
        for ref in image_refs:
            lines.append(ref)
        if image_refs:
            lines.append("")
        if pdf_refs:
            lines.append("\n**Attachments**")
            for ref in pdf_refs:
                lines.append(f"- {ref}")
            lines.append("")

    lines.append("\n## Key Updates\n")
    lines.append("_See Highlights above for full details on each item._\n")

    lines.append("\n## Bug Fixes\n")
    included = _included_bugs(bugs)
    if included:
        for bug in included:
            lines.append(_bug_line(bug))
    else:
        lines.append("_No bug fixes in this release._")

    return "\n".join(lines)


# ── AI mode ───────────────────────────────────────────────────────────────────

def _build_prompt(stories: list[dict], bugs: list[dict]) -> str:
    sections: list[str] = []

    sections.append("## STORIES")
    for story in stories:
        issue_key, summary, content, qa_certified, image_refs, pdf_refs = _extract_story_parts(story)
        block = [f"### {issue_key}: {summary}"]
        block.append(f"Content: {content}")
        block.append(f"QA Certified: {qa_certified}")
        if image_refs:
            block.append("Screenshots:\n" + "\n".join(image_refs))
        if pdf_refs:
            block.append("Attachments:\n" + "\n".join(f"- {r}" for r in pdf_refs))
        sections.append("\n".join(block))

    sections.append("## BUGS TO INCLUDE")
    included = _included_bugs(bugs)
    if included:
        for bug in included:
            issue_key = bug.get("key", "")
            line = f"- {issue_key}: " + _bug_line(bug).lstrip("- ")
            sections.append(line)
    else:
        sections.append("(none)")

    return "\n\n".join(sections)


def _docx_embed_image(doc: object, image_path: str, caption: str) -> None:
    from docx.shared import Inches, Pt, RGBColor
    try:
        doc.add_picture(image_path, width=Inches(5))
        cap = doc.add_paragraph(caption)
        cap.runs[0].font.size = Pt(9)
        cap.runs[0].font.color.rgb = RGBColor(0x66, 0x66, 0x66)
        cap.runs[0].italic = True
    except Exception as exc:
        doc.add_paragraph(f"[Image could not be embedded: {Path(image_path).name} — {exc}]")


def _docx_embed_pdf_preview(doc: object, pdf_path: str) -> None:
    filename = Path(pdf_path).name
    try:
        from pdf2image import convert_from_path
        import tempfile
        pages = convert_from_path(
            pdf_path,
            first_page=1,
            last_page=1,
            dpi=150,
            poppler_path=r"C:\poppler\Library\bin",
        )
        if pages:
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                tmp_path = tmp.name
            pages[0].save(tmp_path, "PNG")
            _docx_embed_image(doc, tmp_path, f"Attachment: {filename} (page 1 preview)")
            Path(tmp_path).unlink(missing_ok=True)
        else:
            doc.add_paragraph(f"[PDF preview unavailable: {filename}]")
    except ImportError:
        para = doc.add_paragraph(style="List Bullet")
        para.add_run(filename)
        note = para.add_run("  (install pdf2image for inline preview)")
        note.font.color.rgb = __import__("docx.shared", fromlist=["RGBColor"]).RGBColor(0x88, 0x88, 0x88)
        note.italic = True
    except Exception as exc:
        doc.add_paragraph(f"[PDF preview failed: {filename} — {exc}]")


def _build_docx(
    stories: list[dict],
    bugs: list[dict],
    sprint_name: str,
    safe_name: str,
) -> None:
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()

    # ── Title ─────────────────────────────────────────────────────────────────
    title_para = doc.add_heading(f"Release Notes - {sprint_name}", level=1)
    title_para.alignment = WD_ALIGN_PARAGRAPH.LEFT

    date_para = doc.add_paragraph(f"Generated: {date.today().strftime('%B %d, %Y')}")
    date_run = date_para.runs[0]
    date_run.font.size = Pt(9)
    date_run.font.color.rgb = RGBColor(0x88, 0x88, 0x88)

    # ── Highlights ────────────────────────────────────────────────────────────
    doc.add_heading("Highlights", level=2)

    for story in stories:
        _, summary, content, qa_certified, _, _ = _extract_story_parts(story)
        image_paths: list[str] = story.get("_screenshot_paths", [])
        pdf_paths: list[str] = story.get("_pdf_paths", [])

        doc.add_heading(summary, level=3)

        if content and content != summary:
            for line in content.splitlines():
                line = line.strip()
                if line:
                    doc.add_paragraph(line)

        qa_para = doc.add_paragraph()
        qa_run = qa_para.add_run(f"QA Certified: {qa_certified}")
        qa_run.italic = True

        for img_path in image_paths:
            _docx_embed_image(doc, img_path, f"Figure: {Path(img_path).name}")

        for pdf_path in pdf_paths:
            _docx_embed_pdf_preview(doc, pdf_path)

    # ── Key Updates ───────────────────────────────────────────────────────────
    doc.add_heading("Key Updates", level=2)
    doc.add_paragraph("See Highlights above for full details on each item.")

    # ── Bug Fixes ─────────────────────────────────────────────────────────────
    doc.add_heading("Bug Fixes", level=2)

    included = _included_bugs(bugs)
    if included:
        for bug in included:
            summary_text = (bug.get("fields") or {}).get("summary", "")
            needs_review = bug.get("_needs_review", False)

            para = doc.add_paragraph(style="List Bullet")
            para.add_run(summary_text)
            if needs_review:
                para.add_run(" ")
                tag_run = para.add_run("[NEEDS REVIEW]")
                tag_run.bold = True
                tag_run.font.color.rgb = RGBColor(0xCC, 0x00, 0x00)
    else:
        doc.add_paragraph("No bug fixes in this release.")

    output_path = Path(f"release_notes_{safe_name}.docx")
    doc.save(str(output_path))
    print(f"[OK] Release notes saved to {output_path} (docx mode)")


def _call_claude(prompt: str) -> str:
    client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=4096,
        system=_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


class ReleaseGenerator:
    def __init__(self) -> None:
        self.claude = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)
        self.jira = JiraClient()
        self.adf = ADFConverter()
        self.validator = Validator()

    def generate_release_notes(self, project: str, version: str) -> str:
        pass

    def generate_issue_description(self, issue: dict) -> str:
        pass

    def summarize_with_claude(self, prompt: str) -> str:
        pass

    def write_release_notes_to_jira(self, project: str, version: str, content: dict) -> None:
        pass
