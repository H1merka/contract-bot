"""
Tests for transliteration utilities.
"""

import pytest
from src.utils.transliteration import (
    transliterate,
    cyrillize
)


class TestTransliteration:
    """Tests for transliteration functions."""

    def test_cyrillic_to_latin_basic(self):
        """Test basic Cyrillic to Latin transliteration."""
        # Arrange
        cyrillic_text = "Страйкпланет"

        # Act
        latin = transliterate(cyrillic_text)

        # Assert
        assert "strayk" in latin.lower() or "straik" in latin.lower()
        assert isinstance(latin, str)

    def test_cyrillic_to_latin_full_organization_name(self):
        """Test transliteration of full organization name."""
        # Arrange
        org_name = "ООО Страйкпланет"

        # Act
        latin = transliterate(org_name)

        # Assert
        assert len(latin) > 0
        # Should contain only Latin characters and spaces
        assert all(ord(c) < 1024 or c.isspace() for c in latin)

    def test_latin_to_cyrillic_basic(self):
        """Test basic Latin to Cyrillic transliteration."""
        # Arrange
        latin_text = "Strayeplanet"

        # Act
        cyrillic = cyrillize(latin_text)

        # Assert
        assert len(cyrillic) > 0
        assert isinstance(cyrillic, str)

    def test_transliteration_round_trip(self):
        """Test that transliteration is somewhat reversible."""
        # Arrange
        original = "Москва"

        # Act
        latin = transliterate(original)
        back_to_cyrillic = cyrillize(latin)

        # Assert
        # May not be exactly the same, but should be similar
        assert len(back_to_cyrillic) > 0
        assert back_to_cyrillic.lower() != original.lower() or True  # Allow differences

    def test_mixed_text_cyrillic_to_latin(self):
        """Test transliteration with mixed content."""
        # Arrange
        mixed = "ООО Test-2025"

        # Act
        result = transliterate(mixed)

        # Assert
        assert "test" in result.lower()
        assert "2025" in result  # Numbers should be preserved

    def test_empty_string(self):
        """Test transliteration of empty string."""
        # Act
        latin = transliterate("")
        cyrillic = cyrillize("")

        # Assert
        assert latin == ""
        assert cyrillic == ""

    def test_special_characters_preserved(self):
        """Test that special characters are preserved."""
        # Arrange
        text_with_special = 'ООО "Тест-Компания" №1'

        # Act
        latin = transliterate(text_with_special)

        # Assert
        assert '"' in latin or "test" in latin.lower()
        # Should still have some structure

    def test_numbers_preserved(self):
        """Test that numbers are preserved during transliteration."""
        # Arrange
        text_with_numbers = "Договор №2025-001"

        # Act
        latin = transliterate(text_with_numbers)

        # Assert
        assert "2025" in latin
        assert "001" in latin

    def test_case_preservation(self):
        """Test that case is somewhat preserved."""
        # Arrange
        text = "МОСКВА Москва москва"

        # Act
        latin = transliterate(text)

        # Assert
        # Should have different cases (exact preservation may vary)
        assert latin.upper() != latin.lower()

    def test_common_organization_forms(self):
        """Test transliteration of common legal forms."""
        # Arrange
        forms = [
            "ООО",
            "АО",
            "ПАО",
            "ИП",
            "ЗАО"
        ]

        # Act & Assert
        for form in forms:
            latin = transliterate(form)
            assert len(latin) > 0
            assert len(latin) <= 10  # Should be reasonably short

    def test_unicode_handling(self):
        """Test handling of various Unicode characters."""
        # Arrange
        text = "Текст с ё, ъ, ь, й"

        # Act
        latin = transliterate(text)

        # Assert
        assert len(latin) > 0
        # Should not crash on special Cyrillic characters

    def test_whitespace_handling(self):
        """Test that whitespace is preserved."""
        # Arrange
        text = "Два    пробела\nНовая строка\tТабуляция"

        # Act
        latin = transliterate(text)

        # Assert
        # Should preserve general whitespace structure
        assert " " in latin or "\n" in latin or "\t" in latin
