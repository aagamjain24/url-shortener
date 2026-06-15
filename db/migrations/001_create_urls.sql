CREATE TABLE IF NOT EXISTS urls (
    id BIGSERIAL PRIMARY KEY,
    short_code VARCHAR(12) NOT NULL UNIQUE,
    long_url TEXT NOT NULL,
    custom_alias VARCHAR(128),
    campaign_tag VARCHAR(128),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ,
    owner_id BIGINT
);

CREATE INDEX IF NOT EXISTS idx_urls_short_code ON urls (short_code);
