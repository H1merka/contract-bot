"""
Start and Help Command Handlers
"""

import asyncio
import logging
from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler

from src.bot.states import WAITING_FOR_ORG
from src.rag.llm import get_llm

logger = logging.getLogger(__name__)


# ============================================================================
# EXIT INTENT CACHE - Avoid repeated AI calls for same phrases
# ============================================================================

_exit_intent_cache = {}  # {phrase: bool}
_CACHE_MAX_SIZE = 50


# ============================================================================
# EXIT KEYWORDS - Phrases that trigger conversation exit
# ============================================================================

EXIT_KEYWORDS = {
    # Russian exit phrases
    'выход', 'выйти', 'выхожу', 'выйду',
    'отмена', 'отменить', 'отмени', 'отменяю',
    'стоп', 'хватит', 'достаточно', 'всё',
    'закончить', 'завершить', 'конец', 'завершаю',
    'назад', 'вернуться', 'сброс',
    'прекратить', 'остановить',
    # English exit phrases (for convenience)
    'exit', 'quit', 'stop', 'cancel', 'back',
}


def is_exit_phrase(text: str) -> bool:
    """
    Check if user message is an exit phrase (keyword-based, fast).

    DEPRECATED: Use is_exit_phrase_smart() for AI-enhanced detection.

    Uses keyword matching to instantly detect exit intent without AI calls.
    Provides immediate response for better UX.

    Args:
        text: User's message text

    Returns:
        True if text matches exit keyword, False otherwise

    Examples:
        >>> is_exit_phrase("выход")
        True
        >>> is_exit_phrase("ОТМЕНА!")
        True
        >>> is_exit_phrase("какие условия оплаты?")
        False
    """
    if not text:
        return False

    # Normalize: lowercase, strip whitespace and punctuation
    normalized = text.lower().strip().rstrip('!.?,:;')

    # Check if normalized text is in EXIT_KEYWORDS
    return normalized in EXIT_KEYWORDS


async def classify_exit_intent(text: str) -> bool:
    """
    Classify exit intent using Gemini AI for short unknown phrases.

    This is called only when:
    1. Phrase is NOT in EXIT_KEYWORDS
    2. Phrase is short (≤3 words)

    Uses minimal prompt (~80 tokens) for cost efficiency.

    Args:
        text: User's message text

    Returns:
        True if AI classifies as exit intent, False otherwise

    Examples:
        >>> await classify_exit_intent("хочу выйти")
        True
        >>> await classify_exit_intent("дай выйти")
        True
        >>> await classify_exit_intent("какие условия")
        False
    """
    # Check cache first
    cache_key = text.lower().strip()
    if cache_key in _exit_intent_cache:
        logger.debug(f"Exit intent cache HIT for '{text}': {_exit_intent_cache[cache_key]}")
        return _exit_intent_cache[cache_key]

    # Minimal prompt for cost efficiency (~80 tokens)
    prompt = f"""Определи намерение: EXIT или QUERY

Текст: "{text}"

EXIT = попытка выйти из диалога (выйти, закончить, хватит, надоело, прекрати)
QUERY = вопрос или запрос (условия, сумма, срок, дата, документ)

Ответ (одно слово):"""

    try:
        # Get LLM instance
        llm = get_llm()

        # Call AI with timeout (max 3 seconds)
        result = await asyncio.wait_for(
            llm.ainvoke(prompt),
            timeout=3.0
        )

        # Parse result - extract content from AIMessage object
        # LangChain returns AIMessage, not string
        result_text = result.content if hasattr(result, 'content') else str(result)
        intent = result_text.strip().upper()
        is_exit = intent.startswith("EXIT")

        # Cache result (with LRU eviction if needed)
        if len(_exit_intent_cache) >= _CACHE_MAX_SIZE:
            # Simple FIFO eviction (remove first item)
            _exit_intent_cache.pop(next(iter(_exit_intent_cache)))

        _exit_intent_cache[cache_key] = is_exit

        logger.info(
            f"✅ AI classified '{text}' as {'EXIT' if is_exit else 'QUERY'} "
            f"(raw response: '{result_text[:50]}')"
        )

        return is_exit

    except asyncio.TimeoutError:
        logger.warning(
            f"AI classification timeout (>3s) for '{text}', "
            "assuming QUERY (safe fallback)"
        )
        # Cache negative result to avoid repeated timeouts
        _exit_intent_cache[cache_key] = False
        return False

    except Exception as e:
        logger.error(
            f"AI classification failed for '{text}': {e}, "
            "assuming QUERY (safe fallback)"
        )
        # Cache negative result to avoid repeated errors
        _exit_intent_cache[cache_key] = False
        return False


async def is_exit_phrase_smart(text: str) -> bool:
    """
    Smart exit detection with hybrid approach (keywords + AI).

    Algorithm:
    1. Fast keyword check (0ms) - covers ~95% of cases
    2. For short unknown phrases (≤3 words) - AI classification (~1-2s)
    3. For long phrases (>3 words) - treat as regular query

    This provides:
    - Instant response for common exit phrases
    - AI-enhanced detection for edge cases like "хочу выйти"
    - No false positives on long queries

    Args:
        text: User's message text

    Returns:
        True if user wants to exit (keywords or AI classified), False otherwise

    Examples:
        >>> await is_exit_phrase_smart("выход")
        True  # 0ms - keyword match

        >>> await is_exit_phrase_smart("хочу выйти")
        True  # 1-2s - AI classification

        >>> await is_exit_phrase_smart("какие условия оплаты по договору")
        False  # 0ms - long phrase, skip AI

        >>> await is_exit_phrase_smart("надоело")
        True  # 0ms - keyword match
    """
    if not text:
        return False

    # Step 1: Fast keyword check (instant, covers 95% of cases)
    normalized = text.lower().strip().rstrip('!.?,:;')
    if normalized in EXIT_KEYWORDS:
        logger.debug(f"Exit detected via keyword: '{text}'")
        return True

    # Step 2: Count words to decide if AI classification is needed
    words = text.split()
    word_count = len(words)

    # For short phrases (≤3 words) - use AI to catch edge cases
    if word_count <= 3:
        logger.debug(
            f"Short phrase ({word_count} words) not in keywords, "
            f"using AI: '{text}'"
        )
        return await classify_exit_intent(text)

    # Step 3: Long phrases (>3 words) - likely a query, not exit intent
    logger.debug(
        f"Long phrase ({word_count} words), treating as query: '{text}'"
    )
    return False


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

📋 Как работать со мной:
1. Напишите название организации
2. Я найду её в базе и покажу варианты
3. Вы выберете нужную организацию
4. Задайте вопрос о договоре с этой организацией

🔧 Основные команды:
/help - полная справка по всем командам
/org - выбрать другую организацию
/cancel - отменить текущий диалог

💡 Для выхода из диалога также можно написать:
   выход, отмена, стоп, закончить

Начнём? Напишите название организации:"""

    await update.message.reply_text(welcome_text)
    return WAITING_FOR_ORG


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handle /help command.

    Shows all available commands categorized by role (user vs admin).
    """
    from src.config import settings

    user = update.effective_user
    is_admin = settings.is_admin(user.id)

    # Basic user commands (always shown)
    help_text = """📖 Справка по командам

👤 Команды для пользователей:
/start - начать работу с ботом
/help - показать эту справку
/org - выбрать другую организацию
/cancel - отменить текущий диалог

💡 Для выхода из диалога также можно написать:
   выход, отмена, стоп, закончить, назад

📝 Примеры вопросов:
• Какие условия оплаты?
• Какой срок действия договора?
• Есть ли дополнительные соглашения?
• Какая сумма договора?
• Какие услуги предоставляются?"""

    # Add admin commands if user is admin
    if is_admin:
        help_text += """

🔐 Команды администратора:

📊 Индексация:
/reindex - полная переиндексация всех включенных реестров
/status - статус текущей индексации

📋 Управление реестрами:
/list_sheets - список всех доступных реестров
/enable_sheet <название> - включить реестр для индексации
/disable_sheet <название> - отключить реестр
/sheet_info <название> - информация о реестре
/sheet_stats - статистика по всем реестрам

🔍 Диагностика:
/debug - информация о векторной базе Qdrant
/debug_org <организация> - диагностика по организации
/reset - сброс векторной базы (только для экстренных случаев)"""

    await update.message.reply_text(help_text)


async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /cancel command."""
    await update.message.reply_text(
        "Диалог отменён. Напишите /start для начала новой сессии."
    )
    return ConversationHandler.END
