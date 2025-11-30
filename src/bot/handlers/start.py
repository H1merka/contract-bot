"""
Start and Help Command Handlers
"""

import logging
from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler

from src.bot.states import WAITING_FOR_ORG

logger = logging.getLogger(__name__)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Handle /start command.

    Args:
        update: Telegram update
        context: Bot context

    Returns:
        Conversation state
    """
    user = update.effective_user
    logger.info(f"User {user.id} started conversation")

    welcome_text = f"""Привет, {user.first_name}!

Я бот для работы с договорами. Могу помочь найти информацию в договорах с вашими клиентами.

Как работать со мной:
1. Напишите название организации
2. Я найду её в базе и покажу варианты
3. Вы выберете нужную организацию
4. Задайте вопрос о договоре с этой организацией

Команды:
/help - показать эту справку
/org - выбрать другую организацию
/cancel - отменить текущий диалог

Начнём? Напишите название организации:"""

    await update.message.reply_text(welcome_text)
    return WAITING_FOR_ORG


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command."""
    help_text = """Доступные команды:

/start - начать работу с ботом
/help - показать эту справку
/org - выбрать другую организацию
/cancel - отменить текущий диалог

Примеры вопросов:
• Какие условия оплаты?
• Какой срок действия договора?
• Есть ли дополнительные соглашения?
• Какая сумма договора?
• Какие услуги предоставляются?"""

    await update.message.reply_text(help_text)


async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /cancel command."""
    await update.message.reply_text(
        "Диалог отменён. Напишите /start для начала новой сессии."
    )
    return ConversationHandler.END
