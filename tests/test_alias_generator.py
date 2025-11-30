"""
Tests for Organization Alias Generator
"""

import pytest
from src.indexing.alias_generator import AliasGenerator


def test_alias_generator_basic():
    """Test basic alias generation."""
    generator = AliasGenerator()
    aliases = generator.generate_aliases("ООО Тестовая Компания")

    # Should return list of tuples
    assert isinstance(aliases, list)
    assert all(isinstance(a, tuple) and len(a) == 2 for a in aliases)

    # Should have multiple aliases
    assert len(aliases) > 3


def test_alias_generator_original_name():
    """Test that original name is included."""
    generator = AliasGenerator()
    aliases = generator.generate_aliases("ООО Тестовая Компания")

    alias_texts = [a[0] for a in aliases]
    assert "ООО Тестовая Компания" in alias_texts


def test_alias_generator_without_legal_form():
    """Test alias without legal form."""
    generator = AliasGenerator()
    aliases = generator.generate_aliases("ООО Тестовая Компания")

    alias_texts = [a[0] for a in aliases]
    assert any("Тестовая Компания" in a and "ООО" not in a for a in alias_texts)


def test_alias_generator_transliteration():
    """Test transliteration."""
    generator = AliasGenerator()
    aliases = generator.generate_aliases("ООО Страйкпланет")

    alias_texts = [a[0].lower() for a in aliases]

    # Should have Latin transliteration
    assert any("strikeplanet" in a or "strayplanet" in a for a in alias_texts)


def test_alias_generator_abbreviation():
    """Test abbreviation generation."""
    generator = AliasGenerator()
    aliases = generator.generate_aliases("Тестовая Компания Консалтинг")

    alias_texts = [a[0] for a in aliases]

    # Should have abbreviation "ткк"
    assert any(a.lower() == "ткк" for a in alias_texts)


def test_alias_generator_normalized():
    """Test that normalized versions are created."""
    generator = AliasGenerator()
    aliases = generator.generate_aliases("ООО «Тестовая-Компания»")

    # Check normalized versions (second element of tuple)
    normalized = [a[1] for a in aliases]

    # All should be lowercase
    assert all(n == n.lower() for n in normalized)

    # All should have no special characters
    assert all(not any(c in n for c in '«»"-') for n in normalized)


def test_alias_generator_no_spaces():
    """Test alias without spaces."""
    generator = AliasGenerator()
    aliases = generator.generate_aliases("Тестовая Компания")

    alias_texts = [a[0].lower() for a in aliases]

    # Should have version without spaces
    assert "тестоваякомпания" in alias_texts


def test_alias_generator_individual_words():
    """Test individual significant words."""
    generator = AliasGenerator()
    aliases = generator.generate_aliases("Российская Строительная Компания")

    alias_texts = [a[0].lower() for a in aliases]

    # Should extract significant words (length > 3)
    assert "российская" in alias_texts
    assert "строительная" in alias_texts
    assert "компания" in alias_texts


def test_alias_generator_strip_legal_form():
    """Test legal form stripping."""
    generator = AliasGenerator()

    test_cases = [
        ("ООО Компания", "Компания"),
        ("ПАО «Газпром»", "Газпром"),
        ("АО Тест", "Тест"),
        ("ИП Иванов", "Иванов"),
    ]

    for input_name, expected_substring in test_cases:
        result = generator._strip_legal_form(input_name)
        assert expected_substring in result
        assert not any(form in result for form in ["ООО", "ПАО", "АО ", "ИП "])


def test_alias_generator_min_length_filter():
    """Test that too short aliases are filtered."""
    generator = AliasGenerator()
    aliases = generator.generate_aliases("ООО А")

    # Single letter "А" should be filtered (min length > 1)
    alias_texts = [a[0] for a in aliases]
    assert not any(len(a) <= 1 for a in alias_texts)


def test_alias_generator_cyrillic():
    """Test with Cyrillic text."""
    generator = AliasGenerator()
    aliases = generator.generate_aliases("ООО Яндекс")

    alias_texts = [a[0].lower() for a in aliases]

    # Should have original
    assert "ооо яндекс" in alias_texts

    # Should have without ООО
    assert "яндекс" in alias_texts

    # Should have transliteration
    assert any("yandex" in a or "yandeks" in a for a in alias_texts)
