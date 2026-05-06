"""Advanced 9: OLS regression on signed BJP-vs-TMC margin (% of total votes).

Models the *size* of the margin (positive = BJP, negative = TMC) as a function
of turnout swing, SIR deletions, 2021 baseline shares, and opposition
fragmentation. Reports the full coefficient table, computes VIF, drops any
feature with VIF > 10 and re-fits.

Outputs:
  data/outputs/figures/ols_margin_summary.txt
  data/outputs/figures/ols_residuals_vs_fitted.png
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.outliers_influence import variance_inflation_factor

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from _utils import FIG_DIR, load_master, save_fig, write_findings

CANDIDATE_FEATURES = [
    "turnout_swing",
    "pct_deleted",
    "ua_deleted_pct",
    "bjp_pct_2021",
    "aitc_pct_2021",
    "leftish_pct_2021",
    "third_plus_votes_pct",
    "sc_population_pct",
    "st_population_pct",
    "muslim_pct",
]


def signed_margin(df: pd.DataFrame) -> pd.Series:
    sign = df["winner_party"].map(lambda p: {"BJP": 1, "AITC": -1}.get(p, 0))
    pct = (df["winner_votes"] - df["runner_up_votes"]) / df["total_votes_polled"] * 100
    return sign * pct


def compute_vif(X: pd.DataFrame) -> pd.Series:
    arr = X.to_numpy()
    return pd.Series(
        [variance_inflation_factor(arr, i) for i in range(arr.shape[1])],
        index=X.columns,
    )


def main() -> None:
    df = load_master()
    feats = [c for c in CANDIDATE_FEATURES if c in df.columns]
    X = df[feats].apply(pd.to_numeric, errors="coerce")
    X = X.fillna(X.median(numeric_only=True)).fillna(0)
    y = signed_margin(df)

    vif = compute_vif(X)
    while (vif > 10).any():
        worst = vif.idxmax()
        print(f"  Dropping {worst} (VIF={vif[worst]:.1f})")
        X = X.drop(columns=[worst])
        vif = compute_vif(X)

    Xc = sm.add_constant(X)
    model = sm.OLS(y, Xc).fit()
    print(model.summary())

    summary_path = FIG_DIR / "ols_margin_summary.txt"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(model.summary().as_text())
    print(f"  -> {summary_path}")

    fitted = model.fittedvalues
    residuals = model.resid
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(fitted, residuals, alpha=0.5, s=25, color="#444")
    ax.axhline(0, color="red", linewidth=0.8)
    ax.set_xlabel("Fitted signed BJP margin (% of total votes)")
    ax.set_ylabel("Residual")
    save_fig(fig, "ols_residuals_vs_fitted.png")
    print("  -> ols_residuals_vs_fitted.png")

    write_findings({
        "ols_margin_adj_r2": round(float(model.rsquared_adj), 3),
        "ols_margin_n": int(model.nobs),
        "ols_margin_features": list(X.columns),
        "ols_margin_coefs": {
        k: round(float(v), 3) for k, v in dict(model.params).items()
        },
        "ols_margin_pvalues": {
        k: float(f"{v:.4g}") for k, v in dict(model.pvalues).items()
        },
    })


if __name__ == "__main__":
    main()
