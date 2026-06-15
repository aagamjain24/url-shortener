import time
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
import redis.asyncio as aioredis


class RateLimiterMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, redis_url: str, limit: int = 100, window_seconds: int = 60):
        super().__init__(app)
        self.redis = aioredis.from_url(redis_url, decode_responses=True)
        self.limit = limit
        self.window = window_seconds

    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith("/api/") and request.method != "OPTIONS":
            ip = request.client.host if request.client else "unknown"
            key = f"rate:{ip}"
            now = time.time()
            window_start = now - self.window

            pipe = self.redis.pipeline()
            pipe.zremrangebyscore(key, 0, window_start)
            pipe.zcard(key)
            pipe.zadd(key, {str(now): now})
            pipe.expire(key, self.window)
            results = await pipe.execute()

            count = results[1]
            if count >= self.limit:
                retry_after = int(self.window - (now - window_start))
                return Response(
                    status_code=429,
                    content='{"detail":"Rate limit exceeded"}',
                    headers={"Retry-After": str(retry_after)},
                    media_type="application/json",
                )

        response = await call_next(request)
        return response
