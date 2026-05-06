"""Shared helpers used by every analysis script.

Single import surface: figure styling, master-data loader, attribution footer.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = REPO_ROOT / "data" / "raw"
DATA_PROCESSED = REPO_ROOT / "data" / "processed"
DATA_OUTPUTS = REPO_ROOT / "data" / "outputs"
FIG_DIR = DATA_OUTPUTS / "figures"
MAP_DIR = DATA_OUTPUTS / "maps"
CAROUSEL_DIR = DATA_OUTPUTS / "linkedin_carousel"

PARTY_MAP = {
    "Bharatiya Janata Party": "BJP",
    "All India Trinamool Congress": "AITC",
    "Indian National Congress": "INC",
    "Communist Party of India  (Marxist)": "CPM",
    "Communist Party of India (Marxist)": "CPM",
    "Indian Secular Front": "ISF",
    "All India Secular Front": "ISF",
    "Aam Janata Unnayan Party": "AJUP",
    "None of the Above": "NOTA",
}

# Muted, editorial palette. Avoid the saturated matplotlib defaults.
PARTY_COLORS = {
    "BJP": "#D8743C",
    "AITC": "#3D8B5E",
    "INC": "#2F7AA5",
    "CPM": "#B23A47",
    "ISF": "#7A5BAA",
    "AJUP": "#C9A24A",
    "OTHER": "#9A9AAB",
}
EDITORIAL_INK = "#1B1B2A"
EDITORIAL_INK_SOFT = "#5A5A70"
EDITORIAL_BG = "#FAF7F2"
EDITORIAL_GRID = "#EEE9DC"
EDITORIAL_ACCENT = "#C9A24A"

AUTHOR = "Animesh Raj"
ATTRIBUTION = (
    "Analysis by Animesh Raj  |  Sources: Wikipedia AC tables (2006-2026), "
    "CEO West Bengal SIR PDF, Datameet shapefile, 2011 District Census Handbook"
)


def _apply_editorial_style() -> None:
    """Set matplotlib rcParams once on import. Calling save_fig later picks
    these up automatically. Tweaks chosen to avoid the AI-default look:
    serif-ish neutral typography, soft grid, deep ink, paper background."""
    plt.rcParams.update({
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": EDITORIAL_INK,
        "axes.labelcolor": EDITORIAL_INK,
        "axes.titlecolor": EDITORIAL_INK,
        "axes.titleweight": "semibold",
        "axes.titlesize": 12,
        "axes.titlepad": 10,
        "axes.labelsize": 10.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": EDITORIAL_GRID,
        "grid.linewidth": 0.7,
        "xtick.color": EDITORIAL_INK_SOFT,
        "ytick.color": EDITORIAL_INK_SOFT,
        "xtick.labelsize": 9.5,
        "ytick.labelsize": 9.5,
        "font.family": ["DejaVu Sans", "Helvetica", "Arial"],
        "font.size": 10.5,
        "legend.frameon": False,
        "legend.fontsize": 9.5,
        "savefig.facecolor": "white",
    })


_apply_editorial_style()


def load_master() -> pd.DataFrame:
    path = DATA_PROCESSED / "master.csv"
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Run scripts/06_clean_and_join.py first."
        )
    df = pd.read_csv(path)
    df["ac_no"] = df["ac_no"].astype(int)
    return df


def save_fig(fig: Figure, name: str, dpi: int = 300) -> Path:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    # Reserve a strip at the bottom for the attribution so it never collides
    # with rotated x-axis tick labels.
    fig.subplots_adjust(bottom=0.18)
    fig.text(
        0.5, 0.01, ATTRIBUTION,
        fontsize=6, color="#666666", ha="center",
    )
    out = FIG_DIR / name
    fig.savefig(out, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return out


def normalize_party(name) -> str:
    if not isinstance(name, str):
        return "OTHER"
    return PARTY_MAP.get(name.strip(), "OTHER")


def safe_int(val) -> int:
    if val is None:
        return 0
    s = str(val).replace(",", "").strip()
    if not s or not s.lstrip("-").isdigit():
        return 0
    return int(s)


def write_findings(numbers: dict, name: str = "findings.json") -> Path:
    """Persist headline numbers so the carousel builder can pick them up."""
    import json
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    out = DATA_PROCESSED / name
    if out.exists():
        existing = json.loads(out.read_text())
        existing.update(numbers)
        numbers = existing
    out.write_text(json.dumps(numbers, indent=2, default=str))
    return out


def acs_to_skip() -> Iterable[int]:
    """Falta repoll on 24 May 2026 - exclude until result publishes."""
    return (144,)
