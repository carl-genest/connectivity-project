#!/usr/bin/env python3
"""
Post-process Circuitscape.jl cumulative current density outputs:
1. Export CRS-tagged GeoTIFFs (raw & normalized [0, 1] cumulative current density).
2. Extract top 5% pinch points (95th percentile outside focal cores).
3. Intersect top 5% pinch points with major AQréseau roads (Autoroute, Nationale, Régionale, Artère)
   via GeoPackage SQL to rank priority wildlife crossing hotspots (e.g., Autoroute 20, Route 116).
4. Identify unprotected forested stepping-stone woodlots with highest cumulative current density.
5. Generate a quick QA preview figure (outputs/qa_connectivity_preview.png).
"""

from __future__ import annotations

import argparse
from pathlib import Path
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw"
PROC_DIR = REPO_ROOT / "data" / "processed"
OUT_DIR = REPO_ROOT / "outputs"

TARGET_CRS = "EPSG:32188"
NODATA_VAL = -9999.0
ROADS_GPKG = RAW_DIR / "aqreseau" / "AQreseau.gpkg"
STUDY_AREA_GPKG = RAW_DIR / "study_area.gpkg"


def write_geotiff(array: np.ndarray, path: Path, profile: dict, nodata: float | int) -> None:
    prof = profile.copy()
    prof.update(
        driver="GTiff",
        dtype=array.dtype,
        crs=TARGET_CRS,
        nodata=nodata,
        compress="lzw",
    )
    with rasterio.open(path, "w", **prof) as dst:
        dst.write(array, 1)


def extract_pinch_polygons(
    pinch_mask: np.ndarray,
    cur_norm: np.ndarray,
    cur_raw: np.ndarray,
    transform: rasterio.Affine,
) -> gpd.GeoDataFrame:
    """Polygonize contiguous top-5% current clusters and compute zonal current stats."""
    records = []
    for geom_dict, val in shapes(pinch_mask.astype(np.uint8), mask=pinch_mask, transform=transform):
        if val != 1:
            continue
        geom = shape(geom_dict)
        records.append({"geometry": geom, "area_ha": geom.area / 10000.0})

    if not records:
        return gpd.GeoDataFrame(columns=["cluster_id", "area_ha", "max_cur", "mean_cur", "geometry"], crs=TARGET_CRS)

    gdf = gpd.GeoDataFrame(records, crs=TARGET_CRS)
    # Compute pixel-level stats per polygon via bounding-box raster window
    max_raw, mean_raw, max_norm = [], [], []
    inv = ~transform
    h, w = cur_raw.shape
    for geom in gdf.geometry:
        minx, miny, maxx, maxy = geom.bounds
        c0, r1 = [int(np.floor(v)) for v in inv * (minx, miny)]
        c1, r0 = [int(np.ceil(v)) for v in inv * (maxx, maxy)]
        r0, r1 = max(0, r0), min(h, r1)
        c0, c1 = max(0, c0), min(w, c1)
        sub_mask = pinch_mask[r0:r1, c0:c1]
        vals_raw = cur_raw[r0:r1, c0:c1][sub_mask]
        vals_norm = cur_norm[r0:r1, c0:c1][sub_mask]
        max_raw.append(float(vals_raw.max()) if vals_raw.size else 0.0)
        mean_raw.append(float(vals_raw.mean()) if vals_raw.size else 0.0)
        max_norm.append(float(vals_norm.max()) if vals_norm.size else 0.0)

    gdf["max_cur"] = max_raw
    gdf["mean_cur"] = mean_raw
    gdf["max_cur_norm"] = max_norm
    gdf = gdf.sort_values("max_cur", ascending=False).reset_index(drop=True)
    gdf["cluster_id"] = np.arange(1, len(gdf) + 1, dtype=int)
    return gdf[["cluster_id", "area_ha", "max_cur", "mean_cur", "max_cur_norm", "geometry"]]


def rank_road_crossings(
    pinch_gdf: gpd.GeoDataFrame,
    study_gdf: gpd.GeoDataFrame,
    cur_raw: np.ndarray,
    transform: rasterio.Affine,
) -> gpd.GeoDataFrame:
    """Intersect major AQréseau roads (via SQL) with top-5% pinch points and rank hotspots."""
    study_roads_crs = study_gdf.to_crs("EPSG:3798")
    bbox = tuple(study_roads_crs.total_bounds)
    sql = """
        SELECT NomRte, NoRte, ClsRte, CaractRte, Gestion, geom
        FROM AQ_ROUTES
        WHERE ClsRte IN ('Autoroute', 'Nationale', 'Régionale', 'Artère')
    """
    try:
        roads = gpd.read_file(ROADS_GPKG, sql=sql, bbox=bbox)
    except Exception:
        roads = gpd.read_file(
            ROADS_GPKG,
            sql="SELECT * FROM AQ_ROUTES WHERE ClsRte IN ('Autoroute', 'Nationale', 'Régionale', 'Artère')",
            bbox=bbox,
        )

    roads = roads.to_crs(TARGET_CRS)
    roads = gpd.clip(roads, study_gdf)

    # Buffer pinch polygons slightly (30 m = 1 pixel) to capture adjacent road centerlines cleanly
    pinch_buf = pinch_gdf.copy()
    pinch_buf["geometry"] = pinch_buf.geometry.buffer(30.0)

    joined = gpd.overlay(roads, pinch_buf, how="intersection", keep_geom_type=False)
    if joined.empty:
        return gpd.GeoDataFrame(
            columns=["rank", "road_label", "ClsRte", "NoRte", "crossing_len_m", "max_cur", "mean_cur", "geometry"],
            crs=TARGET_CRS,
        )

    def _fmt_num(val) -> str:
        try:
            f = float(val)
            return str(int(f)) if f.is_integer() else str(val)
        except (ValueError, TypeError):
            return str(val)

    joined["road_label"] = joined.apply(
        lambda r: (
            f"Autoroute {_fmt_num(r['NoRte'])}" if r["ClsRte"] == "Autoroute" and pd.notna(r["NoRte"])
            else f"Route {_fmt_num(r['NoRte'])} ({r['NomRte']})" if pd.notna(r["NoRte"]) and pd.notna(r["NomRte"])
            else f"Route {_fmt_num(r['NoRte'])}" if pd.notna(r["NoRte"])
            else str(r["NomRte"]) if pd.notna(r["NomRte"])
            else f"Unnamed {r['ClsRte']}"
        ),
        axis=1,
    )
    joined["seg_len_m"] = joined.geometry.length

    # Aggregate by (road_label, ClsRte, cluster_id) to get distinct highway/arterial crossing zones
    grouped = (
        joined.groupby(["road_label", "ClsRte", "NoRte", "cluster_id"], dropna=False)
        .agg(
            crossing_len_m=("seg_len_m", "sum"),
            max_cur=("max_cur", "max"),
            mean_cur=("mean_cur", "mean"),
            max_cur_norm=("max_cur_norm", "max"),
            geometry=("geometry", lambda g: g.union_all()),
        )
        .reset_index()
    )
    hotspots = gpd.GeoDataFrame(grouped, geometry="geometry", crs=TARGET_CRS)
    hotspots = hotspots[hotspots["crossing_len_m"] >= 30.0].copy()
    hotspots = hotspots.sort_values(["max_cur", "crossing_len_m"], ascending=[False, False]).reset_index(drop=True)
    hotspots["rank"] = np.arange(1, len(hotspots) + 1, dtype=int)
    return hotspots[
        ["rank", "road_label", "ClsRte", "NoRte", "cluster_id", "crossing_len_m", "max_cur", "mean_cur", "max_cur_norm", "geometry"]
    ]


def save_qa_preview(
    cur_norm: np.ndarray,
    cores_gdf: gpd.GeoDataFrame,
    hotspots_gdf: gpd.GeoDataFrame,
    bounds: rasterio.coords.BoundingBox,
    out_png: Path,
) -> None:
    """Save a quick QA figure for visual verification."""
    fig, ax = plt.subplots(figsize=(12, 6), dpi=180)
    disp = np.where(cur_norm == NODATA_VAL, np.nan, cur_norm)
    im = ax.imshow(
        disp,
        cmap="inferno",
        vmin=0.0,
        vmax=np.nanpercentile(disp, 99),
        extent=[bounds.left, bounds.right, bounds.bottom, bounds.top],
        origin="upper",
    )
    cores_gdf.boundary.plot(ax=ax, color="#00e5ff", linewidth=1.2, label="Protected Cores (>=50 ha)")
    if not hotspots_gdf.empty:
        top10 = hotspots_gdf.head(10).copy()
        top10["centroid"] = top10.geometry.centroid
        top10.set_geometry("centroid").plot(
            ax=ax, color="#76ff03", edgecolor="black", markersize=55, zorder=5, label="Top 10 Road Pinch Points"
        )
    cbar = fig.colorbar(im, ax=ax, shrink=0.82, pad=0.02)
    cbar.set_label("Normalized Cumulative Current Density (0–1)")
    ax.set_title("Mont-Saint-Bruno to Mont-Saint-Hilaire — Baseline Cumulative Current & Road Pinch Points")
    ax.set_xlabel("Easting (m, EPSG:32188)")
    ax.set_ylabel("Northing (m, EPSG:32188)")
    ax.legend(loc="lower right", framealpha=0.85)
    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Post-process Circuitscape cumulative current maps.")
    parser.add_argument("--scenario", default="baseline", help="Scenario suffix (default: baseline).")
    args = parser.parse_args()

    cur_asc = OUT_DIR / f"msb_msh_{args.scenario}_cum_curmap.asc"
    focal_tif = PROC_DIR / "focal_nodes.tif"
    res_tif = PROC_DIR / f"resistance_{args.scenario}.tif"
    cores_gpkg = PROC_DIR / "focal_cores.gpkg"

    if not cur_asc.exists():
        raise FileNotFoundError(f"Cumulative current map not found: {cur_asc}")

    with rasterio.open(focal_tif) as fsrc:
        focal = fsrc.read(1)
        profile = fsrc.profile
        transform = fsrc.transform
        bounds = fsrc.bounds

    with rasterio.open(res_tif) as rsrc:
        resistance = rsrc.read(1)

    with rasterio.open(cur_asc) as csrc:
        cur_raw = csrc.read(1).astype(np.float32)
        asc_nodata = csrc.nodata if csrc.nodata is not None else -9999.0

    # Mask NoData and focal core interiors
    matrix_mask = (cur_raw != asc_nodata) & np.isfinite(cur_raw) & (focal == -9999) & (cur_raw > 0)
    valid_vals = cur_raw[matrix_mask]
    p50, p90, p95, p99, vmax = np.percentile(valid_vals, [50, 90, 95, 99, 100])
    print(
        f"Cumulative current stats (matrix pixels={valid_vals.size}): "
        f"median={p50:.4f}, p90={p90:.4f}, p95={p95:.4f}, p99={p99:.4f}, max={vmax:.4f}"
    )

    # Normalize to [0, 1] across valid matrix pixels
    cur_norm = np.full(cur_raw.shape, NODATA_VAL, dtype=np.float32)
    cur_norm[matrix_mask] = (cur_raw[matrix_mask] - valid_vals.min()) / (vmax - valid_vals.min())

    # Top 5% pinch points (>= 95th percentile outside focal cores)
    pinch_mask = matrix_mask & (cur_raw >= p95)
    print(f"Top 5% pinch-point threshold: >= {p95:.4f} ({int(pinch_mask.sum())} pixels = {pinch_mask.sum() * 0.09:.1f} ha)")

    # Export GeoTIFFs for QGIS
    write_geotiff(np.where(matrix_mask, cur_raw, NODATA_VAL).astype(np.float32), OUT_DIR / f"msb_msh_{args.scenario}_cum_curmap.tif", profile, NODATA_VAL)
    write_geotiff(cur_norm, OUT_DIR / f"msb_msh_{args.scenario}_curmap_norm.tif", profile, NODATA_VAL)
    write_geotiff(pinch_mask.astype(np.uint8), OUT_DIR / f"msb_msh_{args.scenario}_top5_pinch.tif", profile, 0)

    # Polygonize pinch points & intersect with major roads
    study_gdf = gpd.read_file(STUDY_AREA_GPKG).to_crs(TARGET_CRS)
    cores_gdf = gpd.read_file(cores_gpkg).to_crs(TARGET_CRS)
    pinch_gdf = extract_pinch_polygons(pinch_mask, cur_norm, cur_raw, transform)
    pinch_gdf.to_file(OUT_DIR / f"msb_msh_{args.scenario}_top5_pinch.gpkg", layer="top5_pinch_points", driver="GPKG")

    hotspots_gdf = rank_road_crossings(pinch_gdf, study_gdf, cur_raw, transform)
    hotspots_gdf.to_file(OUT_DIR / f"msb_msh_{args.scenario}_priority_road_crossings.gpkg", layer="priority_road_crossings", driver="GPKG")
    hotspots_gdf.drop(columns="geometry").to_csv(OUT_DIR / f"msb_msh_{args.scenario}_priority_road_crossings.csv", index=False)

    # Unprotected forest/woodlot pinch points (resistance <= 5 outside focal cores)
    woodlot_pinch = pinch_mask & (resistance > 0) & (resistance <= 5.0)
    woodlot_gdf = extract_pinch_polygons(woodlot_pinch, cur_norm, cur_raw, transform)
    woodlot_gdf = woodlot_gdf[woodlot_gdf["area_ha"] >= 1.0].reset_index(drop=True)
    woodlot_gdf["woodlot_rank"] = np.arange(1, len(woodlot_gdf) + 1, dtype=int)
    woodlot_gdf.to_file(OUT_DIR / f"msb_msh_{args.scenario}_priority_woodlots.gpkg", layer="priority_woodlots", driver="GPKG")

    print(f"\n=== Top 12 Priority Wildlife Road-Crossing Hotspots ({len(hotspots_gdf)} total) ===")
    if not hotspots_gdf.empty:
        print(
            hotspots_gdf.head(12)[
                ["rank", "road_label", "ClsRte", "crossing_len_m", "max_cur", "max_cur_norm"]
            ].to_string(index=False)
        )

    print(f"\n=== Top 10 Unprotected Stepping-Stone Woodlots >=1 ha ({len(woodlot_gdf)} total) ===")
    if not woodlot_gdf.empty:
        print(
            woodlot_gdf.head(10)[
                ["woodlot_rank", "area_ha", "max_cur", "mean_cur", "max_cur_norm"]
            ].to_string(index=False)
        )

    preview_png = OUT_DIR / f"qa_connectivity_preview_{args.scenario}.png"
    save_qa_preview(cur_norm, cores_gdf, hotspots_gdf, bounds, preview_png)
    print(f"\nSaved QA preview figure -> {preview_png.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
