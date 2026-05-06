"""Advanced 12: defection network + t-test on BJP swing in defected ACs.

Reads data/raw/defections/defections.csv (output of script 05). Builds a
directed graph by party, then partitions 2026 ACs into "had defection event"
vs "did not", and runs a two-sample t-test on BJP swing.

Outputs:
  data/outputs/figures/defection_network.png
  data/outputs/figures/defection_swing_ttest.png
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from _utils import DATA_RAW, load_master, save_fig, write_findings


def main() -> None:
    defection_csv = DATA_RAW / "defections" / "defections.csv"
    if not defection_csv.exists():
        print(
            "No defections.csv. Run scripts/05_curate_defections.py and "
            "fill in the seed file before re-running."
        )
        return

    defections = pd.read_csv(defection_csv)
    df = load_master()

    G = nx.DiGraph()
    counts = defections.groupby(["from_party", "to_party"]).size()
    edges = counts.to_frame("weight").reset_index()
    for _, e in edges.iterrows():
        G.add_edge(str(e["from_party"]), str(e["to_party"]), weight=int(e["weight"]))

    fig, ax = plt.subplots(figsize=(8, 8))
    pos = nx.circular_layout(G)
    weights = [G[u][v]["weight"] for u, v in G.edges()]
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=2400, node_color="#dddddd")
    nx.draw_networkx_labels(G, pos, ax=ax, font_size=11, font_weight="bold")
    nx.draw_networkx_edges(
        G, pos, ax=ax, width=[max(1, w / 2) for w in weights],
        arrowstyle="->", arrowsize=20, edge_color="#444",
        connectionstyle="arc3,rad=0.15",
    )
    edge_labels = {(u, v): G[u][v]["weight"] for u, v in G.edges()}
    nx.draw_networkx_edge_labels(G, pos, edge_labels=edge_labels, ax=ax, font_size=9)
    ax.axis("off")
    save_fig(fig, "defection_network.png")
    print("  -> defection_network.png")

    defected_acs = set(defections["ac_no"].dropna().astype(int).tolist())
    df["had_defection"] = df["ac_no"].isin(list(defected_acs))
    swing_yes = df.loc[df["had_defection"], "bjp_swing"].dropna().to_numpy()
    swing_no = df.loc[~df["had_defection"], "bjp_swing"].dropna().to_numpy()

    if len(swing_yes) < 5 or len(swing_no) < 5:
        print(
            f"Too few rows for a t-test (yes={len(swing_yes)}, no={len(swing_no)}). "
            "Curate more defection rows."
        )
        return

    tres = tuple(stats.ttest_ind(swing_yes, swing_no, equal_var=False))  # type: ignore[arg-type]
    t_stat = float(tres[0])
    p_val = float(tres[1])
    print(f"BJP swing: defected n={len(swing_yes)}, mean={swing_yes.mean():+.2f} pp")
    print(f"          non-def. n={len(swing_no)}, mean={swing_no.mean():+.2f} pp")
    print(f"Welch t = {t_stat:.3f}, p = {p_val:.4f}")

    # Trim extreme outliers visually (very small 2021 baselines produce
    # large numerical swings) so the box quartiles stay legible.
    all_vals = np.concatenate([swing_no, swing_yes])
    lo, hi = np.percentile(all_vals, [1, 99])
    pad = (hi - lo) * 0.08
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.boxplot([swing_no, swing_yes], tick_labels=["No defection", "Defection"],
               showfliers=False, widths=0.55)
    ax.scatter(np.ones(len(swing_no)) + np.random.uniform(-0.10, 0.10, len(swing_no)),
               swing_no, alpha=0.45, s=18, color="#2F7AA5", edgecolors="white", linewidths=0.4)
    ax.scatter(np.full(len(swing_yes), 2) + np.random.uniform(-0.10, 0.10, len(swing_yes)),
               swing_yes, alpha=0.85, s=28, color="#B23A47", edgecolors="white", linewidths=0.6)
    ax.axhline(0, color="#9A9AAB", linewidth=0.7, linestyle="--")
    ax.set_ylim(lo - pad, hi + pad)
    ax.set_ylabel("BJP swing (pp)")
    save_fig(fig, "defection_swing_ttest.png")
    print("  -> defection_swing_ttest.png")

    write_findings({
        "defections_total": int(len(defections)),
        "defections_unique_acs": int(len(defected_acs)),
        "defection_ttest_t": round(t_stat, 3),
        "defection_ttest_p": round(p_val, 4),
        "defection_mean_swing_yes": round(float(swing_yes.mean()), 2),
        "defection_mean_swing_no": round(float(swing_no.mean()), 2),
    })


if __name__ == "__main__":
    main()
