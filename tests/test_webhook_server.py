"""
Tests for Webhook Server
"""

import pytest
import json
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from src.webhooks.server import WebhookServer


@pytest.mark.asyncio
async def test_webhook_server_initialization():
    """Test webhook server initialization."""
    server = WebhookServer(port=9999)
    assert server.port == 9999
    assert server.host == "0.0.0.0"
    assert server.app is not None


@pytest.mark.asyncio
async def test_webhook_health_endpoint(aiohttp_client):
    """Test health check endpoint."""
    server = WebhookServer(port=8888)
    client = await aiohttp_client(server.app)

    response = await client.get("/webhook/health")
    assert response.status == 200

    data = await response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "contract-rag-bot-webhook"
    assert data["port"] == 8888


@pytest.mark.asyncio
async def test_webhook_status_endpoint(aiohttp_client):
    """Test status endpoint."""
    server = WebhookServer()
    client = await aiohttp_client(server.app)

    response = await client.get("/webhook/status")
    assert response.status == 200

    data = await response.json()
    assert "pending_events_count" in data
    assert "pending_events" in data
    assert "debounce_seconds" in data


@pytest.mark.asyncio
async def test_webhook_post_valid_event(aiohttp_client, sample_webhook_event):
    """Test POST webhook with valid event."""
    server = WebhookServer()
    client = await aiohttp_client(server.app)

    response = await client.post(
        "/webhook",
        json=sample_webhook_event
    )

    assert response.status == 200
    data = await response.json()

    assert data["status"] == "success"
    assert data["resource_id"] == "test_spreadsheet_123"
    assert data["event_type"] == "spreadsheet_update"


@pytest.mark.asyncio
async def test_webhook_post_invalid_json(aiohttp_client):
    """Test POST webhook with invalid JSON."""
    server = WebhookServer()
    client = await aiohttp_client(server.app)

    response = await client.post(
        "/webhook",
        data="invalid json"
    )

    assert response.status == 400
    data = await response.json()
    assert data["status"] == "error"
    assert "Invalid JSON" in data["message"]


@pytest.mark.asyncio
async def test_webhook_post_missing_fields(aiohttp_client):
    """Test POST webhook with missing required fields."""
    server = WebhookServer()
    client = await aiohttp_client(server.app)

    # Missing resource_id
    invalid_event = {
        "event_type": "spreadsheet_update"
    }

    response = await client.post("/webhook", json=invalid_event)

    # Should return error but not crash
    assert response.status in [200, 400]
    data = await response.json()
    assert data["status"] == "error"


@pytest.mark.asyncio
async def test_webhook_post_unknown_event_type(aiohttp_client):
    """Test POST webhook with unknown event type."""
    server = WebhookServer()
    client = await aiohttp_client(server.app)

    event = {
        "event_type": "unknown_type",
        "resource_id": "test_123",
        "metadata": {}
    }

    response = await client.post("/webhook", json=event)
    data = await response.json()

    assert data["status"] == "error"
    assert "Unknown event type" in data["message"]


@pytest.mark.asyncio
async def test_webhook_multiple_events_same_resource(aiohttp_client):
    """Test multiple webhooks for same resource."""
    server = WebhookServer()
    client = await aiohttp_client(server.app)

    event = {
        "event_type": "spreadsheet_update",
        "resource_id": "same_resource",
        "metadata": {}
    }

    # Send multiple events
    for i in range(3):
        response = await client.post("/webhook", json=event)
        assert response.status == 200

    # Check status
    status_response = await client.get("/webhook/status")
    status_data = await status_response.json()

    # Should have only 1 pending (debounced)
    assert status_data["pending_events_count"] == 1
