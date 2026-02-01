"""
Rate Limiter for Gemini API

Implements exponential backoff retry logic and request throttling.
"""

import asyncio
import logging
import time
from typing import Callable, Any, TypeVar, Optional
from functools import wraps

logger = logging.getLogger(__name__)

T = TypeVar('T')


class RateLimitError(Exception):
    """Raised when rate limit is exceeded."""
    pass


class GeminiRateLimiter:
    """
    Rate limiter for Gemini API with exponential backoff.

    Features:
    - Exponential backoff for 429 errors
    - Request throttling to prevent hitting limits
    - Automatic retry with configurable attempts
    """

    def __init__(
        self,
        requests_per_minute: int = 1000,
        max_retries: int = 5,
        base_delay: float = 1.0,
        max_delay: float = 60.0
    ):
        """
        Initialize rate limiter.

        Args:
            requests_per_minute: Maximum requests per minute
            max_retries: Maximum number of retry attempts
            base_delay: Base delay for exponential backoff (seconds)
            max_delay: Maximum delay between retries (seconds)
        """
        self.requests_per_minute = requests_per_minute
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay

        # Request tracking
        self.request_times: list[float] = []
        self.lock = asyncio.Lock()

    async def _wait_if_needed(self) -> None:
        """Wait if we're approaching rate limit."""
        async with self.lock:
            current_time = time.time()

            # Remove requests older than 1 minute
            cutoff_time = current_time - 60
            self.request_times = [t for t in self.request_times if t > cutoff_time]

            # Check if we need to wait
            if len(self.request_times) >= self.requests_per_minute:
                # Calculate wait time until oldest request expires
                oldest_request = min(self.request_times)
                wait_time = 60 - (current_time - oldest_request)

                if wait_time > 0:
                    logger.warning(
                        f"Rate limit approaching, waiting {wait_time:.2f}s "
                        f"({len(self.request_times)}/{self.requests_per_minute} requests)"
                    )
                    await asyncio.sleep(wait_time)

            # Record this request
            self.request_times.append(time.time())

    def _calculate_delay(self, attempt: int) -> float:
        """
        Calculate exponential backoff delay.

        Args:
            attempt: Current attempt number (0-indexed)

        Returns:
            Delay in seconds
        """
        delay = self.base_delay * (2 ** attempt)
        return min(delay, self.max_delay)

    async def execute_with_retry(
        self,
        func: Callable[..., Any],
        *args,
        **kwargs
    ) -> Any:
        """
        Execute function with exponential backoff retry.

        Args:
            func: Async function to execute
            *args: Positional arguments for func
            **kwargs: Keyword arguments for func

        Returns:
            Result of func

        Raises:
            RateLimitError: If max retries exceeded
            Exception: Any other exception from func
        """
        last_exception = None

        for attempt in range(self.max_retries):
            try:
                # Wait if needed to respect rate limit
                await self._wait_if_needed()

                # Execute function
                result = await func(*args, **kwargs)
                return result

            except Exception as e:
                last_exception = e
                error_str = str(e).lower()

                # Check if it's a retryable error (rate limit OR server unavailable)
                is_retryable = any([
                    # Rate limit errors
                    '429' in error_str,
                    'rate limit' in error_str,
                    'quota' in error_str,
                    'too many requests' in error_str,
                    # Server errors (temporary unavailability)
                    '503' in error_str,
                    '504' in error_str,
                    'unavailable' in error_str,
                    'overloaded' in error_str,
                    'gateway' in error_str,
                    'service_unavailable' in error_str,
                ])

                if is_retryable:
                    delay = self._calculate_delay(attempt)
                    logger.warning(
                        f"Retryable error (attempt {attempt + 1}/{self.max_retries}), "
                        f"waiting {delay:.2f}s before retry: {str(e)[:200]}"
                    )
                    await asyncio.sleep(delay)
                else:
                    # Not a retryable error, re-raise immediately
                    raise

        # Max retries exceeded
        raise RateLimitError(
            f"Max retries ({self.max_retries}) exceeded: {last_exception}"
        )


# Singleton instances for different Gemini models
_embedding_limiter: Optional[GeminiRateLimiter] = None
_llm_limiter: Optional[GeminiRateLimiter] = None


def get_embedding_limiter() -> GeminiRateLimiter:
    """
    Get rate limiter for Gemini embedding API.

    Limits: 3000 requests/minute
    """
    global _embedding_limiter
    if _embedding_limiter is None:
        _embedding_limiter = GeminiRateLimiter(
            requests_per_minute=2900,  # Slightly below limit for safety
            max_retries=5,
            base_delay=2.0,
            max_delay=60.0
        )
    return _embedding_limiter


def get_llm_limiter() -> GeminiRateLimiter:
    """
    Get rate limiter for Gemini LLM API (flash-lite).

    Limits: 1000 requests/minute

    Note: Increased max_retries and max_delay to handle 503/504 errors
    when Gemini API is temporarily overloaded.
    """
    global _llm_limiter
    if _llm_limiter is None:
        _llm_limiter = GeminiRateLimiter(
            requests_per_minute=950,  # Slightly below limit for safety
            max_retries=10,  # Increased for server errors
            base_delay=3.0,  # Slightly longer base delay
            max_delay=120.0  # Up to 2 minutes between retries
        )
    return _llm_limiter


def with_rate_limit(limiter_func: Callable[[], GeminiRateLimiter]):
    """
    Decorator for adding rate limiting to async functions.

    Args:
        limiter_func: Function that returns a GeminiRateLimiter instance

    Example:
        @with_rate_limit(get_embedding_limiter)
        async def embed_text(text: str):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            limiter = limiter_func()
            return await limiter.execute_with_retry(func, *args, **kwargs)
        return wrapper
    return decorator
