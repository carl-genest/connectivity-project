---
title: "Ecological Connectivity Conservation Brief: Mont-Saint-Bruno to Mont-Saint-Hilaire"
subtitle: "Identifying Priority Wildlife Crossings and Unprotected Woodlot Stepping Stones Across the Richelieu Valley"
date: "2026-12-01"
format:
  pdf:
    geometry: margin=0.75in
    fontsize: 10pt
  html:
    toc: false
---

# Ecological Connectivity Conservation Brief
**Mont-Saint-Bruno to Mont-Saint-Hilaire (Montérégie, Québec)**  
*Decision-Support Summary for Private-Land Stewardship (Conservation Volontaire) & Municipal Corridor Planning*

---

## 1. Executive Summary & Conservation Context

**Parc national du Mont-Saint-Bruno** (822 ha main massif) and **Mont-Saint-Hilaire / Réserve naturelle Gault** (1,074 ha contiguous protected complex) are two flagship biodiversity cores of the Greater Montreal Greenbelt (*Trame verte et bleue*). Separated by ~12 km across the peri-urban Richelieu River valley, the intervening matrix is dominated by intensive row-crop agriculture (**54.4%**) and urban/transport infrastructure (**28.7%**), leaving only **13.6%** forest cover.

Using open provincial datasets (Données Québec, CC-BY 4.0) and electrical circuit theory (`Circuitscape.jl`), we modeled dispersal probability for a forest-dependent, dispersal-limited mammal proxy (Fisher, *Pekania pennanti*) at **30 m × 30 m** resolution (`EPSG:32188`) to answer two operational questions:
1. **Where are the most critical dispersal bottlenecks** across **Autoroute 20**, **Route 116**, and **Route 133**?
2. **Which unprotected woodlots** offer the highest conservation return on investment for private-land stewardship (*conservation volontaire*)?

![Executive Connectivity Map](executive_connectivity_map.png)

---

## 2. Methodology & Model Robustness

- **Spatial Domain:** 364.5 km² (`436 × 929` pixels at 30 m, `EPSG:32188`), buffered 4.5 km around Mont-Saint-Bruno and Mont-Saint-Hilaire to minimize boundary artifacts.
- **Resistance Surface (`config/resistance_map.csv`):** All 23 official MELCCFP `CODE_RCL_A` land-cover classes (*Utilisation du territoire 2020*) mapped to literature-informed resistance costs (`1–1000`; Albert et al. 2017; Koen et al. 2012; LaPoint et al. 2013; Bowman et al. 2020). AQréseau road classes were queried via GeoPackage SQL and burned in ascending cost order (`local: 150`, `arterial: 400`, `highway: 1000`) with `all_touched=True` to prevent diagonal current leaks under 8-neighbor connectivity.
- **Focal Conservation Cores:** Protected areas (*Registre des aires protégées*, `AP_REG_S`) were dissolved into contiguous cores (`>= 50 ha`) to merge overlapping designations at Mont-Saint-Hilaire. We ran both a 5-core regional network and an isolated 2-node Mont-Saint-Bruno ↔ Mont-Saint-Hilaire pairwise solve (`cg+amg` solver, 8-neighbor connectivity).
- **Sensitivity Validation (3 Resistance Scenarios):** Corridor geometry proved highly stable across `baseline`, `barrier_heavy` (+25–50% barrier penalties), and `ag_permissive` (-50% agricultural resistance):

| Scenario Comparison | Spearman Rank Correlation ($\rho$) | Top-5% Pinch-Point Overlap | Jaccard Index |
| :--- | :---: | :---: | :---: |
| `baseline` vs `barrier_heavy` | **0.9992** | **97.4%** | `0.949` |
| `baseline` vs `ag_permissive` | **0.9901** | **89.9%** | `0.816` |
| `barrier_heavy` vs `ag_permissive` | **0.9876** | **87.9%** | `0.784` |

**87.7%** (**1,503.5 ha**) of the baseline top-5% pinch-point zone remained in the top 5% under *all three* scenarios, confirming that priority sites are driven by landscape geometry rather than parameter uncertainty.

---

## 3. Priority Intervention Sites (Sites A–E)

Circuit modeling resolved **two primary dispersal arcs** across the Richelieu River valley: a **southern arc** linking Mont-Saint-Bruno through Saint-Basile-le-Grand, Route 116, the Richelieu River, and Otterburn Park into the south flank of Mont-Saint-Hilaire; and a **northern arc** crossing **Autoroute 20** and **Route 116** north of Beloeil/Mont-Saint-Hilaire.

| Site | Location & Feature | Coordinates (WGS84) | Model Signal | Recommended Conservation Action |
| :---: | :--- | :---: | :--- | :--- |
| **A** | **SW Mont-Saint-Hilaire Unprotected Woodlots** (Otterburn Park / Saint-Mathias) | `45.5249°N, 73.1790°W` | **222 ha** combined unprotected forest (Rank #1 woodlot: 102.2 ha, peak norm. current = `1.00`) | **Tier-1 *Conservation volontaire*:** Prioritize landowner outreach for conservation easements (*servitudes de conservation*) or municipal greenbelt acquisition. |
| **B** | **Route 116 North Crossing** (*Boul. Laurier / Sir-Wilfrid-Laurier*) | `45.5862°N, 73.1360°W` | **Rank #1–2 road crossing** (432 m pinch zone; flanked by 15.2 ha unprotected woodlots) | **Road-Mitigation + Buffer:** Audit existing culverts for terrestrial wildlife passage; protect adjacent woodlot entry/exit funnels; install directional fencing. |
| **C** | **Route 116 Central Crossing** (Saint-Basile-le-Grand / McMasterville) | `45.5425°N, 73.2435°W` | **Rank #4–5 road crossing** (303 m pinch zone across central Richelieu Valley) | **Municipal & MTMD Coordination:** Protect remaining hedgerow/riparian buffers on both sides of Route 116; evaluate wildlife-crossing signage and culvert retrofits. |
| **D** | **Autoroute 20 Northern Crossings** (Beloeil / Saint-Mathieu-de-Beloeil) | `45.5944°N, 73.1930°W` | **Rank #6, #8, #10 highway crossings** (600 m combined pinch zone; paired with 21.9 ha woodlot) | **Highway Permeability Audit:** Inspect existing A-20 underpasses/stream culverts for dry-ledge retrofit feasibility and connect to northern stepping-stone woodlots. |
| **E** | **Route 133 (*Ch. des Patriotes*) & Southern Stepping-Stone Woodlots** | `45.4941°N, 73.2559°W` | **Rank #3 road crossing** (328 m) + **63.5 ha** unprotected woodlots (Ranks #5, #6, #8) | **Riparian & Agricultural Stewardship:** Establish riparian woody buffers along Richelieu tributaries and incentivize agroforestry/windbreaks between woodlots. |

---

## 4. Recommended Implementation Roadmap

1. **Immediate Landowner Outreach (0–6 Months):** Overlay **Site A** (`outputs/msb_msh_direct_priority_woodlots.gpkg`) with municipal cadastral parcels (*Rôle d'évaluation foncière*) to identify top private landowners for voluntary stewardship (*conservation volontaire*) and conservation easements.
2. **Field Validation & Culvert Inventory (6–12 Months):** Conduct targeted field walks and roadkill/camera-trap verification at **Sites B, C, and D** (`outputs/msb_msh_direct_priority_road_crossings.gpkg`) to catalog existing drainage structures under Route 116 and Autoroute 20.
3. **Municipal Planning Integration:** Share the consensus pinch-point layer (`outputs/consensus_top5_pinch_points.gpkg`) with MRC de La Vallée-du-Richelieu and Agglomération de Longueuil planners to inform *Plan régional des milieux humides et hydriques (PRMHH)* and ecological corridor bylaws.

---

## 5. QGIS 3.44 LTR Cartographic Layer Guide
To reproduce or customize the executive map interactively in **QGIS**:
1. Load `outputs/msb_msh_direct_curmap_norm.tif` → Symbology: *Singleband pseudocolor* (`Inferno`), Min `0.0`, Max `99%` cumulative count cut.
2. Load `data/processed/focal_cores.gpkg` → Dark fill with cyan (`#38bdf8`) 2 pt outline.
3. Load `outputs/msb_msh_direct_priority_woodlots.gpkg` and `outputs/msb_msh_direct_priority_road_crossings.gpkg` → Highlight top-ranked polygons/segments with bright green (`#00e676`) and yellow (`#ffea00`) outlines.
4. Load `outputs/consensus_top5_pinch_points.gpkg` → Semi-transparent hatched overlay to demonstrate 3-scenario corridor stability.
