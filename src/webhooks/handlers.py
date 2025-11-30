"""
Webhook Event Handlers

Handles incoming webhook events from Google Apps Script.
"""

import logging
from typing import Dict, Any

from src.webhooks.debouncer import get_debouncer
from src.indexing.pipeline import run_full_indexing

logger = logging.getLogger(__name__)


async def handle_spreadsheet_update(resource_id: str, metadata: Dict[str, Any]) -> None:
    """
    Handle Google Sheets update event.

    Triggered after debounce period when spreadsheet is modified.

    Args:
        resource_id: Spreadsheet ID
        metadata: Event metadata (sheet name, user, etc.)
    """
    logger.info(f"Handling spreadsheet update: {resource_id}")
    logger.debug(f"Metadata: {metadata}")

    try:
        # Trigger full reindexing
        result = await run_full_indexing(trigger="webhook")

        if result["status"] == "completed":
            logger.info(
                f"Auto-reindex completed: {result['processed_contracts']}/{result['total_contracts']} contracts"
            )
        else:
            logger.error(f"Auto-reindex failed: {result.get('error')}")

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
        else:
            logger.error(f"Auto-reindex failed: {result.get('error')}")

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
