"""
Аккуратный HTTP-клиент для «Мини-веба» с дисковым кэшем и строгим rate-limit (>= 1.1s).

Ключ берётся исключительно из переменной окружения HAHATON_API_KEY.
"""

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request

CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cache")
_LAST_REQ = [0.0]


def _get_headers(with_key: bool = True) -> dict:
    headers = {"User-Agent": "Mozilla/5.0"}
    if with_key:
        key = os.environ.get("HAHATON_API_KEY", "").strip()
        if not key:
            raise RuntimeError("Environment variable HAHATON_API_KEY is not set.")
        headers["Authorization"] = f"Bearer {key}"
    return headers


def fetch(url: str, with_key: bool = True, use_cache: bool = True, min_delay: float = 1.1):
    """Возвращает (status, headers_dict, raw_bytes)."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    digest = hashlib.sha1(f"{url}|key={with_key}".encode()).hexdigest()
    bin_path = os.path.join(CACHE_DIR, digest + ".bin")
    meta_path = os.path.join(CACHE_DIR, digest + ".meta.json")

    if use_cache and os.path.exists(bin_path) and os.path.exists(meta_path):
        meta = json.load(open(meta_path, encoding="utf-8"))
        return meta["status"], meta["headers"], open(bin_path, "rb").read()

    headers = _get_headers(with_key=with_key)
    status, resp_headers, raw = -1, {}, b""
    for attempt in range(2):
        wait = min_delay - (time.time() - _LAST_REQ[0])
        if wait > 0:
            time.sleep(wait)
        _LAST_REQ[0] = time.time()
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=25) as resp:
                status, resp_headers, raw = resp.status, dict(resp.headers), resp.read()
            break
        except urllib.error.HTTPError as exc:
            status, resp_headers, raw = exc.code, dict(exc.headers), exc.read()
            if status in (429, 502, 503) and attempt == 0:
                time.sleep(3.0)
                continue
            break
        except Exception as exc:
            status, resp_headers, raw = -1, {}, str(exc).encode()
            if attempt == 0:
                time.sleep(3.0)
                continue
            break

    json.dump({"status": status, "headers": resp_headers, "url": url}, open(meta_path, "w", encoding="utf-8"))
    open(bin_path, "wb").write(raw)
    return status, resp_headers, raw


def fetch_text(url: str, **kwargs):
    st, _, raw = fetch(url, **kwargs)
    return st, raw.decode("utf-8", "replace")


def strip_html(html: str) -> str:
    body = re.sub(r"<style.*?</style>|<script.*?</script>", " ", html, flags=re.S)
    plain = re.sub(r"<[^>]+>", " ", body)
    return re.sub(r"\s+", " ", plain).strip()
