"""
Google API Authentication

Handles service account authentication for Google APIs.
"""

import logging
from pathlib import Path

from google.oauth2 import service_account
from googleapiclient.discovery import build, Resource
from google_auth_httplib2 import AuthorizedHttp
import httplib2

from src.config import settings

logger = logging.getLogger(__name__)

# Required OAuth scopes
SCOPES = [
    'https://www.googleapis.com/auth/spreadsheets.readonly',
    'https://www.googleapis.com/auth/documents.readonly',
    'https://www.googleapis.com/auth/drive.readonly'
]


def get_credentials() -> service_account.Credentials:
    """
    Load service account credentials from file.

    Returns:
        Google service account credentials

    Raises:
        FileNotFoundError: If service account file doesn't exist
        ValueError: If credentials are invalid
    """
    creds_path = Path(settings.GOOGLE_SERVICE_ACCOUNT_FILE)

    if not creds_path.exists():
        raise FileNotFoundError(
            f"Service account file not found: {creds_path}. "
            "Please download it from Google Cloud Console and place it in the project root."
        )

    try:
        credentials = service_account.Credentials.from_service_account_file(
            str(creds_path),
            scopes=SCOPES
        )
        logger.info(f"Loaded Google API credentials from {creds_path}")
        return credentials

    except Exception as e:
        logger.error(f"Failed to load credentials: {e}")
        raise ValueError(f"Invalid service account file: {e}")


def get_sheets_service() -> Resource:
    """
    Get Google Sheets API service with custom timeout.

    Returns:
        Google Sheets API service resource
    """
    credentials = get_credentials()

    # Create HTTP client with custom timeout and authorization
    http = httplib2.Http(timeout=settings.GOOGLE_API_TIMEOUT_SECONDS)
    authorized_http = AuthorizedHttp(credentials, http=http)

    service = build('sheets', 'v4', http=authorized_http)
    logger.debug(
        f"Created Google Sheets service (timeout: {settings.GOOGLE_API_TIMEOUT_SECONDS}s)"
    )
    return service


def get_docs_service() -> Resource:
    """
    Get Google Docs API service with custom timeout.

    Returns:
        Google Docs API service resource
    """
    credentials = get_credentials()

    # Create HTTP client with custom timeout and authorization
    http = httplib2.Http(timeout=settings.GOOGLE_API_TIMEOUT_SECONDS)
    authorized_http = AuthorizedHttp(credentials, http=http)

    service = build('docs', 'v1', http=authorized_http)
    logger.debug(
        f"Created Google Docs service (timeout: {settings.GOOGLE_API_TIMEOUT_SECONDS}s)"
    )
    return service


def get_drive_service() -> Resource:
    """
    Get Google Drive API service with custom timeout.

    Returns:
        Google Drive API service resource
    """
    credentials = get_credentials()

    # Create HTTP client with custom timeout and authorization
    http = httplib2.Http(timeout=settings.GOOGLE_API_TIMEOUT_SECONDS)
    authorized_http = AuthorizedHttp(credentials, http=http)

    service = build('drive', 'v3', http=authorized_http)
    logger.debug(
        f"Created Google Drive service (timeout: {settings.GOOGLE_API_TIMEOUT_SECONDS}s)"
    )
    return service
