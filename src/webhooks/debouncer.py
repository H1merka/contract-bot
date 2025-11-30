"""
Webhook Event Debouncer

Prevents multiple reindex triggers during rapid document edits.
"""

import asyncio
import logging
import time
from typing import Dict, Callable, Optional, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class EventDebouncer:
    """
    Debounces events by resource ID.

    Groups multiple events for the same resource within a time window
    and triggers action only once after the window expires.
    """

    def __init__(self, debounce_seconds: int = 60):
        """
        Initialize debouncer.

        Args:
            debounce_seconds: Time window for debouncing (seconds)
        """
        self.debounce_seconds = debounce_seconds
        self.pending_events: Dict[str, Dict[str, Any]] = {}
        self.lock = asyncio.Lock()

    async def schedule_event(
        self,
        resource_id: str,
        event_type: str,
        callback: Callable,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Schedule an event with debouncing.

        If an event for the same resource_id exists, reset its timer.
        Otherwise, create new debounced event.

        Args:
            resource_id: Unique identifier for the resource (spreadsheet ID, doc ID)
            event_type: Type of event (e.g., "sheet_update", "doc_update")
            callback: Async function to call when debounce period expires
            metadata: Optional metadata to pass to callback
        """
        async with self.lock:
            current_time = time.time()

            # Check if event already exists
            if resource_id in self.pending_events:
                # Update timestamp and metadata
                event = self.pending_events[resource_id]
                event["last_update"] = current_time
                event["metadata"] = metadata or {}
                event["count"] += 1

                logger.debug(
                    f"Updated debounced event for {resource_id} "
                    f"(count: {event['count']}, type: {event_type})"
                )
            else:
                # Create new debounced event
                self.pending_events[resource_id] = {
                    "resource_id": resource_id,
                    "event_type": event_type,
                    "callback": callback,
                    "metadata": metadata or {},
                    "first_trigger": current_time,
                    "last_update": current_time,
                    "count": 1
                }

                # Start debounce timer
                asyncio.create_task(self._debounce_timer(resource_id))

                logger.info(
                    f"Scheduled debounced event for {resource_id} "
                    f"({self.debounce_seconds}s window, type: {event_type})"
                )

    async def _debounce_timer(self, resource_id: str) -> None:
        """
        Timer for debounced event.

        Waits for debounce period, then executes callback if no new events.

        Args:
            resource_id: Resource identifier
        """
        while True:
            await asyncio.sleep(1)  # Check every second

            async with self.lock:
                if resource_id not in self.pending_events:
                    # Event was cancelled
                    return

                event = self.pending_events[resource_id]
                time_since_update = time.time() - event["last_update"]

                # Check if debounce period expired
                if time_since_update >= self.debounce_seconds:
                    # Remove from pending
                    del self.pending_events[resource_id]

                    # Get event data
                    callback = event["callback"]
                    metadata = event["metadata"]
                    count = event["count"]
                    total_time = time.time() - event["first_trigger"]

                    logger.info(
                        f"Debounce period expired for {resource_id} "
                        f"({count} events over {total_time:.1f}s), executing callback"
                    )

                    # Execute callback outside lock
                    break

        # Execute callback
        try:
            await callback(resource_id, metadata)
        except Exception as e:
            logger.error(f"Debounced callback failed for {resource_id}: {e}", exc_info=True)

    async def cancel_event(self, resource_id: str) -> bool:
        """
        Cancel pending event.

        Args:
            resource_id: Resource identifier

        Returns:
            True if event was cancelled, False if not found
        """
        async with self.lock:
            if resource_id in self.pending_events:
                del self.pending_events[resource_id]
                logger.info(f"Cancelled debounced event for {resource_id}")
                return True
            return False

    async def get_pending_count(self) -> int:
        """Get number of pending events."""
        async with self.lock:
            return len(self.pending_events)

    async def get_pending_events(self) -> list[Dict[str, Any]]:
        """
        Get list of pending events.

        Returns:
            List of event dictionaries (without callbacks)
        """
        async with self.lock:
            events = []
            for resource_id, event in self.pending_events.items():
                events.append({
                    "resource_id": resource_id,
                    "event_type": event["event_type"],
                    "count": event["count"],
                    "first_trigger": datetime.fromtimestamp(event["first_trigger"]).isoformat(),
                    "last_update": datetime.fromtimestamp(event["last_update"]).isoformat(),
                    "time_remaining": max(0, self.debounce_seconds - (time.time() - event["last_update"]))
                })
            return events


# Singleton instance
_debouncer: Optional[EventDebouncer] = None


def get_debouncer(debounce_seconds: Optional[int] = None) -> EventDebouncer:
    """
    Get singleton debouncer instance.

    Args:
        debounce_seconds: Debounce period (only used on first call)

    Returns:
        EventDebouncer instance
    """
    global _debouncer
    if _debouncer is None:
        from src.config import settings
        seconds = debounce_seconds or settings.WEBHOOK_DEBOUNCE_SECONDS
        _debouncer = EventDebouncer(debounce_seconds=seconds)
        logger.info(f"Initialized event debouncer ({seconds}s window)")
    return _debouncer
