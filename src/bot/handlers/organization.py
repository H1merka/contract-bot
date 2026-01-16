"""
Organization Selection Handlers
"""

import logging
from telegram import Update
from telegram.ext import ContextTypes

from src.bot.states import WAITING_FOR_ORG, CONFIRMING_ORG, WAITING_FOR_QUESTION
from src.bot.keyboards import create_organization_selection_keyboard
from src.database.connection import get_session
from src.database.repository import OrganizationRepository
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

    # Show results
    keyboard = create_organization_selection_keyboard(matches)
    await update.message.reply_text(
        f"Найдено организаций: {len(matches)}\n"
        "Выберите нужную:",
        reply_markup=keyboard
    )

    return CONFIRMING_ORG


async def handle_org_selection(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> int:
    """
    Handle organization selection from inline keyboard.
    """
    query = update.callback_query
    await query.answer()

    if query.data == "org_cancel":
        await query.edit_message_text("Поиск отменён. Напишите название организации:")
        return WAITING_FOR_ORG

    # Extract organization ID
    try:
        org_id = int(query.data.split("_")[1])
    except (IndexError, ValueError):
        await query.edit_message_text("Ошибка обработки выбора.")
        return WAITING_FOR_ORG

    # Get organization from database
    async for session in get_session():
        org = await OrganizationRepository.get_organization_by_id(
            session,
            org_id,
            load_contracts=True
        )

        if not org:
            await query.edit_message_text("Организация не найдена.")
            return WAITING_FOR_ORG

        # Save to context
        context.user_data["organization_id"] = org.id
        context.user_data["organization_name"] = org.canonical_name

        contracts_count = len(org.contracts)

        await query.edit_message_text(
            f"Выбрана организация: {org.canonical_name}\n"
            f"Договоров в базе: {contracts_count}\n\n"
            "Теперь можете задавать вопросы о договорах с этой организацией."
        )

        logger.info(
            f"User {update.effective_user.id} selected org {org.id}"
        )

        return WAITING_FOR_QUESTION
