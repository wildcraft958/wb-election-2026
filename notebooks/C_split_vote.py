"""Module 4: split-vote / wasted-vote analysis on BJP-won seats.

In how many BJP wins did the sum of 3rd-place-onwards votes exceed BJP's
margin? Those seats were arithmetically enabled by opposition fragmentation.

Outputs:
  data/outputs/figures/split_vote_top30.png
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
    bjp = df[df["winner_party"] == "BJP"].copy()
    bjp["split_vote_decisive"] = bjp["third_plus_votes"] > bjp["margin"]
    n_decisive = int(bjp["split_vote_decisive"].sum())
    pct = n_decisive / len(bjp) * 100 if len(bjp) else 0.0
    print(f"Split-vote decisive BJP seats: {n_decisive} / {len(bjp)} ({pct:.1f}%)")

    top = bjp.sort_values("third_plus_votes", ascending=False).head(30)
    label_col = "ac_name" if "ac_name" in top.columns else "ac_no"

    fig, ax = plt.subplots(figsize=(13, 6))
    x = np.arange(len(top))
    ax.bar(x - 0.2, top["third_plus_votes"], 0.4, color="#7f7f7f",
           label="Combined 3rd+ place votes")
    ax.bar(x + 0.2, top["margin"], 0.4, color=PARTY_COLORS["BJP"],
           label="BJP winning margin")
    ax.set_xticks(x)
    ax.set_xticklabels(top[label_col].astype(str), rotation=60, ha="right", fontsize=8)
    ax.set_ylabel("Votes")
    ax.legend()
    save_fig(fig, "split_vote_top30.png")
    print("  -> split_vote_top30.png")

    write_findings({
        "split_vote_decisive_seats": n_decisive,
        "split_vote_decisive_pct": round(pct, 1),
        "bjp_total_seats": len(bjp),
    })


if __name__ == "__main__":
    main()
