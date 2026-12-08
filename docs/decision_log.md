# Decision log

Newest first. Each entry gives the date, the decision, the options that were on the table, and why. Add an entry in the same pull request as the change it decides. Decisions made before this log started are recorded in [roadmap_to_deployment.md](roadmap_to_deployment.md) and [dataset_finalization_report_2026-07-12.md](dataset_finalization_report_2026-07-12.md).

## 2026-12-08: A Match forecasts page on the site (to be kept or dropped after review)

- **Decision:** add Analysis › *Match forecasts*: the scores on four World Cups, the pooled calibration chart, and every 2026 match's pre-match probabilities next to its result, sortable to find the surprises. It reads `match_forecasts_2026.json` and `forecast_backtest.json` and loads on first visit, like the other model pages.
- **Options:** publish the model's track record on the site; or keep it in the repository and README only.
- **Why:** a forecast is only credible with its record next to it, including the misses (the 40–60% band, the weak 2022). Tomas reviews the page before it ships.
- **Layout, after Tomas's first review:** the calibration table sits beside the chart instead of folded away, the match table hugs its content in larger type under a dark header, and the method section says what it covers. Across the site, section headings went from 20 to 22 px, subsection headings from 16 to 18 px and page titles from 32 to 36 px, so one section's end and the next one's start are easier to see.
- **Second review:** text on this page runs up to 120 characters a line instead of the site's 52, a fourth key figure (draws forecast against draws that happened) fills the score row, the reading of the calibration chart moved under its table, the five biggest surprises sit in a column beside the match table, and the method's two columns were balanced with the source facts closing the shorter one. On every Analysis page the page links now share the width of their bar.

## 2026-12-08: How the matcher's precision is measured (fixed before the sample was drawn)

- **Decision:** measure the precision of the Wikidata matcher's automatic matches on a random sample checked by hand:
  - **Population:** players in the 48 final squads whose first Wikidata match was automatic (score 85 or more and a 20-point lead), with the entity the matcher picked, even where it was corrected later. Late replacements and players sent to review are not in it.
  - **Sample:** 150 players, drawn once with a fixed seed by `scripts/validation/matcher_precision.py --draw`.
  - **Check:** Tomas opens each Wikidata entity and marks it correct, wrong or unsure, from its birth date, position, clubs and photo against the squad list.
  - **Result:** precision = correct / (correct + wrong) with a 95% Wilson interval, plus a worst case that counts every unsure as wrong.
- **Options:** check every automatic match; check only the ones the identity tests flag; or sample.
- **Why:** the identity tests compare birth dates and positions with a second source, which catches namesakes whose facts differ, but they give no accuracy figure. A random sample gives one. The five corrected matches stay in the population, because the question is how good the rule was, not how good the data is now.
- **Result:** 147 of 150 correct, 3 wrong, none unsure: precision 98.0% (95% interval 94.3–99.3%). All three wrong ones were namesakes and had already been corrected in the data. Tomas gave every verdict himself; he then had an LLM (Codex) proofread the sheet, which changed no verdicts, and write the evidence notes. The figure is in the README and on the Methodology page.

## 2026-12-08: How the forecasts are tested on past World Cups (fixed before running it)

- **Decision:** test the unchanged forecast model on the 2014, 2018 and 2022 World Cups as well as 2026, with this plan, written before any backtest was run:
  - **Model:** the same symmetric ordered logit on the Elo gap and the home flag, refitted for each tournament on every international from 1994-01-01 to the eve of that tournament. Nothing about the model, its features or its training window changes.
  - **Test sets:** the 64 matches of each of 2014, 2018 and 2022, and the 104 of 2026; 296 in all. Each match is forecast from both teams' Elo just before it, as in 2026.
  - **Scores:** ranked probability score (the headline), log loss, Brier score and accuracy, per tournament and pooled, each with a 95% bootstrap interval over matches, against the draw-rate-only and one-third-each baselines, with paired gaps.
  - **Calibration:** pooled over the 296 matches, in the same 0.2-wide bands as before, with 95% Wilson intervals, and a chart.
  - **Recalibration, tested walk-forward:** a two-parameter correction (a slope on the model's score and a new cut point) is fitted on earlier World Cups only and applied to the next one: 2014 for 2018, 2014–2018 for 2022, 2014–2022 for 2026. It replaces the model only if its pooled RPS gain on those 232 matches has a 95% interval that excludes zero.
  - **Variants tried:** two (the model as it is, and the recalibrated one). Euros and Copas are left out.
- **Options:** pool past World Cups only; add Euros and Copas; tune the model (training window, K-factors) on past tournaments.
- **Why:** 104 matches give wide intervals, and the 40–60% band looked underconfident. More World Cups test the model where it is used. Tuning on the same tournaments that score it would overstate how good it is, so the model stays fixed and the one correction is judged only on tournaments it was not fitted to.
- **Result:** pooled RPS 0.190 (95% interval 0.175–0.207) against 0.238 for the draw-rate-only baseline over 296 matches; the model beat both baselines on every tournament, by least in 2022. The 40–60% band was underconfident again when pooled (49% forecast, 60% happened, interval 52–68%), because the model expects more draws than World Cups have. The walk-forward recalibration did not help (RPS gap +0.0015, interval −0.0015 to +0.0046) and was not adopted.

## 2026-12-07: Tag the pre-polish state as `v1-original`

- **Decision:** tag commit `ef94d6b` (the last merge before the December polish) as `v1-original`, and add new analysis results next to the old ones instead of overwriting them.
- **Options:** tag it; rely on the commit hash; or keep no marker.
- **Why:** the before-and-after comparison is part of how the project is explained, and a tag is easier to point to than a hash.

## 2026-12-07: Re-derive the forecast model in a notebook, and keep the production code as it is

- **Decision:** `notebooks/ordered_logit_from_scratch.ipynb` writes the symmetric ordered logit's likelihood and gradient by hand in numpy, fits it with `scipy.optimize` (BFGS), and asserts that it reproduces the published coefficients, cut point, standard errors and RPS. `scripts/analysis/ordered_logit.py` is unchanged.
- **Options:** rewrite the production model in plain numpy and scipy; keep statsmodels and add an independent check; or leave it.
- **Why:** the production code is already tested against statsmodels' `OrderedModel`, and changing it would change nothing in the outputs. The point of the notebook is a second, independent derivation that can be explained line by line. Result: every published parameter matched to within 0.00005, and the mean RPS over the 104 matches matched (0.1601).

## 2026-12-07: One reference document for the models

- **Decision:** add `docs/MODELS.md`, covering every model and matching rule: setup, inputs and why, results, and how to read them. Every number in it is copied from a committed output.
- **Options:** expand the README; rely on the scripts' docstrings; or write one model reference.
- **Why:** the docstrings explain the code but not the results, and the README is about the dataset and the site. The model reference is what someone needs to judge the modelling.

## 2026-12-07: Say in the README which analyses the site shows

- **Decision:** the README now says that the site shows the win factors and the photo analysis, and that the match forecasts and the Elo table are in the repository only. It also opens with the problem, the approach, the metric and the link.
- **Options:** fix the sentence; or add a forecasts page to the site first.
- **Why:** the README said the site did not show the analyses "yet", which stopped being true when the *What goes with winning* and *Who has a photo* pages went live on 2026-11-05. A forecasts page is a larger change, listed as optional.

## 2026-11-05: A technical-report look for the inner pages; Home keeps its landing layout

- **Decision:** the inner pages read like a statistical report: descriptive headings with no small labels above them, one six-step type scale, rules between sections instead of boxes (boxes now mark only what you can interact with, such as filters and the team picker), the green as the only accent, gold only for warnings, and each Analysis section's source facts in a margin column on wide screens. Home keeps its hero, its build story and Archivo, and gains a contents list and a key-counts table that defines "active" and "removed".
- **Options:** restyle every page including Home as a report front page; restyle the inner pages and keep Home as it is; leave the look as it was.
- **Why:** the data is the most credible part of the site, so the design should get out of its way. Home is the one page written as a personal story, so it keeps its layout and only gains what a report's front page gives a reader: what is where, and what each number counts.

## 2026-11-05: When FIFA and another source disagree, use FIFA

- **Decision:** where FIFA's own records (squad lists, match reports, player statistics) disagree with another source such as Wikipedia, Wikidata, ESPN or openfootball, the data follows FIFA, and the other value is noted in the `change_log` row or the review notes.
- **Options:** follow FIFA; follow the source the pipeline matched first; or decide each case on its own.
- **Why:** FIFA publishes the tournament's official record, so it is the one reference every number on the site can be checked against.

## 2026-11-05: Keep per-page data loading on hold

- **Decision:** the site keeps loading all of its data in one bundle for now, and the PRD sets no speed target yet.
- **Options:** load each page's data on demand now, or after the other fixes are live.
- **Why:** the other changes are reviewed on the live site first. The speed target is set when this change is taken up, against measurements made then.

## 2026-11-05: Replace hand-typed counts on Home

- **Decision:** the two counts on Home ("Roughly 500 player records..." and "About 300 more...") are replaced by counts computed from the pipeline's own files: its review queues where they support a count, otherwise the stage-by-stage counts of how players were matched.
- **Options:** keep the counts, soften the wording, or compute them.
- **Why:** no file in the repo backs the current counts, and the PRD promises that every number on the site is computed from the data.

## 2026-11-05: Confirm each suspected wrong-person match by hand

- **Decision:** the players whose identity match looks wrong are listed with their evidence in the data-fix pull request, and each one is confirmed or rejected there before the data changes.
- **Options:** fix them automatically, or check each one first.
- **Why:** the evidence is indirect (cached Wikidata facts that disagree with Wikipedia's squads), so a person checks each one.

## 2026-11-05: Keep the Wikimedia Commons player photos

- **Decision:** the site keeps showing Commons photos, and the roadmap is corrected.
- **Options:** keep the photos and correct the roadmap, or drop the photos as the roadmap said on 2026-07-12.
- **Why:** the site already shows a photo for 965 of 1,275 players, and the planned photo analysis needs them.

## 2026-11-05: Split Analysis into sub-pages

- **Decision:** Analysis becomes a short index plus one page per question: squad make-up, clubs and leagues, players, and matches and venues, with the two-team comparison as its own tool.
- **Options:** keep one long page, or split it.
- **Why:** the page is more than 9 laptop screens long and answers five unrelated questions.

## 2026-11-05: Fonts

- **Decision:** IBM Plex Sans for body text in place of Inter, and IBM Plex Mono for headings and table figures on every page except Home, whose headings keep Archivo. The fonts are served from the site instead of Google Fonts.
- **Options:** keep Inter and Archivo; IBM Plex Sans everywhere; Plex Sans with Plex Mono headings.
- **Why:** to give the site a look of its own; Inter set 85% of the text. Keeping Archivo on Home only lets the two heading faces be compared on the live site.

## 2026-11-05: Non-goals

- **Decision:** the project will not support betting, and the site and pipeline will not be packaged or sold as a product. It also shows no live or post-tournament data, and no forecast as fact.
- **Options:** leave the scope open, or state it.
- **Why:** the project is a free public reference built from public sources (see Problem and readers in [prd.md](prd.md)), and stating the scope keeps later additions inside it.

## 2026-11-05: Load the two new Analysis pages on first visit

- **Decision:** "What goes with winning" and "Who has a photo" load their code and analysis files when someone first opens them. Every other page still loads the whole dataset up front.
- **Options:** add the analysis files to the bundle every page downloads, or load them with their pages.
- **Why:** only those two pages read the files. Per-page loading for the rest of the site stays on hold.
