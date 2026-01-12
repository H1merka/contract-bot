"""
Memory Monitoring Utility

Provides functions to monitor and log memory usage during PDF processing.
"""

import logging
import os
import psutil
from typing import Optional

logger = logging.getLogger(__name__)

# Memory warning threshold (in MB)
MEMORY_WARNING_THRESHOLD_MB = 500


def get_process_memory_mb() -> float:
    """
    Get current process memory usage in MB.

    Returns:
        Memory usage in megabytes
    """
    try:
        process = psutil.Process(os.getpid())
        memory_info = process.memory_info()
        memory_mb = memory_info.rss / 1024 / 1024  # Convert bytes to MB
        return memory_mb
    except Exception as e:
        logger.error(f"Failed to get memory info: {e}")
        return 0.0


def get_system_memory_mb() -> tuple[float, float, float]:
    """
    Get system memory statistics.

    Returns:
        Tuple of (total_mb, available_mb, percent_used)
    """
    try:
        memory = psutil.virtual_memory()
        total_mb = memory.total / 1024 / 1024
        available_mb = memory.available / 1024 / 1024
        percent_used = memory.percent
        return total_mb, available_mb, percent_used
    except Exception as e:
        logger.error(f"Failed to get system memory info: {e}")
        return 0.0, 0.0, 0.0


def log_memory_usage(context: str = "", threshold_mb: Optional[float] = None) -> float:
    """
    Log current memory usage with optional context.

    Args:
        context: Description of current operation
        threshold_mb: Optional threshold in MB - if exceeded, log as WARNING

    Returns:
        Current memory usage in MB
    """
    if threshold_mb is None:
        threshold_mb = MEMORY_WARNING_THRESHOLD_MB

    process_memory_mb = get_process_memory_mb()
    total_mb, available_mb, percent_used = get_system_memory_mb()

    message = (
        f"Memory usage"
        f"{': ' + context if context else ''} - "
        f"Process: {process_memory_mb:.1f}MB | "
        f"System: {percent_used:.1f}% used ({available_mb:.0f}MB available / {total_mb:.0f}MB total)"
    )

    # Log as warning if threshold exceeded
    if process_memory_mb >= threshold_mb:
        logger.warning(f"⚠️  HIGH MEMORY: {message}")
    else:
        logger.debug(message)

    return process_memory_mb


def check_memory_available(required_mb: float = 100) -> bool:
    """
    Check if sufficient memory is available.

    Args:
        required_mb: Required memory in MB

    Returns:
        True if sufficient memory available, False otherwise
    """
    try:
        memory = psutil.virtual_memory()
        available_mb = memory.available / 1024 / 1024

        if available_mb < required_mb:
            logger.warning(
                f"Low memory: only {available_mb:.0f}MB available "
                f"(required: {required_mb:.0f}MB)"
            )
            return False

        return True
    except Exception as e:
        logger.error(f"Failed to check available memory: {e}")
        return True  # Assume sufficient memory if check fails
