"""Two-tier caching for Earth Engine tile URLs.

A fresh ``ee.Image.getMapId`` call is network-bound and costs ~0.5–2 s per
layer on a cold start. With a dozen catalog overlays that adds up fast, so
this module layers:

1. **Session cache** (``@st.cache_resource``) — memoised for the lifetime of
   a running Streamlit server, keyed on the cache key string.
2. **Disk cache** — persistent JSON files under ``.gee_cache/`` with a 12 h
   TTL. Survives server restarts, so reopening the app is near-instant.

Keys should include the Cloud project id and a hash of the vis params so
changing palette, min/max, or the active project invalidates automatically.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from typing import Any, Callable

import streamlit as st

TTL_SECONDS = 12 * 3600
CACHE_DIR = ".gee_cache"


def _cache_dir() -> str:
    os.makedirs(CACHE_DIR, exist_ok=True)
    return CACHE_DIR


def _safe_filename(key: str) -> str:
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]
    return f"{digest}.json"


def hash_vis_params(vis_params: dict) -> str:
    """Stable, short hash of a vis-params dict."""
    blob = json.dumps(vis_params, sort_keys=True, default=str)
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:10]


def build_cache_key(project: str | None, spec_id: str, vis_params: dict) -> str:
    project_part = project or "no-project"
    return f"{project_part}__{spec_id}__{hash_vis_params(vis_params)}"


def load_cached_tile_url(key: str) -> str | None:
    path = os.path.join(_cache_dir(), _safe_filename(key))
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except Exception:
        return None

    created_at = payload.get("created_at", 0)
    if time.time() - created_at > TTL_SECONDS:
        return None
    url = payload.get("tile_url")
    return url if isinstance(url, str) and url else None


def save_cached_tile_url(key: str, url: str) -> None:
    path = os.path.join(_cache_dir(), _safe_filename(key))
    payload = {"created_at": time.time(), "tile_url": url, "key": key}
    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
    except Exception:
        pass


@st.cache_resource(show_spinner=False)
def get_tile_url(
    cache_key: str,
    _factory: Callable[[], Any],
    _vis_params: dict,
) -> str | None:
    """Return a tile URL for an Earth Engine image, cached twice.

    Only ``cache_key`` participates in Streamlit's memo hash — the factory
    and vis params are prefixed with ``_`` so their (unhashable) contents are
    ignored. The caller is responsible for incorporating any vis-param
    changes into ``cache_key`` (see :func:`build_cache_key`).

    ``_factory`` is only called on a miss (both memo and disk). Any exception
    — asset missing, auth dropped, network blip — returns ``None`` so callers
    can fall back gracefully.
    """
    cached = load_cached_tile_url(cache_key)
    if cached:
        return cached

    try:
        image = _factory()
        map_id = image.getMapId(_vis_params)
    except Exception:
        return None

    tile_fetcher = map_id.get("tile_fetcher") if isinstance(map_id, dict) else None
    url = getattr(tile_fetcher, "url_format", None)
    if not url:
        return None

    save_cached_tile_url(cache_key, url)
    return url


def clear_cache() -> int:
    """Delete every cached tile file. Returns the number of files removed."""
    removed = 0
    if not os.path.isdir(CACHE_DIR):
        return 0
    for entry in os.listdir(CACHE_DIR):
        if not entry.endswith(".json"):
            continue
        try:
            os.remove(os.path.join(CACHE_DIR, entry))
            removed += 1
        except OSError:
            continue
    return removed
