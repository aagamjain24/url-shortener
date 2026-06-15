import pytest
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.mark.asyncio
async def test_rate_limiter_under_limit():
    pipe = MagicMock()
    pipe.execute = AsyncMock(return_value=[0, 5, 1, True])

    redis_mock = MagicMock()
    redis_mock.pipeline.return_value = pipe

    with patch("src.middleware.rate_limiter.aioredis.from_url", return_value=redis_mock):
        from src.middleware.rate_limiter import RateLimiterMiddleware
        app = MagicMock()
        limiter = RateLimiterMiddleware(app, "redis://localhost:6379/0", limit=100)
        assert limiter.limit == 100
        assert limiter.window == 60


@pytest.mark.asyncio
async def test_rate_limiter_over_limit():
    pipe = MagicMock()
    pipe.execute = AsyncMock(return_value=[0, 100, 1, True])

    redis_mock = MagicMock()
    redis_mock.pipeline.return_value = pipe

    with patch("src.middleware.rate_limiter.aioredis.from_url", return_value=redis_mock):
        from src.middleware.rate_limiter import RateLimiterMiddleware
        app = MagicMock()
        limiter = RateLimiterMiddleware(app, "redis://localhost:6379/0", limit=100)
        request = MagicMock()
        request.url.path = "/api/shorten"
        request.method = "POST"
        request.client.host = "1.2.3.4"

        response = await limiter.dispatch(request, MagicMock())
        assert response.status_code == 429
