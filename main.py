import argparse
import sys

try:
    import pdf2image  # noqa: F401
    _PDF2IMAGE_AVAILABLE = True
except ImportError:
    _PDF2IMAGE_AVAILABLE = False

from config import Config
from jira_client import JiraClient
from adf_converter import adf_to_text
from screenshot_handler import get_image_attachments, download_screenshots, build_markdown_image_refs, get_pdf_attachments, download_pdfs
from validator import validate_bugs
from release_generator import generate_release_notes


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate Jira release notes using Claude AI")
    parser.add_argument("--sprint", required=True, help="Sprint name as it appears in Jira")
    parser.add_argument("--project", required=True, help="Jira project key (e.g. MYAPP)")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and validate but skip generation; print the prompt instead",
    )
    parser.add_argument(
        "--ai",
        action="store_true",
        help="Use Claude API to polish the release notes (requires ANTHROPIC_API_KEY)",
    )
    parser.add_argument(
        "--format",
        choices=["md", "docx"],
        default="md",
        dest="fmt",
        help="Output format: md (default) or docx",
    )
    return parser.parse_args()


def _get_field(issue: dict, field_id: str) -> object:
    return (issue.get("fields") or {}).get(field_id)


def main() -> None:
    args = parse_args()

    try:
        Config.validate()
    except EnvironmentError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        sys.exit(1)

    jira = JiraClient()

    # ── 1. Fetch issues ──────────────────────────────────────────────────────
    print(f'Fetching issues from sprint "{args.sprint}" in project {args.project}...')
    try:
        sprint_id = jira.find_sprint_id(args.sprint, args.project)
        if sprint_id is not None:
            print(f"  Found sprint ID {sprint_id} for {args.sprint!r} — using ID-based JQL")
            all_issues = jira.get_sprint_issues_by_id(sprint_id, args.project)
        else:
            print(f"  Sprint ID not found for {args.sprint!r} — falling back to name-based JQL")
            all_issues = jira.get_sprint_issues(args.sprint, args.project)
    except RuntimeError as exc:
        print(f"Failed to fetch sprint issues: {exc}", file=sys.stderr)
        sys.exit(1)

    stories, bugs = [], []
    for issue in all_issues:
        name = ((issue.get("fields") or {}).get("issuetype") or {}).get("name", "")
        print(f"  {issue.get('key')}: issuetype = {name!r}")
        name_lower = name.lower()
        if any(v in name_lower for v in ("story", "task", "feature")):
            stories.append(issue)
        elif any(v in name_lower for v in ("bug", "defect", "issue")):
            bugs.append(issue)
    print(f'[OK] Fetched {len(all_issues)} issues from sprint "{args.sprint}" ({len(stories)} stories, {len(bugs)} bugs)')

    # ── 2. Extract custom fields (informational echo) ────────────────────────
    for issue in all_issues:
        fields = issue.get("fields") or {}
        readme_raw = _get_field(issue, Config.CUSTOM_FIELD_README_NOTES)
        fields["_readme_notes_text"] = adf_to_text(readme_raw) if readme_raw else ""
        fields["_qa_certified"] = _get_field(issue, Config.CUSTOM_FIELD_QA_CERTIFIED)
        fields["_include_in_readme"] = _get_field(issue, Config.CUSTOM_FIELD_INCLUDE_IN_README)

    # ── 3. Validate bugs ─────────────────────────────────────────────────────
    flagged, _ = validate_bugs(bugs)
    flagged_keys = {item["issue_key"] for item in flagged}
    for bug in bugs:
        bug["_needs_review"] = bug.get("key") in flagged_keys
    if flagged:
        print(f"[WARN] {len(flagged)} bug(s) have validation warnings")
    else:
        print(f"[OK] All {len(bugs)} bugs passed validation")

    # ── 4. Download screenshots and PDFs ────────────────────────────────────
    total_screenshots = 0
    total_pdfs = 0
    for story in stories:
        issue_key: str = story.get("key", "")
        try:
            attachments = jira.get_issue_attachments(issue_key)
        except RuntimeError as exc:
            print(f"  Warning: could not fetch attachments for {issue_key}: {exc}")
            attachments = []

        img_count = len(get_image_attachments(attachments))
        pdf_count = len(get_pdf_attachments(attachments))
        print(f"  {issue_key}: {len(attachments)} attachment(s) found ({img_count} image(s), {pdf_count} PDF(s))")

        local_paths = download_screenshots(issue_key, attachments)
        story["_screenshot_paths"] = local_paths
        total_screenshots += len(local_paths)

        pdf_paths = download_pdfs(issue_key, attachments)
        story["_pdf_paths"] = pdf_paths
        total_pdfs += len(pdf_paths)

    if total_screenshots or total_pdfs:
        print(f"[OK] Downloaded {total_screenshots} screenshot(s) and {total_pdfs} PDF(s)")
    else:
        print("[OK] No attachments downloaded")

    # ── 5. Generate (or dry-run) ─────────────────────────────────────────────
    from release_generator import _build_prompt, _build_simple_markdown, _included_bugs
    included = _included_bugs(bugs)
    needs_review_count = sum(1 for b in included if b.get("_needs_review"))
    bug_summary = f"{len(included)} bug(s) included in release notes ({needs_review_count} need review)"

    if args.dry_run:
        print(f"\n  {bug_summary}")
        if args.ai:
            print("\n-- DRY RUN: prompt that would be sent to Claude --\n")
            print(_build_prompt(stories, bugs))
        else:
            print("\n-- DRY RUN: markdown that would be written (simple mode) --\n")
            print(_build_simple_markdown(stories, bugs))
        print("\n-- END DRY RUN --")
        return

    print(f"  {bug_summary}")
    if args.fmt == "docx":
        if not _PDF2IMAGE_AVAILABLE:
            print("  Note: pdf2image not installed — PDFs will appear as text links (run: pip install pdf2image pillow)")
        print("Generating release notes (docx mode)...")
    elif args.ai:
        print("Calling Claude API to polish release notes...")
    else:
        print("Generating release notes (simple mode — no API call)...")

    try:
        generate_release_notes(stories, bugs, args.sprint, ai_mode=args.ai, fmt=args.fmt)
    except Exception as exc:
        print(f"Failed to generate release notes: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
