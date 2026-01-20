# Drive File Copier

A Streamlit web application to copy or move files and folders between Google Workspace Drives.

## Features

- Simple login authentication
- Copy or Move files/folders
- Support single or multiple target emails
- Default target path with option to customize
- Real-time progress display
- Support for all file types including Google Docs, Sheets, and Slides

## Prerequisites

1. Google Cloud Project with Drive API enabled
2. Service Account with Domain-Wide Delegation
3. Python 3.11+

## Setup

### 1. Create Service Account

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing one
3. Enable the Google Drive API
4. Go to "IAM & Admin" > "Service Accounts"
5. Create a new service account
6. Create a JSON key and download it
7. Save as `credentials/service-account.json`

### 2. Configure Domain-Wide Delegation

1. Go to your Google Workspace Admin Console
2. Navigate to Security > API Controls > Domain-wide Delegation
3. Add the service account client ID
4. Add scope: `https://www.googleapis.com/auth/drive`

### 3. Configure Environment

1. Copy `.env.example` to `.env`
2. Update the values:

```env
APP_LOGIN_EMAIL=your-admin@company.com
APP_LOGIN_PASSWORD=your-secure-password
SERVICE_ACCOUNT_PATH=./credentials/service-account.json
DEFAULT_TARGET_PATH=/Shared Resources
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

## Run Locally

```bash
streamlit run app/ui.py
```

The app will be available at `http://localhost:8501`

## Deploy with Docker

```bash
# Build
docker build -t drive-copier .

# Run
docker run -p 8501:8501 \
  -v $(pwd)/credentials:/app/credentials \
  -v $(pwd)/.env:/app/.env \
  drive-copier
```

## Usage

1. Login with configured credentials
2. Enter the source owner's email
3. Paste the Google Drive file/folder URL
4. Choose target location (default path or custom folder)
5. Enter target email(s) - one per line or comma-separated
6. Select action (Copy or Move)
7. Click Start

## Supported URL Formats

- `https://drive.google.com/drive/folders/ABC123`
- `https://drive.google.com/file/d/ABC123/view`
- `https://docs.google.com/document/d/ABC123/edit`
- `https://docs.google.com/spreadsheets/d/ABC123/edit`
- Direct file/folder ID: `ABC123`

## File Type Handling

| Type | Behavior |
|------|----------|
| Google Docs | Exported as .docx, uploaded, converted back |
| Google Sheets | Exported as .xlsx, uploaded, converted back |
| Google Slides | Exported as .pptx, uploaded, converted back |
| Regular files | Direct copy |
| Forms, Maps, Sites | Skipped (not supported) |

## Troubleshooting

### "Cannot access [email]"
- Verify domain-wide delegation is configured
- Check the service account has the Drive scope
- Ensure the email belongs to an authorized domain

### "File not found"
- Verify the URL is correct
- Check the source user has access to the file

### "Permission denied"
- The source user may not have sufficient permissions
- For Move operations, the user needs edit access
