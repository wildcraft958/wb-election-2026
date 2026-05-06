"""Generate synthetic but plausible raw data so the full pipeline can be
validated without hitting ECI servers.

Outputs land in data/raw/ in the same shape the real scrapers would produce.
After running this, scripts/06_clean_and_join.py and every notebook should
execute end-to-end and the carousel PDF should build.

Use only for smoke-testing. Do NOT include synthetic outputs in the LinkedIn
carousel without re-running with real data first.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _utils import DATA_RAW

rng = np.random.default_rng(42)

PARTIES_FULL = {
    "Bharatiya Janata Party": "BJP",
    "All India Trinamool Congress": "AITC",
    "Indian National Congress": "INC",
    "Communist Party of India (Marxist)": "CPM",
    "Indian Secular Front": "ISF",
    "Aam Janata Unnayan Party": "AJUP",
}

DISTRICTS = [
    "Kolkata", "Howrah", "North 24 Parganas", "South 24 Parganas",
    "Murshidabad", "Malda", "Nadia", "Burdwan", "Birbhum",
    "Bankura", "Purulia", "Hooghly", "Cooch Behar", "Jalpaiguri",
    "Darjeeling", "Alipurduar", "Uttar Dinajpur", "Dakshin Dinajpur",
    "Purba Medinipur", "Paschim Medinipur", "Jhargram",
]


def synth_year(year: int, bjp_strength_shift: float, turnout_boost: float) -> pd.DataFrame:
    rows = []
    for ac in range(1, 295):
        if ac == 144:
            continue
        electors = int(rng.integers(150_000, 280_000))
        turnout_pct = float(np.clip(rng.normal(85 + turnout_boost, 4), 70, 97))
        total = int(electors * turnout_pct / 100)

        bjp_share = float(np.clip(rng.normal(40 + bjp_strength_shift, 14), 5, 80))
        tmc_share = float(np.clip(rng.normal(43 - bjp_strength_shift, 14), 5, 80))
        leftish = float(np.clip(rng.normal(10, 4), 0, 25))

        scale = 100.0 / (bjp_share + tmc_share + leftish + 5)
        bjp_share *= scale
        tmc_share *= scale
        leftish *= scale

        bjp_v = int(total * bjp_share / 100)
        tmc_v = int(total * tmc_share / 100)
        inc_v = int(total * (leftish * 0.4) / 100)
        cpm_v = int(total * (leftish * 0.4) / 100)
        isf_v = int(total * (leftish * 0.2) / 100)
        ajup_v = int(total * 0.01)
        nota = max(0, total - (bjp_v + tmc_v + inc_v + cpm_v + isf_v + ajup_v))

        ac_name = f"AC-{ac:03d}"
        for party_full, votes in [
            ("Bharatiya Janata Party", bjp_v),
            ("All India Trinamool Congress", tmc_v),
            ("Indian National Congress", inc_v),
            ("Communist Party of India (Marxist)", cpm_v),
            ("Indian Secular Front", isf_v),
            ("Aam Janata Unnayan Party", ajup_v),
            ("None of the Above", nota),
        ]:
            rows.append({
                "ac_no": ac,
                "ac_name": ac_name,
                "candidate_name": f"Candidate {party_full[:3]} {ac}",
                "party": party_full,
                "votes": votes,
                "total_electors": electors,
                "year": year,
            })
    return pd.DataFrame(rows)


def synth_sir(electors_by_ac: dict[int, int]) -> pd.DataFrame:
    rows = []
    for ac, electors in electors_by_ac.items():
        total = int(electors * float(np.clip(rng.normal(0.12, 0.04), 0.02, 0.25)))
        ua = int(total * float(np.clip(rng.normal(0.30, 0.10), 0.05, 0.55)))
        asdd = total - ua
        rows.append({
            "ac_no": ac, "ac_name": f"AC-{ac:03d}",
            "total_deleted": total, "asdd_deleted": asdd, "ua_deleted": ua,
        })
    return pd.DataFrame(rows)


def synth_demographics() -> pd.DataFrame:
    rows = []
    for ac in range(1, 295):
        if ac == 144:
            continue
        district = DISTRICTS[ac % len(DISTRICTS)]
        sc = float(np.clip(rng.normal(25, 12), 1, 60))
        st = float(np.clip(rng.normal(8, 10), 0, 50))
        muslim = float(np.clip(rng.normal(28, 18), 1, 80))
        urban = float(np.clip(rng.beta(2, 5) * 100, 0, 100))
        border = int(ac % 11 == 0)
        rows.append({
            "ac_no": ac, "district": district,
            "sc_population_pct": round(sc, 2),
            "st_population_pct": round(st, 2),
            "muslim_pct": round(muslim, 2),
            "urban_pct": round(urban, 2),
            "border_constituency": border,
        })
    return pd.DataFrame(rows)


def synth_historical() -> pd.DataFrame:
    """Build ECI-historical-style long format for 2006/2011/2016."""
    rows = []
    for year, bjp_shift in [(2006, -25), (2011, -18), (2016, -15)]:
        df = synth_year(year, bjp_strength_shift=bjp_shift, turnout_boost=-3)
        df["party"] = df["party"].map(lambda x: PARTIES_FULL.get(x, "OTHER"))
        rows.append(df[["ac_no", "ac_name", "candidate_name", "party", "votes", "year"]])
    return pd.concat(rows, ignore_index=True)


def synth_defections() -> pd.DataFrame:
    return pd.DataFrame([
        {"mla_name": f"MLA-{ac}", "from_party": "AITC", "to_party": "BJP",
         "ac_no": ac, "ac_name": f"AC-{ac:03d}", "year": yr,
         "source_url": "https://example.test"}
        for ac, yr in zip(rng.choice(range(1, 295), size=40, replace=False).tolist(),
                          rng.choice([2021, 2022, 2023, 2024, 2025], size=40).tolist())
        if ac != 144
    ])


def main() -> None:
    print("Generating synthetic 2026 raw candidates...")
    raw_2026 = synth_year(2026, bjp_strength_shift=+5, turnout_boost=+8)
    out_2026 = DATA_RAW / "eci_2026" / "raw_candidates_2026.csv"
    out_2026.parent.mkdir(parents=True, exist_ok=True)
    raw_2026.to_csv(out_2026, index=False)
    print(f"  -> {out_2026} ({len(raw_2026):,} rows)")

    print("Generating synthetic 2021 raw candidates...")
    raw_2021 = synth_year(2021, bjp_strength_shift=-3, turnout_boost=-2)
    out_2021 = DATA_RAW / "eci_2021" / "raw_candidates_2021.csv"
    out_2021.parent.mkdir(parents=True, exist_ok=True)
    raw_2021.to_csv(out_2021, index=False)
    print(f"  -> {out_2021} ({len(raw_2021):,} rows)")

    electors = raw_2026.groupby("ac_no")["total_electors"].first().to_dict()
    print("Generating synthetic SIR deletions...")
    sir = synth_sir(electors)
    sir_out = DATA_RAW / "sir_deletions" / "sir_ac_level.csv"
    sir_out.parent.mkdir(parents=True, exist_ok=True)
    sir.to_csv(sir_out, index=False)
    print(f"  -> {sir_out}")

    print("Generating synthetic demographics...")
    demo = synth_demographics()
    demo_out = DATA_RAW / "census" / "ac_demographics.csv"
    demo_out.parent.mkdir(parents=True, exist_ok=True)
    demo.to_csv(demo_out, index=False)
    print(f"  -> {demo_out}")

    print("Generating synthetic historical panel...")
    hist = synth_historical()
    hist_out = DATA_RAW / "eci_historical" / "panel_2006_2016.csv"
    hist_out.parent.mkdir(parents=True, exist_ok=True)
    hist.to_csv(hist_out, index=False)
    print(f"  -> {hist_out}")

    print("Generating synthetic defections...")
    defections = synth_defections()
    def_out = DATA_RAW / "defections" / "defections.csv"
    def_out.parent.mkdir(parents=True, exist_ok=True)
    defections.to_csv(def_out, index=False)
    print(f"  -> {def_out}")

    print("\nSynthetic seed complete. You can now run scripts/06_clean_and_join.py.")
    print("WARNING: outputs are NOT real data. Re-run pipeline with real scrapes before posting.")


if __name__ == "__main__":
    main()
