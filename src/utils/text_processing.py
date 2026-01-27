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


def smart_wrap_text(
    text: str,
    max_line_length: int = 32,
    max_lines: int = 3,
    suffix: str = "..."
) -> str:
    """
    Smart text wrapping with word preservation for Telegram buttons.

    Splits long text into multiple lines without breaking words.
    Perfect for displaying long organization names in inline keyboards.

    Args:
        text: Input text to wrap
        max_line_length: Maximum characters per line (default: 32 for mobile)
        max_lines: Maximum number of lines (default: 3)
        suffix: Suffix to add if text exceeds max_lines

    Returns:
        Text with newline separators, ready for Telegram button display

    Examples:
        >>> smart_wrap_text("ООО Очень длинное название компании", 20)
        "ООО Очень длинное\\nназвание компании"

        >>> smart_wrap_text("Short name", 32)
        "Short name"
    """
    if not text:
        return ""

    # If text fits in one line, return as-is
    if len(text) <= max_line_length:
        return text

    words = text.split()
    lines = []
    current_line = []
    current_length = 0

    for word in words:
        # Check if adding this word exceeds line length
        word_length = len(word)
        space_length = 1 if current_line else 0

        if current_length + space_length + word_length <= max_line_length:
            # Word fits in current line
            current_line.append(word)
            current_length += space_length + word_length
        else:
            # Current line is full, start new line
            if current_line:
                lines.append(' '.join(current_line))

            # Check if we've reached max lines
            if len(lines) >= max_lines:
                break

            # Start new line with current word
            current_line = [word]
            current_length = word_length

    # Add remaining words to last line
    if current_line and len(lines) < max_lines:
        lines.append(' '.join(current_line))

    # Join lines with newline
    result = '\n'.join(lines)

    # If we didn't fit all words, add suffix to last line
    if len(words) > sum(len(line.split()) for line in lines):
        if lines:
            last_line = lines[-1]
            # Remove suffix space if last line would be too long
            if len(last_line) + len(suffix) > max_line_length + 3:
                # Truncate last line to make room for suffix
                last_line = last_line[:max_line_length - len(suffix)] + suffix
                lines[-1] = last_line
            else:
                lines[-1] = last_line + suffix
        result = '\n'.join(lines)

    return result


def format_multiline_text(
    text: str,
    max_line_length: int = 50,
    indent: str = "   "
) -> str:
    """
    Format long text for display in Telegram messages with proper line wrapping.

    Unlike smart_wrap_text() which was designed for InlineKeyboardButton
    (which doesn't support multiline), this function creates properly
    formatted multiline text for Telegram message content.

    Args:
        text: Input text to format
        max_line_length: Maximum characters per line (default: 50)
        indent: Indentation for continuation lines (default: 3 spaces)

    Returns:
        Formatted multiline text with indentation

    Examples:
        >>> format_multiline_text("Общество с ограниченной ответственностью", 30)
        "Общество с ограниченной\\n   ответственностью"

        >>> format_multiline_text("Short text", 50)
        "Short text"
    """
    if not text:
        return ""

    # If text fits in one line, return as-is
    if len(text) <= max_line_length:
        return text

    words = text.split()
    lines = []
    current_line = []
    current_length = 0
    is_first_line = True

    for word in words:
        word_length = len(word)
        space_length = 1 if current_line else 0

        # For continuation lines, account for indent
        line_max = max_line_length if is_first_line else max_line_length - len(indent)

        if current_length + space_length + word_length <= line_max:
            # Word fits in current line
            current_line.append(word)
            current_length += space_length + word_length
        else:
            # Current line is full, start new line
            if current_line:
                lines.append(' '.join(current_line))
                is_first_line = False

            # Start new line with current word
            current_line = [word]
            current_length = word_length

    # Add remaining words to last line
    if current_line:
        lines.append(' '.join(current_line))

    # Add indentation to continuation lines
    formatted_lines = [lines[0]] if lines else []
    for line in lines[1:]:
        formatted_lines.append(indent + line)

    return '\n'.join(formatted_lines)
