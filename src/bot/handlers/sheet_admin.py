"""
Sheet Administration Commands

Telegram bot commands for managing multiple Google Sheets.

Commands:
- /list_sheets - Show all sheets with their status
- /enable_sheet - Enable a sheet for indexing
- /disable_sheet - Disable a sheet
- /sheet_info - Get detailed information about a sheet
- /sheet_stats - Statistics for all sheets
- /reindex_sheet - Reindex a specific sheet
"""

import logging
from telegram import Update
from telegram.ext import ContextTypes

from src.config import settings
from src.database.repository import SheetMetadataRepository
from src.indexing.multi_sheet_indexer import MultiSheetIndexer

logger = logging.getLogger(__name__)


async def cmd_list_sheets(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    List all configured sheets with their status.

    Usage: /list_sheets
    """
    user_id = update.effective_user.id

    if not settings.is_admin(user_id):
        await update.message.reply_text("❌ Эта команда доступна только администраторам.")
        return

    await update.message.reply_text("📊 Загружаю информацию о реестрах...")

    try:
        # Get all configured sheets
        all_sheets = settings.GOOGLE_SHEETS_CONFIG

        if not all_sheets:
            await update.message.reply_text("⚠️ Реестры не настроены.")
            return

        # Group by status
        enabled_sheets = []
        disabled_sheets = []

        for sheet_name, config in all_sheets.items():
            if config.get("enabled", False):
                enabled_sheets.append((sheet_name, config))
            else:
                disabled_sheets.append((sheet_name, config))

        # Build message (без Markdown разметки для избежания ошибок парсинга)
        message_lines = ["📋 КОНФИГУРАЦИЯ GOOGLE SHEETS\n"]

        # Enabled sheets
        if enabled_sheets:
            message_lines.append(f"✅ Включено ({len(enabled_sheets)}):\n")
            for sheet_name, config in enabled_sheets:
                sheet_type = config.get("sheet_type", "universal")
                message_lines.append(f"  • {sheet_name} ({sheet_type})")
            message_lines.append("")

        # Disabled sheets
        if disabled_sheets:
            message_lines.append(f"⚪ Отключено ({len(disabled_sheets)}):\n")
            for sheet_name, config in disabled_sheets[:10]:  # Show max 10
                sheet_type = config.get("sheet_type", "unknown")
                message_lines.append(f"  • {sheet_name} (тип: {sheet_type})")

            if len(disabled_sheets) > 10:
                message_lines.append(f"  ... и еще {len(disabled_sheets) - 10}")

        message_lines.append(
            f"\n💡 Используйте /enable_sheet \"Название\" для включения реестра\n"
            f"💡 Используйте /disable_sheet \"Название\" для отключения реестра"
        )

        await update.message.reply_text("\n".join(message_lines))

    except Exception as e:
        logger.error(f"Error in cmd_list_sheets: {e}")
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")


async def cmd_enable_sheet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Enable a sheet for indexing.

    Usage: /enable_sheet "Sheet Name"
    """
    user_id = update.effective_user.id

    if not settings.is_admin(user_id):
        await update.message.reply_text("❌ Эта команда доступна только администраторам.")
        return

    # Get sheet name from arguments
    if not context.args:
        await update.message.reply_text(
            "⚠️ Пожалуйста, укажите название реестра.\n"
            "Использование: /enable_sheet \"Название реестра\"\n\n"
            "Используйте /list_sheets для просмотра всех доступных реестров."
        )
        return

    sheet_name = " ".join(context.args).strip('"')

    # Check if sheet exists in configuration
    sheet_config = settings.get_sheet_config(sheet_name)

    if not sheet_config:
        await update.message.reply_text(
            f"❌ Реестр '{sheet_name}' не найден в конфигурации.\n"
            f"Используйте /list_sheets для просмотра доступных реестров."
        )
        return

    # Check if already enabled
    if sheet_config.get("enabled", False):
        await update.message.reply_text(
            f"ℹ️ Реестр '{sheet_name}' уже включен."
        )
        return

    # Enable the sheet
    try:
        await update.message.reply_text(
            f"🔄 Включаю реестр '{sheet_name}'...\n"
            f"Это позволит индексировать все данные из этого реестра."
        )

        settings.enable_sheet(sheet_name)

        # Index the sheet
        # Note: Actual indexing logic would go here
        # For now, just confirm
        await update.message.reply_text(
            f"✅ Реестр '{sheet_name}' включен!\n\n"
            f"💡 Используйте /reindex для начала индексации этого реестра.\n"
            f"💡 Используйте /sheet_info \"{sheet_name}\" для подробной информации."
        )

    except Exception as e:
        logger.error(f"Error enabling sheet '{sheet_name}': {e}")
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")


async def cmd_disable_sheet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Disable a sheet from indexing.

    Usage: /disable_sheet "Sheet Name"
    """
    user_id = update.effective_user.id

    if not settings.is_admin(user_id):
        await update.message.reply_text("❌ Эта команда доступна только администраторам.")
        return

    if not context.args:
        await update.message.reply_text(
            "⚠️ Пожалуйста, укажите название реестра.\n"
            "Использование: /disable_sheet \"Название реестра\""
        )
        return

    sheet_name = " ".join(context.args).strip('"')

    # Check if sheet exists
    sheet_config = settings.get_sheet_config(sheet_name)

    if not sheet_config:
        await update.message.reply_text(
            f"❌ Реестр '{sheet_name}' не найден в конфигурации."
        )
        return

    # Check if already disabled
    if not sheet_config.get("enabled", False):
        await update.message.reply_text(
            f"ℹ️ Реестр '{sheet_name}' уже отключен."
        )
        return

    # Disable the sheet
    try:
        settings.disable_sheet(sheet_name)

        await update.message.reply_text(
            f"⚪ Реестр '{sheet_name}' отключен.\n\n"
            f"ℹ️ Данные из этого реестра останутся в базе данных, "
            f"но реестр не будет обновляться при переиндексации.\n\n"
            f"💡 Используйте /enable_sheet \"{sheet_name}\" для повторного включения."
        )

    except Exception as e:
        logger.error(f"Error disabling sheet '{sheet_name}': {e}")
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")


async def cmd_sheet_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Show statistics for all sheets.

    Usage: /sheet_stats
    """
    user_id = update.effective_user.id

    if not settings.is_admin(user_id):
        await update.message.reply_text("❌ Эта команда доступна только администраторам.")
        return

    await update.message.reply_text("📊 Вычисляю статистику...")

    try:
        all_sheets = settings.GOOGLE_SHEETS_CONFIG
        enabled_count = len(settings.get_enabled_sheets())
        disabled_count = len(all_sheets) - enabled_count

        message_lines = [
            "📊 СТАТИСТИКА РЕЕСТРОВ\n",
            f"Всего реестров: {len(all_sheets)}",
            f"Включено: {enabled_count}",
            f"Отключено: {disabled_count}\n",
        ]

        # Group by type
        type_counts = {}
        for sheet_name, config in all_sheets.items():
            sheet_type = config.get("sheet_type", "unknown")
            type_counts[sheet_type] = type_counts.get(sheet_type, 0) + 1

        message_lines.append("По типам:")
        for sheet_type, count in sorted(type_counts.items()):
            message_lines.append(f"  • {sheet_type}: {count}")

        message_lines.append(
            f"\n💡 Используйте /list_sheets для просмотра всех реестров\n"
            f"💡 Используйте /sheet_info \"Название\" для подробной информации"
        )

        await update.message.reply_text("\n".join(message_lines))

    except Exception as e:
        logger.error(f"Error in cmd_sheet_stats: {e}")
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")


async def cmd_sheet_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Get detailed information about a specific sheet.

    Usage: /sheet_info "Sheet Name"
    """
    user_id = update.effective_user.id

    if not settings.is_admin(user_id):
        await update.message.reply_text("❌ Эта команда доступна только администраторам.")
        return

    if not context.args:
        await update.message.reply_text(
            "⚠️ Пожалуйста, укажите название реестра.\n"
            "Использование: /sheet_info \"Название реестра\""
        )
        return

    sheet_name = " ".join(context.args).strip('"')

    # Get sheet configuration
    sheet_config = settings.get_sheet_config(sheet_name)

    if not sheet_config:
        await update.message.reply_text(
            f"❌ Реестр '{sheet_name}' не найден.\n"
            f"Используйте /list_sheets для просмотра доступных реестров."
        )
        return

    try:
        # Build info message
        status = "✅ Включен" if sheet_config.get("enabled") else "⚪ Отключен"
        sheet_type = sheet_config.get("sheet_type", "unknown")

        message_lines = [
            f"📄 ИНФОРМАЦИЯ О РЕЕСТРЕ\n",
            f"Название: {sheet_name}",
            f"Статус: {status}",
            f"Тип: {sheet_type}\n",
        ]

        # Add metadata if available (placeholder)
        message_lines.append(
            f"\n💡 Используйте /enable_sheet \"{sheet_name}\" для включения\n"
            f"💡 Используйте /reindex для переиндексации"
        )

        await update.message.reply_text("\n".join(message_lines))

    except Exception as e:
        logger.error(f"Error in cmd_sheet_info: {e}")
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")


async def cmd_reindex_sheet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Reindex a specific sheet.

    Usage: /reindex_sheet "Sheet Name"
    """
    user_id = update.effective_user.id

    if not settings.is_admin(user_id):
        await update.message.reply_text("❌ Эта команда доступна только администраторам.")
        return

    if not context.args:
        await update.message.reply_text(
            "⚠️ Пожалуйста, укажите название реестра.\n"
            "Использование: /reindex_sheet \"Название реестра\"\n\n"
            "Пример: /reindex_sheet Client C"
        )
        return

    sheet_name = " ".join(context.args).strip('"')

    # Check if sheet exists in config
    sheet_config = settings.get_sheet_config(sheet_name)

    if not sheet_config:
        await update.message.reply_text(
            f"❌ Реестр '{sheet_name}' не найден в конфигурации.\n"
            f"Используйте /list_sheets для просмотра доступных реестров."
        )
        return

    if not sheet_config.get("enabled"):
        await update.message.reply_text(
            f"⚠️ Реестр '{sheet_name}' отключен.\n"
            f"Сначала включите его: /enable_sheet \"{sheet_name}\""
        )
        return

    try:
        # Send starting message
        status_message = await update.message.reply_text(
            f"🔄 Запуск индексации реестра '{sheet_name}'...\n"
            f"Это может занять некоторое время."
        )

        # Import and run indexer
        from datetime import datetime
        from src.database.connection import get_session
        from src.indexing.multi_sheet_indexer import MultiSheetIndexer

        start_time = datetime.now()

        async for session in get_session():
            indexer = MultiSheetIndexer(session)
            result = await indexer.index_single_sheet(sheet_name)
            break

        duration = (datetime.now() - start_time).total_seconds()

        # Format result message
        if result.get("status") == "success":
            indexed_count = result.get("indexed_count", 0)
            await status_message.edit_text(
                f"✅ Индексация реестра '{sheet_name}' завершена!\n\n"
                f"📊 Проиндексировано: {indexed_count} записей\n"
                f"⏱ Время: {duration:.1f} сек"
            )
        else:
            error = result.get("error", "Неизвестная ошибка")
            await status_message.edit_text(
                f"❌ Ошибка индексации реестра '{sheet_name}':\n{error}"
            )

        logger.info(f"Reindex sheet '{sheet_name}' completed: {result}")

    except Exception as e:
        logger.error(f"Error in cmd_reindex_sheet: {e}", exc_info=True)
        await update.message.reply_text(f"❌ Ошибка: {str(e)}")
