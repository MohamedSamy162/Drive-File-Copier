import re


def extract_file_id(url_or_id: str) -> str:
    """
    Extract file/folder ID from Google Drive URL or direct ID.

    Handles these URL formats:
    - https://drive.google.com/drive/folders/ABC123
    - https://drive.google.com/file/d/ABC123/view
    - https://docs.google.com/document/d/ABC123/edit
    - https://docs.google.com/spreadsheets/d/ABC123/edit
    - ABC123 (direct ID)

    Returns: The file/folder ID
    """
    url_or_id = url_or_id.strip()

    # Pattern for folder URLs
    folder_pattern = r'drive\.google\.com/drive/folders/([a-zA-Z0-9_-]+)'
    match = re.search(folder_pattern, url_or_id)
    if match:
        return match.group(1)

    # Pattern for file URLs and Google Docs/Sheets/Slides
    file_pattern = r'/d/([a-zA-Z0-9_-]+)'
    match = re.search(file_pattern, url_or_id)
    if match:
        return match.group(1)

    # If no URL pattern matched, assume it's a direct ID
    return url_or_id


def parse_emails(text: str) -> list[str]:
    """
    Parse text containing emails (comma-separated or newline-separated).

    Example: "a@b.com, c@d.com\ne@f.com" -> ["a@b.com", "c@d.com", "e@f.com"]

    Returns: List of cleaned email addresses
    """
    # Split by comma or newline
    parts = re.split(r'[,\n]', text)

    # Clean and filter valid emails
    emails = []
    for part in parts:
        email = part.strip()
        if email and '@' in email:
            emails.append(email)

    return emails


def is_folder_url(url: str) -> bool:
    """
    Check if URL points to a folder.

    Returns: True if URL points to a folder, False otherwise
    """
    return 'drive.google.com/drive/folders/' in url
