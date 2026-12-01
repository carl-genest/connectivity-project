# Landscape Connectivity Portfolio Project: Mont-Saint-Bruno to Mont-Saint-Hilaire

## 1. Project Overview & Objective
* **Conservation Alignment:** Regional conservation organizations and municipal planners in the Montérégie / Greater Montreal Greenbelt (*Trame verte et bleue*) — private-land stewardship (*conservation volontaire*), municipal corridor planning, and biodiversity core protection.
* **Study Area:** ~300–500 km² peri-urban agricultural-forest mosaic encompassing **Parc national du Mont-Saint-Bruno**, **Réserve naturelle Gault (Mont-Saint-Hilaire)**, and the intervening Richelieu River valley.
* **Primary Question:** *Where are the critical dispersal bottlenecks for forest-dependent mammals between Mont-Saint-Bruno and Mont-Saint-Hilaire, and which unprotected woodlots and highway crossings (Autoroute 20, Route 116) offer the highest return on investment for conservation?*
* **Focal Species:** Forest-dependent, dispersal-limited terrestrial mammal (e.g., Fisher, *Pekania pennanti*, or Barred Owl as a forest-interior proxy).
* **Coordinate Reference System (CRS):** `EPSG:32188` (NAD83 / MTM Zone 8 — metric projected CRS).
* **Spatial Resolution:** 30 m × 30 m square pixels.

---

## 2. Target Environment & WSL 2 (Ubuntu) Setup
All preprocessing and modeling scripts run inside **WSL 2 (Ubuntu / Bash)** on Windows 11 for full Linux/macOS reproducibility and to avoid **Windows 11 Smart App Control** blocking unsigned compiled `.dll` files from Julia (`Circuitscape.jl`) and conda-forge (`rasterio`/GDAL). **QGIS 3.44 LTR** runs natively on Windows and reads the shared repository directly (`C:\Users\<user>\Documents\Connectivity-Project` ↔ `/mnt/c/Users/<user>/Documents/Connectivity-Project`).

### Verified Software Stack
1. **WSL 2 (Ubuntu) + Bash:** Reproducible Linux runtime (`LF` line endings enforced via `.gitattributes`).
2. **Julia `1.13.4` (via `juliaup`) & `Circuitscape.jl v6.2.1`:** Installed in `~/.juliaup` / `~/.julia` inside WSL 2.
3. **Python `3.12` via Miniforge3 (`connectivity` env):** Installed in `~/miniforge3` inside WSL 2 (`rasterio 1.5.2`, `geopandas 1.2.0`, `numpy`, `pandas`, `scipy`, `matplotlib`, `jupyter`).
4. **QGIS 3.44 LTR (Windows):** Visual QA, bounding box review, and publication-grade cartography.
5. **Quarto (Optional):** Rendering the final 2-page conservation brief to PDF/HTML.

### Installation Commands (WSL 2 Ubuntu / Bash)
```bash
# 1. Install Miniforge3 (Linux x86_64) and create the Python geospatial environment
curl -fsSL -o /tmp/Miniforge3.sh "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh"
bash /tmp/Miniforge3.sh -b -p "$HOME/miniforge3"
"$HOME/miniforge3/bin/conda" init bash
"$HOME/miniforge3/bin/mamba" create -n connectivity python=3.12 -c conda-forge \
  rasterio geopandas numpy pandas scipy matplotlib jupyter -y

# 2. Install Julia (via juliaup) and add Circuitscape.jl
curl -fsSL https://install.julialang.org | sh -s -- -y
julia -e 'using Pkg; Pkg.add("Circuitscape")'
```

---

## 3. Required Open Datasets
All datasets are free, open-license (CC-BY 4.0) layers from Données Québec.

| Layer | Dataset Name | Source Portal | Format & Size | Role in Pipeline |
| :--- | :--- | :--- | :--- | :--- |
| **Land Cover** | *Utilisation du territoire 2020* (MELCCFP) | [Données Québec](https://www.donneesquebec.ca/recherche/fr/dataset/utilisation-du-territoire) | GeoTIFF (`utilisation_territoire_2020.zip`, ~2.3 GB) | Base resistance raster (forest, crops, wetlands, water, urban). |
| **Protected Cores** | *Registre des aires protégées et des AMCE au Québec* (MELCCFP) | [Données Québec](https://www.donneesquebec.ca/recherche/fr/dataset/aires-protegees-au-quebec) | GeoPackage (`.gpkg`, ~52 MB) | Focal nodes (Mont-Saint-Bruno, Mont-Saint-Hilaire, private reserves). |
| **Road Network** | *AQréseau* / *Référentiel québécois du transport terrestre (RQTT)* (MRNF) | [Données Québec](https://www.donneesquebec.ca/recherche/dataset/adresses-quebec) | GeoPackage (`.gpkg`, ~80 MB) | Linear barriers rasterized by road class (Autoroute 20, Route 116, arterials, local roads). |

> **Note:** Add `data/raw/*` to `.gitignore` so multi-gigabyte provincial rasters are never committed to version control.

---

## 4. Repository Structure
```text
connectivity-portfolio/
├── data/
│   ├── raw/                  # Downloaded provincial layers + study_area.gpkg
│   └── processed/            # Clipped, aligned .asc (Circuitscape) and .tif (QGIS)
├── config/
│   ├── resistance_map.csv    # Land-cover code -> resistance cost (1 to 1000) + citations
│   └── circuitscape.ini      # Circuitscape.jl solver configuration
├── scripts/
│   ├── preprocess.py         # Clip, reproject (EPSG:32188), reclassify, burn roads, validate
│   ├── run_circuitscape.jl   # Multi-threaded Julia execution wrapper
│   └── postprocess.py        # Normalize current density & extract top 5% road pinch points
├── outputs/                  # Cumulative current maps (_cum_curmap.asc) and logs
└── docs/                     # 2-page conservation brief (PDF/Quarto) and final QGIS maps
```

---

## 5. Technical Pipeline Requirements

### Step A: Python Preprocessing (`scripts/preprocess.py`)
1. **Clip & Align:** Clip the provincial *Utilisation du territoire* raster to `study_area.gpkg` and reproject to `EPSG:32188` at exact `30.0 m` square pixel resolution (`Resampling.nearest`).
2. **Resistance Surface:** Map integer land-cover classes to ecological resistance costs (`1` to `1000`) via `config/resistance_map.csv`:
   * `1 – 5`: Mature deciduous/mixed forest and riparian corridors.
   * `20 – 50`: Shrubland, fallow fields, low-intensity pasture.
   * `100 – 300`: Row-crop agriculture, low-density rural residential.
   * `500 – 1000`: High-density urban zones and multi-lane highways.
3. **Burn Linear Barriers:** Extract road classes from the GeoPackage using explicit SQL queries (`geopandas.read_file(..., sql=...)`) and rasterize roads by class (`local: 150`, `arterial: 400`, `highway: 1000`) in ascending cost order using `all_touched=True` to prevent diagonal current leaks under 8-neighbor connectivity.
4. **Focal Nodes:** Filter qualifying protected areas / forest cores (>50 ha) via GeoPackage SQL queries and rasterize with unique positive integer IDs (`1..N`), masking out any pixels overlapping `NoData` (`-9999`).
5. **Pre-Flight Validation:** Assert all valid resistance pixels are strictly positive (`> 0`) and at least 2 focal nodes exist before exporting aligned `.asc` (AAIGrid with `FORCE_CELLSIZE=TRUE`) and `.tif` (GeoTIFF) files.

### Step B: Circuitscape Execution (`config/circuitscape.ini` & `scripts/run_circuitscape.jl`)
* **Mode:** `scenario = pairwise`, `data_type = raster`, `habitat_map_is_resistances = True`.
* **Connectivity:** 8-neighbor (`connect_four_neighbors_only = False`).
* **Solver:** `solver = cg+amg`, `parallelize = True`, `max_parallel = 4`.
* **Outputs:** `write_cur_maps = True`, `write_cum_cur_map_only = True`, `set_focal_node_currents_to_zero = True`, `set_null_currents_to_nodata = True`.
* **Execution Commands (WSL 2 / Bash):**
  ```bash
  conda activate connectivity
  python scripts/preprocess.py
  julia --threads 4 scripts/run_circuitscape.jl
  python scripts/postprocess.py
  ```

### Step C: Post-Processing & Sensitivity Analysis
* **Pinch Point Extraction:** Mask focal nodes, normalize cumulative current density, and intersect the top 5% current pixels with the road network to rank priority wildlife crossing hotspots.
* **Sensitivity Check (Optional Enhancement):** Run 3 resistance scenarios (baseline, barrier-heavy, agricultural-permissive) and compute Spearman rank correlation to verify corridor stability.

---

## 6. Final Portfolio Deliverables
1. **Reproducible GitHub Repository:** Clean Python/Julia scripts, `resistance_map.csv` with literature citations, and a clear `README.md`.
2. **Executive Cartographic Figure (QGIS):** High-resolution map displaying focal cores, cumulative current density across the matrix, and 3–5 circled **Priority Intervention Sites** (unprotected woodlots and road crossings).
3. **2-Page Conservation Brief:** Concise decision-support summary tailored for regional conservation organizations and municipal planners outlining the problem, methodology, top pinch points, and actionable landowner outreach recommendations.