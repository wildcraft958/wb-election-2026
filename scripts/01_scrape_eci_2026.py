"""Scrape ECI 2026 West Bengal Assembly results.

Pulls candidate-wise pages for AC 001-293 (skips 144 Falta until repoll).
Output: data/raw/eci_2026/raw_candidates_2026.csv
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _utils import DATA_RAW, acs_to_skip, safe_int

BASE = "https://results.eci.gov.in/ResultAcGenMay2026/"
RAW_DIR = DATA_RAW / "eci_2026"
HTML_DIR = RAW_DIR / "html"
OUT_CSV = RAW_DIR / "raw_candidates_2026.csv"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; portfolio-research-bot; "
        "academic election analysis)"
    ),
    "Accept": "text/html,application/xhtml+xml",
}


def fetch(url: str, cache_path: Path) -> str:
    if cache_path.exists():
        return cache_path.read_text(encoding="utf-8", errors="replace")
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    cache_path.write_text(r.text, encoding="utf-8")
    return r.text


def parse_ac_page(html: str, ac_no: int) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    heading = soup.find(["h1", "h2", "h3"])
    ac_name = heading.get_text(strip=True) if heading else ""
    if " - " in ac_name:
        ac_name = ac_name.split(" - ", 1)[-1]

    total_electors = 0
    for el in soup.find_all(string=True):
        text = str(el)
        if "Total Electors" in text:
            for token in text.split():
                t = token.replace(",", "")
                if t.isdigit():
                    total_electors = int(t)
                    break
            if total_electors:
                break

    rows = []
    for table in soup.find_all("table"):
        headers = [th.get_text(strip=True).lower() for th in table.find_all("th")]
        if not any("candidate" in h or "name" in h for h in headers):
            continue
        for tr in table.find_all("tr")[1:]:
            cols = [td.get_text(strip=True) for td in tr.find_all("td")]
            if len(cols) < 3:
                continue
            rows.append({
                "ac_no": ac_no,
                "ac_name": ac_name,
                "candidate_name": cols[0] if len(cols) > 0 else "",
                "party": cols[1] if len(cols) > 1 else "",
                "votes": safe_int(cols[2] if len(cols) > 2 else 0),
                "total_electors": total_electors,
            })
        if rows:
            break
    return rows


def main() -> None:
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    skip = set(acs_to_skip())
    targets = [n for n in range(1, 295) if n not in skip]

    all_rows: list[dict] = []
    for ac in tqdm(targets, desc="ECI 2026"):
        url = f"{BASE}candidateswise-S25{ac:03d}.htm"
        cache = HTML_DIR / f"S25{ac:03d}.htm"
        try:
            html = fetch(url, cache)
        except requests.HTTPError as e:
            print(f"  ! AC {ac}: HTTP {e.response.status_code}")
            continue
        rows = parse_ac_page(html, ac)
        if not rows:
            print(f"  ! AC {ac}: no candidate rows parsed")
        all_rows.extend(rows)
        time.sleep(0.5)

    df = pd.DataFrame(all_rows)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False)
    print(f"\nWrote {len(df):,} candidate rows across {df['ac_no'].nunique()} ACs -> {OUT_CSV}")


if __name__ == "__main__":
    main()
