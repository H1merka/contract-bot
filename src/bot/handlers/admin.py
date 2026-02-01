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
from src.database.admin_manager import get_admin_manager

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
                f"Обработано договоров: {result.get('processed_contracts', 0)}/{result.get('total_contracts', 0)}\n"
                f"Ошибок: {result.get('errors', 0)}\n"
                f"Время: {result.get('duration_seconds', 0):.1f} сек"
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


async def cmd_debug_org(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handle /debug_org <название> command (admin only).

    Shows detailed diagnostic information about organization search:
    - Database presence
    - Qdrant indexing status
    - Aliases
    - Vector search results
    - SQL search results
    """
    user_id = update.effective_user.id

    if not is_admin(user_id):
        await update.message.reply_text("У вас нет прав для этой команды.")
        return

    # Parse arguments
    if not context.args:
        await update.message.reply_text(
            "Использование: /debug_org <название организации>\n\n"
            "Пример: /debug_org ООО Посейдон"
        )
        return

    org_query = " ".join(context.args)
    logger.info(f"Admin {user_id} requested debug for organization: {org_query}")

    status_msg = await update.message.reply_text(
        f"Диагностика организации: {org_query}\n"
        "Собираю информацию..."
    )

    try:
        from src.database.connection import get_session
        from src.database.repository import OrganizationRepository
        from src.rag.embeddings import get_embeddings
        from src.vector_store.search import search_organization

        message = f"🔍 Диагностика: {org_query}\n\n"

        # 1. Check database
        message += "1️⃣ Поиск в БД (SQLite):\n"
        async for session in get_session():
            db_orgs = await OrganizationRepository.search_by_alias(
                session,
                org_query,
                limit=5
            )

            if db_orgs:
                message += f"   ✅ Найдено {len(db_orgs)} организаций:\n"
                for org in db_orgs:
                    # Get aliases
                    org_with_aliases = await OrganizationRepository.get_organization_by_id(
                        session,
                        org.id,
                        load_aliases=True
                    )
                    aliases_count = len(org_with_aliases.aliases) if org_with_aliases.aliases else 0
                    message += f"      • {org.canonical_name} (ID: {org.id}, алиасов: {aliases_count})\n"

                    # Show first 3 aliases
                    if org_with_aliases.aliases:
                        for alias in org_with_aliases.aliases[:3]:
                            message += f"        - {alias.alias}\n"
                        if len(org_with_aliases.aliases) > 3:
                            message += f"        ... и еще {len(org_with_aliases.aliases) - 3}\n"
            else:
                message += "   ❌ Не найдено в БД\n"

        message += "\n"

        # 2. Check vector search
        message += "2️⃣ Поиск в Qdrant (Vector DB):\n"
        try:
            embeddings = get_embeddings()
            query_embedding = await embeddings.aembed_query(org_query)

            # Try with different thresholds
            for threshold in [0.5, 0.3, 0.2, 0.1]:
                matches = await search_organization(
                    query_vector=query_embedding,
                    top_k=3,
                    score_threshold=threshold
                )

                if matches:
                    message += f"   Threshold {threshold}: ✅ Найдено {len(matches)}:\n"
                    for match in matches:
                        message += f"      • {match['canonical_name']} (score: {match['score']:.3f})\n"
                    break
            else:
                message += "   ❌ Не найдено даже с threshold=0.1\n"

        except Exception as e:
            message += f"   ❌ Ошибка: {e}\n"

        message += "\n"

        # 3. Recommendations
        message += "📋 Рекомендации:\n"
        if not db_orgs:
            message += "   • Организации нет в БД - запустите /reindex\n"
        elif not matches:
            message += "   • Организация есть в БД, но не в Qdrant\n"
            message += "   • Запустите /reindex для переиндексации\n"
        elif matches and matches[0].get('score', 0) < 0.3:
            message += "   • Низкая релевантность поиска (score < 0.3)\n"
            message += "   • Возможно, проблема с генерацией алиасов\n"
        else:
            message += "   ✅ Организация корректно проиндексирована\n"

        await status_msg.edit_text(message)

    except Exception as e:
        logger.error(f"Debug org command failed: {e}", exc_info=True)
        await status_msg.edit_text(
            f"Ошибка при диагностике организации:\n{e}"
        )


async def cmd_make_me_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handle /make_me_admin command.

    Allows any user to add themselves as a runtime administrator.
    This is useful for self-service admin onboarding.

    Runtime administrators have access to all bot commands (same as static admins from .env).
    They are stored in data/runtime_admins.json and persist across restarts.
    """
    user = update.effective_user
    user_id = user.id
    username = user.username or user.first_name

    logger.info(f"User {user_id} ({username}) requested admin privileges")

    # Check if already admin (static or runtime)
    if settings.is_admin(user_id):
        await update.message.reply_text(
            "Вы уже являетесь администратором! 🎉\n\n"
            "Доступны все команды администратора:\n"
            "/help - полный список команд"
        )
        return

    # Add user as runtime admin
    admin_manager = get_admin_manager()
    was_added = admin_manager.add_admin(user_id)

    if was_added:
        logger.info(f"✅ User {user_id} ({username}) added as runtime admin")
        await update.message.reply_text(
            f"Поздравляю, {user.first_name}! 🎉\n\n"
            "Вы успешно добавлены в список администраторов.\n\n"
            "Теперь вам доступны команды администратора:\n"
            "• /reindex - переиндексация договоров\n"
            "• /list_sheets - список реестров\n"
            "• /sheet_stats - статистика\n"
            "• /debug - диагностика системы\n\n"
            "Используйте /help для полного списка команд."
        )
    else:
        # This should not happen (already checked above), but just in case
        logger.warning(f"User {user_id} tried to become admin but was already in runtime list")
        await update.message.reply_text(
            "Вы уже являетесь администратором."
        )
