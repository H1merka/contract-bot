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
from src.vector_store.client import reset_collections, debug_qdrant_client, get_all_collections_info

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


async def cmd_debug(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handle /debug command (admin only).

    Shows Qdrant client debug information and collections status.
    """
    user_id = update.effective_user.id

    if not is_admin(user_id):
        await update.message.reply_text("У вас нет прав для этой команды.")
        return

    logger.info(f"Admin {user_id} requested debug info")

    await update.message.reply_text("Собираю информацию о Qdrant...")

    try:
        # Get debug info
        debug_info = debug_qdrant_client()

        if "error" in debug_info:
            await update.message.reply_text(
                f"Ошибка при получении debug информации:\n{debug_info['error']}"
            )
            return

        # Get collections info
        collections_info = get_all_collections_info()

        # Format message
        message = f"🔍 Qdrant Debug Info\n\n"
        message += f"Client Type: {debug_info['client_type']}\n"
        message += f"Methods Count: {debug_info['all_methods_count']}\n\n"

        message += f"Critical Methods:\n"
        for method, available in debug_info['available_methods'].items():
            status = "✅" if available else "❌"
            message += f"  {status} {method}\n"

        message += f"\n📊 Collections ({collections_info.get('total_collections', 0)}):\n"
        for coll in collections_info.get('collections', []):
            if "error" in coll:
                message += f"  ❌ {coll.get('name', 'unknown')}: {coll['error']}\n"
            else:
                message += f"  • {coll['name']}\n"
                message += f"    Points: {coll.get('points_count', 0)}\n"
                message += f"    Vectors: {coll.get('vectors_count', 0)}\n"
                message += f"    Status: {coll.get('status', 'unknown')}\n"

        await update.message.reply_text(message)

    except Exception as e:
        logger.error(f"Debug command failed: {e}", exc_info=True)
        await update.message.reply_text(
            f"Ошибка при выполнении debug: {e}"
        )
