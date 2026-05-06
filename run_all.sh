#!/usr/bin/env bash
# End-to-end pipeline. Stops on first failure so issues are visible.
set -euo pipefail

cd "$(dirname "$0")"
PY=.venv/bin/python

echo "==> Phase 1: ingest"
# ECI new portal is Akamai-blocked from most non-residential IPs; the 'b' variants
# pull AC-level data from Wikipedia instead. If you have a live ECI route, swap
# in scripts/01_scrape_eci_2026.py + scripts/02_scrape_eci_2021.py.
"$PY" scripts/01b_parse_wikipedia_2026.py
"$PY" scripts/02b_parse_wikipedia_2021.py
"$PY" scripts/03b_parse_wikipedia_historical.py
"$PY" scripts/04_parse_sir_pdfs.py
"$PY" scripts/04b_build_demographics.py
"$PY" scripts/05_curate_defections.py
"$PY" scripts/06_clean_and_join.py

echo "==> Phase 2-4: analyses"
for nb in notebooks/[A-L]_*.py; do
  echo "  $nb"
  "$PY" "$nb"
done

echo "==> Phase 5: carousel"
"$PY" scripts/99_build_carousel.py

echo
echo "Done."
echo "  Master CSV : data/processed/master.csv"
echo "  Findings   : data/processed/findings.json"
echo "  Carousel   : data/outputs/linkedin_carousel/bengal_2026_analysis.pdf"
echo "  Caption    : LINKEDIN_POST.md"
