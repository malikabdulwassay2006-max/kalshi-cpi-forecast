"""Small read-only client for Kalshi's public market-data API (no key needed)."""
import hashlib
import json
import time
from pathlib import Path

import requests

BASE = "https://external-api.kalshi.com/trade-api/v2"


class Kalshi:
    def __init__(self, cache_dir="data/raw/cache", pause=0.3):
        self.session = requests.Session()
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.pause = pause

    def get(self, path, params=None, use_cache=True):
        params = params or {}
        key = hashlib.md5((path + json.dumps(params, sort_keys=True)).encode()).hexdigest()
        cache_file = self.cache / f"{key}.json"
        if use_cache and cache_file.exists():
            return json.loads(cache_file.read_text())
        for attempt in range(6):
            resp = self.session.get(BASE + path, params=params, timeout=30)
            if resp.status_code == 429:  # rate limited: back off and retry
                time.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            break
        else:
            raise RuntimeError(f"Kalshi kept rate-limiting {path}")
        data = resp.json()
        if use_cache:
            cache_file.write_text(json.dumps(data))
        time.sleep(self.pause)
        return data

    def paginate(self, path, key, params):
        """Follow Kalshi's cursor pagination and return the combined list under `key`."""
        out, cursor = [], None
        while True:
            page_params = dict(params)
            if cursor:
                page_params["cursor"] = cursor
            data = self.get(path, page_params)
            out.extend(data.get(key, []))
            cursor = data.get("cursor")
            if not cursor:
                return out

    def historical_cutoff(self):
        return self.get("/historical/cutoff", use_cache=False)
