import folium
from folium.plugins import HeatMap

from constants import LAYER_COLORS


_CATEGORY_COLORS = [
    "#2563eb",
    "#16a34a",
    "#f59e0b",
    "#dc2626",
    "#7c3aed",
    "#0891b2",
    "#ca8a04",
    "#be185d",
    "#0f766e",
    "#475569",
]


def _get_polygon_category_field(geojson: dict) -> str | None:
    features = geojson.get("features", [])
    if not features:
        return None

    candidate_keys = {}
    preferred_tokens = ("type", "class", "cat", "comb", "group", "zone", "unit", "geo", "lith")

    for feature in features:
        props = feature.get("properties") or {}
        for key, value in props.items():
            if value is None:
                continue
            candidate_keys.setdefault(key, set()).add(str(value))

    scored = []
    for key, values in candidate_keys.items():
        unique_count = len(values)
        if unique_count <= 1 or unique_count > 12:
            continue

        score = unique_count
        lower_key = key.lower()
        if any(token in lower_key for token in preferred_tokens):
            score += 100
        scored.append((score, key))

    if not scored:
        return None

    scored.sort(reverse=True)
    return scored[0][1]


def _build_category_color_map(geojson: dict, category_field: str) -> dict[str, str]:
    values = []
    for feature in geojson.get("features", []):
        value = (feature.get("properties") or {}).get(category_field)
        if value is None:
            continue
        text = str(value)
        if text not in values:
            values.append(text)

    color_map = {}
    for idx, value in enumerate(values):
        color_map[value] = _CATEGORY_COLORS[idx % len(_CATEGORY_COLORS)]
    return color_map


def _safe_tooltip_field(geojson: dict, preferred_field: str | None) -> str | None:
    features = geojson.get("features", [])
    if not features:
        return None

    first_props = features[0].get("properties") or {}
    first_keys = set(first_props.keys())
    if not first_keys:
        return None

    if preferred_field and preferred_field in first_keys:
        return preferred_field
    if "country" in first_keys:
        return "country"
    return next(iter(first_keys))


def get_layer_color(index: int) -> dict:
    return LAYER_COLORS[index % len(LAYER_COLORS)]


def _add_point_layers(map_obj, name: str, geojson: dict, color: dict, show_heatmap: bool, show_points: bool) -> None:
    heatmap_group = folium.FeatureGroup(name=f"{name} heatmap", show=show_heatmap)
    points_group = folium.FeatureGroup(name=f"{name} points", show=show_points)

    heat_data = []
    for feature in geojson.get("features", []):
        geom = feature.get("geometry") or {}
        coords = geom.get("coordinates", [])
        if len(coords) < 2:
            continue

        heat_data.append([coords[1], coords[0]])
        folium.CircleMarker(
            location=[coords[1], coords[0]],
            radius=4,
            color=color["color"],
            fill=True,
            fill_color=color["fill"],
            fill_opacity=0.7,
            weight=1,
        ).add_to(points_group)

    if heat_data:
        HeatMap(
            heat_data,
            radius=15,
            blur=20,
            max_zoom=13,
            min_opacity=0.3,
        ).add_to(heatmap_group)

    heatmap_group.add_to(map_obj)
    points_group.add_to(map_obj)


def add_base_layer_to_map(map_obj, name: str, layer_data: dict) -> None:
    if layer_data["type"] == "raster":
        layer_group = folium.FeatureGroup(name=name, show=False)
        raster = layer_data["raster"]
        folium.raster_layers.ImageOverlay(
            image=raster["rgba"],
            bounds=raster["bounds"],
            opacity=0.85,
            name=name,
        ).add_to(layer_group)
        layer_group.add_to(map_obj)
        return

    geojson = layer_data["geojson"]
    if layer_data.get("is_point"):
        _add_point_layers(
            map_obj,
            name,
            geojson,
            {"color": "#3b82f6", "fill": "#3b82f6"},
            show_heatmap=False,
            show_points=False,
        )
        return

    layer_group = folium.FeatureGroup(name=name, show=False)
    if layer_data.get("is_line"):
        folium.GeoJson(
            geojson,
            name=name,
            style_function=lambda _: {
                "color": "#475569",
                "weight": 1.5,
                "opacity": 0.8,
            },
        ).add_to(layer_group)
    else:
        folium.GeoJson(
            geojson,
            name=name,
            style_function=lambda _: {
                "color": "#3b82f6",
                "weight": 2,
                "fillColor": "#3b82f6",
                "fillOpacity": 0.15,
            },
        ).add_to(layer_group)
    layer_group.add_to(map_obj)


def add_uploaded_layer_to_map(map_obj, index: int, name: str, layer: dict) -> None:
    if layer.get("type") == "raster":
        layer_group = folium.FeatureGroup(name=name, show=True)
        raster = layer["raster"]
        folium.raster_layers.ImageOverlay(
            image=raster["rgba"],
            bounds=raster["bounds"],
            opacity=0.85,
            name=name,
        ).add_to(layer_group)
        layer_group.add_to(map_obj)
        return

    color = get_layer_color(index)
    geojson = layer["geojson"]

    if layer.get("is_point"):
        _add_point_layers(
            map_obj,
            name,
            geojson,
            color,
            show_heatmap=True,
            show_points=False,
        )
        return

    layer_group = folium.FeatureGroup(name=name, show=True)
    if layer.get("is_line"):
        folium.GeoJson(
            geojson,
            name=name,
            style_function=lambda _, c=color: {
                "color": c["color"],
                "weight": 2,
                "opacity": 0.8,
            },
        ).add_to(layer_group)
    else:
        category_field = _get_polygon_category_field(geojson)
        category_color_map = _build_category_color_map(geojson, category_field) if category_field else {}

        def style_uploaded_polygon(feature, c=color, field=category_field, cmap=category_color_map):
            props = feature.get("properties") or {}
            category_value = str(props.get(field)) if field and props.get(field) is not None else None
            fill = cmap.get(category_value, c["fill"])
            return {
                "color": c["color"],
                "weight": 2,
                "fillColor": fill,
                "fillOpacity": 0.45,
            }

        tooltip = None
        tooltip_field = _safe_tooltip_field(geojson, category_field)
        if tooltip_field is not None:
            tooltip = folium.GeoJsonTooltip(
                fields=[tooltip_field],
                aliases=[f"{tooltip_field}:"],
                sticky=False,
            )

        folium.GeoJson(
            geojson,
            name=name,
            style_function=style_uploaded_polygon,
            tooltip=tooltip,
            marker_kwds={"radius": 6},
        ).add_to(layer_group)
    layer_group.add_to(map_obj)


def add_roads_layer(map_obj) -> None:
    folium.TileLayer(
        tiles="https://tiles.stadiamaps.com/tiles/stamen_toner_lines/{z}/{x}/{y}{r}.png",
        attr="Stamen Toner Lines via Stadia Maps",
        name="Roads",
        overlay=True,
        control=True,
        show=False,
    ).add_to(map_obj)

    map_name = map_obj.get_name()
    map_obj.get_root().html.add_child(
        folium.Element(
            "{% raw %}"
            "<script>"
            "  (function() {"
            "    var m = " + map_name + ";"
            "    m.createPane('roads');"
            "    m.getPane('roads').style.zIndex = 450;"
            "    m.eachLayer(function(l) {"
            "      if (l._url && l._url.indexOf('toner_lines') !== -1) {"
            "        l.options.pane = 'roads';"
            "        l.remove();"
            "        l.addTo(m);"
            "      }"
            "    });"
            "  })();"
            "</script>"
            "<style>"
            "  .leaflet-roads-pane img {"
            "    filter: drop-shadow(0 0 1px #000) drop-shadow(0 0 1px #000);"
            "  }"
            "</style>"
            "{% endraw %}"
        )
    )


def style_layer_control(map_obj) -> None:
    map_obj.get_root().html.add_child(
        folium.Element(
            """
            <style>
                .leaflet-top.leaflet-right .leaflet-control {
                    margin-top: 18px;
                    margin-right: 18px;
                }

                .leaflet-control-layers {
                    border: 0 !important;
                    border-radius: 18px !important;
                    background: rgba(255, 255, 255, 0.96) !important;
                    box-shadow: 0 18px 48px rgba(15, 23, 42, 0.20) !important;
                    overflow: hidden;
                }

                .leaflet-control-layers-toggle {
                    width: 46px !important;
                    height: 46px !important;
                    background-image: none !important;
                    background: rgba(255, 255, 255, 0.96) !important;
                    border-radius: 14px !important;
                    position: relative;
                    box-shadow: 0 18px 48px rgba(15, 23, 42, 0.20) !important;
                }

                .leaflet-control-layers-toggle::before {
                    content: "";
                    position: absolute;
                    top: 50%;
                    left: 50%;
                    width: 18px;
                    height: 2px;
                    background: #0f172a;
                    transform: translate(-50%, -50%);
                    box-shadow: 0 -6px 0 #0f172a, 0 6px 0 #0f172a;
                }

                .leaflet-control-layers-expanded {
                    padding: 0 !important;
                    min-width: 280px;
                }

                .leaflet-control-layers-list {
                    padding: 14px;
                }

                .leaflet-control-layers-list::before {
                    content: "Map layers";
                    display: block;
                    margin-bottom: 10px;
                    padding: 2px 4px 10px;
                    color: #0f172a;
                    font-size: 0.85rem;
                    font-weight: 700;
                    letter-spacing: 0.01em;
                }

                .leaflet-control-layers-base,
                .leaflet-control-layers-separator {
                    display: none !important;
                }

                .leaflet-control-layers-overlays {
                    display: flex;
                    flex-direction: column;
                    gap: 8px;
                    margin: 0;
                }

                .leaflet-control-layers-overlays label {
                    display: flex;
                    align-items: center;
                    gap: 10px;
                    margin: 0;
                    padding: 10px 12px;
                    border: 1px solid #e2e8f0;
                    border-radius: 12px;
                    background: #f8fafc;
                    color: #0f172a;
                    font-size: 0.92rem;
                    font-weight: 500;
                    line-height: 1.3;
                    transition: background 0.18s ease, border-color 0.18s ease, transform 0.18s ease;
                }

                .leaflet-control-layers-overlays label:hover {
                    background: #eff6ff;
                    border-color: #bfdbfe;
                    transform: translateY(-1px);
                }

                .leaflet-control-layers-selector {
                    width: 16px;
                    height: 16px;
                    margin: 0 !important;
                    accent-color: #2563eb;
                    flex: 0 0 auto;
                }

                .leaflet-control-layers span {
                    flex: 1 1 auto;
                    word-break: break-word;
                }
            </style>
            """
        )
    )


def build_map_key(base_layer_data: dict, session_layers: dict) -> str:
    map_key_parts = sorted(base_layer_data.keys())
    map_key_parts += sorted(session_layers.keys())
    return "map_" + "_".join(map_key_parts)