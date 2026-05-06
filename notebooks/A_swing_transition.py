"""Module 2: Vote-share swing 2021 -> 2026.

Outputs:
  data/outputs/figures/swing_by_district.png
  data/outputs/figures/swing_scatter_bjp_vs_tmc.png
  Headline numbers written to data/processed/findings.json
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from _utils import PARTY_COLORS, load_master, save_fig, write_findings


def main() -> None:
    df = load_master()

    def vote_weighted(pct_col: str, votes_col: str = "total_votes_polled_2026") -> float:
        if pct_col not in df.columns or votes_col not in df.columns:
            return float("nan")
        sub = df[[pct_col, votes_col]].dropna()
        denom = sub[votes_col].sum()
        if denom == 0:
            return 0.0
        return float((sub[pct_col] * sub[votes_col]).sum() / denom)

    bjp_share_2026 = vote_weighted("bjp_pct_2026")
    tmc_share_2026 = vote_weighted("aitc_pct_2026")
    if "total_votes_polled_2021" in df.columns:
        bjp_share_2021 = vote_weighted("bjp_pct_2021", "total_votes_polled_2021")
        tmc_share_2021 = vote_weighted("aitc_pct_2021", "total_votes_polled_2021")
        bjp_swing_state = bjp_share_2026 - bjp_share_2021
        tmc_swing_state = tmc_share_2026 - tmc_share_2021
    else:
        bjp_swing_state = float(df["bjp_swing"].mean())
        tmc_swing_state = float(df["tmc_swing"].mean())

    print(f"State BJP swing: {bjp_swing_state:+.2f} pp")
    print(f"State TMC swing: {tmc_swing_state:+.2f} pp")

    if "district" in df.columns and df["district"].notna().any():
        district = df.groupby("district", as_index=False)[["bjp_swing", "tmc_swing"]].mean()
        district = district.sort_values("bjp_swing", ascending=False)

        fig, ax = plt.subplots(figsize=(14, 8))
        x = np.arange(len(district))
        ax.bar(x - 0.2, district["bjp_swing"], 0.4, color=PARTY_COLORS["BJP"], label="BJP swing")
        ax.bar(x + 0.2, district["tmc_swing"], 0.4, color=PARTY_COLORS["AITC"], label="TMC swing")
        ax.axhline(0, color="black", linewidth=0.8)
        ax.set_xticks(x)
        ax.set_xticklabels(district["district"], rotation=45, ha="right")
        ax.set_ylabel("Vote share swing (pp), 2021 -> 2026")
        ax.legend()
        save_fig(fig, "swing_by_district.png")
        print("  -> swing_by_district.png")
    else:
        print("  (skip district chart: no district column populated yet)")

    fig, ax = plt.subplots(figsize=(8, 8))
    ax.scatter(df["tmc_swing"], df["bjp_swing"], alpha=0.55, s=30, color="#444444")
    ax.axhline(0, color="black", linewidth=0.5)
    ax.axvline(0, color="black", linewidth=0.5)
    lim = max(abs(df["bjp_swing"]).max(), abs(df["tmc_swing"]).max()) * 1.1
    ax.plot([-lim, lim], [lim, -lim], "k--", linewidth=0.8, alpha=0.4, label="Zero-sum line")
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_xlabel("TMC swing (pp)")
    ax.set_ylabel("BJP swing (pp)")
    ax.legend()
    save_fig(fig, "swing_scatter_bjp_vs_tmc.png")
    print("  -> swing_scatter_bjp_vs_tmc.png")

    write_findings({
        "state_bjp_swing_pp": round(bjp_swing_state, 2),
        "state_tmc_swing_pp": round(tmc_swing_state, 2),
        "median_bjp_swing_pp": round(float(df["bjp_swing"].median()), 2),
        "median_tmc_swing_pp": round(float(df["tmc_swing"].median()), 2),
    })


if __name__ == "__main__":
    main()
