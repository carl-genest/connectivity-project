#!/usr/bin/env bash
set -euo pipefail

# Download required Données Québec open datasets (CC-BY 4.0) into data/raw/
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RAW_DIR="${SCRIPT_DIR}/../data/raw"
mkdir -p "${RAW_DIR}"

PYTHON_BIN="${PYTHON_BIN:-$HOME/miniforge3/envs/connectivity/bin/python}"

download_and_extract() {
  local url="$1"
  local filename="$2"
  local extract_dir="$3"
  local dest="${RAW_DIR}/${filename}"

  if [ ! -f "${dest}" ]; then
    echo "Downloading ${filename}..."
    curl -fL --retry 3 -C - -o "${dest}" "${url}"
  else
    echo "Already downloaded: ${filename}"
  fi

  if [ -n "${extract_dir}" ]; then
    local target="${RAW_DIR}/${extract_dir}"
    if [ ! -d "${target}" ] || [ -z "$(ls -A "${target}" 2>/dev/null)" ]; then
      echo "Extracting ${filename} -> data/raw/${extract_dir}/..."
      mkdir -p "${target}"
      "${PYTHON_BIN}" -m zipfile -e "${dest}" "${target}"
    else
      echo "Already extracted: data/raw/${extract_dir}/"
    fi
  fi
}

# 1. Protected Cores: Registre des aires protégées et des AMCE (GPKG)
download_and_extract \
  "https://stqc380donopppdtce01.blob.core.windows.net/donnees-ouvertes/Registre_aires_protegees/registre_aires_prot_GPKG.zip" \
  "registre_aires_prot_GPKG.zip" \
  "aires_protegees"

# 2. Road Network: AQréseau (GPKG)
download_and_extract \
  "https://diffusion.mern.gouv.qc.ca/Diffusion/RGQ/Vectoriel/Carte_Topo/Local/AQReseau/OGC(GPKG)/AQreseau_GPKG.zip" \
  "AQreseau_GPKG.zip" \
  "aqreseau"

# 3. Land Cover Methodology & Codebook PDF (2020)
download_and_extract \
  "https://stqc380donopppdtce01.blob.core.windows.net/donnees-ouvertes/Utilisation_territoire/Utilisation_territoire_MELCCFP_2020.pdf" \
  "Utilisation_territoire_MELCCFP_2020.pdf" \
  ""

# 4. Land Cover: Utilisation du territoire 2020 (GeoTIFF, ~2.3 GB)
download_and_extract \
  "https://stqc380donopppdtce01.blob.core.windows.net/donnees-ouvertes/Utilisation_territoire/utilisation_territoire_2020.zip" \
  "utilisation_territoire_2020.zip" \
  "utilisation_territoire_2020"

echo "All Données Québec datasets are ready in ${RAW_DIR}."
