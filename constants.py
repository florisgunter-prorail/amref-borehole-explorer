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

KENYA_CENTER = [-5.0, 37.9]
KENYA_ZOOM = 7
MAX_RASTER_DIM = 4096

RASTER_LEGEND_GRADIENT = "linear-gradient(to right, #ffffff, #d9d9d9, #bdbdbd, #969696, #636363, #252525)"
HEATMAP_LEGEND_GRADIENT = "linear-gradient(to right, rgba(0,0,255,0), #0000ff, #00ff00, #ffff00, #ff0000)"
LEGEND_CONTAINER_STYLE = "margin: 2px 0 10px 1.75rem;"
LEGEND_BAR_STYLE = "height: 10px; border-radius: 4px;"
LEGEND_LABELS_STYLE = "display:flex; justify-content:space-between; font-size:0.7rem; color:#94a3b8; margin-top:2px;"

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
        font-size: 1.5rem;
        font-weight: 700;
        color: #f8fafc !important;
        margin-bottom: 0.25rem;
        letter-spacing: -0.02em;
    }

    .sidebar-subtitle {
        font-size: 0.85rem;
        color: #cbd5e1 !important;
        margin-bottom: 1.5rem;
    }

    .section-header {
        font-size: 0.7rem;
        font-weight: 600;
        color: #94a3b8 !important;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin: 1.5rem 0 0.75rem;
        padding-bottom: 0.5rem;
        border-bottom: 1px solid #475569;
    }

    .layer-name {
        color: #e2e8f0 !important;
        font-weight: 500;
        font-size: 0.9rem;
    }

    .layer-meta {
        color: #94a3b8 !important;
        font-size: 0.75rem;
        margin-top: 0.15rem;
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

</style>
"""