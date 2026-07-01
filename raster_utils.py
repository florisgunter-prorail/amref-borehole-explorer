import matplotlib
import numpy as np
import rasterio
from matplotlib.colors import LinearSegmentedColormap, ListedColormap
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


def _resolve_colormap(palette: list[str] | None, categorical: bool):
    if not palette:
        return matplotlib.colormaps["Greys"]
    if categorical:
        return ListedColormap(palette)
    return LinearSegmentedColormap.from_list("custom", palette, N=256)


def _process_raster(
    band_raw,
    nodata,
    bounds,
    h,
    w,
    *,
    palette: list[str] | None = None,
    categorical: bool = False,
):
    """Normalize a raw band array and apply a colormap to produce RGBA tiles."""
    band = band_raw.astype(np.float64)

    mask = ~np.isfinite(band)
    if nodata is not None:
        if np.isnan(nodata):
            mask |= np.isnan(band)
        else:
            mask |= band == nodata

    valid = band[~mask]
    if valid.size == 0:
        return None

    colormap = _resolve_colormap(palette, categorical)

    if categorical and palette:
        categories = np.unique(valid).astype(int)
        if categories.size == 0:
            return None
        lut = {value: idx for idx, value in enumerate(categories)}
        indexed = np.zeros_like(band, dtype=np.int64)
        for value, idx in lut.items():
            indexed[band == value] = idx
        normalized = np.clip(indexed / max(len(palette) - 1, 1), 0, 1)
        rgba = colormap(normalized)
        vmin, vmax = float(categories.min()), float(categories.max())
    else:
        p2, p98 = float(np.percentile(valid, 2)), float(np.percentile(valid, 98))
        if not np.isfinite(p2) or not np.isfinite(p98):
            return None
        if p98 <= p2:
            normalized = np.zeros_like(band)
        else:
            normalized = np.clip((band - p2) / (p98 - p2), 0, 1)
        rgba = colormap(normalized)
        vmin, vmax = p2, p98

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
        "vmin": vmin,
        "vmax": vmax,
        "palette": palette or [],
        "categorical": bool(categorical and palette),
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
                resampling = rasterio.enums.Resampling.average
                band = dataset.read(1, out_shape=(out_h, out_w), resampling=resampling)
        return _process_raster(band, nodata, bounds, height, width)
    except Exception:
        return None


@st.cache_data
def load_tiff_from_disk(
    path: str,
    palette: tuple[str, ...] | None = None,
    categorical: bool = False,
) -> dict | None:
    """Read a GeoTIFF from disk (cached, returns a copy each call).

    ``palette`` accepts a tuple of hex strings so the result remains hashable
    for Streamlit's disk cache. Pass ``categorical=True`` when the band is a
    small set of integer class codes rather than a continuous measurement.
    """
    palette_list = list(palette) if palette else None
    try:
        with rasterio.open(path) as dataset:
            bounds = _to_wgs84_bounds(dataset)
            nodata = dataset.nodata
            height, width = dataset.height, dataset.width
            scale = min(1.0, MAX_RASTER_DIM / max(height, width))
            out_h, out_w = max(1, int(height * scale)), max(1, int(width * scale))
            resampling = (
                rasterio.enums.Resampling.nearest
                if categorical
                else rasterio.enums.Resampling.average
            )
            band = dataset.read(1, out_shape=(out_h, out_w), resampling=resampling)
        return _process_raster(
            band,
            nodata,
            bounds,
            height,
            width,
            palette=palette_list,
            categorical=categorical,
        )
    except Exception:
        return None