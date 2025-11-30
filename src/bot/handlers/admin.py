"""
Admin Command Handlers
"""

import logging
import asyncio
from telegram import Update
from telegram.ext import ContextTypes

from src.config import settings
from src.bot.keyboards import create_admin_confirmation_keyboard
from src.indexing.pipeline import run_full_indexing
from src.database.connection import reset_database
from src.vector_store.client import reset_collections

logger = logging.getLogger(__name__)


def is_admin(user_id: int) -> bool:
    """Check if user is admin."""
    return settings.is_admin(user_id)


async def cmd_reindex(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handle /reindex command (admin only).

    Triggers full reindexing of all contracts.
    """
    user_id = update.effective_user.id

    if not is_admin(user_id):
        await update.message.reply_text("У вас нет прав для этой команды.")
        return

    logger.info(f"Admin {user_id} triggered reindexing")

    status_msg = await update.message.reply_text(
        "Начинаю переиндексацию всех договоров...\n"
        "Это может занять несколько минут."
    )

    try:
        # Run indexing in background
        result = await run_full_indexing(trigger="manual")

        if result["status"] == "completed":
            await status_msg.edit_text(
                f"Индексация завершена!\n\n"
                f"Обработано договоров: {result['processed_contracts']}/{result['total_contracts']}\n"
                f"Ошибок: {result['errors']}\n"
                f"Время: {result['duration_seconds']:.1f} сек"
            )
        else:
            await status_msg.edit_text(
                f"Индексация завершилась с ошибкой:\n{result.get('error', 'Unknown error')}"
            )

    except Exception as e:
        logger.error(f"Reindexing failed: {e}", exc_info=True)
        await status_msg.edit_text(
            f"Ошибка при индексации: {e}"
        )


async def cmd_reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handle /reset command (admin only).

    Shows confirmation keyboard.
    """
    user_id = update.effective_user.id

    if not is_admin(user_id):
        await update.message.reply_text("У вас нет прав для этой команды.")
        return

    keyboard = create_admin_confirmation_keyboard("reset")
    await update.message.reply_text(
        "⚠️ ВНИМАНИЕ! Это удалит ВСЕ данные:\n"
        "• Все организации\n"
        "• Все договоры\n"
        "• Все векторные индексы\n\n"
        "Вы уверены?",
        reply_markup=keyboard
    )


async def handle_reset_confirm(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> None:
    """
    Handle reset confirmation callback.
    """
    query = update.callback_query
    await query.answer()

    user_id = update.effective_user.id

    if not is_admin(user_id):
        await query.edit_message_text("У вас нет прав для этой команды.")
        return

    if query.data == "reset_cancel":
        await query.edit_message_text("Сброс отменён.")
        return

    if query.data == "reset_confirm":
        logger.warning(f"Admin {user_id} triggered database reset")

        await query.edit_message_text("Выполняю сброс данных...")

        try:
            # Reset database
            await reset_database()

            # Reset vector collections
            await reset_collections()

            await query.edit_message_text(
                "Данные успешно сброшены.\n\n"
                "Используйте /reindex для повторной индексации."
            )

        except Exception as e:
            logger.error(f"Reset failed: {e}", exc_info=True)
            await query.edit_message_text(
                f"Ошибка при сбросе данных: {e}"
            )
