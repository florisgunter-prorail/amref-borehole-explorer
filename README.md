# Kenya Borehole Explorer

Streamlit map for reviewing Kenya borehole yield evidence, local hydrogeology layers, optional Google Earth Engine overlays, and optional yield-class predictions.

**Built by [ProRail](https://www.prorail.nl/) for [AMREF](https://amref.org/).** This repository is prepared for AMREF and their partner teams in Kenya.

This setup guide is for teams receiving access to the private GitHub repository and running the app locally on Windows.

## Handoff Status

This repository is prepared as the AMREF handoff package from ProRail. It includes:

- the Streamlit application source code;
- the runtime borehole and local layer data under `data/`;
- partner setup, Earth Engine, data, model, and troubleshooting documentation under `dev/docs/`;
- technical project deliverables under `dev/deliverables/Technical Documents/`.

The map and local layers are ready to use after installation and `git lfs pull`. Earth Engine overlays require each partner organization to configure its own Google Cloud / Earth Engine access. Yield prediction is optional and requires both Earth Engine and a trained model at `models/yield_classifier.joblib`; the repository does not include a production model by default.

## What You Get

| Capability | Requires |
| --- | --- |
| View borehole yield points | `data/boreholes.parquet` or `data/boreholes.csv` |
| View local hydrogeology and groundwater layers | `data/layers/` |
| View cloud overlays (rainfall, DEM, Sentinel-2, etc.) | Your own Earth Engine account |
| Predict yield class at a clicked point | Earth Engine + trained model at `models/yield_classifier.joblib` |
| Browse site technical reports | `dev/deliverables/Technical Documents/` |

The app is designed to start even when Earth Engine or the prediction model is not configured. Local layers still work; the sidebar shows `GEE offline` until credentials are added.

---

## Setup Guide

### 1. Prerequisites

Install these before starting:

| Tool | Purpose |
| --- | --- |
| [Git for Windows](https://git-scm.com/download/win) | Clone the repository |
| [Git LFS](https://git-lfs.com/) | Download large data and document files |
| [Python 3.12+](https://www.python.org/downloads/) | Run the app (enable **Add python.exe to PATH** during install) |
| A modern browser | View the Streamlit map |
| Google account + Cloud project | Only if you need Earth Engine layers or prediction |

Check your tools:

```powershell
git --version
git lfs version
python --version
```

If `python` is not recognized, install Python from python.org and restart PowerShell.

---

### 2. Clone The Repository

```powershell
git lfs install
git clone https://github.com/florisgunter-prorail/amref-borehole-explorer.git
cd amref_boreholes
git lfs pull
```

The repository is private. Ask ProRail for GitHub access if the clone command returns a permission error.

If Git LFS is not installed, large files may download as small pointer files instead of real data. Install Git LFS and run `git lfs pull` again.

---

### 3. Install The App

Create a virtual environment and install dependencies from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e .
```

If PowerShell blocks virtual environment activation:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.\.venv\Scripts\Activate.ps1
```

If geospatial packages such as Rasterio fail to install, retry from a clean virtual environment on 64-bit Python 3.12.

---

### 4. Prepare The Data Bundle

The app reads runtime data from `data/`. This folder may be included in the repository via Git LFS, or delivered separately as a zip or cloud download.

#### Required layout

```text
data/
  boreholes.parquet          # main borehole table (recommended)
  boreholes.csv              # human-readable fallback
  feature_metadata.csv       # column metadata
  layers/
    layers_manifest.csv
    set1_era5/               # ERA5 climate rasters
    set2_bgs_grids/          # BGS groundwater class rasters
    set3_hydrogeology/       # hydrogeology GeoJSON layers
      countries/
        Kenya.geojson
```

If the data bundle was delivered separately, copy it into `data/` after cloning.

#### Verify the data

```powershell
Test-Path data\boreholes.parquet
Test-Path data\layers\layers_manifest.csv
Test-Path data\layers\set3_hydrogeology\countries\Kenya.geojson
```

All three commands should return `True` for the best experience.

The full local layer bundle is about 1.3 GB. Some individual files exceed GitHub's normal file size limit and must be stored with Git LFS or delivered outside git.

More detail: [`dev/docs/data-guide.md`](dev/docs/data-guide.md)

---

### 5. Start The App

From the repository root, with the virtual environment activated:

```powershell
streamlit run app.py
```

Streamlit prints a local URL such as `http://localhost:8501`. Open it in your browser if it does not open automatically.

#### First checks after launch

- Sidebar title shows **Kenya Borehole Explorer**
- Borehole points appear on the map
- Local hydrogeology polygons are visible in the layer control
- Sidebar status shows `GEE offline` until Earth Engine is configured
- Prediction panel is disabled until a model file and GEE are both available

Use the map layer control to toggle boreholes, hydrogeology, local rasters, and (once configured) Earth Engine overlays.

---

### 6. Set Up Your Own Earth Engine Account

**Important:** this app does not ship with ProRail's Earth Engine credentials from development. Each partner organization must create and configure its own Google Cloud / Earth Engine access.

Earth Engine is optional for local-only viewing, but required for:

- Cloud map overlays (elevation, rainfall, Sentinel-2, WorldCover, etc.)
- Live yield prediction, because features are sampled from Earth Engine at the clicked point

#### 6.1 Create a Google Cloud project

1. Sign in to the [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project, for example `kenya-boreholes`.
3. Note the **Project ID** — the app needs this exact value later.

#### 6.2 Register the project for Earth Engine

Open this URL, replacing `YOUR-PROJECT-ID` with your Cloud project id:

```text
https://code.earthengine.google.com/register?project=YOUR-PROJECT-ID
```

During registration:

| Choice | Guidance |
| --- | --- |
| **Noncommercial** | Choose this for NGO, research, or public-benefit water and health work that qualifies for unpaid Earth Engine access. |
| **Commercial** | Choose this for private commercial consultancy. Requires billing. |

If you choose noncommercial, complete Google's eligibility questionnaire honestly and select a tier (Community or Contributor is typical for partner teams).

Official references:

- [Earth Engine access](https://developers.google.com/earth-engine/guides/access)
- [Noncommercial tiers](https://developers.google.com/earth-engine/guides/noncommercial_tiers)

Do this step early. Registration can require manual review.

#### 6.3 Enable the Earth Engine API

1. In Google Cloud Console, open **APIs & Services > Library**.
2. Search for **Google Earth Engine API**.
3. Select your project and click **Enable**.

Direct link:

```text
https://console.cloud.google.com/apis/library/earthengine.googleapis.com?project=YOUR-PROJECT-ID
```

#### 6.4 Confirm access in the Code Editor

1. Open [code.earthengine.google.com](https://code.earthengine.google.com/).
2. Select your Cloud project in the upper-right project picker.
3. Run:

   ```javascript
   print(ee.String('Earth Engine is working').getInfo());
   ```

If this works, your account and project registration are correct.

#### 6.5 Create a service account for the app

The Streamlit app should use a **service account**, not a person's daily login.

1. In Google Cloud Console, open **IAM & Admin > Service Accounts**.
2. Create a service account named, for example, `kenya-borehole-explorer`.
3. Grant a project role that allows Earth Engine use. **Editor** is the simplest option for local partner deployment.
4. Open the service account, go to **Keys > Add key > Create new key > JSON**, and download the key file.
5. Store the JSON key securely. Treat it like a password. Never commit it to git or share it in email or chat.

More detail: [`dev/docs/earth-engine-setup.md`](dev/docs/earth-engine-setup.md)

#### 6.6 Connect Earth Engine to this app

**Option A — environment variables (recommended)**

```powershell
$env:GEE_PROJECT = "your-google-cloud-project-id"
$env:GEE_SERVICE_ACCOUNT_JSON = "C:\path\to\service-account.json"
streamlit run app.py
```

To persist for your Windows user account:

```powershell
setx GEE_PROJECT "your-google-cloud-project-id"
setx GEE_SERVICE_ACCOUNT_JSON "C:\path\to\service-account.json"
```

Restart PowerShell after `setx`.

**Option B — Streamlit secrets file**

1. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`.
2. Set `gee_project` to your Cloud project id.
3. Copy the service-account fields from the downloaded JSON key into `[gee_service_account]`.
4. Run `streamlit run app.py`.

`.streamlit/secrets.toml` is gitignored and must never be committed.

#### 6.7 Verify Earth Engine in the app

1. Restart Streamlit.
2. Confirm the sidebar shows **GEE connected**.
3. Toggle a cloud layer such as elevation or rainfall.
4. If status is still offline, open **Connection details** in the sidebar and read the error message.

Optional Python test from the repository root:

```powershell
python -c "import json, ee; info=json.load(open(r'C:\path\to\service-account.json')); creds=ee.ServiceAccountCredentials(info['client_email'], key_data=json.dumps(info)); ee.Initialize(creds, project='your-google-cloud-project-id'); print('OK')"
```

---

### 7. Optional: Enable Yield Prediction

Prediction is optional. The map works without it, and the handoff does not include a production `models/yield_classifier.joblib` file by default.

Requirements:

- Earth Engine configured (Step 6)
- A trained model at `models/yield_classifier.joblib`
- `data/boreholes.parquet` and local layers under `data/layers/`

If no model file exists, train one from the repository root:

```powershell
python -m pip install -e ".[train]"
python dev/scripts/train_yield_classifier.py --trials 60
```

This writes `models/yield_classifier.joblib` and an evaluation report to `dev/reports/`.

In the app, open the **Predict yield class** sidebar panel, enable it, and click anywhere on the map.

More detail: [`dev/docs/model-and-prediction.md`](dev/docs/model-and-prediction.md)

---

### 8. Daily Use

From the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

Browse site technical reports in [`dev/deliverables/Technical Documents/README.md`](dev/deliverables/Technical%20Documents/README.md).

---

## Troubleshooting

| Problem | What to try |
| --- | --- |
| `python` not recognized | Install Python 3.12+ and enable PATH; restart PowerShell |
| PowerShell blocks `.venv` activation | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| Geospatial packages fail to install | Upgrade pip/setuptools/wheel; use a clean venv on 64-bit Python 3.12 |
| No boreholes on the map | Check `data/boreholes.parquet` exists |
| Local layers missing | Run `git lfs pull` or restore the `data/layers/` bundle |
| Sidebar shows `GEE offline` | Complete Step 6; confirm project id and service-account JSON path |
| Code Editor works, app does not | Ensure the app uses the same Cloud project id as the Code Editor |
| Prediction disabled | Train or copy `models/yield_classifier.joblib` and configure Earth Engine |
| First GEE load is slow | Normal on cold start; later loads use `.gee_cache/` |

More detail: [`dev/docs/troubleshooting.md`](dev/docs/troubleshooting.md)

---

## Repository Layout

| Path | Purpose |
| --- | --- |
| `app.py` | Streamlit entry point |
| `*.py` | App modules for map rendering, data loading, GEE, and prediction |
| `data/` | Runtime borehole table and local layer bundle |
| `img/` | App assets |
| `models/` | Optional trained model for prediction |
| `.streamlit/` | Local Streamlit config and secrets template |
| `dev/` | Partner docs, technical deliverables, training scripts, and development artifacts |

Everything not required to run the app lives under `dev/`. See [`dev/README.md`](dev/README.md) for the full index.

Additional documentation:

- [`dev/docs/partner-quickstart.md`](dev/docs/partner-quickstart.md)
- [`dev/docs/earth-engine-setup.md`](dev/docs/earth-engine-setup.md)
- [`dev/docs/data-guide.md`](dev/docs/data-guide.md)
- [`dev/docs/model-and-prediction.md`](dev/docs/model-and-prediction.md)
- [`dev/docs/architecture.md`](dev/docs/architecture.md)

---

## License And Data Use

Source code is MIT-licensed by ProRail. See [`LICENSE`](LICENSE).

The MIT license does not apply to project data or files under `dev/deliverables/`. Those materials are shared for AMREF and approved partner project use only. See [`NOTICE`](NOTICE).
