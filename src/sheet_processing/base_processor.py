"""
Base Sheet Processor - Abstract base class for sheet processors

Defines the interface that all sheet processors must implement.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class BaseSheetProcessor(ABC):
    """
    Abstract base class for sheet processors.

    All sheet processors must implement these methods to handle
    parsing, validation, and normalization of sheet data.
    """

    def __init__(self, sheet_name: str, sheet_type: str):
        """
        Initialize the processor.

        Args:
            sheet_name: Name of the sheet being processed
            sheet_type: Type classification of the sheet
        """
        self.sheet_name = sheet_name
        self.sheet_type = sheet_type

    @abstractmethod
    async def parse_row(
        self,
        row: List[Any],
        headers: List[str],
        row_number: int
    ) -> Optional[Dict[str, Any]]:
        """
        Parse a single row from the sheet.

        Args:
            row: List of cell values in the row
            headers: List of column headers
            row_number: Row number in the sheet (1-indexed)

        Returns:
            Dictionary with parsed data or None if row is invalid/empty
        """
        pass

    @abstractmethod
    async def validate_structure(self, headers: List[str]) -> bool:
        """
        Validate that sheet structure matches expected format.

        Args:
            headers: List of column headers

        Returns:
            True if structure is valid for this processor
        """
        pass

    @abstractmethod
    def get_required_fields(self) -> List[str]:
        """
        Get list of required field names for this sheet type.

        Returns:
            List of required field names
        """
        pass

    def normalize_to_unified_model(self, row_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Normalize row data to unified model.

        This base implementation adds metadata. Subclasses can override
        to add additional normalization.

        Args:
            row_data: Raw parsed row data

        Returns:
            Normalized data with metadata
        """
        unified = row_data.copy()

        # Add source metadata
        unified["_source_sheet_name"] = self.sheet_name
        unified["_source_sheet_type"] = self.sheet_type

        return unified

    def is_row_empty(self, row: List[Any]) -> bool:
        """
        Check if a row is empty or contains only whitespace.

        Args:
            row: List of cell values

        Returns:
            True if row is empty
        """
        if not row:
            return True

        # Check if all cells are empty or whitespace
        return not any(
            cell and str(cell).strip()
            for cell in row
        )

    def get_cell_value(
        self,
        row: List[Any],
        index: int,
        default: Any = None
    ) -> Any:
        """
        Safely get a cell value from a row by index.

        Args:
            row: List of cell values
            index: Column index
            default: Default value if index out of range

        Returns:
            Cell value or default
        """
        try:
            if index < len(row):
                value = row[index]
                # Return None for empty values
                if value is None or str(value).strip() == "":
                    return default
                return value
            return default
        except (IndexError, TypeError):
            return default

    def get_cell_by_header(
        self,
        row: List[Any],
        headers: List[str],
        header_name: str,
        default: Any = None
    ) -> Any:
        """
        Get cell value by header name.

        Args:
            row: List of cell values
            headers: List of column headers
            header_name: Name of the header to find
            default: Default value if header not found

        Returns:
            Cell value or default
        """
        try:
            # Find header index (case-insensitive)
            header_name_lower = header_name.lower()
            for i, header in enumerate(headers):
                if header and header.lower() == header_name_lower:
                    return self.get_cell_value(row, i, default)

            # Try partial match
            for i, header in enumerate(headers):
                if header and header_name_lower in header.lower():
                    return self.get_cell_value(row, i, default)

            return default
        except Exception as e:
            logger.warning(f"Error getting cell by header '{header_name}': {e}")
            return default

    def log_parse_error(self, row_number: int, error: Exception):
        """
        Log a row parsing error.

        Args:
            row_number: Row number where error occurred
            error: The exception that occurred
        """
        logger.warning(
            f"Error parsing row {row_number} in sheet '{self.sheet_name}': {error}"
        )

    def __repr__(self) -> str:
        """String representation of processor."""
        return (
            f"{self.__class__.__name__}("
            f"sheet_name='{self.sheet_name}', "
            f"sheet_type='{self.sheet_type}')"
        )
