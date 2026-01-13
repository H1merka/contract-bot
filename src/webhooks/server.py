"""
Webhook HTTP Server

Receives webhook events from Google Apps Script.
"""

import logging
import json
from typing import Optional

from aiohttp import web

from src.config import settings
from src.webhooks.handlers import process_webhook_event
from src.webhooks.debouncer import get_debouncer

logger = logging.getLogger(__name__)


class WebhookServer:
    """
    HTTP server for receiving webhook events.

    Runs as background task alongside Telegram bot.
    """

    def __init__(self, host: str = "0.0.0.0", port: Optional[int] = None):
        """
        Initialize webhook server.

        Args:
            host: Host to bind to
            port: Port to bind to (defaults to config)
        """
        self.host = host
        self.port = port or settings.WEBHOOK_PORT
        self.app = web.Application()
        self.runner: Optional[web.AppRunner] = None

        # Setup routes
        self._setup_routes()

    def _setup_routes(self) -> None:
        """Setup HTTP routes."""
        self.app.router.add_post("/webhook", self.handle_webhook)
        self.app.router.add_get("/webhook/health", self.handle_health)
        self.app.router.add_get("/webhook/status", self.handle_status)

    async def handle_webhook(self, request: web.Request) -> web.Response:
        """
        Handle incoming webhook POST request.

        Args:
            request: aiohttp request

        Returns:
            JSON response
        """
        try:
            # Authenticate request if token is configured
            if settings.WEBHOOK_SECRET_TOKEN:
                auth_header = request.headers.get("Authorization", "")
                expected_token = f"Bearer {settings.WEBHOOK_SECRET_TOKEN}"

                if not auth_header or auth_header != expected_token:
                    client_ip = request.remote
                    logger.warning(f"Unauthorized webhook request from {client_ip}")
                    return web.json_response(
                        {"status": "error", "message": "Unauthorized"},
                        status=401
                    )

            # Parse JSON payload
            try:
                event_data = await request.json()
            except json.JSONDecodeError:
                logger.warning("Invalid JSON in webhook request")
                return web.json_response(
                    {"status": "error", "message": "Invalid JSON"},
                    status=400
                )

            # Log request
            client_ip = request.remote
            logger.info(f"Webhook received from {client_ip}: {event_data.get('event_type')}")

            # Process event
            result = await process_webhook_event(event_data)

            # Return response
            status_code = 200 if result["status"] == "success" else 400
            return web.json_response(result, status=status_code)

        except Exception as e:
            logger.error(f"Webhook handler error: {e}", exc_info=True)
            return web.json_response(
                {"status": "error", "message": "Internal server error"},
                status=500
            )

    async def handle_health(self, request: web.Request) -> web.Response:
        """
        Health check endpoint.

        Returns:
            JSON response with server status
        """
        return web.json_response({
            "status": "healthy",
            "service": "contract-rag-bot-webhook",
            "port": self.port
        })

    async def handle_status(self, request: web.Request) -> web.Response:
        """
        Status endpoint showing pending webhook events.

        Returns:
            JSON response with debouncer status
        """
        try:
            debouncer = get_debouncer()
            pending_events = await debouncer.get_pending_events()

            return web.json_response({
                "status": "ok",
                "pending_events_count": len(pending_events),
                "pending_events": pending_events,
                "debounce_seconds": debouncer.debounce_seconds
            })

        except Exception as e:
            logger.error(f"Status endpoint error: {e}")
            return web.json_response(
                {"status": "error", "message": str(e)},
                status=500
            )

    async def start(self) -> None:
        """Start the webhook server."""
        try:
            self.runner = web.AppRunner(self.app)
            await self.runner.setup()

            site = web.TCPSite(self.runner, self.host, self.port)
            await site.start()

            logger.info(f"Webhook server started on http://{self.host}:{self.port}")
            logger.info(f"  POST /webhook - receive webhook events")
            logger.info(f"  GET /webhook/health - health check")
            logger.info(f"  GET /webhook/status - view pending events")

        except Exception as e:
            logger.error(f"Failed to start webhook server: {e}", exc_info=True)
            raise

    async def stop(self) -> None:
        """Stop the webhook server."""
        if self.runner:
            await self.runner.cleanup()
            logger.info("Webhook server stopped")


# Singleton instance
_webhook_server: Optional[WebhookServer] = None


def get_webhook_server() -> WebhookServer:
    """
    Get singleton webhook server instance.

    Returns:
        WebhookServer instance
    """
    global _webhook_server
    if _webhook_server is None:
        _webhook_server = WebhookServer()
    return _webhook_server
