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

    Args:
        chunks: List of chunk dictionaries from vector search

    Returns:
        Formatted context string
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

        # Format chunk
        formatted.append(f"{source}\n{chunk['text']}")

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
