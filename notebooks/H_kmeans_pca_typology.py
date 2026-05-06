"""Advanced 8: K-Means clustering of constituencies into voting archetypes.

Standardize features, run elbow method, fit k=5, project to 2D via PCA, hand-name
each cluster, plot. Cluster column is appended to master.csv for the choropleth.

Outputs:
  data/outputs/figures/kmeans_elbow.png
  data/outputs/figures/kmeans_pca_scatter.png
  data/processed/master_with_clusters.csv
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from _utils import DATA_PROCESSED, load_master, save_fig, write_findings

CLUSTER_FEATURES = [
    "bjp_swing",
    "tmc_swing",
    "turnout_swing",
    "pct_deleted",
    "sc_population_pct",
    "st_population_pct",
    "muslim_pct",
    "margin",
]

ARCHETYPE_HINTS = {
    "high_st": "Jangalmahal Sweep",
    "high_muslim": "Minority Fortress",
    "low_minority_high_turnout": "Urban Flippers",
    "high_deletion": "SIR Battlegrounds",
    "high_leftish": "Congress Splitters",
}


def label_clusters(centers: pd.DataFrame) -> dict[int, str]:
    """Label by the most-extreme standardized centroid feature.
    Each archetype has a (feature, sign) signature; the cluster with the
    highest matching score wins that archetype, then it is removed from the
    pool so two clusters never share a name.
    """
    archetype_signatures = [
        ("Jangalmahal Sweep", [("st_population_pct", +1), ("bjp_swing", +1)]),
        ("Minority Fortress", [("muslim_pct", +1), ("tmc_swing", +1)]),
        ("SIR Battlegrounds", [("pct_deleted", +1)]),
        ("Urban Flippers",    [("urban_pct", +1), ("turnout_swing", +1), ("muslim_pct", -1)]),
        ("Congress Splitters", [("tmc_swing", -1), ("bjp_swing", -1)]),
        ("Mixed",             []),
    ]

    available_clusters = list(centers.index)
    labels: dict[int, str] = {}

    def score(cid, signature):
        if not signature:
            return 0.0
        return sum(centers.loc[cid].get(f, 0) * s for f, s in signature)

    for archetype_name, signature in archetype_signatures:
        if not available_clusters:
            break
        if not signature:
            for cid in available_clusters:
                labels[int(cid)] = archetype_name
            available_clusters = []
            break
        best = max(available_clusters, key=lambda c: score(c, signature))
        if score(best, signature) <= 0:
            continue
        labels[int(best)] = archetype_name
        available_clusters.remove(best)

    for cid in available_clusters:
        labels[int(cid)] = "Mixed"
    return labels


def main() -> None:
    df = load_master()
    feats = [c for c in CLUSTER_FEATURES if c in df.columns]
    X = df[feats].apply(pd.to_numeric, errors="coerce")
    X = X.fillna(X.median(numeric_only=True)).fillna(0)

    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)

    inertias = []
    for k in range(2, 10):
        km = KMeans(n_clusters=k, random_state=42, n_init=10).fit(Xs)
        inertias.append(km.inertia_)

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(range(2, 10), inertias, marker="o")
    ax.set_xlabel("k (clusters)")
    ax.set_ylabel("Inertia")
    save_fig(fig, "kmeans_elbow.png")
    print("  -> kmeans_elbow.png")

    k = 5
    km = KMeans(n_clusters=k, random_state=42, n_init=10).fit(Xs)
    df["cluster"] = km.labels_

    centers_std = pd.DataFrame(km.cluster_centers_, columns=pd.Index(feats))
    cluster_names = label_clusters(centers_std)
    df["cluster_name"] = df["cluster"].map(cluster_names)

    pca = PCA(n_components=2)
    coords = pca.fit_transform(Xs)
    df["pca_x"], df["pca_y"] = coords[:, 0], coords[:, 1]

    archetype_palette = {
        "Jangalmahal Sweep": "#B23A47",
        "Minority Fortress": "#3D8B5E",
        "SIR Battlegrounds": "#D8743C",
        "Urban Flippers": "#2F7AA5",
        "Congress Splitters": "#7A5BAA",
        "Mixed": "#9A9AAB",
    }
    fig, ax = plt.subplots(figsize=(9, 6.5))
    for cid, name in cluster_names.items():
        sub = df[df["cluster"] == cid]
        ax.scatter(
            sub["pca_x"], sub["pca_y"],
            color=archetype_palette.get(name, "#9A9AAB"),
            label=f"{name} (n={len(sub)})",
            s=46, alpha=0.85, edgecolors="white", linewidth=0.8,
        )
    ax.set_xlabel(f"PC1 ({pca.explained_variance_ratio_[0]*100:.1f}%)")
    ax.set_ylabel(f"PC2 ({pca.explained_variance_ratio_[1]*100:.1f}%)")
    ax.legend(loc="best", fontsize=8)
    save_fig(fig, "kmeans_pca_scatter.png")
    print("  -> kmeans_pca_scatter.png")

    out = DATA_PROCESSED / "master_with_clusters.csv"
    df.to_csv(out, index=False)
    print(f"  -> {out}")

    write_findings({
        "kmeans_k": k,
        "kmeans_archetypes": {int(c): n for c, n in cluster_names.items()},
        "kmeans_inertias": [float(v) for v in inertias],
        "pca_explained_var_ratio": [
        round(float(v), 3) for v in pca.explained_variance_ratio_
        ],
    })


if __name__ == "__main__":
    main()
