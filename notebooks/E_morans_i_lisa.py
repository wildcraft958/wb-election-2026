"""Module 6: spatial autocorrelation of BJP swing.

Moran's I (global) + LISA cluster map (local). Tests whether the BJP wave
clustered geographically vs being randomly distributed.

Outputs:
  data/outputs/figures/morans_scatter.png
  data/outputs/figures/lisa_cluster_map.png
"""

from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
from esda.moran import Moran, Moran_Local
from libpysal.weights import Queen
from splot.esda import lisa_cluster, plot_moran

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from _utils import DATA_PROCESSED, FIG_DIR, write_findings


def main() -> None:
    geo_path = DATA_PROCESSED / "master_geo.geojson"
    if not geo_path.exists():
        print(f"Missing {geo_path}. Run 06_clean_and_join.py with shapefile in place.")
        return

    gdf = gpd.read_file(geo_path)
    gdf = gdf[gdf["bjp_swing"].notna()].copy()
    if len(gdf) < 50:
        print(f"Too few polygons with BJP swing ({len(gdf)}). Aborting.")
        return

    w = Queen.from_dataframe(gdf, use_index=False)
    w.transform = "r"

    moran = Moran(gdf["bjp_swing"], w)
    print(f"Moran's I = {moran.I:.4f} | E[I] = {moran.EI:.4f} | "
          f"p (sim) = {moran.p_sim:.4f}")

    fig, _ax = plot_moran(moran, zstandard=True, figsize=(8, 7))
    fig.savefig(FIG_DIR / "morans_scatter.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("  -> morans_scatter.png")

    moran_loc = Moran_Local(gdf["bjp_swing"], w)
    fig, ax = lisa_cluster(moran_loc, gdf, p=0.05, figsize=(11, 8))
    ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(FIG_DIR / "lisa_cluster_map.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("  -> lisa_cluster_map.png")

    write_findings({
        "morans_i": round(float(moran.I), 4),
        "morans_p": round(float(moran.p_sim), 4),
        "morans_n": int(len(gdf)),
    })


if __name__ == "__main__":
    main()
