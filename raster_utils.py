import matplotlib
import numpy as np
import rasterio
from rasterio.io import MemoryFile
from rasterio.warp import transform_bounds
import streamlit as st

from constants import MAX_RASTER_DIM


def _to_wgs84_bounds(dataset) -> tuple[float, float, float, float]:
    """Return raster bounds in WGS84 for Leaflet/Folium overlays."""
    bounds = dataset.bounds
    if dataset.crs and dataset.crs.to_string() != "EPSG:4326":
        return transform_bounds(
            dataset.crs,
            "EPSG:4326",
            bounds.left,
            bounds.bottom,
            bounds.right,
            bounds.top,
            densify_pts=21,
        )
    return bounds.left, bounds.bottom, bounds.right, bounds.top


def _process_raster(band_raw, nodata, bounds, h, w):
    """Normalize a raw band array and apply the Greys colormap."""
    band = band_raw.astype(np.float64)

    # Treat invalid values as transparent and robustly support NaN nodata.
    mask = ~np.isfinite(band)
    if nodata is not None:
        if np.isnan(nodata):
            mask |= np.isnan(band)
        else:
            mask |= band == nodata

    valid = band[~mask]
    if valid.size == 0:
        return None

    p2, p98 = float(np.percentile(valid, 2)), float(np.percentile(valid, 98))
    if not np.isfinite(p2) or not np.isfinite(p98):
        return None

    if p98 <= p2:
        normalized = np.zeros_like(band)
    else:
        normalized = np.clip((band - p2) / (p98 - p2), 0, 1)

    colormap = matplotlib.colormaps["Greys"]
    rgba = colormap(normalized)
    rgba[mask] = [0, 0, 0, 0]
    rgba_uint8 = (rgba * 255).astype(np.uint8)

    if hasattr(bounds, "left"):
        left, bottom, right, top = bounds.left, bounds.bottom, bounds.right, bounds.top
    else:
        left, bottom, right, top = bounds

    return {
        "rgba": rgba_uint8,
        "bounds": [[bottom, left], [top, right]],
        "shape": (h, w),
        "vmin": p2,
        "vmax": p98,
    }


def parse_tiff(uploaded_file) -> dict | None:
    """Read a GeoTIFF from an uploaded file."""
    try:
        raw = uploaded_file.getvalue()
        with MemoryFile(raw) as memory_file:
            with memory_file.open() as dataset:
                bounds = _to_wgs84_bounds(dataset)
                nodata = dataset.nodata
                height, width = dataset.height, dataset.width
                scale = min(1.0, MAX_RASTER_DIM / max(height, width))
                out_h, out_w = max(1, int(height * scale)), max(1, int(width * scale))
                band = dataset.read(1, out_shape=(out_h, out_w), resampling=rasterio.enums.Resampling.average)
        return _process_raster(band, nodata, bounds, height, width)
    except Exception:
        return None


@st.cache_data
def load_tiff_from_disk(path: str) -> dict | None:
    """Read a GeoTIFF from disk (cached, returns a copy each call)."""
    try:
        with rasterio.open(path) as dataset:
            bounds = _to_wgs84_bounds(dataset)
            nodata = dataset.nodata
            height, width = dataset.height, dataset.width
            scale = min(1.0, MAX_RASTER_DIM / max(height, width))
            out_h, out_w = max(1, int(height * scale)), max(1, int(width * scale))
            band = dataset.read(1, out_shape=(out_h, out_w), resampling=rasterio.enums.Resampling.average)
        return _process_raster(band, nodata, bounds, height, width)
    except Exception:
        return None