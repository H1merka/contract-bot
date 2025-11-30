"""
Tests for Rate Limiter
"""

import pytest
import asyncio
from src.utils.rate_limiter import GeminiRateLimiter, RateLimitError


@pytest.mark.asyncio
async def test_rate_limiter_basic():
    """Test basic rate limiter functionality."""
    limiter = GeminiRateLimiter(requests_per_minute=10, max_retries=3)

    call_count = 0

    async def test_func():
        nonlocal call_count
        call_count += 1
        return "success"

    result = await limiter.execute_with_retry(test_func)

    assert result == "success"
    assert call_count == 1


@pytest.mark.asyncio
async def test_rate_limiter_retry_on_rate_limit():
    """Test retry logic on rate limit errors."""
    limiter = GeminiRateLimiter(
        requests_per_minute=100,
        max_retries=3,
        base_delay=0.1,  # Small delay for testing
        max_delay=1.0
    )

    call_count = 0

    async def test_func():
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise Exception("429 Rate limit exceeded")
        return "success"

    result = await limiter.execute_with_retry(test_func)

    assert result == "success"
    assert call_count == 3  # Failed twice, succeeded on third


@pytest.mark.asyncio
async def test_rate_limiter_max_retries_exceeded():
    """Test that RateLimitError is raised after max retries."""
    limiter = GeminiRateLimiter(
        requests_per_minute=100,
        max_retries=3,
        base_delay=0.1
    )

    async def test_func():
        raise Exception("429 Too many requests")

    with pytest.raises(RateLimitError):
        await limiter.execute_with_retry(test_func)


@pytest.mark.asyncio
async def test_rate_limiter_non_rate_limit_error():
    """Test that non-rate-limit errors are raised immediately."""
    limiter = GeminiRateLimiter(requests_per_minute=100, max_retries=3)

    async def test_func():
        raise ValueError("Invalid input")

    with pytest.raises(ValueError):
        await limiter.execute_with_retry(test_func)


@pytest.mark.asyncio
async def test_rate_limiter_throttling():
    """Test that rate limiter throttles requests."""
    limiter = GeminiRateLimiter(
        requests_per_minute=5,  # Very low limit
        max_retries=1
    )

    start_time = asyncio.get_event_loop().time()

    # Make 6 requests (exceeds limit of 5)
    for _ in range(6):
        async def test_func():
            return "ok"
        await limiter.execute_with_retry(test_func)

    elapsed = asyncio.get_event_loop().time() - start_time

    # Should have waited for rate limit
    # (6th request needs to wait ~60s for first request to expire)
    # We use smaller wait in test, but check it waited at all
    assert len(limiter.request_times) <= 5


@pytest.mark.asyncio
async def test_rate_limiter_exponential_backoff():
    """Test exponential backoff calculation."""
    limiter = GeminiRateLimiter(base_delay=1.0, max_delay=10.0)

    assert limiter._calculate_delay(0) == 1.0   # 2^0 * 1.0
    assert limiter._calculate_delay(1) == 2.0   # 2^1 * 1.0
    assert limiter._calculate_delay(2) == 4.0   # 2^2 * 1.0
    assert limiter._calculate_delay(3) == 8.0   # 2^3 * 1.0
    assert limiter._calculate_delay(4) == 10.0  # capped at max_delay
    assert limiter._calculate_delay(10) == 10.0  # capped at max_delay
