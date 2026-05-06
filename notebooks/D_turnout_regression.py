"""Module 5: OLS regression -- turnout surge -> TMC collapse.

Outputs:
  data/outputs/figures/turnout_regression.png
  data/outputs/figures/turnout_regression_summary.txt
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import statsmodels.api as sm

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from _utils import FIG_DIR, load_master, save_fig, write_findings


def main() -> None:
    df = load_master()
    clean = df[["turnout_swing", "tmc_swing"]].dropna()
    if clean.empty:
        print("No usable rows -- need 2021 baseline scraped (script 02).")
        return

    X = sm.add_constant(clean[["turnout_swing"]])
    y = clean["tmc_swing"]
    model = sm.OLS(y, X).fit()
    print(model.summary())

    summary_path = FIG_DIR / "turnout_regression_summary.txt"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(model.summary().as_text())
    print(f"  -> {summary_path}")

    beta = float(model.params["turnout_swing"])
    intercept = float(model.params["const"])
    r2 = float(model.rsquared)
    p = float(model.pvalues["turnout_swing"])

    fig, ax = plt.subplots(figsize=(9, 6))
    ax.scatter(clean["turnout_swing"], clean["tmc_swing"], alpha=0.55, s=40, color="#9467bd")
    xr = np.linspace(clean["turnout_swing"].min(), clean["turnout_swing"].max(), 100)
    ax.plot(xr, intercept + beta * xr, color="red", linewidth=2)
    ax.axhline(0, color="black", linewidth=0.5)
    ax.axvline(0, color="black", linewidth=0.5)
    ax.set_xlabel("Turnout swing 2021 -> 2026 (pp)")
    ax.set_ylabel("TMC vote-share swing (pp)")
    save_fig(fig, "turnout_regression.png")
    print("  -> turnout_regression.png")

    write_findings({
        "ols_beta_turnout": round(beta, 3),
        "ols_intercept": round(intercept, 3),
        "ols_r2": round(r2, 3),
        "ols_p_value": float(f"{p:.4g}"),
        "ols_n": int(model.nobs),
    })


if __name__ == "__main__":
    main()
