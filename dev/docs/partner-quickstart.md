# Partner Quickstart

This guide is for AMREF and partner teams receiving access to the private GitHub repository and running the app locally on Windows.

This application was built by ProRail for AMREF.

## Prerequisites

Install these before starting:

- Git for Windows.
- Git LFS, if the repository includes large data files.
- Python 3.12 or newer.
- A modern browser.
- A Google account and Google Cloud project with Earth Engine access, if you need cloud overlays or live prediction. Each partner organization must set up its own account. See `earth-engine-setup.md`.

Check your tools:

```powershell
git --version
git lfs version
python --version
```

If `python` is not available, install Python from python.org and select the option that adds Python to PATH.

## Clone The Repository

```powershell
git lfs install
git clone <private-github-repo-url>
cd amref_boreholes
git lfs pull
```

If the data bundle is delivered separately, copy it into `data/` after cloning. The expected layout is described in `data-guide.md`.

## Create A Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
```

If PowerShell blocks activation, run:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.\.venv\Scripts\Activate.ps1
```

## Start The App

```powershell
streamlit run app.py
```

The app opens in a browser. If it does not open automatically, copy the local URL from the terminal into your browser.

## First Checks

After launch, confirm:

- The sidebar title says `Kenya Borehole Explorer`.
- Borehole points appear when `data/boreholes.parquet` is present.
- Local hydrogeology or groundwater layers appear when `data/layers/` is present.
- The sidebar shows `GEE offline` until Earth Engine credentials are configured.
- Prediction is disabled until a valid model exists at `models/yield_classifier.joblib` and GEE is configured.

## Set Up Your Own Earth Engine Account

The app does not ship with ProRail's Earth Engine credentials from development. Your organization needs its own access before cloud layers or prediction will work.

Follow `earth-engine-setup.md` for the full process. In short:

1. Create a Google Cloud project.
2. Register it for Earth Engine at `https://code.earthengine.google.com/register?project=YOUR-PROJECT-ID`.
3. Enable the Earth Engine API in Google Cloud Console.
4. Confirm access in the [Earth Engine Code Editor](https://code.earthengine.google.com/).
5. Create a service account, download the JSON key, and configure either:
   - `GEE_PROJECT` plus `GEE_SERVICE_ACCOUNT_JSON`, or
   - `.streamlit/secrets.toml` from `.streamlit/secrets.toml.example`.

Then restart the app and confirm the sidebar shows `GEE connected`.

## Daily Use

Start from the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

Use the layer control on the map to toggle boreholes, hydrogeology, local rasters, and Earth Engine layers. Use `../deliverables/Technical Documents/README.md` to find source reports by site.
