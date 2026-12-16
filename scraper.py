import json
import os
import time
from datetime import datetime, timezone

from autoflix_cli.defaults import DEFAULT_NEW_URL, DEFAULT_PLAYERS, DEFAULT_SOURCE_PORTAL
from autoflix_cli.scraping import coflix, french_stream, movix
from autoflix_cli.scraping.config import portals, wait_portals

DIST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist")


def resolve_provider(name, resolver_fn, fallback_key):
    start = time.time()
    fallback_url = portals.get(fallback_key) or DEFAULT_SOURCE_PORTAL.get(fallback_key, "")
    try:
        live_url = resolver_fn()
        if live_url:
            return {
                "active_url": live_url.rstrip("/"),
                "portal_url": fallback_url.rstrip("/"),
                "status": "ok",
                "latency_ms": int((time.time() - start) * 1000),
            }
    except Exception as e:
        return {
            "active_url": fallback_url.rstrip("/"),
            "portal_url": fallback_url.rstrip("/"),
            "status": f"fallback: {type(e).__name__}",
            "latency_ms": int((time.time() - start) * 1000),
        }
    return {
        "active_url": fallback_url.rstrip("/"),
        "portal_url": fallback_url.rstrip("/"),
        "status": "fallback",
        "latency_ms": int((time.time() - start) * 1000),
    }


def main():
    os.makedirs(DIST_DIR, exist_ok=True)
    wait_portals(timeout=15)

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    providers = {
        "french_stream": resolve_provider("french_stream", french_stream.get_website_url, "french-stream"),
        "coflix": resolve_provider("coflix", coflix.get_website_url, "coflix"),
        "movix": resolve_provider("movix", movix.get_website_url, "movix"),
    }

    config = {
        "version": 1,
        "updated_at": now_iso,
        "providers": providers,
        "portals": dict(portals) if portals else dict(DEFAULT_SOURCE_PORTAL),
        "url_rewrites": DEFAULT_NEW_URL,
        "players": DEFAULT_PLAYERS,
    }

    config_path = os.path.join(DIST_DIR, "config.json")
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

    headers_content = (
        "/*\n"
        "  Access-Control-Allow-Origin: *\n"
        "  Cache-Control: public, max-age=300, s-maxage=1800\n"
    )
    with open(os.path.join(DIST_DIR, "_headers"), "w", encoding="utf-8") as f:
        f.write(headers_content)

    index_html = (
        f"<!doctype html><html><body style='font-family:monospace;background:#111;color:#0f0;padding:24px'>"
        f"<h3>VOD Config Sync Active</h3><p>Updated: {now_iso}</p>"
        f"<p><a href='/config.json' style='color:#ffd700'>/config.json</a></p></body></html>"
    )
    with open(os.path.join(DIST_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_html)

    print(f"Generated {config_path} at {now_iso}")
    for name, info in providers.items():
        print(f"  - {name}: {info['active_url']} ({info['status']}, {info['latency_ms']}ms)")


if __name__ == "__main__":
    main()