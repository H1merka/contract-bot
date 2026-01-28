"""
Schema Registry - Central schema management for Google Sheets

Manages schema definitions for all sheet types and provides
unified access to sheet structure information.
"""

import json
import logging
from typing import Dict, Optional, List
from pathlib import Path
from dataclasses import dataclass, asdict
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class SheetSchema:
    """
    Schema definition for a Google Sheets sheet.

    Attributes:
        sheet_name: Name of the sheet
        sheet_type: Type classification (standard_contract, nda, custom, etc.)
        column_count: Number of columns in the sheet
        required_fields: List of required field names
        field_mapping: Dictionary mapping column index to field name
        schema_version: Version string for this schema
        created_at: Timestamp when schema was created
    """

    sheet_name: str
    sheet_type: str
    column_count: int
    required_fields: List[str]
    field_mapping: Dict[int, str]
    schema_version: str = "1.0"
    created_at: str = None

    def __post_init__(self):
        """Set creation timestamp if not provided."""
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "SheetSchema":
        """Create from dictionary."""
        return cls(**data)


class SchemaRegistry:
    """
    Central registry for sheet schemas.

    Singleton pattern - use get_schema_registry() to get instance.
    Stores and manages schemas for all known sheet types.
    """

    _instance = None

    def __init__(self, schemas_path: Optional[Path] = None):
        """
        Initialize the schema registry.

        Args:
            schemas_path: Path to schemas JSON file (optional)
        """
        self.schemas: Dict[str, SheetSchema] = {}
        self.schemas_path = schemas_path or Path("data/schemas.json")

        # Load existing schemas if file exists
        if self.schemas_path.exists():
            self._load_schemas()
        else:
            logger.info("No existing schemas file, starting with empty registry")

    def _load_schemas(self):
        """Load schemas from JSON file."""
        try:
            with open(self.schemas_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            for sheet_name, schema_dict in data.items():
                # Convert field_mapping keys from strings to integers
                if "field_mapping" in schema_dict:
                    schema_dict["field_mapping"] = {
                        int(k): v for k, v in schema_dict["field_mapping"].items()
                    }

                self.schemas[sheet_name] = SheetSchema.from_dict(schema_dict)

            logger.info(f"Loaded {len(self.schemas)} schemas from {self.schemas_path}")
        except Exception as e:
            logger.error(f"Failed to load schemas: {e}")

    def _save_schemas(self):
        """Save all schemas to JSON file."""
        try:
            # Ensure data directory exists
            self.schemas_path.parent.mkdir(parents=True, exist_ok=True)

            # Convert schemas to dict format
            data = {}
            for sheet_name, schema in self.schemas.items():
                schema_dict = schema.to_dict()
                # Convert field_mapping keys to strings for JSON
                schema_dict["field_mapping"] = {
                    str(k): v for k, v in schema_dict["field_mapping"].items()
                }
                data[sheet_name] = schema_dict

            with open(self.schemas_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            logger.debug(f"Saved {len(self.schemas)} schemas to {self.schemas_path}")
        except Exception as e:
            logger.error(f"Failed to save schemas: {e}")

    def register_schema(self, schema: SheetSchema, save: bool = True):
        """
        Register a new schema or update existing one.

        Args:
            schema: SheetSchema to register
            save: Whether to persist to file immediately
        """
        self.schemas[schema.sheet_name] = schema
        logger.info(
            f"Registered schema for '{schema.sheet_name}' "
            f"(type: {schema.sheet_type}, columns: {schema.column_count})"
        )

        if save:
            self._save_schemas()

    def get_schema(self, sheet_name: str) -> Optional[SheetSchema]:
        """
        Get schema for a sheet by name.

        Args:
            sheet_name: Name of the sheet

        Returns:
            SheetSchema if found, None otherwise
        """
        return self.schemas.get(sheet_name)

    def get_schema_by_type(self, sheet_type: str) -> List[SheetSchema]:
        """
        Get all schemas of a specific type.

        Args:
            sheet_type: Type to filter by

        Returns:
            List of matching schemas
        """
        return [
            schema for schema in self.schemas.values()
            if schema.sheet_type == sheet_type
        ]

    def has_schema(self, sheet_name: str) -> bool:
        """
        Check if schema exists for sheet.

        Args:
            sheet_name: Name of the sheet

        Returns:
            True if schema exists
        """
        return sheet_name in self.schemas

    def remove_schema(self, sheet_name: str, save: bool = True):
        """
        Remove a schema from registry.

        Args:
            sheet_name: Name of the sheet
            save: Whether to persist change to file
        """
        if sheet_name in self.schemas:
            del self.schemas[sheet_name]
            logger.info(f"Removed schema for '{sheet_name}'")

            if save:
                self._save_schemas()

    def list_all_schemas(self) -> List[SheetSchema]:
        """
        Get all registered schemas.

        Returns:
            List of all schemas
        """
        return list(self.schemas.values())

    def get_statistics(self) -> Dict:
        """
        Get registry statistics.

        Returns:
            Dictionary with statistics
        """
        type_counts = {}
        for schema in self.schemas.values():
            type_counts[schema.sheet_type] = type_counts.get(schema.sheet_type, 0) + 1

        return {
            "total_schemas": len(self.schemas),
            "types": type_counts,
            "sheet_names": list(self.schemas.keys()),
        }


# Global registry instance
_registry_instance: Optional[SchemaRegistry] = None


def get_schema_registry() -> SchemaRegistry:
    """
    Get the global schema registry instance (singleton).

    Returns:
        SchemaRegistry instance
    """
    global _registry_instance

    if _registry_instance is None:
        _registry_instance = SchemaRegistry()
        logger.info("Initialized global SchemaRegistry")

    return _registry_instance
