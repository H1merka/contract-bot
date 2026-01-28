"""
Custom Processor - For unknown/custom sheet structures

Handles parsing of sheets with arbitrary structures.
Attempts to intelligently map columns to standard fields.
"""

import logging
import json
from typing import List, Dict, Any, Optional
from datetime import datetime

from .base_processor import BaseSheetProcessor
from src.schema_registry.field_mapper import FieldMapper

logger = logging.getLogger(__name__)


class CustomProcessor(BaseSheetProcessor):
    """
    Processor for custom/unknown sheet structures.

    Uses field mapper to intelligently map columns to standard fields.
    Preserves all original data in raw_data field.
    """

    def __init__(self, sheet_name: str, sheet_type: str):
        """Initialize custom processor with field mapper."""
        super().__init__(sheet_name, sheet_type)
        self.field_mapper = FieldMapper()

    async def parse_row(
        self,
        row: List[Any],
        headers: List[str],
        row_number: int
    ) -> Optional[Dict[str, Any]]:
        """
        Parse a custom sheet row.

        Args:
            row: List of cell values
            headers: List of column headers
            row_number: Row number in the sheet

        Returns:
            Parsed data with field mapping or None if invalid
        """
        if self.is_row_empty(row):
            logger.debug(f"Row {row_number}: Skipped - empty row")
            return None

        try:
            # Create raw data dictionary (header -> value)
            raw_data = {}
            for i, header in enumerate(headers):
                if header and i < len(row):
                    value = row[i]
                    if value is not None and str(value).strip():
                        raw_data[header.strip()] = str(value).strip()

            if not raw_data:
                logger.debug(f"Row {row_number}: No non-empty values")
                return None

            # Map to unified field names
            unified_data = self.field_mapper.map_row_to_unified(
                raw_data,
                sheet_type=self.sheet_type,
                preserve_original=True
            )

            # Ensure we have at least an organization name
            # Try to find it from various possible fields
            org_name = (
                unified_data.get("organization_name") or
                unified_data.get("counterparty") or
                unified_data.get("client") or
                self._get_first_non_empty_value(raw_data)
            )

            if not org_name:
                logger.warning(
                    f"Row {row_number}: Skipped - no identifiable organization/name field"
                )
                return None

            # Build standardized contract data
            contract_data = {
                "organization_name": str(org_name).strip(),
                "contract_number": self._extract_contract_number(unified_data, row_number),
                "contract_date": self._extract_date(unified_data),
                "document_type": self.sheet_type,
                "google_doc_url": self._extract_url(unified_data),
                "comments": self._extract_comments(unified_data),
                "raw_data_json": json.dumps(raw_data, ensure_ascii=False),  # Preserve original
                "_is_auto_generated_number": True,
                "spreadsheet_row_id": row_number,
            }

            # Copy any other mapped fields
            for key, value in unified_data.items():
                if not key.startswith("_") and key not in contract_data:
                    contract_data[key] = value

            return contract_data

        except Exception as e:
            self.log_parse_error(row_number, e)
            return None

    async def validate_structure(self, headers: List[str]) -> bool:
        """
        Validate custom sheet structure.

        For custom sheets, any non-empty headers are valid.

        Args:
            headers: List of column headers

        Returns:
            True if structure has headers
        """
        if not headers:
            logger.warning(f"Sheet '{self.sheet_name}': No headers found")
            return False

        # Count non-empty headers
        non_empty_headers = [h for h in headers if h and h.strip()]

        if len(non_empty_headers) < 1:
            logger.warning(
                f"Sheet '{self.sheet_name}': All headers are empty"
            )
            return False

        logger.info(
            f"Sheet '{self.sheet_name}': Custom structure with "
            f"{len(non_empty_headers)} columns"
        )
        return True

    def get_required_fields(self) -> List[str]:
        """Get list of required fields (flexible for custom)."""
        return []  # No strict requirements for custom sheets

    def _get_first_non_empty_value(self, data: Dict[str, Any]) -> Optional[str]:
        """Get first non-empty value from data."""
        for value in data.values():
            if value and str(value).strip():
                return str(value).strip()
        return None

    def _extract_contract_number(
        self,
        unified_data: Dict[str, Any],
        row_number: int
    ) -> str:
        """
        Extract or generate contract number.

        Args:
            unified_data: Unified field data
            row_number: Row number for fallback

        Returns:
            Contract number
        """
        # Try to find contract number
        contract_num = (
            unified_data.get("contract_number") or
            unified_data.get("number") or
            unified_data.get("номер")
        )

        if contract_num and str(contract_num).strip():
            return str(contract_num).strip()

        # Generate from sheet name and row
        sheet_short = self.sheet_name[:10].replace(" ", "_")
        return f"{sheet_short}_ROW_{row_number}"

    def _extract_date(self, unified_data: Dict[str, Any]) -> Optional[datetime]:
        """
        Extract date from unified data.

        Args:
            unified_data: Unified field data

        Returns:
            Datetime object or None
        """
        date_value = (
            unified_data.get("contract_date") or
            unified_data.get("date") or
            unified_data.get("agreement_date")
        )

        if not date_value:
            return None

        # If already datetime
        if isinstance(date_value, datetime):
            return date_value

        # Try to parse
        return self._parse_date(str(date_value))

    def _extract_url(self, unified_data: Dict[str, Any]) -> Optional[str]:
        """Extract document URL from unified data."""
        url = (
            unified_data.get("google_doc_url") or
            unified_data.get("document_link") or
            unified_data.get("source_file_url")
        )

        if url and str(url).strip():
            return str(url).strip()

        return None

    def _extract_comments(self, unified_data: Dict[str, Any]) -> Optional[str]:
        """Extract comments from unified data."""
        comments = unified_data.get("comments")

        if comments and str(comments).strip():
            return str(comments).strip()

        return None

    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """
        Parse date string to datetime object.

        Args:
            date_str: Date string

        Returns:
            Datetime object or None
        """
        if not date_str or str(date_str).strip() == "":
            return None

        try:
            # Try common date formats
            for fmt in ["%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"]:
                try:
                    return datetime.strptime(str(date_str).strip(), fmt)
                except ValueError:
                    continue
            return None
        except Exception:
            return None
