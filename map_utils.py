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


def add_catalog_raster(map_obj, spec, raster: dict) -> None:
    """Add a local raster to the map using styling from a LayerSpec."""
    layer_group = folium.FeatureGroup(name=spec.name, show=spec.show_by_default)
    folium.raster_layers.ImageOverlay(
        image=raster["rgba"],
        bounds=raster["bounds"],
        opacity=spec.opacity,
        name=spec.name,
    ).add_to(layer_group)
    layer_group.add_to(map_obj)


def add_catalog_vector(map_obj, spec, geojson: dict) -> None:
    """Add a local vector layer to the map using styling from a LayerSpec.

    Uses geology-style categorical colours when the GeoJSON carries a natural
    category field, otherwise falls back to a single translucent fill.
    """
    layer_group = folium.FeatureGroup(name=spec.name, show=spec.show_by_default)

    palette = spec.palette or _CATEGORY_COLORS
    category_field = _get_polygon_category_field(geojson)
    color_map: dict[str, str] = {}
    if category_field:
        values = []
        for feature in geojson.get("features", []):
            value = (feature.get("properties") or {}).get(category_field)
            if value is None:
                continue
            text = str(value)
            if text not in values:
                values.append(text)
        color_map = {value: palette[idx % len(palette)] for idx, value in enumerate(values)}

    fallback_fill = palette[0] if palette else "#3b82f6"

    def style_function(feature, field=category_field, cmap=color_map):
        if field is None:
            fill = fallback_fill
        else:
            value = (feature.get("properties") or {}).get(field)
            fill = cmap.get(str(value) if value is not None else "", fallback_fill)
        return {
            "color": "#1f2937",
            "weight": 0.6,
            "fillColor": fill,
            "fillOpacity": spec.opacity,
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
        name=spec.name,
        style_function=style_function,
        tooltip=tooltip,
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
                    border-radius: 16px !important;
                    background: rgba(255, 255, 255, 0.97) !important;
                    box-shadow: 0 18px 48px rgba(15, 23, 42, 0.20) !important;
                    overflow: hidden;
                }

                .leaflet-control-layers-toggle {
                    width: 44px !important;
                    height: 44px !important;
                    background-image: none !important;
                    background: rgba(255, 255, 255, 0.97) !important;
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
                    min-width: 240px;
                    max-width: 260px;
                    max-height: min(60vh, 520px);
                    display: flex !important;
                    flex-direction: column;
                    overflow: hidden !important;
                }

                .lc-header {
                    position: sticky;
                    top: 0;
                    z-index: 2;
                    background: rgba(255, 255, 255, 0.97);
                    padding: 10px 12px 8px;
                    border-bottom: 1px solid #e2e8f0;
                }

                .lc-header-title {
                    color: #0f172a;
                    font-size: 0.78rem;
                    font-weight: 700;
                    letter-spacing: 0.04em;
                    text-transform: uppercase;
                    margin-bottom: 6px;
                }

                .lc-search {
                    width: 100%;
                    box-sizing: border-box;
                    border: 1px solid #cbd5e1;
                    border-radius: 8px;
                    padding: 5px 8px;
                    font-size: 0.75rem;
                    color: #0f172a;
                    background: #f8fafc;
                    outline: none;
                    transition: border-color 0.15s ease, background 0.15s ease;
                }

                .lc-search:focus {
                    border-color: #2563eb;
                    background: #ffffff;
                }

                .leaflet-control-layers-list {
                    padding: 8px 10px 10px;
                    overflow-y: auto;
                    overflow-x: hidden;
                    max-height: calc(min(60vh, 520px) - 62px);
                    scrollbar-width: thin;
                    scrollbar-color: #cbd5e1 transparent;
                }

                .leaflet-control-layers-list::-webkit-scrollbar {
                    width: 6px;
                }

                .leaflet-control-layers-list::-webkit-scrollbar-thumb {
                    background: #cbd5e1;
                    border-radius: 3px;
                }

                .leaflet-control-layers-list::-webkit-scrollbar-track {
                    background: transparent;
                }

                .leaflet-control-layers-base,
                .leaflet-control-layers-separator {
                    display: none !important;
                }

                .leaflet-control-layers-overlays {
                    display: flex;
                    flex-direction: column;
                    gap: 2px;
                    margin: 0;
                }

                .leaflet-control-layers-overlays label {
                    display: flex;
                    align-items: center;
                    gap: 8px;
                    margin: 0;
                    padding: 4px 8px;
                    border: 0;
                    border-radius: 6px;
                    background: transparent;
                    color: #0f172a;
                    font-size: 0.78rem;
                    font-weight: 500;
                    line-height: 1.25;
                    cursor: pointer;
                    transition: background 0.12s ease;
                }

                .leaflet-control-layers-overlays label:hover {
                    background: #eff6ff;
                }

                .leaflet-control-layers-overlays label.lc-hidden {
                    display: none !important;
                }

                .leaflet-control-layers-selector {
                    width: 14px;
                    height: 14px;
                    margin: 0 !important;
                    accent-color: #2563eb;
                    flex: 0 0 auto;
                }

                .leaflet-control-layers span {
                    flex: 1 1 auto;
                    word-break: break-word;
                }

                .lc-empty {
                    padding: 8px;
                    color: #64748b;
                    font-size: 0.75rem;
                    font-style: italic;
                    text-align: center;
                }
            </style>
            <script>
              (function() {
                function decorate(control) {
                  if (!control || control.dataset.lcDecorated === "1") return;
                  control.dataset.lcDecorated = "1";

                  var list = control.querySelector(".leaflet-control-layers-list");
                  if (!list) return;

                  // Inject sticky header with title + search input.
                  var header = document.createElement("div");
                  header.className = "lc-header";
                  header.innerHTML =
                    '<div class="lc-header-title">Map layers</div>' +
                    '<input type="text" class="lc-search" placeholder="Filter layers...">';
                  control.insertBefore(header, list);

                  var input = header.querySelector(".lc-search");
                  var empty = document.createElement("div");
                  empty.className = "lc-empty";
                  empty.textContent = "No layers match that filter.";
                  empty.style.display = "none";
                  list.appendChild(empty);

                  // Stop Leaflet from eating keystrokes inside the search box.
                  ["click", "dblclick", "mousedown", "touchstart", "keydown", "keyup"].forEach(function(evt) {
                    input.addEventListener(evt, function(e) { e.stopPropagation(); });
                  });

                  function filter() {
                    var q = input.value.trim().toLowerCase();
                    var labels = list.querySelectorAll(".leaflet-control-layers-overlays label");
                    var shown = 0;
                    labels.forEach(function(lbl) {
                      var txt = lbl.textContent.trim().toLowerCase();
                      var match = !q || txt.indexOf(q) !== -1;
                      lbl.classList.toggle("lc-hidden", !match);
                      if (match) shown++;
                    });
                    empty.style.display = shown === 0 ? "block" : "none";
                  }
                  input.addEventListener("input", filter);
                }

                function scan() {
                  document
                    .querySelectorAll(".leaflet-control-layers.leaflet-control-layers-expanded")
                    .forEach(decorate);
                }

                var obs = new MutationObserver(scan);
                obs.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["class"] });
                scan();
              })();
            </script>
            """
        )
    )


def build_map_key(base_layer_data: dict, session_layers: dict) -> str:
    map_key_parts = sorted(base_layer_data.keys())
    map_key_parts += sorted(session_layers.keys())
    return "map_" + "_".join(map_key_parts)