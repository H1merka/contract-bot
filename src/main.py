"""
Main Application Entry Point

Initializes and runs the Telegram bot with all services.
"""

import asyncio
import logging
import os
import sys
import warnings
from pathlib import Path

from telegram import Update, BotCommand
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ConversationHandler,
    filters
)

from src.config import settings
from src.bot.handlers import start, organization, question, admin, sheet_admin
from src.bot.states import WAITING_FOR_ORG, WAITING_FOR_QUESTION, CONFIRMING_ORG
from src.database.connection import init_database, close_database
from src.vector_store.client import get_qdrant_client, init_collections, close_qdrant_client
from src.webhooks.server import get_webhook_server
from src.utils.logging import setup_logging

logger = logging.getLogger(__name__)


async def post_init(application: Application) -> None:
    """
    Initialize services after bot starts.

    This is called automatically by python-telegram-bot.
    """
    logger.info("Initializing services...")

    # Initialize SQLite database
    await init_database()
    logger.info("SQLite database initialized")

    # Initialize Qdrant client (embedded or server mode based on settings)
    get_qdrant_client()
    await init_collections()
    if settings.QDRANT_MODE == "server":
        logger.info(
            f"Qdrant initialized (server mode: {settings.QDRANT_HOST}:{settings.QDRANT_PORT})"
        )
    else:
        logger.info(
            f"Qdrant initialized (embedded mode, storage: {settings.QDRANT_STORAGE_PATH})"
        )

    # Start webhook server if enabled
    if settings.ENABLE_WEBHOOKS:
        webhook_server = get_webhook_server()
        asyncio.create_task(webhook_server.start())
        logger.info(f"Webhook server started on port {settings.WEBHOOK_PORT}")
    else:
        logger.info("Webhook server disabled (ENABLE_WEBHOOKS=false)")

    # Set bot commands for Menu Button
    commands = [
        BotCommand("start", "Начать работу с ботом"),
        BotCommand("org", "Выбрать организацию"),
        BotCommand("help", "Справка по командам"),
        BotCommand("cancel", "Отменить текущее действие"),
    ]
    await application.bot.set_my_commands(commands)
    logger.info(f"Bot menu commands set: {len(commands)} commands")

    logger.info("All services initialized successfully")


async def post_shutdown(application: Application) -> None:
    """
    Cleanup on shutdown.

    This is called automatically by python-telegram-bot.
    """
    logger.info("Shutting down...")

    # Stop webhook server if running
    if settings.ENABLE_WEBHOOKS:
        webhook_server = get_webhook_server()
        await webhook_server.stop()

    close_qdrant_client()
    await close_database()

    logger.info("Shutdown complete")


async def error_handler(update: Update, context) -> None:
    """
    Handle uncaught errors in handlers.

    Args:
        update: Telegram update that caused the error
        context: Bot context with error information
    """
    logger.error(f"Exception while handling update: {context.error}", exc_info=context.error)

    if update and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "⚠️ Произошла ошибка при обработке запроса. "
                "Пожалуйста, попробуйте позже или обратитесь к администратору."
            )
        except Exception as e:
            logger.error(f"Failed to send error message: {e}")


def main():
    """
    Main function to run the bot.
    """
    # =========================================================================
    # Suppress non-critical warnings
    # =========================================================================
    # Suppress Pydantic ArbitraryTypeWarning from third-party libraries
    warnings.filterwarnings(
        "ignore",
        category=UserWarning,
        message=".*is not a Python type.*"
    )

    # =========================================================================
    # CRITICAL FIX FOR SYSTEMD: Set event loop policy
    # =========================================================================
    # This prevents deadlocks when running under systemd
    if sys.platform == 'win32':
        # Windows-specific policy
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    else:
        # Unix: use default policy but ensure it's set
        asyncio.set_event_loop_policy(asyncio.DefaultEventLoopPolicy())

    # =========================================================================
    # CRITICAL FIX FOR SYSTEMD: Ensure working directory is correct
    # =========================================================================
    # Change to project root to ensure .env file is found
    project_root = Path(__file__).parent.parent
    os.chdir(project_root)
    logger.info(f"Working directory: {os.getcwd()}")

    # Setup logging
    setup_logging(log_level="INFO")  # INFO level for production
    logger.info("Starting Contract RAG Telegram Bot...")
    logger.info(f"Bot version: 1.1.0")
    logger.info(f"Python Telegram Bot: Async mode")
    logger.info(f"Python version: {sys.version}")
    logger.info(f"Event loop policy: {asyncio.get_event_loop_policy().__class__.__name__}")

    # Create application
    application = (
        Application.builder()
        .token(settings.TELEGRAM_BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    # Conversation handler for main flow
    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler("start", start.cmd_start),
            CommandHandler("org", organization.cmd_select_org),
            MessageHandler(
                filters.TEXT & ~filters.COMMAND,
                organization.handle_organization_input
            )
        ],
        states={
            WAITING_FOR_ORG: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    organization.handle_organization_input
                )
            ],
            CONFIRMING_ORG: [
                # Handle text input (number selection or exit phrases)
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    organization.handle_org_number_input
                ),
                # Handle callback from Cancel button
                CallbackQueryHandler(
                    organization.handle_org_selection,
                    pattern=r"^org_"
                )
            ],
            WAITING_FOR_QUESTION: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    question.handle_question
                ),
                CommandHandler("org", organization.cmd_select_org)
            ]
        },
        fallbacks=[
            CommandHandler("cancel", start.cmd_cancel),
            CommandHandler("help", start.cmd_help)
        ],
        per_user=True,
        per_chat=True,
        per_message=False  # FIXED: Allows all handler types (Command, Message, Callback)
    )

    # Add handlers
    application.add_handler(conv_handler)

    # Admin commands (outside conversation)
    application.add_handler(CommandHandler("reindex", admin.cmd_reindex))
    application.add_handler(CommandHandler("reset", admin.cmd_reset))
    application.add_handler(CommandHandler("make_me_admin", admin.cmd_make_me_admin))
    application.add_handler(
        CallbackQueryHandler(admin.handle_reset_confirm, pattern=r"^reset_")
    )

    # Multi-sheet admin commands
    application.add_handler(CommandHandler("list_sheets", sheet_admin.cmd_list_sheets))
    application.add_handler(CommandHandler("enable_sheet", sheet_admin.cmd_enable_sheet))
    application.add_handler(CommandHandler("disable_sheet", sheet_admin.cmd_disable_sheet))
    application.add_handler(CommandHandler("sheet_info", sheet_admin.cmd_sheet_info))
    application.add_handler(CommandHandler("reindex_sheet", sheet_admin.cmd_reindex_sheet))

    # Error handler
    application.add_error_handler(error_handler)

    logger.info("Bot is running. Press Ctrl+C to stop.")
    logger.info("Starting polling...")

    # Run bot with polling
    try:
        logger.debug("Calling run_polling()...")
        application.run_polling(
            allowed_updates=Update.ALL_TYPES,
            drop_pending_updates=True,
            poll_interval=1.0,  # Check for updates every second
            timeout=30  # Request timeout
        )
        logger.info("Polling stopped normally")
    except KeyboardInterrupt:
        logger.info("Received interrupt signal, shutting down gracefully...")
    except Exception as e:
        logger.error(f"Fatal error in main loop: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()
