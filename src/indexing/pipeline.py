"""
Indexing Pipeline Orchestrator

Coordinates the full indexing process:
1. Fetch contracts from Google Sheets
2. Extract full text from Google Docs
3. Generate organization aliases
4. Chunk documents
5. Generate embeddings
6. Index in vector database
"""

import logging
import asyncio
from typing import Optional
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.database.connection import get_session
from src.database.repository import (
    OrganizationRepository,
    ContractRepository,
    IndexingLogRepository
)
from src.google_api.sheets import get_all_contracts
from src.google_api.docs import extract_document_text
from src.indexing.chunker import LegalDocumentChunker
from src.indexing.alias_generator import AliasGenerator
from src.rag.embeddings import get_embeddings
from src.vector_store.search import index_organization, index_contract_chunks

logger = logging.getLogger(__name__)


async def run_full_indexing(trigger: str = "manual") -> dict:
    """
    Run full reindexing of all contracts.

    Args:
        trigger: Trigger source (manual, webhook, scheduled)

    Returns:
        Dictionary with indexing results
    """
    logger.info(f"Starting full reindexing (trigger: {trigger})")
    start_time = datetime.now()

    # Create indexing log
    async for session in get_session():
        log = await IndexingLogRepository.create_log(session, trigger=trigger)
        log_id = log.id

    total_contracts = 0
    processed_contracts = 0
    total_chunks = 0
    errors = []

    try:
        # Step 1: Fetch contracts from Google Sheets
        logger.info("Fetching contracts from Google Sheets...")
        contracts_data = await get_all_contracts()
        total_contracts = len(contracts_data)

        logger.info(f"Found {total_contracts} contracts in spreadsheet")

        # Update log
        async for session in get_session():
            await IndexingLogRepository.update_log(
                session,
                log_id,
                status="running",
                total_rows=total_contracts
            )

        # Step 2: Process each contract
        for contract_data in contracts_data:
            try:
                await index_single_contract(contract_data)
                processed_contracts += 1

                # Update progress every 10 contracts
                if processed_contracts % 10 == 0:
                    async for session in get_session():
                        await IndexingLogRepository.update_log(
                            session,
                            log_id,
                            status="running",
                            processed_rows=processed_contracts
                        )
                    logger.info(
                        f"Progress: {processed_contracts}/{total_contracts} contracts"
                    )

            except Exception as e:
                error_msg = f"Failed to index contract {contract_data.get('contract_number')}: {e}"
                logger.error(error_msg)
                errors.append(error_msg)

        # Step 3: Finalize
        duration = (datetime.now() - start_time).total_seconds()

        # Update log as completed
        async for session in get_session():
            await IndexingLogRepository.update_log(
                session,
                log_id,
                status="completed",
                processed_rows=processed_contracts,
                errors=str(errors) if errors else None
            )

        result = {
            "status": "completed",
            "total_contracts": total_contracts,
            "processed_contracts": processed_contracts,
            "errors": len(errors),
            "duration_seconds": duration
        }

        logger.info(
            f"Indexing completed: {processed_contracts}/{total_contracts} "
            f"contracts in {duration:.1f}s"
        )

        return result

    except Exception as e:
        logger.error(f"Indexing failed: {e}", exc_info=True)

        # Update log as failed
        async for session in get_session():
            await IndexingLogRepository.update_log(
                session,
                log_id,
                status="failed",
                errors=str(e)
            )

        return {
            "status": "failed",
            "error": str(e)
        }


async def index_single_contract(contract_data: dict) -> bool:
    """
    Index a single contract.

    Args:
        contract_data: Contract data from Google Sheets

    Returns:
        True if successful, False otherwise
    """
    org_name = contract_data["organization_name"]
    contract_number = contract_data["contract_number"]

    logger.debug(f"Indexing contract {contract_number} for {org_name}")

    async for session in get_session():
        # Step 1: Get or create organization
        org = await OrganizationRepository.get_organization_by_name(session, org_name)

        if not org:
            # Create new organization
            org = await OrganizationRepository.create_organization(
                session,
                canonical_name=org_name,
                responsible_person=contract_data.get("responsible_person")
            )

            # Generate and add aliases
            alias_gen = AliasGenerator()
            aliases = alias_gen.generate_aliases(org_name)
            await OrganizationRepository.add_aliases(session, org.id, aliases)

            # Index organization in vector store
            embeddings = get_embeddings()
            org_text = f"{org_name} {' '.join([a[0] for a in aliases])}"
            org_embedding = await embeddings.aembed_query(org_text)

            await index_organization(
                organization_id=org.id,
                canonical_name=org_name,
                aliases=[a[0] for a in aliases],
                embedding=org_embedding,
                responsible_person=contract_data.get("responsible_person")
            )

        # Step 2: Create or update contract in database
        existing_contract = await ContractRepository.get_contract_by_number(
            session,
            contract_number
        )

        if not existing_contract:
            contract = await ContractRepository.create_contract(
                session,
                organization_id=org.id,
                contract_number=contract_number,
                document_type=contract_data.get("document_type"),
                contract_date=contract_data.get("contract_date"),
                parent_contract_number=contract_data.get("parent_contract_number"),
                service_type=contract_data.get("service_type"),
                status=contract_data.get("status"),
                carrier=contract_data.get("carrier"),
                amount=contract_data.get("amount"),
                google_doc_url=contract_data.get("google_doc_url"),
                validity_period=contract_data.get("validity_period"),
                prolongation=contract_data.get("prolongation"),
                folder_source=contract_data.get("folder_source"),
                scan_url=contract_data.get("scan_url"),
                signing_date=contract_data.get("signing_date"),
                comments=contract_data.get("comments"),
                project=contract_data.get("project"),
                spreadsheet_row_id=contract_data.get("spreadsheet_row_id")
            )
        else:
            contract = existing_contract

        # Step 3: Extract full text from Google Doc (if URL provided)
        doc_url = contract_data.get("google_doc_url")
        if doc_url and not contract.full_text_extracted:
            full_text = await extract_document_text(doc_url)
            if full_text:
                await ContractRepository.update_contract_text(
                    session,
                    contract.id,
                    full_text
                )
            else:
                logger.warning(f"Failed to extract text for {contract_number}")
                full_text = None
        else:
            full_text = contract.full_text

        # Step 4: Chunk and index document
        if full_text and not contract.chunks_indexed:
            chunker = LegalDocumentChunker()
            chunks = chunker.chunk_document(full_text, contract_number)

            if chunks:
                # Add metadata to chunks
                for chunk in chunks:
                    chunk.update({
                        "organization_id": org.id,
                        "organization_name": org_name,
                        "contract_id": contract.id,
                        "document_type": contract_data.get("document_type"),
                        "parent_contract_number": contract_data.get("parent_contract_number")
                    })

                # Generate embeddings
                embeddings = get_embeddings()
                chunk_texts = [c["text"] for c in chunks]
                chunk_embeddings = await embeddings.aembed_documents(chunk_texts)

                # Index in vector store
                indexed_count = await index_contract_chunks(chunks, chunk_embeddings)

                if indexed_count > 0:
                    await ContractRepository.mark_contract_indexed(session, contract.id)
                    logger.info(
                        f"Indexed {indexed_count} chunks for contract {contract_number}"
                    )

        return True
