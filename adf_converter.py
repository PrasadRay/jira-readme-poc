import re
from typing import Any

_FOOTNOTE_RE = re.compile(r'\[\d+(?:,\s*\d+)*\]')


def adf_to_text(adf_content: Any) -> str:
    if adf_content is None:
        return ""
    if isinstance(adf_content, str):
        return _FOOTNOTE_RE.sub("", adf_content).strip()
    if not isinstance(adf_content, dict):
        return ""
    return _FOOTNOTE_RE.sub("", _render_node(adf_content)).strip()


def _render_node(node: dict, list_type: str | None = None, index: int = 1) -> str:
    node_type = node.get("type", "")
    children = node.get("content", [])

    if node_type == "text":
        return node.get("text", "")

    if node_type == "hardBreak":
        return "\n"

    if node_type == "mention":
        name = node.get("attrs", {}).get("text") or node.get("attrs", {}).get("id", "")
        return f"@{name.lstrip('@')}"

    if node_type in ("inlineCard", "blockCard"):
        url = node.get("attrs", {}).get("url", "")
        prefix = "\n" if node_type == "blockCard" else ""
        return f"{prefix}{url}"

    if node_type == "paragraph":
        inner = _render_children(children)
        return f"{inner}\n"

    if node_type == "heading":
        inner = _render_children(children)
        return f"{inner}\n"

    if node_type == "codeBlock":
        inner = _render_children(children)
        return f"```\n{inner}\n```\n"

    if node_type == "bulletList":
        return _render_list(children, list_type="bullet")

    if node_type == "orderedList":
        return _render_list(children, list_type="ordered")

    if node_type == "listItem":
        inner = _render_children(children).strip()
        if list_type == "ordered":
            return f"{index}. {inner}\n"
        return f"• {inner}\n"

    # doc or any unknown container — just render children
    return _render_children(children)


def _render_children(children: list) -> str:
    return "".join(_render_node(child) for child in children)


def _render_list(items: list, list_type: str) -> str:
    parts = []
    for i, item in enumerate(items, start=1):
        parts.append(_render_node(item, list_type=list_type, index=i))
    return "".join(parts)


class ADFConverter:
    """Converts content to Atlassian Document Format (ADF)."""

    def text_to_adf(self, text: str) -> dict:
        pass

    def markdown_to_adf(self, markdown: str) -> dict:
        pass

    def build_adf_document(self, nodes: list[dict]) -> dict:
        pass

    def build_paragraph(self, text: str) -> dict:
        pass

    def build_heading(self, text: str, level: int = 2) -> dict:
        pass

    def build_bullet_list(self, items: list[str]) -> dict:
        pass
