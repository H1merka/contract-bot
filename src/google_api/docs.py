"""
Google Docs API Integration

Async wrapper for extracting text from Google Docs.
"""

import asyncio
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from typing import Optional

from src.google_api.auth import get_docs_service

logger = logging.getLogger(__name__)

# Thread pool for running sync Google API calls asynchronously
_executor = ThreadPoolExecutor(max_workers=4)


def extract_doc_id(url: str) -> Optional[str]:
    """
    Extract Google Doc ID from URL.

    Supports formats:
    - https://docs.google.com/document/d/DOCUMENT_ID/edit
    - https://docs.google.com/document/d/DOCUMENT_ID
    - https://drive.google.com/file/d/DOCUMENT_ID/view
    - Direct ID

    Args:
        url: Google Docs URL

    Returns:
        Document ID or None if extraction failed
    """
    if not url or url.strip() == "":
        return None

    # Patterns to extract document ID
    patterns = [
        r'/document/d/([a-zA-Z0-9_-]+)',
        r'/file/d/([a-zA-Z0-9_-]+)',
        r'id=([a-zA-Z0-9_-]+)',
    ]

    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            doc_id = match.group(1)
            logger.debug(f"Extracted document ID: {doc_id}")
            return doc_id

    # If no pattern matches, assume it's already an ID
    if re.match(r'^[a-zA-Z0-9_-]+$', url):
        logger.debug(f"Input appears to be document ID: {url}")
        return url

    logger.warning(f"Could not extract document ID from: {url}")
    return None


def extract_text_from_document(document: dict) -> str:
    """
    Extract plain text from Google Docs API response.

    Args:
        document: Document resource from Google Docs API

    Returns:
        Extracted plain text
    """
    text_parts = []

    # Navigate document structure
    content = document.get('body', {}).get('content', [])

    for element in content:
        # Handle paragraphs
        if 'paragraph' in element:
            paragraph = element['paragraph']
            for elem in paragraph.get('elements', []):
                if 'textRun' in elem:
                    text = elem['textRun'].get('content', '')
                    text_parts.append(text)

        # Handle tables
        elif 'table' in element:
            table = element['table']
            for row in table.get('tableRows', []):
                for cell in row.get('tableCells', []):
                    for cell_element in cell.get('content', []):
                        if 'paragraph' in cell_element:
                            paragraph = cell_element['paragraph']
                            for elem in paragraph.get('elements', []):
                                if 'textRun' in elem:
                                    text = elem['textRun'].get('content', '')
                                    text_parts.append(text)

    # Join all text parts
    full_text = ''.join(text_parts)

    # Clean up excessive whitespace while preserving structure
    full_text = re.sub(r'\n{3,}', '\n\n', full_text)

    return full_text.strip()


async def extract_document_text(doc_url: str) -> Optional[str]:
    """
    Extract plain text from Google Doc by URL.

    Args:
        doc_url: Google Docs URL or document ID

    Returns:
        Extracted text or None if extraction failed
    """
    # Extract document ID from URL
    doc_id = extract_doc_id(doc_url)
    if not doc_id:
        logger.error(f"Invalid document URL: {doc_url}")
        return None

    loop = asyncio.get_event_loop()

    def _fetch():
        """Synchronous fetch function to run in executor."""
        service = get_docs_service()
        document = service.documents().get(documentId=doc_id).execute()
        return extract_text_from_document(document)

    try:
        text = await loop.run_in_executor(_executor, _fetch)
        logger.info(f"Extracted {len(text)} characters from document {doc_id}")
        return text

    except Exception as e:
        logger.error(f"Failed to extract text from {doc_url}: {e}")
        return None


async def get_document_metadata(doc_url: str) -> Optional[dict]:
    """
    Get document metadata (title, creation date, etc.).

    Args:
        doc_url: Google Docs URL or document ID

    Returns:
        Dictionary with metadata or None if failed
    """
    doc_id = extract_doc_id(doc_url)
    if not doc_id:
        return None

    loop = asyncio.get_event_loop()

    def _fetch():
        """Synchronous fetch function to run in executor."""
        service = get_docs_service()
        document = service.documents().get(documentId=doc_id).execute()
        return {
            "title": document.get("title", ""),
            "document_id": document.get("documentId", ""),
            "revision_id": document.get("revisionId", ""),
        }

    try:
        metadata = await loop.run_in_executor(_executor, _fetch)
        logger.debug(f"Fetched metadata for document {doc_id}")
        return metadata

    except Exception as e:
        logger.error(f"Failed to fetch metadata from {doc_url}: {e}")
        return None
