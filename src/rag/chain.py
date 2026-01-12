"""
RAG Chain Implementation

Assembles retrieval and generation pipeline for question answering.
"""

import logging
from typing import List, Dict

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from src.rag.llm import get_llm
from src.rag.prompts import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE
from src.rag.embeddings import get_embeddings
from src.vector_store.search import search_contract_chunks

logger = logging.getLogger(__name__)


def format_chunks(chunks: List[Dict]) -> str:
    """
    Format retrieved chunks for LLM context.

    Includes metadata from Google Sheets for better answers.

    Args:
        chunks: List of chunk dictionaries from vector search

    Returns:
        Formatted context string with metadata
    """
    if not chunks:
        return "Релевантная информация не найдена."

    formatted = []
    for i, chunk in enumerate(chunks, 1):
        # Build source reference
        source = f"[{chunk.get('document_type', 'Документ')} №{chunk['contract_number']}]"

        # Add section hint if available
        if chunk.get('section_hint'):
            source += f" ({chunk['section_hint']})"

        # Add relevance score for debugging (can be removed in production)
        # source += f" [релевантность: {chunk['score']:.2f}]"

        # ✅ Build metadata block from Google Sheets fields
        metadata_lines = []

        if chunk.get('contract_date'):
            metadata_lines.append(f"Дата договора: {chunk['contract_date']}")

        if chunk.get('amount') is not None:
            # Format amount with thousands separator
            amount_str = f"{chunk['amount']:,.2f}".replace(',', ' ')
            metadata_lines.append(f"Сумма: {amount_str} руб.")

        if chunk.get('status'):
            metadata_lines.append(f"Статус: {chunk['status']}")

        if chunk.get('validity_period'):
            metadata_lines.append(f"Срок действия: {chunk['validity_period']}")

        if chunk.get('signing_date'):
            metadata_lines.append(f"Дата подписания: {chunk['signing_date']}")

        if chunk.get('service_type'):
            metadata_lines.append(f"Вид услуг: {chunk['service_type']}")

        if chunk.get('carrier'):
            metadata_lines.append(f"Носитель: {chunk['carrier']}")

        if chunk.get('prolongation'):
            metadata_lines.append(f"Пролонгация: {chunk['prolongation']}")

        if chunk.get('responsible_person'):
            metadata_lines.append(f"Ответственный: {chunk['responsible_person']}")

        if chunk.get('folder_source'):
            metadata_lines.append(f"Папка/Источник: {chunk['folder_source']}")

        if chunk.get('project'):
            metadata_lines.append(f"Проект: {chunk['project']}")

        if chunk.get('deadline_extension'):
            metadata_lines.append(f"Перенос сроков: {chunk['deadline_extension']}")

        if chunk.get('comments'):
            # Truncate comments if too long (keep first 150 chars)
            comments_text = chunk['comments']
            if len(comments_text) > 150:
                comments_text = comments_text[:150] + "..."
            metadata_lines.append(f"Комментарии: {comments_text}")

        # Combine source + metadata + text
        chunk_parts = [source]

        if metadata_lines:
            metadata_block = "Метаданные: " + " | ".join(metadata_lines)
            chunk_parts.append(metadata_block)

        chunk_parts.append(chunk['text'])

        formatted.append("\n".join(chunk_parts))

    return "\n\n---\n\n".join(formatted)


async def get_rag_answer(
    question: str,
    organization_id: int,
    organization_name: str,
    top_k: int = 7
) -> str:
    """
    Get RAG answer for a question about specific organization's contracts.

    Args:
        question: User's question
        organization_id: Organization ID for filtering
        organization_name: Organization name for context
        top_k: Number of chunks to retrieve

    Returns:
        Generated answer with source references
    """
    logger.info(f"RAG query for org {organization_id}: {question[:100]}")

    try:
        # Get embeddings instance
        embeddings = get_embeddings()

        # Embed question
        question_embedding = await embeddings.aembed_query(question)

        # Retrieve relevant chunks
        chunks = await search_contract_chunks(
            query_vector=question_embedding,
            organization_id=organization_id,
            top_k=top_k
        )

        if not chunks:
            return (
                f"По организации «{organization_name}» не найдено релевантной информации "
                "в договорах. Возможно, документы ещё не проиндексированы или вопрос "
                "выходит за рамки имеющихся данных."
            )

        # Format context
        context = format_chunks(chunks)

        logger.debug(f"Retrieved {len(chunks)} chunks for context")

        # Build prompt
        prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_PROMPT),
            ("human", USER_PROMPT_TEMPLATE)
        ])

        # Get LLM
        llm = get_llm()

        # Create and invoke chain
        chain = prompt | llm | StrOutputParser()

        answer = await chain.ainvoke({
            "context": context,
            "question": question,
            "organization_name": organization_name
        })

        logger.info(f"Generated answer ({len(answer)} chars)")
        return answer

    except Exception as e:
        logger.error(f"RAG answer generation failed: {e}", exc_info=True)
        return (
            "Произошла ошибка при поиске ответа. Пожалуйста, попробуйте "
            "переформулировать вопрос или обратитесь к администратору."
        )
