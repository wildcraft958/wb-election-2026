"""Advanced 11: 5-cycle panel 2006-2026.

Build a long-format panel: (ac_no, year) -> party vote share. Identify
"triple switchers" (Left 2006 -> TMC 2016 -> BJP 2026) and produce 5-up
small-multiples charts.

Outputs:
  data/processed/panel_2006_2026.csv
  data/outputs/figures/panel_state_voteshare.png
  data/outputs/figures/triple_switcher_count.png
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from _utils import DATA_PROCESSED, DATA_RAW, PARTY_COLORS, load_master, save_fig, write_findings

YEARS = [2006, 2011, 2016, 2021, 2026]


def build_panel() -> pd.DataFrame | None:
    parts: list[pd.DataFrame] = []

    hist_csv = DATA_RAW / "eci_historical" / "panel_2006_2016.csv"
    if hist_csv.exists():
        hist = pd.read_csv(hist_csv)
        per_party = hist.groupby(["ac_no", "year", "party"], as_index=False)["votes"].sum()
        totals_raw = hist.groupby(["ac_no", "year"], as_index=False)["votes"].sum()
        totals = pd.DataFrame(totals_raw)
        totals.columns = pd.Index(["ac_no", "year", "total_votes"])
        agg = per_party.merge(totals, on=["ac_no", "year"])
        agg["party_pct"] = agg["votes"] / agg["total_votes"] * 100
        parts.append(pd.DataFrame(agg[["ac_no", "year", "party", "party_pct", "total_votes"]]))
    else:
        print(f"  ! historical panel missing: {hist_csv}")

    master = load_master()
    for year, share_suffix in [(2021, "_2021"), (2026, "_2026")]:
        rows = []
        for _, r in master.iterrows():
            total = r.get(f"total_votes_polled{share_suffix}", r.get("total_votes_polled", 0))
            for party in ["BJP", "AITC", "INC", "CPM", "ISF"]:
                pct = r.get(f"{party.lower()}_pct{share_suffix}")
                if pd.notna(pct):
                    rows.append({
                        "ac_no": int(r["ac_no"]),
                        "year": year,
                        "party": party,
                        "party_pct": float(pct),
                        "total_votes": int(total) if pd.notna(total) else 0,
                    })
        parts.append(pd.DataFrame(rows))

    if not parts:
        return None
    panel = pd.concat(parts, ignore_index=True)
    panel = panel.dropna(subset=["ac_no", "year", "party"])
    panel["ac_no"] = panel["ac_no"].astype(int)
    panel["year"] = panel["year"].astype(int)
    return panel


def main() -> None:
    panel = build_panel()
    if panel is None or panel.empty:
        print("Cannot build panel without 2026 master + historical CSVs.")
        return

    out = DATA_PROCESSED / "panel_2006_2026.csv"
    panel.to_csv(out, index=False)
    print(f"Panel rows: {len(panel):,} | years: {sorted(panel['year'].unique())}")
    print(f"  -> {out}")

    # State share = total party votes (across all ACs) / state total votes.
    # The previous formula divided by total_votes only in rows where the party
    # appeared, so a party that contested only its strong seats came out
    # mechanically inflated.
    panel = panel.copy()
    panel["votes_implied"] = panel["party_pct"] * panel["total_votes"] / 100.0

    state_total_per_year = (
        panel.drop_duplicates(["ac_no", "year"])
        .groupby("year")["total_votes"].sum()
        .rename("state_total")
        .reset_index()
    )
    party_votes_per_year = (
    panel.groupby(["year", "party"], as_index=False)["votes_implied"].sum()
    )
    state_share = party_votes_per_year.merge(state_total_per_year, on="year")
    state_share["share"] = state_share["votes_implied"] / state_share["state_total"] * 100

    # Wikipedia tables for 2021/2026 expose only top-2 candidates per AC, so
    # CPM/INC/ISF state shares look artificially crushed in those years. Show
    # BJP + AITC (consistently captured) and Left+INC as a combined line for
    # 2006-2016 only.
    fig, ax = plt.subplots(figsize=(10, 6))
    for party, label in [("BJP", "BJP"), ("AITC", "AITC")]:
        sub = pd.DataFrame(state_share[state_share["party"] == party]).sort_values(by="year")
        ax.plot(
            sub["year"], sub["share"],
            marker="o", linewidth=2.4, label=label,
            color=PARTY_COLORS.get(party, "#888"),
        )

    left_inc_raw = (
        state_share[state_share["party"].isin(["CPM", "INC", "ISF", "AIFB", "RSP"])]
        .groupby("year", as_index=False)["share"].sum()
    )
    left_inc = pd.DataFrame(left_inc_raw)
    pre_2021 = left_inc[left_inc["year"] <= 2016]
    if len(pre_2021) > 0:
        ax.plot(
            pre_2021["year"], pre_2021["share"],
            marker="s", linestyle="--", linewidth=2.0,
            label="Left + INC (top-2 only after 2016)",
            color=PARTY_COLORS["CPM"],
        )

    ax.set_xticks(YEARS)
    ax.set_xlabel("Election year")
    ax.set_ylabel("Statewide vote share (%)")
    ax.grid(alpha=0.3)
    ax.legend()
    save_fig(fig, "panel_state_voteshare.png")
    print("  -> panel_state_voteshare.png")

    # A triple switcher is an AC whose actual *winner* was Left/INC in 2006,
    # AITC in 2016, and BJP in 2026 -- determined by max party_pct in each year.
    def winner_per_ac_year(year: int) -> pd.Series:
        sub = panel[panel["year"] == year]
        idx = sub.groupby("ac_no")["party_pct"].idxmax()
        return sub.loc[idx].set_index("ac_no")["party"]

    win_06 = winner_per_ac_year(2006)
    win_16 = winner_per_ac_year(2016)
    win_26 = winner_per_ac_year(2026)
    common = win_06.index.intersection(win_16.index).intersection(win_26.index)
    triple = []
    LEFT_2006 = {"CPM", "CPI", "INC", "AIFB", "RSP"}
    for ac in common:
        if (
            win_06.loc[ac] in LEFT_2006
            and win_16.loc[ac] == "AITC"
            and win_26.loc[ac] == "BJP"
        ):
            triple.append(int(ac))
    print(f"Triple switchers (Left/INC 06 -> TMC 16 -> BJP 26): {len(triple)}")

    write_findings({
        "panel_years": YEARS,
        "triple_switchers_count": len(triple),
        "triple_switchers_ac_nos": triple[:50],
    })


if __name__ == "__main__":
    main()
