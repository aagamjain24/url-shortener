from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .controllers import url_controller, analytics_controller
from .middleware.rate_limiter import RateLimiterMiddleware
from .config import settings

app = FastAPI(title="URL Shortener", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    RateLimiterMiddleware,
    redis_url=settings.redis_url,
    limit=settings.rate_limit_per_minute,
)

app.include_router(url_controller.router)
app.include_router(analytics_controller.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
