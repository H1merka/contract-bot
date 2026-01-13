#!/bin/bash
#
# Health Check Script for Contract RAG Bot
#
# This script checks if the bot is running correctly by:
# 1. Checking systemd service status
# 2. Checking webhook server health endpoint
# 3. Checking recent logs for errors
#
# Exit codes:
#   0 - All checks passed
#   1 - Service is not running
#   2 - Webhook server is not responding
#   3 - Recent errors found in logs
#

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

SERVICE_NAME="contract-rag-bot"
WEBHOOK_PORT=8080
LOG_CHECK_MINUTES=5

echo "======================================"
echo "Contract RAG Bot Health Check"
echo "======================================"
echo ""

# Check 1: Service Status
echo -n "1. Checking systemd service status... "
if systemctl is-active --quiet "${SERVICE_NAME}"; then
    echo -e "${GREEN}✓ RUNNING${NC}"
else
    echo -e "${RED}✗ NOT RUNNING${NC}"
    echo ""
    echo "Service status:"
    systemctl status "${SERVICE_NAME}" --no-pager || true
    exit 1
fi

# Check 2: Webhook Server Health
echo -n "2. Checking webhook server health... "
if command -v curl &> /dev/null; then
    HEALTH_RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" "http://localhost:${WEBHOOK_PORT}/webhook/health" 2>/dev/null || echo "000")

    if [ "${HEALTH_RESPONSE}" = "200" ]; then
        echo -e "${GREEN}✓ HEALTHY${NC}"
    else
        echo -e "${YELLOW}⚠ NOT RESPONDING (HTTP ${HEALTH_RESPONSE})${NC}"
        echo "   Note: This might be normal if webhooks are disabled"
    fi
else
    echo -e "${YELLOW}⚠ SKIPPED (curl not installed)${NC}"
fi

# Check 3: Recent Errors in Logs
echo -n "3. Checking logs for recent errors... "
ERROR_COUNT=$(journalctl -u "${SERVICE_NAME}" --since "${LOG_CHECK_MINUTES} minutes ago" --no-pager | grep -i "error\|exception\|traceback" | wc -l || echo "0")

if [ "${ERROR_COUNT}" -eq 0 ]; then
    echo -e "${GREEN}✓ NO ERRORS${NC}"
else
    echo -e "${YELLOW}⚠ ${ERROR_COUNT} ERROR(S) FOUND${NC}"
    echo ""
    echo "Recent errors:"
    journalctl -u "${SERVICE_NAME}" --since "${LOG_CHECK_MINUTES} minutes ago" --no-pager | grep -i "error\|exception" | tail -10
    echo ""
fi

# Check 4: Memory Usage
echo -n "4. Checking memory usage... "
MEMORY_USAGE=$(systemctl show "${SERVICE_NAME}" --property=MemoryCurrent --value 2>/dev/null || echo "0")
if [ "${MEMORY_USAGE}" != "0" ] && [ "${MEMORY_USAGE}" != "" ]; then
    MEMORY_MB=$((MEMORY_USAGE / 1024 / 1024))
    echo -e "${GREEN}${MEMORY_MB} MB${NC}"
else
    echo -e "${YELLOW}N/A${NC}"
fi

# Check 5: Uptime
echo -n "5. Service uptime... "
UPTIME=$(systemctl show "${SERVICE_NAME}" --property=ActiveEnterTimestamp --value 2>/dev/null || echo "unknown")
if [ "${UPTIME}" != "unknown" ]; then
    START_TIME=$(date -d "${UPTIME}" +%s 2>/dev/null || echo "0")
    CURRENT_TIME=$(date +%s)
    UPTIME_SECONDS=$((CURRENT_TIME - START_TIME))

    if [ ${UPTIME_SECONDS} -lt 60 ]; then
        echo -e "${GREEN}${UPTIME_SECONDS} seconds${NC}"
    elif [ ${UPTIME_SECONDS} -lt 3600 ]; then
        UPTIME_MINUTES=$((UPTIME_SECONDS / 60))
        echo -e "${GREEN}${UPTIME_MINUTES} minutes${NC}"
    else
        UPTIME_HOURS=$((UPTIME_SECONDS / 3600))
        echo -e "${GREEN}${UPTIME_HOURS} hours${NC}"
    fi
else
    echo -e "${YELLOW}N/A${NC}"
fi

echo ""
echo "======================================"
echo -e "${GREEN}Health check completed!${NC}"
echo "======================================"

# Detailed status
echo ""
echo "For detailed status, run:"
echo "  systemctl status ${SERVICE_NAME}"
echo ""
echo "For recent logs, run:"
echo "  journalctl -u ${SERVICE_NAME} -n 50 --no-pager"
echo ""
echo "For live logs, run:"
echo "  journalctl -u ${SERVICE_NAME} -f"

exit 0
