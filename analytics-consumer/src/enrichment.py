from user_agents import parse as ua_parse


def parse_device(user_agent: str) -> str:
    if not user_agent:
        return "unknown"
    ua = ua_parse(user_agent)
    if ua.is_mobile:
        return "mobile"
    if ua.is_tablet:
        return "tablet"
    if ua.is_pc:
        return "desktop"
    if ua.is_bot:
        return "bot"
    return "other"


def parse_browser(user_agent: str) -> str:
    if not user_agent:
        return "unknown"
    ua = ua_parse(user_agent)
    return ua.browser.family if ua.browser.family else "unknown"


def geo_lookup(ip: str) -> str:
    if not ip or ip == "unknown":
        return "unknown"
    try:
        from geoip2 import database
        reader = database.Reader("/usr/share/GeoIP/GeoLite2-Country.mmdb")
        response = reader.country(ip)
        return response.country.iso_code or "unknown"
    except Exception:
        return "unknown"
