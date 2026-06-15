from datetime import datetime, date
from typing import Optional
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
import redis.asyncio as aioredis


class AnalyticsRepository:
    def __init__(self, database_url: str, redis_url: str):
        self.engine = create_async_engine(database_url, pool_size=5)
        self.session_factory = async_sessionmaker(self.engine, class_=AsyncSession)
        self.redis = aioredis.from_url(redis_url, decode_responses=True)

    async def insert_click_event(self, url_id: int, clicked_at: datetime,
                                 ip: Optional[str], country: Optional[str],
                                 device: Optional[str], browser: Optional[str],
                                 referrer: Optional[str]) -> None:
        async with self.session_factory() as session:
            await session.execute(
                text("""
                    INSERT INTO click_events (url_id, clicked_at, ip_address, country, device_type, browser, referrer)
                    VALUES (:url_id, :clicked_at, :ip, :country, :device, :browser, :referrer)
                """),
                {"url_id": url_id, "clicked_at": clicked_at, "ip": ip,
                 "country": country, "device": device, "browser": browser, "referrer": referrer}
            )
            await session.commit()

    async def upsert_daily_analytics(self, url_id: int, day: date) -> None:
        async with self.session_factory() as session:
            await session.execute(
                text("""
                    INSERT INTO analytics_daily (url_id, day, click_count)
                    VALUES (:url_id, :day, 1)
                    ON CONFLICT (url_id, day)
                    DO UPDATE SET click_count = analytics_daily.click_count + 1
                """),
                {"url_id": url_id, "day": day}
            )
            await session.commit()

    async def invalidate_analytics_cache(self, short_code: str) -> None:
        await self.redis.delete(f"analytics:{short_code}")
