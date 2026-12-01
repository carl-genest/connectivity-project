#!/usr/bin/env python3
"""
Preprocess Données Québec layers into aligned 30 m EPSG:32188 rasters for Circuitscape.jl.

Pipeline steps:
1. Build an exact 30.0 m x 30.0 m grid (EPSG:32188) from data/raw/study_area.gpkg.
2. Clip and reproject Utilisation du territoire 2020 (10 m EPSG:32198 -> 30 m EPSG:32188, nearest).
3. Map detailed MELCCFP land-cover codes -> CODE_RCL_A -> ecological resistance costs (1..1000).
4. Query AQréseau roads via GeoPackage SQL and burn by road class in ascending cost order
   using all_touched=True (preventing diagonal current leaks under 8-neighbor connectivity).
5. Query Registre des aires protégées via GeoPackage SQL, dissolve overlapping/touching
   protected designations into contiguous conservation cores (>= 50 ha), and rasterize focal nodes.
6. Run strict pre-flight validation and export aligned .tif (QGIS) and .asc (Circuitscape.jl).
"""

from __future__ import annotations

import argparse
from pathlib import Path
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject
from rasterio.windows import from_bounds

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw"
PROC_DIR = REPO_ROOT / "data" / "processed"
CONFIG_DIR = REPO_ROOT / "config"

TARGET_CRS = "EPSG:32188"
PIXEL_SIZE = 30.0
NODATA_VAL = -9999.0
MIN_CORE_HA = 50.0

LANDCOVER_TIF = (
    RAW_DIR
    / "utilisation_territoire_2020"
    / "utilisation_territoire_2020"
    / "utilisation_territoire_2020.tif"
)
LANDCOVER_CSV = (
    RAW_DIR
    / "utilisation_territoire_2020"
    / "utilisation_territoire_2020"
    / "utilisation_territoire_2020.csv"
)
PROTECTED_GPKG = (
    RAW_DIR / "aires_protegees" / "registre_aires_prot_GPKG" / "registre_aires_prot.gpkg"
)
ROADS_GPKG = RAW_DIR / "aqreseau" / "AQreseau.gpkg"
STUDY_AREA_GPKG = RAW_DIR / "study_area.gpkg"
RESISTANCE_CSV = CONFIG_DIR / "resistance_map.csv"

# Road barrier tiers burned in ascending cost order (all_touched=True)
ROAD_TIERS = [
    (
        "local",
        150.0,
        "('Locale', 'Collectrice', 'Collectrice municipale', 'Sans classe')",
    ),
    (
        "arterial",
        400.0,
        "('Artère', 'Régionale', 'Nationale')",
    ),
    (
        "highway",
        1000.0,
        "('Autoroute')",
    ),
]


def build_target_grid(study_gdf: gpd.GeoDataFrame) -> tuple[rasterio.Affine, int, int]:
    """Return an exact 30.0 m square-pixel grid covering study_area.gpkg."""
    minx, miny, maxx, maxy = study_gdf.total_bounds
    x0 = np.floor(minx / PIXEL_SIZE) * PIXEL_SIZE
    y0 = np.floor(miny / PIXEL_SIZE) * PIXEL_SIZE
    x1 = np.ceil(maxx / PIXEL_SIZE) * PIXEL_SIZE
    y1 = np.ceil(maxy / PIXEL_SIZE) * PIXEL_SIZE
    width = int(round((x1 - x0) / PIXEL_SIZE))
    height = int(round((y1 - y0) / PIXEL_SIZE))
    transform = from_origin(x0, y1, PIXEL_SIZE, PIXEL_SIZE)
    return transform, height, width


def reproject_landcover(
    study_gdf: gpd.GeoDataFrame,
    dst_transform: rasterio.Affine,
    dst_height: int,
    dst_width: int,
) -> np.ndarray:
    """Clip source land-cover window and reproject to target 30 m EPSG:32188 grid."""
    with rasterio.open(LANDCOVER_TIF) as src:
        # Project study area to source CRS + 500 m buffer for clean edge resampling
        study_src = study_gdf.to_crs(src.crs)
        minx, miny, maxx, maxy = study_src.total_bounds
        buf = 500.0
        win = from_bounds(
            minx - buf, miny - buf, maxx + buf, maxy + buf, transform=src.transform
        ).round_offsets().round_lengths()
        src_data = src.read(1, window=win)
        src_transform = src.window_transform(win)

        dst_data = np.full((dst_height, dst_width), -9999, dtype=np.int16)
        reproject(
            source=src_data,
            destination=dst_data,
            src_transform=src_transform,
            src_crs=src.crs,
            src_nodata=None,
            dst_transform=dst_transform,
            dst_crs=TARGET_CRS,
            dst_nodata=-9999,
            resampling=Resampling.nearest,
        )
    return dst_data


def reclassify_to_resistance(lc_array: np.ndarray, scenario: str) -> np.ndarray:
    """Map raw MELCCFP VALUE -> CODE_RCL_A -> ecological resistance cost."""
    col_name = f"resistance_{scenario}"
    lut_melccfp = pd.read_csv(LANDCOVER_CSV, encoding="utf-8", sep=None, engine="python")
    res_table = pd.read_csv(RESISTANCE_CSV)
    if col_name not in res_table.columns:
        raise ValueError(f"Unknown scenario '{scenario}'. Expected column '{col_name}'.")

    merged = lut_melccfp[["VALUE", "CODE_RCL_A"]].drop_duplicates("VALUE").merge(
        res_table[["code_rcl_a", col_name]],
        left_on="CODE_RCL_A",
        right_on="code_rcl_a",
        how="left",
    )
    val_to_cost = dict(zip(merged["VALUE"].astype(int), merged[col_name].astype(float)))

    resistance = np.full(lc_array.shape, NODATA_VAL, dtype=np.float32)
    unique_vals = np.unique(lc_array)
    unmapped = []
    for v in unique_vals:
        if v == -9999:
            continue
        cost = val_to_cost.get(int(v))
        if cost is None or np.isnan(cost):
            unmapped.append(int(v))
        else:
            resistance[lc_array == v] = cost

    if unmapped:
        raise ValueError(f"Unmapped land-cover VALUE codes found in study area: {unmapped}")

    return resistance


def burn_roads(
    resistance: np.ndarray,
    study_gdf: gpd.GeoDataFrame,
    transform: rasterio.Affine,
    scenario: str,
) -> np.ndarray:
    """Extract roads via GeoPackage SQL and burn ascending costs with all_touched=True."""
    cost_scale = {"baseline": 1.0, "barrier_heavy": 1.25, "ag_permissive": 0.9}[scenario]
    study_roads_crs = study_gdf.to_crs("EPSG:3798")
    minx, miny, maxx, maxy = study_roads_crs.total_bounds
    bbox = (minx, miny, maxx, maxy)

    out = resistance.copy()
    valid_mask = out != NODATA_VAL

    for tier_name, base_cost, cls_sql_list in ROAD_TIERS:
        tier_cost = min(1000.0, round(base_cost * cost_scale, 1))
        sql = f"SELECT * FROM AQ_ROUTES WHERE ClsRte IN {cls_sql_list}"
        roads = gpd.read_file(ROADS_GPKG, sql=sql, bbox=bbox)
        if roads.empty:
            print(f"  [roads:{tier_name}] 0 segments in study area.")
            continue
        roads = roads.to_crs(TARGET_CRS)
        roads = gpd.clip(roads, study_gdf)
        if roads.empty:
            continue

        burned = rasterize(
            [(geom, tier_cost) for geom in roads.geometry if geom is not None and not geom.is_empty],
            out_shape=out.shape,
            transform=transform,
            fill=0.0,
            all_touched=True,
            dtype="float32",
        )
        # Never reduce resistance below existing matrix cost (e.g., local road inside urban area)
        out = np.where(valid_mask & (burned > 0), np.maximum(out, burned), out)
        px_count = int(np.sum(valid_mask & (burned > 0)))
        print(f"  [roads:{tier_name}] {len(roads):5d} segments -> {px_count:6d} px burned (cost={tier_cost})")

    return out


def build_focal_nodes(
    study_gdf: gpd.GeoDataFrame,
    resistance: np.ndarray,
    transform: rasterio.Affine,
) -> tuple[np.ndarray, gpd.GeoDataFrame]:
    """Query protected areas via SQL, dissolve overlapping cores (>=50 ha), and rasterize."""
    study_ap_crs = study_gdf.to_crs("EPSG:32198")
    bbox = tuple(study_ap_crs.total_bounds)

    sql = "SELECT MACODE, NOM, DESIGNOM, HA_LEGAL, SHAPE FROM AP_REG_S"
    try:
        ap = gpd.read_file(PROTECTED_GPKG, sql=sql, bbox=bbox)
    except Exception:
        # Fallback if geometry column name differs
        ap = gpd.read_file(PROTECTED_GPKG, sql="SELECT * FROM AP_REG_S", bbox=bbox)

    ap = ap.to_crs(TARGET_CRS)
    ap = gpd.clip(ap, study_gdf)
    ap = ap[~ap.geometry.is_empty & ap.geometry.notnull()].copy()

    # Dissolve overlapping/touching protected polygons into single contiguous conservation cores
    dissolved = ap.dissolve().explode(index_parts=False).reset_index(drop=True)
    dissolved["area_ha"] = dissolved.geometry.area / 10000.0
    cores = dissolved[dissolved["area_ha"] >= MIN_CORE_HA].copy()
    cores = cores.sort_values("area_ha", ascending=False).reset_index(drop=True)
    cores["node_id"] = np.arange(1, len(cores) + 1, dtype=np.int32)

    # Attach human-readable primary name from constituent protected areas
    names = []
    for geom in cores.geometry:
        overlapping = ap[ap.geometry.intersects(geom)].copy()
        overlapping["ov_area"] = overlapping.geometry.intersection(geom).area
        top_names = (
            overlapping.sort_values("ov_area", ascending=False)["NOM"]
            .dropna()
            .unique()[:2]
        )
        names.append(" / ".join(top_names))
    cores["core_name"] = names
    cores = cores[["node_id", "core_name", "area_ha", "geometry"]]

    focal_raster = rasterize(
        [(geom, int(nid)) for geom, nid in zip(cores.geometry, cores["node_id"])],
        out_shape=resistance.shape,
        transform=transform,
        fill=-9999,
        all_touched=False,
        dtype="int32",
    )
    # Mask out any focal pixels overlapping resistance NoData
    focal_raster = np.where(resistance == NODATA_VAL, -9999, focal_raster)
    return focal_raster, cores


def validate_outputs(resistance: np.ndarray, focal_nodes: np.ndarray, transform: rasterio.Affine) -> None:
    """Strict pre-flight validation required before Circuitscape.jl execution."""
    assert resistance.shape == focal_nodes.shape, "Grid shape mismatch!"
    assert abs(transform.a - PIXEL_SIZE) < 1e-6 and abs(abs(transform.e) - PIXEL_SIZE) < 1e-6, (
        f"Non-30m square pixels detected: {transform.a}, {transform.e}"
    )

    valid_res = resistance[resistance != NODATA_VAL]
    assert valid_res.size > 0, "Resistance raster has no valid pixels!"
    assert np.all(np.isfinite(valid_res)), "Non-finite values found in resistance raster!"
    assert np.all(valid_res > 0), f"Non-positive resistance found: min={valid_res.min()}"

    node_ids = np.unique(focal_nodes[focal_nodes != -9999])
    assert len(node_ids) >= 2, f"Need at least 2 focal nodes for pairwise mode; found {len(node_ids)}"
    assert np.all(node_ids > 0), f"Focal node IDs must be strictly positive; found {node_ids}"

    overlap_nodata = np.sum((focal_nodes != -9999) & (resistance == NODATA_VAL))
    assert overlap_nodata == 0, f"{overlap_nodata} focal node pixels overlap resistance NoData!"

    print(
        f"Pre-flight validation PASSED: shape={resistance.shape}, "
        f"resistance=[{valid_res.min():.1f}, {valid_res.max():.1f}], "
        f"focal_nodes={list(map(int, node_ids))}"
    )


def export_raster_pair(
    array: np.ndarray,
    base_path: Path,
    transform: rasterio.Affine,
    nodata: float | int,
) -> None:
    """Export both GeoTIFF (.tif for QGIS) and AAIGrid (.asc for Circuitscape.jl)."""
    tif_path = base_path.with_suffix(".tif")
    asc_path = base_path.with_suffix(".asc")

    with rasterio.open(
        tif_path,
        "w",
        driver="GTiff",
        height=array.shape[0],
        width=array.shape[1],
        count=1,
        dtype=array.dtype,
        crs=TARGET_CRS,
        transform=transform,
        nodata=nodata,
        compress="lzw",
    ) as dst:
        dst.write(array, 1)

    with rasterio.open(
        asc_path,
        "w",
        driver="AAIGrid",
        height=array.shape[0],
        width=array.shape[1],
        count=1,
        dtype=array.dtype,
        crs=TARGET_CRS,
        transform=transform,
        nodata=nodata,
        FORCE_CELLSIZE="TRUE",
    ) as dst:
        dst.write(array, 1)

    print(f"  Exported: {tif_path.relative_to(REPO_ROOT)} & {asc_path.relative_to(REPO_ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Preprocess landscape connectivity rasters.")
    parser.add_argument(
        "--scenario",
        choices=["baseline", "barrier_heavy", "ag_permissive"],
        default="baseline",
        help="Resistance parameterization scenario (default: baseline).",
    )
    args = parser.parse_args()

    PROC_DIR.mkdir(parents=True, exist_ok=True)
    study_gdf = gpd.read_file(STUDY_AREA_GPKG).to_crs(TARGET_CRS)
    transform, height, width = build_target_grid(study_gdf)
    print(f"Target grid ({TARGET_CRS}, {PIXEL_SIZE} m): {height} rows x {width} cols")

    print("1/4 Reprojecting Utilisation du territoire 2020...")
    lc_array = reproject_landcover(study_gdf, transform, height, width)

    print(f"2/4 Reclassifying land cover to resistance ({args.scenario})...")
    resistance = reclassify_to_resistance(lc_array, args.scenario)

    print("3/4 Burning AQréseau linear road barriers (SQL + all_touched=True)...")
    resistance = burn_roads(resistance, study_gdf, transform, args.scenario)

    print("4/4 Building dissolved protected focal cores (>=50 ha via SQL)...")
    focal_nodes, cores_gdf = build_focal_nodes(study_gdf, resistance, transform)
    print("\nDissolved Focal Cores:")
    for _, row in cores_gdf.iterrows():
        print(f"  Node {row['node_id']}: {row['area_ha']:7.1f} ha | {row['core_name']}")

    validate_outputs(resistance, focal_nodes, transform)

    export_raster_pair(resistance, PROC_DIR / f"resistance_{args.scenario}", transform, NODATA_VAL)
    if args.scenario == "baseline":
        export_raster_pair(focal_nodes, PROC_DIR / "focal_nodes", transform, -9999)
        cores_out = PROC_DIR / "focal_cores.gpkg"
        cores_gdf.to_file(cores_out, layer="focal_cores", driver="GPKG")
        print(f"  Exported: {cores_out.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
