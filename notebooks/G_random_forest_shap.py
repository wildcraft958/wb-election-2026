"""Advanced 7: Random Forest classifier + SHAP feature attribution.

Predict whether each AC was won by BJP given turnout swing, SIR deletion
rates, demographic features, and 2021 baseline shares. Report 5-fold CV
accuracy and SHAP summary.

Outputs:
  data/outputs/figures/shap_summary.png
  data/outputs/figures/rf_feature_importance.png
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_score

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
    "urban_pct",
    "border_constituency",
]


def main() -> None:
    df = load_master()
    features = [c for c in CANDIDATE_FEATURES if c in df.columns]
    print(f"Using {len(features)} features: {features}")

    X = df[features].apply(pd.to_numeric, errors="coerce")
    medians = X.median(numeric_only=True)
    X = X.fillna(medians).fillna(0)
    y = (df["winner_party"] == "BJP").astype(int)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    rf = RandomForestClassifier(n_estimators=400, random_state=42, n_jobs=-1)
    cv_scores = cross_val_score(rf, X, y, cv=cv, scoring="accuracy")
    print(f"5-fold CV accuracy: {cv_scores.mean():.3f} +/- {cv_scores.std():.3f}")

    rf.fit(X, y)
    importances = pd.Series(rf.feature_importances_, index=features).sort_values()

    fig, ax = plt.subplots(figsize=(8, 0.4 * len(features) + 1))
    ax.barh(list(importances.index), np.asarray(importances.values), color="#FF9933")
    ax.set_xlabel("Mean decrease in impurity")
    save_fig(fig, "rf_feature_importance.png")
    print("  -> rf_feature_importance.png")

    explainer = shap.TreeExplainer(rf)
    shap_vals_raw = explainer.shap_values(X)
    if isinstance(shap_vals_raw, list):
        sv = shap_vals_raw[1]
    elif np.ndim(shap_vals_raw) == 3:
        sv = shap_vals_raw[..., 1]
    else:
        sv = shap_vals_raw

    plt.figure()
    shap.summary_plot(sv, X, feature_names=features, show=False)
    fig = plt.gcf()
    fig.savefig(FIG_DIR / "shap_summary.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("  -> shap_summary.png")

    top3 = importances.tail(3).index.tolist()[::-1]
    write_findings({
        "rf_cv_accuracy_mean": round(float(cv_scores.mean()), 3),
        "rf_cv_accuracy_std": round(float(cv_scores.std()), 3),
        "rf_top3_features": top3,
        "rf_feature_importance": importances.round(3).to_dict(),
    })


if __name__ == "__main__":
    main()
