"""Feature extraction at arbitrary (lat, lon) points.

This module is the single source of truth for the feature vector consumed by
the yield classifier. It is deliberately decoupled from ``layer_catalog.py``
so the ML feature set can evolve independently of the map layer set (we skip
non-scalar layers like Sentinel-2 RGB and add derived features such as the
distance to the nearest HydroSHEDS river that are not map-friendly).

The pipeline has three backends:

1. **GEE images** (scalar or categorical) are stacked into a single multi-band
   ``ee.Image`` and sampled with ``image.reduceRegions`` in a single round
   trip. Batches of 500 points keep us safely under EE's memory ceiling.
2. **Local rasters** are sampled with ``rasterio.sample``.
3. **Local vectors** contribute attributes through a ``geopandas.sjoin``.

Results are cached as parquet files keyed by the sorted point coordinates plus
a feature-version string, so both the training script and the Streamlit app's
map-click predictor share the same cache.
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from typing import Any, Callable, Literal, Optional

import numpy as np
import pandas as pd


# ── Feature registry ─────────────────────────────────────────────────────────

FeatureKind = Literal[
    "gee_scalar",
    "gee_categorical",
    "local_raster",
    "local_vector_attr",
    "derived",
]


@dataclass
class FeatureSpec:
    name: str
    kind: FeatureKind
    description: str = ""
    version: str = "v1"
    categorical: bool = False

    # GEE: factory returns an un-clipped ``ee.Image`` with a single band whose
    # band name will be set to ``self.name`` before stacking.
    image_factory: Optional[Callable[[], Any]] = None

    # Local raster: path resolved at extraction time.
    raster_path: Optional[str] = None

    # Local vector attribute: path + attribute column + mapping dict to encode
    # the string value as a stable integer code.
    vector_path: Optional[str] = None
    attribute: Optional[str] = None


# ── GEE factories (un-clipped variants of the map catalog) ───────────────────
#
# The map layer_catalog clips every image to the Kenya bounding box so tile
# sizes stay small. Feature extraction uses un-clipped versions so predictions
# work anywhere a user clicks, including just across the Kenyan border. The
# factories are lightweight wrappers; keeping them here (rather than mutating
# ``layer_catalog.py``) avoids coupling the UI to the ML pipeline.


def _ee():
    import ee
    return ee


def _dem_base():
    ee = _ee()
    col = ee.ImageCollection("COPERNICUS/DEM/GLO30").select("DEM")
    return col.mosaic().setDefaultProjection(col.first().projection())


def _feat_elevation():
    return _dem_base().rename("elevation_m")


def _feat_slope():
    ee = _ee()
    return ee.Terrain.slope(_dem_base()).rename("slope_deg")


def _feat_tpi():
    dem = _dem_base()
    mean = dem.focal_mean(radius=5, kernelType="square", units="pixels")
    return dem.subtract(mean).rename("tpi_m")


def _feat_twi():
    ee = _ee()
    slope_deg = ee.Terrain.slope(_dem_base())
    slope_rad = slope_deg.multiply(ee.Number(3.141592653589793).divide(180))
    flow_acc = ee.Image("WWF/HydroSHEDS/15ACC").select("b1").add(1)
    tan_slope = slope_rad.tan().add(0.001)
    return flow_acc.log().subtract(tan_slope.log()).rename("twi")


def _feat_flow_acc_log10():
    ee = _ee()
    acc = ee.Image("WWF/HydroSHEDS/15ACC").select("b1")
    return acc.add(1).log10().rename("flow_acc_log10")


def _feat_sand_0_10cm():
    ee = _ee()
    return (
        ee.Image("OpenLandMap/SOL/SOL_SAND-WFRACTION_USDA-3A1A1A_M/v02")
        .select("b10")
        .rename("sand_pct_0_10cm")
    )


def _feat_clay_200cm():
    ee = _ee()
    return (
        ee.Image("OpenLandMap/SOL/SOL_CLAY-WFRACTION_USDA-3A1A1A_M/v02")
        .select("b200")
        .rename("clay_pct_200cm")
    )


def _feat_water_retention_200cm():
    ee = _ee()
    return (
        ee.Image("OpenLandMap/SOL/SOL_WATERCONTENT-33KPA_USDA-4B1C_M/v01")
        .select("b200")
        .rename("water_retention_200cm")
    )


def _feat_soil_group_code():
    ee = _ee()
    return (
        ee.Image("OpenLandMap/SOL/SOL_GRTGROUP_USDA-SOILTAX_C/v01")
        .select("grtgroup")
        .rename("soil_group_code")
    )


def _feat_chirps_annual_mm():
    ee = _ee()
    collection = (
        ee.ImageCollection("UCSB-CHG/CHIRPS/PENTAD")
        .filterDate("2010-01-01", "2024-12-31")
    )

    def yearly_sum(year):
        year = ee.Number(year)
        return (
            collection
            .filter(ee.Filter.calendarRange(year, year, "year"))
            .sum()
            .set("year", year)
        )

    years = ee.List.sequence(2010, 2024)
    annual = ee.ImageCollection.fromImages(years.map(yearly_sum))
    return annual.mean().rename("chirps_annual_mm")


def _feat_aridity_index():
    ee = _ee()
    start, end = "2015-01-01", "2023-12-31"
    years = 9.0
    chirps_mean = (
        ee.ImageCollection("UCSB-CHG/CHIRPS/PENTAD")
        .filterDate(start, end)
        .sum()
        .divide(years)
    )
    pet_mean_mm = (
        ee.ImageCollection("ECMWF/ERA5_LAND/MONTHLY_AGGR")
        .filterDate(start, end)
        .select("potential_evaporation_sum")
        .sum()
        .abs()
        .multiply(1000.0 / years)
    )
    return chirps_mean.divide(pet_mean_mm.add(1)).rename("aridity_index")


def _feat_modis_lst_mean_c():
    ee = _ee()
    return (
        ee.ImageCollection("MODIS/061/MOD11A2")
        .filterDate("2018-01-01", "2024-12-31")
        .select("LST_Day_1km")
        .mean()
        .multiply(0.02)
        .subtract(273.15)
        .rename("modis_lst_mean_c")
    )


def _feat_modis_ndvi_mean():
    ee = _ee()
    return (
        ee.ImageCollection("MODIS/061/MOD13Q1")
        .filterDate("2018-01-01", "2024-12-31")
        .select("NDVI")
        .mean()
        .multiply(0.0001)
        .rename("modis_ndvi_mean")
    )


def _feat_surface_water_occurrence_pct():
    ee = _ee()
    # Keep the full raster (including 0) so samples outside water return 0
    # rather than null. This is the opposite of the map factory, which masks
    # out the 0 background for visual clarity.
    return (
        ee.Image("JRC/GSW1_4/GlobalSurfaceWater")
        .select("occurrence")
        .unmask(0)
        .rename("surface_water_occurrence_pct")
    )


def _feat_grace_trend_mm_yr():
    ee = _ee()
    collection = (
        ee.ImageCollection("NASA/GRACE/MASS_GRIDS_V04/LAND")
        .select("lwe_thickness_csr")
    )

    def add_year_band(image):
        years_since = ee.Image.constant(
            image.date().difference("2002-01-01", "year")
        ).toFloat().rename("t")
        return years_since.addBands(image.rename("lwe"))

    fit = (
        collection.map(add_year_band)
        .select(["t", "lwe"])
        .reduce(ee.Reducer.linearFit())
    )
    return fit.select("scale").multiply(1000.0).rename("grace_trend_mm_yr")


def _feat_worldcover_class():
    ee = _ee()
    return (
        ee.ImageCollection("ESA/WorldCover/v200")
        .first()
        .rename("worldcover_class")
    )


def _feat_distance_to_river_m():
    ee = _ee()
    rivers = ee.FeatureCollection("WWF/HydroSHEDS/v1/FreeFlowingRivers")
    # ``distance`` returns metres to the nearest feature, capped at ``maxError``.
    # 100 km is more than enough for Kenya (nothing is > ~80 km from a river).
    return rivers.distance(100000).rename("distance_to_river_m").unmask(100000)


# ── Feature registry ─────────────────────────────────────────────────────────


def _bgs_raster(data_dir: str, stem: str) -> str:
    return os.path.join(data_dir, "layers", "set2_bgs_grids", f"{stem}.tif")


def _kenya_hydrogeology_path(data_dir: str) -> str:
    return os.path.join(
        data_dir, "layers", "set3_hydrogeology", "countries", "Kenya.geojson"
    )


def build_feature_registry(data_dir: str) -> list[FeatureSpec]:
    return [
        FeatureSpec("elevation_m", "gee_scalar", "Copernicus GLO-30 elevation (m).",
                    image_factory=_feat_elevation),
        FeatureSpec("slope_deg", "gee_scalar", "Terrain slope (degrees).",
                    image_factory=_feat_slope),
        FeatureSpec("tpi_m", "gee_scalar",
                    "Topographic position index: DEM minus 5-pixel focal mean (m).",
                    image_factory=_feat_tpi),
        FeatureSpec("twi", "gee_scalar",
                    "Topographic wetness index: ln(flow_acc / tan(slope)).",
                    image_factory=_feat_twi),
        FeatureSpec("flow_acc_log10", "gee_scalar",
                    "log10(HydroSHEDS flow accumulation + 1) (unitless).",
                    image_factory=_feat_flow_acc_log10),

        FeatureSpec("sand_pct_0_10cm", "gee_scalar",
                    "OpenLandMap sand weight fraction at 10 cm (%).",
                    image_factory=_feat_sand_0_10cm),
        FeatureSpec("clay_pct_200cm", "gee_scalar",
                    "OpenLandMap clay weight fraction at 200 cm (%).",
                    image_factory=_feat_clay_200cm),
        FeatureSpec("water_retention_200cm", "gee_scalar",
                    "OpenLandMap volumetric water at 33 kPa, 200 cm (%).",
                    image_factory=_feat_water_retention_200cm),
        FeatureSpec("soil_group_code", "gee_categorical",
                    "OpenLandMap USDA soil great group code.",
                    categorical=True,
                    image_factory=_feat_soil_group_code),

        FeatureSpec("chirps_annual_mm", "gee_scalar",
                    "CHIRPS mean annual rainfall 2010-2024 (mm/yr).",
                    image_factory=_feat_chirps_annual_mm),
        FeatureSpec("aridity_index", "gee_scalar",
                    "CHIRPS / ERA5-LAND PET ratio (unitless).",
                    image_factory=_feat_aridity_index),
        FeatureSpec("modis_lst_mean_c", "gee_scalar",
                    "MODIS mean daytime land surface temperature (°C).",
                    image_factory=_feat_modis_lst_mean_c),
        FeatureSpec("modis_ndvi_mean", "gee_scalar",
                    "MODIS mean NDVI 2018-2024.",
                    image_factory=_feat_modis_ndvi_mean),

        FeatureSpec("surface_water_occurrence_pct", "gee_scalar",
                    "JRC Global Surface Water occurrence (% months).",
                    image_factory=_feat_surface_water_occurrence_pct),
        FeatureSpec("grace_trend_mm_yr", "gee_scalar",
                    "GRACE equivalent water thickness trend 2002-2017 (mm/yr).",
                    image_factory=_feat_grace_trend_mm_yr),
        FeatureSpec("distance_to_river_m", "derived",
                    "Distance to nearest HydroSHEDS free-flowing river (m).",
                    image_factory=_feat_distance_to_river_m),

        FeatureSpec("worldcover_class", "gee_categorical",
                    "ESA WorldCover 2021 class code.",
                    categorical=True,
                    image_factory=_feat_worldcover_class),

        FeatureSpec("bgs_productivity_class", "local_raster",
                    "BGS aquifer productivity class (1-5, ordinal).",
                    categorical=True,
                    raster_path=_bgs_raster(data_dir, "groundwater_productivity_class")),
        FeatureSpec("bgs_depth_to_water_class", "local_raster",
                    "BGS depth-to-water class (1-6, ordinal).",
                    categorical=True,
                    raster_path=_bgs_raster(data_dir, "depth_to_water_class")),
        FeatureSpec("bgs_storage_class", "local_raster",
                    "BGS groundwater storage class (1-5, ordinal).",
                    categorical=True,
                    raster_path=_bgs_raster(data_dir, "groundwater_storage_class")),

        FeatureSpec("hydrogeology_rock_type", "local_vector_attr",
                    "BGS Africa Groundwater Atlas rock-type code (categorical).",
                    categorical=True,
                    vector_path=_kenya_hydrogeology_path(data_dir),
                    attribute="KenHGComb"),
        FeatureSpec("hydrogeology_age", "local_vector_attr",
                    "BGS Africa Groundwater Atlas geology age code (categorical).",
                    categorical=True,
                    vector_path=_kenya_hydrogeology_path(data_dir),
                    attribute="KenGLG"),
    ]


FEATURE_NAMES_ORDER_VERSION = "v1"  # bump whenever the registry changes


# ── Cache helpers ────────────────────────────────────────────────────────────


def _points_hash(points: pd.DataFrame, feature_names: list[str]) -> str:
    """Stable hash of (sorted lat/lon pairs) + feature names + version."""
    rows = (
        points[["latitude", "longitude"]]
        .round(6)
        .sort_values(["latitude", "longitude"])
        .to_numpy()
        .tobytes()
    )
    h = hashlib.sha1()
    h.update(rows)
    h.update(FEATURE_NAMES_ORDER_VERSION.encode("utf-8"))
    for name in sorted(feature_names):
        h.update(name.encode("utf-8"))
    return h.hexdigest()[:16]


def _cache_path(cache_dir: str, key: str) -> str:
    return os.path.join(cache_dir, f"{key}.parquet")


# ── Extraction backends ──────────────────────────────────────────────────────


def _sample_gee_images(
    points: pd.DataFrame, specs: list[FeatureSpec], batch_size: int = 500
) -> pd.DataFrame:
    """Sample every GEE-backed feature at every point in one stacked image.

    The strategy is a single ``reduceRegions`` call per batch of points: we
    stack every requested image into a multi-band composite, then ask EE for
    the first-pixel value under each point. This keeps GEE round-trips at
    O(batches) rather than O(batches × features).
    """
    import ee  # noqa: F401

    if not specs:
        return pd.DataFrame(index=points.index)

    stacked = None
    for spec in specs:
        if spec.image_factory is None:
            continue
        img = spec.image_factory()
        # ``reduceRegions`` returns one property per band name, so we rely on
        # every factory renaming its band to the feature name.
        stacked = img if stacked is None else stacked.addBands(img)

    if stacked is None:
        return pd.DataFrame(index=points.index)

    out = pd.DataFrame(
        index=points.index,
        columns=[s.name for s in specs if s.image_factory is not None],
        dtype=object,
    )

    total = len(points)
    for start in range(0, total, batch_size):
        end = min(start + batch_size, total)
        batch = points.iloc[start:end]
        fc = _points_to_featurecollection(batch)
        sampled = _reduce_regions_with_fallback(stacked, fc)
        _paste_sampled(out, sampled, batch.index, [s.name for s in specs if s.image_factory is not None])

    return out


def _points_to_featurecollection(points: pd.DataFrame):
    import ee

    features = []
    for row_idx, (lat, lon) in zip(
        points.index, zip(points["latitude"].astype(float), points["longitude"].astype(float))
    ):
        features.append(
            ee.Feature(ee.Geometry.Point([lon, lat]), {"row_id": int(row_idx)})
        )
    return ee.FeatureCollection(features)


def _reduce_regions_with_fallback(image, fc):
    """Call ``reduceRegions`` with defensive fallbacks on memory pressure."""
    import ee

    for scale, tile_scale in ((30, 4), (100, 8), (250, 16)):
        try:
            sampled = image.reduceRegions(
                collection=fc,
                reducer=ee.Reducer.first(),
                scale=scale,
                tileScale=tile_scale,
            )
            return sampled.getInfo()
        except ee.EEException as exc:
            msg = str(exc).lower()
            if "memory" in msg or "limit" in msg or "deadline" in msg:
                continue
            raise
    # Last-ditch: return empty so caller fills with NaN.
    return {"features": []}


def _paste_sampled(out: pd.DataFrame, sampled: dict, row_index, columns: list[str]):
    for feat in sampled.get("features", []):
        props = feat.get("properties") or {}
        row_id = props.get("row_id")
        if row_id is None:
            continue
        for col in columns:
            value = props.get(col)
            if value is None:
                continue
            out.at[row_id, col] = value


def _sample_local_raster(points: pd.DataFrame, spec: FeatureSpec) -> pd.Series:
    import rasterio

    path = spec.raster_path
    values = pd.Series(np.nan, index=points.index, dtype="float64", name=spec.name)
    if path is None or not os.path.isfile(path):
        return values

    with rasterio.open(path) as src:
        coords = list(zip(points["longitude"].astype(float), points["latitude"].astype(float)))
        # ``sample`` returns ndarray per coordinate; we want the first band.
        samples = list(src.sample(coords, indexes=1))
        nodata = src.nodata
        for idx, (row_idx, arr) in enumerate(zip(points.index, samples)):
            v = float(arr[0])
            if nodata is not None and v == nodata:
                continue
            if np.isnan(v):
                continue
            values.iloc[idx] = v
    return values


def _sample_vector_attribute(points: pd.DataFrame, spec: FeatureSpec) -> pd.Series:
    import geopandas as gpd
    from shapely.geometry import Point

    values = pd.Series(pd.NA, index=points.index, dtype="object", name=spec.name)
    path = spec.vector_path
    if not path or not os.path.isfile(path) or not spec.attribute:
        return values

    polys = gpd.read_file(path)
    if spec.attribute not in polys.columns:
        return values

    pts_gdf = gpd.GeoDataFrame(
        {"__row_id__": points.index.to_numpy()},
        geometry=[Point(float(lon), float(lat))
                  for lat, lon in zip(points["latitude"], points["longitude"])],
        crs=polys.crs or "EPSG:4326",
    )
    joined = gpd.sjoin(pts_gdf, polys[[spec.attribute, "geometry"]], how="left", predicate="within")
    # A point may intersect multiple polygons on shared edges; keep the first.
    joined = joined.drop_duplicates(subset="__row_id__", keep="first")
    mapping = dict(zip(joined["__row_id__"], joined[spec.attribute]))
    for row_idx in points.index:
        v = mapping.get(row_idx)
        if v is None or (isinstance(v, float) and np.isnan(v)):
            continue
        values.loc[row_idx] = v
    return values


# ── Public API ───────────────────────────────────────────────────────────────


def extract_features(
    points: pd.DataFrame,
    data_dir: str,
    cache_dir: Optional[str] = ".feature_cache",
    specs: Optional[list[FeatureSpec]] = None,
    verbose: bool = False,
) -> pd.DataFrame:
    """Extract the full feature vector for each point.

    Parameters
    ----------
    points
        DataFrame with at least ``latitude`` and ``longitude`` columns.
    data_dir
        Root ``data/`` directory (needed to resolve local rasters + vectors).
    cache_dir
        Directory for the parquet cache. Set to ``None`` to disable caching.
    specs
        Optional subset of the registry (defaults to everything).
    verbose
        Print progress to stdout.
    """
    if specs is None:
        specs = build_feature_registry(data_dir)

    feature_names = [s.name for s in specs]
    points = points.copy()
    points = points.reset_index(drop=True)

    # Cache hit → short-circuit
    cache_key = _points_hash(points, feature_names)
    cache_file = None
    if cache_dir:
        os.makedirs(cache_dir, exist_ok=True)
        cache_file = _cache_path(cache_dir, cache_key)
        if os.path.isfile(cache_file):
            try:
                cached = pd.read_parquet(cache_file)
                if set(feature_names).issubset(cached.columns):
                    if verbose:
                        print(f"[features] cache hit {cache_file}")
                    return cached[feature_names].copy()
            except Exception:
                pass

    gee_specs = [s for s in specs if s.kind in ("gee_scalar", "gee_categorical", "derived")]
    raster_specs = [s for s in specs if s.kind == "local_raster"]
    vector_specs = [s for s in specs if s.kind == "local_vector_attr"]

    result = pd.DataFrame(index=points.index)

    if gee_specs:
        if verbose:
            print(f"[features] sampling {len(gee_specs)} GEE layers at {len(points)} points")
        gee_df = _sample_gee_images(points, gee_specs)
        for col in gee_df.columns:
            result[col] = pd.to_numeric(gee_df[col], errors="coerce")

    for spec in raster_specs:
        if verbose:
            print(f"[features] sampling local raster {spec.name}")
        result[spec.name] = _sample_local_raster(points, spec)

    for spec in vector_specs:
        if verbose:
            print(f"[features] sjoin local vector {spec.name}")
        result[spec.name] = _sample_vector_attribute(points, spec)

    # Ensure every requested column exists, even if the backend failed.
    for spec in specs:
        if spec.name not in result.columns:
            result[spec.name] = np.nan

    result = result[feature_names]

    if cache_file:
        try:
            to_cache = result.copy()
            # Parquet needs uniform dtypes; cast nullable object columns to string.
            for col in to_cache.columns:
                if to_cache[col].dtype == object:
                    to_cache[col] = to_cache[col].astype("string")
            to_cache.to_parquet(cache_file)
            if verbose:
                print(f"[features] wrote cache {cache_file}")
        except Exception as exc:
            if verbose:
                print(f"[features] cache write failed: {exc}")

    return result
