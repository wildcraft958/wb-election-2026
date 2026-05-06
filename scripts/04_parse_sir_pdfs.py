"""Parse CEO West Bengal SIR PDFs into AC-level totals.

Handles the actual published format: 'AC wise Draft Elector SIR 2026.pdf'
which has columns:
    District | AC No | AC Name | Polling Stations | Male | Female | Third | Total

We treat the SIR 'Total' as post-SIR electorate. To recover deletion counts,
we compare against the 2021 ECI baseline (joined later in 06_clean_and_join).

Output: data/raw/sir_deletions/sir_ac_level.csv
   columns: ac_no, ac_name, district, polling_stations, electors_male,
            electors_female, electors_third, electors_post_sir
"""

from __future__ import annotations

import glob
import sys
from pathlib import Path

import pandas as pd
import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _utils import DATA_RAW, safe_int

PDF_DIR = DATA_RAW / "sir_deletions"
OUT_CSV = PDF_DIR / "sir_ac_level.csv"


def looks_like_data_row(row: list, ac_no_idx: int) -> bool:
    if not row or ac_no_idx >= len(row) or row[ac_no_idx] is None:
        return False
    val = str(row[ac_no_idx]).strip()
    return val.isdigit() and 1 <= int(val) <= 294


def parse_ac_wise_pdf(pdf_path: Path) -> list[dict]:
    rows: list[dict] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables() or []:
                if not table or len(table) < 3:
                    continue
                # Header is two rows in this PDF; skip both
                for r in table[2:]:
                    if not looks_like_data_row(r, 1):
                        continue
                    if len(r) < 8:
                        continue
                    rows.append({
                        "district": str(r[0]).strip().title() if r[0] else "",
                        "ac_no": int(str(r[1]).strip()),
                        "ac_name": str(r[2]).strip() if r[2] else "",
                        "polling_stations": safe_int(r[3]),
                        "electors_male": safe_int(r[4]),
                        "electors_female": safe_int(r[5]),
                        "electors_third": safe_int(r[6]),
                        "electors_post_sir": safe_int(r[7]),
                        "source_pdf": pdf_path.name,
                    })
    return rows


def main() -> None:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    pdfs = sorted(glob.glob(str(PDF_DIR / "AC_wise_Draft_Elector_SIR*.pdf")))
    pdfs += sorted(p for p in glob.glob(str(PDF_DIR / "*.pdf"))
                   if "AC_wise" not in Path(p).name and "Draft" in Path(p).name)
    if not pdfs:
        print(
            f"No SIR PDF in {PDF_DIR}. Expected 'AC_wise_Draft_Elector_SIR_2026.pdf'.\n"
            "Download from https://ceowestbengal.wb.gov.in/SIR (link 'AC wise Draft Elector SIR 2026')"
        )
        return

    all_rows: list[dict] = []
    for p in pdfs:
        print(f"  parsing {Path(p).name}")
        all_rows.extend(parse_ac_wise_pdf(Path(p)))

    if not all_rows:
        print("No rows parsed. Inspect the PDF table layout in pdfplumber.")
        return

    df = pd.DataFrame(all_rows)
    df = df.drop_duplicates(subset=["ac_no"]).sort_values("ac_no").reset_index(drop=True)
    df.to_csv(OUT_CSV, index=False)
    print(f"\nWrote {len(df)} AC-level rows -> {OUT_CSV}")
    print(f"  total post-SIR electors: {df['electors_post_sir'].sum():,}")
    print(f"  districts: {df['district'].nunique()}")


if __name__ == "__main__":
    main()
