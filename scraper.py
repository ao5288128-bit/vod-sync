import json
import os
import shutil
import time
from datetime import datetime, timezone

from autoflix_cli.defaults import DEFAULT_NEW_URL, DEFAULT_PLAYERS, DEFAULT_SOURCE_PORTAL
from autoflix_cli.scraping import coflix, french_stream, movix
from autoflix_cli.scraping.config import portals, wait_portals

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DIST_DIR = os.path.join(BASE_DIR, "dist")
CUSTOM_JSON_PATH = os.path.join(BASE_DIR, "custom.json")
SCRIPTS_SRC_DIR = os.path.join(BASE_DIR, "scripts")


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


def load_custom_config():
    if not os.path.exists(CUSTOM_JSON_PATH):
        return {}
    try:
        with open(CUSTOM_JSON_PATH, "r", encoding="utf-8") as cf:
            data = json.load(cf)
            if isinstance(data, dict):
                return data
            print("Warning: custom.json root must be a JSON object, ignoring.")
    except Exception as e:
        print(f"Warning: failed to load custom.json ({type(e).__name__}: {e}), ignoring.")
    return {}


def sync_scripts_dir():
    dist_scripts_dir = os.path.join(DIST_DIR, "scripts")
    if os.path.exists(dist_scripts_dir):
        shutil.rmtree(dist_scripts_dir)

    if os.path.isdir(SCRIPTS_SRC_DIR):
        shutil.copytree(SCRIPTS_SRC_DIR, dist_scripts_dir)
        copied = [f for f in os.listdir(dist_scripts_dir) if f.endswith(".js")]
        print(f"Copied {len(copied)} script(s) to {dist_scripts_dir}: {copied}")
        return copied
    return []


def main():
    os.makedirs(DIST_DIR, exist_ok=True)
    wait_portals(timeout=15)

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    providers = {
        "french_stream": resolve_provider("french_stream", french_stream.get_website_url, "french-stream"),
        "coflix": resolve_provider("coflix", coflix.get_website_url, "coflix"),
        "movix": resolve_provider("movix", movix.get_website_url, "movix"),
    }

    custom_data = load_custom_config()
    copied_scripts = sync_scripts_dir()

    config = {
        "version": custom_data.get("version", 1),
        "updated_at": now_iso,
        "timeout_ms": custom_data.get("timeout_ms", 3000),
        "providers": providers,
        "custom_sources": custom_data.get("custom_sources", []),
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
    print(f"  - custom_sources: {len(config['custom_sources'])} item(s)")
    print(f"  - scripts: {len(copied_scripts)} file(s)")


if __name__ == "__main__":
    main()
