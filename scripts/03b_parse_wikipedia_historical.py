"""Parse 2006/2011/2016 WB Assembly results from Wikipedia for the 5-cycle panel.

Replaces 03_scrape_eci_historical.py when dataful.in CSVs are unavailable.
Same wikitable format as 01b/02b: District (sometimes) | Constituency No+Name |
Winner (cand+party+votes+%) | Runner-up (cand+party+votes+%) | Margin.

Output: data/raw/eci_historical/panel_2006_2016.csv
   columns: ac_no, year, party, votes, total_votes, ac_name, district
"""

from __future__ import annotations

import gzip
import importlib.util
import sys
import urllib.request
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _utils import DATA_RAW, normalize_party, safe_int

_spec = importlib.util.spec_from_file_location(
    "wiki_2026",
    Path(__file__).resolve().parent / "01b_parse_wikipedia_2026.py",
)
assert _spec and _spec.loader
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
normalize = _mod.normalize

YEARS = [2006, 2011, 2016]
RAW_DIR = DATA_RAW / "eci_historical"
OUT_CSV = RAW_DIR / "panel_2006_2016.csv"


def fetch(year: int) -> str:
    cache = RAW_DIR / f"wikipedia_{year}.html"
    if cache.exists():
        return cache.read_text(encoding="utf-8")
    url = f"https://en.wikipedia.org/wiki/{year}_West_Bengal_Legislative_Assembly_election"
    req = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"}
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            body = gzip.decompress(body)
    text = body.decode("utf-8", errors="replace")
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(text, encoding="utf-8")
    return text


def find_results_table(soup: BeautifulSoup):
    for t in soup.find_all("table", class_="wikitable"):
        rows = t.find_all("tr")
        if len(rows) < 200:
            continue
        headers = " ".join(c.get_text(" ", strip=True).lower() for c in rows[0].find_all(["th", "td"]))
        sub = " ".join(c.get_text(" ", strip=True).lower() for c in rows[1].find_all(["th", "td"])) if len(rows) > 1 else ""
        if "winner" in headers and "runner" in headers and "votes" in sub and "%" in sub:
            return t
    return None


def parse_year(year: int) -> list[dict]:
    html = fetch(year)
    soup = BeautifulSoup(html, "lxml")
    table = find_results_table(soup)
    if table is None:
        raise RuntimeError(f"{year}: results-by-AC wikitable not found")

    rows_raw = table.find_all("tr")
    has_district_col = (
        rows_raw[0].find_all(["th", "td"])[0].get_text(" ", strip=True).lower().startswith("district")
    )

    out: list[dict] = []
    pending_district = ""
    pending_count = 0

    for tr in rows_raw[2:]:
        tds = tr.find_all(["th", "td"])
        cells = [td.get_text(" ", strip=True) for td in tds]
        if len(cells) < 11:
            continue

        offset = 0
        if has_district_col:
            if pending_count == 0:
                pending_district = cells[0]
                try:
                    pending_count = int(tds[0].get("rowspan") or "1")
                except ValueError:
                    pending_count = 1
                offset = 1
            else:
                offset = 0
            pending_count -= 1
        else:
            pending_district = ""

        try:
            ac_no = int(cells[offset + 0])
        except (ValueError, IndexError):
            continue
        ac_name = cells[offset + 1]

        # Some pre-2021 tables collapse party-flag column; handle both 13- and 15-cell layouts
        n = len(cells) - offset
        if n >= 13:
            win_cand = cells[offset + 2]
            win_party = cells[offset + 4] if n >= 14 else cells[offset + 3]
            votes_idx = offset + 5 if n >= 14 else offset + 4
            pct_idx = votes_idx + 1
            run_cand = cells[votes_idx + 2]
            run_party = cells[votes_idx + 4] if n >= 14 else cells[votes_idx + 3]
            run_votes_idx = (votes_idx + 5) if n >= 14 else (votes_idx + 4)
        else:
            continue

        win_votes = safe_int(cells[votes_idx])
        win_pct_str = cells[pct_idx].replace("%", "").strip()
        run_votes = safe_int(cells[run_votes_idx])
        try:
            win_pct = float(win_pct_str)
        except ValueError:
            win_pct = 0.0
        total = int(round(win_votes / (win_pct / 100))) if win_pct > 0 else win_votes + run_votes
        third_plus = max(0, total - win_votes - run_votes)

        for cand, party, votes in [
            (win_cand, win_party, win_votes),
            (run_cand, run_party, run_votes),
        ]:
            out.append({
                "ac_no": ac_no, "ac_name": ac_name, "district": pending_district,
                "candidate_name": cand,
                "party": normalize_party(normalize(party)),
                "votes": int(votes),
                "year": year,
                "total_votes": total,
            })
        if third_plus > 0:
            out.append({
                "ac_no": ac_no, "ac_name": ac_name, "district": pending_district,
                "candidate_name": "Others (3rd place onwards)",
                "party": "OTHER",
                "votes": int(third_plus),
                "year": year,
                "total_votes": total,
            })
    return out


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    parts: list[pd.DataFrame] = []
    for yr in YEARS:
        rows = parse_year(yr)
        df = pd.DataFrame(rows)
        print(f"  {yr}: {len(df):,} rows across {df['ac_no'].nunique()} ACs")
        parts.append(df)
    panel = pd.concat(parts, ignore_index=True)
    panel.to_csv(OUT_CSV, index=False)
    print(f"\nHistorical panel -> {OUT_CSV}  ({len(panel):,} rows)")
    winner_summary = (
        panel[panel.groupby(["ac_no", "year"])["votes"].rank(ascending=False) == 1]
        .groupby(["year", "party"]).size().unstack(fill_value=0)
    )
    print(winner_summary)


if __name__ == "__main__":
    main()
