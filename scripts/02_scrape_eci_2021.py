"""Scrape ECI 2021 West Bengal Assembly results (baseline for swing analysis).

Same structure as 01_ but pointing at the 2021 archive. AC numbering matches
2026 (294 ACs) - Falta repolls are not relevant here.
Output: data/raw/eci_2021/raw_candidates_2021.csv
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd
import requests
from tqdm import tqdm

sys.path.insert(0, str(Path(__file__).resolve().parent))
import importlib.util

_spec = importlib.util.spec_from_file_location(
    "scrape_2026",
    Path(__file__).resolve().parent / "01_scrape_eci_2026.py",
)
assert _spec and _spec.loader
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
fetch = _mod.fetch
parse_ac_page = _mod.parse_ac_page

from _utils import DATA_RAW

BASE = "https://results.eci.gov.in/Result2021/"
RAW_DIR = DATA_RAW / "eci_2021"
HTML_DIR = RAW_DIR / "html"
OUT_CSV = RAW_DIR / "raw_candidates_2021.csv"


def main() -> None:
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    targets = list(range(1, 295))

    all_rows: list[dict] = []
    for ac in tqdm(targets, desc="ECI 2021"):
        url = f"{BASE}candidateswise-S25{ac:03d}.htm"
        cache = HTML_DIR / f"S25{ac:03d}.htm"
        try:
            html = fetch(url, cache)
        except requests.HTTPError as e:
            print(f"  ! AC {ac}: HTTP {e.response.status_code}")
            continue
        rows = parse_ac_page(html, ac)
        for r in rows:
            r["year"] = 2021
        all_rows.extend(rows)
        time.sleep(0.5)

    df = pd.DataFrame(all_rows)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False)
    print(f"\nWrote {len(df):,} candidate rows across {df['ac_no'].nunique()} ACs -> {OUT_CSV}")


if __name__ == "__main__":
    main()
