from pathlib import Path

import folium
import numpy as np
import rasterio
import streamlit as st
from folium.raster_layers import ImageOverlay
from rasterio.enums import Resampling
from rasterio.io import MemoryFile
from rasterio.transform import array_bounds
from rasterio.warp import calculate_default_transform, reproject
from streamlit_folium import st_folium


st.set_page_config(page_title="Kenya Map", layout="wide")
st.title("Kenya")

LEGEND_COLORS = np.array(
    [
        [68, 1, 84],
        [59, 82, 139],
        [33, 145, 140],
        [94, 201, 97],
        [253, 231, 37],
    ],
    dtype=np.float32,
)


def discover_local_tiffs() -> dict[str, Path]:
    data_dir = Path("data")
    if not data_dir.exists():
        return {}

    tif_paths = sorted(data_dir.glob("*.tif")) + sorted(data_dir.glob("*.tiff"))
    return {path.stem: path for path in tif_paths}


def read_raster(source) -> tuple[np.ndarray, np.ndarray, list[list[float]] | None, dict[str, str]]:
    if hasattr(source, "getvalue"):
        with MemoryFile(source.getvalue()) as memfile:
            with memfile.open() as src:
                return prepare_raster_for_display(src)

    with rasterio.open(source) as src:
        return prepare_raster_for_display(src)


def prepare_raster_for_display(src) -> tuple[np.ndarray, np.ndarray, list[list[float]] | None, dict[str, str]]:
    band_count = min(src.count, 3) if src.count else 0
    if band_count == 0:
        raise ValueError("The TIFF file does not contain any raster bands.")

    data = src.read(indexes=list(range(1, band_count + 1)), out_dtype="float32")
    mask = src.dataset_mask()
    bounds = None

    if src.crs:
        target_crs = "EPSG:4326"
        if src.crs.to_string() != target_crs:
            transform, width, height = calculate_default_transform(
                src.crs,
                target_crs,
                src.width,
                src.height,
                *src.bounds,
            )
            reprojected = np.zeros((band_count, height, width), dtype=np.float32)
            reprojected_mask = np.zeros((height, width), dtype=np.uint8)

            for band_index in range(band_count):
                reproject(
                    source=data[band_index],
                    destination=reprojected[band_index],
                    src_transform=src.transform,
                    src_crs=src.crs,
                    dst_transform=transform,
                    dst_crs=target_crs,
                    resampling=Resampling.bilinear,
                )

            reproject(
                source=mask,
                destination=reprojected_mask,
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=transform,
                dst_crs=target_crs,
                resampling=Resampling.nearest,
            )

            west, south, east, north = array_bounds(height, width, transform)
            data = reprojected
            mask = reprojected_mask
            bounds = [[south, west], [north, east]]
        else:
            bounds = [[src.bounds.bottom, src.bounds.left], [src.bounds.top, src.bounds.right]]

    image, legend = to_rgba_image(data, mask)
    metadata = {
        "bands": str(src.count),
        "crs": src.crs.to_string() if src.crs else "missing",
        "size": f"{src.width} x {src.height}",
    }
    if legend is not None:
        metadata["legend_label"] = "Display range"
        metadata["legend_min"] = f"{legend['min']:.2f}"
        metadata["legend_max"] = f"{legend['max']:.2f}"
    return image, mask, bounds, metadata


def interpolate_colormap(values: np.ndarray) -> np.ndarray:
    color_positions = np.linspace(0, 1, len(LEGEND_COLORS))
    red = np.interp(values, color_positions, LEGEND_COLORS[:, 0])
    green = np.interp(values, color_positions, LEGEND_COLORS[:, 1])
    blue = np.interp(values, color_positions, LEGEND_COLORS[:, 2])
    return np.stack([red, green, blue], axis=-1)


def to_rgba_image(data: np.ndarray, mask: np.ndarray) -> tuple[np.ndarray, dict[str, float] | None]:
    if data.shape[0] == 1:
        valid_mask = (mask > 0) & np.isfinite(data[0])
        if not np.any(valid_mask):
            raise ValueError("The TIFF file only contains empty or invalid values.")

        band = data[0]
        valid_values = band[valid_mask]
        value_min = float(np.nanpercentile(valid_values, 2))
        value_max = float(np.nanpercentile(valid_values, 98))
        if value_min == value_max:
            value_min = float(np.nanmin(valid_values))
            value_max = float(np.nanmax(valid_values))
        if value_min == value_max:
            value_max = value_min + 1.0

        normalized = np.clip((band - value_min) / (value_max - value_min), 0, 1)
        image = interpolate_colormap(normalized)
        alpha = np.where(valid_mask, 255, 0).astype(np.uint8)
        return np.dstack([image.astype(np.uint8), alpha]), {"min": value_min, "max": value_max}
    elif data.shape[0] >= 3:
        rgb = data[:3]
    else:
        rgb = np.repeat(data[:1], 3, axis=0)

    valid_mask = (mask > 0) & np.all(np.isfinite(rgb), axis=0)
    if not np.any(valid_mask):
        raise ValueError("The TIFF file only contains empty or invalid values.")

    valid_values = rgb[:, valid_mask]
    value_min = float(np.nanpercentile(valid_values, 2))
    value_max = float(np.nanpercentile(valid_values, 98))
    if value_min == value_max:
        value_min = float(np.nanmin(valid_values))
        value_max = float(np.nanmax(valid_values))
    if value_min == value_max:
        value_max = value_min + 1.0

    normalized = np.clip((rgb - value_min) / (value_max - value_min), 0, 1)
    image = np.moveaxis((normalized * 255).astype(np.uint8), 0, -1)
    alpha = np.where(valid_mask, 255, 0).astype(np.uint8)
    return np.dstack([image, alpha]), None


def render_legend(layer_name: str, metadata: dict[str, str]) -> None:
    if "legend_min" not in metadata or "legend_max" not in metadata:
        return

    gradient_css = ", ".join(
        f"rgb({int(color[0])}, {int(color[1])}, {int(color[2])})"
        for color in LEGEND_COLORS
    )
    st.markdown(
        (
            f"**{layer_name}**  \n"
            f"{metadata['legend_label']}: `{metadata['legend_min']}` to `{metadata['legend_max']}`"
        )
    )
    st.markdown(
        f"""
        <div style="max-width: 420px; margin-bottom: 1rem;">
            <div style="height: 16px; border-radius: 4px; border: 1px solid #999;
                        background: linear-gradient(to right, {gradient_css});"></div>
            <div style="display: flex; justify-content: space-between; font-size: 0.9rem;">
                <span>{metadata['legend_min']}</span>
                <span>{metadata['legend_max']}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def add_city_markers(map_object: folium.Map) -> None:
    kenya_cities = {
        "Nairobi": [-1.286389, 36.817223],
        "Mombasa": [-4.043477, 39.668206],
        "Kisumu": [-0.101955, 34.761887],
        "Nakuru": [-0.303099, 36.080154],
        "Eldoret": [0.514277, 35.269314],
    }

    for city_name, [lat, lon] in kenya_cities.items():
        folium.Marker(
            location=[lat, lon],
            popup=city_name,
            tooltip=city_name,
            icon=folium.Icon(color="red", icon="info-sign"),
        ).add_to(map_object)


local_tiff_files = discover_local_tiffs()

st.sidebar.header("Select layers to show")
uploaded_tiff = st.sidebar.file_uploader("Upload a TIFF file", type=["tif", "tiff"])
show_markers = st.sidebar.checkbox("City markers", value=True)

selected_sources: list[tuple[str, object]] = []

if uploaded_tiff is not None:
    selected_sources.append((f"Uploaded: {uploaded_tiff.name}", uploaded_tiff))

if local_tiff_files:
    st.sidebar.subheader("Local TIFF files")
    for layer_name, tiff_path in local_tiff_files.items():
        if st.sidebar.checkbox(layer_name, value=False):
            selected_sources.append((layer_name, tiff_path))
else:
    st.sidebar.info("No local TIFF files were found in `data/`. Upload one to preview it.")

m = folium.Map(
    location=[0.0236, 37.9062],
    zoom_start=6,
    tiles="OpenStreetMap",
)

layer_previews: list[tuple[str, np.ndarray, dict[str, str]]] = []
overlay_bounds: list[list[list[float]]] = []

for layer_name, source in selected_sources:
    try:
        image, _, bounds, metadata = read_raster(source)
        layer_previews.append((layer_name, image, metadata))

        if bounds is not None:
            ImageOverlay(
                image=image,
                bounds=bounds,
                opacity=0.7,
                interactive=True,
                cross_origin=False,
                name=layer_name,
                zindex=1,
            ).add_to(m)
            overlay_bounds.append(bounds)
        else:
            st.warning(f"`{layer_name}` has no CRS metadata, so it can only be shown as an image preview.")
    except Exception as exc:
        st.error(f"Could not render `{layer_name}`: {exc}")

if show_markers:
    add_city_markers(m)

if overlay_bounds:
    south = min(bounds[0][0] for bounds in overlay_bounds)
    west = min(bounds[0][1] for bounds in overlay_bounds)
    north = max(bounds[1][0] for bounds in overlay_bounds)
    east = max(bounds[1][1] for bounds in overlay_bounds)
    m.fit_bounds([[south, west], [north, east]])

folium.LayerControl().add_to(m)

st_folium(m, width=1100, height=650)

legend_layers = [
    (layer_name, metadata)
    for layer_name, _, metadata in layer_previews
    if "legend_min" in metadata
]

if legend_layers:
    st.subheader("Legend")
    for layer_name, metadata in legend_layers:
        render_legend(layer_name, metadata)

if layer_previews:
    st.subheader("TIFF Preview")
    for layer_name, image, metadata in layer_previews:
        st.markdown(
            f"**{layer_name}**  \n"
            f"CRS: `{metadata['crs']}` | Bands: `{metadata['bands']}` | Size: `{metadata['size']}`"
        )
        st.image(image, use_container_width=True)
else:
    st.info("Upload a TIFF file from the sidebar to display it on the page.")