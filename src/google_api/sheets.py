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
    Fetch data from Google Sheets asynchronously.

    Args:
        spreadsheet_id: Google Spreadsheet ID (defaults to config)
        sheet_name: Sheet name within spreadsheet (defaults to config)
        range_notation: Range in A1 notation (defaults to full sheet)

    Returns:
        List of rows, where each row is a list of cell values

    Raises:
        Exception: If API call fails
    """
    spreadsheet_id = spreadsheet_id or settings.GOOGLE_SPREADSHEET_ID
    sheet_name = sheet_name or settings.GOOGLE_SHEET_NAME
    range_notation = range_notation or f"'{sheet_name}'!A:Z"

    loop = asyncio.get_event_loop()

    def _fetch():
        """Synchronous fetch function to run in executor."""
        service = get_sheets_service()
        result = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id,
            range=range_notation
        ).execute()
        return result.get('values', [])

    try:
        data = await loop.run_in_executor(_executor, _fetch)
        logger.info(f"Fetched {len(data)} rows from Google Sheets")
        return data

    except Exception as e:
        logger.error(f"Failed to fetch sheet data: {e}")
        raise


def parse_contract_row(row: List[Any], headers: List[str]) -> Optional[Dict[str, Any]]:
    """
    Parse a contract row from Google Sheets into a dictionary.

    Expected columns (based on spec):
    0. Тип документа (document_type)
    1. Номер договора (contract_number)
    2. Дата договора (contract_date)
    3. Организация (organization_name)
    4. Номер основного договора (parent_contract_number)
    5. Вид услуг (service_type)
    6. Статус (status)
    7. Носитель (carrier)
    8. Сумма (amount)
    9. Ссылка на документ (google_doc_url)
    10. Срок действия (validity_period)
    11. Пролонгация (prolongation)
    12. Папка-источник (folder_source)
    13. Скан (scan_url)
    14. Дата подписания (signing_date)
    15. Комментарии (comments)
    16. Проект (project)
    17. Ответственный (responsible_person)

    Args:
        row: List of cell values
        headers: List of header names

    Returns:
        Dictionary with parsed contract data, or None if invalid
    """
    if not row or len(row) < 4:  # Minimum: type, number, date, organization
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
                # Remove spaces and replace comma with dot
                clean_value = value.replace(" ", "").replace(",", ".")
                return float(clean_value)
            except (ValueError, AttributeError):
                return None

        contract_data = {
            "document_type": get_cell(0, "").strip(),
            "contract_number": get_cell(1, "").strip(),
            "contract_date": parse_date(get_cell(2, "")),
            "organization_name": get_cell(3, "").strip(),
            "parent_contract_number": get_cell(4, "").strip() or None,
            "service_type": get_cell(5, "").strip() or None,
            "status": get_cell(6, "").strip() or None,
            "carrier": get_cell(7, "").strip() or None,
            "amount": parse_float(get_cell(8, "")),
            "google_doc_url": get_cell(9, "").strip() or None,
            "validity_period": get_cell(10, "").strip() or None,
            "prolongation": get_cell(11, "").strip() or None,
            "folder_source": get_cell(12, "").strip() or None,
            "scan_url": get_cell(13, "").strip() or None,
            "signing_date": parse_date(get_cell(14, "")),
            "comments": get_cell(15, "").strip() or None,
            "project": get_cell(16, "").strip() or None,
            "responsible_person": get_cell(17, "").strip() or None,
        }

        # Validate required fields
        if not contract_data["contract_number"] or not contract_data["organization_name"]:
            logger.warning(f"Skipping row with missing required fields: {row}")
            return None

        return contract_data

    except Exception as e:
        logger.error(f"Failed to parse contract row: {e}, row: {row}")
        return None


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
    contracts = []

    # Parse each row (skip header)
    for row_index, row in enumerate(data[1:], start=2):
        contract = parse_contract_row(row, headers)
        if contract:
            contract["spreadsheet_row_id"] = row_index
            contracts.append(contract)

    logger.info(f"Parsed {len(contracts)} valid contracts from {len(data)-1} rows")
    return contracts
