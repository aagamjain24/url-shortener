from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import text
from starlette.responses import RedirectResponse
from ..models.schemas import ShortenRequest, ShortenResponse
from ..services.encoder import Base62Encoder
from ..services.repository import PostgresUrlRepository
from ..services.cache import RedisCacheProvider
from ..kafka_producer import ClickEventProducer
from ..config import settings
import time

router = APIRouter()

encoder = Base62Encoder()
repo = PostgresUrlRepository(settings.database_url)
cache = RedisCacheProvider(settings.redis_url)
producer = ClickEventProducer(settings.kafka_bootstrap_servers)


@router.on_event("startup")
async def startup():
    await producer.start()


@router.on_event("shutdown")
async def shutdown():
    await producer.stop()


@router.post("/api/shorten", response_model=ShortenResponse, status_code=201)
async def create_short_url(body: ShortenRequest):
    long_url = str(body.long_url)
    custom_alias = body.custom_alias
    campaign_tag = body.campaign_tag

    if custom_alias:
        available = await repo.check_alias_available(custom_alias)
        if not available:
            raise HTTPException(status_code=409, detail="Custom alias already taken")
        short_code = custom_alias
        await repo.save(long_url, short_code, custom_alias=custom_alias, campaign_tag=campaign_tag)
    else:
        async with repo.session_factory() as session:
            result = await session.execute(text("SELECT nextval('urls_id_seq')"))
            next_id = result.scalar()
            short_code = encoder.encode(next_id)
            await session.execute(
                text("""
                    INSERT INTO urls (id, long_url, short_code, campaign_tag)
                    VALUES (:id, :long_url, :short_code, :campaign_tag)
                """),
                {"id": next_id, "long_url": long_url, "short_code": short_code, "campaign_tag": campaign_tag}
            )
            await session.commit()

    await cache.set(f"short:{short_code}", long_url, ttl=86400)
    return ShortenResponse(
        short_url=f"/{short_code}",
        short_code=short_code,
        long_url=long_url,
    )


@router.get("/{short_code}")
async def redirect(short_code: str, request: Request):
    long_url = await cache.get(f"short:{short_code}")
    if long_url is None:
        url_data = await repo.find_by_code(short_code)
        if url_data is None:
            raise HTTPException(status_code=404, detail="Short URL not found")
        long_url = url_data["long_url"]
        await cache.set(f"short:{short_code}", long_url, ttl=86400)

        if url_data.get("expires_at") and url_data["expires_at"].timestamp() < time.time():
            raise HTTPException(status_code=410, detail="This link has expired")
    else:
        if await cache.exists(f"expired:{short_code}"):
            raise HTTPException(status_code=410, detail="This link has expired")

    ua_string = request.headers.get("user-agent", "")
    referrer = request.headers.get("referer", "")
    ip = request.client.host if request.client else ""

    await producer.publish_click({
        "url_id": 0,
        "short_code": short_code,
        "timestamp": time.time(),
        "ip": ip,
        "user_agent": ua_string,
        "referrer": referrer,
    })

    return RedirectResponse(url=long_url, status_code=302)


@router.get("/api/urls/{short_code}")
async def get_url_metadata(short_code: str):
    url_data = await repo.find_by_code(short_code)
    if url_data is None:
        raise HTTPException(status_code=404, detail="Short URL not found")
    return url_data


@router.delete("/api/urls/{short_code}", status_code=204)
async def delete_url(short_code: str):
    deleted = await repo.delete_by_code(short_code)
    if not deleted:
        raise HTTPException(status_code=404, detail="Short URL not found")
    await cache.delete(f"short:{short_code}")
    await cache.set(f"expired:{short_code}", "1", ttl=86400)
