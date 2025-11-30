"""
Tests for Event Debouncer
"""

import pytest
import asyncio
from src.webhooks.debouncer import EventDebouncer


@pytest.mark.asyncio
async def test_debouncer_initialization():
    """Test debouncer initialization."""
    debouncer = EventDebouncer(debounce_seconds=2)
    assert debouncer.debounce_seconds == 2
    assert len(debouncer.pending_events) == 0


@pytest.mark.asyncio
async def test_debouncer_single_event():
    """Test debouncing single event."""
    debouncer = EventDebouncer(debounce_seconds=1)

    callback_called = False
    callback_resource_id = None

    async def test_callback(resource_id, metadata):
        nonlocal callback_called, callback_resource_id
        callback_called = True
        callback_resource_id = resource_id

    await debouncer.schedule_event(
        resource_id="test_resource_1",
        event_type="test_event",
        callback=test_callback,
        metadata={"test": "data"}
    )

    # Should be pending
    assert await debouncer.get_pending_count() == 1

    # Wait for debounce period
    await asyncio.sleep(1.5)

    # Callback should have been called
    assert callback_called
    assert callback_resource_id == "test_resource_1"

    # Should no longer be pending
    assert await debouncer.get_pending_count() == 0


@pytest.mark.asyncio
async def test_debouncer_multiple_events_same_resource():
    """Test that multiple events for same resource reset timer."""
    debouncer = EventDebouncer(debounce_seconds=1)

    callback_count = 0

    async def test_callback(resource_id, metadata):
        nonlocal callback_count
        callback_count += 1

    # Schedule first event
    await debouncer.schedule_event(
        resource_id="test_resource_1",
        event_type="test_event",
        callback=test_callback
    )

    # Wait half the debounce period
    await asyncio.sleep(0.5)

    # Schedule second event for same resource (resets timer)
    await debouncer.schedule_event(
        resource_id="test_resource_1",
        event_type="test_event",
        callback=test_callback
    )

    # Should still be only 1 pending
    assert await debouncer.get_pending_count() == 1

    # Wait for full debounce period from second event
    await asyncio.sleep(1.2)

    # Callback should have been called only once
    assert callback_count == 1


@pytest.mark.asyncio
async def test_debouncer_multiple_resources():
    """Test debouncing multiple different resources."""
    debouncer = EventDebouncer(debounce_seconds=1)

    callbacks = {"resource1": 0, "resource2": 0}

    async def callback_1(resource_id, metadata):
        callbacks["resource1"] += 1

    async def callback_2(resource_id, metadata):
        callbacks["resource2"] += 1

    # Schedule events for different resources
    await debouncer.schedule_event(
        resource_id="resource1",
        event_type="test",
        callback=callback_1
    )

    await debouncer.schedule_event(
        resource_id="resource2",
        event_type="test",
        callback=callback_2
    )

    # Should have 2 pending
    assert await debouncer.get_pending_count() == 2

    # Wait for debounce
    await asyncio.sleep(1.5)

    # Both should have been called
    assert callbacks["resource1"] == 1
    assert callbacks["resource2"] == 1
    assert await debouncer.get_pending_count() == 0


@pytest.mark.asyncio
async def test_debouncer_cancel_event():
    """Test cancelling pending event."""
    debouncer = EventDebouncer(debounce_seconds=2)

    callback_called = False

    async def test_callback(resource_id, metadata):
        nonlocal callback_called
        callback_called = True

    # Schedule event
    await debouncer.schedule_event(
        resource_id="test_resource",
        event_type="test",
        callback=test_callback
    )

    # Cancel it
    cancelled = await debouncer.cancel_event("test_resource")
    assert cancelled is True

    # Should not be pending
    assert await debouncer.get_pending_count() == 0

    # Wait and verify callback was not called
    await asyncio.sleep(2.5)
    assert callback_called is False


@pytest.mark.asyncio
async def test_debouncer_get_pending_events():
    """Test getting pending events information."""
    debouncer = EventDebouncer(debounce_seconds=5)

    async def test_callback(resource_id, metadata):
        pass

    # Schedule multiple events
    await debouncer.schedule_event(
        resource_id="resource1",
        event_type="type1",
        callback=test_callback,
        metadata={"key": "value1"}
    )

    await debouncer.schedule_event(
        resource_id="resource2",
        event_type="type2",
        callback=test_callback,
        metadata={"key": "value2"}
    )

    # Get pending events
    pending = await debouncer.get_pending_events()

    assert len(pending) == 2
    assert all("resource_id" in e for e in pending)
    assert all("event_type" in e for e in pending)
    assert all("count" in e for e in pending)
    assert all("time_remaining" in e for e in pending)

    # All should have count=1 initially
    assert all(e["count"] == 1 for e in pending)


@pytest.mark.asyncio
async def test_debouncer_event_count():
    """Test that event count is tracked correctly."""
    debouncer = EventDebouncer(debounce_seconds=1)

    callback_count = 0
    final_metadata = None

    async def test_callback(resource_id, metadata):
        nonlocal callback_count, final_metadata
        callback_count += 1
        final_metadata = metadata

    # Schedule same event multiple times
    for i in range(5):
        await debouncer.schedule_event(
            resource_id="test_resource",
            event_type="test",
            callback=test_callback,
            metadata={"iteration": i}
        )
        await asyncio.sleep(0.1)  # Small delay between events

    # Wait for debounce
    await asyncio.sleep(1.5)

    # Callback called only once
    assert callback_count == 1

    # Should have last metadata
    assert final_metadata["iteration"] == 4


@pytest.mark.asyncio
async def test_debouncer_callback_exception():
    """Test that callback exceptions are handled gracefully."""
    debouncer = EventDebouncer(debounce_seconds=0.5)

    async def failing_callback(resource_id, metadata):
        raise ValueError("Test error")

    # Schedule event with failing callback
    await debouncer.schedule_event(
        resource_id="test_resource",
        event_type="test",
        callback=failing_callback
    )

    # Wait for debounce
    await asyncio.sleep(1)

    # Should not raise exception (logged instead)
    # Event should be removed from pending
    assert await debouncer.get_pending_count() == 0
