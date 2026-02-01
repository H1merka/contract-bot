"""
Universal Processor - For any sheet structure

Handles parsing of sheets with ANY structure, including:
- Standard contracts (with organization_name)
- Reference tables (emails, legal entities)
- Client-specific data (horizontal layouts, custom formats)

Key principle: ALL data is indexed, even without organization_name.
"""

import logging
import json
from typing import List, Dict, Any, Optional
from datetime import datetime

from .base_processor import BaseSheetProcessor
from src.schema_registry.field_mapper import FieldMapper

logger = logging.getLogger(__name__)


class UniversalProcessor(BaseSheetProcessor):
    """
    Universal processor that handles ANY sheet structure.

    Unlike other processors, this one:
    1. Does NOT require organization_name - can be None for reference tables
    2. Preserves ALL data from the row
    3. Creates searchable text from all fields for RAG
    """

    def __init__(self, sheet_name: str, sheet_type: str = "universal"):
        """Initialize universal processor with field mapper."""
        super().__init__(sheet_name, sheet_type)
        self.field_mapper = FieldMapper()

    async def parse_row(
        self,
        row: List[Any],
        headers: List[str],
        row_number: int
    ) -> Optional[Dict[str, Any]]:
        """
        Parse any sheet row, preserving all data.

        Args:
            row: List of cell values
            headers: List of column headers
            row_number: Row number in the sheet

        Returns:
            Parsed data dictionary or None if row is completely empty
        """
        if self.is_row_empty(row):
            logger.debug(f"Row {row_number}: Skipped - empty row")
            return None

        try:
            # Create raw data dictionary (header -> value)
            raw_data = {}
            for i, header in enumerate(headers):
                if i < len(row):
                    value = row[i]
                    # Use header or generate column name
                    col_name = header.strip() if header and header.strip() else f"col_{i}"
                    if value is not None and str(value).strip():
                        raw_data[col_name] = str(value).strip()

            if not raw_data:
                logger.debug(f"Row {row_number}: No non-empty values")
                return None

            # Map to unified field names
            unified_data = self.field_mapper.map_row_to_unified(
                raw_data,
                sheet_type=self.sheet_type,
                preserve_original=True
            )

            # Try to find organization_name (but don't require it!)
            org_name = self._find_organization_name(unified_data, raw_data)

            # Try to find contract number
            contract_number = self._find_contract_number(unified_data, raw_data, row_number)

            # Create searchable text from ALL fields
            searchable_text = self._create_searchable_text(raw_data, headers)

            # Build universal data structure
            result = {
                # Core fields (can be None for reference tables)
                "organization_name": org_name,
                "contract_number": contract_number,
                "contract_date": self._extract_date(unified_data),

                # Document/link fields
                "google_doc_url": self._extract_url(unified_data, raw_data),
                "document_type": unified_data.get("document_type") or self.sheet_type,

                # Reference fields (for справочные таблицы)
                "email": unified_data.get("email"),
                "legal_entity": unified_data.get("legal_entity"),
                "project": unified_data.get("project"),
                "responsible_person": unified_data.get("responsible_person"),
                "contact": unified_data.get("contact"),

                # Financial fields
                "amount": self._extract_amount(unified_data, raw_data),
                "validity_period": unified_data.get("validity_period"),
                "status": unified_data.get("status"),

                # Comments and notes
                "comments": unified_data.get("comments"),

                # Metadata
                "source_sheet_name": self.sheet_name,
                "spreadsheet_row_id": row_number,

                # Full searchable text for RAG
                "searchable_text": searchable_text,

                # Preserve ALL original data as JSON
                "raw_data_json": json.dumps(raw_data, ensure_ascii=False),
            }

            # Copy any other mapped fields not already included
            for key, value in unified_data.items():
                if not key.startswith("_") and key not in result and value:
                    result[key] = value

            logger.debug(
                f"Row {row_number}: Parsed successfully "
                f"(org={org_name or 'N/A'}, searchable_len={len(searchable_text)})"
            )

            return result

        except Exception as e:
            self.log_parse_error(row_number, e)
            return None

    async def validate_structure(self, headers: List[str]) -> bool:
        """
        Validate sheet structure - accepts ANY non-empty structure.

        Args:
            headers: List of column headers

        Returns:
            True if there's at least some data structure
        """
        if not headers:
            logger.warning(f"Sheet '{self.sheet_name}': No headers found")
            return False

        # Count non-empty headers
        non_empty_headers = [h for h in headers if h and h.strip()]

        # Accept even sheets with empty headers (we'll generate col_0, col_1, etc.)
        logger.info(
            f"Sheet '{self.sheet_name}': Universal processor accepting structure "
            f"({len(headers)} columns, {len(non_empty_headers)} named)"
        )
        return True

    def get_required_fields(self) -> List[str]:
        """No required fields - universal processor accepts everything."""
        return []

    def _find_organization_name(
        self,
        unified_data: Dict[str, Any],
        raw_data: Dict[str, Any]
    ) -> Optional[str]:
        """
        Try to find organization name from various sources.

        Returns None if not found (valid for reference tables).
        """
        # Priority order for organization name
        candidates = [
            unified_data.get("organization_name"),
            unified_data.get("counterparty"),
            unified_data.get("legal_entity"),  # For reference tables
            unified_data.get("client"),
            unified_data.get("project"),  # Sometimes project = organization
        ]

        for candidate in candidates:
            if candidate and str(candidate).strip():
                return str(candidate).strip()

        # For some sheets, first column might be organization
        # But we don't force it - return None if not found
        return None

    def _find_contract_number(
        self,
        unified_data: Dict[str, Any],
        raw_data: Dict[str, Any],
        row_number: int
    ) -> str:
        """
        Find or generate contract/record number.
        """
        # Try to find existing number
        number = (
            unified_data.get("contract_number") or
            unified_data.get("number") or
            raw_data.get("номер") or
            raw_data.get("Номер") or
            raw_data.get("№")
        )

        if number and str(number).strip():
            return str(number).strip()

        # Generate unique identifier from sheet name and row
        sheet_short = self.sheet_name.replace(" ", "_")[:15]
        return f"{sheet_short}_ROW_{row_number}"

    def _create_searchable_text(
        self,
        raw_data: Dict[str, Any],
        headers: List[str]
    ) -> str:
        """
        Create searchable text from ALL fields.

        This text will be embedded in Qdrant for semantic search.
        Format: "Header1: Value1. Header2: Value2. ..."
        """
        parts = []

        # Add sheet name for context
        parts.append(f"Лист: {self.sheet_name}")

        # Add all field values with their headers
        for header, value in raw_data.items():
            if value and str(value).strip():
                # Clean header name
                clean_header = header.strip() if header else "Значение"
                parts.append(f"{clean_header}: {value}")

        return ". ".join(parts)

    def _extract_date(self, unified_data: Dict[str, Any]) -> Optional[datetime]:
        """Extract date from unified data."""
        date_value = (
            unified_data.get("contract_date") or
            unified_data.get("date") or
            unified_data.get("agreement_date") or
            unified_data.get("дата")
        )

        if not date_value:
            return None

        if isinstance(date_value, datetime):
            return date_value

        return self._parse_date(str(date_value))

    def _extract_url(
        self,
        unified_data: Dict[str, Any],
        raw_data: Dict[str, Any]
    ) -> Optional[str]:
        """Extract document URL from various sources."""
        url = (
            unified_data.get("google_doc_url") or
            unified_data.get("document_link") or
            unified_data.get("source_file_url")
        )

        if url and str(url).strip():
            return str(url).strip()

        # Try to find URL in raw data
        for key, value in raw_data.items():
            if value and isinstance(value, str):
                if "drive.google.com" in value or "docs.google.com" in value:
                    return value.strip()

        return None

    def _extract_amount(
        self,
        unified_data: Dict[str, Any],
        raw_data: Dict[str, Any]
    ) -> Optional[float]:
        """Extract monetary amount."""
        amount = unified_data.get("amount")

        if amount:
            return self._parse_float(str(amount))

        # Try raw data keys
        for key in ["сумма", "Сумма", "стоимость", "Стоимость", "цена", "Цена"]:
            if key in raw_data:
                return self._parse_float(str(raw_data[key]))

        return None

    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """Parse date string to datetime object."""
        if not date_str or str(date_str).strip() == "":
            return None

        try:
            for fmt in ["%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"]:
                try:
                    return datetime.strptime(str(date_str).strip(), fmt)
                except ValueError:
                    continue
            return None
        except Exception:
            return None

    def _parse_float(self, value: str) -> Optional[float]:
        """Parse float value (handles Russian number formats)."""
        if not value or str(value).strip() == "":
            return None

        try:
            clean_value = (
                str(value)
                .replace("р.", "")
                .replace("руб", "")
                .replace("₽", "")
                .replace(" ", "")
                .replace(",", ".")
            )
            return float(clean_value)
        except (ValueError, AttributeError):
            return None
