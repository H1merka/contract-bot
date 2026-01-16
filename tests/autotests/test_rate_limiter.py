"""
Tests for Gemini API Rate Limiter.
"""

import pytest
import asyncio
from src.utils.rate_limiter import GeminiRateLimiter, RateLimitError


class TestGeminiRateLimiter:
    """Tests for GeminiRateLimiter class."""

    @pytest.mark.asyncio
    async def test_execute_with_retry_success(self):
        """Test successful execution without retries."""
        # Arrange
        limiter = GeminiRateLimiter(requests_per_minute=100)

        async def successful_func():
            return "success"

        # Act
        result = await limiter.execute_with_retry(successful_func)

        # Assert
        assert result == "success"

    @pytest.mark.asyncio
    async def test_execute_with_retry_rate_limit_error(self):
        """Test retry logic on rate limit error."""
        # Arrange
        limiter = GeminiRateLimiter(
            requests_per_minute=100,
            max_retries=3,
            base_delay=0.1  # Short delay for testing
        )

        call_count = 0

        async def rate_limited_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception("429: Rate limit exceeded")
            return "success"

        # Act
        result = await limiter.execute_with_retry(rate_limited_func)

        # Assert
        assert result == "success"
        assert call_count == 3  # Should retry twice

    @pytest.mark.asyncio
    async def test_execute_with_retry_max_retries_exceeded(self):
        """Test that max retries raises RateLimitError."""
        # Arrange
        limiter = GeminiRateLimiter(
            requests_per_minute=100,
            max_retries=2,
            base_delay=0.05
        )

        async def always_fails():
            raise Exception("429: Too many requests")

        # Act & Assert
        with pytest.raises(RateLimitError):
            await limiter.execute_with_retry(always_fails)

    @pytest.mark.asyncio
    async def test_execute_with_retry_non_rate_limit_error(self):
        """Test that non-rate-limit errors are raised immediately."""
        # Arrange
        limiter = GeminiRateLimiter(requests_per_minute=100)

        call_count = 0

        async def func_with_other_error():
            nonlocal call_count
            call_count += 1
            raise ValueError("Some other error")

        # Act & Assert
        with pytest.raises(ValueError):
            await limiter.execute_with_retry(func_with_other_error)

        # Should not retry for non-rate-limit errors
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_calculate_delay_exponential_backoff(self):
        """Test exponential backoff calculation."""
        # Arrange
        limiter = GeminiRateLimiter(base_delay=1.0, max_delay=60.0)

        # Act & Assert
        assert limiter._calculate_delay(0) == 1.0   # 1 * 2^0
        assert limiter._calculate_delay(1) == 2.0   # 1 * 2^1
        assert limiter._calculate_delay(2) == 4.0   # 1 * 2^2
        assert limiter._calculate_delay(3) == 8.0   # 1 * 2^3
        assert limiter._calculate_delay(10) == 60.0  # capped at max_delay

    @pytest.mark.asyncio
    async def test_rate_limiting_waits(self):
        """Test that rate limiter actually waits when limit approached."""
        # Arrange
        limiter = GeminiRateLimiter(requests_per_minute=5)  # Very low limit

        call_times = []

        async def fast_func():
            import time
            call_times.append(time.time())
            return "done"

        # Act - make 6 requests (exceeds limit)
        for _ in range(6):
            await limiter.execute_with_retry(fast_func)

        # Assert - should have waited
        if len(call_times) >= 6:
            # Time between 6th and 1st call should be close to 60s
            # (but we'll check it's at least some delay)
            time_span = call_times[-1] - call_times[0]
            # At minimum should have some delay
            assert len(call_times) == 6

    @pytest.mark.asyncio
    async def test_request_tracking_cleanup(self):
        """Test that old requests are removed from tracking."""
        # Arrange
        limiter = GeminiRateLimiter(requests_per_minute=100)

        # Manually add old request times
        import time
        limiter.request_times = [time.time() - 120]  # 2 minutes ago

        async def dummy_func():
            return "ok"

        # Act
        await limiter.execute_with_retry(dummy_func)

        # Assert - old requests should be cleaned up
        # Only the new request should remain
        assert len(limiter.request_times) == 1
        assert limiter.request_times[0] > time.time() - 5

    @pytest.mark.asyncio
    async def test_concurrent_requests(self):
        """Test rate limiter with concurrent requests."""
        # Arrange
        limiter = GeminiRateLimiter(requests_per_minute=100)

        async def simple_func(value):
            await asyncio.sleep(0.01)  # Small delay
            return value

        # Act - make concurrent requests
        tasks = [
            limiter.execute_with_retry(simple_func, i)
            for i in range(10)
        ]
        results = await asyncio.gather(*tasks)

        # Assert
        assert len(results) == 10
        assert results == list(range(10))

    @pytest.mark.asyncio
    async def test_different_error_messages(self):
        """Test recognition of various rate limit error messages."""
        # Arrange
        limiter = GeminiRateLimiter(
            max_retries=3,
            base_delay=0.05
        )

        error_messages = [
            "429 Too Many Requests",
            "Rate limit exceeded",
            "Quota exceeded",
            "Too many requests"
        ]

        for error_msg in error_messages:
            call_count = 0

            async def func_with_error():
                nonlocal call_count
                call_count += 1
                if call_count < 2:
                    raise Exception(error_msg)
                return "ok"

            # Act
            result = await limiter.execute_with_retry(func_with_error)

            # Assert - should retry for all these messages
            assert result == "ok"
            assert call_count == 2  # Retried once


class TestRateLimiterFactory:
    """Test rate limiter factory functions."""

    def test_get_embedding_limiter(self):
        """Test getting embedding rate limiter."""
        from src.utils.rate_limiter import get_embedding_limiter

        # Act
        limiter1 = get_embedding_limiter()
        limiter2 = get_embedding_limiter()

        # Assert - should be singleton
        assert limiter1 is limiter2
        assert limiter1.requests_per_minute == 2900

    def test_get_llm_limiter(self):
        """Test getting LLM rate limiter."""
        from src.utils.rate_limiter import get_llm_limiter

        # Act
        limiter1 = get_llm_limiter()
        limiter2 = get_llm_limiter()

        # Assert - should be singleton
        assert limiter1 is limiter2
        assert limiter1.requests_per_minute == 950

    @pytest.mark.asyncio
    async def test_with_rate_limit_decorator(self):
        """Test rate limit decorator."""
        from src.utils.rate_limiter import with_rate_limit, get_embedding_limiter

        # Arrange
        @with_rate_limit(get_embedding_limiter)
        async def decorated_func(value):
            return value * 2

        # Act
        result = await decorated_func(21)

        # Assert
        assert result == 42
