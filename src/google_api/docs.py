"""
Google Docs API Integration

Async wrapper for extracting text from Google Docs and Drive files.
Supports both native Google Docs and uploaded .docx files.
"""

import asyncio
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from typing import Optional, Tuple
from io import BytesIO

from google import genai
from google.genai import types

from src.google_api.auth import get_docs_service, get_drive_service
from src.config import settings
from src.utils.rate_limiter import get_llm_limiter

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


async def get_file_metadata(file_id: str) -> Optional[dict]:
    """
    Get file metadata from Google Drive to determine file type.

    Args:
        file_id: Google Drive file ID

    Returns:
        File metadata dict or None if failed
    """
    # CRITICAL FIX FOR SYSTEMD: Use get_running_loop() instead of get_event_loop()
    loop = asyncio.get_running_loop()

    def _fetch():
        """Synchronous fetch function."""
        service = get_drive_service()
        return service.files().get(
            fileId=file_id,
            fields='id,name,mimeType,size'
        ).execute()

    try:
        metadata = await loop.run_in_executor(_executor, _fetch)
        logger.debug(
            f"File {file_id}: {metadata.get('name')} "
            f"(type: {metadata.get('mimeType')})"
        )
        return metadata
    except Exception as e:
        logger.error(f"Failed to get metadata for file {file_id}: {e}")
        return None


async def _download_pdf_from_drive(file_id: str) -> Optional[bytes]:
    """
    Download PDF file from Google Drive.

    Args:
        file_id: Google Drive file ID

    Returns:
        PDF file bytes or None if failed
    """
    # CRITICAL FIX FOR SYSTEMD: Use get_running_loop() instead of get_event_loop()
    loop = asyncio.get_running_loop()

    # Maximum PDF size: 50MB (Gemini API limit)
    MAX_PDF_SIZE = 50 * 1024 * 1024  # 50MB in bytes

    def _download():
        """Synchronous download function."""
        service = get_drive_service()

        # First, check file size
        metadata = service.files().get(
            fileId=file_id,
            fields='size,name'
        ).execute()

        file_size = int(metadata.get('size', 0))
        file_name = metadata.get('name', 'unknown.pdf')

        if file_size > MAX_PDF_SIZE:
            raise ValueError(
                f"PDF file '{file_name}' is too large: {file_size / 1024 / 1024:.2f}MB "
                f"(maximum: 50MB)"
            )

        logger.debug(f"Downloading PDF '{file_name}' ({file_size / 1024:.2f}KB)...")

        # Download file content
        request = service.files().get_media(fileId=file_id)
        file_content = request.execute()

        logger.info(f"Downloaded {len(file_content)} bytes from PDF '{file_name}'")
        return file_content

    try:
        pdf_bytes = await loop.run_in_executor(_executor, _download)
        return pdf_bytes
    except ValueError as e:
        # File too large - re-raise with original message
        logger.error(str(e))
        raise
    except Exception as e:
        logger.error(f"Failed to download PDF from Drive (file_id: {file_id}): {e}")
        return None


async def extract_text_from_pdf(file_id: str) -> Optional[str]:
    """
    Extract text from PDF file using Gemini API.

    This function:
    1. Downloads PDF from Google Drive
    2. Uploads to Gemini Files API
    3. Waits for processing
    4. Extracts text using Gemini's vision capabilities

    Args:
        file_id: Google Drive file ID

    Returns:
        Extracted text or None if failed
    """
    logger.info(f"Starting PDF text extraction for file_id: {file_id}")

    try:
        # Step 1: Download PDF from Google Drive
        pdf_bytes = await _download_pdf_from_drive(file_id)
        if not pdf_bytes:
            return None

        # Step 2: Initialize Gemini client (with proxy support)
        if settings.GEMINI_PROXY_URL:
            http_options = types.HttpOptions(base_url=settings.GEMINI_PROXY_URL)
            client = genai.Client(
                api_key=settings.GOOGLE_API_KEY,
                http_options=http_options
            )
            logger.debug(f"Using Gemini proxy: {settings.GEMINI_PROXY_URL}")
        else:
            client = genai.Client(api_key=settings.GOOGLE_API_KEY)

        # Step 3: Upload PDF to Gemini Files API
        logger.info("Uploading PDF to Gemini Files API...")
        pdf_io = BytesIO(pdf_bytes)

        # Use rate limiter for upload
        limiter = get_llm_limiter()

        async def _do_upload():
            return await client.aio.files.upload(
                file=pdf_io,
                config=dict(mime_type='application/pdf')
            )

        uploaded_file = await limiter.execute_with_retry(_do_upload)
        logger.info(f"PDF uploaded successfully: {uploaded_file.name}")

        # Step 4: Wait for file processing (with timeout)
        logger.info("Waiting for Gemini to process PDF...")
        max_wait_time = 120  # 2 minutes timeout
        wait_interval = 2  # Check every 2 seconds
        elapsed_time = 0

        while uploaded_file.state == 'PROCESSING':
            if elapsed_time >= max_wait_time:
                logger.error(f"PDF processing timeout after {max_wait_time}s")
                return None

            await asyncio.sleep(wait_interval)
            elapsed_time += wait_interval

            # Get updated file status
            uploaded_file = await client.aio.files.get(name=uploaded_file.name)
            logger.debug(f"PDF processing status: {uploaded_file.state} ({elapsed_time}s elapsed)")

        if uploaded_file.state == 'FAILED':
            logger.error("PDF processing failed in Gemini")
            return None

        logger.info(f"PDF processed successfully in {elapsed_time}s")

        # Step 5: Extract text using Gemini
        logger.info("Extracting text from PDF using Gemini...")

        extraction_prompt = (
            "Извлеки весь текст из этого PDF документа. "
            "Сохрани структуру документа, включая заголовки, пункты, таблицы и списки. "
            "Верни только текст без дополнительных комментариев."
        )

        async def _do_extract():
            response = await client.aio.models.generate_content(
                model=settings.GEMINI_LLM_MODEL,
                contents=[
                    types.Part.from_uri(
                        file_uri=uploaded_file.uri,
                        mime_type='application/pdf'
                    ),
                    extraction_prompt
                ],
                config=types.GenerateContentConfig(
                    temperature=0.1  # Low temperature for accurate extraction
                )
            )
            return response

        response = await limiter.execute_with_retry(_do_extract)
        extracted_text = response.text if hasattr(response, 'text') else str(response)

        logger.info(
            f"Successfully extracted {len(extracted_text)} characters from PDF "
            f"(file_id: {file_id})"
        )

        # Note: Uploaded files are automatically deleted after 48 hours by Gemini
        return extracted_text.strip()

    except ValueError as e:
        # File too large or other validation error
        logger.error(f"PDF validation error: {e}")
        return None
    except Exception as e:
        logger.error(f"Failed to extract text from PDF {file_id}: {e}", exc_info=True)
        return None


async def extract_text_from_docx(file_id: str) -> Optional[str]:
    """
    Extract text from .docx file by downloading and parsing.

    Args:
        file_id: Google Drive file ID

    Returns:
        Extracted text or None if failed
    """
    # CRITICAL FIX FOR SYSTEMD: Use get_running_loop() instead of get_event_loop()
    loop = asyncio.get_running_loop()

    def _download_and_extract():
        """Download .docx file and extract text."""
        try:
            import docx
        except ImportError:
            logger.error(
                "python-docx library not found. "
                "Install with: pip install python-docx"
            )
            return None

        service = get_drive_service()

        # Download file content
        request = service.files().get_media(fileId=file_id)
        file_content = request.execute()

        # Parse .docx using python-docx
        doc = docx.Document(BytesIO(file_content))

        # Extract text from all paragraphs
        text_parts = []
        for paragraph in doc.paragraphs:
            text_parts.append(paragraph.text)

        # Extract text from tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    text_parts.append(cell.text)

        full_text = '\n'.join(text_parts)
        return full_text.strip()

    try:
        text = await loop.run_in_executor(_executor, _download_and_extract)
        if text:
            logger.info(f"Extracted {len(text)} characters from .docx file {file_id}")
        return text
    except Exception as e:
        logger.error(f"Failed to extract text from .docx file {file_id}: {e}")
        return None


async def extract_text_from_google_doc(doc_id: str) -> Optional[str]:
    """
    Extract text from native Google Doc.

    Args:
        doc_id: Google Doc ID

    Returns:
        Extracted text or None if failed
    """
    # CRITICAL FIX FOR SYSTEMD: Use get_running_loop() instead of get_event_loop()
    loop = asyncio.get_running_loop()

    def _fetch():
        """Synchronous fetch function."""
        service = get_docs_service()
        document = service.documents().get(documentId=doc_id).execute()
        return extract_text_from_document(document)

    try:
        text = await loop.run_in_executor(_executor, _fetch)
        logger.info(f"Extracted {len(text)} characters from Google Doc {doc_id}")
        return text
    except Exception as e:
        logger.error(f"Failed to extract text from Google Doc {doc_id}: {e}")
        return None


async def extract_document_text(doc_url: str) -> Optional[str]:
    """
    Extract plain text from Google Doc or Drive file by URL.

    Automatically detects file type and uses appropriate extraction method:
    - Native Google Docs → Google Docs API
    - .docx/.doc files → Google Drive export to text
    - PDF files → Gemini API with vision capabilities

    Args:
        doc_url: Google Docs/Drive URL or file ID

    Returns:
        Extracted text or None if extraction failed
    """
    # Extract file ID from URL
    file_id = extract_doc_id(doc_url)
    if not file_id:
        logger.error(f"Invalid document URL: {doc_url}")
        return None

    # Get file metadata to determine type
    metadata = await get_file_metadata(file_id)
    if not metadata:
        logger.warning(
            f"Could not get metadata for {file_id}, "
            f"attempting as Google Doc..."
        )
        # Fallback: try as Google Doc
        return await extract_text_from_google_doc(file_id)

    mime_type = metadata.get('mimeType', '')
    file_name = metadata.get('name', 'unknown')

    # Route to appropriate extraction method based on MIME type
    if mime_type == 'application/vnd.google-apps.document':
        # Native Google Doc
        logger.debug(f"Processing as Google Doc: {file_name}")
        return await extract_text_from_google_doc(file_id)

    elif mime_type in [
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',  # .docx
        'application/msword',  # .doc
    ]:
        # Microsoft Word document (uploaded to Drive)
        logger.debug(f"Processing as Word document: {file_name}")
        return await extract_text_from_docx(file_id)

    elif mime_type == 'application/pdf':
        # PDF document (uploaded to Drive)
        logger.debug(f"Processing as PDF document: {file_name}")
        return await extract_text_from_pdf(file_id)

    else:
        logger.error(
            f"Unsupported document type for {file_name}: {mime_type}. "
            f"Supported types: Google Docs, .docx, .doc, .pdf"
        )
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

    # CRITICAL FIX FOR SYSTEMD: Use get_running_loop() instead of get_event_loop()
    loop = asyncio.get_running_loop()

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
