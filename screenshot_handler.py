import anthropic
import requests
from pathlib import Path
from requests.auth import HTTPBasicAuth
from config import Config

_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}


def get_image_attachments(attachments: list[dict]) -> list[dict]:
    return [
        a for a in attachments
        if Path(a.get("filename", "")).suffix.lower() in _IMAGE_EXTENSIONS
    ]


def get_pdf_attachments(attachments: list[dict]) -> list[dict]:
    return [
        a for a in attachments
        if a.get("mimeType") == "application/pdf"
    ]


def download_screenshots(
    issue_key: str,
    attachments: list[dict],
    output_dir: str = "screenshots/",
) -> list[str]:
    print(f"  [DEBUG] {issue_key}: raw attachment list ({len(attachments)} total):")
    for a in attachments:
        print(f"    filename={a.get('filename')!r}  mimeType={a.get('mimeType')!r}")

    images = get_image_attachments(attachments)
    print(f"  [DEBUG] {issue_key}: {len(images)} image attachment(s) after filtering")
    if not images:
        return []

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    auth = HTTPBasicAuth(Config.JIRA_EMAIL, Config.JIRA_API_TOKEN)
    local_paths: list[str] = []

    for attachment in images:
        url: str = attachment.get("content", "")
        filename: str = attachment.get("filename", "")
        if not url or not filename:
            continue

        dest = out / f"{issue_key}_{filename}"
        response = requests.get(url, auth=auth, stream=True)
        if not response.ok:
            print(f"Warning: could not download {filename} for {issue_key} ({response.status_code})")
            continue

        with dest.open("wb") as fh:
            for chunk in response.iter_content(chunk_size=8192):
                fh.write(chunk)

        local_paths.append(str(dest))

    return local_paths


def download_pdfs(
    issue_key: str,
    attachments: list[dict],
    output_dir: str = "attachments/",
) -> list[str]:
    pdfs = get_pdf_attachments(attachments)
    if not pdfs:
        return []

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    auth = HTTPBasicAuth(Config.JIRA_EMAIL, Config.JIRA_API_TOKEN)
    local_paths: list[str] = []

    for attachment in pdfs:
        url: str = attachment.get("content", "")
        filename: str = attachment.get("filename", "")
        if not url or not filename:
            continue

        dest = out / f"{issue_key}_{filename}"
        response = requests.get(url, auth=auth, stream=True)
        if not response.ok:
            print(f"Warning: could not download {filename} for {issue_key} ({response.status_code})")
            continue

        with dest.open("wb") as fh:
            for chunk in response.iter_content(chunk_size=8192):
                fh.write(chunk)

        local_paths.append(str(dest))

    return local_paths


def build_markdown_image_refs(issue_key: str, local_paths: list[str]) -> list[str]:
    refs: list[str] = []
    for path in local_paths:
        filename = Path(path).name
        refs.append(f"![{issue_key} screenshot](./screenshots/{filename})")
    return refs


def build_markdown_pdf_refs(local_paths: list[str]) -> list[str]:
    refs: list[str] = []
    for path in local_paths:
        filename = Path(path).name
        refs.append(f"[{filename}](./attachments/{filename})")
    return refs


class ScreenshotHandler:
    def __init__(self) -> None:
        self.client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)

    def analyze_screenshot(self, image_path: str | Path) -> str:
        pass

    def extract_text_from_image(self, image_path: str | Path) -> str:
        pass

    def describe_ui_changes(self, image_path: str | Path) -> str:
        pass

    def _encode_image(self, image_path: str | Path) -> tuple[str, str]:
        pass
