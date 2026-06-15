CREATE TABLE IF NOT EXISTS analytics_daily (
    id BIGSERIAL PRIMARY KEY,
    url_id BIGINT NOT NULL REFERENCES urls(id) ON DELETE CASCADE,
    day DATE NOT NULL,
    click_count INT NOT NULL DEFAULT 0,
    top_country VARCHAR(100),
    top_referrer TEXT,
    UNIQUE (url_id, day)
);

CREATE INDEX IF NOT EXISTS idx_analytics_daily_url_day ON analytics_daily (url_id, day);
