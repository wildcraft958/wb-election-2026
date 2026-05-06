"""Build AC-level demographics from district 2011 census + SC/ST reservation flags.

District percentages come from data/raw/census/wb_district_demographics_2011.csv
(2011 Census of India, district-level, manually compiled from census2011.co.in
and the cpsindia.org religion-data tabulation).

SC/ST reservation flags come from the AC name suffix in the 2026 results CSV
(e.g. 'Mekliganj (SC)', 'Madarihat (ST)').

Border-constituency flag is set for ACs in districts adjoining Bangladesh,
Nepal, or Bhutan: Cooch Behar, Jalpaiguri, Alipurduar, Darjeeling, Kalimpong,
Uttar Dinajpur, Dakshin Dinajpur, Malda, Murshidabad, Nadia, North 24 Parganas,
South 24 Parganas.

Output: data/raw/census/ac_demographics.csv
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _utils import DATA_RAW

BORDER_DISTRICTS = {
    "Cooch Behar", "Jalpaiguri", "Alipurduar", "Darjeeling", "Kalimpong",
    "Uttar Dinajpur", "Dakshin Dinajpur", "Malda", "Murshidabad",
    "Nadia", "North 24 Parganas", "South 24 Parganas",
}

# Common name variants -> canonical district name
DISTRICT_ALIASES = {
    "north twenty four parganas": "North 24 Parganas",
    "south twenty four parganas": "South 24 Parganas",
    "barddhaman": "Bardhaman",
    "purba medinipur": "Purba Medinipur",
    "paschim medinipur": "Paschim Medinipur",
    "purba bardhaman": "Purba Bardhaman",
    "paschim bardhaman": "Paschim Bardhaman",
    "uttar dinajpur": "Uttar Dinajpur",
    "dakshin dinajpur": "Dakshin Dinajpur",
}


def canonicalize_district(name: str) -> str:
    n = (name or "").strip().lower()
    return DISTRICT_ALIASES.get(n, name.title() if name else "")


def parse_reservation(ac_name: str) -> str:
    if "(SC)" in ac_name:
        return "SC"
    if "(ST)" in ac_name:
        return "ST"
    return "GEN"


def main() -> None:
    raw_2026 = DATA_RAW / "eci_2026" / "raw_candidates_2026.csv"
    if not raw_2026.exists():
        raise FileNotFoundError(f"Expected {raw_2026} -- run 01b first")
    df = pd.read_csv(raw_2026)
    acs = (
        df[["ac_no", "ac_name", "district"]].drop_duplicates(subset=["ac_no"])
        .sort_values("ac_no").reset_index(drop=True)
    )

    district_csv = DATA_RAW / "census" / "wb_district_demographics_2011.csv"
    dist = pd.read_csv(district_csv)
    dist["district_norm"] = dist["district"].str.lower().str.strip()
    dist_map = dist.set_index("district_norm").to_dict(orient="index")

    rows = []
    for _, r in acs.iterrows():
        ac_name_clean = re.sub(r"\s*\([SST]C?\)\s*", "", str(r["ac_name"])).strip()
        district = canonicalize_district(str(r["district"]))
        key = district.lower().strip()
        d = dist_map.get(key, {})
        rows.append({
            "ac_no": int(r["ac_no"]),
            "ac_name": ac_name_clean,
            "district": district,
            "reservation": parse_reservation(str(r["ac_name"])),
            "muslim_pct": d.get("muslim_pct"),
            "sc_population_pct": d.get("sc_pct"),
            "st_population_pct": d.get("st_pct"),
            "urban_pct": d.get("urban_pct"),
            "border_constituency": int(district in BORDER_DISTRICTS),
        })

    out = pd.DataFrame(rows)
    out_path = DATA_RAW / "census" / "ac_demographics.csv"
    out.to_csv(out_path, index=False)
    print(f"Wrote {len(out)} rows -> {out_path}")
    missing = out[out["muslim_pct"].isna()]
    if not missing.empty:
        print(f"  ! {len(missing)} ACs missing district demographics:")
        print(missing[["ac_no","district"]].drop_duplicates("district").to_string(index=False))
    else:
        print("  (every AC matched a district)")
    print(f"  reservation: {out['reservation'].value_counts().to_dict()}")
    print(f"  border ACs:  {int(out['border_constituency'].sum())}")


if __name__ == "__main__":
    main()
