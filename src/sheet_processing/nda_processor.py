"""
NDA Processor - For NDA sheets

Handles parsing of NDA (Non-Disclosure Agreement) sheets.
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

from .base_processor import BaseSheetProcessor

logger = logging.getLogger(__name__)


class NDAProcessor(BaseSheetProcessor):
    """
    Processor for NDA sheets.

    Expected structure (may vary):
    - Контрагент (counterparty) - REQUIRED
    - Дата соглашения (agreement_date)
    - Юр.лицо (legal_entity)
    - Исходный файл (source_file_url)
    - Additional fields as discovered
    """

    async def parse_row(
        self,
        row: List[Any],
        headers: List[str],
        row_number: int
    ) -> Optional[Dict[str, Any]]:
        """
        Parse an NDA row.

        Args:
            row: List of cell values
            headers: List of column headers
            row_number: Row number in the sheet

        Returns:
            Parsed NDA data or None if invalid
        """
        if self.is_row_empty(row):
            logger.debug(f"Row {row_number}: Skipped - empty row")
            return None

        try:
            # Get values by header name (flexible column positions)
            counterparty = (
                self.get_cell_by_header(row, headers, "контрагент") or
                self.get_cell_by_header(row, headers, "организация") or
                self.get_cell_value(row, 0, "")
            )

            agreement_date_str = (
                self.get_cell_by_header(row, headers, "дата соглашения") or
                self.get_cell_by_header(row, headers, "дата") or
                ""
            )

            legal_entity = (
                self.get_cell_by_header(row, headers, "юр.лицо") or
                self.get_cell_by_header(row, headers, "юр. лицо") or
                None
            )

            source_file = (
                self.get_cell_by_header(row, headers, "исходный файл") or
                self.get_cell_by_header(row, headers, "ссылка") or
                None
            )

            nda_data = {
                "organization_name": str(counterparty).strip(),  # Map to standard field
                "counterparty": str(counterparty).strip(),
                "agreement_date": self._parse_date(agreement_date_str),
                "contract_date": self._parse_date(agreement_date_str),  # Alias for compatibility
                "legal_entity": str(legal_entity).strip() if legal_entity else None,
                "source_file_url": str(source_file).strip() if source_file else None,
                "google_doc_url": str(source_file).strip() if source_file else None,  # Alias
            }

            # Validate required field
            if not nda_data["organization_name"]:
                logger.warning(
                    f"Row {row_number}: Skipped - missing counterparty/organization"
                )
                return None

            # Auto-generate contract number
            date_part = ""
            if nda_data["agreement_date"]:
                date_part = nda_data["agreement_date"].strftime("%Y%m%d")

            nda_data["contract_number"] = (
                f"NDA_{date_part}_{row_number}" if date_part
                else f"NDA_ROW_{row_number}"
            )
            nda_data["_is_auto_generated_number"] = True

            # Add document type
            nda_data["document_type"] = "NDA"

            # Add row metadata
            nda_data["spreadsheet_row_id"] = row_number

            return nda_data

        except Exception as e:
            self.log_parse_error(row_number, e)
            return None

    async def validate_structure(self, headers: List[str]) -> bool:
        """
        Validate that headers match NDA structure.

        Args:
            headers: List of column headers

        Returns:
            True if structure appears valid
        """
        if not headers or len(headers) < 2:
            logger.warning(
                f"Sheet '{self.sheet_name}': Too few columns ({len(headers)})"
            )
            return False

        # Check if at least one required field exists
        headers_lower = [h.lower() if h else "" for h in headers]

        has_counterparty = any(
            "контрагент" in h or "организация" in h
            for h in headers_lower
        )

        if not has_counterparty:
            logger.warning(
                f"Sheet '{self.sheet_name}': Missing 'Контрагент' column"
            )
            return False

        return True

    def get_required_fields(self) -> List[str]:
        """Get list of required fields."""
        return ["counterparty", "organization_name"]

    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """
        Parse date string to datetime object.

        Args:
            date_str: Date string in various formats

        Returns:
            Datetime object or None if parsing fails
        """
        if not date_str or str(date_str).strip() == "":
            return None

        try:
            # Try common date formats
            for fmt in ["%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"]:
                try:
                    return datetime.strptime(str(date_str).strip(), fmt)
                except ValueError:
                    continue
            return None
        except Exception:
            return None
