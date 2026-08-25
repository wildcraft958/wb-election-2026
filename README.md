# West Bengal 2026 Assembly Election: Data Analytics

**By Animesh Raj.** Twelve analyses across 293 constituencies and five Assembly cycles. Numbers reported as found.

- Live interactive dashboard: https://wildcraft958.github.io/wb-election-2026
- Twelve-slide PDF carousel: [`data/outputs/linkedin_carousel/bengal_2026_analysis.pdf`](data/outputs/linkedin_carousel/bengal_2026_analysis.pdf)
- Cleaned datasets: [`data/processed/`](data/processed/)

> ## Disclaimer
>
> This is a **portfolio data-engineering and statistics exercise on publicly available election data**. It is not partisan commentary, journalism, or a definitive account of the 2026 West Bengal Assembly Election outcome. Every finding here is an illustration of methodology applied to public sources (Wikipedia AC tables, CEO West Bengal SIR PDF, Datameet shapefiles, 2011 Census, hand-curated defection news clippings) and is conditional on those sources plus the documented data caveats below. Headline state numbers (45.4%, 40.8%, 92.93%) are the published ECI values, quoted rather than computed. Numbers computed here from per-AC Wikipedia tables differ from them by more than rounding: this pipeline's own aggregates give BJP 47.03%, AITC 38.84% and turnout 85.73%. Those gaps are stated openly in the caveats below rather than smoothed over, and no attempt is made to present the computed values as if they were official. Anyone is welcome to replicate, dispute, or extend any specific number by running the script that produced it (`./run_all.sh`).

## Headline findings (real numbers from the published ECI tally)

| Metric | Value |
|---|---|
| BJP seats | 207 (up from 77 in 2021) |
| AITC seats | 80 (down from 215) |
| BJP vote share swing | +7.3 pp (38.2% to 45.4%), ECI |
| AITC vote share swing | -7.1 pp (47.9% to 40.8%), ECI |
| Statewide turnout | 92.93% (ECI, highest ever) |
| Voters removed during SIR | 60.5 lakh, 7.9% of the pre-SIR roll (this pipeline) |

The first three rows are quoted from the published ECI tally. The fourth is computed here, and it is **not** the ~91 lakh figure reported in press coverage. This pipeline's own inputs give a pre-SIR roll of 76,637,529 and a post-SIR roll of 70,582,986, a difference of 60.5 lakh. Aggregating the per-AC estimates instead gives 62.22 lakh (8.12%), slightly higher because the per-AC deletion is clipped at zero and so cannot offset ACs whose post-SIR roll exceeds their proportional pre-SIR estimate. Both figures are reported rather than reconciled to the press number, because the press number is not derivable from the sources used here. Analysis 04 rests on the per-AC estimates, not on any state aggregate.

## What the analyses say

| # | Analysis | Key result |
|---|---|---|
| 02 | District-level swing | BJP gained vote share in all 24 districts. Three swung over 30 pp (Purulia, Bankura, Purba Bardhaman). |
| 03 | Turnout regression (OLS) | Slope +0.53, R² = 0.34, p < 0.001. Where turnout fell, TMC fell harder. |
| 04 | SIR deletion impact | In 27 of 207 BJP wins, estimated voter deletions exceed the BJP margin. Spearman ρ = +0.39, p < 0.001. |
| 05 | Opposition fragmentation | In 68 of 207 BJP wins (33%), 3rd-place-onward votes alone exceed BJP margin. |
| 06 | Spatial autocorrelation | Moran's I = 0.46, p = 0.001. Wave clustered in Jangalmahal; cold spot in Murshidabad-Malda. |
| 07 | Random Forest + SHAP | 88% CV accuracy. 2021 baseline vote shares dominate predictions. |
| 08 | K-means typology (k=5) | Five archetypes: Jangalmahal Sweep, Minority Fortress, SIR Battlegrounds, Urban Flippers, Mixed. |
| 09 | OLS margin model | Adjusted R², coefficient table, residual diagnostics. |
| 10 | DiD on SIR exposure | +9.2 pp gap; parallel-trends fail (5.02 pp/yr gap), so descriptive, not causal. |
| 11 | 5-cycle panel 2006-2026 | 85 ACs voted Left → TMC → BJP across the three cycles. |
| 12 | Defection network | Welch t-test p = 0.33; defections did not, on their own, predict where the wave broke. |

A booth-level Form-20 + Benford's Law analysis is deferred until CEO West Bengal publishes Form-20 (expected June 2026). Parser scaffold lives in `scripts/07_parse_form20.py`.

## Reproduce

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium  # only used by future scrapers

./run_all.sh
```

Pipeline regenerates `data/processed/master.csv`, the figures under `data/outputs/`, and the LinkedIn carousel PDF.

To open the dashboard locally:
```bash
cd dashboard && python -m http.server 8765
# open http://localhost:8765
```

## Method and caveats

- Headline state numbers (45.4% / 40.8% / 92.93%) are the published ECI values, quoted and not computed here.
- **The aggregates this pipeline computes do not match those ECI values, and the gap is larger than rounding.** Summing per-AC data gives BJP 47.03%, AITC 38.84% and turnout 85.73%, against ECI's 45.4%, 40.8% and 92.93%. Two known causes: Wikipedia AC tables expose only the top two candidates per seat, so party votes are present for just 275 of 293 ACs for BJP and 258 of 293 for AITC while the denominator covers all 293; and the elector counts here come from the CEO WB SIR roll (70.58M), whereas ECI's 92.93% turnout implies a final roll of about 65.1M. Every statewide figure computed from this data should therefore be read as internal to the pipeline, not as an official tally. Relative patterns (correlation, regression, clustering) are unaffected, since they depend on variation across ACs rather than on the levels.
- AC-level SIR deletions are **not** an allocation of the ~91 lakh press figure. `scripts/06_clean_and_join.py` allocates the pre-SIR roll (76,637,529) across ACs proportionally to polling-station counts, subtracts each AC's post-SIR electors, and clips the result at zero. The statewide difference is 60.5 lakh; the per-AC estimates sum to 62.22 lakh, the gap being an artifact of that clipping. The voter-level deletion lists are captcha-gated on the ECI portal, which is why a proxy is used at all. The 29.7% urban-area share applied per AC is derived from press figures (27 lakh of ~91 lakh) and so rests on a state total this pipeline does not reproduce; treat the UA split as the weakest quantity in the dataset.
- Falta (AC 144) is excluded; repoll on 21 May 2026, results 24 May.
- DiD's parallel-trends assumption fails on the 2006-2021 panel, so the +9.2 pp DiD estimate is reported as descriptive, not causal.

## Data sources

- ECI 2026 results (Wikipedia mirror): https://en.wikipedia.org/wiki/2026_West_Bengal_Legislative_Assembly_election
- ECI 2006/2011/2016/2021 (Wikipedia): same domain, year-based URLs
- CEO West Bengal SIR draft electorate PDF: https://ceowestbengal.wb.gov.in/SIR
- Datameet AC shapefile (CC-BY 4.0): https://github.com/datameet/maps/tree/master/assembly-constituencies
- 2011 District Census Handbook district-level demographics
- Hand-curated TMC/BJP defections list (cross-checked against AC numbers): `data/raw/defections/defections_seed.csv`

## License

Code under MIT. Data under the licenses of the underlying sources (Datameet CC-BY 4.0, Wikipedia CC-BY-SA 4.0, ECI public-record tabulations, Census of India public release).
