"""STUB: parse Form-20 booth-level PDFs once CEO West Bengal publishes them.

As of 2026-05-06 these PDFs are not yet live. The structure below is what to
expect and is designed to be runnable as soon as the PDFs land.

Output: data/raw/form20/booth_level_2026.csv
   columns: ac_no, booth_no, total_votes, bjp_votes, aitc_votes, ...
"""

from __future__ import annotations

import glob
import re
import sys
from pathlib import Path

import pandas as pd
import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _utils import DATA_RAW, safe_int

PDF_DIR = DATA_RAW / "form20"
OUT_CSV = PDF_DIR / "booth_level_2026.csv"

PARTY_HEADER_PATTERNS = {
    "BJP": re.compile(r"\bBJP\b|Bharatiya Janata", re.I),
    "AITC": re.compile(r"\bAITC\b|Trinamool", re.I),
    "INC": re.compile(r"\bINC\b|National Congress", re.I),
    "CPM": re.compile(r"\bCPI\(M\)|CPM\b|Marxist", re.I),
    "ISF": re.compile(r"\bISF\b|Secular Front", re.I),
}


def detect_party_columns(header: list[str]) -> dict[str, int]:
    cols = {}
    for i, h in enumerate(header):
        if not h:
            continue
        for party, pat in PARTY_HEADER_PATTERNS.items():
            if pat.search(h):
                cols[party] = i
                break
    return cols


def parse_form20(pdf_path: Path, ac_no: int) -> list[dict]:
    booths: list[dict] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables() or []:
                if not table or len(table) < 2:
                    continue
                header = [str(c or "").strip() for c in table[0]]
                party_cols = detect_party_columns(header)
                if not party_cols:
                    continue

                booth_idx = 0
                total_idx = next(
                    (i for i, h in enumerate(header) if "total" in h.lower()),
                    len(header) - 1,
                )

                for row in table[1:]:
                    if not row or not row[booth_idx]:
                        continue
                    booth_label = str(row[booth_idx]).strip()
                    if not booth_label or "total" in booth_label.lower():
                        continue
                    rec = {
                        "ac_no": ac_no,
                        "booth_no": booth_label,
                        "total_votes": safe_int(row[total_idx]) if total_idx < len(row) else 0,
                    }
                    for party, idx in party_cols.items():
                        rec[f"{party.lower()}_votes"] = (
                            safe_int(row[idx]) if idx < len(row) else 0
                        )
                    booths.append(rec)
    return booths


def main() -> None:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    pdfs = sorted(glob.glob(str(PDF_DIR / "Form20_S25*.pdf")))
    if not pdfs:
        print(
            "No Form-20 PDFs in data/raw/form20/.\n"
            "These publish on ceowestbengal.wb.gov.in/Candidate/120 ~June 2026.\n"
            "Once available, save with naming Form20_S25XXX.pdf and re-run."
        )
        return

    rows: list[dict] = []
    for p in pdfs:
        m = re.search(r"S25(\d{3})", Path(p).name)
        if not m:
            continue
        ac_no = int(m.group(1))
        rows.extend(parse_form20(Path(p), ac_no))

    if not rows:
        print("No booth rows parsed. Inspect headers; adjust PARTY_HEADER_PATTERNS.")
        return

    df = pd.DataFrame(rows)
    df.to_csv(OUT_CSV, index=False)
    print(f"Wrote {len(df):,} booth rows across {df['ac_no'].nunique()} ACs -> {OUT_CSV}")


if __name__ == "__main__":
    main()
