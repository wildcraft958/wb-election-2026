"""Module 3: SIR deletion impact (the showstopper).

Replicates The Wire's "UA-deleted vs BJP margin" analysis and runs Pearson +
Spearman correlations between % voters deleted and BJP swing.

Outputs:
  data/outputs/figures/sir_margin_scatter.png
  data/outputs/figures/sir_corr_heatmap.png
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from _utils import load_master, save_fig, write_findings


def main() -> None:
    df = load_master()
    has_sir = df["pct_deleted"].fillna(0).gt(0).any()
    if not has_sir:
        print("No SIR data joined yet -- run scripts 04 + 06 first.")
        return

    bjp_wins = df[df["winner_party"] == "BJP"].copy()
    bjp_wins["ua_deleted"] = bjp_wins["ua_deleted"].fillna(0)
    bjp_wins["ua_exceeds_margin"] = bjp_wins["ua_deleted"] > bjp_wins["margin"]
    n_critical = int(bjp_wins["ua_exceeds_margin"].sum())
    print(f"BJP-won seats where UA-deleted > BJP margin: {n_critical} / {len(bjp_wins)}")

    fig, ax = plt.subplots(figsize=(10, 7))
    colors = bjp_wins["ua_exceeds_margin"].map({True: "#B23A47", False: "#2F7AA5"})
    ax.scatter(
        bjp_wins["margin"], bjp_wins["ua_deleted"],
        c=colors, alpha=0.75, edgecolors="white", s=55,
    )
    upper = float(max(bjp_wins["margin"].max(), bjp_wins["ua_deleted"].max()))
    ax.plot([0, upper], [0, upper], color="#9A9AAB", linestyle="--", alpha=0.6, linewidth=1)
    # Label only the 10 most extreme UA-vs-margin offenders to avoid label clutter
    extreme = (
        bjp_wins[bjp_wins["ua_exceeds_margin"]]
        .assign(diff=lambda d: d["ua_deleted"] - d["margin"])
        .sort_values("diff", ascending=False)
        .head(10)
    )
    for _, r in extreme.iterrows():
        ax.annotate(
            r.get("ac_name", str(r["ac_no"])),
            (r["margin"], r["ua_deleted"]),
            fontsize=8, color="#1B1B2A",
            xytext=(6, 4), textcoords="offset points",
        )
    ax.set_xlabel("BJP winning margin (votes)")
    ax.set_ylabel("UA-deleted voters (Under Adjudication, Not Eligible)")
    ax.legend(handles=[
        mpatches.Patch(color="#B23A47", label=f"UA > margin ({n_critical} seats)"),
        mpatches.Patch(color="#2F7AA5", label="UA <= margin"),
    ])
    save_fig(fig, "sir_margin_scatter.png")
    print("  -> sir_margin_scatter.png")

    valid = df[df["pct_deleted"].notna() & df["bjp_swing"].notna()]
    x = valid["pct_deleted"].to_numpy()
    y = valid["bjp_swing"].to_numpy()
    pearson = tuple(stats.pearsonr(x, y))  # type: ignore[arg-type]
    spearman = tuple(stats.spearmanr(x, y))  # type: ignore[arg-type]
    pr, pp = float(pearson[0]), float(pearson[1])
    sr, sp = float(spearman[0]), float(spearman[1])
    print(f"Pearson r (% deleted vs BJP swing): {pr:.3f} (p={pp:.4f})")
    print(f"Spearman rho:                     {sr:.3f} (p={sp:.4f})")

    write_findings({
        "sir_critical_seats": n_critical,
        "sir_pearson_r": round(pr, 3),
        "sir_pearson_p": round(pp, 4),
        "sir_spearman_rho": round(sr, 3),
        "sir_spearman_p": round(sp, 4),
        "total_voters_deleted": int(df["total_deleted"].fillna(0).sum()),
        "total_ua_deleted": int(df["ua_deleted"].fillna(0).sum()),
    })


if __name__ == "__main__":
    main()
