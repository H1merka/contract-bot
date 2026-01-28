"""
Processor Factory - Creates appropriate sheet processors

Factory pattern for creating sheet processors based on sheet type.
"""

import logging
from typing import Optional

from .base_processor import BaseSheetProcessor
from .standard_processor import StandardContractProcessor
from .nda_processor import NDAProcessor
from .custom_processor import CustomProcessor

logger = logging.getLogger(__name__)


class ProcessorFactory:
    """
    Factory for creating sheet processors.

    Returns appropriate processor instance based on sheet type.
    """

    # Map of sheet types to processor classes
    PROCESSOR_MAP = {
        "standard_contract": StandardContractProcessor,
        "nda": NDAProcessor,
        "internal_contract": StandardContractProcessor,  # Same structure as standard
        "service_notes": CustomProcessor,  # Use custom for service notes
        "supplier_contract": StandardContractProcessor,  # Similar to standard
        "client_specific": CustomProcessor,  # Client-specific sheets vary
        "custom": CustomProcessor,
        "reference": CustomProcessor,  # Reference sheets
    }

    def get_processor(
        self,
        sheet_type: str,
        sheet_name: str
    ) -> BaseSheetProcessor:
        """
        Get appropriate processor for a sheet type.

        Args:
            sheet_type: Type of the sheet (standard_contract, nda, custom, etc.)
            sheet_name: Name of the sheet

        Returns:
            Appropriate BaseSheetProcessor instance
        """
        # Get processor class from map, default to CustomProcessor
        processor_class = self.PROCESSOR_MAP.get(
            sheet_type,
            CustomProcessor
        )

        # Create and return processor instance
        processor = processor_class(
            sheet_name=sheet_name,
            sheet_type=sheet_type
        )

        logger.debug(
            f"Created {processor_class.__name__} for "
            f"sheet '{sheet_name}' (type: {sheet_type})"
        )

        return processor

    def register_processor(
        self,
        sheet_type: str,
        processor_class: type
    ):
        """
        Register a custom processor for a sheet type.

        Args:
            sheet_type: Sheet type identifier
            processor_class: Processor class (must inherit from BaseSheetProcessor)
        """
        if not issubclass(processor_class, BaseSheetProcessor):
            raise ValueError(
                f"Processor class must inherit from BaseSheetProcessor, "
                f"got {processor_class}"
            )

        self.PROCESSOR_MAP[sheet_type] = processor_class
        logger.info(
            f"Registered custom processor {processor_class.__name__} "
            f"for sheet type '{sheet_type}'"
        )

    def get_supported_types(self) -> list:
        """
        Get list of supported sheet types.

        Returns:
            List of sheet type identifiers
        """
        return list(self.PROCESSOR_MAP.keys())


# Global factory instance
_factory_instance: Optional[ProcessorFactory] = None


def get_processor_factory() -> ProcessorFactory:
    """
    Get the global processor factory instance (singleton).

    Returns:
        ProcessorFactory instance
    """
    global _factory_instance

    if _factory_instance is None:
        _factory_instance = ProcessorFactory()
        logger.info("Initialized global ProcessorFactory")

    return _factory_instance
