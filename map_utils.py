import folium
from folium.plugins import HeatMap

from constants import LAYER_COLORS
from geojson_utils import is_point_layer


def get_layer_color(index: int) -> dict:
    return LAYER_COLORS[index % len(LAYER_COLORS)]


def add_base_layer_to_group(feature_group, name: str, layer_data: dict) -> None:
    if layer_data["type"] == "raster":
        raster = layer_data["raster"]
        folium.raster_layers.ImageOverlay(
            image=raster["rgba"],
            bounds=raster["bounds"],
            opacity=0.85,
            name=name,
        ).add_to(feature_group)
        return

    geojson = layer_data["geojson"]
    if layer_data.get("is_point"):
        if layer_data.get("point_mode") == "Points":
            for feature in geojson.get("features", []):
                geom = feature.get("geometry") or {}
                coords = geom.get("coordinates", [])
                if len(coords) >= 2:
                    folium.CircleMarker(
                        location=[coords[1], coords[0]],
                        radius=4,
                        color="#3b82f6",
                        fill=True,
                        fill_color="#3b82f6",
                        fill_opacity=0.7,
                        weight=1,
                    ).add_to(feature_group)
        else:
            heat_data = []
            for feature in geojson.get("features", []):
                geom = feature.get("geometry") or {}
                coords = geom.get("coordinates", [])
                if len(coords) >= 2:
                    heat_data.append([coords[1], coords[0]])
            if heat_data:
                HeatMap(
                    heat_data,
                    radius=15,
                    blur=20,
                    max_zoom=13,
                    min_opacity=0.3,
                ).add_to(feature_group)
    elif layer_data.get("is_line"):
        folium.GeoJson(
            geojson,
            name=name,
            style_function=lambda _: {
                "color": "#475569",
                "weight": 1.5,
                "opacity": 0.8,
            },
        ).add_to(feature_group)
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
        ).add_to(feature_group)


def add_uploaded_layer_to_group(feature_group, index: int, name: str, layer: dict) -> None:
    if layer.get("type") == "raster":
        raster = layer["raster"]
        folium.raster_layers.ImageOverlay(
            image=raster["rgba"],
            bounds=raster["bounds"],
            opacity=0.85,
            name=name,
        ).add_to(feature_group)
        return

    color = get_layer_color(index)
    geojson = layer["geojson"]

    if is_point_layer(geojson):
        if layer.get("point_mode") == "Points":
            for feature in geojson.get("features", []):
                geom = feature.get("geometry") or {}
                coords = geom.get("coordinates", [])
                if len(coords) >= 2:
                    folium.CircleMarker(
                        location=[coords[1], coords[0]],
                        radius=4,
                        color=color["color"],
                        fill=True,
                        fill_color=color["fill"],
                        fill_opacity=0.7,
                        weight=1,
                    ).add_to(feature_group)
        else:
            heat_data = []
            for feature in geojson.get("features", []):
                geom = feature.get("geometry") or {}
                coords = geom.get("coordinates", [])
                if len(coords) < 2:
                    continue
                heat_data.append([coords[1], coords[0]])

            HeatMap(
                heat_data,
                radius=15,
                blur=20,
                max_zoom=13,
                min_opacity=0.3,
            ).add_to(feature_group)
    else:
        folium.GeoJson(
            geojson,
            name=name,
            style_function=lambda _, c=color: {
                "color": c["color"],
                "weight": 2,
                "fillColor": c["fill"],
                "fillOpacity": 0.15,
            },
            marker_kwds={"radius": 6},
        ).add_to(feature_group)


def add_roads_layer(map_obj) -> None:
    folium.TileLayer(
        tiles="https://tiles.stadiamaps.com/tiles/stamen_toner_lines/{z}/{x}/{y}{r}.png",
        attr="Stamen Toner Lines via Stadia Maps",
        name="Roads",
        overlay=True,
        control=False,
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


def build_map_key(base_layer_data: dict, session_layers: dict, show_roads: bool) -> str:
    map_key_parts = sorted(base_layer_data.keys())
    map_key_parts += [f"{k}:{v.get('point_mode', '')}" for k, v in base_layer_data.items()]
    map_key_parts += [name for name, layer in session_layers.items() if layer["visible"]]
    map_key_parts.append(str(show_roads))
    return "map_" + "_".join(map_key_parts)