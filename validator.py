import re
from typing import Any
from config import Config

_BARE_VERB_RE = re.compile(
    r"^(Fix|Handle|Resolve|Update|Change)\s*[.!?]?\s*$",
    re.IGNORECASE,
)

_BARE_VERB_PREFIX_RE = re.compile(
    r"^(Fix|Handle|Resolve|Update|Change)\s+(?:the\s+)?(?:issue|bug|problem|it|this|that)\s*[.!?]?\s*$",
    re.IGNORECASE,
)


def validate_bugs(bugs: list[dict]) -> tuple[list[dict], list[dict]]:
    flagged: list[dict] = []
    clean: list[dict] = []
    blocklist = [name.lower() for name in Config.CUSTOMER_NAME_BLOCKLIST]

    for bug in bugs:
        issue_key: str = bug.get("key", "")
        summary: str = (bug.get("fields") or {}).get("summary", "") or ""
        warnings: list[str] = []

        words = summary.split()

        if len(words) < 8:
            warnings.append(
                f"Summary is too short ({len(words)} words); aim for at least 8"
            )

        summary_lower = summary.lower()
        matched_names = [
            name for name in Config.CUSTOMER_NAME_BLOCKLIST
            if re.search(rf"\b{re.escape(name)}\b", summary_lower, re.IGNORECASE)
        ]
        if matched_names:
            warnings.append(
                f"Summary contains customer name(s): {', '.join(matched_names)}"
            )

        if _BARE_VERB_RE.match(summary) or _BARE_VERB_PREFIX_RE.match(summary):
            warnings.append(
                "Summary starts with a bare verb and lacks a descriptive subject"
            )

        if summary == summary.upper() and summary.strip():
            warnings.append("Summary is all uppercase")

        result = {"issue_key": issue_key, "summary": summary, "warnings": warnings}
        if warnings:
            flagged.append(result)
        else:
            clean.append(result)

    _print_report(flagged)
    return flagged, clean


def _print_report(flagged: list[dict]) -> None:
    if not flagged:
        print("All bugs passed validation checks.")
        return

    print(f"\n{'='*60}")
    print(f"BUG VALIDATION WARNINGS ({len(flagged)} issue(s) flagged)")
    print(f"{'='*60}")
    for item in flagged:
        print(f"\n  {item['issue_key']}: {item['summary']}")
        for warning in item["warnings"]:
            print(f"    [WARN]  {warning}")
    print(f"{'='*60}\n")


class Validator:
    def validate_issue(self, issue: dict) -> bool:
        pass

    def validate_release(self, issues: list[dict]) -> list[str]:
        pass

    def check_required_fields(self, issue: dict, required: list[str]) -> list[str]:
        pass
