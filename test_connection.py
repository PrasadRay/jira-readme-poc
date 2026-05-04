"""
Quick connectivity check for Jira and Claude APIs.

Usage:
    1. Set SAMPLE_ISSUE_KEY below to any real issue key from your Jira (e.g. "MYAPP-123")
    2. python test_connection.py
"""

import json
import sys
from config import Config
from jira_client import JiraClient
import anthropic

# ── Configure this before running ────────────────────────────────────────────
SAMPLE_ISSUE_KEY = "SCRUM-1"   # <-- replace with a real issue key
# ─────────────────────────────────────────────────────────────────────────────

SEARCH_TERMS = {"readme", "certified", "include"}


def section(title: str) -> None:
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def check_config() -> None:
    section("1. Config")
    try:
        Config.validate()
    except EnvironmentError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
    print(f"  JIRA_BASE_URL              : {Config.JIRA_BASE_URL}")
    print(f"  JIRA_EMAIL                 : {Config.JIRA_EMAIL}")
    print(f"  JIRA_API_TOKEN             : {'*' * 8}{Config.JIRA_API_TOKEN[-4:] if Config.JIRA_API_TOKEN else ''}")
    print(f"  ANTHROPIC_API_KEY          : {'*' * 8}{Config.ANTHROPIC_API_KEY[-4:] if Config.ANTHROPIC_API_KEY else ''}")
    print(f"  CUSTOM_FIELD_README_NOTES  : {Config.CUSTOM_FIELD_README_NOTES}")
    print(f"  CUSTOM_FIELD_INCLUDE_IN_README: {Config.CUSTOM_FIELD_INCLUDE_IN_README}")
    print(f"  CUSTOM_FIELD_QA_CERTIFIED  : {Config.CUSTOM_FIELD_QA_CERTIFIED}")
    print("  [OK] All required config values present")


def check_jira_fields(jira: JiraClient) -> None:
    section("2. Jira fields matching 'readme', 'certified', 'include'")
    try:
        fields = jira.get_all_fields()
    except RuntimeError as exc:
        print(f"  FAIL: {exc}", file=sys.stderr)
        return

    matches = [
        f for f in fields
        if any(term in f.get("name", "").lower() for term in SEARCH_TERMS)
        or any(term in f.get("id", "").lower() for term in SEARCH_TERMS)
    ]

    if not matches:
        print("  No matching fields found. Check that your Jira instance has these custom fields.")
        return

    for field in matches:
        print(f"  id={field.get('id'):<30} name={field.get('name')}")

    print(f"\n  [OK] Found {len(matches)} matching field(s)")


def check_jira_issue(jira: JiraClient) -> None:
    section(f"3. Fetching issue {SAMPLE_ISSUE_KEY}")
    if SAMPLE_ISSUE_KEY == "MYAPP-123":
        print("  Skipped — SAMPLE_ISSUE_KEY is still the placeholder value.")
        print("  Edit the SAMPLE_ISSUE_KEY constant at the top of this file.")
        return

    try:
        issue = jira.get_issue(SAMPLE_ISSUE_KEY)
    except RuntimeError as exc:
        print(f"  FAIL: {exc}", file=sys.stderr)
        return

    fields = issue.get("fields") or {}
    custom_field_ids = [
        Config.CUSTOM_FIELD_README_NOTES,
        Config.CUSTOM_FIELD_INCLUDE_IN_README,
        Config.CUSTOM_FIELD_QA_CERTIFIED,
    ]

    print(f"  Summary : {fields.get('summary')}")
    print(f"  Type    : {(fields.get('issuetype') or {}).get('name')}")
    print(f"  Status  : {(fields.get('status') or {}).get('name')}")
    print("\n  Custom fields:")
    for fid in custom_field_ids:
        if not fid:
            continue
        value = fields.get(fid)
        print(f"    {fid}: {json.dumps(value, indent=6) if isinstance(value, (dict, list)) else value!r}")

    print("\n  All fields (raw):")
    print(json.dumps(fields, indent=4, default=str))
    print(f"\n  [OK] Issue fetched successfully")


def check_claude() -> None:
    section("4. Claude API reachability")
    try:
        client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=64,
            messages=[{"role": "user", "content": "Say hello in exactly one sentence."}],
        )
        reply = response.content[0].text.strip()
        print(f"  Response: {reply}")
        print(f"  Model   : {response.model}")
        print(f"  Tokens  : {response.usage.input_tokens} in / {response.usage.output_tokens} out")
        print("  [OK] Claude API reachable")
    except Exception as exc:
        print(f"  FAIL: {exc}", file=sys.stderr)


def check_sprints(jira: JiraClient) -> None:
    section(f"5. Sprints for project (from .env JIRA project key)")
    project_key = ""
    # Derive the project key from SAMPLE_ISSUE_KEY when it's been set
    if SAMPLE_ISSUE_KEY != "MYAPP-123" and "-" in SAMPLE_ISSUE_KEY:
        project_key = SAMPLE_ISSUE_KEY.split("-")[0]
    if not project_key:
        print("  Skipped — set SAMPLE_ISSUE_KEY to a real issue key to derive the project key.")
        return

    try:
        sprints = jira.get_sprints(project_key)
    except RuntimeError as exc:
        print(f"  FAIL: {exc}", file=sys.stderr)
        return

    if not sprints:
        print(f"  No sprints found for project {project_key!r}")
        return

    print(f"  {'ID':<8} {'State':<12} Name")
    print(f"  {'-'*8} {'-'*12} {'-'*30}")
    for sprint in sprints:
        print(f"  {sprint.get('id'):<8} {sprint.get('state', ''):<12} {sprint.get('name', '')}")

    print(f"\n  [OK] Found {len(sprints)} sprint(s) — use the Name column exactly in --sprint")


def check_sprint_issues(jira: JiraClient) -> None:
    sprint_name = "SCRUM Sprint 1"
    project_key = "SCRUM"
    section(f'6. All issues in sprint "{sprint_name}"')

    try:
        issues = jira.get_sprint_issues(sprint_name, project_key)
    except RuntimeError as exc:
        print(f"  FAIL: {exc}", file=sys.stderr)
        return

    if not issues:
        print(f"  No issues found — check that the sprint name is correct.")
        return

    print(f"  {'Key':<12} {'Type':<16} {'Status':<16} {'include_in_readme (raw)':<30} Summary")
    print(f"  {'-'*12} {'-'*16} {'-'*16} {'-'*30} {'-'*30}")
    for issue in issues:
        fields = issue.get("fields") or {}
        key = issue.get("key", "")
        issue_type = (fields.get("issuetype") or {}).get("name", "")
        status = (fields.get("status") or {}).get("name", "")
        summary = fields.get("summary", "")
        include_raw = json.dumps(fields.get(Config.CUSTOM_FIELD_INCLUDE_IN_README))
        print(f"  {key:<12} {issue_type:<16} {status:<16} {include_raw:<30} {summary}")

    print(f"\n  [OK] Found {len(issues)} issue(s)")

    print("\n  -- RAW JSON --")
    for issue in issues:
        print(json.dumps(issue, indent=2))


def main() -> None:
    check_config()

    jira = JiraClient()
    check_jira_fields(jira)
    check_jira_issue(jira)
    check_claude()
    check_sprints(jira)
    check_sprint_issues(jira)

    print(f"\n{'='*60}")
    print("  Connection check complete")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
