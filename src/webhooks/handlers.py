"""
Webhook Event Handlers

Handles incoming webhook events from Google Apps Script.

Supports:
- Row additions/edits (incremental indexing)
- Row deletions (soft-delete)
- Column changes (schema reindex)
- New sheet discovery (auto-add and index)
- Sheet deletion (remove all data for sheet)
"""

import logging
from typing import Dict, Any

from src.config import settings
from src.webhooks.debouncer import get_debouncer
from src.indexing.pipeline import run_full_indexing
from src.indexing.incremental import (
    index_contracts_by_rows,
    index_contracts_by_document_id,
    handle_new_sheet,
    handle_sheet_deleted,
    check_schema_changes,
    handle_column_change,
    detect_and_delete_missing_rows
)

logger = logging.getLogger(__name__)


async def handle_spreadsheet_update(resource_id: str, metadata: Dict[str, Any]) -> None:
    """
    Handle Google Sheets update event.

    Triggered after debounce period when spreadsheet is modified.

    Supports:
    - Row edits (incremental indexing with UniversalProcessor)
    - Row deletions (soft-delete)
    - Column additions/deletions (schema reindex)
    - New sheet discovery (auto-add and index)
    - Sheet deletion (remove all data for deleted sheet)

    Args:
        resource_id: Spreadsheet ID
        metadata: Event metadata (sheet_name, user, edited_range, deleted_rows, change_type, etc.)
    """
    logger.info(f"Handling spreadsheet update: {resource_id}")
    logger.debug(f"Metadata: {metadata}")

    try:
        # Extract sheet name from metadata (for multi-sheet support)
        sheet_name = metadata.get("sheet_name") or metadata.get("sheetName")
        change_type = metadata.get("change_type")  # NEW: column_added, column_deleted, sheet_added
        deleted_rows = metadata.get("deleted_rows")

        # Handle new sheet discovery
        if change_type == "sheet_added" and sheet_name:
            logger.info(f"🆕 New sheet event: '{sheet_name}'")
            result = await handle_new_sheet(sheet_name)
            logger.info(f"New sheet handling result: {result}")
            return

        # Handle sheet deletion
        if change_type == "sheet_deleted" and sheet_name:
            logger.info(f"🗑️ Sheet deleted event: '{sheet_name}'")
            result = await handle_sheet_deleted(sheet_name)
            if result["status"] == "completed":
                logger.info(
                    f"✅ Sheet deletion completed: {result['deleted_contracts']} contracts removed "
                    f"from '{sheet_name}'"
                )
            else:
                logger.error(f"Sheet deletion failed: {result.get('error', 'Unknown')}")
            return

        # Handle column changes (triggers schema reindex)
        if change_type in ("column_added", "column_deleted") and sheet_name:
            logger.info(f"📊 Column change event: {change_type} in '{sheet_name}'")
            result = await handle_column_change(sheet_name, change_type)
            logger.info(f"Column change handling result: {result}")
            return

        # Check if sheet exists in config (auto-discover if not)
        if sheet_name and not settings.get_sheet_config(sheet_name):
            logger.info(f"🔍 Sheet '{sheet_name}' not in config - auto-discovering")
            result = await handle_new_sheet(sheet_name)
            if result["status"] == "error":
                logger.error(f"Failed to auto-discover sheet: {result}")
            # Continue processing even after auto-discovery

        # Handle force full reindex request
        if metadata.get("force_full_reindex"):
            logger.info("🔄 Force full reindex requested via webhook")
            result = await run_full_indexing(trigger="webhook_manual")
            if result["status"] == "completed":
                logger.info(f"✅ Force reindex completed: {result['processed_contracts']} contracts")
            else:
                logger.error(f"Force reindex failed: {result.get('error', 'Unknown')}")
            return

        # Handle row deletion event without specific row numbers
        # (detects missing rows by comparing DB with Google Sheets)
        if change_type == "row_deleted" and not deleted_rows and sheet_name:
            logger.info(f"🗑️ Row deletion detected in '{sheet_name}' (rows unknown)")
            # Detect and delete missing rows
            result = await detect_and_delete_missing_rows(sheet_name)
            logger.info(f"Deletion detection result: {result}")
            return

        if deleted_rows and len(deleted_rows) > 0:
            # Handle deletions
            logger.info(f"🗑️ Processing deletion of {len(deleted_rows)} rows: {deleted_rows}")

            from src.indexing.incremental import delete_contracts_by_rows

            delete_result = await delete_contracts_by_rows(deleted_rows, sheet_name=sheet_name)

            if delete_result.get("status") == "completed":
                deleted_count = delete_result.get("marked_deleted_count", 0)
                logger.info(f"✅ Soft-deleted {deleted_count} contracts from rows: {deleted_rows}")
            else:
                logger.error(f"Failed to delete contracts: {delete_result.get('error')}")

        # Check if incremental indexing is enabled and edited_range is available
        edited_range = metadata.get("edited_range")

        if settings.ENABLE_INCREMENTAL_INDEXING and edited_range:
            # ✅ IMPROVED: Validate edited_range before processing
            from src.indexing.incremental import get_row_numbers

            try:
                row_numbers = get_row_numbers(edited_range)
                row_count = len(row_numbers)

                # Warn if range seems suspicious (more than 2x the incremental limit)
                if row_count > settings.INCREMENTAL_MAX_ROWS * 2:
                    logger.warning(
                        f"⚠️  Suspicious edited_range received: {row_count} rows > {settings.INCREMENTAL_MAX_ROWS * 2} "
                        f"(2x incremental limit). This may indicate a Google Apps Script issue. "
                        f"Range: {edited_range}"
                    )
                    # Fallback to full reindex for safety
                    logger.info("Falling back to full reindex due to suspicious range")
                    result = await run_full_indexing(trigger="webhook_suspicious_range")

                    if result["status"] == "completed":
                        logger.info(
                            f"✅ Full reindex completed: {result['processed_contracts']}/{result['total_contracts']} contracts"
                        )
                    elif result["status"] == "skipped":
                        logger.warning(f"⚠️  Full reindex skipped: {result.get('message', 'Already running')}")
                    else:
                        logger.error(f"Full reindex failed: {result.get('error', 'Unknown error')}")
                    return

                # Log info if range is larger than expected but still reasonable
                if row_count > 10:
                    logger.info(
                        f"📊 Large edit detected: {row_count} rows in range {edited_range} "
                        f"(this will likely trigger fallback to full reindex)"
                    )

            except Exception as e:
                logger.error(f"Failed to validate edited_range '{edited_range}': {e}")
                logger.info("Falling back to full reindex due to validation error")
                result = await run_full_indexing(trigger="webhook_validation_error")

                if result["status"] == "completed":
                    logger.info(
                        f"✅ Full reindex completed: {result['processed_contracts']}/{result['total_contracts']} contracts"
                    )
                elif result["status"] == "skipped":
                    logger.warning(f"⚠️  Full reindex skipped: {result.get('message', 'Already running')}")
                else:
                    logger.error(f"Full reindex failed: {result.get('error', 'Unknown error')}")
                return

            # Use incremental indexing
            logger.info(f"Using incremental indexing for range: {edited_range} ({row_count} rows)")
            result = await index_contracts_by_rows(
                edited_range=edited_range,
                trigger="webhook_incremental",
                sheet_name=sheet_name
            )

            if result["status"] == "completed":
                logger.info(
                    f"✅ Incremental indexing completed: "
                    f"{result['contracts_indexed']}/{result['processed_contracts']} contracts indexed "
                    f"from {result['total_rows']} rows in {result['duration_seconds']:.1f}s"
                )
            else:
                logger.error(f"Incremental indexing failed: {result.get('error')}")

        else:
            # Fallback to full reindexing (only if no edited_range and no deleted_rows)
            if deleted_rows:
                # Already handled deletions, no need for full reindex
                logger.info("Deletion handled, no additional indexing needed")
            elif not settings.ENABLE_INCREMENTAL_INDEXING:
                logger.info("Incremental indexing disabled, checking for per-sheet reindex")

                # Check if we can do per-sheet reindex
                if sheet_name and settings.is_sheet_enabled(sheet_name):
                    logger.info(f"Sheet name provided: '{sheet_name}', using per-sheet reindex")

                    # Use MultiSheetIndexer for single sheet
                    from src.database.connection import get_session
                    from src.indexing.multi_sheet_indexer import MultiSheetIndexer

                    async with get_session() as session:
                        indexer = MultiSheetIndexer(session)
                        result = await indexer.index_single_sheet(sheet_name)

                    if result["status"] == "success":
                        logger.info(
                            f"✅ Per-sheet reindex completed: "
                            f"{result['indexed_count']} contracts indexed from '{sheet_name}'"
                        )
                    else:
                        logger.error(f"Per-sheet reindex failed: {result.get('error', 'Unknown error')}")
                else:
                    # Fall back to full reindex of all enabled sheets
                    if sheet_name:
                        logger.warning(
                            f"Sheet '{sheet_name}' not enabled or not found, "
                            f"falling back to full reindex"
                        )
                    else:
                        logger.info("No sheet name provided, using full reindex of all enabled sheets")

                    result = await run_full_indexing(trigger="webhook_full")

                    if result["status"] == "completed":
                        logger.info(
                            f"Auto-reindex completed: {result['processed_contracts']}/{result['total_contracts']} contracts"
                        )
                    elif result["status"] == "skipped":
                        logger.warning(f"⚠️  Full reindex skipped: {result.get('message', 'Already running')}")
                    else:
                        logger.error(f"Auto-reindex failed: {result.get('error', 'Unknown error')}")
            else:
                logger.warning("No edited_range and no deleted_rows in metadata")

    except Exception as e:
        logger.error(f"Failed to handle spreadsheet update: {e}", exc_info=True)


async def handle_document_update(resource_id: str, metadata: Dict[str, Any]) -> None:
    """
    Handle Google Docs update event.

    Triggered after debounce period when document is modified.

    Args:
        resource_id: Document ID
        metadata: Event metadata (title, user, etc.)
    """
    logger.info(f"Handling document update: {resource_id}")
    logger.debug(f"Metadata: {metadata}")

    try:
        # TODO: Implement selective reindexing of single document
        # For now, trigger full reindex
        result = await run_full_indexing(trigger="webhook")

        if result["status"] == "completed":
            logger.info(
                f"Auto-reindex completed: {result['processed_contracts']}/{result['total_contracts']} contracts"
            )
        elif result["status"] == "skipped":
            logger.warning(f"⚠️  Full reindex skipped: {result.get('message', 'Already running')}")
        else:
            logger.error(f"Auto-reindex failed: {result.get('error', 'Unknown error')}")

    except Exception as e:
        logger.error(f"Failed to handle document update: {e}", exc_info=True)


async def process_webhook_event(event_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Process incoming webhook event with debouncing.

    Args:
        event_data: Webhook payload

    Returns:
        Response dictionary

    Expected event_data format:
    {
        "event_type": "spreadsheet_update" | "document_update",
        "resource_id": "spreadsheet_id or document_id",
        "metadata": {
            "user": "user@example.com",
            "timestamp": "2024-01-01T12:00:00Z",
            ...
        }
    }
    """
    try:
        event_type = event_data.get("event_type")
        resource_id = event_data.get("resource_id")
        metadata = event_data.get("metadata", {})

        if not event_type or not resource_id:
            logger.warning(f"Invalid webhook event: missing event_type or resource_id")
            return {"status": "error", "message": "Missing required fields"}

        # Get debouncer
        debouncer = get_debouncer()

        # Select appropriate handler
        if event_type == "spreadsheet_update":
            callback = handle_spreadsheet_update
        elif event_type == "document_update":
            callback = handle_document_update
        else:
            logger.warning(f"Unknown event type: {event_type}")
            return {"status": "error", "message": f"Unknown event type: {event_type}"}

        # Schedule debounced event
        await debouncer.schedule_event(
            resource_id=resource_id,
            event_type=event_type,
            callback=callback,
            metadata=metadata
        )

        # Get pending count
        pending_count = await debouncer.get_pending_count()

        logger.info(
            f"Webhook event scheduled: {event_type} for {resource_id} "
            f"({pending_count} pending events)"
        )

        return {
            "status": "success",
            "message": "Event scheduled for processing",
            "resource_id": resource_id,
            "event_type": event_type,
            "pending_events": pending_count
        }

    except Exception as e:
        logger.error(f"Failed to process webhook event: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}
