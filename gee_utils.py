"""Render Google Earth Engine images as folium tile layers, via the disk cache."""
from __future__ import annotations

from typing import Any, Callable

import folium

from gee_cache import get_tile_url


def add_ee_tile_layer(
    map_obj: folium.Map,
    cache_key: str,
    factory: Callable[[], Any],
    vis_params: dict,
    name: str,
    *,
    opacity: float = 0.7,
    show: bool = False,
    overlay: bool = True,
) -> bool:
    """Add an Earth Engine image to ``map_obj`` as a cached XYZ tile layer.

    The tile URL is resolved through :func:`gee_cache.get_tile_url`, which
    handles both session- and disk-level caching. Returns ``True`` when a
    layer was added, ``False`` when the URL could not be resolved (and the
    caller should surface a "missing data" state in the sidebar).
    """
    url = get_tile_url(cache_key, factory, vis_params)
    if not url:
        return False

    folium.TileLayer(
        tiles=url,
        attr="Google Earth Engine",
        name=name,
        overlay=overlay,
        control=True,
        show=show,
        opacity=opacity,
    ).add_to(map_obj)
    return True


def kenya_geometry():
    """Return an ``ee.Geometry`` rectangle covering Kenya.

    Imported lazily so the module can be imported before GEE is initialised.
    """
    import ee

    return ee.Geometry.Rectangle([33.8, -4.8, 42.0, 5.1])
