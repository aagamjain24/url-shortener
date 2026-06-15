from fastapi import APIRouter, HTTPException
from ..services.repository import PostgresUrlRepository
from ..services.cache import RedisCacheProvider
from ..config import settings

router = APIRouter()

repo = PostgresUrlRepository(settings.database_url)
cache = RedisCacheProvider(settings.redis_url)


@router.get("/api/analytics/{short_code}")
async def get_analytics(short_code: str):
    url_data = await repo.find_by_code(short_code)
    if url_data is None:
        raise HTTPException(status_code=404, detail="Short URL not found")

    cached = await cache.get(f"analytics:{short_code}")
    if cached:
        import json
        return json.loads(cached)

    analytics = await repo.get_analytics(url_data["id"])
    clicks_over_time = await repo.get_clicks_over_time(url_data["id"])
    analytics["clicks_over_time"] = clicks_over_time
    analytics["short_code"] = short_code

    await cache.set(f"analytics:{short_code}", json.dumps(analytics, default=str), ttl=300)
    return analytics
