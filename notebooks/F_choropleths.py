"""Module 7: interactive choropleth maps via Folium.

Outputs HTML maps to data/outputs/maps/. Each map: full WB AC mesh, hover
tooltips, color-coded gradient, legend, source attribution in caption.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import folium
import geopandas as gpd
from folium.features import GeoJsonTooltip

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from _utils import DATA_PROCESSED, MAP_DIR

WB_CENTER = [23.5, 87.8]


def make_map(
    gdf: gpd.GeoDataFrame, column: str, legend: str, palette: str, filename: str,
    extra_tooltip: list[str] | None = None,
) -> Path:
    valid = gdf[gdf[column].notna()].copy()
    geojson_data = json.loads(valid.to_json() or "{}")

    m = folium.Map(location=WB_CENTER, zoom_start=7, tiles="CartoDB positron")
    folium.Choropleth(
        geo_data=geojson_data,
        data=valid,
        columns=["ac_no", column],
        key_on="feature.properties.ac_no",
        fill_color=palette,
        fill_opacity=0.8,
        line_opacity=0.2,
        legend_name=legend,
        nan_fill_color="lightgray",
    ).add_to(m)

    tooltip_fields = ["ac_no", "ac_name", column]
    if extra_tooltip:
        tooltip_fields.extend(c for c in extra_tooltip if c in valid.columns)
    aliases = [f.replace("_", " ").title() + ":" for f in tooltip_fields]
    folium.GeoJson(
        geojson_data,
        style_function=lambda _: {"fillOpacity": 0, "color": "#666", "weight": 0.4},
        tooltip=GeoJsonTooltip(fields=tooltip_fields, aliases=aliases),
    ).add_to(m)

    out = MAP_DIR / filename
    out.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(out))
    return out


def main() -> None:
    geo_path = DATA_PROCESSED / "master_geo.geojson"
    if not geo_path.exists():
        print(f"Missing {geo_path}. Run 06_clean_and_join.py first.")
        return

    gdf = gpd.read_file(geo_path)
    if gdf.crs and str(gdf.crs).lower() != "epsg:4326":
        gdf = gdf.to_crs("EPSG:4326")

    targets = [
        ("bjp_swing", "BJP swing 2021->2026 (pp)", "RdYlGn", "map_bjp_swing.html",
         ["winner_party", "margin"]),
        ("pct_deleted", "% voters deleted (SIR)", "OrRd", "map_sir_density.html",
         ["ua_deleted", "winner_party"]),
        ("margin", "Winning margin (votes)", "Blues", "map_margin.html",
         ["winner_party", "winner_name_2026"]),
        ("turnout_swing", "Turnout surge 2021->2026 (pp)", "Purples",
         "map_turnout_swing.html", ["turnout_pct_2026"]),
    ]
    for col, legend, palette, fname, extras in targets:
        if col not in gdf.columns:
            print(f"  (skip {col}: column not in master_geo.geojson)")
            continue
        out = make_map(gdf, col, legend, palette, fname, extras)
        print(f"  -> {out}")


if __name__ == "__main__":
    main()
