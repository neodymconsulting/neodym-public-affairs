"""HTTP-Basis nur mit der Standardbibliothek: Retry, Drosselung, Dateicache.

Keine Fremdpakete, damit das Plugin ohne pip install läuft.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

log = logging.getLogger(__name__)

USER_AGENT = "neodym-public-affairs/0.2 (+https://neodymconsulting.com)"
RETRY_STATUS = {429, 500, 502, 503, 504}


class HTTPError(RuntimeError):
    def __init__(self, url: str, status: int, body: str = ""):
        super().__init__(f"HTTP {status} bei {url.split('?')[0]}: {body[:200]}")
        self.status = status


def _encode(params: dict) -> str:
    pairs = []
    for k, v in params.items():
        if v is None:
            continue
        for item in (v if isinstance(v, (list, tuple)) else [v]):
            pairs.append((k, str(item)))
    return urllib.parse.urlencode(pairs)


class Client:
    def __init__(self, base_url: str, *, min_interval: float = 0.5,
                 cache_dir: Path | None = None, cache_ttl: int = 6 * 3600,
                 headers: dict | None = None, timeout: int = 60, retries: int = 4):
        self.base_url = base_url.rstrip("/")
        self.min_interval = min_interval
        self.cache_dir = cache_dir
        self.cache_ttl = cache_ttl
        self.timeout = timeout
        self.retries = retries
        self.headers = {"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})}
        self._last = 0.0

    def _cache_path(self, url: str, params: dict) -> Path | None:
        if not self.cache_dir:
            return None
        clean = {k: v for k, v in sorted(params.items()) if k.lower() != "apikey"}  # Keys nie im Cache-Schlüssel
        h = hashlib.sha1((url + json.dumps(clean, sort_keys=True, default=str)).encode()).hexdigest()
        return self.cache_dir / f"{h}.json"

    def get(self, path: str, params: dict | None = None) -> dict:
        params = {k: v for k, v in (params or {}).items() if v is not None}
        url = f"{self.base_url}/{path.lstrip('/')}"
        cp = self._cache_path(url, params)
        if cp and cp.exists() and time.time() - cp.stat().st_mtime < self.cache_ttl:
            return json.loads(cp.read_text(encoding="utf-8"))

        full = f"{url}?{_encode(params)}" if params else url
        delay = 1.5
        for attempt in range(self.retries + 1):
            wait = self.min_interval - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            try:
                req = urllib.request.Request(full, headers=self.headers)
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    self._last = time.time()
                    data = json.loads(r.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as e:
                self._last = time.time()
                body = e.read().decode("utf-8", "replace") if e.fp else ""
                if e.code in (401, 403):
                    raise PermissionError(f"{url}: HTTP {e.code} – API-Key prüfen") from None
                if e.code in RETRY_STATUS and attempt < self.retries:
                    ra = e.headers.get("Retry-After") if e.headers else None
                    time.sleep(float(ra) if ra and ra.isdigit() else delay)
                    delay *= 2
                    continue
                raise HTTPError(url, e.code, body) from None
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if attempt < self.retries:
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise ConnectionError(f"{url.split('?')[0]} nicht erreichbar: {e}") from None
        if cp:
            cp.parent.mkdir(parents=True, exist_ok=True)
            cp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return data


def get_text(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")
