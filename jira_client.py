import requests
from requests.auth import HTTPBasicAuth
from config import Config


class JiraClient:
    def __init__(self) -> None:
        self.base_url = Config.JIRA_BASE_URL.rstrip("/")
        self.auth = HTTPBasicAuth(Config.JIRA_EMAIL, Config.JIRA_API_TOKEN)
        self.headers = {"Accept": "application/json", "Content-Type": "application/json"}

    def _get(self, path: str, params: dict | None = None) -> dict | list:
        url = f"{self.base_url}{path}"
        response = requests.get(url, auth=self.auth, headers=self.headers, params=params)
        if not response.ok:
            raise RuntimeError(
                f"Jira API error {response.status_code} for {url}: {response.text}"
            )
        return response.json()

    def _issue_fields(self) -> str:
        return ",".join([
            "summary", "issuetype", "status", "description",
            "assignee", "attachment",
            Config.CUSTOM_FIELD_README_NOTES,
            Config.CUSTOM_FIELD_INCLUDE_IN_README,
            Config.CUSTOM_FIELD_QA_CERTIFIED,
        ])

    def _paginate(self, jql: str) -> list[dict]:
        issues: list[dict] = []
        start_at = 0
        max_results = 100
        while True:
            data = self._get(
                "/rest/api/3/search/jql",
                params={
                    "jql": jql,
                    "fields": self._issue_fields(),
                    "startAt": start_at,
                    "maxResults": max_results,
                },
            )
            issues.extend(data.get("issues", []))
            if start_at + max_results >= data.get("total", 0):
                break
            start_at += max_results
        return issues

    def get_sprint_issues(self, sprint_name: str, project_key: str) -> list[dict]:
        jql = (
            f'project = "{project_key}"'
            f' AND (sprint in openSprints() OR sprint = "{sprint_name}")'
            f' AND sprint = "{sprint_name}"'
            ' AND issuetype in (Story, Bug, Task)'
        )
        print(f"  JQL: {jql}")
        return self._paginate(jql)

    def get_sprint_issues_by_id(self, sprint_id: int, project_key: str) -> list[dict]:
        jql = (
            f'project = "{project_key}"'
            f' AND sprint = {sprint_id}'
            ' AND issuetype in (Story, Bug, Task)'
        )
        print(f"  JQL: {jql}")
        return self._paginate(jql)

    def find_sprint_id(self, sprint_name: str, project_key: str) -> int | None:
        sprints = self.get_sprints(project_key)
        for sprint in sprints:
            if sprint.get("name") == sprint_name:
                return sprint["id"]
        return None

    def get_issue_attachments(self, issue_key: str) -> list[dict]:
        data = self._get(
            f"/rest/api/3/issue/{issue_key}",
            params={"fields": "attachment"},
        )
        return data.get("fields", {}).get("attachment", [])

    def get_all_fields(self) -> list[dict]:
        return self._get("/rest/api/3/field")

    def get_issue(self, issue_key: str) -> dict:
        return self._get(f"/rest/api/3/issue/{issue_key}")

    def get_board_id(self, project_key: str) -> int:
        data = self._get(
            "/rest/agile/1.0/board",
            params={"projectKeyOrId": project_key},
        )
        values = data.get("values", [])
        if not values:
            raise RuntimeError(f"No Agile board found for project {project_key!r}")
        return values[0]["id"]

    def get_sprints(self, project_key: str) -> list[dict]:
        board_id = self.get_board_id(project_key)
        sprints: list[dict] = []
        start_at = 0
        max_results = 50
        while True:
            data = self._get(
                f"/rest/agile/1.0/board/{board_id}/sprint",
                params={"startAt": start_at, "maxResults": max_results},
            )
            sprints.extend(data.get("values", []))
            if data.get("isLast", True):
                break
            start_at += max_results
        return sprints

    def search_issues(self, jql: str) -> list[dict]:
        issues: list[dict] = []
        start_at = 0
        max_results = 100
        while True:
            data = self._get(
                "/rest/api/3/search/jql",
                params={"jql": jql, "startAt": start_at, "maxResults": max_results},
            )
            issues.extend(data.get("issues", []))
            if start_at + max_results >= data.get("total", 0):
                break
            start_at += max_results
        return issues

    def get_issues_in_release(self, project: str, version: str) -> list[dict]:
        jql = f'project = "{project}" AND fixVersion = "{version}"'
        data = self._get("/rest/api/3/search/jql", params={"jql": jql, "maxResults": 100})
        return data.get("issues", [])

    def update_issue_description(self, issue_key: str, adf_content: dict) -> None:
        url = f"{self.base_url}/rest/api/3/issue/{issue_key}"
        payload = {"fields": {"description": adf_content}}
        response = requests.put(url, auth=self.auth, headers=self.headers, json=payload)
        if not response.ok:
            raise RuntimeError(
                f"Failed to update {issue_key} ({response.status_code}): {response.text}"
            )
