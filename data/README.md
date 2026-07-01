# Runtime Data Bundle

This folder is the runtime data location for the Kenya Borehole Explorer Streamlit app.

## Files

| File / folder | Purpose |
| --- | --- |
| `boreholes.parquet` | Main borehole table used by the app. Preferred because it loads quickly and preserves data types. |
| `boreholes.csv` | Human-readable copy of the borehole table and fallback reference. |
| `feature_metadata.csv` | Column metadata used for analysis and model feature documentation. |
| `layers/` | Local raster/vector layer bundle used for map overlays and model features. See `layers/README.md`. |
| `README.md` | This file. |

## App Usage

The app expects this folder to sit at the repository root:

```text
amref_boreholes/
  app.py
  data/
    boreholes.parquet
    boreholes.csv
    feature_metadata.csv
    layers/
```

Start the app from the repository root:

```powershell
streamlit run app.py
```

## Large File Handling

The full local layer bundle is large. Files under `data/layers/` should be stored with Git LFS or delivered as a separate data package if the GitHub organization does not have enough LFS quota.

The root `.gitattributes` file includes LFS patterns for common geospatial and binary formats.

## Contents Of `boreholes.*`

- Rows: 2,999 boreholes across Africa.
- Rows with missing or zero `yield` have been dropped so every row is map-plottable and has a valid target.
- Kenya is the main app focus and default view.
- Yield is stored in L/s.

Column groups are described in `feature_metadata.csv`.

## Provenance

This bundle was prepared from the project borehole and environmental feature pipeline. Keep any regenerated or replacement bundle in this same layout so the app and documentation remain valid.

Project data is not covered by the source-code MIT license. See `../NOTICE`.
