PAGE_CONFIG = {
    "page_title": "Borehole Explorer",
    "page_icon": "🗺️",
    "layout": "wide",
    "initial_sidebar_state": "expanded",
}

LAYER_COLORS = [
    {"color": "#3b82f6", "fill": "#3b82f6"},
    {"color": "#10b981", "fill": "#10b981"},
    {"color": "#f59e0b", "fill": "#f59e0b"},
    {"color": "#ef4444", "fill": "#ef4444"},
    {"color": "#8b5cf6", "fill": "#8b5cf6"},
    {"color": "#ec4899", "fill": "#ec4899"},
    {"color": "#06b6d4", "fill": "#06b6d4"},
    {"color": "#84cc16", "fill": "#84cc16"},
]

KENYA_CENTER = [-6, 37.9]
KENYA_ZOOM = 7
KENYA_BOUNDS = [[-4.8, 33.8], [5.1, 42.0]]
KENYA_COUNTRY_NAME = "Kenya"
MAX_RASTER_DIM = 4096

RASTER_LEGEND_GRADIENT = "linear-gradient(to right, #ffffff, #d9d9d9, #bdbdbd, #969696, #636363, #252525)"
HEATMAP_LEGEND_GRADIENT = "linear-gradient(to right, rgba(0,0,255,0), #0000ff, #00ff00, #ffff00, #ff0000)"
LEGEND_CONTAINER_STYLE = "margin: 4px 0 6px 0;"
LEGEND_BAR_STYLE = "height: 10px; border-radius: 4px;"
LEGEND_LABELS_STYLE = "display:flex; justify-content:space-between; font-size:0.7rem; color:#94a3b8; margin-top:2px;"

YIELD_BINS = [0.0, 1.0, 3.0, 5.0, 10.0, 20.0]
YIELD_BIN_LABELS = ["< 1", "1 – 3", "3 – 5", "5 – 10", "10 – 20", "> 20"]
YIELD_BIN_COLORS = ["#b91c1c", "#f87171", "#fbbf24", "#93c5fd", "#3b82f6", "#1e3a8a"]

GEOLOGY_PALETTE = [
    "#4f46e5", "#0ea5e9", "#14b8a6", "#22c55e", "#eab308",
    "#f97316", "#ef4444", "#ec4899", "#a855f7", "#64748b",
]

ELEVATION_PALETTE = ["#0f5132", "#6aa84f", "#f6cf74", "#b45309", "#7f1d1d"]
RAINFALL_PALETTE = ["#f1f5f9", "#cbd5e1", "#60a5fa", "#2563eb", "#1e3a8a"]
NDVI_PALETTE = ["#b45309", "#f6cf74", "#a3e635", "#22c55e", "#14532d"]

SLOPE_PALETTE = ["#f0fdf4", "#bbf7d0", "#fde68a", "#f97316", "#b91c1c"]
TWI_PALETTE = ["#fef3c7", "#bae6fd", "#38bdf8", "#2563eb", "#1e3a8a"]
TPI_PALETTE = ["#7c2d12", "#b45309", "#f5f5f4", "#60a5fa", "#1e3a8a"]
ARIDITY_PALETTE = ["#7c2d12", "#b45309", "#eab308", "#22c55e", "#0f5132"]
LST_PALETTE = ["#1e3a8a", "#38bdf8", "#facc15", "#f97316", "#7f1d1d"]
SAND_PALETTE = ["#1e3a8a", "#60a5fa", "#eab308", "#b45309", "#7c2d12"]

SURFACE_WATER_PALETTE = ["#bae6fd", "#38bdf8", "#2563eb", "#1e3a8a"]
RIVER_PALETTE = ["#2563eb"]
BEDROCK_PALETTE = ["#7c2d12", "#b45309", "#fde68a", "#60a5fa", "#1e3a8a"]
GRACE_PALETTE = ["#7f1d1d", "#f59e0b", "#f5f5f4", "#60a5fa", "#1e3a8a"]
RETENTION_PALETTE = ["#78350f", "#ca8a04", "#fde68a", "#38bdf8", "#1e3a8a"]
FLOWACC_PALETTE = ["#f1f5f9", "#a5f3fc", "#22d3ee", "#0284c7", "#0c4a6e"]

WORLDCOVER_CLASSES = [
    ("10", "Tree cover", "#006400"),
    ("20", "Shrubland", "#ffbb22"),
    ("30", "Grassland", "#ffff4c"),
    ("40", "Cropland", "#f096ff"),
    ("50", "Built-up", "#fa0000"),
    ("60", "Bare / sparse", "#b4b4b4"),
    ("70", "Snow & ice", "#f0f0f0"),
    ("80", "Permanent water", "#0064c8"),
    ("90", "Herbaceous wetland", "#0096a0"),
    ("95", "Mangroves", "#00cf75"),
    ("100", "Moss & lichen", "#fae6a0"),
]

APP_CSS = """
<style>
    html, body,
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"] {
        height: 100vh !important;
        overflow: hidden !important;
        background: #0f172a;
    }

    .stApp {
        overflow: hidden !important;
    }

    .stApp header, footer, #MainMenu {
        display: none !important;
    }

    [data-testid="stMainBlockContainer"] {
        max-width: 100% !important;
        padding: 0 !important;
        height: 100vh !important;
        overflow: hidden !important;
    }

    [data-testid="stMain"] [data-testid="stVerticalBlock"] {
        gap: 0 !important;
        height: 100vh !important;
    }

    [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
        height: auto !important;
    }

    [data-testid="stMain"] iframe {
        height: 100vh !important;
        width: 100% !important;
        border: none !important;
        border-radius: 0 !important;
    }

    [data-testid="stSidebar"] {
        background: #1e293b;
        border-right: 1px solid #334155;
        min-width: 350px !important;
        max-width: 350px !important;
        transform: none !important;
    }

    /* Keep map fixed while data pane scrolls */
    [data-testid="stSidebar"] > div:first-child {
        height: 100vh !important;
        max-height: 100vh !important;
        overflow-y: auto !important;
        overflow-x: hidden !important;
    }

    [data-testid="stSidebar"] [data-testid="stSidebarContent"] {
        height: 100% !important;
        max-height: 100% !important;
        overflow-y: auto !important;
        overflow-x: hidden !important;
        padding-bottom: 1rem;
    }

    button[data-testid="stSidebarCollapseButton"],
    [data-testid="collapsedControl"],
    [data-testid="stSidebarCollapsedControl"] {
        display: none !important;
    }

    [data-testid="stSidebar"] [data-testid="stImage"] {
        width: 60% !important;
        margin: 1rem auto 0.5rem;
    }

    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] span,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] small,
    [data-testid="stSidebar"] div,
    [data-testid="stSidebar"] .uploadedFileName,
    [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] span,
    [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] div,
    [data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] small,
    [data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"] span,
    [data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"] div,
    [data-testid="stSidebar"] button[kind="secondary"] {
        color: #e2e8f0 !important;
    }

    [data-testid="stSidebar"] .stFileUploader {
        background: #0f172a;
        border: 2px dashed #475569;
        border-radius: 12px;
        padding: 1rem;
        transition: border-color 0.2s;
    }

    [data-testid="stSidebar"] .stFileUploader:hover {
        border-color: #60a5fa;
    }

    .sidebar-title {
        font-size: 1.25rem;
        font-weight: 700;
        color: #f8fafc !important;
        letter-spacing: -0.02em;
        margin-bottom: 0.35rem;
    }

    .gee-pill {
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
        font-size: 0.7rem;
        color: #cbd5e1 !important;
        padding: 0.15rem 0.55rem;
        border: 1px solid #334155;
        border-radius: 999px;
        background: rgba(15, 23, 42, 0.35);
        margin-bottom: 0.85rem;
    }

    .gee-dot {
        width: 7px;
        height: 7px;
        border-radius: 50%;
        display: inline-block;
    }

    .layer-row {
        display: flex;
        align-items: center;
        gap: 0.35rem;
        margin-top: 0.5rem;
    }

    .layer-name {
        color: #e2e8f0 !important;
        font-weight: 500;
        font-size: 0.82rem;
    }

    .layer-meta {
        color: #94a3b8 !important;
        font-size: 0.7rem;
    }

    [data-testid="stSidebar"] [data-testid="stExpander"] {
        border: 1px solid #334155 !important;
        border-radius: 10px !important;
        background: rgba(15, 23, 42, 0.35) !important;
        margin-bottom: 0.4rem !important;
        overflow: hidden;
    }

    [data-testid="stSidebar"] [data-testid="stExpander"] details summary,
    [data-testid="stSidebar"] [data-testid="stExpander"] details[open] summary,
    [data-testid="stSidebar"] [data-testid="stExpander"] [data-testid="stExpanderHeader"],
    [data-testid="stSidebar"] [data-testid="stExpander"] [data-testid="stExpanderToggleIcon"] {
        background: transparent !important;
        color: #cbd5e1 !important;
        font-size: 0.72rem !important;
        font-weight: 600 !important;
        letter-spacing: 0.05em;
        text-transform: uppercase;
        padding: 0.35rem 0.6rem !important;
    }

    [data-testid="stSidebar"] [data-testid="stExpander"] summary *,
    [data-testid="stSidebar"] [data-testid="stExpander"] [data-testid="stExpanderHeader"] * {
        color: #cbd5e1 !important;
        fill: #cbd5e1 !important;
    }

    [data-testid="stSidebar"] [data-testid="stExpander"] summary:hover,
    [data-testid="stSidebar"] [data-testid="stExpander"] [data-testid="stExpanderHeader"]:hover {
        background: rgba(148, 163, 184, 0.08) !important;
    }

    [data-testid="stSidebar"] [data-testid="stExpander"] [data-testid="stExpanderDetails"] {
        padding: 0 0.6rem 0.6rem !important;
        background: transparent !important;
    }

    .empty-state {
        text-align: center;
        padding: 2rem 1rem;
    }

    .empty-state-icon {
        font-size: 2.5rem;
        margin-bottom: 0.5rem;
    }

    .empty-state-text {
        font-size: 0.9rem;
        color: #cbd5e1 !important;
        line-height: 1.5;
    }

    [data-testid="stSidebar"] .stAlert {
        background: rgba(59, 130, 246, 0.08);
        border: 1px solid rgba(59, 130, 246, 0.2);
        border-radius: 10px;
        color: #93c5fd !important;
    }

    .layer-name--disabled {
        color: #64748b !important;
        font-style: italic;
    }

</style>
"""