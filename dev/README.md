# Development And Partner Materials

This folder contains everything that is not required to run the Streamlit app from the repository root.

The application was built by **ProRail** for **AMREF**.

## Layout

| Path | Purpose |
| --- | --- |
| `docs/` | Partner setup guides, data notes, Earth Engine setup, troubleshooting, and architecture. |
| `deliverables/Technical Documents/` | Site reports, surveys, water analysis PDFs, layouts, and spreadsheets. |
| `scripts/` | Offline model training and evaluation scripts. |
| `notebooks/` | Exploratory notebooks. |
| `logs/` | Local training and smoke-test logs. |
| `reports/` | Generated model evaluation reports and plots. |
| `archive/` | Historical or legacy GIS/data material. |

## Partner Documentation

- `docs/partner-quickstart.md` - full local setup for a fresh clone.
- `docs/earth-engine-setup.md` - how partners create their own Google Cloud / Earth Engine account, service account, and app credentials.
- `docs/data-guide.md` - runtime data layout and Git LFS guidance.
- `docs/model-and-prediction.md` - yield classifier behavior and retraining.
- `docs/troubleshooting.md` - common setup and runtime issues.
- `docs/architecture.md` - app architecture and code map.
- `deliverables/Technical Documents/README.md` - index of technical deliverables.

## Training

From the repository root:

```powershell
python -m pip install -e ".[train]"
python dev/scripts/train_yield_classifier.py --trials 60
```

Training writes the runtime model to `models/yield_classifier.joblib` and evaluation output to `dev/reports/`.

Generated files in `logs/`, `reports/`, and `archive/` are ignored by git by default.
