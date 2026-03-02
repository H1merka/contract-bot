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
import signal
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
from src.google_api.docs import extract_document_text, extract_urls_from_text
from src.indexing.chunker import LegalDocumentChunker
from src.indexing.alias_generator import AliasGenerator
from src.rag.embeddings import get_embeddings
from src.vector_store.search import (
    index_organization,
    index_contract_chunks,
    delete_chunks_by_contract,
    is_organization_indexed
)

logger = logging.getLogger(__name__)

# Global lock to prevent concurrent full reindexing
_full_reindex_lock = asyncio.Lock()

# Global flag for graceful shutdown
_shutdown_requested = False
_current_indexing_log_id: Optional[int] = None


def request_shutdown(signum, frame):
    """
    Signal handler for graceful shutdown.

    Called when SIGTERM or SIGINT is received.
    """
    global _shutdown_requested
    _shutdown_requested = True
    logger.warning(f"⚠️  Shutdown signal received ({signal.Signals(signum).name}), finishing current operation...")


def check_shutdown() -> bool:
    """
    Check if shutdown was requested.

    Returns:
        True if shutdown requested
    """
    return _shutdown_requested


def create_metadata_chunk(contract_data: dict, contract_id: int, organization_name: str) -> dict:
    """
    Create a searchable chunk from contract metadata (Google Sheets fields).

    Used when google_doc_url is empty - allows RAG to answer questions
    about contract metadata (amount, status, dates, etc.).

    Args:
        contract_data: Contract data from Google Sheets
        contract_id: Database contract ID
        organization_name: Organization name

    Returns:
        Chunk dictionary with metadata text
    """
    # Собираем все доступные поля в читаемый текст
    metadata_parts = [
        f"Организация: {organization_name}",
    ]

    # Формируем номер договора с учетом автогенерации
    if contract_data.get('_is_auto_generated_number'):
        metadata_parts.append("Номер договора: не указан в источнике")
    else:
        metadata_parts.append(f"Номер договора: {contract_data.get('contract_number', 'не указан')}")

    # Добавляем опциональные поля если они заполнены
    if contract_data.get('document_type'):
        metadata_parts.append(f"Тип документа: {contract_data['document_type']}")

    if contract_data.get('contract_date'):
        metadata_parts.append(f"Дата договора: {contract_data['contract_date']}")

    if contract_data.get('amount'):
        metadata_parts.append(f"Сумма: {contract_data['amount']} руб.")

    if contract_data.get('status'):
        metadata_parts.append(f"Статус: {contract_data['status']}")

    if contract_data.get('service_type'):
        metadata_parts.append(f"Тип услуги: {contract_data['service_type']}")

    if contract_data.get('validity_period'):
        metadata_parts.append(f"Срок действия: {contract_data['validity_period']}")

    if contract_data.get('signing_date'):
        metadata_parts.append(f"Дата подписания: {contract_data['signing_date']}")

    if contract_data.get('carrier'):
        metadata_parts.append(f"Носитель: {contract_data['carrier']}")

    if contract_data.get('prolongation'):
        metadata_parts.append(f"Пролонгация: {contract_data['prolongation']}")

    if contract_data.get('responsible_person'):
        metadata_parts.append(f"Ответственный: {contract_data['responsible_person']}")

    if contract_data.get('parent_contract_number'):
        metadata_parts.append(
            f"Доп. соглашение к договору: {contract_data['parent_contract_number']}"
        )

    if contract_data.get('comments'):
        metadata_parts.append(f"Комментарии: {contract_data['comments']}")

    if contract_data.get('project'):
        metadata_parts.append(f"Проект: {contract_data['project']}")

    if contract_data.get('google_doc_url'):
        metadata_parts.append(f"Ссылка на документ: {contract_data['google_doc_url']}")

    if contract_data.get('scan_url'):
        metadata_parts.append(f"Скан: {contract_data['scan_url']}")

    # Формируем единый текст
    metadata_text = "\n".join(metadata_parts)

    # Создаем chunk с metadata
    return {
        "text": metadata_text,
        "section_hint": "Метаданные договора",
        "chunk_index": 0,
        "contract_number": contract_data.get('contract_number'),
        "is_metadata_only": True,  # Флаг что это metadata chunk
    }


async def run_full_indexing(trigger: str = "manual") -> dict:
    """
    Run full reindexing of all contracts.

    Args:
        trigger: Trigger source (manual, webhook, scheduled)

    Returns:
        Dictionary with indexing results
    """
    # ✅ Check if full reindexing is already running
    if _full_reindex_lock.locked():
        logger.warning("Full reindexing already in progress, skipping new request")
        return {
            "status": "skipped",
            "reason": "already_running",
            "message": "Another full reindexing is currently in progress"
        }

    # ✅ Acquire lock to prevent concurrent full reindexing
    async with _full_reindex_lock:
        global _current_indexing_log_id

        # Register signal handlers for graceful shutdown
        signal.signal(signal.SIGTERM, request_shutdown)
        signal.signal(signal.SIGINT, request_shutdown)

        logger.info(f"Starting full reindexing (trigger: {trigger})")
        start_time = datetime.now()

        # Create indexing log
        async for session in get_session():
            log = await IndexingLogRepository.create_log(session, trigger=trigger)
            log_id = log.id
            _current_indexing_log_id = log_id

        total_contracts = 0
        processed_contracts = 0
        total_chunks = 0
        texts_extracted = 0
        texts_failed = 0
        contracts_indexed = 0
        contracts_deleted = 0
        organizations_created = 0
        organizations_indexed = 0
        errors = []

        try:
            # Step 1: Check if multi-sheet mode is enabled
            enabled_sheets = settings.get_enabled_sheets()

            if len(enabled_sheets) > 1 or (enabled_sheets and enabled_sheets[0] != settings.GOOGLE_SHEET_NAME):
                # Multi-sheet mode: Use MultiSheetIndexer
                logger.info(f"Multi-sheet mode enabled: {len(enabled_sheets)} sheets configured")

                from src.indexing.multi_sheet_indexer import MultiSheetIndexer

                # Create indexer with session
                async for session in get_session():
                    indexer = MultiSheetIndexer(session)
                    multi_result = await indexer.index_all_enabled_sheets()

                # Extract statistics from multi-sheet result
                total_contracts = multi_result.get("total_contracts", 0)
                processed_contracts = multi_result.get("total_contracts", 0)
                contracts_indexed = multi_result.get("total_contracts", 0)

                logger.info(
                    f"✅ Multi-sheet indexing completed: "
                    f"{multi_result['indexed_sheets']}/{len(enabled_sheets)} sheets, "
                    f"{total_contracts} total contracts"
                )

                # Update log and return
                duration = (datetime.now() - start_time).total_seconds()

                async for session in get_session():
                    await IndexingLogRepository.update_log(
                        session,
                        log_id,
                        status="completed",
                        total_rows=total_contracts,
                        processed_rows=processed_contracts
                    )

                return {
                    "status": "completed",
                    "total_contracts": total_contracts,
                    "processed_contracts": processed_contracts,
                    "contracts_indexed": contracts_indexed,
                    "indexed_sheets": multi_result['indexed_sheets'],
                    "failed_sheets": multi_result.get('failed_sheets', 0),
                    "duration_seconds": duration,
                    # Добавлены недостающие ключи для совместимости с admin.py
                    "errors": multi_result.get('failed_sheets', 0),
                    "total_chunks": multi_result.get('total_chunks', 0),
                    "texts_extracted": multi_result.get('texts_extracted', 0),
                    "organizations_indexed": multi_result.get('organizations_indexed', 0)
                }

            # Step 1 (fallback): Single-sheet mode - Fetch contracts from Google Sheets
            logger.info("Single-sheet mode: Fetching contracts from Google Sheets...")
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

            # Step 1.5: Delete contracts that no longer exist in Google Sheets
            logger.info("Checking for deleted contracts...")
            current_row_ids = {
                contract_data["spreadsheet_row_id"]
                for contract_data in contracts_data
                if contract_data.get("spreadsheet_row_id")
            }
            logger.debug(f"Current sheet has {len(current_row_ids)} contracts with row IDs")

            # Get all contracts from DB with their row IDs
            async for session in get_session():
                db_contracts = await ContractRepository.get_all_contracts_with_row_ids(session)

            # Find contracts in DB that no longer exist in sheet
            deleted_row_ids = []
            deleted_contracts_info = []

            for contract_id, row_id, contract_number in db_contracts:
                if row_id and row_id not in current_row_ids:
                    deleted_row_ids.append(row_id)
                    deleted_contracts_info.append((contract_id, row_id, contract_number))

            if deleted_row_ids:
                logger.info(
                    f"Found {len(deleted_row_ids)} contracts to delete (rows no longer in sheet)"
                )
                logger.debug(f"Deleting rows: {deleted_row_ids}")

                # Import delete function
                from src.indexing.incremental import delete_contracts_by_rows

                # Delete outdated contracts
                delete_result = await delete_contracts_by_rows(deleted_row_ids)

                if delete_result.get("status") == "completed":
                    contracts_deleted = delete_result.get("deleted_count", 0)
                    logger.info(
                        f"✅ Deleted {contracts_deleted} outdated contracts: "
                        f"{[info[2] for info in deleted_contracts_info[:5]]}"
                        f"{'...' if len(deleted_contracts_info) > 5 else ''}"
                    )
                else:
                    logger.error(
                        f"Failed to delete some contracts: {delete_result.get('error', 'Unknown error')}"
                    )
            else:
                logger.info("No deleted contracts detected")

            # Step 1.6: Physically delete soft-deleted contracts (cleanup)
            logger.info("Cleaning up soft-deleted contracts...")
            soft_deleted_count = 0

            async for session in get_session():
                # Get all contracts marked as deleted
                soft_deleted_contracts = await ContractRepository.get_deleted_contracts(session)

                if soft_deleted_contracts:
                    logger.info(f"Found {len(soft_deleted_contracts)} soft-deleted contracts to physically remove")

                    for contract in soft_deleted_contracts:
                        try:
                            # Delete from vector store first
                            from src.vector_store.search import delete_chunks_by_contract
                            await delete_chunks_by_contract(contract.id)

                            # Then delete from database
                            await ContractRepository.delete_contract(session, contract.id)

                            soft_deleted_count += 1
                            logger.info(
                                f"🗑️  Physically deleted soft-deleted contract: {contract.contract_number} "
                                f"(ID: {contract.id}, deleted at: {contract.deleted_at})"
                            )
                        except Exception as e:
                            logger.error(f"Failed to physically delete contract {contract.id}: {e}")

                    logger.info(f"✅ Physically deleted {soft_deleted_count} soft-deleted contracts")
                else:
                    logger.info("No soft-deleted contracts to clean up")

            # Step 2: Process each contract
            for contract_data in contracts_data:
                try:
                    result = await index_single_contract(contract_data)
                    processed_contracts += 1

                    # Track statistics
                    if result.get("text_extracted"):
                        texts_extracted += 1
                    elif result.get("text_extraction_attempted"):
                        texts_failed += 1

                    if result.get("chunks_indexed"):
                        contracts_indexed += 1
                        total_chunks += result.get("chunks_count", 0)

                    if result.get("organization_created"):
                        organizations_created += 1

                    if result.get("organization_indexed"):
                        organizations_indexed += 1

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
                            f"Progress: {processed_contracts}/{total_contracts} contracts | "
                            f"Texts: {texts_extracted} extracted, {texts_failed} failed | "
                            f"Indexed: {contracts_indexed} contracts, {total_chunks} chunks"
                        )

                except Exception as e:
                    error_msg = f"Failed to index contract {contract_data.get('contract_number')}: {e}"
                    logger.error(error_msg)
                    errors.append(error_msg)

            # Step 2.5: Index organizations without contracts in Qdrant
            logger.info("Indexing organizations without contracts in Qdrant...")
            orgs_without_contracts_indexed = 0

            async for session in get_session():
                # Get all organizations
                all_orgs = await OrganizationRepository.get_all_organizations(session, load_aliases=True)

                for org in all_orgs:
                    # Check if org has contracts
                    org_contracts = await ContractRepository.get_contracts_by_organization(session, org.id)

                    if not org_contracts:
                        # Organization without contracts - index it in Qdrant
                        try:
                            # Check if already indexed (to avoid duplicates)
                            from src.vector_store.search import search_organization
                            alias_gen = AliasGenerator()
                            aliases_temp = alias_gen.generate_aliases(org.canonical_name)

                            # Generate embedding for search
                            embeddings = get_embeddings()
                            org_text_temp = f"{org.canonical_name} {' '.join([a[0] for a in aliases_temp])}"
                            org_embedding_temp = await embeddings.aembed_query(org_text_temp)

                            existing = await search_organization(org_embedding_temp, top_k=1, score_threshold=0.95)

                            # Only index if not found or score is low (not exact match)
                            if not existing or (existing and existing[0].get('score', 0) < 0.99):
                                alias_gen = AliasGenerator()
                                aliases = alias_gen.generate_aliases(org.canonical_name)

                                # Add missing aliases to DB if needed
                                if not org.aliases:
                                    await OrganizationRepository.add_aliases(session, org.id, aliases)

                                # ✅ Delete old organization vectors to prevent duplicates
                                from src.vector_store.search import delete_organization_vectors
                                await delete_organization_vectors(org.id)

                                # Index in Qdrant
                                embeddings = get_embeddings()
                                org_text = f"{org.canonical_name} {' '.join([a[0] for a in aliases])}"
                                org_embedding = await embeddings.aembed_query(org_text)

                                indexed = await index_organization(
                                    organization_id=org.id,
                                    canonical_name=org.canonical_name,
                                    aliases=[a[0] for a in aliases],
                                    embedding=org_embedding
                                )

                                if indexed:
                                    orgs_without_contracts_indexed += 1
                                    logger.debug(
                                        f"✅ Indexed organization without contracts: {org.canonical_name} (ID: {org.id})"
                                    )
                        except Exception as e:
                            logger.error(f"Failed to index organization {org.canonical_name}: {e}")

            if orgs_without_contracts_indexed > 0:
                logger.info(f"✅ Indexed {orgs_without_contracts_indexed} organizations without contracts in Qdrant")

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
                "texts_extracted": texts_extracted,
                "texts_failed": texts_failed,
                "contracts_indexed": contracts_indexed,
                "contracts_deleted": contracts_deleted,
                "total_chunks": total_chunks,
                "organizations_created": organizations_created,
                "organizations_indexed": organizations_indexed,
                "errors": len(errors),
                "duration_seconds": duration
            }

            logger.info(
                f"✅ Indexing completed in {duration:.1f}s:\n"
                f"   🏢 Organizations: {organizations_created} created, {organizations_indexed} indexed in Qdrant\n"
                f"   🏢 Organizations without contracts: {orgs_without_contracts_indexed} indexed in Qdrant\n"
                f"   📄 Contracts: {processed_contracts}/{total_contracts}\n"
                f"   📝 Texts extracted: {texts_extracted} (failed: {texts_failed})\n"
                f"   🔍 Indexed: {contracts_indexed} contracts with {total_chunks} chunks\n"
                f"   🗑️  Deleted: {contracts_deleted} soft-deleted, {soft_deleted_count} physically removed\n"
                f"   ⚠️  Errors: {len(errors)}"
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
        finally:
            # ✅ Handle graceful shutdown: update log if interrupted
            if _shutdown_requested and _current_indexing_log_id:
                logger.warning(f"Updating log {_current_indexing_log_id} as interrupted due to shutdown signal")
                try:
                    async for session in get_session():
                        await IndexingLogRepository.update_log(
                            session,
                            _current_indexing_log_id,
                            status="failed",
                            errors="Interrupted by shutdown signal (SIGTERM/SIGINT)",
                            processed_rows=processed_contracts
                        )
                except Exception as e:
                    logger.error(f"Failed to update log on shutdown: {e}")

            # Reset globals
            _current_indexing_log_id = None


async def index_single_contract(contract_data: dict) -> dict:
    """
    Index a single contract.

    Args:
        contract_data: Contract data from Google Sheets

    Returns:
        Dictionary with indexing results:
        - text_extracted: bool
        - text_extraction_attempted: bool
        - chunks_indexed: bool
        - chunks_count: int
    """
    org_name = contract_data["organization_name"]
    contract_number = contract_data["contract_number"]

    logger.debug(f"Indexing contract {contract_number} for {org_name}")

    result = {
        "text_extracted": False,
        "text_extraction_attempted": False,
        "chunks_indexed": False,
        "chunks_count": 0,
        "organization_created": False,
        "organization_indexed": False,
    }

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
            result["organization_created"] = True

            # Generate and add aliases
            alias_gen = AliasGenerator()
            aliases = alias_gen.generate_aliases(org_name)
            await OrganizationRepository.add_aliases(session, org.id, aliases)

            # ✅ Delete old organization vectors to prevent duplicates
            from src.vector_store.search import delete_organization_vectors
            await delete_organization_vectors(org.id)

            # Index organization in vector store
            embeddings = get_embeddings()
            org_text = f"{org_name} {' '.join([a[0] for a in aliases])}"
            org_embedding = await embeddings.aembed_query(org_text)

            indexed = await index_organization(
                organization_id=org.id,
                canonical_name=org_name,
                aliases=[a[0] for a in aliases],
                embedding=org_embedding
            )

            if indexed:
                result["organization_indexed"] = True
                logger.debug(f"✅ Indexed organization {org_name} (ID: {org.id}) in Qdrant")
        else:
            # ✅ NEW FIX: Organization exists in DB, but check if it's indexed in Qdrant
            # This fixes the issue where existing organizations may not be in vector store
            is_indexed = await is_organization_indexed(org.id)

            if not is_indexed:
                logger.info(
                    f"Organization '{org_name}' (ID: {org.id}) exists in DB but NOT in Qdrant, "
                    "indexing now..."
                )

                # Get or generate aliases
                from src.database.models import OrganizationAlias
                from sqlalchemy import select as sql_select

                alias_query = sql_select(OrganizationAlias).where(
                    OrganizationAlias.organization_id == org.id
                )
                alias_result = await session.execute(alias_query)
                existing_aliases = alias_result.scalars().all()

                if not existing_aliases:
                    # Generate new aliases
                    alias_gen = AliasGenerator()
                    aliases = alias_gen.generate_aliases(org_name)
                    await OrganizationRepository.add_aliases(session, org.id, aliases)
                    logger.debug(f"Generated {len(aliases)} aliases for {org_name}")
                else:
                    # Use existing aliases
                    aliases = [(a.alias, 1.0) for a in existing_aliases]

                # Delete old vectors (safety measure)
                from src.vector_store.search import delete_organization_vectors
                await delete_organization_vectors(org.id)

                # Index organization in vector store
                embeddings = get_embeddings()
                org_text = f"{org_name} {' '.join([a[0] for a in aliases])}"
                org_embedding = await embeddings.aembed_query(org_text)

                indexed = await index_organization(
                    organization_id=org.id,
                    canonical_name=org_name,
                    aliases=[a[0] for a in aliases],
                    embedding=org_embedding
                )

                if indexed:
                    result["organization_indexed"] = True
                    logger.info(f"✅ Indexed existing organization {org_name} (ID: {org.id}) in Qdrant")

        # Step 2: Create or update contract in database
        # ✅ FIX: Search by row_id first (most accurate), then by number+org
        # This prevents collisions when different organizations have same contract numbers
        existing_contract = None

        # Try 1: Search by spreadsheet_row_id (most reliable unique identifier)
        if contract_data.get("spreadsheet_row_id"):
            existing_contract = await ContractRepository.get_contract_by_row(
                session,
                contract_data["spreadsheet_row_id"]
            )

        # Try 2: Search by contract_number + organization_id (prevents cross-org collisions)
        if not existing_contract:
            existing_contract = await ContractRepository.get_contract_by_number_and_org(
                session,
                contract_number,
                org.id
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
                deadline_extension=contract_data.get("deadline_extension"),
                spreadsheet_row_id=contract_data.get("spreadsheet_row_id"),
                source_sheet_name=contract_data.get("source_sheet_name"),
                source_sheet_type=contract_data.get("source_sheet_type"),
                schema_version=contract_data.get("schema_version")
            )
        else:
            # ✅ UPDATE: Update all contract fields and delete old chunks
            logger.debug(f"Updating existing contract {contract_number} (ID: {existing_contract.id})")

            # Delete old chunks from vector database before re-indexing
            await delete_chunks_by_contract(existing_contract.id)

            # Prepare update data as dictionary (avoids "multiple values" error)
            update_data = {
                "organization_id": org.id,
                "contract_number": contract_number,
                "document_type": contract_data.get("document_type"),
                "contract_date": contract_data.get("contract_date"),
                "parent_contract_number": contract_data.get("parent_contract_number"),
                "service_type": contract_data.get("service_type"),
                "status": contract_data.get("status"),
                "carrier": contract_data.get("carrier"),
                "amount": contract_data.get("amount"),
                "google_doc_url": contract_data.get("google_doc_url"),
                "validity_period": contract_data.get("validity_period"),
                "prolongation": contract_data.get("prolongation"),
                "folder_source": contract_data.get("folder_source"),
                "scan_url": contract_data.get("scan_url"),
                "signing_date": contract_data.get("signing_date"),
                "comments": contract_data.get("comments"),
                "project": contract_data.get("project"),
                "deadline_extension": contract_data.get("deadline_extension"),
                "spreadsheet_row_id": contract_data.get("spreadsheet_row_id"),
                "source_sheet_name": contract_data.get("source_sheet_name"),
                "source_sheet_type": contract_data.get("source_sheet_type"),
                "schema_version": contract_data.get("schema_version"),
                # ✅ FIX: Reset is_deleted flag when updating (row reuse case)
                "is_deleted": False,
                "deleted_at": None
            }

            # Update contract with new data (this also resets indexing flags)
            contract = await ContractRepository.update_contract(
                session,
                existing_contract.id,
                update_data  # Pass as dict to use backward-compatible API
            )

        # Step 3: Extract full text from Google Doc (if URL provided)
        doc_url = contract_data.get("google_doc_url")
        if doc_url and not contract.full_text_extracted:
            result["text_extraction_attempted"] = True
            full_text = await extract_document_text(doc_url)
            if full_text:
                await ContractRepository.update_contract_text(
                    session,
                    contract.id,
                    full_text
                )
                result["text_extracted"] = True
                logger.debug(
                    f"✅ Extracted {len(full_text)} chars from {contract_number}"
                )
            else:
                logger.warning(f"❌ Failed to extract text for {contract_number}")
                full_text = None
        else:
            full_text = contract.full_text
            if full_text:
                result["text_extracted"] = True

        # Step 3.5: Extract text from documents linked in comments field
        # ✅ FIX: Always check comments for URLs, regardless of full_text_extracted flag
        # This ensures documents in comments are indexed even if main doc was already processed
        comments_text = contract_data.get("comments")
        if comments_text:
            comment_urls = extract_urls_from_text(comments_text)
            if comment_urls:
                logger.debug(
                    f"Found {len(comment_urls)} document URLs in comments for {contract_number}"
                )

                comments_extracted_texts = []
                for comment_url in comment_urls:
                    try:
                        comment_doc_text = await extract_document_text(comment_url)
                        if comment_doc_text:
                            comments_extracted_texts.append(comment_doc_text)
                            logger.debug(
                                f"✅ Extracted {len(comment_doc_text)} chars from comment URL in {contract_number}"
                            )
                        else:
                            logger.warning(
                                f"❌ Failed to extract text from comment URL in {contract_number}: {comment_url}"
                            )
                    except Exception as e:
                        logger.error(
                            f"Error extracting text from comment URL {comment_url} in {contract_number}: {e}"
                        )

                # Append extracted comment texts to main full_text
                if comments_extracted_texts:
                    additional_text = "\n\n--- Дополнительные документы из комментариев ---\n\n" + \
                                    "\n\n---\n\n".join(comments_extracted_texts)

                    if full_text:
                        # Append to existing text
                        full_text = full_text + additional_text
                    else:
                        # Use as main text if no google_doc_url text was extracted
                        full_text = additional_text

                    # ✅ Delete old chunks before updating (if contract was already indexed)
                    if contract.chunks_indexed:
                        await delete_chunks_by_contract(contract.id)
                        logger.debug(f"Deleted old chunks for {contract_number} before reindexing with comment documents")

                    # Update contract with combined text
                    await ContractRepository.update_contract_text(
                        session,
                        contract.id,
                        full_text
                    )

                    # ✅ Force reindexing by resetting the flag in the contract object
                    contract.chunks_indexed = False

                    result["text_extracted"] = True
                    logger.info(
                        f"✅ Added {len(comments_extracted_texts)} comment document(s) to {contract_number}, "
                        f"total text: {len(full_text)} chars, will reindex"
                    )

        # Step 4: Chunk and index document
        if not contract.chunks_indexed:
            chunks = []

            if full_text:
                # Обычный chunking из full_text
                chunker = LegalDocumentChunker()
                chunks = chunker.chunk_document(full_text, contract_number)
                logger.debug(f"Created {len(chunks)} text chunks for {contract_number}")
            else:
                # Создаем metadata chunk из полей Google Sheets
                logger.info(
                    f"No full_text for {contract_number}, creating metadata chunk"
                )
                metadata_chunk = create_metadata_chunk(
                    contract_data,
                    contract.id,
                    org_name
                )
                chunks = [metadata_chunk]

            if chunks:
                # Add metadata to chunks (including critical fields from Google Sheets)
                for chunk in chunks:
                    chunk.update({
                        "organization_id": org.id,
                        "organization_name": org_name,
                        "contract_id": contract.id,
                        "document_type": contract_data.get("document_type"),
                        "parent_contract_number": contract_data.get("parent_contract_number"),
                        # ✅ Critical metadata from Google Sheets (for RAG context)
                        "amount": contract_data.get("amount"),
                        "status": contract_data.get("status"),
                        "validity_period": contract_data.get("validity_period"),
                        "signing_date": str(contract_data.get("signing_date")) if contract_data.get("signing_date") else None,
                        "contract_date": str(contract_data.get("contract_date")) if contract_data.get("contract_date") else None,
                        "service_type": contract_data.get("service_type"),
                        "carrier": contract_data.get("carrier"),
                        "prolongation": contract_data.get("prolongation"),
                        "responsible_person": contract_data.get("responsible_person"),
                        # ✅ Additional metadata fields
                        "folder_source": contract_data.get("folder_source"),
                        "comments": contract_data.get("comments"),
                        "project": contract_data.get("project"),
                        "deadline_extension": contract_data.get("deadline_extension"),
                        # ✅ Document links
                        "google_doc_url": contract_data.get("google_doc_url"),
                        "scan_url": contract_data.get("scan_url"),
                        "source_sheet_name": contract_data.get("source_sheet_name"),
                    })

                # Generate embeddings
                embeddings = get_embeddings()
                chunk_texts = [c["text"] for c in chunks]
                chunk_embeddings = await embeddings.aembed_documents(chunk_texts)

                # Index in vector store
                indexed_count = await index_contract_chunks(chunks, chunk_embeddings)

                if indexed_count > 0:
                    await ContractRepository.mark_contract_indexed(session, contract.id)
                    result["chunks_indexed"] = True
                    result["chunks_count"] = indexed_count

                    # Определяем тип chunk для логирования
                    chunk_type = "metadata-only" if not full_text else "full-text"
                    logger.debug(
                        f"✅ Indexed {indexed_count} chunks ({chunk_type}) for {contract_number}"
                    )

        return result
