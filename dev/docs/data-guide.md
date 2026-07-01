# Data Guide

The app reads runtime data from `data/`. The folder is intentionally separate from development artifacts and partner technical documents.

## Required Runtime Files

| Path | Required | Purpose |
| --- | --- | --- |
| `data/boreholes.parquet` | Recommended | Main borehole table loaded by the app. |
| `data/boreholes.csv` | Fallback | Human-readable backup of the same borehole table. |
| `data/feature_metadata.csv` | Training and analysis | Feature descriptions and groups. |
| `data/layers/` | Recommended | Local raster and vector layers used by the app and model pipeline. |
| `data/layers/layers_manifest.csv` | Recommended | Inventory of local layer files. |

The current local data bundle is about 1.3 GB. Some single files are larger than GitHub's normal file limit, so do not add them as regular Git blobs.

## Git LFS Guidance

This repository includes `.gitattributes` patterns for large binary and geospatial files. Before adding data files, make sure Git LFS is installed:

```powershell
git lfs install
git lfs track
git status
```

When preparing the GitHub handoff, verify large files are represented as LFS objects after `git add`:

```powershell
git lfs ls-files
git status --short
```

If Git LFS quota is not available for the private GitHub organization, keep `data/layers/` out of git and deliver it as a release asset, SharePoint/OneDrive bundle, or other agreed data package. In that case, the partner must place the bundle back into `data/layers/` before running all local layers.

## Expected Folder Layout

```text
data/
  boreholes.parquet
  boreholes.csv
  feature_metadata.csv
  README.md
  layers/
    README.md
    layers_manifest.csv
    set1_era5/
    set2_bgs_grids/
    set3_hydrogeology/
```

## Local Layer Groups

- `set1_era5/` contains static and dynamic ERA5-derived rasters.
- `set2_bgs_grids/` contains BGS groundwater productivity, storage, depth-to-water, and related rasters.
- `set3_hydrogeology/` contains hydrogeology GeoJSON layers, including country-level files.

## Verification

From the repository root, check that the minimum app files exist:

```powershell
Test-Path data\boreholes.parquet
Test-Path data\layers\layers_manifest.csv
Test-Path data\layers\set3_hydrogeology\countries\Kenya.geojson
```

All three should return `True` for the best local-layer experience.

## Data Privacy And Use

The borehole and site data contains real locations and project context. Treat it as project data for AMREF and approved partners. The application was built by ProRail for AMREF. Project data is not covered by the code MIT license; see `../../NOTICE`.
