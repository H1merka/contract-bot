"""
Sheet Processing Module

Handles parsing and processing of different Google Sheets structures.
Uses factory pattern to create appropriate processors for each sheet type.

Components:
- BaseSheetProcessor: Abstract base class for all processors
- StandardContractProcessor: For standard contract registries (ДП/ИР)
- NDAProcessor: For NDA sheets
- CustomProcessor: For unknown/custom sheet structures
- UniversalProcessor: For ANY sheet structure (default)
- ProcessorFactory: Creates appropriate processor for a sheet type
"""

from .base_processor import BaseSheetProcessor
from .standard_processor import StandardContractProcessor
from .nda_processor import NDAProcessor
from .custom_processor import CustomProcessor
from .universal_processor import UniversalProcessor
from .processor_factory import ProcessorFactory, get_processor_factory

__all__ = [
    "BaseSheetProcessor",
    "StandardContractProcessor",
    "NDAProcessor",
    "CustomProcessor",
    "UniversalProcessor",
    "ProcessorFactory",
    "get_processor_factory",
]
