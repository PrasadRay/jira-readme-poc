import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    JIRA_BASE_URL: str = os.getenv("JIRA_BASE_URL", "")
    JIRA_EMAIL: str = os.getenv("JIRA_EMAIL", "")
    JIRA_API_TOKEN: str = os.getenv("JIRA_API_TOKEN", "")
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    CUSTOM_FIELD_README_NOTES: str = os.getenv("CUSTOM_FIELD_README_NOTES", "")
    CUSTOM_FIELD_INCLUDE_IN_README: str = os.getenv("CUSTOM_FIELD_INCLUDE_IN_README", "")
    CUSTOM_FIELD_QA_CERTIFIED: str = os.getenv("CUSTOM_FIELD_QA_CERTIFIED", "")
    CUSTOMER_NAME_BLOCKLIST: list[str] = ["Acme", "GlobalCorp", "MegaCorp", "Initech"]

    @classmethod
    def validate(cls) -> None:
        required = [
            "JIRA_BASE_URL",
            "JIRA_EMAIL",
            "JIRA_API_TOKEN",
            "ANTHROPIC_API_KEY",
            "CUSTOM_FIELD_README_NOTES",
            "CUSTOM_FIELD_INCLUDE_IN_README",
            "CUSTOM_FIELD_QA_CERTIFIED",
        ]
        missing = [name for name in required if not getattr(cls, name)]
        if missing:
            raise EnvironmentError(f"Missing required config values: {', '.join(missing)}")
