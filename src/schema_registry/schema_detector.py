"""
Schema Detector - Automatic sheet type detection

Analyzes sheet headers to automatically determine the type of sheet
and creates appropriate schema definitions.
"""

import logging
from typing import List, Optional, Dict

from .registry import SheetSchema

logger = logging.getLogger(__name__)


class SchemaDetector:
    """
    Detects sheet type by analyzing column headers.

    Uses signature matching to identify known sheet types,
    and falls back to 'custom' for unknown structures.
    """

    # Signatures for different sheet types
    # Each signature defines required and optional fields
    TYPE_SIGNATURES = {
        "standard_contract": {
            "required": ["название организации", "номер", "дата"],
            "optional": ["тип документа", "ответственный", "ссылка на документ"],
            "description": "Standard contract registry (ДП/ИР)"
        },
        "nda": {
            "required": ["контрагент", "дата соглашения"],
            "optional": ["юр.лицо", "исходный файл"],
            "description": "NDA agreements"
        },
        "internal_contract": {
            "required": ["сторона 1", "сторона 2", "номер договора"],
            "optional": ["комментарии"],
            "description": "Internal contracts"
        },
        "service_notes": {
            "required": ["номер", "дата", "ответственный", "юр. лицо"],
            "optional": ["проект"],
            "description": "Service notes (Service Memos)"
        },
        "supplier_contract": {
            "required": ["поставщик", "номер", "дата"],
            "optional": ["предмет договора"],
            "description": "Supplier contracts"
        },
    }

    def detect_sheet_type(self, headers: List[str]) -> str:
        """
        Detect sheet type by analyzing headers.

        Args:
            headers: List of column headers from the sheet

        Returns:
            Sheet type string or "custom" if not recognized
        """
        if not headers:
            logger.warning("No headers provided for detection")
            return "custom"

        # Normalize headers for comparison (lowercase, strip whitespace)
        norm_headers = [h.lower().strip() for h in headers if h]

        if not norm_headers:
            logger.warning("All headers are empty")
            return "custom"

        # Try to match each signature
        best_match = None
        best_score = 0

        for sheet_type, signature in self.TYPE_SIGNATURES.items():
            required_fields = signature["required"]
            optional_fields = signature.get("optional", [])

            # Count how many required fields are present
            required_count = sum(
                1 for req_field in required_fields
                if any(req_field in h for h in norm_headers)
            )

            # If all required fields found
            if required_count == len(required_fields):
                # Calculate match score (required + optional matches)
                optional_count = sum(
                    1 for opt_field in optional_fields
                    if any(opt_field in h for h in norm_headers)
                )

                score = required_count * 2 + optional_count  # Weight required higher

                if score > best_score:
                    best_score = score
                    best_match = sheet_type

        if best_match:
            logger.info(
                f"Detected sheet type: '{best_match}' "
                f"(matched {best_score} fields)"
            )
            return best_match

        logger.warning(
            f"Could not detect sheet type, using 'custom'. "
            f"Headers: {headers[:5]}..."
        )
        return "custom"

    def create_dynamic_schema(
        self,
        sheet_name: str,
        headers: List[str],
        sheet_type: Optional[str] = None
    ) -> SheetSchema:
        """
        Create a schema dynamically based on headers.

        Args:
            sheet_name: Name of the sheet
            headers: List of column headers
            sheet_type: Override auto-detection (optional)

        Returns:
            SheetSchema for this sheet
        """
        # Auto-detect type if not provided
        if sheet_type is None:
            sheet_type = self.detect_sheet_type(headers)

        # Create field mapping (column index -> field name)
        field_mapping = {}
        for i, header in enumerate(headers):
            if header and header.strip():
                field_mapping[i] = header.strip()

        # Determine required fields
        # For known types, use first required field from signature
        # For custom, use first non-empty column
        required_fields = []
        if sheet_type in self.TYPE_SIGNATURES:
            # Use the first required field from signature
            sig_required = self.TYPE_SIGNATURES[sheet_type]["required"]
            if sig_required:
                required_fields.append(sig_required[0])
        else:
            # For custom, first column is required if it exists
            if headers and headers[0].strip():
                required_fields.append(headers[0].strip())

        schema = SheetSchema(
            sheet_name=sheet_name,
            sheet_type=sheet_type,
            column_count=len(headers),
            required_fields=required_fields,
            field_mapping=field_mapping,
            schema_version="dynamic_1.0"
        )

        logger.info(
            f"Created dynamic schema for '{sheet_name}': "
            f"type={sheet_type}, columns={len(headers)}"
        )

        return schema

    def validate_schema_match(
        self,
        headers: List[str],
        expected_type: str
    ) -> bool:
        """
        Validate that headers match an expected schema type.

        Args:
            headers: Column headers to validate
            expected_type: Expected sheet type

        Returns:
            True if headers match the expected type
        """
        detected_type = self.detect_sheet_type(headers)
        matches = detected_type == expected_type

        if not matches:
            logger.warning(
                f"Schema mismatch: expected '{expected_type}', "
                f"detected '{detected_type}'"
            )

        return matches

    def get_signature_info(self, sheet_type: str) -> Optional[Dict]:
        """
        Get signature information for a sheet type.

        Args:
            sheet_type: Type to get info for

        Returns:
            Signature dictionary or None if not found
        """
        return self.TYPE_SIGNATURES.get(sheet_type)

    def list_known_types(self) -> List[str]:
        """
        List all known sheet types.

        Returns:
            List of sheet type names
        """
        return list(self.TYPE_SIGNATURES.keys())
