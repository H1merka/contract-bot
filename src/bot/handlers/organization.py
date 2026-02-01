"""
Organization Selection Handlers
"""

import logging
from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler

from src.bot.states import WAITING_FOR_ORG, CONFIRMING_ORG, WAITING_FOR_QUESTION
from src.bot.keyboards import (
    create_organization_selection_keyboard,
    format_organization_list,
    create_cancel_only_keyboard
)
from src.bot.handlers.start import is_exit_phrase_smart
from src.database.connection import get_session
from src.database.repository import OrganizationRepository, ContractRepository
from src.rag.embeddings import get_embeddings
from src.vector_store.search import search_organization

logger = logging.getLogger(__name__)


async def cmd_select_org(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /org command to select new organization."""
    await update.message.reply_text(
        "Хорошо, давайте выберем организацию. Напишите её название:"
    )
    return WAITING_FOR_ORG


async def handle_organization_input(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> int:
    """
    Handle user input with organization name.

    Performs semantic search and shows results.
    Falls back to SQL search if vector search fails.
    """
    query = update.message.text.strip()
    logger.info(f"Organization search query: {query}")

    # Check if user wants to exit conversation (keywords + AI for short phrases)
    if await is_exit_phrase_smart(query):
        await update.message.reply_text(
            "Диалог отменён. Напишите /start для начала новой сессии."
        )
        logger.info(f"User {update.effective_user.id} exited via phrase: {query}")
        return ConversationHandler.END

    await update.message.reply_text("Ищу организацию...")

    matches = []

    try:
        # Try vector search first
        embeddings = get_embeddings()
        query_embedding = await embeddings.aembed_query(query)

        raw_matches = await search_organization(
            query_vector=query_embedding,
            top_k=5,
            score_threshold=0.2  # Lowered from 0.3 for better recall
        )

        # ✅ Filter out organizations with no active contracts
        matches = []
        if raw_matches:
            async for session in get_session():
                for match in raw_matches:
                    org_id = match["organization_id"]

                    # Check if organization has active contracts
                    has_active_contracts = await OrganizationRepository.has_active_contracts(
                        session, org_id
                    )

                    if has_active_contracts:
                        matches.append(match)
                    else:
                        logger.debug(
                            f"Filtered out organization {match['canonical_name']} "
                            f"(ID: {org_id}): no active contracts"
                        )

        if matches:
            logger.info(
                f"Found {len(matches)} organizations via vector search for query '{query}': "
                f"{[(m['canonical_name'], m['score']) for m in matches]}"
            )
        else:
            logger.warning(
                f"Vector search returned no results for query '{query}', trying SQL fallback"
            )

    except Exception as e:
        logger.error(f"Vector search failed: {e}, falling back to SQL search")

    # Fallback to SQL search if vector search failed or returned no results
    if not matches:
        try:
            async for session in get_session():
                sql_results = await OrganizationRepository.search_by_alias(
                    session,
                    query,
                    limit=5
                )

                # Convert SQL results to match vector search format
                for org in sql_results:
                    matches.append({
                        "organization_id": org.id,
                        "canonical_name": org.canonical_name,
                        "aliases": [],
                        "score": 0.8  # Fake score for SQL results
                    })

                if matches:
                    logger.info(
                        f"Found {len(matches)} organizations via SQL fallback for query '{query}': "
                        f"{[m['canonical_name'] for m in matches]}"
                    )

        except Exception as e:
            logger.error(f"SQL fallback search also failed: {e}", exc_info=True)

    # Show results or error message
    if not matches:
        await update.message.reply_text(
            f"Организация «{query}» не найдена.\n\n"
            "Попробуйте другое название или проверьте, "
            "что данные проиндексированы командой /reindex"
        )
        return WAITING_FOR_ORG

    # Enrich matches with sheet information
    async for session in get_session():
        for match in matches:
            org_id = match["organization_id"]
            sheets = await ContractRepository.get_sheets_for_organization(session, org_id)
            match["sheets"] = sheets

    # Save matches to user context for selection by number
    context.user_data["org_candidates"] = matches

    # Show results as formatted text list
    formatted_list = format_organization_list(matches)
    cancel_keyboard = create_cancel_only_keyboard()

    await update.message.reply_text(
        formatted_list,
        reply_markup=cancel_keyboard
    )

    return CONFIRMING_ORG


async def handle_org_number_input(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> int:
    """
    Handle organization selection by number input.

    User enters a number (1-5) to select organization from the list,
    or 0 to cancel. This is used with text-based organization lists.
    """
    user_input = update.message.text.strip()
    user_id = update.effective_user.id

    # Check if user wants to exit via phrase
    if await is_exit_phrase_smart(user_input):
        await update.message.reply_text(
            "Диалог отменён. Напишите /start для начала новой сессии."
        )
        logger.info(f"User {user_id} exited via phrase: {user_input}")
        return ConversationHandler.END

    # Validate numeric input
    try:
        choice = int(user_input)
    except ValueError:
        await update.message.reply_text(
            "Пожалуйста, введите номер организации (число) или 0 для отмены."
        )
        return CONFIRMING_ORG

    # Handle cancel (0)
    if choice == 0:
        await update.message.reply_text(
            "Поиск отменён. Напишите название организации:"
        )
        # Clear candidates from context
        context.user_data.pop("org_candidates", None)
        return WAITING_FOR_ORG

    # Get candidates from context
    candidates = context.user_data.get("org_candidates", [])

    if not candidates:
        await update.message.reply_text(
            "Список организаций устарел. Пожалуйста, начните поиск заново."
        )
        return WAITING_FOR_ORG

    # Validate choice range
    if choice < 1 or choice > len(candidates):
        await update.message.reply_text(
            f"Неверный номер. Введите число от 1 до {len(candidates)} или 0 для отмены."
        )
        return CONFIRMING_ORG

    # Get selected organization (1-indexed to 0-indexed)
    selected = candidates[choice - 1]
    org_id = selected["organization_id"]

    # Get full organization data from database
    async for session in get_session():
        org = await OrganizationRepository.get_organization_by_id(
            session,
            org_id,
            load_contracts=True
        )

        if not org:
            await update.message.reply_text("Организация не найдена в базе данных.")
            return WAITING_FOR_ORG

        # Save to context
        context.user_data["organization_id"] = org.id
        context.user_data["organization_name"] = org.canonical_name

        # Clear candidates from context
        context.user_data.pop("org_candidates", None)

        contracts_count = len(org.contracts)

        await update.message.reply_text(
            f"✅ Выбрана организация:\n{org.canonical_name}\n\n"
            f"📂 Договоров в базе: {contracts_count}\n\n"
            "Теперь можете задавать вопросы о договорах с этой организацией."
        )

        logger.info(
            f"User {user_id} selected org {org.id} (choice #{choice})"
        )

        return WAITING_FOR_QUESTION


async def handle_org_selection(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> int:
    """
    Handle organization selection from inline keyboard callback (Cancel button).

    This handler is now primarily used for the Cancel button in the
    cancel-only keyboard shown with text-based organization lists.
    """
    query = update.callback_query
    await query.answer()

    if query.data == "org_cancel":
        await query.message.reply_text("Поиск отменён. Напишите название организации:")
        # Clear candidates from context
        context.user_data.pop("org_candidates", None)
        return WAITING_FOR_ORG

    # Legacy support: handle old-style org_<id> callbacks if any exist
    # Extract organization ID
    try:
        org_id = int(query.data.split("_")[1])
    except (IndexError, ValueError):
        await query.message.reply_text("Ошибка обработки выбора.")
        return WAITING_FOR_ORG

    # Get organization from database
    async for session in get_session():
        org = await OrganizationRepository.get_organization_by_id(
            session,
            org_id,
            load_contracts=True
        )

        if not org:
            await query.message.reply_text("Организация не найдена.")
            return WAITING_FOR_ORG

        # Save to context
        context.user_data["organization_id"] = org.id
        context.user_data["organization_name"] = org.canonical_name

        # Clear candidates from context
        context.user_data.pop("org_candidates", None)

        contracts_count = len(org.contracts)

        await query.message.reply_text(
            f"✅ Выбрана организация:\n{org.canonical_name}\n\n"
            f"📂 Договоров в базе: {contracts_count}\n\n"
            "Теперь можете задавать вопросы о договорах с этой организацией."
        )

        logger.info(
            f"User {update.effective_user.id} selected org {org.id} (via callback)"
        )

        return WAITING_FOR_QUESTION
