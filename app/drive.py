import io
import time
from googleapiclient.http import MediaIoBaseDownload, MediaIoBaseUpload

# MIME type mappings for Google Workspace files
GOOGLE_MIME_TYPES = {
    'application/vnd.google-apps.document': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'application/vnd.google-apps.spreadsheet': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'application/vnd.google-apps.presentation': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
}

# Skip these Google types (cannot be exported)
SKIP_MIME_TYPES = [
    'application/vnd.google-apps.form',
    'application/vnd.google-apps.map',
    'application/vnd.google-apps.site',
    'application/vnd.google-apps.shortcut',
]


def get_file_metadata(service, file_id: str) -> dict:
    """
    Get metadata for a file or folder.

    Returns: {id, name, mimeType, parents}
    """
    return service.files().get(
        fileId=file_id,
        fields='id, name, mimeType, parents'
    ).execute()


def list_folder_contents(service, folder_id: str) -> list[dict]:
    """
    List all items in a folder.

    Returns: List of {id, name, mimeType} for all items
    """
    items = []
    page_token = None

    while True:
        response = service.files().list(
            q=f"'{folder_id}' in parents and trashed = false",
            fields='nextPageToken, files(id, name, mimeType)',
            pageToken=page_token,
            pageSize=100
        ).execute()

        items.extend(response.get('files', []))
        page_token = response.get('nextPageToken')

        if not page_token:
            break

    return items


def get_or_create_folder(service, folder_name: str, parent_id: str = 'root') -> str:
    """
    Get existing folder or create new one.

    Returns: Folder ID
    """
    # Check if folder exists
    query = f"name = '{folder_name}' and '{parent_id}' in parents and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    response = service.files().list(
        q=query,
        fields='files(id)',
        pageSize=1
    ).execute()

    files = response.get('files', [])
    if files:
        return files[0]['id']

    # Create folder
    file_metadata = {
        'name': folder_name,
        'mimeType': 'application/vnd.google-apps.folder',
        'parents': [parent_id]
    }
    folder = service.files().create(
        body=file_metadata,
        fields='id'
    ).execute()

    return folder['id']


def create_folder_path(service, path: str) -> str:
    """
    Create nested folder path.

    Input: Path like "/Folder A/Folder B/Folder C"
    Returns: ID of the deepest folder
    """
    # Remove leading/trailing slashes and split
    path = path.strip('/')
    if not path:
        return 'root'

    folders = path.split('/')
    parent_id = 'root'

    for folder_name in folders:
        if folder_name:
            parent_id = get_or_create_folder(service, folder_name, parent_id)

    return parent_id


def file_exists(service, file_name: str, parent_id: str) -> bool:
    """
    Check if file with same name exists in parent folder.
    """
    query = f"name = '{file_name}' and '{parent_id}' in parents and trashed = false"
    response = service.files().list(
        q=query,
        fields='files(id)',
        pageSize=1
    ).execute()

    return len(response.get('files', [])) > 0


def _retry_with_backoff(func, max_retries=3):
    """Execute function with exponential backoff on failure."""
    for attempt in range(max_retries):
        try:
            return func()
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            wait_time = (2 ** attempt)
            time.sleep(wait_time)


def copy_file(source_service, target_service, file_id: str, file_name: str, mime_type: str, target_parent_id: str) -> str:
    """
    Copy a single file from source to target.

    Returns: New file ID in target
    """
    # Skip unsupported Google types
    if mime_type in SKIP_MIME_TYPES:
        raise ValueError(f"Cannot copy {mime_type} files")

    # Handle Google Workspace files
    if mime_type in GOOGLE_MIME_TYPES:
        export_mime = GOOGLE_MIME_TYPES[mime_type]

        # Export from source
        def export_file():
            request = source_service.files().export_media(fileId=file_id, mimeType=export_mime)
            fh = io.BytesIO()
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while not done:
                _, done = downloader.next_chunk()
            fh.seek(0)
            return fh

        file_content = _retry_with_backoff(export_file)

        # Upload to target (will convert back to Google format)
        file_metadata = {
            'name': file_name,
            'parents': [target_parent_id]
        }
        media = MediaIoBaseUpload(file_content, mimetype=export_mime, resumable=True)

        def upload_file():
            return target_service.files().create(
                body=file_metadata,
                media_body=media,
                fields='id'
            ).execute()

        new_file = _retry_with_backoff(upload_file)
        return new_file['id']

    else:
        # Regular file - download and upload bytes
        def download_file():
            request = source_service.files().get_media(fileId=file_id)
            fh = io.BytesIO()
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while not done:
                _, done = downloader.next_chunk()
            fh.seek(0)
            return fh

        file_content = _retry_with_backoff(download_file)

        file_metadata = {
            'name': file_name,
            'parents': [target_parent_id]
        }
        media = MediaIoBaseUpload(file_content, mimetype=mime_type, resumable=True)

        def upload_file():
            return target_service.files().create(
                body=file_metadata,
                media_body=media,
                fields='id'
            ).execute()

        new_file = _retry_with_backoff(upload_file)
        return new_file['id']


def copy_folder_recursive(source_service, target_service, source_folder_id: str, target_parent_id: str, progress_callback=None) -> dict:
    """
    Recursively copy all contents of a folder.

    Returns: {total: int, success: int, failed: int, errors: list}
    """
    result = {'total': 0, 'success': 0, 'failed': 0, 'errors': []}

    # Get source folder name and create in target
    source_folder = get_file_metadata(source_service, source_folder_id)
    target_folder_id = get_or_create_folder(target_service, source_folder['name'], target_parent_id)

    # List all items in source folder
    items = list_folder_contents(source_service, source_folder_id)

    for item in items:
        result['total'] += 1

        if item['mimeType'] == 'application/vnd.google-apps.folder':
            # Recursive call for subfolders
            if progress_callback:
                progress_callback(item['name'], 'folder')

            sub_result = copy_folder_recursive(
                source_service, target_service,
                item['id'], target_folder_id,
                progress_callback
            )
            result['success'] += sub_result['success']
            result['failed'] += sub_result['failed']
            result['total'] += sub_result['total'] - 1  # Don't double count
            result['errors'].extend(sub_result['errors'])
        else:
            # Copy file
            try:
                if progress_callback:
                    progress_callback(item['name'], 'copying')

                copy_file(
                    source_service, target_service,
                    item['id'], item['name'], item['mimeType'],
                    target_folder_id
                )
                result['success'] += 1

                if progress_callback:
                    progress_callback(item['name'], 'done')

            except Exception as e:
                result['failed'] += 1
                result['errors'].append(f"{item['name']}: {str(e)}")

                if progress_callback:
                    progress_callback(item['name'], f'error: {str(e)}')

    return result


def move_file(source_service, target_service, file_id: str, file_name: str, mime_type: str, target_parent_id: str, same_domain: bool) -> str:
    """
    Move a single file from source to target.

    If same_domain: Use Drive API move (update parents)
    If different_domain: Copy then delete original

    Returns: New file ID in target
    """
    if same_domain:
        # Get current parents
        file = source_service.files().get(fileId=file_id, fields='parents').execute()
        previous_parents = ",".join(file.get('parents', []))

        # Move file by updating parents
        file = source_service.files().update(
            fileId=file_id,
            addParents=target_parent_id,
            removeParents=previous_parents,
            fields='id'
        ).execute()
        return file['id']
    else:
        # Copy to target
        new_file_id = copy_file(source_service, target_service, file_id, file_name, mime_type, target_parent_id)

        # Delete from source
        def delete_file():
            source_service.files().delete(fileId=file_id).execute()

        _retry_with_backoff(delete_file)

        return new_file_id


def move_folder_recursive(source_service, target_service, source_folder_id: str, target_parent_id: str, same_domain: bool, progress_callback=None) -> dict:
    """
    Recursively move all contents of a folder.

    Returns: {total: int, success: int, failed: int, errors: list}
    """
    result = {'total': 0, 'success': 0, 'failed': 0, 'errors': []}

    # Get source folder name and create in target
    source_folder = get_file_metadata(source_service, source_folder_id)
    target_folder_id = get_or_create_folder(target_service, source_folder['name'], target_parent_id)

    # List all items in source folder
    items = list_folder_contents(source_service, source_folder_id)

    for item in items:
        result['total'] += 1

        if item['mimeType'] == 'application/vnd.google-apps.folder':
            # Recursive call for subfolders
            if progress_callback:
                progress_callback(item['name'], 'folder')

            sub_result = move_folder_recursive(
                source_service, target_service,
                item['id'], target_folder_id,
                same_domain, progress_callback
            )
            result['success'] += sub_result['success']
            result['failed'] += sub_result['failed']
            result['total'] += sub_result['total'] - 1
            result['errors'].extend(sub_result['errors'])
        else:
            # Move file
            try:
                if progress_callback:
                    progress_callback(item['name'], 'moving')

                move_file(
                    source_service, target_service,
                    item['id'], item['name'], item['mimeType'],
                    target_folder_id, same_domain
                )
                result['success'] += 1

                if progress_callback:
                    progress_callback(item['name'], 'done')

            except Exception as e:
                result['failed'] += 1
                result['errors'].append(f"{item['name']}: {str(e)}")

                if progress_callback:
                    progress_callback(item['name'], f'error: {str(e)}')

    # Delete source folder after moving contents (if all successful)
    if result['failed'] == 0:
        try:
            def delete_folder():
                source_service.files().delete(fileId=source_folder_id).execute()

            _retry_with_backoff(delete_folder)
        except Exception:
            pass  # Folder might not be empty due to errors

    return result
