import asyncio
import json
from datetime import datetime
from aiokafka import AIOKafkaConsumer
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from config import settings
from enrichment import parse_device, parse_browser, geo_lookup
from repository import AnalyticsRepository

repo = AnalyticsRepository(settings.database_url, settings.redis_url)
engine = create_async_engine(settings.database_url, pool_size=2)
session_factory = async_sessionmaker(engine, class_=AsyncSession)


async def resolve_url_id(short_code: str) -> int | None:
    async with session_factory() as session:
        result = await session.execute(
            text("SELECT id FROM urls WHERE short_code = :sc"),
            {"sc": short_code},
        )
        row = result.first()
        return row[0] if row else None


async def process_event(msg: dict):
    short_code = msg.get("short_code")
    if not short_code:
        return

    url_id = await resolve_url_id(short_code)
    if url_id is None:
        return

    ts = datetime.fromtimestamp(msg["timestamp"])
    ip = msg.get("ip", "")
    user_agent = msg.get("user_agent", "")
    referrer = msg.get("referrer", "")

    country = geo_lookup(ip)
    device = parse_device(user_agent)
    browser = parse_browser(user_agent)

    await repo.insert_click_event(
        url_id=url_id,
        clicked_at=ts,
        ip=ip if ip else None,
        country=country,
        device=device,
        browser=browser,
        referrer=referrer if referrer else None,
    )

    await repo.upsert_daily_analytics(url_id, ts.date())
    await repo.invalidate_analytics_cache(short_code)


async def main():
    consumer = AIOKafkaConsumer(
        "click-events",
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id="analytics-consumer",
        auto_offset_reset="earliest",
        value_deserializer=lambda v: json.loads(v.decode()),
    )

    await consumer.start()
    print("Analytics consumer started...")

    try:
        async for msg in consumer:
            try:
                await process_event(msg.value)
            except Exception as e:
                print(f"Error processing event: {e}")
    finally:
        await consumer.stop()


if __name__ == "__main__":
    asyncio.run(main())
