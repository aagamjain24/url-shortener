from abc import ABC, abstractmethod
from typing import Optional
from datetime import date, datetime
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker


class UrlRepository(ABC):
    @abstractmethod
    async def save(self, long_url: str, short_code: str, custom_alias: Optional[str],
                   campaign_tag: Optional[str]) -> int:
        ...

    @abstractmethod
    async def find_by_code(self, code: str) -> Optional[dict]:
        ...

    @abstractmethod
    async def delete_by_code(self, code: str) -> bool:
        ...

    @abstractmethod
    async def get_analytics(self, url_id: int) -> dict:
        ...

    @abstractmethod
    async def get_clicks_over_time(self, url_id: int) -> list[dict]:
        ...

    @abstractmethod
    async def insert_click_event(self, url_id: int, ip: Optional[str], country: Optional[str],
                                 device: Optional[str], browser: Optional[str], referrer: Optional[str]) -> None:
        ...

    @abstractmethod
    async def upsert_daily_analytics(self, url_id: int, day: date, country: Optional[str],
                                     referrer: Optional[str]) -> None:
        ...

    @abstractmethod
    async def check_alias_available(self, alias: str) -> bool:
        ...


class PostgresUrlRepository(UrlRepository):
    def __init__(self, database_url: str):
        self.engine = create_async_engine(database_url, pool_size=10, max_overflow=20)
        self.session_factory = async_sessionmaker(self.engine, class_=AsyncSession)

    async def save(self, long_url: str, short_code: str, custom_alias: Optional[str],
                   campaign_tag: Optional[str]) -> int:
        async with self.session_factory() as session:
            result = await session.execute(
                text("""
                    INSERT INTO urls (long_url, short_code, custom_alias, campaign_tag)
                    VALUES (:long_url, :short_code, :custom_alias, :campaign_tag)
                    RETURNING id
                """),
                {"long_url": long_url, "short_code": short_code,
                 "custom_alias": custom_alias, "campaign_tag": campaign_tag}
            )
            await session.commit()
            return result.scalar_one()

    async def find_by_code(self, code: str) -> Optional[dict]:
        async with self.session_factory() as session:
            result = await session.execute(
                text("""
                    SELECT id, long_url, short_code, custom_alias, campaign_tag,
                           created_at, expires_at
                    FROM urls WHERE short_code = :code
                """),
                {"code": code}
            )
            row = result.mappings().first()
            if row is None:
                return None
            return dict(row)

    async def delete_by_code(self, code: str) -> bool:
        async with self.session_factory() as session:
            result = await session.execute(
                text("DELETE FROM urls WHERE short_code = :code RETURNING id"),
                {"code": code}
            )
            await session.commit()
            return result.rowcount > 0

    async def get_analytics(self, url_id: int) -> dict:
        async with self.session_factory() as session:
            result = await session.execute(
                text("""
                    SELECT COALESCE(SUM(click_count), 0) as total_clicks
                    FROM analytics_daily WHERE url_id = :url_id
                """),
                {"url_id": url_id}
            )
            total = result.scalar_one()

            countries = await session.execute(
                text("""
                    SELECT country, COUNT(*) as cnt
                    FROM click_events
                    WHERE url_id = :url_id AND country IS NOT NULL
                    GROUP BY country ORDER BY cnt DESC LIMIT 10
                """),
                {"url_id": url_id}
            )

            devices = await session.execute(
                text("""
                    SELECT device_type, COUNT(*) as cnt
                    FROM click_events
                    WHERE url_id = :url_id AND device_type IS NOT NULL
                    GROUP BY device_type ORDER BY cnt DESC LIMIT 10
                """),
                {"url_id": url_id}
            )

            referrers = await session.execute(
                text("""
                    SELECT referrer, COUNT(*) as cnt
                    FROM click_events
                    WHERE url_id = :url_id AND referrer IS NOT NULL
                    GROUP BY referrer ORDER BY cnt DESC LIMIT 10
                """),
                {"url_id": url_id}
            )

            return {
                "total_clicks": total,
                "top_countries": [{"country": r.country, "count": r.cnt} for r in countries],
                "top_devices": [{"device": r.device_type, "count": r.cnt} for r in devices],
                "top_referrers": [{"referrer": r.referrer, "count": r.cnt} for r in referrers],
            }

    async def get_clicks_over_time(self, url_id: int) -> list[dict]:
        async with self.session_factory() as session:
            result = await session.execute(
                text("""
                    SELECT day::text, click_count
                    FROM analytics_daily
                    WHERE url_id = :url_id
                    ORDER BY day ASC
                """),
                {"url_id": url_id}
            )
            return [{"date": r.day, "clicks": r.click_count} for r in result]

    async def insert_click_event(self, url_id: int, ip: Optional[str], country: Optional[str],
                                 device: Optional[str], browser: Optional[str], referrer: Optional[str]) -> None:
        async with self.session_factory() as session:
            await session.execute(
                text("""
                    INSERT INTO click_events (url_id, ip_address, country, device_type, browser, referrer)
                    VALUES (:url_id, :ip, :country, :device, :browser, :referrer)
                """),
                {"url_id": url_id, "ip": ip, "country": country,
                 "device": device, "browser": browser, "referrer": referrer}
            )
            await session.commit()

    async def upsert_daily_analytics(self, url_id: int, day: date, country: Optional[str],
                                     referrer: Optional[str]) -> None:
        async with self.session_factory() as session:
            await session.execute(
                text("""
                    INSERT INTO analytics_daily (url_id, day, click_count, top_country, top_referrer)
                    VALUES (:url_id, :day, 1, :country, :referrer)
                    ON CONFLICT (url_id, day)
                    DO UPDATE SET click_count = analytics_daily.click_count + 1
                """),
                {"url_id": url_id, "day": day, "country": country, "referrer": referrer}
            )
            await session.commit()

    async def check_alias_available(self, alias: str) -> bool:
        async with self.session_factory() as session:
            result = await session.execute(
                text("SELECT 1 FROM urls WHERE short_code = :alias"),
                {"alias": alias}
            )
            return result.first() is None
