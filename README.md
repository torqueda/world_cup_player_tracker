# World Cup 2026 Player Tracker

- **Problem:** the 2026 World Cup had 1,248 players from 48 squads, spread across hundreds of clubs, and I could not find an open dataset that tied each player to a verified identity, a club, a location and their tournament record.
- **Approach:** a relational dataset built from FIFA, Wikipedia, Wikidata and Transfermarkt with stable IDs, a data contract and identity tests against a second source, published as a static site; plus Elo ratings rebuilt from every international since 1872 and an ordered-logit match forecast.
- **How it was measured:** tested on four World Cups (2014, 2018, 2022 and 2026; 296 matches), each forecast by a model trained only on earlier matches, the forecast scored a ranked probability score of 0.190 (95% interval 0.175–0.207), against 0.238 for a forecast that knows only the draw rate. 2026 alone scored 0.160. Player identities: the Wikidata matcher's automatic matches were the right person 98.0% of the time (95% interval 94.3–99.3%) on a random sample of 150 checked against FIFA's squad lists. The dataset's checks are 168 tests in CI, including one that rebuilds every analysis output from the code and data.
- **Live site:** https://worldcupplayertracker.netlify.app/ · **Models explained:** [docs/MODELS.md](docs/MODELS.md)

This repository holds a structured dataset of the 2026 FIFA World Cup and the public site built on it, https://worldcupplayertracker.netlify.app/. The dataset tracks players, national teams, clubs at call-up, club locations, matches, statistics, coaches, match officials, sources, and change history.

## Current State

The dataset is final. All 48 final squads were cross-checked against FIFA's lists: cut players are kept as `removed`, and the 27 late replacements were added and matched to Wikidata. Official player and team statistics and all 104 results run through the final on 2026-07-19; the last refresh was on 2026-08-19. **The version-controlled workbook `data/master/world_cup_2026_player_map_master.xlsx` is the canonical master list**; the Google Sheets copy was retired on 2026-07-13.

The site has seven pages: Home, Club Map, Squads, Matches, Leaders, Analysis, and Methodology. Netlify builds the site and deploys `main`. The repository is public at https://github.com/torqueda/world_cup_player_tracker.

## Running The Site Locally

The site lives in `site/` and reads `data/processed/app_exports/` directly through Vite's `@data` alias, so there is no separate data setup: install and run.

**Prerequisites:**
- Node.js 24 or later (the pinned pnpm 11.x requires Node 22.13+; CI uses Node 24)
- [pnpm](https://pnpm.io) — the project pins `pnpm@11.7.0` via `packageManager` in `site/package.json`. If you don't already have pnpm, either run `corepack enable` (Node ships `corepack`) or `npm install -g pnpm`.

**Steps:**

```bash
cd site
pnpm install
pnpm dev
```

Then open the URL Vite prints (defaults to `http://localhost:5173`) in a browser. The dev server supports hot reload, so edits under `site/src/` show up immediately.

**Other useful commands, run from `site/`:**

- `pnpm build` — type-checks (`tsc --noEmit`) and then produces a production build in `site/dist/`
- `pnpm test` — compiles and runs the TypeScript unit tests for shared analytical selectors
- `pnpm typecheck` — type-checks only, no build
- `pnpm preview` — serves the last production build locally, to sanity-check the built output

If the dataset changes (`data/processed/app_exports/*.json` regenerated from the master workbook), just refresh the dev server — no rebuild step is required to pick up new data while `pnpm dev` is running.

## Analytical Layer

The `Analysis` route now uses shared selectors in `site/src/lib/analytics/` instead of embedding calculations directly in JSX. Those selectors are documented, typed, deterministic, and covered by unit tests. The UI states the definition, population, thresholds, and export timestamp for derived charts and tables, and offers CSV downloads for the squad scorecard and club/league impact tables.

Current derived metrics include:

- Squad composition: average and median age as of `2026-06-11`, under-23 and age-30-plus counts, total and median pre-tournament caps, domestic-club share, clubs/countries/leagues represented, birthplace home-grown share, and stage reached.
- Where players come from, across all squads: the share born in the country they play for (overall, by squad and by confederation), every birth country ranked by players born there and split into those who play for it and for other teams, players born in the host nations, the most common birth cities, the share playing club football in their own country, club countries ranked by players, and players born, playing for and at a club in three different countries.
- Caps before the tournament: uncapped players, players with 100 or more caps, and the median.
- Club and league impact: players sent, teams represented, tournament minutes, goals, assists, goal contributions, and players with meaningful minutes. The optional impact index is a published weighted formula, not an official ranking.
- Concentration and diversity: largest-club share, largest-club-country share, club HHI, club-country HHI, effective clubs, and normalized effective clubs. Higher HHI means concentration in fewer clubs.
- Team comparison: shareable `teamA` and `teamB` query parameters compare roster profile, experience, domestic/foreign mix, club diversity, record, goals, xG, and top performers.
- Player efficiency: goals, assists, goal contributions, and cards per 90, with an adjustable minimum-minutes threshold and separate goalkeeper/outfield views.
- Match and venue analysis: goals per match by stage and venue, score-margin distribution, draws, penalty shootouts, team records by stage, and confederation-vs-confederation results.
- Data quality dashboard: row counts, active-player image coverage, player-stat coverage, club coordinate coverage, source coverage, latest export date, validation status, and unresolved field categories.

Limitations are explicit in the UI and selectors: no values are fabricated or inferred from unavailable fields. The current app exports include xG but not xGA; player starts are not exported, so the impact view uses a transparent meaningful-minutes threshold instead. Missing values are excluded from metric-specific denominators rather than imputed.

## Analyses

`scripts/analysis/` holds three statistical analyses of the tournament and the market values they use. Each writes JSON to `data/processed/analysis/`, and `tests/test_analyses.py` rebuilds every output and fails if a committed one no longer follows from the code and the data. They need `requirements-analysis.txt` (numpy, scipy, statsmodels), which `requirements-dev.txt` includes.

| Script | Output | What it does |
|---|---|---|
| `team_strength.py` | `team_strength_2026.json`, `match_forecasts_2026.json` | Rebuilds World Football Elo ratings from every international since 1872, records each team's World Cup history, and gives each of the 104 matches a pre-match win, draw and loss forecast from an ordered logit on the Elo gap, scored against two baselines |
| `market_values.py` | `market_values_2026.json`, `data/raw/transfermarkt_wc2026_snapshot.csv` | Links each player in the final squads to Transfermarkt on birth date, name, citizenship and club, and takes the last market value set before the tournament |
| `win_factors.py` | `win_factors_2026.json` | Relates squad age, caps, the share of the squad at big-five league clubs, squad market value, Elo and playing at home to results, match by match and team by team |
| `photo_correlates.py` | `photo_correlates_2026.json` | Which traits go with a player having a Wikimedia Commons photo, by logistic regression, with and without market value |
| `forecast_backtest.py` | `forecast_backtest.json`, `forecast_calibration_pooled.svg` | Tests the forecast model on the 2014, 2018, 2022 and 2026 World Cups, each with a model trained only on earlier matches: scores against both baselines per tournament and pooled, pooled calibration, and a walk-forward recalibration test |

`ordered_logit.py` holds the win, draw and loss model and the scoring rules, and `analysis_data.py` the shared inputs. [docs/MODELS.md](docs/MODELS.md) explains every model: how it is set up, what data goes in and why, the results, and how to read them. [notebooks/ordered_logit_from_scratch.ipynb](notebooks/ordered_logit_from_scratch.ipynb) re-derives the forecast model by hand in numpy and scipy and reproduces the published coefficients (install `requirements-notebook.txt` to run it). Results come from [martj42/international_results](https://github.com/martj42/international_results) (CC0), kept as a snapshot trimmed to the 2026 final in `data/raw/martj42_results_snapshot.csv.gz`, so the outputs do not move when the upstream file grows. Market values come from [dcaribou/transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets) (CC0), whose valuations end on 2026-06-12. Its full tables are large, so only the linked values are committed, in `data/raw/transfermarkt_wc2026_snapshot.csv`; rerun `market_values.py` with its `players.csv.gz` and `player_valuations.csv.gz` only when the squads change. Run the other scripts in this order after regenerating the exports:

```bash
.venv/bin/pip install -r requirements-analysis.txt   # once
.venv/bin/python scripts/analysis/team_strength.py
.venv/bin/python scripts/analysis/win_factors.py
.venv/bin/python scripts/analysis/photo_correlates.py
.venv/bin/python scripts/analysis/forecast_backtest.py
```

Tested on four World Cups, the forecast model beats both baselines on each and pooled (RPS 0.190 against 0.238 over 296 matches; per-tournament table in [docs/MODELS.md](docs/MODELS.md)). Its forecasts near 50% came true six times in ten across the four tournaments, mostly because it expects more draws than World Cups produce. A correction fitted on earlier World Cups did not improve forecasts of later ones, so the model was left unchanged.

![Calibration of the match forecasts over four World Cups](data/processed/analysis/forecast_calibration_pooled.svg)

The forecasts are a model's, not betting odds or an official rating, and the other two analyses are associations on one tournament, not causes.

What the site shows: the match forecasts (Analysis › *Match forecasts*: every 2026 match's pre-match probabilities next to its result, the scores on four World Cups and the calibration chart, from `match_forecasts_2026.json` and `forecast_backtest.json`), the win factors (Analysis › *What goes with winning*, from `win_factors_2026.json`, which includes each team's pre-tournament Elo) and the photo analysis (Analysis › *Who has a photo*, from `photo_correlates_2026.json`). The before-and-after Elo table in `team_strength_2026.json` is in the repository only.

## Repository Layout

```text
.
|-- data/
|   |-- raw/                               # Original roster scrape outputs and source HTML
|   |-- master/                            # THE canonical master workbook (version-controlled)
|   `-- processed/
|       |-- stable_ids_initial/            # Historical initial relational exports
|       |-- player_wikidata_matching/      # Player Wikidata matching outputs
|       |-- image_metadata/                # Commons image metadata outputs
|       |-- identity_validation/           # Read-only player QA outputs
|       |-- club_normalization_working/    # Historical Step 5 working files
|       |-- club_normalization_final/      # Historical Step 5 final files
|       |-- club_id_reconciliation/        # Historical club-ID reconciliation outputs
|       |-- club_geolocation_baseline/     # Canonical club baseline and city geocoding workfiles
|       |-- club_geolocation_outdated/     # Older Step 6 / hybrid artifacts kept for provenance
|       |-- master_exports/                # Current workbook-backed CSV snapshots and audits
|       `-- app_exports/                   # Current app-ready JSON exports
|-- scripts/
|   |-- data_ingestion/
|   |-- data_pipeline/
|   |-- image_collection/
|   |-- validation/
|   `-- geolocation/
|-- scripts/export/                        # Workbook sync, audit, and app-export scripts
|-- notebooks/                             # The forecast model re-derived from scratch
|-- site/                                  # The site: React + TypeScript + React Router + Vite
|-- docs/                                  # Status docs, handoff, and current-work checklist
`-- archive/local_artifacts/               # Local temp/cache artifacts, not pipeline inputs
```

## Data Model

The master workbook is treated like a small relational database:

- `players`: one row per player, keyed by `player_id`
- `squad_entries`: one row per player’s 2026 World Cup squad inclusion
- `clubs`: one row per canonical club
- `player_club_at_callup`: join table connecting players to clubs
- `coaches` and `referees`: one row per head coach and per match official
- `match_history`: one row per match, with scores and venues
- `player_stats` and `team_stats`: FIFA's tournament statistics
- `sources`: source registry
- `change_log`: the main corrections and updates
- `data_dictionary`: the original planning template, kept for history. The exports are described in [docs/data_dictionary.md](docs/data_dictionary.md)
- `raw_roster_import`: the original ESPN squad lists, kept for provenance

Stable internal IDs are the join keys. Do not replace them with external IDs such as Wikidata QIDs.

## Current Source Of Truth

- Master workbook: `data/master/world_cup_2026_player_map_master.xlsx`
- Canonical club baseline: `data/processed/club_geolocation_baseline/clubs_geocoded_corrected.csv`
- Final city geocoding workfile: `data/processed/club_geolocation_baseline/club_city_geocoding_workfile.csv`
- Current workbook-backed CSV snapshots: `data/processed/master_exports/`
- Current app-ready JSON exports: `data/processed/app_exports/`
- Current build checklist: `docs/current_work_dashboard_prototype_checklist.md`
- Deferred follow-ups list: `docs/deferred_dataset_and_prototype_todo.md`
- Roadmap to the deployed v1: `docs/roadmap_to_deployment.md`
- Launch guide (hosting decision, costs, exact steps): `docs/launch_guide.md`

## Current Status

1. Data collection and cleanup phases (roster ingestion, stable IDs, Wikidata matching, club normalization, city geolocation) are complete.
2. The dataset is final-roster verified (2026-07-12/13):
   - all 48 squads cross-checked against FIFA's final lists — 1,221 confirmed, 27 cut (`squad_status=removed`), 27 late replacements ingested with generated IDs and Wikidata-enriched birthplaces;
   - `clubs` holds `461` canonical clubs collapsing to `397` geocoded city rows;
   - official FIFA stats (goals/assists/minutes/cards/goalkeeping) for all 1,231 registered players, team stats with computed W/D/L and stage reached, and all 104 matches;
   - coaches (48) and match officials (167) collected with sources registered.
3. The export pipeline (`refresh_all_exports.py`) regenerates everything from the workbook in one command with a strict integrity audit.
4. The site (`site/`, React + TypeScript + Vite) has seven pages. The navigation labels differ from the addresses, which are kept so old links work:
   - `Home` (`/`): what the dataset is and how it was built, a contents list linking every page, and a table of key counts computed from the data, with "active" and "removed" defined;
   - `Club Map` (`/players-clubs`): a country-bubble world map that reveals club cities on zoom or selection, with cascading filters, club and player search, and auto-zoom to the filtered region;
   - `Squads` (`/national-teams`): sortable rosters with coach, captain, caps, and stage reached;
   - `Matches` (`/matches`): an interactive knockout bracket (click a team to trace its path) and every result grouped by stage, and by group within the group stage;
   - `Leaders` (`/stats`): leaderboards for goals, assists, goals plus assists, discipline, minutes, and goalkeeper saves, in totals or per 90, and a sortable team table;
   - `Analysis` (`/insights`): an index of nine pages, one per question: squad make-up, where players come from, clubs and leagues, player efficiency, matches and venues, a two-team comparison, the match forecasts, what goes with winning, and who has a photo. The last three read the files in `data/processed/analysis/` written by `scripts/analysis/`;
   - `Methodology` (`/sources`, under More): source attributions, how the dataset is built and checked, coverage counts, the data-quality dashboard, and the change log;
   - clicking any player name opens a detail panel with their photo and its attribution, bio, club, pre-tournament caps and goals, and tournament statistics.
5. The site is live on Netlify (https://worldcupplayertracker.netlify.app/). The post-final refresh ran on 2026-08-19, so the dataset covers the whole tournament.

## Important Notes

- For current work, build from the master workbook, `data/processed/master_exports/`, or `data/processed/app_exports/`.
- Historical step-specific folders may still contain older pre-reconciliation club IDs such as the former PSG duplicate. Keep them for provenance, but do not treat them as the current app source.
- A lightweight audit file now exists at `data/processed/master_exports/master_workbook_alignment_summary.json`.
- Possible player birthplace naming follow-ups are intentionally separated into `data/processed/master_exports/player_birthplace_city_candidate_review.csv` instead of being auto-applied.

## Running The Data Pipeline

Python dependencies are pinned in `requirements.txt` and installed in the project virtualenv:

```bash
python3 -m venv .venv          # once, if .venv does not exist yet
.venv/bin/pip install -r requirements.txt
```

To refresh everything from the master workbook in one command (CSV snapshots → strict integrity audit → app-ready JSON):

```bash
.venv/bin/python scripts/export/refresh_all_exports.py
```

The audit step runs with `--strict`, so the pipeline stops before writing app JSON if any integrity check fails (duplicate player IDs, club-ID joins missing, club-baseline drift, or lingering old club IDs).

## Tests And CI

The data contract, [`data/contract/exports.yaml`](data/contract/exports.yaml), states every field of every export: its type, whether it can be null, and its allowed values, format and references. `tests/test_data_contract.py` checks every exported row against it. `scripts/export/generate_from_contract.py` writes the site's TypeScript types and [docs/data_dictionary.md](docs/data_dictionary.md) from it, and the same test fails when either is out of date. See [docs/data_contract.md](docs/data_contract.md) for the rules.

Other export-invariant tests live in `tests/` (pytest): unique IDs, cross-table referential integrity, the 48×26 active-roster shape, and `meta.json` counts matching every file. The Wikidata matcher's precision is measured on a random sample checked against Wikidata and FIFA's squad lists: 98.0% (95% interval 94.3–99.3%) on 150 of the 1,126 automatic matches (`scripts/validation/matcher_precision.py`, shown on the Methodology page). Identity tests (`tests/test_player_identity.py`) compare each active player with a second source: the birth date in Wikipedia's final squad, and whether a goalkeeper was matched to a goalkeeper on Wikidata. Every disagreement must be listed, with a status, in `data/quality/identity_review.csv`; `scripts/validation/check_player_identity.py --write` adds new ones. `tests/test_change_log.py` keeps the change-log notes, which the Methodology page shows, in plain words: no field names, no em dashes, and scores with an en dash. Run the tests with:

```bash
.venv/bin/pip install -r requirements-dev.txt   # once (adds pytest)
.venv/bin/python -m pytest
```

`.github/workflows/ci.yml` runs on every push to `main` and on pull requests: a **data** job (`pytest` + the strict export audit) and a **site** job (`pnpm typecheck` + `pnpm test` + `pnpm build`). The build step also guards the deploy — a missing imported `@data/*.json` fails CI rather than silently breaking the Netlify build.

## Current Scripts

Export pipeline:

- `scripts/export/refresh_all_exports.py`: runs the three scripts below in order, stopping on any failure
- `scripts/export/export_master_workbook_to_csv.py`: writes current workbook-backed CSV snapshots
- `scripts/export/audit_master_workbook_alignment.py`: verifies current club IDs and club-baseline alignment (`--strict` exits non-zero on failed checks; clubs pending geocoding are reported, not failed)
- `scripts/export/export_master_workbook_to_json.py`: creates app-ready JSON exports (players, clubs, cities, teams, matches, player/team stats, coaches, referees, sources, change log)

Tournament-data collection and reconciliation (July 2026 finalization run):

- `scripts/data_ingestion/scrape_wikipedia_squads.py`: final 26-man squads, shirt numbers, coaches, replacement notes (re-runnable; archives the HTML snapshot)
- `scripts/data_ingestion/scrape_wikipedia_officials.py`: referees, assistants, and VARs with match assignments
- `scripts/data_pipeline/reconcile_final_rosters.py`: diffs scraped final squads against the dataset (confirmed / cut / new players)
- `scripts/data_pipeline/build_workbook_import_sheets.py`: merges all collected data into import-ready workbook sheets
- `scripts/data_pipeline/apply_post_import_fixes.py` and `scripts/data_pipeline/enrich_new_players_from_wikidata.py`: post-import corrections and Wikidata birthplace enrichment, applied to the canonical xlsx with timestamped backups
- `scripts/data_pipeline/apply_2026_11_data_fixes.py`: the 2026-11-05 corrections (five wrong-person matches, a joined name, the sources registry, `players.match_method`), each logged in `change_log`
- `scripts/data_pipeline/apply_2026_11_birth_dates_and_notes.py`: run after it; sets 26 birth dates to FIFA's and rewords the `change_log` notes in plain words
- `scripts/validation/check_player_identity.py`: lists each active player's disagreements with a second source and keeps `data/quality/identity_review.csv` current
- `scripts/geolocation/build_city_country_lookup_from_clubs.py`: deduplicates club cities
- `scripts/geolocation/build_city_geocoding_workfile.py`: builds the city-level geocoding workfile
- `scripts/geolocation/apply_city_geocoding_results.py`: reapplies reviewed city geocoding decisions

## Next Step

The site is launched as a free static website on Netlify, as `docs/launch_guide.md`
describes, and the dataset is final. Follow-up work is listed in
`docs/deferred_dataset_and_prototype_todo.md`.
