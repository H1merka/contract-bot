"""
Multi-Sheet Indexer - Orchestrates indexing across multiple sheets

Handles sequential processing of multiple sheets with memory monitoring,
rate limiting, and error isolation per sheet.
"""

import asyncio
import gc
import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

from src.config import settings
from src.google_api.sheets import get_sheet_data
from src.schema_registry import get_schema_registry, SchemaDetector
from src.sheet_processing import get_processor_factory
from src.database.models import SheetMetadata
from src.database.repository import ContractRepository, OrganizationRepository, SheetMetadataRepository
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class MultiSheetIndexer:
    """
    Orchestrates indexing of multiple Google Sheets.

    Features:
    - Sequential processing (one sheet at a time) to avoid OOM
    - Per-sheet error isolation (one failure doesn't block others)
    - Memory monitoring and throttling
    - Rate limit protection with pauses
    - Schema auto-detection and registration
    """

    # Valid fields for Contract model (used to filter out unknown fields from universal processor)
    VALID_CONTRACT_FIELDS = {
        "document_type",
        "contract_number",
        "contract_date",
        "parent_contract_number",
        "service_type",
        "status",
        "carrier",
        "amount",
        "google_doc_url",
        "validity_period",
        "prolongation",
        "folder_source",
        "scan_url",
        "signing_date",
        "comments",
        "project",
        "deadline_extension",
        "email",
        "legal_entity",
        "contact",
        "searchable_text",
        "full_text",
        "spreadsheet_row_id",
        "source_sheet_name",
        "source_sheet_type",
        "schema_version",
        "raw_data_json",
    }

    def __init__(self, session: AsyncSession):
        """
        Initialize multi-sheet indexer.

        Args:
            session: Database session for operations
        """
        self.session = session
        self.schema_registry = get_schema_registry()
        self.schema_detector = SchemaDetector()
        self.processor_factory = get_processor_factory()

    async def index_all_enabled_sheets(self) -> Dict[str, Any]:
        """
        Index all enabled sheets sequentially.

        Returns:
            Dictionary with indexing statistics
        """
        enabled_sheets = settings.get_enabled_sheets()

        if not enabled_sheets:
            logger.warning("No enabled sheets found in configuration")
            return {
                "status": "no_sheets",
                "indexed_sheets": 0,
                "total_contracts": 0
            }

        logger.info(f"Starting multi-sheet indexing for {len(enabled_sheets)} sheets")

        results = {
            "status": "completed",
            "indexed_sheets": 0,
            "failed_sheets": 0,
            "total_contracts": 0,
            "total_chunks": 0,
            "texts_extracted": 0,
            "contracts_vectorized": 0,
            "organizations_indexed": 0,
            "sheet_results": {},
            "started_at": datetime.now().isoformat(),
        }

        # Process each sheet sequentially
        for sheet_name in enabled_sheets:
            try:
                logger.info(f"\n{'='*80}")
                logger.info(f"Processing sheet: {sheet_name}")
                logger.info(f"{'='*80}")

                # Index single sheet
                sheet_result = await self.index_single_sheet(sheet_name)

                # Track results
                if sheet_result["status"] == "success":
                    results["indexed_sheets"] += 1
                    results["total_contracts"] += sheet_result.get("indexed_count", 0)

                    # Track vectorization stats
                    vectorize_stats = sheet_result.get("vectorize_stats", {})
                    results["total_chunks"] += vectorize_stats.get("total_chunks", 0)
                    results["texts_extracted"] += vectorize_stats.get("texts_extracted", 0)
                    results["contracts_vectorized"] += vectorize_stats.get("contracts_vectorized", 0)
                    results["organizations_indexed"] += vectorize_stats.get("organizations_indexed", 0)
                else:
                    results["failed_sheets"] += 1

                results["sheet_results"][sheet_name] = sheet_result

                # Memory cleanup after each sheet
                gc.collect()

                # Rate limiting: pause between sheets
                if len(enabled_sheets) > 1:
                    logger.info("Pausing 2 seconds before next sheet...")
                    await asyncio.sleep(2)

            except Exception as e:
                logger.error(f"Failed to index sheet '{sheet_name}': {e}")
                results["failed_sheets"] += 1
                results["sheet_results"][sheet_name] = {
                    "status": "error",
                    "error": str(e)
                }
                # Continue with next sheet despite error

        # Determine overall status
        if results["failed_sheets"] > 0 and results["indexed_sheets"] > 0:
            results["status"] = "partial_success"
        elif results["failed_sheets"] > 0 and results["indexed_sheets"] == 0:
            results["status"] = "failed"

        results["completed_at"] = datetime.now().isoformat()

        logger.info(f"\n{'='*80}")
        logger.info(f"Multi-sheet indexing completed:")
        logger.info(f"  - Sheets indexed: {results['indexed_sheets']}/{len(enabled_sheets)}")
        logger.info(f"  - Failed sheets: {results['failed_sheets']}")
        logger.info(f"  - Total contracts: {results['total_contracts']}")
        logger.info(f"  - Contracts vectorized: {results['contracts_vectorized']}")
        logger.info(f"  - Total chunks in Qdrant: {results['total_chunks']}")
        logger.info(f"  - Texts extracted: {results['texts_extracted']}")
        logger.info(f"  - Organizations indexed: {results['organizations_indexed']}")
        logger.info(f"{'='*80}")

        return results

    async def index_single_sheet(
        self,
        sheet_name: str,
        update_metadata: bool = True
    ) -> Dict[str, Any]:
        """
        Index a single sheet.

        Args:
            sheet_name: Name of the sheet to index
            update_metadata: Whether to update sheet metadata

        Returns:
            Dictionary with indexing results
        """
        logger.info(f"Fetching data from sheet '{sheet_name}'...")

        try:
            # Fetch sheet data
            sheet_data = await get_sheet_data(
                spreadsheet_id=settings.GOOGLE_SPREADSHEET_ID,
                sheet_name=sheet_name
            )

            if not sheet_data:
                logger.warning(f"Sheet '{sheet_name}' is empty")
                return {
                    "status": "empty",
                    "indexed_count": 0,
                    "sheet_name": sheet_name
                }

            # Extract headers (first row)
            headers = sheet_data[0] if sheet_data else []
            rows = sheet_data[1:] if len(sheet_data) > 1 else []

            if not headers:
                logger.warning(f"Sheet '{sheet_name}' has no headers")
                return {
                    "status": "no_headers",
                    "indexed_count": 0,
                    "sheet_name": sheet_name
                }

            # Get or create schema
            schema = await self._get_or_create_schema(sheet_name, headers)

            if not schema:
                logger.error(f"Failed to create schema for '{sheet_name}'")
                return {
                    "status": "schema_error",
                    "indexed_count": 0,
                    "sheet_name": sheet_name
                }

            # Get appropriate processor
            processor = self.processor_factory.get_processor(
                sheet_type=schema.sheet_type,
                sheet_name=sheet_name
            )

            # Validate structure
            is_valid = await processor.validate_structure(headers)
            if not is_valid:
                logger.warning(
                    f"Sheet '{sheet_name}' structure validation failed, "
                    f"proceeding anyway with custom processor"
                )

            # PHASE 1: Process rows and save metadata to database
            logger.info(f"📊 Phase 1/2: Processing {len(rows)} metadata rows from '{sheet_name}'...")
            indexed_count = await self._process_rows(
                processor,
                rows,
                headers,
                sheet_name,
                schema.sheet_type,
                schema.schema_version
            )
            logger.info(f"✅ Phase 1 completed: {indexed_count} contracts saved to database")

            # PHASE 2: Extract texts, vectorize and index in Qdrant
            logger.info(f"🔍 Phase 2/2: Vectorizing contracts from '{sheet_name}'...")
            vectorize_stats = await self._vectorize_sheet_contracts(sheet_name)
            logger.info(
                f"✅ Phase 2 completed: "
                f"{vectorize_stats['contracts_vectorized']} contracts vectorized, "
                f"{vectorize_stats['total_chunks']} chunks indexed, "
                f"{vectorize_stats['texts_extracted']} texts extracted"
            )

            # Update sheet metadata if requested
            if update_metadata:
                await self._update_sheet_metadata(
                    sheet_name=sheet_name,
                    schema=schema,
                    headers=headers,
                    indexed_count=indexed_count
                )

            logger.info(
                f"✅ Fully indexed {indexed_count} contracts from '{sheet_name}' "
                f"({vectorize_stats['total_chunks']} chunks in Qdrant)"
            )

            return {
                "status": "success",
                "indexed_count": indexed_count,
                "sheet_name": sheet_name,
                "sheet_type": schema.sheet_type,
                "vectorize_stats": vectorize_stats
            }

        except Exception as e:
            logger.error(f"Error indexing sheet '{sheet_name}': {e}")
            return {
                "status": "error",
                "error": str(e),
                "indexed_count": 0,
                "sheet_name": sheet_name,
                "vectorize_stats": {
                    "contracts_vectorized": 0,
                    "texts_extracted": 0,
                    "texts_failed": 0,
                    "total_chunks": 0,
                    "organizations_indexed": 0
                }
            }

    async def _get_or_create_schema(
        self,
        sheet_name: str,
        headers: List[str]
    ):
        """
        Get existing schema or create a new one.

        Args:
            sheet_name: Name of the sheet
            headers: Column headers

        Returns:
            SheetSchema object
        """
        # Check if schema exists in registry
        schema = self.schema_registry.get_schema(sheet_name)

        if schema:
            logger.debug(f"Using existing schema for '{sheet_name}'")
            return schema

        # Create new schema
        logger.info(f"Creating new schema for '{sheet_name}'...")

        # Get configured sheet type or auto-detect
        sheet_config = settings.get_sheet_config(sheet_name)
        if sheet_config:
            sheet_type = sheet_config.get("sheet_type", "custom")
        else:
            sheet_type = self.schema_detector.detect_sheet_type(headers)

        # Create dynamic schema
        schema = self.schema_detector.create_dynamic_schema(
            sheet_name=sheet_name,
            headers=headers,
            sheet_type=sheet_type
        )

        # Register schema
        self.schema_registry.register_schema(schema, save=True)

        return schema

    async def _process_rows(
        self,
        processor,
        rows: List[List[Any]],
        headers: List[str],
        sheet_name: str,
        sheet_type: str,
        schema_version: str
    ) -> int:
        """
        Process rows and save contracts.

        Handles both standard contracts (with organization_name) and
        reference data (without organization_name - uses sheet name).

        Args:
            processor: Sheet processor instance
            rows: Data rows
            headers: Column headers
            sheet_name: Sheet name
            sheet_type: Sheet type
            schema_version: Schema version

        Returns:
            Number of indexed contracts
        """
        indexed_count = 0
        batch_count = 0

        for row_index, row in enumerate(rows, start=2):  # Start at 2 (after header)
            try:
                # Parse row
                contract_data = await processor.parse_row(row, headers, row_index)

                if not contract_data:
                    continue

                # Add source sheet information
                contract_data["source_sheet_name"] = sheet_name
                contract_data["source_sheet_type"] = sheet_type
                contract_data["schema_version"] = schema_version

                # Get or create organization
                # For reference sheets (emails, legal entities), use sheet name as organization
                org_name = contract_data.get("organization_name")
                if not org_name or org_name.strip() == "":
                    # Use sheet name as organization for reference tables
                    org_name = f"[Справочник] {sheet_name}"

                responsible_person = contract_data.get("responsible_person")

                org = await OrganizationRepository.get_organization_by_name(
                    self.session,
                    org_name
                )

                if not org:
                    # Create new organization with responsible_person
                    org = await OrganizationRepository.create_organization(
                        self.session,
                        canonical_name=org_name,
                        responsible_person=responsible_person
                    )
                    logger.debug(f"Created new organization: {org_name}")

                # Prepare contract data (only include fields that exist in Contract model)
                # Filter out:
                # - organization_name: extracted separately for org lookup
                # - responsible_person: belongs to Organization, not Contract
                # - _* fields: internal flags from processor
                # - Any unknown fields from universal processor
                contract_fields = {
                    k: v for k, v in contract_data.items()
                    if k in self.VALID_CONTRACT_FIELDS
                }

                # Check if contract already exists (by number and organization)
                contract_number = contract_data.get("contract_number", f"AUTO_{org.id}_{row_index}")
                existing_contract = await ContractRepository.get_contract_by_number_and_org(
                    self.session,
                    contract_number,
                    org.id
                )

                if existing_contract:
                    # Update existing contract
                    await ContractRepository.update_contract(
                        self.session,
                        existing_contract.id,
                        contract_fields
                    )
                    logger.debug(f"Updated contract: {contract_number}")
                else:
                    # Create new contract
                    await ContractRepository.create_contract(
                        self.session,
                        organization_id=org.id,
                        contract_data=contract_fields
                    )
                    logger.debug(f"Created contract: {contract_number}")

                indexed_count += 1
                batch_count += 1

                # Rate limiting: pause every 100 rows
                if batch_count >= 100:
                    logger.debug(f"Processed {indexed_count} rows, pausing 2 seconds...")
                    await asyncio.sleep(2)
                    batch_count = 0

            except Exception as e:
                logger.warning(f"Error processing row {row_index}: {e}")
                continue  # Skip failed row, continue with next

        return indexed_count

    async def _update_sheet_metadata(
        self,
        sheet_name: str,
        schema,
        headers: List[str],
        indexed_count: int
    ):
        """
        Update or create sheet metadata.

        Args:
            sheet_name: Sheet name
            schema: SheetSchema object
            headers: Column headers
            indexed_count: Number of indexed records
        """
        try:
            # Prepare metadata
            detected_headers_json = json.dumps(headers, ensure_ascii=False)
            field_mapping_json = json.dumps(
                {str(k): v for k, v in schema.field_mapping.items()},
                ensure_ascii=False
            )

            # Create or update metadata using repository
            await SheetMetadataRepository.create_or_update_metadata(
                session=self.session,
                sheet_name=sheet_name,
                sheet_type=schema.sheet_type,
                schema_version=schema.schema_version,
                column_count=len(headers),
                detected_headers=detected_headers_json,
                field_mapping=field_mapping_json,
                indexed_count=indexed_count,
                is_enabled=settings.is_sheet_enabled(sheet_name)
            )

            logger.debug(f"Updated metadata for sheet '{sheet_name}'")

        except Exception as e:
            logger.error(f"Failed to update sheet metadata: {e}")

    async def _vectorize_sheet_contracts(self, sheet_name: str) -> Dict[str, int]:
        """
        Vectorize all unindexed contracts from a sheet.

        This is Phase 2 of indexing: extract texts from Google Docs,
        chunk them, generate embeddings, and save to Qdrant.

        Args:
            sheet_name: Name of the sheet

        Returns:
            Dictionary with vectorization statistics
        """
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
        from sqlalchemy import select

        stats = {
            "contracts_vectorized": 0,
            "texts_extracted": 0,
            "texts_failed": 0,
            "total_chunks": 0,
            "organizations_indexed": 0,
            "failed_contracts": []  # Track failed contracts for debugging
        }

        # Get all unindexed contracts from this sheet
        from src.database.models import Contract, Organization
        query = (
            select(Contract)
            .where(
                Contract.source_sheet_name == sheet_name,
                Contract.chunks_indexed == False
            )
            .order_by(Contract.id)
        )
        result = await self.session.execute(query)
        unindexed_contracts = result.scalars().all()

        if not unindexed_contracts:
            logger.info(f"No unindexed contracts found for sheet '{sheet_name}'")
            return stats

        logger.info(f"Found {len(unindexed_contracts)} unindexed contracts in '{sheet_name}'")

        # Track organizations we've already indexed
        indexed_org_ids = set()

        for contract in unindexed_contracts:
            try:
                # Get organization
                org_query = select(Organization).where(Organization.id == contract.organization_id)
                org_result = await self.session.execute(org_query)
                org = org_result.scalar_one_or_none()

                if not org:
                    logger.warning(f"Organization {contract.organization_id} not found for contract {contract.id}")
                    continue

                # Index organization in Qdrant if not already done
                if org.id not in indexed_org_ids:
                    is_indexed = await is_organization_indexed(org.id)
                    if not is_indexed:
                        # Generate aliases if not exist
                        from src.database.models import OrganizationAlias
                        alias_query = select(OrganizationAlias).where(
                            OrganizationAlias.organization_id == org.id
                        )
                        alias_result = await self.session.execute(alias_query)
                        existing_aliases = alias_result.scalars().all()

                        if not existing_aliases:
                            # Generate new aliases
                            alias_gen = AliasGenerator()
                            aliases = alias_gen.generate_aliases(org.canonical_name)
                            await OrganizationRepository.add_aliases(self.session, org.id, aliases)
                        else:
                            aliases = [(a.alias, a.alias_normalized) for a in existing_aliases]

                        # Index organization in Qdrant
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
                            stats["organizations_indexed"] += 1
                            logger.debug(f"Indexed organization: {org.canonical_name} (ID: {org.id})")

                    indexed_org_ids.add(org.id)

                # Extract full text from Google Doc
                full_text = contract.full_text
                if contract.google_doc_url and not contract.full_text_extracted:
                    logger.debug(f"Extracting text from {contract.contract_number}...")
                    extracted_text = await extract_document_text(contract.google_doc_url)
                    if extracted_text:
                        full_text = extracted_text
                        await ContractRepository.update_contract_text(
                            self.session,
                            contract.id,
                            extracted_text
                        )
                        stats["texts_extracted"] += 1
                        logger.debug(f"✅ Extracted {len(extracted_text)} chars from {contract.contract_number}")
                    else:
                        stats["texts_failed"] += 1
                        logger.warning(f"❌ Failed to extract text for {contract.contract_number}")

                # Extract texts from URLs in comments
                if contract.comments:
                    comment_urls = extract_urls_from_text(contract.comments)
                    if comment_urls:
                        comments_texts = []
                        for url in comment_urls:
                            try:
                                comment_text = await extract_document_text(url)
                                if comment_text:
                                    comments_texts.append(comment_text)
                                    logger.debug(f"✅ Extracted {len(comment_text)} chars from comment URL")
                            except Exception as e:
                                logger.warning(f"Failed to extract from comment URL: {e}")

                        if comments_texts:
                            additional_text = "\n\n--- Дополнительные документы из комментариев ---\n\n" + \
                                            "\n\n---\n\n".join(comments_texts)
                            if full_text:
                                full_text = full_text + additional_text
                            else:
                                full_text = additional_text

                            await ContractRepository.update_contract_text(
                                self.session,
                                contract.id,
                                full_text
                            )

                # Chunk and vectorize
                chunks = []
                if full_text:
                    # Regular chunking from full text
                    chunker = LegalDocumentChunker()
                    chunks = chunker.chunk_document(full_text, contract.contract_number)
                    logger.debug(f"Created {len(chunks)} chunks for {contract.contract_number}")
                elif contract.searchable_text:
                    # Use searchable_text from universal processor (for reference tables, etc.)
                    chunks = [{
                        "text": contract.searchable_text,
                        "contract_number": contract.contract_number,
                        "chunk_index": 0,
                        "section_hint": "searchable_content",
                        "is_searchable_text": True
                    }]
                    logger.debug(f"Created searchable_text chunk for {contract.contract_number}")
                else:
                    # Create metadata-only chunk
                    from src.indexing.pipeline import create_metadata_chunk
                    metadata_chunk = create_metadata_chunk(
                        contract_data={
                            "contract_number": contract.contract_number,
                            "document_type": contract.document_type,
                            "contract_date": contract.contract_date,
                            "amount": contract.amount,
                            "status": contract.status,
                            "service_type": contract.service_type,
                            "validity_period": contract.validity_period,
                            "signing_date": contract.signing_date,
                            "carrier": contract.carrier,
                            "prolongation": contract.prolongation,
                            "parent_contract_number": contract.parent_contract_number,
                            "comments": contract.comments,
                            "project": contract.project,
                            "responsible_person": org.responsible_person,
                            "email": contract.email,
                            "legal_entity": contract.legal_entity,
                            "contact": contract.contact,
                            "google_doc_url": contract.google_doc_url,
                            "scan_url": contract.scan_url,
                        },
                        contract_id=contract.id,
                        organization_name=org.canonical_name
                    )
                    chunks = [metadata_chunk]
                    logger.debug(f"Created metadata-only chunk for {contract.contract_number}")

                if chunks:
                    # Delete old chunks before re-indexing (prevents duplicates)
                    await delete_chunks_by_contract(contract.id)

                    # Add metadata to chunks
                    for chunk in chunks:
                        chunk.update({
                            "organization_id": org.id,
                            "organization_name": org.canonical_name,
                            "contract_id": contract.id,
                            "document_type": contract.document_type,
                            "parent_contract_number": contract.parent_contract_number,
                            "amount": contract.amount,
                            "status": contract.status,
                            "validity_period": contract.validity_period,
                            "signing_date": str(contract.signing_date) if contract.signing_date else None,
                            "contract_date": str(contract.contract_date) if contract.contract_date else None,
                            "service_type": contract.service_type,
                            "carrier": contract.carrier,
                            "prolongation": contract.prolongation,
                            "folder_source": contract.folder_source,
                            "comments": contract.comments,
                            "project": contract.project,
                            "deadline_extension": contract.deadline_extension,
                            "responsible_person": org.responsible_person,
                            # New fields for universal processor
                            "email": contract.email,
                            "legal_entity": contract.legal_entity,
                            "contact": contract.contact,
                            "source_sheet_name": contract.source_sheet_name,
                            "source_sheet_type": contract.source_sheet_type,
                            # ✅ Document links
                            "google_doc_url": contract.google_doc_url,
                            "scan_url": contract.scan_url,
                        })

                    # Generate embeddings
                    embeddings = get_embeddings()
                    chunk_texts = [c["text"] for c in chunks]
                    chunk_embeddings = await embeddings.aembed_documents(chunk_texts)

                    # Index in Qdrant
                    indexed_count = await index_contract_chunks(chunks, chunk_embeddings)

                    if indexed_count > 0:
                        await ContractRepository.mark_contract_indexed(self.session, contract.id)
                        stats["contracts_vectorized"] += 1
                        stats["total_chunks"] += indexed_count
                        logger.debug(f"✅ Indexed {indexed_count} chunks for {contract.contract_number}")

                # Rate limiting: pause every 10 contracts to avoid Gemini API throttling
                if stats["contracts_vectorized"] % 10 == 0 and stats["contracts_vectorized"] > 0:
                    logger.debug(f"Processed {stats['contracts_vectorized']} contracts, pausing 5 seconds for rate limiting...")
                    await asyncio.sleep(5)  # Increased from 3 to 5 seconds

            except Exception as e:
                logger.error(
                    f"❌ Failed to vectorize contract {contract.id} "
                    f"(number: {contract.contract_number}, org: {contract.organization_id}): {e}",
                    exc_info=True  # Include full traceback for debugging
                )
                # Record failed contract for later retry
                stats.setdefault("failed_contracts", []).append({
                    "contract_id": contract.id,
                    "contract_number": contract.contract_number,
                    "error": str(e)
                })
                continue

        logger.info(
            f"Vectorization completed for '{sheet_name}': "
            f"{stats['contracts_vectorized']} contracts, "
            f"{stats['total_chunks']} chunks, "
            f"{stats['texts_extracted']} texts extracted, "
            f"{stats['organizations_indexed']} organizations indexed"
        )

        return stats
