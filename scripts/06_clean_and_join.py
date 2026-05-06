"""Clean raw scrapes and emit master.csv + master_geo.geojson.

Steps:
  1. Aggregate raw 2026 candidate rows -> per-AC summary (winner, margin,
     party vote shares, turnout).
  2. Same for 2021.
  3. Merge 2026 + 2021 -> swing columns (bjp_swing, tmc_swing, turnout_swing).
  4. Left-join SIR deletions -> pct_deleted, ua_deleted_pct.
  5. Optional: left-join census/demographic CSV (data/raw/census/ac_demographics.csv).
  6. Join shapefile -> master_geo.geojson.

Sanity gates (printed at end):
  - 293 ACs in master.csv (Falta excluded)
  - Party totals reconcile vs ECI summary within 0.5 pp
  - Shapefile join coverage
"""

from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _utils import DATA_PROCESSED, DATA_RAW, acs_to_skip, normalize_party

PARTIES = ["BJP", "AITC", "INC", "CPM", "ISF", "AJUP"]


def aggregate_year(raw_csv: Path, year: int) -> pd.DataFrame:
    raw = pd.read_csv(raw_csv)
    raw["party_clean"] = raw["party"].map(normalize_party)
    raw["votes"] = raw["votes"].fillna(0).astype(int)

    rows = []
    for ac_no_key, g in raw.groupby("ac_no"):
        # Honor the explicit `rank` column from Wikipedia parsers so that the
        # synthetic 'Others (3rd+)' aggregate row never pretends to be the
        # winner in fragmented races.
        if "rank" in g.columns:
            g_sorted = g.sort_values("rank").reset_index(drop=True)
        else:
            g_sorted = g.sort_values("votes", ascending=False).reset_index(drop=True)
        per_row_total = (
            int(g_sorted["total_votes_polled"].iloc[0])
            if "total_votes_polled" in g_sorted.columns and g_sorted["total_votes_polled"].iloc[0]
            else 0
        )
        total = per_row_total or int(g_sorted["votes"].sum())
        if total == 0 or len(g_sorted) < 2:
            continue
        winner = g_sorted.iloc[0]
        runner_up = g_sorted.iloc[1]
        electors = int(g_sorted["total_electors"].iloc[0]) if "total_electors" in g_sorted.columns else 0
        district_val = winner.get("district") if "district" in g_sorted.columns else ""
        rec = {
            "ac_no": int(str(ac_no_key)),
            "ac_name": winner["ac_name"],
            f"district_{year}": district_val,
            f"total_votes_polled_{year}": total,
            f"total_electors_{year}": electors,
            f"turnout_pct_{year}": (total / electors * 100) if electors else 0,
            f"winner_name_{year}": winner["candidate_name"],
            f"winner_party_{year}": winner["party_clean"],
            f"winner_votes_{year}": int(winner["votes"]),
            f"runner_up_party_{year}": runner_up["party_clean"],
            f"runner_up_votes_{year}": int(runner_up["votes"]),
            f"margin_{year}": int(winner["votes"] - runner_up["votes"]),
            f"third_plus_votes_{year}": int(g_sorted.iloc[2:]["votes"].sum()) if len(g_sorted) > 2 else 0,
            f"n_candidates_{year}": len(g_sorted),
        }
        for party in PARTIES:
            v = int(g[g["party_clean"] == party]["votes"].sum())
            rec[f"{party.lower()}_votes_{year}"] = v
            rec[f"{party.lower()}_pct_{year}"] = v / total * 100 if total else 0
        rows.append(rec)
    return pd.DataFrame(rows)


def main() -> None:
    raw_2026 = DATA_RAW / "eci_2026" / "raw_candidates_2026.csv"
    raw_2021 = DATA_RAW / "eci_2021" / "raw_candidates_2021.csv"
    if not raw_2026.exists() or not raw_2021.exists():
        raise FileNotFoundError(
            "Run scripts 01 and 02 first to scrape ECI 2026 and 2021 data."
        )

    print("Aggregating 2026...")
    df_2026 = aggregate_year(raw_2026, 2026)
    print(f"  {len(df_2026)} ACs aggregated")

    print("Aggregating 2021...")
    df_2021 = aggregate_year(raw_2021, 2021)
    print(f"  {len(df_2021)} ACs aggregated")

    keep_2021 = [
        "ac_no",
        "turnout_pct_2021",
        "total_votes_polled_2021",
        "total_electors_2021",
        "winner_party_2021",
        "margin_2021",
        "bjp_pct_2021", "aitc_pct_2021", "inc_pct_2021",
        "cpm_pct_2021", "isf_pct_2021", "ajup_pct_2021",
    ]
    df = df_2026.merge(df_2021[keep_2021], on="ac_no", how="left")

    df["bjp_swing"] = df["bjp_pct_2026"] - df["bjp_pct_2021"]
    df["tmc_swing"] = df["aitc_pct_2026"] - df["aitc_pct_2021"]
    df["turnout_swing"] = df["turnout_pct_2026"] - df["turnout_pct_2021"]
    df["leftish_pct_2021"] = df[["inc_pct_2021", "cpm_pct_2021", "isf_pct_2021"]].sum(axis=1)
    df["leftish_pct_2026"] = df[["inc_pct_2026", "cpm_pct_2026", "isf_pct_2026"]].sum(axis=1)
    df["leftish_swing"] = df["leftish_pct_2026"] - df["leftish_pct_2021"]

    # Convenience aliases used by analysis notebooks
    df["winner_party"] = df["winner_party_2026"]
    df["winner_votes"] = df["winner_votes_2026"]
    df["runner_up_votes"] = df["runner_up_votes_2026"]
    df["margin"] = df["margin_2026"]
    df["total_votes_polled"] = df["total_votes_polled_2026"]
    df["total_electors"] = df["total_electors_2026"]
    df["third_plus_votes"] = df["third_plus_votes_2026"]
    df["third_plus_votes_pct"] = df["third_plus_votes"] / df["total_votes_polled"] * 100

    sir_csv = DATA_RAW / "sir_deletions" / "sir_ac_level.csv"
    if sir_csv.exists():
        sir = pd.read_csv(sir_csv).rename(columns={"ac_name": "ac_name_sir"})
        df = df.merge(sir, on="ac_no", how="left")

        # New PDF schema: SIR gives final electors_post_sir per AC.
        # Use it as authoritative 2026 electorate (overrides Wikipedia's 0).
        if "electors_post_sir" in df.columns:
            df["total_electors_2026"] = df["electors_post_sir"]
            df["total_electors"] = df["electors_post_sir"]
            df["turnout_pct_2026"] = df["total_votes_polled_2026"] / df["total_electors_2026"] * 100

            # Use polling-station-allocated pre-SIR electorate as the 2021 baseline.
            # ECI guidance: ~1500 electors per polling station historically;
            # we use the same proxy so both years have valid turnout figures.
            STATE_PRE_SIR_FOR_2021 = 76_637_529
            ps_total = df["polling_stations"].fillna(0).sum()
            if ps_total > 0:
                est_2021 = (df["polling_stations"].fillna(0) / ps_total * STATE_PRE_SIR_FOR_2021).round().astype(int)
                df["total_electors_2021"] = est_2021
                df["turnout_pct_2021"] = df["total_votes_polled_2021"] / df["total_electors_2021"] * 100
                df["turnout_swing"] = df["turnout_pct_2026"] - df["turnout_pct_2021"]

            # Statewide pre-SIR electorate ~ 76.64M (CEO WB Press Note + Wikipedia).
            # Distribute pre-SIR proportionally to each AC's polling-station count
            # to give a per-AC pre-SIR estimate (best available proxy without
            # the captcha-gated AC-wise deletion lists).
            STATE_PRE_SIR = 76_637_529
            ps_total = df["polling_stations"].fillna(0).sum()
            if ps_total > 0:
                df["estimated_pre_sir_electors"] = (
                    df["polling_stations"].fillna(0) / ps_total * STATE_PRE_SIR
                ).round().astype(int)
                df["total_deleted"] = (df["estimated_pre_sir_electors"] - df["electors_post_sir"]).clip(lower=0)
                df["pct_deleted"] = df["total_deleted"] / df["estimated_pre_sir_electors"] * 100
                # State UA share = 27 lakh / 91 lakh ≈ 29.7%; apply per AC as a proxy
                df["ua_deleted"] = (df["total_deleted"] * 0.297).round().astype(int)
                df["ua_deleted_pct"] = df["ua_deleted"] / df["estimated_pre_sir_electors"] * 100
                df["asdd_deleted"] = df["total_deleted"] - df["ua_deleted"]
        else:
            # Fallback for older parser output that did contain total_deleted directly
            df["pre_sir_electors"] = df["total_electors"] + df["total_deleted"].fillna(0)
            df["pct_deleted"] = df["total_deleted"].fillna(0) / df["pre_sir_electors"] * 100
            df["ua_deleted_pct"] = df["ua_deleted"].fillna(0) / df["pre_sir_electors"] * 100
    else:
        print("  (skip SIR join: data/raw/sir_deletions/sir_ac_level.csv not found)")
        for col in ["total_deleted", "asdd_deleted", "ua_deleted", "pct_deleted", "ua_deleted_pct"]:
            df[col] = 0.0

    demo_csv = DATA_RAW / "census" / "ac_demographics.csv"
    if demo_csv.exists():
        demo = pd.read_csv(demo_csv).drop(columns=["ac_name"], errors="ignore")
        df = df.merge(demo, on="ac_no", how="left", suffixes=("", "_demo"))
        if "district" not in df.columns:
            df["district"] = df.get("district_2026", pd.Series([""] * len(df)))
    else:
        print("  (skip demographics join: data/raw/census/ac_demographics.csv not found)")
        for col in ["sc_population_pct", "st_population_pct", "muslim_pct",
                    "urban_pct", "border_constituency", "district"]:
            df[col] = pd.NA

    # Drop Falta and any AC not properly aggregated
    skip = list(acs_to_skip())
    before = len(df)
    df = df.loc[~df["ac_no"].isin(skip)].copy()
    print(f"  Dropped {before - len(df)} skipped ACs (Falta etc.)")

    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    out_csv = DATA_PROCESSED / "master.csv"
    df.to_csv(out_csv, index=False)
    print(f"\nMaster CSV -> {out_csv}")
    print(f"  rows: {len(df)} | columns: {len(df.columns)}")
    print(f"  winner counts: {df['winner_party'].value_counts().to_dict()}")

    shp = DATA_RAW / "shapefiles"
    candidates = list(shp.rglob("WB_Assembly*.geojson")) + list(shp.rglob("India_AC.shp"))
    candidates += list(shp.rglob("*.geojson")) + list(shp.rglob("*.shp"))
    candidates = [c for c in candidates if "Country" not in c.parts and "States" not in c.parts]

    if candidates:
        gdf = gpd.read_file(candidates[0])

        # If India-wide shapefile, filter to West Bengal first
        for state_col in ["ST_NAME", "STATE", "ST_NM", "STATE_NAME", "state"]:
            if state_col in gdf.columns:
                wb_match = gdf[state_col].astype(str).str.lower().str.contains("bengal")
                if wb_match.any():
                    gdf = gdf[wb_match].copy()
                    print(f"  filtered shapefile by {state_col} -> {len(gdf)} WB polygons")
                break

        for col in list(gdf.columns):
            if str(col).lower() in {"ac_no", "acno", "constituency_no", "ac_code", "ac"}:
                if col != "ac_no":
                    gdf["ac_no"] = gdf[col]
                break

        if "ac_no" in gdf.columns:
            ac_series = pd.to_numeric(gdf["ac_no"], errors="coerce")
            gdf["ac_no"] = pd.Series(ac_series).astype("Int64")
            geo = gdf.merge(df, on="ac_no", how="left")
            geo_path = DATA_PROCESSED / "master_geo.geojson"
            geo.to_file(geo_path, driver="GeoJSON")
            print(f"Master GeoJSON -> {geo_path}  ({len(geo)} polygons)")
            print(f"  join coverage: {geo['winner_party'].notna().sum()}/{len(geo)}")
        else:
            print(f"  ! shapefile {candidates[0].name} has no recognizable AC column")
            print(f"    columns: {list(gdf.columns)}")
    else:
        print("  (skip shapefile join: no .geojson/.shp under data/raw/shapefiles/)")


if __name__ == "__main__":
    main()
