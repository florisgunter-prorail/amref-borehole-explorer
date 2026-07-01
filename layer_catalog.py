"""Declarative catalog of layers used by the Kenya borehole explorer.

Each :class:`LayerSpec` describes a single map overlay: where the data lives,
how to colour it, whether it should be visible by default, and which sidebar
group it belongs to. Keeping the catalog declarative lets ``app.py`` stay a
thin renderer and makes it easy to add or retire layers over time.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from constants import (
    ARIDITY_PALETTE,
    BEDROCK_PALETTE,
    ELEVATION_PALETTE,
    FLOWACC_PALETTE,
    GEOLOGY_PALETTE,
    LST_PALETTE,
    NDVI_PALETTE,
    RAINFALL_PALETTE,
    RETENTION_PALETTE,
    RIVER_PALETTE,
    SAND_PALETTE,
    SLOPE_PALETTE,
    SURFACE_WATER_PALETTE,
    TPI_PALETTE,
    TWI_PALETTE,
    WORLDCOVER_CLASSES,
)


LayerSource = str  # "boreholes" | "local_vector" | "local_raster" | "gee_image"


@dataclass
class LayerSpec:
    id: str
    name: str
    group: str
    source: LayerSource
    priority: int
    path: Optional[str] = None
    ee_factory: Optional[Callable[[], Any]] = None
    vis_params: dict = field(default_factory=dict)
    palette: list[str] = field(default_factory=list)
    legend_labels: list[str] = field(default_factory=list)
    categorical: bool = False
    opacity: float = 0.65
    show_by_default: bool = False
    description: str = ""


GROUP_ORDER = [
    "Boreholes",
    "Geology",
    "Groundwater class",
    "Hydrology",
    "Climate",
    "Vegetation",
    "Terrain",
    "Land cover",
    "Imagery",
]


def build_catalog(data_dir: str) -> list[LayerSpec]:
    layers_dir = os.path.join(data_dir, "layers")
    worldcover_palette = [color for _, _, color in WORLDCOVER_CLASSES]
    worldcover_labels = [label for _, label, _ in WORLDCOVER_CLASSES]

    catalog: list[LayerSpec] = [
        LayerSpec(
            id="boreholes_kenya",
            name="Borehole yield",
            group="Boreholes",
            source="boreholes",
            priority=10,
            path=os.path.join(data_dir, "boreholes.parquet"),
            show_by_default=True,
            description="Observed borehole yield (L/s) from the training dataset, filtered to Kenya.",
        ),
        LayerSpec(
            id="kenya_hydrogeology",
            name="Hydrogeology polygons",
            group="Geology",
            source="local_vector",
            priority=20,
            path=os.path.join(
                layers_dir, "set3_hydrogeology", "countries", "Kenya.geojson"
            ),
            palette=GEOLOGY_PALETTE,
            opacity=0.45,
            description="BGS Africa Groundwater Atlas hydrogeology polygons for Kenya.",
        ),
        LayerSpec(
            id="soil_sand",
            name="Sand content 0–10 cm (OpenLandMap)",
            group="Geology",
            source="gee_image",
            priority=21,
            ee_factory=_soil_sand,
            vis_params={"min": 0, "max": 80, "palette": SAND_PALETTE},
            palette=SAND_PALETTE,
            legend_labels=["0 % sand", "80 % sand"],
            opacity=0.5,
            description="OpenLandMap sand weight fraction at 10 cm depth. Higher sand = higher permeability.",
        ),
        LayerSpec(
            id="soil_great_groups",
            name="Soil great groups (OpenLandMap)",
            group="Geology",
            source="gee_image",
            priority=22,
            ee_factory=_soil_great_groups,
            vis_params={"min": 1, "max": 433, "palette": GEOLOGY_PALETTE},
            palette=GEOLOGY_PALETTE,
            categorical=True,
            opacity=0.45,
            description="OpenLandMap USDA soil great groups — categorical surrogate for surface lithology.",
        ),
        LayerSpec(
            id="deep_clay",
            name="Deep clay content 200 cm (OpenLandMap)",
            group="Geology",
            source="gee_image",
            priority=23,
            ee_factory=_deep_clay,
            vis_params={"min": 5, "max": 60, "palette": BEDROCK_PALETTE},
            palette=BEDROCK_PALETTE,
            legend_labels=["5 % clay (permeable)", "60 %+ (confining)"],
            opacity=0.55,
            description="OpenLandMap clay weight fraction at 200 cm depth. Deep confining layers hint at where perched or confined aquifers sit — a practical proxy for depth-to-bedrock, which is not directly available on our EE project.",
        ),
        LayerSpec(
            id="deep_water_retention",
            name="Deep soil-water retention 200 cm (OpenLandMap)",
            group="Geology",
            source="gee_image",
            priority=24,
            ee_factory=_deep_water_retention,
            vis_params={"min": 5, "max": 45, "palette": RETENTION_PALETTE},
            palette=RETENTION_PALETTE,
            legend_labels=["5 % vol (dry)", "45 %+ (wet, storage-rich)"],
            opacity=0.55,
            description="OpenLandMap water content at 33 kPa (field capacity) at 200 cm depth. Volumetric water fraction in the deep weathered zone — a practical proxy for aquifer matrix storage where GLHYMPS isn't available.",
        ),
        LayerSpec(
            id="surface_water_occurrence",
            name="Surface water occurrence (JRC)",
            group="Hydrology",
            source="gee_image",
            priority=80,
            ee_factory=_jrc_surface_water,
            vis_params={"min": 1, "max": 100, "palette": SURFACE_WATER_PALETTE},
            palette=SURFACE_WATER_PALETTE,
            legend_labels=["Seasonal (1 %)", "Permanent (100 %)"],
            opacity=0.75,
            description="JRC Global Surface Water occurrence 1984–2021 at 30 m. % of months where surface water was observed.",
        ),
        LayerSpec(
            id="hydrosheds_rivers",
            name="River network (HydroSHEDS)",
            group="Hydrology",
            source="gee_image",
            priority=81,
            ee_factory=_hydrosheds_rivers,
            vis_params={},
            palette=RIVER_PALETTE,
            legend_labels=["River network"],
            opacity=0.9,
            description="HydroSHEDS free-flowing rivers, filtered to Kenya.",
        ),
        LayerSpec(
            id="flow_accumulation",
            name="Flow accumulation (HydroSHEDS, log10)",
            group="Hydrology",
            source="gee_image",
            priority=82,
            ee_factory=_flow_accumulation,
            vis_params={"min": 0.5, "max": 4.0, "palette": FLOWACC_PALETTE},
            palette=FLOWACC_PALETTE,
            legend_labels=["Ridges", "Minor drains", "Major valleys / aquifer channels"],
            opacity=0.65,
            description="HydroSHEDS 15-arcsec flow accumulation, log10-scaled. Large values trace where runoff and shallow groundwater converge — prime target zones for alluvial aquifers, seeps, and perennial channels.",
        ),
        LayerSpec(
            id="sentinel2_rgb",
            name="Sentinel-2 true colour (2023–24 median)",
            group="Imagery",
            source="gee_image",
            priority=90,
            ee_factory=_sentinel2_rgb,
            vis_params={
                "min": 0,
                "max": 3000,
                "gamma": 1.2,
                "bands": ["B4", "B3", "B2"],
            },
            opacity=0.9,
            description="Sentinel-2 SR harmonized median composite (2023–2024), cloud-filtered to < 20 %.",
        ),
        LayerSpec(
            id="groundwater_productivity",
            name="Groundwater productivity",
            group="Groundwater class",
            source="local_raster",
            priority=30,
            path=os.path.join(
                layers_dir, "set2_bgs_grids", "groundwater_productivity_class.tif"
            ),
            palette=["#fef3c7", "#fcd34d", "#fb923c", "#dc2626", "#7f1d1d"],
            legend_labels=["Very low", "Low", "Moderate", "High", "Very high"],
            categorical=True,
            opacity=0.55,
            description="BGS productivity class (VL / L / M / H / VH).",
        ),
        LayerSpec(
            id="depth_to_water",
            name="Depth to water",
            group="Groundwater class",
            source="local_raster",
            priority=31,
            path=os.path.join(
                layers_dir, "set2_bgs_grids", "depth_to_water_class.tif"
            ),
            palette=["#1e3a8a", "#2563eb", "#0ea5e9", "#f59e0b", "#b45309", "#7c2d12"],
            legend_labels=["Very shallow", "Shallow", "Shallow–Mod", "Moderate", "Deep", "Very deep"],
            categorical=True,
            opacity=0.55,
            description="BGS depth-to-water class (VS / S / SM / MD / D / VD).",
        ),
        LayerSpec(
            id="groundwater_storage",
            name="Groundwater storage",
            group="Groundwater class",
            source="local_raster",
            priority=32,
            path=os.path.join(
                layers_dir, "set2_bgs_grids", "groundwater_storage_class.tif"
            ),
            palette=["#f1f5f9", "#bae6fd", "#38bdf8", "#0284c7", "#0c4a6e"],
            legend_labels=["Very low", "Low", "Moderate", "High", "Very high"],
            categorical=True,
            opacity=0.55,
            description="BGS groundwater storage class (VL / L / M / H / VH).",
        ),
        LayerSpec(
            id="copernicus_dem",
            name="Elevation (Copernicus DEM)",
            group="Terrain",
            source="gee_image",
            priority=60,
            ee_factory=_copernicus_dem,
            vis_params={"min": 0, "max": 3500, "palette": ELEVATION_PALETTE},
            palette=ELEVATION_PALETTE,
            legend_labels=["0 m", "3500 m"],
            opacity=0.6,
            description="Copernicus GLO-30 global elevation, clipped to Kenya.",
        ),
        LayerSpec(
            id="slope",
            name="Slope (deg)",
            group="Terrain",
            source="gee_image",
            priority=62,
            ee_factory=_slope,
            vis_params={"min": 0, "max": 20, "palette": SLOPE_PALETTE},
            palette=SLOPE_PALETTE,
            legend_labels=["0°", "20°+"],
            opacity=0.55,
            description="Copernicus DEM slope. Low-slope areas favour recharge and drilling access; Rift escarpments read at 10–30°.",
        ),
        LayerSpec(
            id="twi",
            name="Topographic Wetness Index",
            group="Terrain",
            source="gee_image",
            priority=63,
            ee_factory=_twi,
            vis_params={"min": 2, "max": 18, "palette": TWI_PALETTE},
            palette=TWI_PALETTE,
            legend_labels=["Dry ridges", "Wet valleys"],
            opacity=0.55,
            description="ln(flow_accumulation / tan(slope)) — high values mark likely groundwater accumulation zones.",
        ),
        LayerSpec(
            id="tpi",
            name="Topographic Position Index",
            group="Terrain",
            source="gee_image",
            priority=64,
            ee_factory=_tpi,
            vis_params={"min": -30, "max": 30, "palette": TPI_PALETTE},
            palette=TPI_PALETTE,
            legend_labels=["Valleys (−30 m)", "Flat", "Ridges (+30 m)"],
            opacity=0.5,
            description="DEM minus a 5-pixel focal mean (150 m window). Negative = valleys / likely groundwater accumulation; positive = ridges.",
        ),
        LayerSpec(
            id="chirps_rainfall",
            name="Mean annual rainfall (CHIRPS)",
            group="Climate",
            source="gee_image",
            priority=40,
            ee_factory=_chirps_annual_mean,
            vis_params={"min": 100, "max": 2200, "palette": RAINFALL_PALETTE},
            palette=RAINFALL_PALETTE,
            legend_labels=["100 mm/yr", "2200 mm/yr"],
            opacity=0.55,
            description="CHIRPS pentad rainfall summed per year, averaged over 2010–2024.",
        ),
        LayerSpec(
            id="aridity_index",
            name="Aridity index (P/PET)",
            group="Climate",
            source="gee_image",
            priority=41,
            ee_factory=_aridity_index,
            vis_params={"min": 0.05, "max": 1.5, "palette": ARIDITY_PALETTE},
            palette=ARIDITY_PALETTE,
            legend_labels=["Hyper-arid", "Humid"],
            opacity=0.55,
            description="Mean annual CHIRPS rainfall divided by ERA5-LAND potential evapotranspiration (2015–2023).",
        ),
        LayerSpec(
            id="modis_lst",
            name="Mean land surface temperature (MODIS)",
            group="Climate",
            source="gee_image",
            priority=42,
            ee_factory=_modis_lst,
            vis_params={"min": 15, "max": 45, "palette": LST_PALETTE},
            palette=LST_PALETTE,
            legend_labels=["15 °C", "45 °C"],
            opacity=0.5,
            description="MODIS MOD11A2 daytime LST averaged 2018–2024. Persistently cool spots hint at shallow moisture.",
        ),
        LayerSpec(
            id="modis_ndvi",
            name="Mean NDVI (MODIS)",
            group="Vegetation",
            source="gee_image",
            priority=50,
            ee_factory=_modis_ndvi_mean,
            vis_params={"min": 0.1, "max": 0.8, "palette": NDVI_PALETTE},
            palette=NDVI_PALETTE,
            legend_labels=["Sparse", "Dense"],
            opacity=0.5,
            description="Long-term mean MODIS NDVI (2018–2024).",
        ),
        LayerSpec(
            id="worldcover",
            name="Land cover (ESA WorldCover)",
            group="Land cover",
            source="gee_image",
            priority=70,
            ee_factory=_worldcover,
            vis_params={
                "min": 10,
                "max": 100,
                "palette": worldcover_palette,
            },
            palette=worldcover_palette,
            legend_labels=worldcover_labels,
            categorical=True,
            opacity=0.5,
            description="ESA WorldCover 10 m global land cover (2021).",
        ),
    ]

    return sorted(catalog, key=lambda spec: (GROUP_ORDER.index(spec.group), spec.priority))


def group_catalog(catalog: list[LayerSpec]) -> dict[str, list[LayerSpec]]:
    grouped: dict[str, list[LayerSpec]] = {}
    for spec in catalog:
        grouped.setdefault(spec.group, []).append(spec)
    return {group: grouped[group] for group in GROUP_ORDER if group in grouped}


# ── GEE factory functions ─────────────────────────────────────────────────────
#
# These are evaluated lazily so the module is safe to import before
# ``ee.Initialize`` has run. Each factory returns an ``ee.Image`` clipped to a
# broad Africa-scale bounding box so layers stay visible when the user pans
# beyond Kenya (GEE still serves only the tiles actually requested).


def _ee():
    import ee

    return ee


def _region_geometry():
    # West=-20, South=-40, East=60, North=40 — covers all of Africa plus the
    # Arabian Peninsula and Madagascar. Kept as a single rectangle so tile
    # boundaries stay simple; GEE's tile server handles viewport culling.
    return _ee().Geometry.Rectangle([-20.0, -40.0, 60.0, 40.0])


def _copernicus_dem():
    ee = _ee()
    return (
        ee.ImageCollection("COPERNICUS/DEM/GLO30")
        .select("DEM")
        .mosaic()
        .clip(_region_geometry())
    )


def _chirps_annual_mean():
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
    return annual.mean().rename("precip_mm_yr").clip(_region_geometry())


def _modis_ndvi_mean():
    ee = _ee()
    return (
        ee.ImageCollection("MODIS/061/MOD13Q1")
        .filterDate("2018-01-01", "2024-12-31")
        .select("NDVI")
        .mean()
        .multiply(0.0001)
        .rename("ndvi")
        .clip(_region_geometry())
    )


def _worldcover():
    ee = _ee()
    return (
        ee.ImageCollection("ESA/WorldCover/v200")
        .first()
        .clip(_region_geometry())
    )


def _dem_base():
    ee = _ee()
    # ImageCollection.mosaic() drops the native 30 m projection and defaults to
    # unscaled EPSG:4326 (~1 deg per pixel). Restoring the Copernicus grid is
    # required for ee.Terrain.slope / focal_mean / focal_gradient to produce
    # meaningful values; without this, slope comes out near zero everywhere.
    col = ee.ImageCollection("COPERNICUS/DEM/GLO30").select("DEM")
    return col.mosaic().setDefaultProjection(col.first().projection())


def _slope():
    ee = _ee()
    return ee.Terrain.slope(_dem_base()).rename("slope_deg").clip(_region_geometry())


def _tpi():
    dem = _dem_base()
    mean = dem.focal_mean(radius=5, kernelType="square", units="pixels")
    return dem.subtract(mean).rename("tpi").clip(_region_geometry())


def _twi():
    ee = _ee()
    slope_deg = ee.Terrain.slope(_dem_base())
    slope_rad = slope_deg.multiply(ee.Number(3.141592653589793).divide(180))
    # HydroSHEDS 15-arcsec flow accumulation (cells). Add 1 to avoid log(0).
    flow_acc = ee.Image("WWF/HydroSHEDS/15ACC").select("b1").add(1)
    tan_slope = slope_rad.tan().add(0.001)
    twi = flow_acc.log().subtract(tan_slope.log())
    return twi.rename("twi").clip(_region_geometry())


def _aridity_index():
    ee = _ee()
    start, end = "2015-01-01", "2023-12-31"
    years = 9.0

    chirps_mean = (
        ee.ImageCollection("UCSB-CHG/CHIRPS/PENTAD")
        .filterDate(start, end)
        .sum()
        .divide(years)
    )

    # ERA5-LAND monthly potential_evaporation_sum is cumulative metres (negative = loss).
    pet_mean_mm = (
        ee.ImageCollection("ECMWF/ERA5_LAND/MONTHLY_AGGR")
        .filterDate(start, end)
        .select("potential_evaporation_sum")
        .sum()
        .abs()
        .multiply(1000.0 / years)
    )

    aridity = chirps_mean.divide(pet_mean_mm.add(1))
    return aridity.rename("aridity_index").clip(_region_geometry())


def _modis_lst():
    ee = _ee()
    return (
        ee.ImageCollection("MODIS/061/MOD11A2")
        .filterDate("2018-01-01", "2024-12-31")
        .select("LST_Day_1km")
        .mean()
        .multiply(0.02)
        .subtract(273.15)
        .rename("lst_c")
        .clip(_region_geometry())
    )


def _soil_sand():
    ee = _ee()
    # OpenLandMap sand weight fraction; bands b0, b10, b30, b60, b100, b200 (cm depth).
    return (
        ee.Image("OpenLandMap/SOL/SOL_SAND-WFRACTION_USDA-3A1A1A_M/v02")
        .select("b10")
        .rename("sand_pct_10cm")
        .clip(_region_geometry())
    )


def _soil_great_groups():
    ee = _ee()
    return (
        ee.Image("OpenLandMap/SOL/SOL_GRTGROUP_USDA-SOILTAX_C/v01")
        .select("grtgroup")
        .rename("soil_great_group")
        .clip(_region_geometry())
    )


def _deep_clay():
    ee = _ee()
    # OpenLandMap clay weight fraction, band b200 is the 200 cm horizon.
    return (
        ee.Image("OpenLandMap/SOL/SOL_CLAY-WFRACTION_USDA-3A1A1A_M/v02")
        .select("b200")
        .rename("clay_pct_200cm")
        .clip(_region_geometry())
    )


def _jrc_surface_water():
    ee = _ee()
    image = (
        ee.Image("JRC/GSW1_4/GlobalSurfaceWater")
        .select("occurrence")
        .clip(_region_geometry())
    )
    # Mask out dry land so water stands out rather than painting the whole map.
    return image.updateMask(image.gt(0))


def _hydrosheds_rivers():
    ee = _ee()
    rivers = (
        ee.FeatureCollection("WWF/HydroSHEDS/v1/FreeFlowingRivers")
        .filterBounds(_region_geometry())
    )
    return rivers.style(color="#2563eb", width=1)


def _sentinel2_rgb():
    ee = _ee()
    return (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterDate("2023-01-01", "2024-12-31")
        .filterBounds(_region_geometry())
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20))
        .median()
        .clip(_region_geometry())
    )


def _grace_trend():
    ee = _ee()
    # NASA/GRACE/MASS_GRIDS_V04/LAND covers 2002-04 to 2017-05. The catalog
    # description says lwe_thickness is in "centimetres", but empirically the
    # stored values are ~100× smaller than the deprecated V3 product (which is
    # definitively in cm). A single image peaks at ~0.23 over Kenya vs. ~23 in
    # V3, so V04 values are effectively in metres. Multiply by 1000 to get mm.
    collection = ee.ImageCollection("NASA/GRACE/MASS_GRIDS_V04/LAND").select(
        "lwe_thickness_csr"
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
    trend_mm_yr = fit.select("scale").multiply(1000.0).rename("grace_trend_mm_yr")
    return trend_mm_yr.clip(_region_geometry())


def _deep_water_retention():
    ee = _ee()
    # OpenLandMap volumetric water content at 33 kPa (field capacity), b200 = 200 cm.
    # Aquifer-matrix storage proxy for the deep weathered / saprolite zone,
    # replacing GLHYMPS which is not accessible on this EE project.
    return (
        ee.Image("OpenLandMap/SOL/SOL_WATERCONTENT-33KPA_USDA-4B1C_M/v01")
        .select("b200")
        .rename("water_retention_200cm")
        .clip(_region_geometry())
    )


def _flow_accumulation():
    ee = _ee()
    # HydroSHEDS 15-arcsec flow accumulation (~500 m at the equator). Raw values
    # span many orders of magnitude (1 cell up to millions), so log10 is needed
    # to make the layer legible. Mask out the flat 0/1 background so only real
    # drainage lines remain coloured.
    acc = ee.Image("WWF/HydroSHEDS/15ACC").select("b1")
    log_acc = acc.add(1).log10().rename("log_flow_acc")
    return log_acc.updateMask(log_acc.gt(0.3)).clip(_region_geometry())
