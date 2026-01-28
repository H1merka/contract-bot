"""
Standard Contract Processor - For ДП and ИР registries

Handles parsing of standard contract registry sheets (Реест ДП/ИР 2022-2025).
Uses the same 19-column structure as the original implementation.
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

from .base_processor import BaseSheetProcessor

logger = logging.getLogger(__name__)


class StandardContractProcessor(BaseSheetProcessor):
    """
    Processor for standard contract registries (ДП and ИР).

    Expected structure (19 columns):
    0. Название организации (organization_name) - REQUIRED
    1. Ответственный (responsible_person)
    2. Тип документа (document_type)
    3. Номер (contract_number)
    4. Дата (contract_date)
    5. Доп. Согл. к какому договору (parent_contract_number)
    6. Тип услуги (service_type)
    7. Статус документа (status)
    8. Носитель (carrier)
    9. сумма (руб) (amount)
    10. Ссылка на документ (google_doc_url)
    11. Срок действия (validity_period)
    12. Пролонгация (prolongation)
    13. Папка/Источник (folder_source)
    14. СКАН (scan_url)
    15. Дата подписания (signing_date)
    16. Комментарии (comments)
    17. Проект (project)
    18. Перенос сроков конечной даты (deadline_extension)
    """

    async def parse_row(
        self,
        row: List[Any],
        headers: List[str],
        row_number: int
    ) -> Optional[Dict[str, Any]]:
        """
        Parse a standard contract row.

        Args:
            row: List of cell values
            headers: List of column headers
            row_number: Row number in the sheet

        Returns:
            Parsed contract data or None if invalid
        """
        # Minimum requirement: at least organization name
        if self.is_row_empty(row):
            logger.debug(f"Row {row_number}: Skipped - empty row")
            return None

        try:
            # Parse all fields
            contract_data = {
                "organization_name": self.get_cell_value(row, 0, "").strip(),
                "responsible_person": self.get_cell_value(row, 1, "").strip() or None,
                "document_type": self.get_cell_value(row, 2, "").strip(),
                "contract_number": self.get_cell_value(row, 3, "").strip(),
                "contract_date": self._parse_date(self.get_cell_value(row, 4, "")),
                "parent_contract_number": self.get_cell_value(row, 5, "").strip() or None,
                "service_type": self.get_cell_value(row, 6, "").strip() or None,
                "status": self.get_cell_value(row, 7, "").strip() or None,
                "carrier": self.get_cell_value(row, 8, "").strip() or None,
                "amount": self._parse_float(self.get_cell_value(row, 9, "")),
                "google_doc_url": self.get_cell_value(row, 10, "").strip() or None,
                "validity_period": self.get_cell_value(row, 11, "").strip() or None,
                "prolongation": self.get_cell_value(row, 12, "").strip() or None,
                "folder_source": self.get_cell_value(row, 13, "").strip() or None,
                "scan_url": self.get_cell_value(row, 14, "").strip() or None,
                "signing_date": self._parse_date(self.get_cell_value(row, 15, "")),
                "comments": self.get_cell_value(row, 16, "").strip() or None,
                "project": self.get_cell_value(row, 17, "").strip() or None,
                "deadline_extension": self.get_cell_value(row, 18, "").strip() or None,
            }

            # Validate required field
            if not contract_data["organization_name"]:
                logger.warning(
                    f"Row {row_number}: Skipped - missing organization_name"
                )
                return None

            # Auto-generate contract number if missing
            if not contract_data["contract_number"]:
                contract_data["contract_number"] = f"AUTO_ROW_{row_number}"
                contract_data["_is_auto_generated_number"] = True
                logger.debug(
                    f"Row {row_number}: Auto-generated contract_number "
                    f"for '{contract_data['organization_name']}'"
                )

            # Add row metadata
            contract_data["spreadsheet_row_id"] = row_number

            return contract_data

        except Exception as e:
            self.log_parse_error(row_number, e)
            return None

    async def validate_structure(self, headers: List[str]) -> bool:
        """
        Validate that headers match standard contract structure.

        Args:
            headers: List of column headers

        Returns:
            True if structure is valid
        """
        if not headers or len(headers) < 11:
            logger.warning(
                f"Sheet '{self.sheet_name}': Too few columns "
                f"({len(headers)}, expected at least 11)"
            )
            return False

        # Check critical columns
        critical_columns = {
            0: "название организации",
            3: "номер",
            10: "ссылка на документ",
        }

        issues = []
        for idx, expected in critical_columns.items():
            if idx >= len(headers):
                issues.append(f"Missing column {idx} ({expected})")
            elif expected.lower() not in headers[idx].lower():
                issues.append(
                    f"Column {idx} mismatch: expected '{expected}', "
                    f"got '{headers[idx]}'"
                )

        if issues:
            logger.warning(
                f"Sheet '{self.sheet_name}' validation issues:\n" +
                "\n".join(f"  - {issue}" for issue in issues)
            )
            # Don't fail completely - structure might have minor variations
            return len(issues) <= 1  # Allow 1 minor issue

        return True

    def get_required_fields(self) -> List[str]:
        """Get list of required fields."""
        return ["organization_name"]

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
            # Try common Russian date formats
            for fmt in ["%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"]:
                try:
                    return datetime.strptime(str(date_str).strip(), fmt)
                except ValueError:
                    continue
            return None
        except Exception:
            return None

    def _parse_float(self, value: str) -> Optional[float]:
        """
        Parse float value (handles Russian number formats).

        Args:
            value: String value to parse

        Returns:
            Float value or None if parsing fails
        """
        if not value or str(value).strip() == "":
            return None

        try:
            # Remove currency symbols, spaces, and replace comma with dot
            clean_value = (
                str(value)
                .replace("р.", "")
                .replace("руб", "")
                .replace(" ", "")
                .replace(",", ".")
            )
            return float(clean_value)
        except (ValueError, AttributeError):
            return None
