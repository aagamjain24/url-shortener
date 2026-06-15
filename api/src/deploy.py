import asyncio
import os
import time
from datetime import datetime
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel, HttpUrl
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker


# --- Base62 Encoder ---
class Base62Encoder:
    CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    BASE = len(CHARS)

    def encode(self, id: int) -> str:
        if id == 0:
            return self.CHARS[0]
        code = []
        while id > 0:
            code.append(self.CHARS[id % self.BASE])
            id //= self.BASE
        return "".join(reversed(code))


encoder = Base62Encoder()

# --- Schemas ---
class ShortenRequest(BaseModel):
    long_url: HttpUrl
    custom_alias: Optional[str] = None
    campaign_tag: Optional[str] = None

class ShortenResponse(BaseModel):
    short_url: str
    short_code: str
    long_url: str

# --- Database ---
db_url = os.environ["DATABASE_URL"]
if db_url.startswith("postgresql://") and "+asyncpg" not in db_url:
    db_url = db_url.replace("postgresql://", "postgresql+asyncpg://", 1)

engine = create_async_engine(db_url, pool_size=5, max_overflow=10)
session_factory = async_sessionmaker(engine, class_=AsyncSession)

# --- Async analytics queue ---
click_queue: asyncio.Queue[dict] = asyncio.Queue()

# --- Static files ---
STATIC_DIR = Path(__file__).parent / "static"


def _parse_device(ua: str) -> str:
    ua_lower = ua.lower()
    if not ua:
        return "unknown"
    if "mobile" in ua_lower or "android" in ua_lower or "iphone" in ua_lower:
        return "mobile"
    if "tablet" in ua_lower or "ipad" in ua_lower:
        return "tablet"
    if "bot" in ua_lower or "crawler" in ua_lower or "spider" in ua_lower:
        return "bot"
    return "desktop"


async def process_click(event: dict):
    short_code = event.get("short_code")
    if not short_code:
        return

    async with session_factory() as session:
        url_row = await session.execute(
            text("SELECT id FROM urls WHERE short_code = :sc"), {"sc": short_code}
        )
        row = url_row.first()
        if not row:
            return
        url_id = row[0]

        ts = datetime.fromtimestamp(event["timestamp"])
        ip = event.get("ip", "")
        ua = event.get("user_agent", "")
        referrer = event.get("referrer", "")
        device = _parse_device(ua)

        await session.execute(
            text("""
                INSERT INTO click_events (url_id, clicked_at, ip_address, device_type, referrer)
                VALUES (:url_id, :ts, :ip, :device, :referrer)
            """),
            {"url_id": url_id, "ts": ts, "ip": ip or None,
             "device": device, "referrer": referrer or None},
        )

        today = ts.date()
        await session.execute(
            text("""
                INSERT INTO analytics_daily (url_id, day, click_count)
                VALUES (:url_id, :day, 1)
                ON CONFLICT (url_id, day)
                DO UPDATE SET click_count = analytics_daily.click_count + 1
            """),
            {"url_id": url_id, "day": today},
        )
        await session.commit()


async def analytics_worker():
    while True:
        try:
            event = await click_queue.get()
            await process_click(event)
        except Exception as e:
            print(f"Analytics worker error: {e}")
        finally:
            click_queue.task_done()


async def init_db():
    async with session_factory() as session:
        await session.execute(text("SELECT 1"))
        statements = [
            """CREATE TABLE IF NOT EXISTS urls (
                id BIGSERIAL PRIMARY KEY,
                short_code VARCHAR(12) NOT NULL UNIQUE,
                long_url TEXT NOT NULL,
                custom_alias VARCHAR(128),
                campaign_tag VARCHAR(128),
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                expires_at TIMESTAMPTZ,
                owner_id BIGINT
            )""",
            """CREATE TABLE IF NOT EXISTS click_events (
                id BIGSERIAL PRIMARY KEY,
                url_id BIGINT NOT NULL REFERENCES urls(id) ON DELETE CASCADE,
                clicked_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                ip_address VARCHAR(45),
                country VARCHAR(100),
                device_type VARCHAR(50),
                browser VARCHAR(100),
                referrer TEXT
            )""",
            """CREATE TABLE IF NOT EXISTS analytics_daily (
                id BIGSERIAL PRIMARY KEY,
                url_id BIGINT NOT NULL REFERENCES urls(id) ON DELETE CASCADE,
                day DATE NOT NULL,
                click_count INT NOT NULL DEFAULT 0,
                top_country VARCHAR(100),
                top_referrer TEXT,
                UNIQUE (url_id, day)
            )""",
            "CREATE INDEX IF NOT EXISTS idx_urls_short_code ON urls (short_code)",
            "CREATE INDEX IF NOT EXISTS idx_click_events_url_id ON click_events (url_id)",
            "CREATE INDEX IF NOT EXISTS idx_click_events_url_clicked ON click_events (url_id, clicked_at)",
            "CREATE INDEX IF NOT EXISTS idx_analytics_daily_url_day ON analytics_daily (url_id, day)",
        ]
        for stmt in statements:
            await session.execute(text(stmt))
        await session.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    task = asyncio.create_task(analytics_worker())
    yield
    task.cancel()


app = FastAPI(title="URL Shortener", version="1.0.0", lifespan=lifespan)

assets_dir = STATIC_DIR / "assets"
if assets_dir.exists():
    app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")


@app.get("/")
async def serve_index():
    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        return Response(content=index_path.read_text(), media_type="text/html")
    return {"status": "API running"}


@app.post("/api/shorten", response_model=ShortenResponse, status_code=201)
async def create_short_url(body: ShortenRequest):
    long_url = str(body.long_url)
    custom_alias = body.custom_alias
    campaign_tag = body.campaign_tag

    async with session_factory() as session:
        if custom_alias:
            existing = await session.execute(
                text("SELECT 1 FROM urls WHERE short_code = :sc"), {"sc": custom_alias}
            )
            if existing.first():
                raise HTTPException(status_code=409, detail="Custom alias already taken")
            short_code = custom_alias
            await session.execute(
                text("""
                    INSERT INTO urls (long_url, short_code, custom_alias, campaign_tag)
                    VALUES (:url, :sc, :alias, :tag)
                """),
                {"url": long_url, "sc": short_code, "alias": custom_alias, "tag": campaign_tag},
            )
        else:
            result = await session.execute(text("SELECT nextval('urls_id_seq')"))
            next_id = result.scalar()
            short_code = encoder.encode(next_id)
            await session.execute(
                text("""
                    INSERT INTO urls (id, long_url, short_code, campaign_tag)
                    VALUES (:id, :url, :sc, :tag)
                """),
                {"id": next_id, "url": long_url, "sc": short_code, "tag": campaign_tag},
            )
        await session.commit()

    return ShortenResponse(short_url=f"/{short_code}", short_code=short_code, long_url=long_url)


@app.get("/{short_code}")
async def redirect(short_code: str, request: Request):
    async with session_factory() as session:
        row = await session.execute(
            text("SELECT id, long_url, expires_at FROM urls WHERE short_code = :sc"),
            {"sc": short_code},
        )
        url_data = row.mappings().first()
        if not url_data:
            raise HTTPException(status_code=404, detail="Short URL not found")

        expires = url_data["expires_at"]
        if expires and expires.timestamp() < time.time():
            raise HTTPException(status_code=410, detail="This link has expired")

        await click_queue.put({
            "short_code": short_code,
            "timestamp": time.time(),
            "ip": request.client.host if request.client else "",
            "user_agent": request.headers.get("user-agent", ""),
            "referrer": request.headers.get("referer", ""),
        })

        return RedirectResponse(url=url_data["long_url"], status_code=302)


@app.get("/api/urls/{short_code}")
async def get_url_metadata(short_code: str):
    async with session_factory() as session:
        row = await session.execute(
            text("SELECT * FROM urls WHERE short_code = :sc"), {"sc": short_code}
        )
        data = row.mappings().first()
        if not data:
            raise HTTPException(status_code=404, detail="Short URL not found")
        return dict(data)


@app.delete("/api/urls/{short_code}", status_code=204)
async def delete_url(short_code: str):
    async with session_factory() as session:
        result = await session.execute(
            text("DELETE FROM urls WHERE short_code = :sc RETURNING id"), {"sc": short_code}
        )
        await session.commit()
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Short URL not found")


@app.get("/api/analytics/{short_code}")
async def get_analytics(short_code: str):
    async with session_factory() as session:
        url_row = await session.execute(
            text("SELECT id FROM urls WHERE short_code = :sc"), {"sc": short_code}
        )
        url_data = url_row.mappings().first()
        if not url_data:
            raise HTTPException(status_code=404, detail="Short URL not found")
        url_id = url_data["id"]

        total = await session.execute(
            text("SELECT COALESCE(SUM(click_count), 0) FROM analytics_daily WHERE url_id = :uid"),
            {"uid": url_id},
        )

        countries = await session.execute(
            text("""
                SELECT country, COUNT(*) as cnt FROM click_events
                WHERE url_id = :uid AND country IS NOT NULL
                GROUP BY country ORDER BY cnt DESC LIMIT 10
            """),
            {"uid": url_id},
        )

        devices = await session.execute(
            text("""
                SELECT device_type, COUNT(*) as cnt FROM click_events
                WHERE url_id = :uid AND device_type IS NOT NULL
                GROUP BY device_type ORDER BY cnt DESC LIMIT 10
            """),
            {"uid": url_id},
        )

        referrers = await session.execute(
            text("""
                SELECT referrer, COUNT(*) as cnt FROM click_events
                WHERE url_id = :uid AND referrer IS NOT NULL
                GROUP BY referrer ORDER BY cnt DESC LIMIT 10
            """),
            {"uid": url_id},
        )

        time_data = await session.execute(
            text("""
                SELECT day::text, click_count FROM analytics_daily
                WHERE url_id = :uid ORDER BY day ASC
            """),
            {"uid": url_id},
        )

        return {
            "short_code": short_code,
            "total_clicks": total.scalar() or 0,
            "clicks_over_time": [{"date": r.day, "clicks": r.click_count} for r in time_data],
            "top_countries": [{"country": r.country, "count": r.cnt} for r in countries],
            "top_devices": [{"device": r.device_type, "count": r.cnt} for r in devices],
            "top_referrers": [{"referrer": r.referrer, "count": r.cnt} for r in referrers],
        }


@app.get("/health")
async def health():
    return {"status": "ok"}
