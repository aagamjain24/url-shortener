from pydantic import BaseModel, HttpUrl
from typing import Optional
from datetime import datetime


class ShortenRequest(BaseModel):
    long_url: HttpUrl
    custom_alias: Optional[str] = None
    campaign_tag: Optional[str] = None


class ShortenResponse(BaseModel):
    short_url: str
    short_code: str
    long_url: str


class UrlMetadata(BaseModel):
    short_code: str
    long_url: str
    campaign_tag: Optional[str] = None
    created_at: datetime
    expires_at: Optional[datetime] = None


class ClickAnalytics(BaseModel):
    short_code: str
    total_clicks: int
    clicks_over_time: list[dict]
    top_countries: list[dict]
    top_devices: list[dict]
    top_referrers: list[dict]
