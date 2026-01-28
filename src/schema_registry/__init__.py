"""
Schema Registry Module

Central registry for Google Sheets schema management.
Handles detection, validation, and mapping of different sheet structures.

Components:
- SchemaRegistry: Central schema storage and retrieval
- SchemaDetector: Automatic sheet type detection
- FieldMapper: Field name normalization and mapping
"""

from .registry import SchemaRegistry, SheetSchema, get_schema_registry
from .schema_detector import SchemaDetector
from .field_mapper import FieldMapper

__all__ = [
    "SchemaRegistry",
    "SheetSchema",
    "SchemaDetector",
    "FieldMapper",
    "get_schema_registry",
]
