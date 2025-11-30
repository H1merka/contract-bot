"""
Text Processing Utilities

Functions for cleaning and normalizing text.
"""

import re


def clean_text(text: str) -> str:
    """
    Clean text by removing excessive whitespace and special characters.

    Args:
        text: Input text

    Returns:
        Cleaned text
    """
    if not text:
        return ""

    # Remove multiple spaces
    text = re.sub(r' +', ' ', text)

    # Remove multiple newlines (keep max 2)
    text = re.sub(r'\n{3,}', '\n\n', text)

    # Remove tabs
    text = text.replace('\t', ' ')

    # Remove zero-width spaces and other invisible characters
    text = re.sub(r'[\u200b\u200c\u200d\ufeff]', '', text)

    # Strip leading/trailing whitespace
    text = text.strip()

    return text


def normalize_text(text: str) -> str:
    """
    Normalize text for search/comparison.

    - Convert to lowercase
    - Remove special characters
    - Remove extra whitespace

    Args:
        text: Input text

    Returns:
        Normalized text
    """
    if not text:
        return ""

    # Convert to lowercase
    text = text.lower()

    # Remove special characters (keep letters, numbers, spaces)
    text = re.sub(r'[^а-яёa-z0-9\s]', '', text)

    # Remove multiple spaces
    text = re.sub(r'\s+', ' ', text)

    # Strip
    text = text.strip()

    return text


def extract_numbers(text: str) -> list[str]:
    """
    Extract all numbers from text.

    Args:
        text: Input text

    Returns:
        List of numbers as strings
    """
    return re.findall(r'\d+', text)


def truncate_text(text: str, max_length: int, suffix: str = "...") -> str:
    """
    Truncate text to maximum length.

    Args:
        text: Input text
        max_length: Maximum length
        suffix: Suffix to add if truncated

    Returns:
        Truncated text
    """
    if len(text) <= max_length:
        return text

    return text[:max_length - len(suffix)] + suffix
