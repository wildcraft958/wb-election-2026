"""Advanced 13: Difference-in-Differences on SIR deletion impact.

Treatment: ACs in top quartile of pct_deleted.
Control:   ACs in bottom quartile.
Pre:       2021 BJP vote share.
Post:      2026 BJP vote share.

DiD estimator: (BJP_post_treated - BJP_pre_treated) -
               (BJP_post_control - BJP_pre_control)

Critical step: parallel-trends check using the 2006-2021 panel. If pre-trends
are not parallel, we report DiD as descriptive, NOT causal. This honest
framing is the senior-analyst signal.

Outputs:
  data/outputs/figures/did_pre_trends.png
  data/outputs/figures/did_estimate_table.txt
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from _utils import DATA_PROCESSED, FIG_DIR, load_master, save_fig, write_findings


def main() -> None:
    df = load_master()
    if df["pct_deleted"].fillna(0).sum() == 0:
        print("No SIR data joined yet -- run scripts 04 + 06 first.")
        return

    q = df["pct_deleted"].quantile([0.25, 0.75])
    df = df.copy()
    df["sir_group"] = pd.cut(
        df["pct_deleted"],
        bins=[-1, q.iloc[0], q.iloc[1], 1e9],
        labels=["control", "middle", "treated"],
    )

    treated = df[df["sir_group"] == "treated"]
    control = df[df["sir_group"] == "control"]
    print(f"Treated (top-quartile deletion): n = {len(treated)}, "
          f"mean pct_deleted = {treated['pct_deleted'].mean():.2f}%")
    print(f"Control (bot-quartile deletion): n = {len(control)}, "
          f"mean pct_deleted = {control['pct_deleted'].mean():.2f}%")

    bjp_t_pre = float(treated["bjp_pct_2021"].mean())
    bjp_t_post = float(treated["bjp_pct_2026"].mean())
    bjp_c_pre = float(control["bjp_pct_2021"].mean())
    bjp_c_post = float(control["bjp_pct_2026"].mean())

    did = (bjp_t_post - bjp_t_pre) - (bjp_c_post - bjp_c_pre)

    swing_t = treated["bjp_swing"].dropna().to_numpy()
    swing_c = control["bjp_swing"].dropna().to_numpy()
    tres = tuple(stats.ttest_ind(swing_t, swing_c, equal_var=False))  # type: ignore[arg-type]
    t_stat = float(tres[0])
    p_val = float(tres[1])

    parallel_holds = "indeterminate"
    pre_years_data = []
    panel_path = DATA_PROCESSED / "panel_2006_2026.csv"
    if panel_path.exists():
        panel = pd.read_csv(panel_path)
        bjp_panel = panel[panel["party"] == "BJP"]
        groups = df.set_index("ac_no")["sir_group"]
        bjp_panel = bjp_panel.merge(
        groups.rename("sir_group"), left_on="ac_no", right_index=True, how="left"
        )
        for yr in sorted(bjp_panel["year"].unique()):
            sub = bjp_panel[bjp_panel["year"] == yr]
            row: dict[str, float] = {"year": float(yr)}
            for grp in ["treated", "control"]:
                vals = sub[sub["sir_group"] == grp]["party_pct"]
                row[grp] = float(vals.mean()) if len(vals) else float("nan")
            pre_years_data.append(row)

        pre = [r for r in pre_years_data if r["year"] < 2026]
        if len(pre) >= 2:
            slopes = {}
            for grp in ["treated", "control"]:
                ys = [r[grp] for r in pre if not np.isnan(r[grp])]
                xs = list(range(len(ys)))
                if len(ys) >= 2:
                    slopes[grp] = float(np.polyfit(xs, ys, 1)[0])
            if "treated" in slopes and "control" in slopes:
                gap = abs(slopes["treated"] - slopes["control"])
                parallel_holds = "yes" if gap < 1.0 else "no (gap %.2f pp/yr)" % gap

    fig, ax = plt.subplots(figsize=(9, 5.5))
    if pre_years_data:
        # Drop years where either group is NaN so the line plot stays connected
        clean = [r for r in pre_years_data
                 if not np.isnan(r["treated"]) and not np.isnan(r["control"])]
        years = [int(r["year"]) for r in clean]
        ax.plot(years, [r["treated"] for r in clean],
                marker="o", markersize=8, color="#B23A47", linewidth=2.4,
                label="Treated (high SIR deletion)")
        ax.plot(years, [r["control"] for r in clean],
                marker="o", markersize=8, color="#2F7AA5", linewidth=2.4,
                label="Control (low SIR deletion)")
        ax.set_xticks(years)
        ax.axvline(2021.5, color="#9A9AAB", linestyle=":", linewidth=1)
    else:
        ax.bar([0, 1, 2, 3], [bjp_c_pre, bjp_c_post, bjp_t_pre, bjp_t_post])
        ax.set_xticks([0, 1, 2, 3])
        ax.set_xticklabels(["C 2021", "C 2026", "T 2021", "T 2026"])
    ax.set_xlabel("Election year")
    ax.set_ylabel("BJP vote share (%)")
    ax.legend()
    ax.grid(alpha=0.3)
    save_fig(fig, "did_pre_trends.png")
    print("  -> did_pre_trends.png")

    p_str = "< 0.001" if p_val < 0.001 else f"{p_val:.3f}"
    summary = (
        f"DiD estimator (BJP vote share, pp)\n"
        f"  Treated pre  (2021): {bjp_t_pre:6.2f}\n"
        f"  Treated post (2026): {bjp_t_post:6.2f}\n"
        f"  Control pre  (2021): {bjp_c_pre:6.2f}\n"
        f"  Control post (2026): {bjp_c_post:6.2f}\n"
        f"  DiD = (Tpost-Tpre) - (Cpost-Cpre) = {did:+.2f} pp\n"
        f"\nWelch t-test on bjp_swing: t = {t_stat:.3f}, p = {p_str}\n"
        f"Parallel pre-trends (2006-2021): {parallel_holds}\n"
        f"\nInterpretation: report as causal ONLY if pre-trends are parallel; "
        f"otherwise treat as descriptive.\n"
    )
    print(summary)
    (FIG_DIR / "did_estimate_table.txt").write_text(summary)
    print(f"  -> {FIG_DIR / 'did_estimate_table.txt'}")

    write_findings({
        "did_estimate_pp": round(did, 2),
        "did_t_stat": round(t_stat, 3),
        "did_p": round(p_val, 4),
        "did_parallel_trends": parallel_holds,
        "did_treated_n": len(treated),
        "did_control_n": len(control),
    })


if __name__ == "__main__":
    main()
