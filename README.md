# Landscape Connectivity Modeling: Mont-Saint-Bruno to Mont-Saint-Hilaire

Reproducible ecological connectivity analysis modeling forest-interior mammal dispersal bottlenecks between **Parc national du Mont-Saint-Bruno** (822 ha) and **Réserve naturelle Gault / Mont-Saint-Hilaire** (1,074 ha) across the peri-urban Richelieu River valley (Montérégie, Québec).

![Executive Connectivity Map](docs/executive_connectivity_map.png)

## Key Deliverables & Documentation
- **2-Page Conservation Brief:** [English (MD)](docs/conservation_brief.md) · [English (PDF)](docs/conservation_brief.pdf) | [Français (MD)](docs/note_conservation_fr.md) · [Français (PDF)](docs/note_conservation_fr.pdf) — Decision-support summaries with priority intervention sites (A–E), WGS84 coordinates, *conservation volontaire* outreach roadmap, and QGIS styling guide.
- **[Laboratory Logbook](docs/lab_logbook.md)** — Chronological record of methodological decisions, SQL/GIS findings, solver metrics, and sensitivity results.
- **[Project Specifications](connectivity_project_specs.md)** — Full technical pipeline specifications.

## Key Findings
- **Strong Corridor Robustness:** 3-scenario sensitivity testing (`baseline`, `barrier_heavy`, `ag_permissive`) yielded **Spearman $\rho = 0.988 - 0.999$** across 381,014 matrix pixels, with **87.7%** (**1,503.5 ha**) of the baseline top-5% pinch-point zone conserved under all three scenarios.
- **Two Primary Richelieu Valley Dispersal Arcs:** Isolated 2-node modeling resolved a southern corridor crossing **Route 116** and **Route 133** (*Chemin des Patriotes*) and a northern corridor crossing **Autoroute 20** and **Route 116**.
- **Top *Conservation Volontaire* Target (Site A):** A **222 ha** unprotected woodlot complex on the southwest flank of Mont-Saint-Hilaire (led by a 102.2 ha patch carrying peak normalized current = `1.00`).

## Repository Structure

```text
.
├── config/
│   ├── resistance_map.csv          # 23 MELCCFP CODE_RCL_A classes -> 3 resistance scenarios + citations
│   └── circuitscape.ini            # Circuitscape.jl pairwise 8-neighbor cg+amg configuration
├── data/
│   ├── raw/                        # Downloaded Données Québec layers + study_area.gpkg (gitignored)
│   └── processed/                  # Aligned 30 m EPSG:32188 .asc/.tif & focal_cores.gpkg (gitignored)
├── scripts/
│   ├── download_data.sh            # Reproducible Données Québec (CC-BY 4.0) downloader
│   ├── preprocess.py               # SQL GeoPackage queries, core dissolution, road burning, validation
│   ├── run_circuitscape.jl         # Multi-threaded Circuitscape.jl execution wrapper
│   ├── postprocess.py              # Current normalization, top-5% pinch points, road & woodlot ranking
│   ├── sensitivity_analysis.py     # 3-scenario Spearman stability + isolated 2-node MSB-MSH analysis
│   └── make_executive_map.py       # 300 DPI publication-grade executive cartographic figure
├── outputs/                        # Cumulative current GeoTIFFs, pinch-point GPKGs, CSV rankings (gitignored)
└── docs/
    ├── conservation_brief.md       # 2-page decision-support brief (EN, GitHub + Quarto ready)
    ├── note_conservation_fr.md     # Note de conservation de 2 pages (FR, GitHub + Quarto ready)
    ├── executive_connectivity_map.png
    └── lab_logbook.md              # Chronological technical & methodological logbook
```

## Quickstart (Linux / macOS / Windows WSL 2)

```bash
# 1. Create Python geospatial environment (Miniforge3) & install Circuitscape.jl
mamba create -n connectivity python=3.12 -c conda-forge \
  rasterio geopandas numpy pandas scipy matplotlib jupyter -y
curl -fsSL https://install.julialang.org | sh -s -- -y
julia -e 'using Pkg; Pkg.add("Circuitscape")'

# 2. Download open Données Québec datasets (CC-BY 4.0)
bash scripts/download_data.sh

# 3. Run full pipeline
conda activate connectivity
python scripts/preprocess.py
julia --threads 4 scripts/run_circuitscape.jl
python scripts/postprocess.py
python scripts/sensitivity_analysis.py
python scripts/make_executive_map.py
```
