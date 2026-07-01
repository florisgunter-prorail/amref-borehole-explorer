# Local Layers Bundle

This folder contains local geospatial layers used by the Streamlit map and optional model feature extraction.

## Current Bundle

The local bundle contains 69 layers across 5 groups and is about 1.3 GB in the current workspace. The largest files are NetCDF, GeoTIFF, and GeoJSON data, so Git LFS or a separate data package is required for GitHub sharing.

## Folder Layout

```text
data/layers/
  layers_manifest.csv
  README.md
  set1_era5/
    static/
    dynamic/
      time_mean/
      raw/
  set2_bgs_grids/
    *.tif
    *_legend.csv
    *.xyz.txt
    rasters/
  set3_hydrogeology/
    africa_hydrogeology.geojson
    countries/
```

## Layer Groups

| Group | Purpose |
| --- | --- |
| `set1_era5_dynamic` | ERA5 dynamic time-mean climate and land variables. |
| `set1_era5_static` | ERA5 static land variables. |
| `set2_bgs_grids` | BGS groundwater class rasters and legends. |
| `set2_rasters` | Additional raster inputs. |
| `set3_hydrogeology` | BGS Africa Groundwater Atlas hydrogeology polygons. |

See `layers_manifest.csv` for per-layer metadata.

## Coordinate Reference Systems

Most layers are in WGS84 longitude/latitude (`EPSG:4326`) and overlay directly on the borehole points. Some rasters may use projected CRS and should be handled through Rasterio or a pre-processing step when adding new layers.

## App Integration

Layer paths and display settings are declared in `../../layer_catalog.py`. Add or change layers there rather than hard-coding paths in `app.py`.

## Large File Note

Files in this folder should not be committed as normal Git blobs. Use Git LFS for `.tif`, `.nc`, `.geojson`, `.txt` grid exports, and other large binaries, or provide the folder as a separate partner data bundle.
