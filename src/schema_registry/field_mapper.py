"""
Field Mapper - Field name normalization and mapping

Maps various field names from different sheets to a unified
canonical field name for consistent data processing.
"""

import logging
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


class FieldMapper:
    """
    Maps field names to canonical names across different sheet types.

    Handles aliases and variations of field names to provide
    consistent field naming in the unified data model.
    """

    # Map of canonical field names to their aliases
    # Canonical name -> List of possible variations
    FIELD_ALIASES = {
        "organization_name": [
            "название организации",
            "клиент",
            "контрагент",
            "организация",
            "поставщик",
            "сторона 1",
            "наименование",
            "компания",
            "заказчик",
            "исполнитель",
        ],
        "contract_number": [
            "номер",
            "номер договора",
            "№",
            "number",
            "№ договора",
            "договор №",
        ],
        "contract_date": [
            "дата",
            "дата договора",
            "дата соглашения",
            "date",
            "дата заключения",
        ],
        "responsible_person": [
            "ответственный",
            "сотрудник",
            "ответственный менеджер",
            "менеджер",
            "ответственное лицо",
        ],
        "document_type": [
            "тип документа",
            "тип",
            "вид договора",
            "тип договора",
        ],
        "document_link": [
            "ссылка на документ",
            "ссылка",
            "исходный файл",
            "link",
            "скан",
            "скан документа",
            "файл",
        ],
        "legal_entity": [
            "юр.лицо",
            "юр. лицо",
            "юридическое лицо",
            "юрлицо",
        ],
        "project": [
            "проект",
            "название проекта",
        ],
        "contract_subject": [
            "предмет договора",
            "предмет",
            "описание",
        ],
        "counterparty_2": [
            "сторона 2",
            "вторая сторона",
        ],
        "comments": [
            "комментарии",
            "примечание",
            "комментарий",
            "заметки",
        ],
        "inn": [
            "инн",
            "ИНН",
        ],
        "contact": [
            "контакт",
            "контактное лицо",
            "телефон",
        ],
        "email": [
            "почта",
            "почты",
            "email",
            "e-mail",
            "эл. почта",
            "электронная почта",
        ],
        "amount": [
            "сумма",
            "стоимость",
            "стоимости",
            "цена",
            "сумма договора",
        ],
        "validity_period": [
            "срок",
            "срок действия",
            "период",
            "срок договора",
        ],
        "status": [
            "статус",
            "статус документа",
            "подписан",
            "подписание",
        ],
    }

    def normalize_field_name(self, field_name: str) -> Optional[str]:
        """
        Normalize a field name to its canonical form.

        Args:
            field_name: Original field name from sheet

        Returns:
            Canonical field name or original if no match found
        """
        if not field_name:
            return None

        field_name_lower = field_name.lower().strip()

        # Check each canonical name and its aliases
        for canonical_name, aliases in self.FIELD_ALIASES.items():
            for alias in aliases:
                # Check if alias is in field name or vice versa
                # This handles partial matches
                if alias.lower() in field_name_lower or field_name_lower in alias.lower():
                    logger.debug(
                        f"Mapped field '{field_name}' -> '{canonical_name}'"
                    )
                    return canonical_name

        # No match found - return original for custom fields
        logger.debug(f"No mapping for field '{field_name}', keeping original")
        return field_name

    def map_row_to_unified(
        self,
        row_data: Dict[str, Any],
        sheet_type: str,
        preserve_original: bool = True
    ) -> Dict[str, Any]:
        """
        Map row data to unified field names.

        Args:
            row_data: Original row data {field_name: value}
            sheet_type: Type of the source sheet
            preserve_original: Whether to keep original data

        Returns:
            Dictionary with normalized field names
        """
        unified = {}

        # Normalize all field names
        for key, value in row_data.items():
            canonical_key = self.normalize_field_name(key)
            if canonical_key and value:
                unified[canonical_key] = value

        # Add metadata
        unified["_source_sheet_type"] = sheet_type

        # Preserve original data if requested
        if preserve_original:
            unified["_original_fields"] = row_data

        return unified

    def get_canonical_name(self, field_name: str) -> str:
        """
        Get canonical name for a field, or return original if not found.

        Args:
            field_name: Field name to normalize

        Returns:
            Canonical name or original
        """
        canonical = self.normalize_field_name(field_name)
        return canonical if canonical else field_name

    def is_known_field(self, field_name: str) -> bool:
        """
        Check if field name has a known mapping.

        Args:
            field_name: Field name to check

        Returns:
            True if field has a canonical mapping
        """
        canonical = self.normalize_field_name(field_name)
        return canonical in self.FIELD_ALIASES

    def get_aliases(self, canonical_name: str) -> List[str]:
        """
        Get all aliases for a canonical field name.

        Args:
            canonical_name: Canonical field name

        Returns:
            List of aliases
        """
        return self.FIELD_ALIASES.get(canonical_name, [])

    def add_alias(self, canonical_name: str, alias: str):
        """
        Add a new alias for a canonical field.

        Args:
            canonical_name: Canonical field name
            alias: New alias to add
        """
        if canonical_name not in self.FIELD_ALIASES:
            self.FIELD_ALIASES[canonical_name] = []

        if alias.lower() not in [a.lower() for a in self.FIELD_ALIASES[canonical_name]]:
            self.FIELD_ALIASES[canonical_name].append(alias)
            logger.info(f"Added alias '{alias}' for '{canonical_name}'")

    def create_reverse_mapping(self) -> Dict[str, str]:
        """
        Create a reverse mapping (alias -> canonical).

        Returns:
            Dictionary mapping each alias to its canonical name
        """
        reverse = {}
        for canonical, aliases in self.FIELD_ALIASES.items():
            for alias in aliases:
                reverse[alias.lower()] = canonical

        return reverse
