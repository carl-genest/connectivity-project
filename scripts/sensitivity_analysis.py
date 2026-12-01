#!/usr/bin/env python3
"""
Run 3-scenario resistance sensitivity analysis (baseline, barrier_heavy, ag_permissive)
and a dedicated 2-node Mont-Saint-Bruno <-> Mont-Saint-Hilaire corridor isolation run.

Outputs (written to outputs/):
- Cumulative current maps for barrier_heavy, ag_permissive, and msb_msh_direct
- sensitivity_summary.csv (Spearman rank correlations & top-5% pinch-point overlaps)
- consensus_top5_pinch_points.tif/.gpkg (pixels in top 5% under all 3 resistance scenarios)
- msb_msh_direct_priority_road_crossings.csv/.gpkg (isolated Richelieu Valley crossings)
- msb_msh_direct_priority_woodlots.gpkg (unprotected woodlots along MSB <-> MSH corridor)
- qa_sensitivity_comparison.png (4-panel visual comparison)
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from scipy.stats import spearmanr

# Allow importing helpers from postprocess.py
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import postprocess as pp  # noqa: E402

REPO_ROOT = SCRIPT_DIR.parent
CONFIG_DIR = REPO_ROOT / "config"
PROC_DIR = REPO_ROOT / "data" / "processed"
OUT_DIR = REPO_ROOT / "outputs"
TARGET_CRS = "EPSG:32188"
NODATA_VAL = -9999.0

SCENARIOS = ["baseline", "barrier_heavy", "ag_permissive"]


def find_julia() -> str:
    found = shutil.which("julia")
    if found:
        return found
    candidate = Path.home() / ".juliaup" / "bin" / "julia"
    if candidate.exists():
        return str(candidate)
    raise FileNotFoundError("Could not find 'julia' binary on PATH or in ~/.juliaup/bin/julia")


def write_scenario_ini(
    template_ini: Path,
    out_ini: Path,
    habitat_rel: str,
    point_rel: str,
    output_stem: str,
) -> None:
    text = template_ini.read_text(encoding="utf-8")
    lines = []
    for line in text.splitlines():
        if line.startswith("habitat_file ="):
            lines.append(f"habitat_file = {habitat_rel}")
        elif line.startswith("point_file ="):
            lines.append(f"point_file = {point_rel}")
        elif line.startswith("output_file ="):
            lines.append(f"output_file = outputs/{output_stem}.out")
        elif line.startswith("log_file ="):
            lines.append(f"log_file = outputs/{output_stem}.log")
        else:
            lines.append(line)
    out_ini.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_two_node_focal_raster() -> Path:
    """Create a 2-node focal raster keeping only Node 1 (MSH) and Node 2 (MSB main)."""
    src_tif = PROC_DIR / "focal_nodes.tif"
    out_base = PROC_DIR / "focal_nodes_msb_msh"
    with rasterio.open(src_tif) as src:
        arr = src.read(1)
        transform = src.transform

    two_node = np.where((arr == 1) | (arr == 2), arr, -9999).astype(np.int32)
    with rasterio.open(
        out_base.with_suffix(".tif"),
        "w",
        driver="GTiff",
        height=two_node.shape[0],
        width=two_node.shape[1],
        count=1,
        dtype="int32",
        crs=TARGET_CRS,
        transform=transform,
        nodata=-9999,
        compress="lzw",
    ) as dst:
        dst.write(two_node, 1)

    with rasterio.open(
        out_base.with_suffix(".asc"),
        "w",
        driver="AAIGrid",
        height=two_node.shape[0],
        width=two_node.shape[1],
        count=1,
        dtype="int32",
        crs=TARGET_CRS,
        transform=transform,
        nodata=-9999,
        FORCE_CELLSIZE="TRUE",
    ) as dst:
        dst.write(two_node, 1)

    return out_base.with_suffix(".asc")


def load_current_map(stem: str) -> tuple[np.ndarray, float]:
    asc_path = OUT_DIR / f"{stem}_cum_curmap.asc"
    with rasterio.open(asc_path) as src:
        arr = src.read(1).astype(np.float32)
        nd = src.nodata if src.nodata is not None else -9999.0
    return arr, nd


def main() -> None:
    julia_bin = find_julia()
    template_ini = CONFIG_DIR / "circuitscape.ini"
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Ensure resistance rasters & Circuitscape outputs exist for all 3 scenarios
    for sc in SCENARIOS:
        res_asc = PROC_DIR / f"resistance_{sc}.asc"
        if not res_asc.exists():
            print(f"\n--- Preprocessing scenario: {sc} ---")
            subprocess.run(
                [sys.executable, str(SCRIPT_DIR / "preprocess.py"), "--scenario", sc],
                check=True,
            )

        cur_asc = OUT_DIR / f"msb_msh_{sc}_cum_curmap.asc"
        if not cur_asc.exists():
            ini_path = OUT_DIR / f"circuitscape_{sc}.ini"
            write_scenario_ini(
                template_ini,
                ini_path,
                habitat_rel=f"data/processed/resistance_{sc}.asc",
                point_rel="data/processed/focal_nodes.asc",
                output_stem=f"msb_msh_{sc}",
            )
            print(f"\n--- Running Circuitscape.jl: {sc} ---")
            subprocess.run(
                [julia_bin, "--threads", "4", str(SCRIPT_DIR / "run_circuitscape.jl"), str(ini_path)],
                check=True,
            )

    # 2. Dedicated 2-node Mont-Saint-Bruno <-> Mont-Saint-Hilaire run
    build_two_node_focal_raster()
    direct_cur_asc = OUT_DIR / "msb_msh_direct_cum_curmap.asc"
    if not direct_cur_asc.exists():
        ini_direct = OUT_DIR / "circuitscape_msb_msh_direct.ini"
        write_scenario_ini(
            template_ini,
            ini_direct,
            habitat_rel="data/processed/resistance_baseline.asc",
            point_rel="data/processed/focal_nodes_msb_msh.asc",
            output_stem="msb_msh_direct",
        )
        print("\n--- Running Circuitscape.jl: Dedicated 2-node MSB <-> MSH ---")
        subprocess.run(
            [julia_bin, "--threads", "4", str(SCRIPT_DIR / "run_circuitscape.jl"), str(ini_direct)],
            check=True,
        )

    # 3. Compute Spearman rank correlations & top-5% pinch-point stability across scenarios
    with rasterio.open(PROC_DIR / "focal_nodes.tif") as fsrc:
        focal = fsrc.read(1)
        profile = fsrc.profile
        transform = fsrc.transform
        bounds = fsrc.bounds

    with rasterio.open(PROC_DIR / "resistance_baseline.tif") as rsrc:
        res_base = rsrc.read(1)

    cur_maps: dict[str, np.ndarray] = {}
    pinch_masks: dict[str, np.ndarray] = {}
    common_mask = focal == -9999

    for sc in SCENARIOS:
        arr, nd = load_current_map(f"msb_msh_{sc}")
        cur_maps[sc] = arr
        common_mask &= (arr != nd) & np.isfinite(arr) & (arr > 0)

    for sc in SCENARIOS:
        vals = cur_maps[sc][common_mask]
        p95 = float(np.percentile(vals, 95))
        pinch_masks[sc] = common_mask & (cur_maps[sc] >= p95)

    rows = []
    pairs = [
        ("baseline", "barrier_heavy"),
        ("baseline", "ag_permissive"),
        ("barrier_heavy", "ag_permissive"),
    ]
    print("\n=== 3-Scenario Sensitivity Analysis (n =", int(common_mask.sum()), "matrix pixels) ===")
    for a, b in pairs:
        rho, pval = spearmanr(cur_maps[a][common_mask], cur_maps[b][common_mask])
        inter = int(np.sum(pinch_masks[a] & pinch_masks[b]))
        union = int(np.sum(pinch_masks[a] | pinch_masks[b]))
        jaccard = inter / union if union else 0.0
        overlap_pct = 100.0 * inter / int(np.sum(pinch_masks[a]))
        rows.append(
            {
                "scenario_a": a,
                "scenario_b": b,
                "spearman_rho": round(float(rho), 4),
                "p_value": float(pval),
                "top5_overlap_pct": round(overlap_pct, 2),
                "top5_jaccard": round(jaccard, 4),
            }
        )
        print(
            f"  {a:13s} vs {b:13s} | Spearman rho = {rho:.4f} | "
            f"Top-5% overlap = {overlap_pct:.1f}% (Jaccard = {jaccard:.3f})"
        )

    summary_df = pd.DataFrame(rows)
    summary_df.to_csv(OUT_DIR / "sensitivity_summary.csv", index=False)

    # Consensus top-5% pinch points across ALL 3 scenarios
    consensus_mask = pinch_masks["baseline"] & pinch_masks["barrier_heavy"] & pinch_masks["ag_permissive"]
    consensus_ha = consensus_mask.sum() * 0.09
    consensus_pct = 100.0 * consensus_mask.sum() / pinch_masks["baseline"].sum()
    print(
        f"  Consensus Top-5% (all 3 scenarios): {int(consensus_mask.sum())} px "
        f"({consensus_ha:.1f} ha, {consensus_pct:.1f}% of baseline pinch-point zone)"
    )

    base_vals = cur_maps["baseline"][common_mask]
    base_norm = np.full(cur_maps["baseline"].shape, NODATA_VAL, dtype=np.float32)
    base_norm[common_mask] = (cur_maps["baseline"][common_mask] - base_vals.min()) / (
        base_vals.max() - base_vals.min()
    )
    pp.write_geotiff(consensus_mask.astype(np.uint8), OUT_DIR / "consensus_top5_pinch_points.tif", profile, 0)
    consensus_gdf = pp.extract_pinch_polygons(consensus_mask, base_norm, cur_maps["baseline"], transform)
    consensus_gdf.to_file(OUT_DIR / "consensus_top5_pinch_points.gpkg", layer="consensus_top5_pinch", driver="GPKG")

    # 4. Post-process dedicated 2-node MSB <-> MSH corridor (isolating Richelieu Valley crossings)
    direct_arr, direct_nd = load_current_map("msb_msh_direct")
    with rasterio.open(PROC_DIR / "focal_nodes_msb_msh.tif") as f2src:
        focal2 = f2src.read(1)
    direct_mask = (direct_arr != direct_nd) & np.isfinite(direct_arr) & (focal2 == -9999) & (direct_arr > 0)
    dvals = direct_arr[direct_mask]
    dp95 = float(np.percentile(dvals, 95))
    direct_norm = np.full(direct_arr.shape, NODATA_VAL, dtype=np.float32)
    direct_norm[direct_mask] = (direct_arr[direct_mask] - dvals.min()) / (dvals.max() - dvals.min())
    direct_pinch = direct_mask & (direct_arr >= dp95)

    pp.write_geotiff(
        np.where(direct_mask, direct_arr, NODATA_VAL).astype(np.float32),
        OUT_DIR / "msb_msh_direct_cum_curmap.tif",
        profile,
        NODATA_VAL,
    )
    pp.write_geotiff(direct_norm, OUT_DIR / "msb_msh_direct_curmap_norm.tif", profile, NODATA_VAL)

    study_gdf = gpd.read_file(pp.STUDY_AREA_GPKG).to_crs(TARGET_CRS)
    cores_gdf = gpd.read_file(PROC_DIR / "focal_cores.gpkg").to_crs(TARGET_CRS)
    direct_pinch_gdf = pp.extract_pinch_polygons(direct_pinch, direct_norm, direct_arr, transform)
    direct_hotspots = pp.rank_road_crossings(direct_pinch_gdf, study_gdf, direct_arr, transform)
    direct_hotspots.to_file(
        OUT_DIR / "msb_msh_direct_priority_road_crossings.gpkg",
        layer="priority_road_crossings",
        driver="GPKG",
    )
    direct_hotspots.drop(columns="geometry").to_csv(
        OUT_DIR / "msb_msh_direct_priority_road_crossings.csv", index=False
    )

    direct_woodlots = pp.extract_pinch_polygons(
        direct_pinch & (res_base > 0) & (res_base <= 5.0), direct_norm, direct_arr, transform
    )
    direct_woodlots = direct_woodlots[direct_woodlots["area_ha"] >= 1.0].reset_index(drop=True)
    direct_woodlots["woodlot_rank"] = np.arange(1, len(direct_woodlots) + 1, dtype=int)
    direct_woodlots.to_file(
        OUT_DIR / "msb_msh_direct_priority_woodlots.gpkg", layer="priority_woodlots", driver="GPKG"
    )

    print(f"\n=== Dedicated MSB <-> MSH Top 12 Road-Crossing Hotspots ({len(direct_hotspots)} total) ===")
    if not direct_hotspots.empty:
        print(
            direct_hotspots.head(12)[
                ["rank", "road_label", "ClsRte", "crossing_len_m", "max_cur", "max_cur_norm"]
            ].to_string(index=False)
        )

    print(f"\n=== Dedicated MSB <-> MSH Top 8 Unprotected Woodlots >=1 ha ({len(direct_woodlots)} total) ===")
    if not direct_woodlots.empty:
        print(
            direct_woodlots.head(8)[
                ["woodlot_rank", "area_ha", "max_cur", "mean_cur", "max_cur_norm"]
            ].to_string(index=False)
        )

    # 5. Render 4-panel QA sensitivity comparison figure
    fig, axes = plt.subplots(2, 2, figsize=(15, 8.5), dpi=180, sharex=True, sharey=True)
    panels = [
        ("Baseline (5 Cores)", cur_maps["baseline"], common_mask, cores_gdf),
        ("Barrier-Heavy (5 Cores)", cur_maps["barrier_heavy"], common_mask, cores_gdf),
        ("Agricultural-Permissive (5 Cores)", cur_maps["ag_permissive"], common_mask, cores_gdf),
        ("Dedicated MSB <-> MSH (2 Cores)", direct_arr, direct_mask, cores_gdf[cores_gdf["node_id"].isin([1, 2])]),
    ]
    for ax, (title, arr, mask, c_gdf) in zip(axes.flat, panels):
        disp = np.where(mask, arr, np.nan)
        vmax = float(np.nanpercentile(disp, 99))
        ax.imshow(
            disp,
            cmap="inferno",
            vmin=0.0,
            vmax=vmax,
            extent=[bounds.left, bounds.right, bounds.bottom, bounds.top],
            origin="upper",
        )
        c_gdf.boundary.plot(ax=ax, color="#00e5ff", linewidth=1.1)
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.tick_params(labelsize=8)

    fig.suptitle(
        f"Sensitivity Analysis & Direct MSB-MSH Corridor (Spearman rho: "
        f"Base-Barrier={rows[0]['spearman_rho']:.3f}, Base-AgPerm={rows[1]['spearman_rho']:.3f})",
        fontsize=13,
        fontweight="bold",
    )
    fig.tight_layout()
    out_png = OUT_DIR / "qa_sensitivity_comparison.png"
    fig.savefig(out_png)
    plt.close(fig)
    print(f"\nSaved 4-panel comparison figure -> {out_png.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
