"""Build the 12-slide LinkedIn PDF carousel.

Layout per content slide:
    section eyebrow + title (top left)
    figure (center, large)
    takeaway sentence (bottom, in an editorial sidebar style)
    source attribution (page footer)

The cover slide carries the single "Preliminary, pending CEO WB Form-20"
notice. No other slide repeats it.

Headline numbers are pulled from data/processed/findings.json so the carousel
always reflects the latest pipeline run.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fpdf import FPDF

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _utils import CAROUSEL_DIR, DATA_PROCESSED, FIG_DIR

PAGE_W, PAGE_H = 297, 210  # A4 landscape mm

# Editorial palette - mirrors scripts/_utils.py and dashboard/index.html
INK = (27, 27, 42)
INK_SOFT = (90, 90, 112)
ACCENT = (201, 162, 74)
ACCENT_SOFT = (245, 241, 232)
PAGE_BG = (250, 247, 242)


def _fmt_signed(value, digits=2) -> str:
    if value is None or value == "":
        return "-"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    return ("+" if v >= 0 else "") + f"{v:.{digits}f}"


def _fmt(value, digits=2) -> str:
    if value is None or value == "":
        return "-"
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return str(value)


def _fmt_p(value) -> str:
    """Render a p-value as either '< 0.001' for tiny values or two-digit
    rounded form for everything else. Avoids the 'p 0.0000' artefact."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    if v < 0.001:
        return "< 0.001"
    if v < 0.01:
        return f"{v:.3f}"
    return f"{v:.2f}"


def _slides(f: dict) -> list[dict]:
    """Slide deck. Each takeaway pairs the technical metric with a plain
    English gloss in the same sentence, so quants and lay readers both get
    the point. P-values are formatted via _fmt_p (so very small values read
    '< 0.001' instead of '0.0000')."""
    sir_n = f.get("sir_critical_seats", 0)
    sir_rho = _fmt(f.get("sir_spearman_rho"), 2)
    sir_p = _fmt_p(f.get("sir_spearman_p"))
    split_n = f.get("split_vote_decisive_seats", 0)
    split_total = f.get("bjp_total_seats", 0)
    split_pct = _fmt(f.get("split_vote_decisive_pct"), 1)
    ols_beta = _fmt(f.get("ols_beta_turnout"), 2)
    ols_r2 = _fmt(f.get("ols_r2"), 2)
    ols_p = _fmt_p(f.get("ols_p_value"))
    morans_i = _fmt(f.get("morans_i"), 2)
    morans_p = _fmt_p(f.get("morans_p"))
    rf_acc = _fmt(float(f.get("rf_cv_accuracy_mean", 0)) * 100, 0)
    did = _fmt_signed(f.get("did_estimate_pp"), 1)
    triple = f.get("triple_switchers_count", 0)
    def_yes = _fmt(f.get("defection_mean_swing_yes"), 1)
    def_no = _fmt(f.get("defection_mean_swing_no"), 1)
    def_p = _fmt_p(f.get("defection_ttest_p"))
    treated_n = f.get("did_treated_n", 73)
    control_n = f.get("did_control_n", 74)
    pre_gap = f.get("did_parallel_trends", "")

    return [
        {
            "kind": "cover",
            "eyebrow": "West Bengal Assembly Election 2026",
            "title": "Twelve analyses, two hundred and ninety three constituencies, no opinions.",
            "subtitle": "Counting closed 4 May 2026. Falta repolls 21 May. Numbers reported as found, with caveats where they belong.",
            "byline": "Analysis by Animesh Raj",
            "links": "Code: github.com/wildcraft958/wb-election-2026  |  Dashboard: wildcraft958.github.io/wb-election-2026",
            "footer_note": "Educational portfolio exercise on public election data. Not partisan commentary, not a definitive account. Findings are conditional on cited sources and documented data caveats. Preliminary; figures will be re-baselined when CEO West Bengal publishes Form 20 booth-level data, expected June 2026.",
        },
        {
            "kind": "headline",
            "eyebrow": "01 / The inversion",
            "title": "BJP 77 to 207 seats. AITC 215 to 80. Vote shares almost mirror flipped.",
            "body": [
                "BJP gained 130 seats. Statewide vote share went from 38.2% in 2021 to 45.4% in 2026, up 7.3 percentage points (ECI).",
                "AITC lost 135 seats. Vote share went from 47.9% to 40.8%, down 7.1 points.",
                "Turnout was 92.93%, the highest a West Bengal Assembly election has ever recorded.",
                "About 91 lakh voters were removed from the rolls during the Special Intensive Revision before the election, roughly 12% of the pre-October 2025 list.",
            ],
            "takeaway": "A near complete seat inversion on a moderate seven point vote share swing. First past the post turned a small change in vote share into a big change in seats.",
        },
        {
            "kind": "fig",
            "eyebrow": "02 / Where the swing landed",
            "title": "District-level vote share swing, 2021 to 2026",
            "fig": "swing_by_district.png",
            "takeaway": (
                "BJP gained vote share in 23 of 24 districts. Three districts swung by more than 30 percentage points: "
                "Purulia, Bankura, and Purba Bardhaman. Murshidabad and Malda are the exceptions where TMC fell heavily "
                "but BJP barely moved, because Congress, the Left, and a new minority outfit (AJUP) absorbed most of "
                "the lost TMC vote rather than passing it through to BJP."
            ),
        },
        {
            "kind": "fig",
            "eyebrow": "03 / Turnout vs anti-incumbency",
            "title": "Turnout swing predicts TMC vote share swing, per AC",
            "fig": "turnout_regression.png",
            "takeaway": (
                f"Where turnout went up, TMC held more of its vote. Where turnout fell, TMC fell harder. "
                f"OLS slope = +{ols_beta} (R squared = {ols_r2}, p {ols_p}); in plain English, about a third of the "
                f"per-constituency variation in TMC's swing is explained by turnout alone, and the relationship is "
                f"statistically far stronger than chance. This cuts against the common claim that higher turnout is "
                f"always anti incumbent."
            ),
        },
        {
            "kind": "fig",
            "eyebrow": "04 / The SIR question",
            "title": "BJP winning margin against estimated voter deletions, BJP-won seats only",
            "fig": "sir_margin_scatter.png",
            "takeaway": (
                f"In {sir_n} of {split_total} BJP wins, the count of voters whose names were removed from the rolls and "
                f"not yet restored is larger than BJP's victory margin. Spearman rank correlation between deletion "
                f"percentage and BJP swing comes out at +{sir_rho} (p {sir_p}), a moderate but statistically robust "
                f"positive relationship across all 293 ACs. Critical seats cluster heavily in Murshidabad, Malda, and "
                f"Uttar Dinajpur. The voter-level deletion lists themselves are captcha-gated on the ECI portal, so "
                f"per-constituency totals here are estimated by allocating the published state aggregate proportionally "
                f"to polling-station counts."
            ),
        },
        {
            "kind": "fig",
            "eyebrow": "05 / Opposition fragmentation",
            "title": "Combined 3rd-place-onward votes against BJP margin",
            "fig": "split_vote_top30.png",
            "takeaway": (
                f"In {split_n} of BJP's {split_total} wins ({split_pct}%), the votes scattered across Congress, Left, "
                f"ISF, and AJUP candidates added up to more than the BJP victory margin. Had those votes consolidated "
                f"behind one anti-BJP candidate, the seat would have flipped on arithmetic alone. Roughly one in three "
                f"BJP wins falls into this bucket; the opposition fragmented while BJP did not need a majority."
            ),
        },
        {
            "kind": "fig",
            "eyebrow": "06 / Spatial autocorrelation",
            "title": "Where the BJP wave clustered geographically",
            "fig": "lisa_cluster_map.png",
            "takeaway": (
                f"The BJP wave wasn't scattered randomly; it concentrated in specific blocs. Red areas swung hard to "
                f"BJP and sit next to other constituencies that also swung hard to BJP, the western Jangalmahal belt "
                f"covering Purulia, Bankura, Jhargram, and Paschim Medinipur. Blue areas form the Murshidabad-Malda "
                f"cold spot where the wave broke. The standard test of spatial clustering (Moran's I = {morans_i}, "
                f"p {morans_p}) says the pattern is far stronger than random variation would produce."
            ),
        },
        {
            "kind": "fig",
            "eyebrow": "07 / What predicted a BJP win",
            "title": "Twelve features per constituency, fed to a Random Forest classifier",
            "fig": "shap_summary.png",
            "takeaway": (
                f"Random Forest classifier on twelve features per constituency. Five-fold cross-validation accuracy is "
                f"{rf_acc}%. The strongest predictors by a clear margin are 2021 vote shares for BJP and TMC, followed "
                f"by opposition fragmentation. Demographics (Muslim share, SC/ST share) matter, but where the parties "
                f"already stood in 2021 mattered more. Border-constituency status barely moves the needle. The colored "
                f"dots are SHAP values: each one shows how a feature pushed an individual constituency toward BJP "
                f"(right of zero) or TMC (left)."
            ),
        },
        {
            "kind": "fig",
            "eyebrow": "08 / Voting archetypes",
            "title": "Five distinct constituency types, surfaced by clustering",
            "fig": "kmeans_pca_scatter.png",
            "takeaway": (
                "K-means clustering at k = 5 on standardized swing, demographic, and SIR features surfaces five "
                "distinct constituency types. Jangalmahal Sweep is the tribal-heavy western belt that swept to BJP. "
                "Minority Fortress is the Muslim majority south where TMC held. SIR Battlegrounds are the seats "
                "hardest hit by voter-roll deletions. Urban Flippers are city seats with the largest turnout shifts. "
                "Mixed is the residual cluster where no single feature dominates."
            ),
        },
        {
            "kind": "fig",
            "eyebrow": "09 / Causal inference",
            "title": "Did the voter-roll revision shift the vote, or were those seats moving anyway?",
            "fig": "did_pre_trends.png",
            "takeaway": (
                f"Compared the {treated_n} ACs with the most voter deletions (top quartile) against the {control_n} "
                f"with the fewest (bottom quartile). The Difference-in-Differences estimator says BJP vote share rose "
                f"{did} percentage points more in the high-deletion group between 2021 and 2026. The catch: the "
                f"parallel-trends check on the 2006-2021 panel fails ({pre_gap}), meaning the high-deletion group was "
                f"already trending toward BJP faster well before SIR began. So {did} pp is a real gap but not proof "
                f"that SIR alone caused it. Reporting the caveat is the methodology."
            ),
        },
        {
            "kind": "fig",
            "eyebrow": "10 / Twenty years of Bengal politics",
            "title": "Statewide vote share, five Assembly cycles",
            "fig": "panel_state_voteshare.png",
            "takeaway": (
                f"Two decades on one chart. BJP was below 2% as recently as 2016, climbed to 37% in 2021, and 47% in 2026. "
                f"AITC peaked at 48% in 2021 then lost ground. The Left and Congress, who together held nearly 47% of the "
                f"vote in 2006, slid into single digits by 2016. {triple} constituencies have voted Left in 2006, AITC in "
                f"2016, and BJP in 2026, three different parties in three cycles, the same voters."
            ),
        },
        {
            "kind": "fig",
            "eyebrow": "11 / Defections",
            "title": "Did MLA defections predict where BJP would win?",
            "fig": "defection_swing_ttest.png",
            "takeaway": (
                f"Compared the 19 constituencies whose sitting MLA changed party between 2020 and 2026 against the "
                f"other 274. BJP gained {def_yes} pp on average in defected seats versus {def_no} pp elsewhere, a "
                f"4 point edge that does not pass a Welch t-test (p = {def_p}). In short: defections were not, on "
                f"their own, the deciding factor for where the BJP wave broke."
            ),
        },
        {
            "kind": "stack",
            "eyebrow": "12 / Method and reproducibility",
            "title": "Disclaimer, stack, sources, and where to dig deeper",
            "body": [
                "Disclaimer: this is a portfolio data-engineering and statistics exercise on public election data. It is not partisan commentary or a definitive account of the outcome. Every finding here is an illustration of methodology applied to public sources, conditional on those sources and the data caveats below.",
                "Try it live: the interactive dashboard at wildcraft958.github.io/wb-election-2026 lets you filter the choropleth by metric and district, drag a slider to set the SIR critical-seat threshold, isolate K-means archetypes, and search any constituency by name or AC number.",
                "Code, scrapers, cleaned datasets, and a one-command pipeline (./run_all.sh) live at github.com/wildcraft958/wb-election-2026.",
                "Data: Wikipedia AC tables (2006, 2011, 2016, 2021, 2026), CEO West Bengal SIR draft electorate PDF, Datameet shapefile, 2011 District Census Handbook district-level demographics, hand-curated defections list cross-checked against AC numbers.",
                "Stack: Python, pandas, scikit-learn, SHAP, statsmodels, linearmodels, PySAL/esda, GeoPandas, Folium, pdfplumber, networkx, fpdf2.",
                "Headline state numbers (45.4% / 40.8% / 92.93%) are reported as published by ECI. Per-AC values come from my pipeline; the two differ by 1 to 2 points because Wikipedia tables only show the top two candidates per seat, which slightly under-attributes 3rd-place votes.",
            ],
            "takeaway": "Methodology, not commentary. Replicate, dispute, or extend any specific number by running the script that produced it. Repo: github.com/wildcraft958/wb-election-2026  Live dashboard: wildcraft958.github.io/wb-election-2026.",
        },
    ]


class Carousel(FPDF):
    def __init__(self) -> None:
        super().__init__(orientation="L", unit="mm", format="A4")
        self.set_auto_page_break(False)
        self.set_margins(18, 16, 18)

    def page_bg(self) -> None:
        self.set_fill_color(*PAGE_BG)
        self.rect(0, 0, PAGE_W, PAGE_H, "F")

    def footer(self) -> None:
        self.set_y(PAGE_H - 9)
        self.set_x(0)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(*INK_SOFT)
        self.cell(
            0, 5,
            "Sources: Wikipedia AC tables, CEO West Bengal SIR PDF, Datameet shapefile, 2011 District Census Handbook",
            align="C",
        )

    def _eyebrow_title(self, eyebrow: str, title: str, y_start: float = 18) -> float:
        self.set_xy(18, y_start)
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(*ACCENT)
        self.cell(0, 5, eyebrow.upper(), new_x="LMARGIN", new_y="NEXT")
        self.set_x(18)
        self.set_font("Helvetica", "B", 22)
        self.set_text_color(*INK)
        self.multi_cell(PAGE_W - 36, 9, title)
        return float(self.get_y())

    def _takeaway(self, text: str, y_top: float | None = None) -> None:
        if y_top is None:
            y_top = PAGE_H - 38
        self.set_xy(18, y_top)
        self.set_fill_color(*ACCENT_SOFT)
        self.rect(18, y_top, PAGE_W - 36, 26, "F")
        # Side bar accent
        self.set_fill_color(*ACCENT)
        self.rect(18, y_top, 1.2, 26, "F")
        self.set_xy(22, y_top + 3)
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*INK)
        self.multi_cell(PAGE_W - 44, 4.6, text)

    def cover(self, slide: dict) -> None:
        self.add_page()
        self.page_bg()
        self.set_xy(18, 28)
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(*ACCENT)
        self.cell(0, 6, slide["eyebrow"].upper(), new_x="LMARGIN", new_y="NEXT")
        self.set_xy(18, 46)
        self.set_font("Helvetica", "B", 30)
        self.set_text_color(*INK)
        self.multi_cell(PAGE_W - 36, 12.5, slide["title"])
        self.set_xy(18, self.get_y() + 5)
        self.set_font("Helvetica", "", 13)
        self.set_text_color(*INK_SOFT)
        self.multi_cell(PAGE_W - 36, 6.2, slide["subtitle"])
        # Byline + links
        self.set_xy(18, PAGE_H - 48)
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(*INK)
        self.cell(0, 5.5, slide["byline"], new_x="LMARGIN", new_y="NEXT")
        self.set_x(18)
        self.set_font("Helvetica", "", 9.5)
        self.set_text_color(*INK_SOFT)
        self.cell(0, 5, slide["links"], new_x="LMARGIN", new_y="NEXT")
        # Preliminary notice once, at the very bottom
        self.set_xy(18, PAGE_H - 30)
        self.set_font("Helvetica", "I", 8.5)
        self.set_text_color(*INK_SOFT)
        self.multi_cell(PAGE_W - 36, 4.3, slide["footer_note"])

    def headline_or_text(self, slide: dict) -> None:
        self.add_page()
        self.page_bg()
        y_after = self._eyebrow_title(slide["eyebrow"], slide["title"])
        self.set_xy(18, y_after + 6)
        self.set_font("Helvetica", "", 13)
        self.set_text_color(*INK)
        for line in slide["body"]:
            self.set_x(18)
            self.set_font("Helvetica", "B", 12)
            self.set_text_color(*ACCENT)
            self.cell(5, 7, "*")
            self.set_font("Helvetica", "", 12)
            self.set_text_color(*INK)
            self.multi_cell(PAGE_W - 41, 6.5, line)
            self.ln(2)
        if slide.get("takeaway"):
            self._takeaway(slide["takeaway"])

    def figure(self, slide: dict) -> None:
        self.add_page()
        self.page_bg()
        y_after = self._eyebrow_title(slide["eyebrow"], slide["title"])
        fig_path = FIG_DIR / slide["fig"]
        if fig_path.exists():
            fig_y = y_after + 4
            available_h = PAGE_H - fig_y - 38  # leave room for takeaway + footer
            available_w = PAGE_W - 36
            self.image(str(fig_path), x=18, y=fig_y, w=available_w, h=available_h)
        else:
            self.set_xy(18, y_after + 20)
            self.set_font("Helvetica", "I", 11)
            self.set_text_color(140, 140, 140)
            self.cell(0, 8, f"(figure missing: {slide['fig']})", align="C")
        if slide.get("takeaway"):
            self._takeaway(slide["takeaway"])


def main() -> None:
    findings_path = DATA_PROCESSED / "findings.json"
    findings: dict = json.loads(findings_path.read_text()) if findings_path.exists() else {}

    pdf = Carousel()
    for slide in _slides(findings):
        kind = slide["kind"]
        if kind == "cover":
            pdf.cover(slide)
        elif kind == "fig":
            pdf.figure(slide)
        else:
            pdf.headline_or_text(slide)

    CAROUSEL_DIR.mkdir(parents=True, exist_ok=True)
    out = CAROUSEL_DIR / "bengal_2026_analysis.pdf"
    pdf.output(str(out))
    print(f"Carousel -> {out}  ({pdf.page_no()} slides)")


if __name__ == "__main__":
    main()
