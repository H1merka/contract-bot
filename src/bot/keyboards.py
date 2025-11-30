"""
Telegram Keyboards

Inline and reply keyboards for bot interaction.
"""

from typing import List
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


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

        # Truncate name if too long
        if len(name) > 40:
            display_name = name[:37] + "..."
        else:
            display_name = name

        # Add relevance indicator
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
