# Model And Prediction

The Streamlit app includes an optional yield-class prediction panel. It is useful for exploration, not for final engineering decisions.

## What The Model Predicts

The default classifier predicts WASH-style yield classes from a clicked map point:

- `low`: under 1 L/s.
- `medium`: 1 to 5 L/s.
- `high`: 5 L/s or higher.

The prediction combines sampled environmental and hydrogeological features with optional nearest-neighbour yield context from known boreholes.

## Runtime Artifact

The app looks for the model bundle at:

```text
models/yield_classifier.joblib
```

If the file is missing or cannot be loaded, the app still runs and the prediction panel reports that the model is unavailable.

`models/` is ignored by git by default because model artifacts are generated outputs. Share a validated model bundle separately or store it with Git LFS only after confirming it should be part of the partner release.

## Prediction Requirements

Live prediction needs:

- A valid `models/yield_classifier.joblib` bundle.
- `data/boreholes.parquet` for training context and KNN features.
- Local BGS rasters and hydrogeology layers under `data/layers/`.
- Google Earth Engine credentials, because several features are sampled from GEE layers.

## Retraining

The training script fits a tuned LightGBM classifier and compares it against a logistic-regression baseline in the report. Only the LightGBM model is saved to `models/yield_classifier.joblib`.

Run from the repository root after installing the training extras and configuring Earth Engine:

```powershell
python -m pip install -e ".[train]"
python dev/scripts/train_yield_classifier.py --trials 60
```

Useful alternatives:

```powershell
python dev/scripts/train_yield_classifier.py --label-scheme tertile_3 --select-by holdout_acc --trials 40
python dev/scripts/train_yield_classifier.py --label-scheme binary_5 --select-by cv_f1 --trials 40
python dev/scripts/train_yield_classifier.py --limit 200 --trials 5
```

Training writes the runtime model to `models/yield_classifier.joblib`, evaluation output to `dev/reports/`, and Optuna cache files to `models/lgbm_best_params__*.json`.

## Evaluation Notes

The training script reports both spatial block cross-validation and a stratified hold-out. Spatial CV is the more conservative headline metric because borehole yield is spatially autocorrelated.

The model output should support site-screening discussions only. Final borehole siting still requires hydrogeological review, field context, permitting, and professional judgement.
