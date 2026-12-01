#!/usr/bin/env python3
"""
Render a publication-grade executive cartographic figure (300 DPI) showing:
- Dedicated Mont-Saint-Bruno <-> Mont-Saint-Hilaire cumulative current density
- Protected conservation cores (>= 50 ha)
- Major highways & arterials (Autoroute 20, Autoroute 30, Route 116, Route 133)
- 5 circled Priority Intervention Sites (A-E: unprotected woodlots & road crossings)
- Scale bar, north arrow, sensitivity validation badge, and CRS/source attribution.
"""

from __future__ import annotations

from pathlib import Path
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import rasterio

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw"
PROC_DIR = REPO_ROOT / "data" / "processed"
OUT_DIR = REPO_ROOT / "outputs"
DOCS_DIR = REPO_ROOT / "docs"
TARGET_CRS = "EPSG:32188"
NODATA_VAL = -9999.0

# 5 Priority Intervention Sites grounded directly in Circuitscape MSB <-> MSH outputs
PRIORITY_SITES = [
    {
        "id": "A",
        "x": 329877,
        "y": 5042829,
        "radius": 1150,
        "label": "A: SW MSH Woodlots\n(222 ha unprotected)",
        "dx": 3200,
        "dy": -350,
        "color": "#00e676",
    },
    {
        "id": "B",
        "x": 333200,
        "y": 5049650,
        "radius": 850,
        "label": "B: Route 116 North\n(Rank #1-2 crossing)",
        "dx": -200,
        "dy": 1550,
        "color": "#ffea00",
    },
    {
        "id": "C",
        "x": 324810,
        "y": 5044730,
        "radius": 850,
        "label": "C: Route 116 Central\n(Rank #4-5 crossing)",
        "dx": -1200,
        "dy": 1700,
        "color": "#ffea00",
    },
    {
        "id": "D",
        "x": 328700,
        "y": 5050540,
        "radius": 1150,
        "label": "D: Autoroute 20 North\n(Rank #6, #8, #10)",
        "dx": -3400,
        "dy": 1150,
        "color": "#ffea00",
    },
    {
        "id": "E",
        "x": 323880,
        "y": 5039800,
        "radius": 1000,
        "label": "E: Route 133 & S. Woodlots\n(Rank #3 crossing + 64 ha)",
        "dx": -3300,
        "dy": 900,
        "color": "#00e676",
    },
]


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    cur_tif = OUT_DIR / "msb_msh_direct_curmap_norm.tif"
    cores_gpkg = PROC_DIR / "focal_cores.gpkg"
    study_gpkg = RAW_DIR / "study_area.gpkg"
    roads_gpkg = RAW_DIR / "aqreseau" / "AQreseau.gpkg"

    with rasterio.open(cur_tif) as src:
        cur = src.read(1)
        bounds = src.bounds

    study_gdf = gpd.read_file(study_gpkg).to_crs(TARGET_CRS)
    cores_gdf = gpd.read_file(cores_gpkg).to_crs(TARGET_CRS)

    # Load major highways and national routes via SQL
    bbox_3798 = tuple(study_gdf.to_crs("EPSG:3798").total_bounds)
    sql = "SELECT * FROM AQ_ROUTES WHERE ClsRte IN ('Autoroute', 'Nationale')"
    roads = gpd.read_file(roads_gpkg, sql=sql, bbox=bbox_3798).to_crs(TARGET_CRS)
    roads = gpd.clip(roads, study_gdf)
    hwys = roads[roads["ClsRte"] == "Autoroute"]
    nats = roads[roads["ClsRte"] == "Nationale"]

    fig, ax = plt.subplots(figsize=(14, 7.6), dpi=300, facecolor="#0d1117")
    ax.set_facecolor("#0d1117")

    disp = np.where(cur == NODATA_VAL, np.nan, cur)
    vmax = float(np.nanpercentile(disp, 99.2))
    im = ax.imshow(
        disp,
        cmap="inferno",
        vmin=0.0,
        vmax=vmax,
        extent=[bounds.left, bounds.right, bounds.bottom, bounds.top],
        origin="upper",
        zorder=1,
    )

    # Plot national routes & highways subtly over current map
    nats.plot(ax=ax, color="#cbd5e1", linewidth=0.8, alpha=0.55, zorder=2, label="National Routes (116, 133, 223)")
    hwys.plot(ax=ax, color="#f8fafc", linewidth=1.4, alpha=0.80, zorder=3, label="Highways (Autoroute 20, 30)")

    # Plot protected conservation cores
    main_cores = cores_gdf[cores_gdf["node_id"].isin([1, 2])]
    other_cores = cores_gdf[~cores_gdf["node_id"].isin([1, 2])]
    other_cores.plot(ax=ax, facecolor="#1e293b", edgecolor="#94a3b8", linewidth=1.0, alpha=0.85, zorder=4)
    main_cores.plot(ax=ax, facecolor="#0f172a", edgecolor="#38bdf8", linewidth=2.0, alpha=0.92, zorder=5)

    outline = [pe.withStroke(linewidth=2.6, foreground="#0d1117")]

    # Label main conservation cores
    core_labels = {
        1: ("Mont-Saint-Hilaire\n(Réserve naturelle Gault)\n1,074 ha", (331800, 5045900)),
        2: ("Parc national du\nMont-Saint-Bruno\n822 ha", (318500, 5045500)),
    }
    for _, (txt, (lx, ly)) in core_labels.items():
        ax.text(
            lx,
            ly,
            txt,
            color="#e0f2fe",
            fontsize=8.5,
            fontweight="bold",
            ha="center",
            va="center",
            zorder=8,
            path_effects=outline,
        )

    # Secondary core subtle labels
    ax.text(312800, 5051450, "Boisé-Pierre-\nDansereau", color="#cbd5e1", fontsize=7.0, ha="center", va="center", zorder=7, path_effects=outline)
    ax.text(311450, 5046050, "Boisé-Du\nTremblay", color="#cbd5e1", fontsize=7.0, ha="center", va="center", zorder=7, path_effects=outline)

    # Label major highways
    ax.text(321800, 5050200, "A-20", color="#ffffff", fontsize=7.5, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.2", facecolor="#1e293b", edgecolor="#94a3b8", lw=0.8), zorder=7)
    ax.text(321000, 5043600, "R-116", color="#e2e8f0", fontsize=7.2, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="#1e293b", edgecolor="#64748b", lw=0.7), zorder=7)

    # Plot 5 circled Priority Intervention Sites (A-E)
    for s in PRIORITY_SITES:
        circ = mpatches.Circle(
            (s["x"], s["y"]),
            radius=s["radius"],
            facecolor="none",
            edgecolor=s["color"],
            linewidth=2.0,
            linestyle="--",
            zorder=9,
        )
        ax.add_patch(circ)
        ax.scatter([s["x"]], [s["y"]], color=s["color"], edgecolor="#0d1117", s=45, zorder=10)
        ax.annotate(
            s["label"],
            xy=(s["x"], s["y"]),
            xytext=(s["x"] + s["dx"], s["y"] + s["dy"]),
            color=s["color"],
            fontsize=7.8,
            fontweight="bold",
            ha="center",
            va="center",
            zorder=11,
            path_effects=outline,
            arrowprops=dict(arrowstyle="->", color=s["color"], lw=1.2, shrinkA=2, shrinkB=6),
        )

    # Scale bar (5 km)
    sb_x0, sb_y0 = bounds.left + 1200, bounds.bottom + 900
    ax.plot([sb_x0, sb_x0 + 5000], [sb_y0, sb_y0], color="#f8fafc", linewidth=3.0, zorder=10)
    ax.plot([sb_x0, sb_x0], [sb_y0 - 180, sb_y0 + 180], color="#f8fafc", linewidth=1.8, zorder=10)
    ax.plot([sb_x0 + 5000, sb_x0 + 5000], [sb_y0 - 180, sb_y0 + 180], color="#f8fafc", linewidth=1.8, zorder=10)
    ax.text(sb_x0 + 2500, sb_y0 + 350, "5 km", color="#f8fafc", fontsize=8.5, fontweight="bold", ha="center", zorder=10, path_effects=outline)

    # North arrow
    na_x, na_y = bounds.right - 1300, bounds.top - 1800
    ax.annotate(
        "N",
        xy=(na_x, na_y + 900),
        xytext=(na_x, na_y - 250),
        color="#f8fafc",
        fontsize=11,
        fontweight="bold",
        ha="center",
        va="center",
        zorder=10,
        path_effects=outline,
        arrowprops=dict(arrowstyle="-|>", color="#f8fafc", lw=2.0),
    )

    # Sensitivity validation callout box (bottom-right)
    stats_txt = (
        "Model Robustness (3 Scenarios)\n"
        "• Spearman ρ = 0.990 – 0.999\n"
        "• Consensus Top-5% Overlap = 87.7%\n"
        "• Effective Resistance = 70.6 Ω\n"
        "• Grid: 30 m × 30 m (EPSG:32188)"
    )
    ax.text(
        bounds.right - 600,
        bounds.bottom + 650,
        stats_txt,
        color="#e2e8f0",
        fontsize=7.6,
        ha="right",
        va="bottom",
        zorder=11,
        bbox=dict(boxstyle="round,pad=0.45", facecolor="#0f172a", edgecolor="#475569", alpha=0.90, lw=1.0),
    )

    # Legend (top-left)
    legend_handles = [
        mpatches.Patch(facecolor="#0f172a", edgecolor="#38bdf8", lw=1.8, label="Focal Cores (MSB & MSH)"),
        mpatches.Patch(facecolor="#1e293b", edgecolor="#94a3b8", lw=1.0, label="Secondary Protected Cores (>=50 ha)"),
        mpatches.Patch(facecolor="none", edgecolor="#00e676", lw=1.8, ls="--", label="Priority Unprotected Woodlots (A, E)"),
        mpatches.Patch(facecolor="none", edgecolor="#ffea00", lw=1.8, ls="--", label="Priority Highway/Road Crossings (B, C, D)"),
    ]
    leg = ax.legend(
        handles=legend_handles,
        loc="upper left",
        facecolor="#0f172a",
        edgecolor="#475569",
        labelcolor="#f1f5f9",
        fontsize=7.6,
        framealpha=0.90,
    )
    leg.set_zorder(12)

    # Colorbar
    cbar = fig.colorbar(im, ax=ax, shrink=0.80, pad=0.015)
    cbar.set_label("Normalized Cumulative Current Density (0–1, 99.2% stretch)", color="#e2e8f0", fontsize=8.8)
    cbar.ax.yaxis.set_tick_params(color="#94a3b8", labelcolor="#cbd5e1", labelsize=8)

    ax.set_xlim(bounds.left, bounds.right)
    ax.set_ylim(bounds.bottom, bounds.top)
    ax.set_title(
        "Ecological Connectivity & Priority Conservation Sites: Mont-Saint-Bruno to Mont-Saint-Hilaire",
        color="#f8fafc",
        fontsize=13.5,
        fontweight="bold",
        pad=12,
    )
    ax.set_xlabel("Easting (m, NAD83 / MTM Zone 8 — EPSG:32188)", color="#cbd5e1", fontsize=8.8)
    ax.set_ylabel("Northing (m, EPSG:32188)", color="#cbd5e1", fontsize=8.8)
    ax.tick_params(colors="#94a3b8", labelsize=8)
    for spine in ax.spines.values():
        spine.set_edgecolor("#334155")

    fig.text(
        0.01,
        0.01,
        "Data: Données Québec (CC-BY 4.0) — Utilisation du territoire 2020 (MELCCFP), Registre des aires protégées (MELCCFP), AQréseau (MRNF). Solver: Circuitscape.jl v6.2.1 (8-neighbor pairwise).",
        color="#94a3b8",
        fontsize=7.2,
    )

    out_png = DOCS_DIR / "executive_connectivity_map.png"
    fig.tight_layout(rect=[0, 0.025, 1, 1])
    fig.savefig(out_png, dpi=300, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Saved executive map -> {out_png.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
