"""Fallback ECI 2026 results scraper: parse Wikipedia 2026 WB Assembly page.

Used when results.eci.gov.in is unreachable from the runtime (Akamai 403).
Wikipedia table 17 contains: District, AC No, AC Name, Winner candidate+
party+votes+%, Runner Up candidate+party+votes+%, Margin, Margin%.

Output: data/raw/eci_2026/raw_candidates_2026.csv
   in the same schema 01_scrape_eci_2026.py would emit.
"""

from __future__ import annotations

import gzip
import sys
import urllib.request
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _utils import DATA_RAW, normalize_party, safe_int

WIKI_URL = "https://en.wikipedia.org/wiki/2026_West_Bengal_Legislative_Assembly_election"
HTML_CACHE = DATA_RAW / "eci_2026" / "wikipedia_2026.html"
OUT_CSV = DATA_RAW / "eci_2026" / "raw_candidates_2026.csv"

PARTY_NORM_OVERRIDES = {
    "BJP": "Bharatiya Janata Party",
    "AITC": "All India Trinamool Congress",
    "INC": "Indian National Congress",
    "CPI(M)": "Communist Party of India (Marxist)",
    "CPM": "Communist Party of India (Marxist)",
    "ISF": "Indian Secular Front",
    "AISF": "Indian Secular Front",
    "AJUP": "Aam Janata Unnayan Party",
}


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


def find_results_table(soup: BeautifulSoup):
    """Pick the wikitable whose top header has 'Winner' and 'Runner Up'."""
    for t in soup.find_all("table", class_="wikitable"):
        first_row = t.find("tr")
        if not first_row:
            continue
        headers = " ".join(c.get_text(" ", strip=True).lower() for c in first_row.find_all(["th", "td"]))
        if "winner" in headers and ("runner" in headers and "up" in headers):
            return t
    return None


def normalize(party_text: str) -> str:
    p = party_text.strip()
    if not p:
        return ""
    return PARTY_NORM_OVERRIDES.get(p, p)


def parse_results_table(table) -> list[dict]:
    """Layout (column-by-column with rowspan-tracked district):
        district | no | name | win_cand | win_flag | win_party | win_votes |
        win_pct | run_cand | run_flag | run_party | run_votes | run_pct | margin | margin_pct
    The first AC in each district has a leading district cell with rowspan=N;
    the next N-1 rows lack that cell, shifting everything left by 1.
    """
    rows_raw = table.find_all("tr")
    data_rows = rows_raw[2:]  # skip the two header rows
    out: list[dict] = []
    pending_district = ""
    pending_count = 0  # remaining rows still under the most recent district

    for tr in data_rows:
        tds = tr.find_all(["th", "td"])
        cells = [td.get_text(" ", strip=True) for td in tds]
        if len(cells) < 13:
            continue

        if pending_count == 0:
            # this row carries the district cell
            district_td = tds[0]
            district = cells[0]
            try:
                pending_count = int(district_td.get("rowspan") or "1")
            except ValueError:
                pending_count = 1
            pending_district = district
            offset = 1
        else:
            district = pending_district
            offset = 0
        pending_count -= 1

        try:
            ac_no = int(cells[offset + 0])
        except (ValueError, IndexError):
            continue

        ac_name = cells[offset + 1]
        win_cand = cells[offset + 2]
        win_party = cells[offset + 4]
        win_votes = safe_int(cells[offset + 5])
        win_pct_str = cells[offset + 6].replace("%", "").strip()
        run_cand = cells[offset + 7]
        run_party = cells[offset + 9]
        run_votes = safe_int(cells[offset + 10])

        try:
            win_pct = float(win_pct_str)
        except ValueError:
            win_pct = 0.0
        total_votes_polled = int(round(win_votes / (win_pct / 100))) if win_pct > 0 else win_votes + run_votes
        third_plus_votes = max(0, total_votes_polled - win_votes - run_votes)

        out.append({
            "ac_no": ac_no, "ac_name": ac_name, "district": district,
            "candidate_name": win_cand,
            "party": normalize(win_party),
            "votes": win_votes,
            "total_electors": 0,
            "total_votes_polled": total_votes_polled,
            "rank": 1,
        })
        out.append({
            "ac_no": ac_no, "ac_name": ac_name, "district": district,
            "candidate_name": run_cand,
            "party": normalize(run_party),
            "votes": run_votes,
            "total_electors": 0,
            "total_votes_polled": total_votes_polled,
            "rank": 2,
        })
        # Synthesize a single "OTHER" row that aggregates 3rd+ place votes
        if third_plus_votes > 0:
            out.append({
                "ac_no": ac_no, "ac_name": ac_name, "district": district,
                "candidate_name": "Others (3rd place onwards)",
                "party": "Others",
                "votes": third_plus_votes,
                "total_electors": 0,
                "total_votes_polled": total_votes_polled,
                "rank": 3,
            })
    return out


def main() -> None:
    print("Fetching Wikipedia page...")
    html = fetch_wiki()
    soup = BeautifulSoup(html, "lxml")

    table = find_results_table(soup)
    if table is None:
        raise RuntimeError("Could not locate results-by-constituency wikitable.")

    rows = parse_results_table(table)
    if not rows:
        raise RuntimeError("Parsed 0 rows from results table; markup may have changed.")

    df = pd.DataFrame(rows)
    df["party_canonical"] = df["party"].apply(normalize_party)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False)
    print(f"Wrote {len(df):,} rows ({df['ac_no'].nunique()} ACs) -> {OUT_CSV}")
    print(f"Winners: {df[df['rank']==1]['party_canonical'].value_counts().to_dict()}")


if __name__ == "__main__":
    main()
