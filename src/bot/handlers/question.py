"""
Question Answering Handler
"""

import logging
from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler

from src.bot.states import WAITING_FOR_QUESTION
from src.bot.handlers.start import is_exit_phrase_smart
from src.rag.chain import get_rag_answer, is_list_query, get_contracts_list

logger = logging.getLogger(__name__)


async def handle_question(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> int:
    """
    Handle user question about contract.

    Retrieves relevant contract chunks and generates answer using RAG.
    """
    question = update.message.text.strip()
    user_id = update.effective_user.id

    # Check if user wants to exit conversation (keywords + AI for short phrases)
    if await is_exit_phrase_smart(question):
        await update.message.reply_text(
            "Диалог отменён. Напишите /start для начала новой сессии."
        )
        logger.info(f"User {user_id} exited via phrase: {question}")
        return ConversationHandler.END

    # Get selected organization from context
    org_id = context.user_data.get("organization_id")
    org_name = context.user_data.get("organization_name")

    if not org_id or not org_name:
        await update.message.reply_text(
            "Организация не выбрана. Используйте /org для выбора организации."
        )
        return WAITING_FOR_QUESTION

    logger.info(
        f"User {user_id} asked about org {org_id}: {question[:100]}"
    )

    # Check if user is asking for a list of all contracts
    if is_list_query(question):
        logger.info(f"User {user_id} requested contract list for org {org_id}")
        thinking_msg = await update.message.reply_text(
            "Загружаю список договоров..."
        )
        try:
            answer = await get_contracts_list(
                organization_id=org_id,
                organization_name=org_name
            )
            await thinking_msg.edit_text(answer)
            logger.info(f"Contract list sent to user {user_id}")
        except Exception as e:
            logger.error(f"Failed to get contracts list: {e}", exc_info=True)
            await thinking_msg.edit_text(
                "Произошла ошибка при получении списка договоров."
            )
        return WAITING_FOR_QUESTION

    # Send "thinking" message
    thinking_msg = await update.message.reply_text(
        "Ищу информацию в договорах..."
    )

    try:
        # Get RAG answer
        answer = await get_rag_answer(
            question=question,
            organization_id=org_id,
            organization_name=org_name
        )

        # Send answer
        await thinking_msg.edit_text(answer)

        logger.info(f"Answer sent to user {user_id}")

    except Exception as e:
        logger.error(f"Failed to answer question: {e}", exc_info=True)
        await thinking_msg.edit_text(
            "Произошла ошибка при поиске ответа. Попробуйте переформулировать вопрос."
        )

    return WAITING_FOR_QUESTION
