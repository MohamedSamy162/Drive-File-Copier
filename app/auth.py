from google.oauth2 import service_account
from googleapiclient.discovery import build

from app.config import get_config

SCOPES = ['https://www.googleapis.com/auth/drive']


def get_drive_service(user_email: str):
    """
    Get authenticated Google Drive API service.

    Uses service account with domain-wide delegation to impersonate the given user.

    Args:
        user_email: Email of user to impersonate

    Returns:
        Authenticated Google Drive API service (v3)

    Raises:
        Exception if authentication fails
    """
    config = get_config()
    service_account_path = config["SERVICE_ACCOUNT_PATH"]

    credentials = service_account.Credentials.from_service_account_file(
        service_account_path,
        scopes=SCOPES
    )

    # Impersonate the user
    delegated_credentials = credentials.with_subject(user_email)

    service = build('drive', 'v3', credentials=delegated_credentials)

    return service
