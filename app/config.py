import os
from dotenv import load_dotenv

load_dotenv()


def get_config() -> dict:
    """Returns all config values as dictionary."""
    return {
        "APP_LOGIN_EMAIL": os.getenv("APP_LOGIN_EMAIL", ""),
        "APP_LOGIN_PASSWORD": os.getenv("APP_LOGIN_PASSWORD", ""),
        "SERVICE_ACCOUNT_PATH": os.getenv("SERVICE_ACCOUNT_PATH", "./credentials/service-account.json"),
        "DEFAULT_TARGET_PATH": os.getenv("DEFAULT_TARGET_PATH", "/Shared Resources"),
    }
