# Laboratory Logbook — Landscape Connectivity Modeling (Mont-Saint-Bruno to Mont-Saint-Hilaire)

Chronological record of technical decisions, methodological choices, dataset findings, and pipeline validation milestones.

---

## 2026-12-01

### 1. Project Initialization & Repository Structure
- **Progress:** Initialized Git repository on `main`, established standard research directory layout (`data/raw`, `data/processed`, `config`, `scripts`, `outputs`, `docs`), added `.gitignore` (excluding raw multi-gigabyte rasters and regenerated outputs), `.gitattributes` (enforcing `LF` line endings), and starter `README.md`.
- **Decision:** Keep generated rasters (`data/processed/*`, `outputs/*`) out of version control while versioning all configuration tables, SQL queries, and processing scripts so the entire workflow remains lightweight and 100% reproducible.

### 2. Compute Environment & WSL 2 (Ubuntu) Architecture Decision
- **Finding:** Native Windows 11 **Smart App Control** blocked unsigned compiled `.dll` files required by both Julia (`Circuitscape.jl` precompiled artifacts and `libtbbmalloc.dll`) and conda-forge geospatial wheels (`rasterio`/`GDAL`, `libssh2.dll`).
- **Decision:** Adopted **WSL 2 (Ubuntu / Bash)** for all Python and Julia computation while retaining **QGIS 3.44 LTR** natively on Windows for visual QA and final cartography. This resolves the OS policy block without weakening Windows security and aligns with standard Linux/macOS Bash research workflows.
- **Verified Toolchain (WSL 2):**
  - Python `3.12` via Miniforge3 (`connectivity` env): `rasterio 1.5.2`, `geopandas 1.2.0`, `numpy`, `pandas`, `scipy`, `matplotlib`, `jupyter`.
  - Julia `1.13.4` (via `juliaup`) with `Circuitscape.jl v6.2.1` (84 dependencies precompiled; `using Circuitscape` verified).

### 3. Open Data Acquisition & Schema Inspection (Données Québec, CC-BY 4.0)
- **Progress:** Queried the Données Québec CKAN API and authored reproducible download script `scripts/download_data.sh`. Downloaded and extracted all required layers into `data/raw/`:
  1. **Land Cover:** *Utilisation du territoire 2020* (`utilisation_territoire_2020.tif`, `EPSG:32198`, 10 m × 10 m native resolution, `int16`, 1.98 GB) + official lookup table (`utilisation_territoire_2020.csv`) and methodology PDF.
  2. **Protected Cores:** *Registre des aires protégées et des AMCE* (`registre_aires_prot.gpkg`, layer `AP_REG_S`, `EPSG:32198`, 5,611 features).
  3. **Road Network:** *AQréseau* (`AQreseau.gpkg`, layer `AQ_ROUTES`, `EPSG:3798`, 506,931 segments).
- **Findings:**
  - `utilisation_territoire_2020.csv` provides official hierarchical reclassification codes (`CODE_RCL_A`, 23 standardized classes), cleanly collapsing 161 detailed study-area pixel codes without unmapped classes.
  - Landscape composition across the study area: ~54.4% agriculture (40.1% wide-row corn/soy, 8.0% hay/pasture, 4.0% cereals, 2.3% other), 28.7% urban/developed, ~13.6% forest (mixed 8.0%, coniferous 4.6%, deciduous 1.0%), 1.6% water (Richelieu River & waterbodies), and 1.6% fallow/wetland/other.
  - `AQ_ROUTES` road hierarchy (`ClsRte`) inside the study area comprises 8,664 segments across `Autoroute` (376), `Nationale` (337), `Régionale` (154), `Artère` (690), `Collectrice` / `Collectrice municipale` (859), `Locale` (6,202), and `Sans classe` (46).

### 4. Study Area Delineation & Protected Core Dissolution
- **Method:** Anchored `data/raw/study_area.gpkg` (`EPSG:32188`) on official `MACODE` records for Parc national du Mont-Saint-Bruno (`128`) and Mont-Saint-Hilaire / Réserve naturelle Gault (`4825`, `35`), buffered by 4.5 km on all sides to minimize Circuitscape edge effects and snapped to an exact 30.0 m grid.
- **Resulting Extent:** `27.87 km × 13.08 km` (**364.5 km²**, `436 rows × 929 cols` at 30 m).
- **Finding & Methodological Decision:** Two major designations at Mont-Saint-Hilaire (*Refuge d'oiseaux migrateurs*, 983.5 ha, and *Réserve naturelle Gault-de-l'Université-McGill*, 970.5 ha) overlap spatially. To avoid duplicate overlapping focal nodes, `scripts/preprocess.py` dissolves overlapping/touching protected polygons into single contiguous conservation cores before filtering to `>= 50 ha`.

### 5. Resistance Surface Parameterization & Preprocessing Validation
- **Method:**
  - Authored `config/resistance_map.csv` mapping all 23 MELCCFP `CODE_RCL_A` classes to ecological resistance costs (`1–1000`) for a forest-interior mammal proxy (Fisher, *Pekania pennanti*) across 3 sensitivity scenarios (`baseline`, `barrier_heavy`, `ag_permissive`), citing regional and species-specific literature (Albert et al. 2017; Koen et al. 2012; LaPoint et al. 2013; Rayfield et al. 2016; Bowman et al. 2020).
  - Authored `config/circuitscape.ini` (pairwise mode, 8-neighbor connectivity, `cg+amg` solver, 4 threads, cumulative current map only).
  - Implemented `scripts/preprocess.py` using explicit GeoPackage SQL queries (`geopandas.read_file(..., sql=...)`) for road-tier extraction and protected-area loading. Roads are burned in ascending cost order (`local: 150`, `arterial: 400`, `highway: 1000`) using `all_touched=True` and `np.maximum` so lower-tier roads never reduce existing urban resistance (`600`).
- **Validation Results (Baseline Run, ~9 s):**
  - Pre-flight assertions passed: `shape=(436, 929)`, exact `30.0 m` square pixels (`EPSG:32188`), `resistance=[1.0, 1000.0]`, zero `NoData` overlaps on focal nodes.
  - Road pixels burned: `local` (42,298 px), `arterial` (8,236 px), `highway` (4,271 px).
  - 5 dissolved focal cores (`>= 50 ha`):
    1. **Node 1 (1,073.9 ha):** Mont-Saint-Hilaire / Gault-de-l'Université-McGill (+ contiguous Piémont reserves)
    2. **Node 2 (822.0 ha):** Parc national du Mont-Saint-Bruno (main massif)
    3. **Node 3 (104.5 ha):** Boisé-Pierre-Dansereau (Boucherville)
    4. **Node 4 (88.6 ha):** Mont-Saint-Bruno (detached sector)
    5. **Node 5 (74.6 ha):** Boisé-Du Tremblay
  - Exported aligned `.tif` (QGIS), `.asc` (`FORCE_CELLSIZE=TRUE` for `Circuitscape.jl`), and `focal_cores.gpkg`.

### 6. Baseline Circuitscape.jl Execution & Pinch-Point Extraction
- **Progress:** Authored `scripts/run_circuitscape.jl` (using `Circuitscape.compute` on 4 threads) and `scripts/postprocess.py` (CRS-tagged GeoTIFF exports, top-5% pinch-point extraction, SQL-backed AQréseau road-crossing intersection, unprotected stepping-stone woodlot ranking, and QA map rendering).
- **Solver Performance:** Completed all 10 pairwise AMG+CG solves across 405,044 graph nodes in **27.47 s**. *(Note: removed deprecated `max_parallel` key from `config/circuitscape.ini` as `Circuitscape.jl v6.2.1` reads thread count directly from `--threads`.)*
- **Effective Pairwise Resistance Findings (Baseline):**
  - Mont-Saint-Hilaire (Node 1) ↔ Mont-Saint-Bruno main (Node 2): **70.60 Ω**
  - Mont-Saint-Bruno main (Node 2) ↔ Mont-Saint-Bruno detached sector (Node 4): **4.21 Ω**
  - Mont-Saint-Bruno main (Node 2) ↔ Boisé-Du Tremblay (Node 5): **55.09 Ω**
  - Mont-Saint-Bruno main (Node 2) ↔ Boisé-Pierre-Dansereau (Node 3): **57.76 Ω**
  - Mont-Saint-Hilaire (Node 1) ↔ Boisé-Pierre-Dansereau (Node 3): **125.11 Ω**
- **Pinch-Point & Hotspot Findings:**
  - Matrix cumulative current (381,014 pixels): `median = 0.0072`, `p90 = 0.0255`, `p95 = 0.0347`, `p99 = 0.0847`, `max = 0.8366`.
  - Top 5% pinch-point zone (`>= 0.0347`): 19,051 pixels (**1,714.6 ha**).
  - **97 road-crossing pinch points** identified across major roads (top hotspots include *Chemin de la Savane*, *Chemin de Touraine*, *Boulevard De Montarville*, **Autoroute 20**, *Rang des Vingt-Cinq Est*, and **Autoroute 30**).
  - **96 unprotected stepping-stone woodlots (>= 1 ha)** identified within the top 5% current zone, including large unprotected forest patches of **86.1 ha**, **78.8 ha**, **73.4 ha**, and **50.5 ha** carrying high cumulative current.
  - **Visual QA & Analytical Observation:** `outputs/qa_connectivity_preview_baseline.png` clearly shows two primary dispersal pathways across the Richelieu River valley (a prominent southern corridor south of Mont-Saint-Hilaire toward Saint-Basile-le-Grand / Mont-Saint-Bruno, and a northern corridor across Autoroute 20 / Sainte-Julie). Because 4 of the 5 protected cores cluster in the west (Mont-Saint-Bruno / Boucherville), 6 of 10 pairwise solves concentrate current in the western sector; a dedicated 2-node Mont-Saint-Bruno ↔ Mont-Saint-Hilaire pairwise run (plus the 3-scenario sensitivity check) is recommended next to isolate Richelieu Valley crossings cleanly.

### 7. 3-Scenario Sensitivity Analysis & Dedicated Mont-Saint-Bruno ↔ Mont-Saint-Hilaire Corridor Isolation
- **Progress:** Authored and ran `scripts/sensitivity_analysis.py`, generating `barrier_heavy` (30.74 s) and `ag_permissive` (28.37 s) Circuitscape.jl runs, plus a dedicated 2-node `msb_msh_direct` run (13.54 s, linking Node 1 Mont-Saint-Hilaire and Node 2 Mont-Saint-Bruno directly).
- **Effective Resistance Sensitivity (Node 1 ↔ Node 2):**
  - `baseline`: **70.60 Ω** | `barrier_heavy`: **104.37 Ω** | `ag_permissive`: **44.30 Ω**
- **Corridor Stability Findings (`n = 381,014` matrix pixels):**
  - `baseline` vs `barrier_heavy`: **Spearman ρ = 0.9992**, Top-5% pinch-point overlap = **97.4%** (Jaccard = `0.949`)
  - `baseline` vs `ag_permissive`: **Spearman ρ = 0.9901**, Top-5% pinch-point overlap = **89.9%** (Jaccard = `0.816`)
  - `barrier_heavy` vs `ag_permissive`: **Spearman ρ = 0.9876**, Top-5% pinch-point overlap = **87.9%** (Jaccard = `0.784`)
  - **Consensus Top-5% Pinch-Point Zone (all 3 scenarios):** 16,705 pixels (**1,503.5 ha**, **87.7%** of baseline pinch-point area) exported to `outputs/consensus_top5_pinch_points.tif/.gpkg`, confirming strong structural robustness to resistance parameterization.
- **Dedicated Mont-Saint-Bruno ↔ Mont-Saint-Hilaire Findings (`msb_msh_direct`):**
  - Isolating the 2-node corridor eliminated western-core weighting bias and resolved two clear dispersal arcs across the Richelieu River valley: a **southern corridor** crossing **Route 116** (*Boulevard Laurier* / *Sir-Wilfrid-Laurier*) and **Route 133** (*Chemin des Patriotes*), and a **northern corridor** crossing **Autoroute 20**.
  - **44 road-crossing pinch points** ranked (`outputs/msb_msh_direct_priority_road_crossings.csv/.gpkg`), led by **Route 116** (Ranks 1, 2, 4, 5, 7), **Route 133** (Ranks 3, 9, 11), and **Autoroute 20** (Ranks 6, 8, 10).
  - **84 unprotected stepping-stone woodlots (>= 1 ha)** ranked (`outputs/msb_msh_direct_priority_woodlots.gpkg`), led by a **102.15 ha** unprotected forest complex directly northeast of Mont-Saint-Bruno (`max_cur_norm = 1.000`), followed by key **30.8 ha**, **21.9 ha**, **17.0 ha**, and **15.8 ha** woodlots along the Richelieu Valley arcs.
  - Visual QA verified via 4-panel comparison (`outputs/qa_sensitivity_comparison.png`).

### 8. Executive Cartographic Figure & 2-Page Conservation Brief
- **Progress:** Authored `scripts/make_executive_map.py` and rendered a 300 DPI publication-grade executive map (`docs/executive_connectivity_map.png`) highlighting the isolated Mont-Saint-Bruno ↔ Mont-Saint-Hilaire cumulative current surface, major highways (A-20, R-116, R-133), protected conservation cores, sensitivity validation badge, and 5 circled Priority Intervention Sites (**Sites A–E**).
- **Conservation Brief:** Authored `docs/conservation_brief.md` (Quarto PDF/HTML compatible) presenting the executive summary, methodology, 3-scenario sensitivity table ($\rho = 0.988 - 0.999$, 87.7% consensus overlap), Sites A–E with exact WGS84 coordinates and *conservation volontaire* / wildlife-crossing mitigation actions, an implementation roadmap, and a QGIS 3.44 LTR styling recipe.
- **Repository Polish:** Updated `README.md` to showcase `docs/executive_connectivity_map.png`, summarize headline results, and link directly to `docs/conservation_brief.md` and `docs/lab_logbook.md`.

### 9. French Conservation Brief (`docs/note_conservation_fr.md`)
- **Progress:** Authored a Québec-French version of the 2-page executive brief (`docs/note_conservation_fr.md`) tailored for local municipal planners and *conservation volontaire* outreach (incorporating Québec institutional and ecological terminology: *Trame verte et bleue*, *PRMHH*, *MTMD*, *servitudes de conservation*, *rôle d'évaluation foncière*) and linked it in `README.md`.

### 10. 2-Page PDF Exports (EN & FR)
- **Progress:** Added `weasyprint 70.0` and `markdown 3.11.4` to the WSL 2 `connectivity` environment and authored `scripts/export_pdfs.py` to export both briefs into exact 2-page Letter PDFs (`docs/conservation_brief.pdf` and `docs/note_conservation_fr.pdf`), visually verified for clean pagination and typography, and linked in `README.md`.
