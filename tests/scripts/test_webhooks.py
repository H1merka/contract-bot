#!/usr/bin/env python3
"""
Manual test script for webhook functionality.

Usage:
    python tests/scripts/test_webhooks.py --health
    python tests/scripts/test_webhooks.py --status
    python tests/scripts/test_webhooks.py --send spreadsheet_update
    python tests/scripts/test_webhooks.py --help
"""

import argparse
import sys
import json
import requests
from pathlib import Path
from datetime import datetime

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.config import settings


def test_health_check(base_url: str, verbose: bool = False):
    """
    Test webhook health endpoint.

    Args:
        base_url: Base webhook URL
        verbose: Enable verbose output
    """
    print("=" * 60)
    print("TESTING: Webhook Health Check")
    print("=" * 60)

    url = f"{base_url}/webhook/health"
    print(f"\n🔍 Checking: {url}\n")

    try:
        response = requests.get(url, timeout=5)

        if response.status_code == 200:
            data = response.json()
            print("✅ Webhook server is healthy")
            print(f"\nResponse:")
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            print(f"❌ Health check failed: {response.status_code}")
            print(f"Response: {response.text}")

        return response.status_code == 200

    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to webhook server")
        print("   Is the server running?")
        return False

    except Exception as e:
        print(f"❌ Health check error: {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        return False


def test_status_check(base_url: str, verbose: bool = False):
    """
    Test webhook status endpoint.

    Args:
        base_url: Base webhook URL
        verbose: Enable verbose output
    """
    print("=" * 60)
    print("TESTING: Webhook Status")
    print("=" * 60)

    url = f"{base_url}/webhook/status"
    print(f"\n🔍 Checking: {url}\n")

    try:
        response = requests.get(url, timeout=5)

        if response.status_code == 200:
            data = response.json()
            print("✅ Status retrieved successfully")
            print(f"\nPending events: {data.get('pending_events_count', 0)}")
            print(f"Debounce window: {data.get('debounce_seconds', 0)}s")

            if verbose and data.get('pending_events'):
                print(f"\nPending events details:")
                print(json.dumps(data['pending_events'], indent=2, ensure_ascii=False))

        else:
            print(f"❌ Status check failed: {response.status_code}")
            print(f"Response: {response.text}")

        return response.status_code == 200

    except Exception as e:
        print(f"❌ Status check error: {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        return False


def send_test_webhook(
    base_url: str,
    event_type: str,
    token: str = None,
    verbose: bool = False
):
    """
    Send test webhook event.

    Args:
        base_url: Base webhook URL
        event_type: Event type (spreadsheet_update, document_update)
        token: Authentication token
        verbose: Enable verbose output
    """
    print("=" * 60)
    print("TESTING: Send Webhook Event")
    print("=" * 60)

    url = f"{base_url}/webhook"
    print(f"\n📤 Sending to: {url}")
    print(f"   Event type: {event_type}\n")

    # Prepare payload
    if event_type == "spreadsheet_update":
        payload = {
            "event_type": "spreadsheet_update",
            "resource_id": "test_spreadsheet_id",
            "operation": "UPDATE",
            "metadata": {
                "sheet_name": "Contract Registry 2025",
                "range": "A5:K5",
                "row": 5,
                "num_rows": 1,
                "num_columns": 11,
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "test": True
            }
        }
    elif event_type == "document_update":
        payload = {
            "event_type": "document_update",
            "resource_id": "test_document_id",
            "metadata": {
                "document_name": "Test Contract.docx",
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "test": True
            }
        }
    else:
        print(f"❌ Unknown event type: {event_type}")
        return False

    # Prepare headers
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"
        print(f"🔐 Using authentication token")
    elif settings.WEBHOOK_SECRET_TOKEN:
        headers["Authorization"] = f"Bearer {settings.WEBHOOK_SECRET_TOKEN}"
        print(f"🔐 Using token from .env")

    if verbose:
        print(f"\nPayload:")
        print(json.dumps(payload, indent=2, ensure_ascii=False))

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=10)

        print(f"\nResponse: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            print("✅ Webhook accepted")
            print(f"\nResponse:")
            print(json.dumps(data, indent=2, ensure_ascii=False))
            return True

        elif response.status_code == 401:
            print("❌ Unauthorized - check authentication token")
            return False

        else:
            print(f"❌ Webhook failed: {response.status_code}")
            print(f"Response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Send webhook error: {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        return False


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Test webhook functionality",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Check health
  python tests/scripts/test_webhooks.py --health

  # Check status
  python tests/scripts/test_webhooks.py --status

  # Send test webhook
  python tests/scripts/test_webhooks.py --send spreadsheet_update

  # With custom token
  python tests/scripts/test_webhooks.py --send spreadsheet_update --token "your_token"

  # Custom webhook URL
  python tests/scripts/test_webhooks.py --health --url http://example.com:8080
        """
    )

    parser.add_argument(
        "--health",
        action="store_true",
        help="Check webhook health"
    )

    parser.add_argument(
        "--status",
        action="store_true",
        help="Check webhook status"
    )

    parser.add_argument(
        "--send",
        type=str,
        choices=["spreadsheet_update", "document_update"],
        metavar="EVENT_TYPE",
        help="Send test webhook (spreadsheet_update or document_update)"
    )

    parser.add_argument(
        "--url",
        type=str,
        default=f"http://localhost:{settings.WEBHOOK_PORT}",
        metavar="URL",
        help="Webhook server URL (default: http://localhost:WEBHOOK_PORT)"
    )

    parser.add_argument(
        "--token",
        type=str,
        metavar="TOKEN",
        help="Authentication token (uses .env if not provided)"
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose output"
    )

    args = parser.parse_args()

    # Run tests
    success = True

    if args.health:
        success = test_health_check(args.url, args.verbose) and success

    if args.status:
        success = test_status_check(args.url, args.verbose) and success

    if args.send:
        success = send_test_webhook(
            args.url,
            args.send,
            args.token,
            args.verbose
        ) and success

    if not (args.health or args.status or args.send):
        parser.print_help()
        sys.exit(1)

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
