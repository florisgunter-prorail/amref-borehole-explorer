# Architecture

The app uses a hybrid layer model: local files provide core borehole and hydrogeology evidence, while Google Earth Engine provides optional cloud-hosted overlays.

## Layer Sources

| Source | Location | Examples |
| --- | --- | --- |
| `boreholes` | `data/boreholes.parquet` | Borehole yield points classified by yield. |
| `local_vector` | `data/layers/set3_hydrogeology/countries/*.geojson` | BGS hydrogeology polygons. |
| `local_raster` | `data/layers/set2_bgs_grids/*.tif` | Groundwater productivity, storage, and depth-to-water rasters. |
| `gee_image` | Google Earth Engine public catalog | DEM, CHIRPS rainfall, JRC surface water, Sentinel-2, MODIS NDVI, WorldCover. |

## Code Map

| File | Role |
| --- | --- |
| `app.py` | Builds the Streamlit UI, sidebar, Folium map, uploads, and prediction panel. |
| `layer_catalog.py` | Defines every app layer as a `LayerSpec`. |
| `gee_auth.py` | Resolves credentials and initializes Earth Engine. |
| `gee_cache.py` | Caches Earth Engine tile URLs in memory and on disk. |
| `gee_utils.py` | Converts Earth Engine images into Folium tile layers. |
| `borehole_utils.py` | Loads and renders borehole yield points. |
| `map_utils.py` | Renders catalog vectors, rasters, roads, uploads, and layer styling. |
| `raster_utils.py` | Loads GeoTIFFs and prepares them for map display. |
| `geojson_utils.py` | Loads, simplifies, and validates GeoJSON. |
| `features.py` | Samples local and GEE features for model training and prediction. |
| `prediction.py` | Loads a trained model and predicts at clicked coordinates. |
| `dev/scripts/train_yield_classifier.py` | Trains and evaluates yield classifiers. |

## Data Flow

```mermaid
flowchart LR
    dataBundle["data bundle"] --> appRuntime["Streamlit app"]
    technicalDocs["dev/deliverables/Technical Documents"] --> partnerReview["partner review"]
    geeCatalog["Earth Engine catalog"] --> geeTiles["GEE tile URLs"]
    geeTiles --> appRuntime
    appRuntime --> foliumMap["interactive Folium map"]
    dataBundle --> featureSampling["feature sampling"]
    geeCatalog --> featureSampling
    modelBundle["models/yield_classifier.joblib"] --> predictionPanel["prediction panel"]
    featureSampling --> predictionPanel
    predictionPanel --> appRuntime
```

## Adding Or Changing Layers

Most layer changes should happen in `layer_catalog.py`. Add or update a `LayerSpec` with source, path or Earth Engine factory, display group, palette, opacity, and default visibility. `app.py` renders the catalog generically.

## Caches And Generated Outputs

- `.gee_cache/` stores Earth Engine tile URLs and can be deleted safely.
- `.feature_cache/` stores sampled model features and can be regenerated.
- `models/` stores trained model bundles and is not committed by default.
- `dev/` stores development-only notebooks, logs, reports, and legacy archive material.
