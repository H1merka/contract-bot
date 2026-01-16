"""
Google Sheets API Integration

Async wrapper for fetching contract data from Google Sheets.
"""

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any, List, Dict, Optional

from src.google_api.auth import get_sheets_service
from src.config import settings

logger = logging.getLogger(__name__)

# Thread pool for running sync Google API calls asynchronously
_executor = ThreadPoolExecutor(max_workers=4)


async def get_sheet_data(
    spreadsheet_id: Optional[str] = None,
    sheet_name: Optional[str] = None,
    range_notation: Optional[str] = None
) -> List[List[Any]]:
    """
    Fetch data from Google Sheets asynchronously with timeout protection.

    Args:
        spreadsheet_id: Google Spreadsheet ID (defaults to config)
        sheet_name: Sheet name within spreadsheet (defaults to config)
        range_notation: Range in A1 notation (defaults to full sheet)

    Returns:
        List of rows, where each row is a list of cell values

    Raises:
        asyncio.TimeoutError: If fetch exceeds configured timeout
        Exception: If API call fails
    """
    spreadsheet_id = spreadsheet_id or settings.GOOGLE_SPREADSHEET_ID
    sheet_name = sheet_name or settings.GOOGLE_SHEET_NAME
    range_notation = range_notation or f"'{sheet_name}'!A:Z"

    # CRITICAL FIX FOR SYSTEMD: Use asyncio.get_running_loop() instead of get_event_loop()
    # This prevents deadlocks when running under systemd
    loop = asyncio.get_running_loop()

    def _fetch():
        """Synchronous fetch function to run in executor."""
        service = get_sheets_service()
        result = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id,
            range=range_notation
        ).execute()
        return result.get('values', [])

    try:
        # Add asyncio-level timeout protection (5 seconds buffer on top of HTTP timeout)
        timeout = settings.GOOGLE_API_TIMEOUT_SECONDS + 5
        logger.debug(f"Fetching sheet data with {timeout}s timeout...")

        data = await asyncio.wait_for(
            loop.run_in_executor(_executor, _fetch),
            timeout=timeout
        )

        logger.info(f"✅ Fetched {len(data)} rows from Google Sheets")
        return data

    except asyncio.TimeoutError:
        error_msg = (
            f"Google Sheets fetch timed out after {timeout}s. "
            f"Try increasing GOOGLE_API_TIMEOUT_SECONDS in .env"
        )
        logger.error(error_msg)
        raise asyncio.TimeoutError(error_msg)

    except Exception as e:
        logger.error(f"Failed to fetch sheet data: {e}")
        raise


def parse_contract_row(row: List[Any], headers: List[str], row_number: int = 0) -> Optional[Dict[str, Any]]:
    """
    Parse a contract row from Google Sheets into a dictionary.

    ACTUAL columns structure (as of 2025-12-01):
    0. Название организации (organization_name) ← REQUIRED!
    1. Ответственный (responsible_person)
    2. Тип документа (document_type)
    3. Номер (contract_number)
    4. Дата (contract_date)
    5. Доп. Согл. к какому договору (parent_contract_number)
    6. Тип услуги (service_type)
    7. Статус документа (status)
    8. Носитель (carrier)
    9. сумма (руб) (amount)
    10. Ссылка на документ (google_doc_url) ← CRITICAL!
    11. Срок действия (validity_period)
    12. Пролонгация (prolongation)
    13. Папка/Источник (folder_source)
    14. СКАН (scan_url)
    15. Дата подписания (signing_date)
    16. Коментарии (comments)
    17. Проект (project)
    18. Перенос сроков конечной даты (optional, not used)

    Args:
        row: List of cell values
        headers: List of header names
        row_number: Row number in spreadsheet (for logging)

    Returns:
        Dictionary with parsed contract data, or None if invalid
    """
    # FIXED: Minimum requirement is only organization name (column 0)
    # Previously required 4 columns which blocked rows with only organization name
    if not row or len(row) < 1:
        logger.debug(f"Row {row_number}: Skipped - completely empty row")
        return None

    try:
        # Helper to safely get cell value
        def get_cell(index: int, default: Any = None) -> Any:
            return row[index] if index < len(row) else default

        # Helper to parse date
        def parse_date(date_str: str) -> Optional[datetime]:
            if not date_str or date_str.strip() == "":
                return None
            try:
                # Try common date formats
                for fmt in ["%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"]:
                    try:
                        return datetime.strptime(date_str.strip(), fmt)
                    except ValueError:
                        continue
                return None
            except Exception:
                return None

        # Helper to parse float
        def parse_float(value: str) -> Optional[float]:
            if not value or value.strip() == "":
                return None
            try:
                # Remove 'р.' prefix, spaces and replace comma with dot
                clean_value = str(value).replace("р.", "").replace(" ", "").replace(",", ".")
                return float(clean_value)
            except (ValueError, AttributeError):
                return None

        contract_data = {
            "organization_name": get_cell(0, "").strip(),
            "responsible_person": get_cell(1, "").strip() or None,
            "document_type": get_cell(2, "").strip(),
            "contract_number": get_cell(3, "").strip(),
            "contract_date": parse_date(get_cell(4, "")),
            "parent_contract_number": get_cell(5, "").strip() or None,
            "service_type": get_cell(6, "").strip() or None,
            "status": get_cell(7, "").strip() or None,
            "carrier": get_cell(8, "").strip() or None,
            "amount": parse_float(get_cell(9, "")),
            "google_doc_url": get_cell(10, "").strip() or None,  # CORRECTED: was 9, now 10
            "validity_period": get_cell(11, "").strip() or None,
            "prolongation": get_cell(12, "").strip() or None,
            "folder_source": get_cell(13, "").strip() or None,
            "scan_url": get_cell(14, "").strip() or None,
            "signing_date": parse_date(get_cell(15, "")),
            "comments": get_cell(16, "").strip() or None,
            "project": get_cell(17, "").strip() or None,
            "deadline_extension": get_cell(18, "").strip() or None,
        }

        # Validate required fields (только organization_name обязателен)
        if not contract_data["organization_name"]:
            logger.warning(
                f"Row {row_number}: Skipped - missing required field 'organization_name'. "
                f"Row length: {len(row)}"
            )
            return None

        # Если contract_number пустой, генерируем автоматически
        if not contract_data["contract_number"]:
            # Используем row_number для генерации уникального номера
            contract_data["contract_number"] = f"AUTO_ROW_{row_number}"
            contract_data["_is_auto_generated_number"] = True  # Флаг для metadata chunk
            logger.info(
                f"Row {row_number}: Auto-generated contract_number '{contract_data['contract_number']}' "
                f"for organization '{contract_data['organization_name']}'"
            )

        return contract_data

    except Exception as e:
        logger.error(f"Failed to parse contract row: {e}, row: {row}")
        return None


def validate_sheet_structure(headers: List[str]) -> bool:
    """
    Validate that Google Sheets structure matches expected format.

    Args:
        headers: First row from Google Sheets

    Returns:
        True if structure is valid, False otherwise
    """
    # Expected headers (critical columns)
    expected_critical = {
        0: "Название организации",
        3: "Номер",
        10: "Ссылка на документ",
    }

    issues = []
    for idx, expected_header in expected_critical.items():
        if idx >= len(headers):
            issues.append(f"Missing column {idx} ({expected_header})")
        elif expected_header.lower() not in headers[idx].lower():
            issues.append(
                f"Column {idx} mismatch: expected '{expected_header}', "
                f"got '{headers[idx]}'"
            )

    if issues:
        logger.warning(
            "⚠️  Google Sheets structure validation failed:\n"
            + "\n".join(f"   - {issue}" for issue in issues)
        )
        logger.warning(
            "   If structure changed, update column mapping in "
            "src/google_api/sheets.py:parse_contract_row()"
        )
        return False

    logger.debug("✅ Google Sheets structure validated successfully")
    return True


async def get_all_contracts() -> List[Dict[str, Any]]:
    """
    Fetch and parse all contracts from Google Sheets.

    Returns:
        List of contract dictionaries
    """
    data = await get_sheet_data()

    if not data:
        logger.warning("No data returned from Google Sheets")
        return []

    # First row is headers
    headers = data[0] if data else []

    # Validate structure (warning only, not blocking)
    validate_sheet_structure(headers)

    contracts = []

    # Parse each row (skip header)
    skipped_empty = 0
    skipped_no_org = 0

    for row_index, row in enumerate(data[1:], start=2):
        contract = parse_contract_row(row, headers, row_number=row_index)
        if contract:
            contract["spreadsheet_row_id"] = row_index
            contracts.append(contract)
        else:
            # Count skip reasons for statistics
            if not row or len(row) < 1:
                skipped_empty += 1
            elif len(row) >= 1 and not row[0].strip():
                skipped_no_org += 1

    logger.info(
        f"✅ Parsed {len(contracts)} valid contracts from {len(data)-1} rows "
        f"(skipped: {skipped_empty} empty, {skipped_no_org} without organization)"
    )

    return contracts
