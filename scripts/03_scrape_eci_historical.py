"""Pull 2006/2011/2016 West Bengal AC-level results for the 5-cycle panel.

Strategy: dataful.in publishes a cleaned year+constituency dataset that mirrors
the ECI archive. If the user has a local CSV (data/raw/eci_historical/raw.csv),
this script normalizes it to the panel schema. If not, falls back to scraping
old.eci.gov.in statistical reports (manual PDF download required first).

Output: data/raw/eci_historical/panel_2006_2016.csv
   columns: ac_no, year, party, votes, total_votes_polled
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _utils import DATA_RAW, normalize_party, safe_int

RAW_DIR = DATA_RAW / "eci_historical"
SOURCE_FILES = {
    2006: RAW_DIR / "wb_2006_results.csv",
    2011: RAW_DIR / "wb_2011_results.csv",
    2016: RAW_DIR / "wb_2016_results.csv",
}
OUT_CSV = RAW_DIR / "panel_2006_2016.csv"

CANONICAL_COLS = ["ac_no", "ac_name", "candidate_name", "party", "votes", "year"]


def normalize_one_year(path: Path, year: int) -> pd.DataFrame:
    if not path.exists():
        print(f"  ! Missing source: {path} -- download from dataful.in or ECI archive")
        return pd.DataFrame({c: [] for c in CANONICAL_COLS})
    raw = pd.read_csv(path)
    cols_lower = {c.lower(): c for c in raw.columns}

    def pick(*candidates: str) -> str | None:
        for c in candidates:
            if c in cols_lower:
                return cols_lower[c]
        return None

    ac_no_col = pick("ac_no", "constituency_no", "ac no", "constituency_number")
    ac_name_col = pick("ac_name", "constituency", "constituency_name")
    cand_col = pick("candidate", "candidate_name", "name")
    party_col = pick("party", "party_name", "party_abbreviation")
    votes_col = pick("votes", "total_votes", "votes_received")

    if not all([ac_no_col, party_col, votes_col]):
        raise ValueError(
            f"Required columns missing in {path}. "
            f"Found: {raw.columns.tolist()}"
        )

    df = pd.DataFrame({
        "ac_no": raw[ac_no_col].apply(safe_int),
        "ac_name": raw[ac_name_col] if ac_name_col else "",
        "candidate_name": raw[cand_col] if cand_col else "",
        "party": raw[party_col].astype(str).map(normalize_party),
        "votes": raw[votes_col].apply(safe_int),
        "year": year,
    })
    df = df.loc[df["ac_no"] > 0].reset_index(drop=True)
    return df


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    parts = []
    for year, path in SOURCE_FILES.items():
        df = normalize_one_year(path, year)
        if not df.empty:
            print(f"  {year}: {len(df):,} rows from {path.name}")
            parts.append(df)
    if not parts:
        print(
            "\nNo historical CSVs found. Manual step:\n"
            "  1. Visit https://dataful.in/datasets/14457/ "
            "(Year+Constituency-wise WB Assembly Results)\n"
            "  2. Download CSV per year, save as wb_{year}_results.csv "
            "in data/raw/eci_historical/\n"
            "  3. Re-run this script."
        )
        return
    panel = pd.concat(parts, ignore_index=True)
    panel.to_csv(OUT_CSV, index=False)
    print(f"\nPanel rows: {len(panel):,} | years: {sorted(panel['year'].unique())}")


if __name__ == "__main__":
    main()
