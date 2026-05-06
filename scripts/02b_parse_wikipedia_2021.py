"""Fallback ECI 2021 baseline scraper: parse Wikipedia 2021 WB Assembly page.

Mirror of 01b_parse_wikipedia_2026.py for the 2021 baseline. Used when
results.eci.gov.in is unreachable.

Output: data/raw/eci_2021/raw_candidates_2021.csv
"""

from __future__ import annotations

import sys
import urllib.request
import gzip
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _utils import DATA_RAW, normalize_party

# Reuse parser from the 2026 sibling
import importlib.util

_spec = importlib.util.spec_from_file_location(
    "wiki_2026",
    Path(__file__).resolve().parent / "01b_parse_wikipedia_2026.py",
)
assert _spec and _spec.loader
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
find_results_table = _mod.find_results_table
parse_results_table = _mod.parse_results_table

WIKI_URL = "https://en.wikipedia.org/wiki/2021_West_Bengal_Legislative_Assembly_election"
HTML_CACHE = DATA_RAW / "eci_2021" / "wikipedia_2021.html"
OUT_CSV = DATA_RAW / "eci_2021" / "raw_candidates_2021.csv"


def fetch_wiki() -> str:
    HTML_CACHE.parent.mkdir(parents=True, exist_ok=True)
    if HTML_CACHE.exists():
        return HTML_CACHE.read_text(encoding="utf-8")
    req = urllib.request.Request(
        WIKI_URL,
        headers={"User-Agent": "Mozilla/5.0 (research-bot)", "Accept-Encoding": "gzip"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
    text = body.decode("utf-8", errors="replace")
    HTML_CACHE.write_text(text, encoding="utf-8")
    return text


def main() -> None:
    print("Fetching 2021 Wikipedia page...")
    html = fetch_wiki()
    soup = BeautifulSoup(html, "lxml")
    table = find_results_table(soup)
    if table is None:
        raise RuntimeError("Could not locate 2021 results-by-constituency wikitable.")
    rows = parse_results_table(table)
    if not rows:
        raise RuntimeError("Parsed 0 rows from 2021 results table.")

    df = pd.DataFrame(rows)
    df["party_canonical"] = df["party"].apply(normalize_party)
    df["year"] = 2021
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False)
    print(f"Wrote {len(df):,} rows ({df['ac_no'].nunique()} ACs) -> {OUT_CSV}")
    print(f"Winners: {df[df['rank']==1]['party_canonical'].value_counts().to_dict()}")


if __name__ == "__main__":
    main()
