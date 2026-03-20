import json
import os

from shapely.geometry import mapping, shape
import streamlit as st


def _normalize_geojson_payload(data: dict) -> dict | None:
    if data.get("type") not in ("FeatureCollection", "Feature", "GeometryCollection") and "coordinates" not in data:
        return None
    if data.get("type") == "Feature":
        return {"type": "FeatureCollection", "features": [data]}
    if "coordinates" in data:
        return {
            "type": "FeatureCollection",
            "features": [{"type": "Feature", "geometry": data, "properties": {}}],
        }
    return data


def parse_geojson(uploaded_file) -> dict | None:
    try:
        content = uploaded_file.getvalue().decode("utf-8")
        data = json.loads(content)
        return _normalize_geojson_payload(data)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def count_features(geojson: dict) -> int:
    return len(geojson.get("features", []))


def is_point_layer(geojson: dict) -> bool:
    features = geojson.get("features", [])
    if not features:
        return False
    return all((feature.get("geometry") or {}).get("type") == "Point" for feature in features)


def is_line_layer(geojson: dict) -> bool:
    features = geojson.get("features", [])
    if not features:
        return False
    return all(
        (feature.get("geometry") or {}).get("type") in ("LineString", "MultiLineString")
        for feature in features
    )


@st.cache_data
def load_geojson_from_disk(path: str) -> dict | None:
    """Read a GeoJSON file from disk (cached)."""
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
        return _normalize_geojson_payload(data)
    except Exception:
        return None


@st.cache_data
def load_and_simplify_geojson(path: str, tolerance: float = 0.001) -> dict | None:
    """Read a GeoJSON file and simplify geometries to reduce coordinate count."""
    data = load_geojson_from_disk(path)
    if data is None:
        return None

    simplified = []
    for feature in data.get("features", []):
        geom = feature.get("geometry")
        if geom is None:
            continue
        try:
            simplified_shape = shape(geom).simplify(tolerance, preserve_topology=True)
            if not simplified_shape.is_empty:
                simplified.append(
                    {
                        "type": "Feature",
                        "geometry": mapping(simplified_shape),
                        "properties": feature.get("properties", {}),
                    }
                )
        except Exception:
            simplified.append(feature)

    return {"type": "FeatureCollection", "features": simplified}


def load_vector_base_layer(info: dict) -> dict | None:
    """Load a vector base layer using the appropriate loader."""
    return load_and_simplify_geojson(info["path"])


def discover_base_layers(data_dir: str) -> list[dict]:
    base_layers = []
    if not os.path.isdir(data_dir):
        return base_layers

    for dirpath, _dirnames, filenames in os.walk(data_dir):
        for filename in sorted(filenames):
            file_path = os.path.join(dirpath, filename)
            file_lower = filename.lower()
            label = os.path.relpath(file_path, data_dir)

            if file_lower.endswith((".geojson", ".json")):
                base_layers.append({"file": label, "path": file_path, "type": "vector"})
            elif file_lower.endswith((".tif", ".tiff")):
                base_layers.append({"file": label, "path": file_path, "type": "raster"})

    return base_layers


def format_layer_name(filename: str) -> str:
    name = os.path.splitext(os.path.basename(filename))[0]
    return name.replace("_", " ").replace("-", " ")