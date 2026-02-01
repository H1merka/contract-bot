"""
Telegram Keyboards

Inline and reply keyboards for bot interaction.
"""

from typing import List
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from src.utils.text_processing import smart_wrap_text, format_multiline_text


def create_organization_selection_keyboard(
    organizations: List[dict],
    max_buttons: int = 5
) -> InlineKeyboardMarkup:
    """
    Create inline keyboard for organization selection.

    Args:
        organizations: List of organization dictionaries
        max_buttons: Maximum number of buttons to show

    Returns:
        InlineKeyboardMarkup
    """
    keyboard = []

    for org in organizations[:max_buttons]:
        org_id = org["organization_id"]
        name = org["canonical_name"]
        score = org.get("score", 0)

        # Use smart wrapping for long names (preserves words)
        # Max 32 chars per line, max 3 lines for mobile readability
        display_name = smart_wrap_text(
            text=name,
            max_line_length=32,
            max_lines=3
        )

        # Add relevance indicator on the last line
        display_name = f"{display_name} [{score:.2f}]"

        keyboard.append([
            InlineKeyboardButton(
                text=display_name,
                callback_data=f"org_{org_id}"
            )
        ])

    # Add cancel button
    keyboard.append([
        InlineKeyboardButton(
            text="Отмена",
            callback_data="org_cancel"
        )
    ])

    return InlineKeyboardMarkup(keyboard)


def create_admin_confirmation_keyboard(action: str) -> InlineKeyboardMarkup:
    """
    Create confirmation keyboard for admin actions.

    Args:
        action: Action to confirm (e.g., "reset", "reindex")

    Returns:
        InlineKeyboardMarkup
    """
    keyboard = [
        [
            InlineKeyboardButton(
                text="Да, подтверждаю",
                callback_data=f"{action}_confirm"
            )
        ],
        [
            InlineKeyboardButton(
                text="Отмена",
                callback_data=f"{action}_cancel"
            )
        ]
    ]

    return InlineKeyboardMarkup(keyboard)


def format_organization_list(organizations: List[dict], max_items: int = 5) -> str:
    """
    Format organizations as a numbered text list for Telegram message.

    This function creates a readable numbered list of organizations with
    proper multiline formatting for long names. Unlike InlineKeyboardButton
    which doesn't support multiline text, this formats text for message content.

    Args:
        organizations: List of organization dictionaries with keys:
                      - organization_id: int
                      - canonical_name: str
                      - score: float (optional)
                      - sheets: List[dict] (optional) - list of {"sheet_name": str, "count": int}
        max_items: Maximum number of organizations to include (default: 5)

    Returns:
        Formatted text string ready for Telegram message

    Example output:
        Найдено организаций: 2

        1️⃣ Общество с ограниченной ответственностью
           Ломбард «Голд Кредо»
           📊 Релевантность: 0.85
           📋 Contract Registry 2024 (3), Internal Registry 2024 (1)

        2️⃣ ООО "Рога и Копыта"
           📊 Релевантность: 0.75
           📋 Contract Registry 2025 (2)

        Введите номер (1-2) или 0 для отмены:
    """
    if not organizations:
        return "Организации не найдены."

    count = min(len(organizations), max_items)
    lines = [f"Найдено организаций: {count}\n"]

    # Number emojis for better visibility
    number_emojis = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣"]

    for idx, org in enumerate(organizations[:max_items]):
        name = org["canonical_name"]
        score = org.get("score", 0.0)
        sheets = org.get("sheets", [])

        # Format organization name with proper line wrapping
        formatted_name = format_multiline_text(name, max_line_length=50)

        # Build organization entry
        emoji = number_emojis[idx] if idx < len(number_emojis) else f"{idx + 1}."
        org_text = f"{emoji} {formatted_name}\n   📊 Релевантность: {score:.2f}"

        # Add sheets information if available
        if sheets:
            sheets_str = ", ".join([f"{s['sheet_name']} ({s['count']})" for s in sheets])
            org_text += f"\n   📋 {sheets_str}"

        org_text += "\n"
        lines.append(org_text)

    # Add instruction
    lines.append(f"Введите номер (1-{count}) или 0 для отмены:")

    return "\n".join(lines)


def create_cancel_only_keyboard() -> InlineKeyboardMarkup:
    """
    Create inline keyboard with only Cancel button.

    Used in combination with text-based selection lists to provide
    a convenient way to cancel without typing.

    Returns:
        InlineKeyboardMarkup with single "Отмена" button
    """
    keyboard = [
        [
            InlineKeyboardButton(
                text="Отмена",
                callback_data="org_cancel"
            )
        ]
    ]

    return InlineKeyboardMarkup(keyboard)
