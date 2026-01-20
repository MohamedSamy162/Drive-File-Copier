import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st

from app.config import get_config
from app.utils import extract_file_id, parse_emails, is_folder_url
from app.auth import get_drive_service
from app.drive import (
    get_file_metadata,
    create_folder_path,
    copy_file,
    copy_folder_recursive,
    move_file,
    move_folder_recursive
)

# Page config
st.set_page_config(
    page_title="Drive File Copier",
    page_icon="📁",
    layout="centered"
)


def init_session_state():
    """Initialize session state variables."""
    if 'logged_in' not in st.session_state:
        st.session_state.logged_in = False
    if 'processing' not in st.session_state:
        st.session_state.processing = False
    if 'progress' not in st.session_state:
        st.session_state.progress = []
    if 'results' not in st.session_state:
        st.session_state.results = {}


def login_screen():
    """Display login screen."""
    st.title("📁 Drive File Copier")
    st.markdown("---")

    config = get_config()

    with st.form("login_form"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login")

        if submitted:
            if email == config["APP_LOGIN_EMAIL"] and password == config["APP_LOGIN_PASSWORD"]:
                st.session_state.logged_in = True
                st.rerun()
            else:
                st.error("Invalid credentials")


def logout():
    """Handle logout."""
    st.session_state.logged_in = False
    st.session_state.processing = False
    st.session_state.progress = []
    st.session_state.results = {}
    st.rerun()


def validate_inputs(source_email, source_url, target_emails_text, use_default_path, custom_url):
    """Validate all inputs before processing."""
    errors = []

    if not source_email:
        errors.append("Source email is required")

    if not source_url:
        errors.append("Source file/folder URL is required")

    target_emails = parse_emails(target_emails_text)
    if not target_emails:
        errors.append("At least one valid target email is required")

    if not use_default_path and not custom_url:
        errors.append("Custom folder URL is required when not using default path")

    return errors, target_emails


def process_operation(source_email, source_url, target_emails, use_default_path, custom_url, action, progress_container):
    """Process the copy/move operation for all target emails."""
    config = get_config()
    results = {'total_users': len(target_emails), 'success': 0, 'failed': 0, 'details': []}

    # Get source file ID and metadata
    source_id = extract_file_id(source_url)
    is_folder = is_folder_url(source_url)

    try:
        source_service = get_drive_service(source_email)
        source_metadata = get_file_metadata(source_service, source_id)
    except Exception as e:
        st.error(f"Cannot access source: {str(e)}")
        return results

    for i, target_email in enumerate(target_emails):
        user_status = {'email': target_email, 'status': 'processing', 'message': ''}

        with progress_container:
            st.write(f"🔄 Processing {target_email}...")

        try:
            # Get target service
            target_service = get_drive_service(target_email)

            # Determine target folder ID
            if use_default_path:
                target_folder_id = create_folder_path(target_service, config["DEFAULT_TARGET_PATH"])
            else:
                target_folder_id = extract_file_id(custom_url)

            # Check if same domain
            source_domain = source_email.split('@')[1] if '@' in source_email else ''
            target_domain = target_email.split('@')[1] if '@' in target_email else ''
            same_domain = source_domain == target_domain

            # Progress callback for folder operations
            def progress_callback(file_name, status):
                with progress_container:
                    if status == 'done':
                        st.write(f"  ✅ {file_name}")
                    elif status == 'copying' or status == 'moving':
                        st.write(f"  📄 {file_name}...")
                    elif status == 'folder':
                        st.write(f"  📁 {file_name}/")
                    elif status.startswith('error'):
                        st.write(f"  ❌ {file_name} - {status}")

            # Perform operation
            if is_folder or source_metadata['mimeType'] == 'application/vnd.google-apps.folder':
                if action == 'copy':
                    result = copy_folder_recursive(
                        source_service, target_service,
                        source_id, target_folder_id,
                        progress_callback
                    )
                else:
                    result = move_folder_recursive(
                        source_service, target_service,
                        source_id, target_folder_id,
                        same_domain, progress_callback
                    )
                user_status['message'] = f"{result['success']} files {'copied' if action == 'copy' else 'moved'}"
                if result['failed'] > 0:
                    user_status['message'] += f", {result['failed']} failed"
            else:
                # Single file
                if action == 'copy':
                    copy_file(
                        source_service, target_service,
                        source_id, source_metadata['name'],
                        source_metadata['mimeType'], target_folder_id
                    )
                else:
                    move_file(
                        source_service, target_service,
                        source_id, source_metadata['name'],
                        source_metadata['mimeType'], target_folder_id,
                        same_domain
                    )
                user_status['message'] = f"File {'copied' if action == 'copy' else 'moved'} successfully"

            user_status['status'] = 'success'
            results['success'] += 1

            with progress_container:
                st.success(f"✅ {target_email} - {user_status['message']}")

        except Exception as e:
            user_status['status'] = 'failed'
            user_status['message'] = str(e)
            results['failed'] += 1

            with progress_container:
                st.error(f"❌ {target_email} - {str(e)}")

        results['details'].append(user_status)

    return results


def main_app():
    """Display main application interface."""
    config = get_config()

    # Header
    col1, col2 = st.columns([6, 1])
    with col1:
        st.title("📁 Drive File Copier")
    with col2:
        if st.button("Logout"):
            logout()

    st.markdown("---")

    # Source Section
    st.subheader("SOURCE")
    source_email = st.text_input("Owner Email", placeholder="owner@domain.com")
    source_url = st.text_input("File/Folder URL", placeholder="https://drive.google.com/drive/folders/...")

    st.markdown("---")

    # Target Section
    st.subheader("TARGET")

    use_default_path = st.radio(
        "Location",
        options=["default", "custom"],
        format_func=lambda x: f"Default path: {config['DEFAULT_TARGET_PATH']}" if x == "default" else "Custom folder URL",
        horizontal=True
    ) == "default"

    custom_url = ""
    if not use_default_path:
        custom_url = st.text_input("Custom Folder URL", placeholder="https://drive.google.com/drive/folders/...")

    target_emails_text = st.text_area(
        "Target Email(s)",
        placeholder="user1@domain.com\nuser2@domain.com",
        help="One email per line or comma-separated"
    )

    st.markdown("---")

    # Action Section
    action = st.radio("Action", options=["copy", "move"], format_func=str.capitalize, horizontal=True)

    # Start Button
    if st.button("🚀 Start", type="primary", use_container_width=True):
        errors, target_emails = validate_inputs(source_email, source_url, target_emails_text, use_default_path, custom_url)

        if errors:
            for error in errors:
                st.error(error)
        else:
            st.markdown("---")
            st.subheader("PROGRESS")

            progress_container = st.container()
            results = process_operation(
                source_email, source_url, target_emails,
                use_default_path, custom_url, action,
                progress_container
            )

            # Summary
            st.markdown("---")
            st.subheader("SUMMARY")
            col1, col2, col3 = st.columns(3)
            col1.metric("Total Users", results['total_users'])
            col2.metric("Success", results['success'])
            col3.metric("Failed", results['failed'])


def main():
    """Main entry point."""
    init_session_state()

    if st.session_state.logged_in:
        main_app()
    else:
        login_screen()


if __name__ == "__main__":
    main()
