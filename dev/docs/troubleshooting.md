# Troubleshooting

## `python` Is Not Recognized

Install Python 3.12 or newer from python.org and enable `Add python.exe to PATH`. Restart PowerShell after installation.

## PowerShell Blocks Virtual Environment Activation

Run:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.\.venv\Scripts\Activate.ps1
```

## Geospatial Packages Fail To Install

Rasterio and GeoPandas depend on native geospatial libraries. First upgrade packaging tools:

```powershell
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e .
```

If installation still fails on Windows, use Python 3.12 and confirm you are on 64-bit Python. Installing from a clean virtual environment usually avoids mixed binary dependency issues.

## The App Starts But The Map Has No Boreholes

Check that `data/boreholes.parquet` exists. If only `data/boreholes.csv` exists, the app may still load a fallback depending on the current code path. See `data-guide.md` for the expected layout.

## Local Layers Are Missing

Check for:

```powershell
Test-Path data\layers\layers_manifest.csv
Test-Path data\layers\set3_hydrogeology\countries\Kenya.geojson
```

If either is `False`, restore the data bundle or run `git lfs pull`.

## Earth Engine Layers Are Missing

This is expected until your organization completes its own Earth Engine setup. The app does not include ProRail development credentials. Follow `earth-engine-setup.md` from project registration through service-account configuration. If credentials are configured, use the sidebar connection details and retry button.

## Prediction Is Disabled

Prediction needs a valid `models/yield_classifier.joblib` and Earth Engine access. The app can still be used for mapping and document review without prediction.

## First Load Is Slow

The first GEE tile load may take time while Earth Engine returns tile URLs. Successful URLs are cached in `.gee_cache/` for faster reruns.

## GitHub Large File Errors

If GitHub rejects a push because a file is too large, do not retry the same push. Confirm Git LFS tracking is active, remove the regular blob from the commit, and recommit the file as an LFS object. Large files in this project are usually under `data/layers/`.
