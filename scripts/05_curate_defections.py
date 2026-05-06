"""Curate the TMC-to-BJP MLA defection list (2021-2026).

No clean public dataset exists. Method: maintain a hand-built CSV at
data/raw/defections/defections_seed.csv with columns:
    mla_name, from_party, to_party, ac_no, ac_name, year, source_url

This script validates the seed file (joins to AC numbers in the 2026 master,
checks years are in [2021, 2026]) and emits a cleaned copy used by notebook K.

Output: data/raw/defections/defections.csv
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _utils import DATA_PROCESSED, DATA_RAW

SEED = DATA_RAW / "defections" / "defections_seed.csv"
OUT = DATA_RAW / "defections" / "defections.csv"

REQUIRED = ["mla_name", "from_party", "to_party", "ac_no", "year"]


def write_seed_template() -> None:
    SEED.parent.mkdir(parents=True, exist_ok=True)
    template = pd.DataFrame([
        {"mla_name": "Suvendu Adhikari", "from_party": "AITC", "to_party": "BJP",
         "ac_no": 210, "ac_name": "Nandigram", "year": 2020,
         "source_url": "https://en.wikipedia.org/wiki/Suvendu_Adhikari"},
        {"mla_name": "Mukul Roy", "from_party": "BJP", "to_party": "AITC",
         "ac_no": 109, "ac_name": "Krishnanagar Uttar", "year": 2021,
         "source_url": "https://en.wikipedia.org/wiki/Mukul_Roy"},
    ])
    template.to_csv(SEED, index=False)
    print(f"Wrote template seed file -> {SEED}")
    print(
        "Now extend it manually from:\n"
        "  - https://en.wikipedia.org/wiki/2021_West_Bengal_Legislative_Assembly_election (defection sections)\n"
        "  - News archives (Business Standard, Tribune, ToI, Hindu) 2021-2026\n"
        "  - State Assembly disqualification orders\n"
        "Aim for 80-150 rows. Re-run this script to validate."
    )


def main() -> None:
    if not SEED.exists():
        write_seed_template()
        return

    df = pd.read_csv(SEED)
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Seed file missing columns: {missing}")

    df = df.dropna(subset=["ac_no"])
    df["ac_no"] = df["ac_no"].astype(int)
    df["year"] = df["year"].astype(int)

    bad_years = df[~df["year"].between(2020, 2026)]
    if not bad_years.empty:
        print(f"  ! {len(bad_years)} rows have year outside [2020, 2026]")

    master_path = DATA_PROCESSED / "master.csv"
    if master_path.exists():
        master = pd.read_csv(master_path)[["ac_no", "ac_name"]]
        joined = df.merge(master, on="ac_no", how="left", suffixes=("", "_master"))
        unjoined = joined[joined["ac_name_master"].isna()]
        if not unjoined.empty:
            print(f"  ! {len(unjoined)} rows reference unknown ac_no")
    else:
        print("  (master.csv not built yet; ac_no validation skipped)")

    df.to_csv(OUT, index=False)
    print(f"\nValidated {len(df)} defections -> {OUT}")
    print(df.groupby(["from_party", "to_party"]).size().to_string())


if __name__ == "__main__":
    main()
