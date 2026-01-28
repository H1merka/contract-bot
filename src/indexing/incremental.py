"""
Incremental Indexing Module

Handles selective reindexing of only changed contracts instead of full reindex.
This significantly improves performance when small changes are made to Google Sheets.
"""

import logging
import re
from typing import List, Dict, Set, Optional, Any
from datetime import datetime

from src.config import settings
from src.database.connection import get_session
from src.database.repository import OrganizationRepository, ContractRepository
from src.google_api.sheets import get_sheet_data, parse_contract_row
from src.indexing.pipeline import index_single_contract

logger = logging.getLogger(__name__)


def parse_a1_notation(range_str: str) -> Dict[str, Any]:
    """
    Parse A1 notation range string to extract row and column information.

    Examples:
        "A10" -> {start_row: 10, end_row: 10, start_col: "A", end_col: "A"}
        "A10:K10" -> {start_row: 10, end_row: 10, start_col: "A", end_col: "K"}
        "A5:K15" -> {start_row: 5, end_row: 15, start_col: "A", end_col: "K"}
        "D20" -> {start_row: 20, end_row: 20, start_col: "D", end_col: "D"}

    Args:
        range_str: A1 notation string

    Returns:
        Dictionary with start_row, end_row, start_col, end_col
    """
    # Remove sheet name if present (e.g., "Sheet1!A10:K10" -> "A10:K10")
    if "!" in range_str:
        range_str = range_str.split("!")[-1]

    # Pattern: A10 or A10:K15
    pattern = r"([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?"
    match = re.match(pattern, range_str.strip())

    if not match:
        raise ValueError(f"Invalid A1 notation: {range_str}")

    start_col = match.group(1)
    start_row = int(match.group(2))
    end_col = match.group(3) or start_col
    end_row = int(match.group(4)) if match.group(4) else start_row

    return {
        "start_row": start_row,
        "end_row": end_row,
        "start_col": start_col,
        "end_col": end_col
    }


def get_row_numbers(range_str: str) -> List[int]:
    """
    Extract all row numbers from A1 notation range.

    Examples:
        "A10" -> [10]
        "A10:K10" -> [10]
        "A5:K8" -> [5, 6, 7, 8]
        "A5:C5, D10:F10" -> [5, 10]  # Multiple ranges

    Args:
        range_str: A1 notation string (can contain multiple ranges separated by comma)

    Returns:
        Sorted list of unique row numbers
    """
    if not range_str or range_str.strip() == "":
        return []

    # Handle multiple ranges separated by comma
    ranges = [r.strip() for r in range_str.split(",")]

    all_rows = set()
    for range_part in ranges:
        try:
            parsed = parse_a1_notation(range_part)
            # Add all rows in range
            for row in range(parsed["start_row"], parsed["end_row"] + 1):
                all_rows.add(row)
        except ValueError as e:
            logger.warning(f"Failed to parse range '{range_part}': {e}")
            continue

    return sorted(list(all_rows))


async def load_contracts_by_rows(
    row_numbers: List[int],
    sheet_name: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Load contract data from Google Sheets for specific rows.

    Uses Google Sheets API to fetch only the specified rows
    instead of loading the entire sheet.

    Args:
        row_numbers: List of row numbers to load (1-indexed, including header)
        sheet_name: Sheet name (defaults to config)

    Returns:
        List of contract dictionaries
    """
    if not row_numbers:
        return []

    logger.info(f"Loading {len(row_numbers)} rows from Google Sheets: {row_numbers}")

    # Load full sheet data
    # TODO: Optimize with batch API calls for specific ranges
    all_data = await get_sheet_data(sheet_name=sheet_name)

    if not all_data or len(all_data) < 2:
        logger.warning("Sheet is empty or has no data rows")
        return []

    # Extract header (row 1)
    headers = all_data[0]

    # Extract requested rows
    contracts = []
    for row_num in row_numbers:
        # row_num is 1-indexed, but array is 0-indexed
        # Row 1 = header, Row 2 = data[1], etc.
        array_index = row_num - 1

        if array_index < 1 or array_index >= len(all_data):
            logger.warning(f"Row {row_num} is out of bounds (sheet has {len(all_data)} rows)")
            continue

        row_data = all_data[array_index]

        # Parse contract row
        contract = parse_contract_row(row_data, headers, row_number=row_num)
        if contract:
            contract["spreadsheet_row_id"] = row_num
            contracts.append(contract)
        else:
            logger.debug(f"Row {row_num} skipped (empty or invalid)")

    logger.info(f"Loaded {len(contracts)} valid contracts from {len(row_numbers)} rows")
    return contracts


async def index_contracts_by_rows(
    edited_range: str,
    trigger: str = "webhook_incremental",
    max_rows: Optional[int] = None,
    sheet_name: Optional[str] = None
) -> Dict[str, Any]:
    """
    Incrementally reindex contracts from specific rows in Google Sheets.

    This is the main entry point for incremental indexing.
    Instead of reindexing all contracts, only processes the changed rows.

    Args:
        edited_range: A1 notation of edited range (e.g., "A10:K10")
        trigger: Trigger source for logging
        max_rows: Maximum rows for incremental (fallback to full if exceeded)
        sheet_name: Sheet name to index (defaults to config if not specified)

    Returns:
        Dictionary with indexing results
    """
    start_time = datetime.now()
    max_rows = max_rows or settings.INCREMENTAL_MAX_ROWS

    sheet_info = f" (sheet: {sheet_name})" if sheet_name else ""
    logger.info(f"Starting incremental indexing for range: {edited_range}{sheet_info} (trigger: {trigger})")

    try:
        # Parse edited range to get row numbers
        row_numbers = get_row_numbers(edited_range)

        if not row_numbers:
            logger.warning(f"No rows extracted from range: {edited_range}")
            return {
                "status": "error",
                "message": "No valid rows found in edited range",
                "edited_range": edited_range
            }

        # Check if incremental makes sense
        if len(row_numbers) > max_rows:
            logger.warning(
                f"Edited range too large ({len(row_numbers)} rows > {max_rows} max), "
                "falling back to full reindex"
            )
            # Import here to avoid circular dependency
            from src.indexing.pipeline import run_full_indexing
            return await run_full_indexing(trigger=f"{trigger}_fallback")

        logger.info(f"Processing {len(row_numbers)} rows: {row_numbers}")

        # Load contracts from specified rows
        contracts_data = await load_contracts_by_rows(row_numbers, sheet_name=sheet_name)

        if not contracts_data:
            logger.warning(f"No valid contracts found in rows: {row_numbers}")
            return {
                "status": "completed",
                "total_rows": len(row_numbers),
                "processed_contracts": 0,
                "contracts_indexed": 0,
                "errors": 0,
                "duration_seconds": (datetime.now() - start_time).total_seconds(),
                "message": "No valid contracts in edited rows"
            }

        # Index each contract
        processed = 0
        indexed = 0
        texts_extracted = 0
        errors = 0
        error_list = []

        for contract_data in contracts_data:
            try:
                result = await index_single_contract(contract_data)
                processed += 1

                if result.get("text_extracted"):
                    texts_extracted += 1

                if result.get("chunks_indexed"):
                    indexed += 1

            except Exception as e:
                error_msg = f"Failed to index row {contract_data.get('spreadsheet_row_id')}: {e}"
                logger.error(error_msg)
                errors += 1
                error_list.append(error_msg)

        duration = (datetime.now() - start_time).total_seconds()

        result = {
            "status": "completed",
            "total_rows": len(row_numbers),
            "processed_contracts": processed,
            "texts_extracted": texts_extracted,
            "contracts_indexed": indexed,
            "errors": errors,
            "error_list": error_list if error_list else None,
            "duration_seconds": duration,
            "edited_range": edited_range,
            "row_numbers": row_numbers
        }

        logger.info(
            f"✅ Incremental indexing completed in {duration:.1f}s:\n"
            f"   📊 Rows: {len(row_numbers)}\n"
            f"   📄 Contracts: {processed}\n"
            f"   📝 Texts extracted: {texts_extracted}\n"
            f"   🔍 Indexed: {indexed}\n"
            f"   ⚠️  Errors: {errors}"
        )

        return result

    except Exception as e:
        logger.error(f"Incremental indexing failed: {e}", exc_info=True)
        return {
            "status": "failed",
            "error": str(e),
            "edited_range": edited_range
        }


async def index_contracts_by_document_id(
    document_id: str,
    trigger: str = "webhook_document"
) -> Dict[str, Any]:
    """
    Reindex all contracts that reference a specific Google Doc.

    When a Google Doc is updated, find all contracts using that doc
    and reindex only those contracts.

    Args:
        document_id: Google Doc/Drive file ID
        trigger: Trigger source for logging

    Returns:
        Dictionary with indexing results
    """
    start_time = datetime.now()

    logger.info(f"Finding contracts for document: {document_id}")

    try:
        # Find all contracts with this document URL
        contracts_to_reindex = []

        async for session in get_session():
            # Search for contracts containing this document ID in URL
            contracts = await ContractRepository.search_by_document_url(
                session,
                document_id
            )

            contracts_to_reindex = contracts

        if not contracts_to_reindex:
            logger.info(f"No contracts found for document {document_id}")
            return {
                "status": "completed",
                "contracts_found": 0,
                "contracts_indexed": 0,
                "message": "No contracts reference this document"
            }

        logger.info(f"Found {len(contracts_to_reindex)} contracts to reindex")

        # Group contracts by sheet name (multi-sheet support)
        from collections import defaultdict
        contracts_by_sheet = defaultdict(list)

        for contract in contracts_to_reindex:
            if contract.spreadsheet_row_id:
                sheet_name = contract.source_sheet_name
                contracts_by_sheet[sheet_name].append(contract.spreadsheet_row_id)

        if not contracts_by_sheet:
            logger.warning("Contracts found but no row numbers available, falling back to full reindex")
            from src.indexing.pipeline import run_full_indexing
            return await run_full_indexing(trigger=f"{trigger}_fallback")

        # Reindex each sheet separately
        total_processed = 0
        total_indexed = 0
        total_errors = 0
        all_results = []

        for sheet_name, row_numbers in contracts_by_sheet.items():
            logger.info(f"Reindexing {len(row_numbers)} contracts from sheet '{sheet_name}'")

            # Create edited_range from row numbers
            if len(row_numbers) == 1:
                edited_range = f"A{row_numbers[0]}:K{row_numbers[0]}"
            else:
                # Multiple rows - create comma-separated ranges
                edited_range = ", ".join([f"A{r}:K{r}" for r in row_numbers])

            result = await index_contracts_by_rows(
                edited_range=edited_range,
                trigger=trigger,
                sheet_name=sheet_name
            )

            all_results.append(result)

            if result.get("status") == "completed":
                total_processed += result.get("processed_contracts", 0)
                total_indexed += result.get("contracts_indexed", 0)
                total_errors += result.get("errors", 0)

        # Aggregate results
        result = {
            "status": "completed",
            "document_id": document_id,
            "contracts_found": len(contracts_to_reindex),
            "sheets_processed": len(contracts_by_sheet),
            "processed_contracts": total_processed,
            "contracts_indexed": total_indexed,
            "errors": total_errors,
            "results_by_sheet": all_results
        }

        return result

    except Exception as e:
        logger.error(f"Document-based indexing failed: {e}", exc_info=True)
        return {
            "status": "failed",
            "error": str(e),
            "document_id": document_id
        }


async def delete_contracts_by_rows(
    row_numbers: List[int],
    sheet_name: Optional[str] = None
) -> Dict[str, Any]:
    """
    Soft-delete contracts by marking them as deleted (does NOT physically delete).

    Marks contracts as is_deleted=True in database and updates vector store payload.
    This filters them from search results until next full reindex physically removes them.

    Physical deletion happens during full reindex to ensure consistency.

    Args:
        row_numbers: List of row numbers that were deleted from Google Sheets
        sheet_name: Sheet name (for multi-sheet support, recommended)

    Returns:
        Dictionary with soft-deletion results
    """
    sheet_info = f" from sheet '{sheet_name}'" if sheet_name else ""
    logger.info(f"Soft-deleting contracts from rows: {row_numbers}{sheet_info}")

    # Import here to avoid circular dependency
    from src.vector_store.search import mark_chunks_deleted

    marked_deleted_count = 0
    not_found_count = 0
    already_deleted_count = 0
    errors = 0

    try:
        async for session in get_session():
            for row_num in row_numbers:
                try:
                    # Find contract by row number (and sheet name if provided)
                    contract = await ContractRepository.get_contract_by_row(
                        session,
                        row_num,
                        sheet_name=sheet_name
                    )

                    if contract:
                        # Check if already deleted
                        if contract.is_deleted:
                            already_deleted_count += 1
                            logger.debug(f"Contract from row {row_num} already marked as deleted: {contract.contract_number}")
                            continue

                        # Soft-delete in database
                        await ContractRepository.mark_contract_deleted(session, contract.id)

                        # Update vector store payload
                        await mark_chunks_deleted(contract.id, is_deleted=True)

                        marked_deleted_count += 1
                        logger.info(
                            f"✅ Soft-deleted contract from row {row_num}: {contract.contract_number} "
                            f"(ID: {contract.id}). Will be physically deleted on next full reindex."
                        )
                    else:
                        # ✅ IMPROVED: Track and log non-existent rows more clearly
                        not_found_count += 1
                        logger.warning(
                            f"⚠️  Row {row_num} not found in database (may have been already deleted or never indexed)"
                        )

                except Exception as e:
                    logger.error(f"Failed to soft-delete row {row_num}: {e}")
                    errors += 1

        # ✅ IMPROVED: Include detailed statistics in return
        logger.info(
            f"Soft-deletion completed: {marked_deleted_count} deleted, "
            f"{not_found_count} not found, {already_deleted_count} already deleted, {errors} errors"
        )

        return {
            "status": "completed",
            "deleted_count": marked_deleted_count,  # For backwards compatibility
            "marked_deleted_count": marked_deleted_count,
            "not_found_count": not_found_count,
            "already_deleted_count": already_deleted_count,
            "errors": errors,
            "row_numbers": row_numbers
        }

    except Exception as e:
        logger.error(f"Soft-deletion failed: {e}", exc_info=True)
        return {
            "status": "failed",
            "error": str(e)
        }
