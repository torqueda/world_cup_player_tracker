# Models: what they are, what goes in, and how to read the results

This is the reference for every statistical model and matching rule in the tracker: what each one is for, how it is set up, which data goes into it and why, what it produced, and how to read those numbers. Every figure below is copied from a committed output in `data/processed/analysis/` or `data/processed/player_wikidata_matching/`, and every output can be rebuilt with the commands in [How to reproduce](#how-to-reproduce).

## At a glance

| # | Model | Question it answers | Unit | Output | Shown on the site? |
|---|---|---|---|---|---|
| 1 | [Elo ratings](#1-elo-ratings) | How strong was each team going into each match? | Every international, 1872–2026 (47,033 matches) | `team_strength_2026.json` | Indirectly (as an input to *What goes with winning*) |
| 2 | [Match forecast: symmetric ordered logit](#2-match-forecast-symmetric-ordered-logit) | What were the pre-match win, draw and loss chances of each 2026 match? | Trained on 28,252 matches (1994 to the eve of the tournament), tested on the 104 matches of 2026, and backtested on 2014, 2018 and 2022 (296 matches in all) | `match_forecasts_2026.json`, `forecast_backtest.json` | Yes: Analysis › *Match forecasts* |
| 3 | [Win factors](#3-win-factors-what-went-with-winning) | Did squad age, caps, big-five league players or market value go with winning, once team strength is known? | The 104 matches of 2026, and the 48 teams | `win_factors_2026.json` | Yes: Analysis › *What goes with winning* |
| 4 | [Photo correlates: logistic regression](#4-photo-correlates-who-has-a-photo) | Which traits go with a player having a Wikimedia Commons photo? | The 1,248 players in the final squads | `photo_correlates_2026.json` | Yes: Analysis › *Who has a photo* |
| 5 | [Entity matching](#5-entity-matching-players-to-wikidata-and-transfermarkt) | Which Wikidata entry and which Transfermarkt player is each squad player? | 1,248 squad players; precision measured on a random 150 | `player_wikidata_matching/`, `market_values_2026.json`, `matcher_precision.json` | Yes: every player panel, and the Methodology page (with the precision) |

Models 2 and 3 use the same model family, written once in `scripts/analysis/ordered_logit.py`. [notebooks/ordered_logit_from_scratch.ipynb](../notebooks/ordered_logit_from_scratch.ipynb) re-derives it by hand in numpy and reproduces the published coefficients.

## The data, and why each source

| Source | What it gives | Why this one | Snapshot in the repo |
|---|---|---|---|
| [martj42/international_results](https://github.com/martj42/international_results) (CC0) | Every men's international since 1872: date, teams, score, tournament, neutral ground | The only free, complete, openly licensed match history; Elo needs the whole history, not just recent years | `data/raw/martj42_results_snapshot.csv.gz`, trimmed to the 2026 final so results do not move when the upstream file grows |
| FIFA squad lists, match reports and statistics (via Wikipedia's final-squads page and FIFA's stats tables) | Final squads, caps, results, minutes | The official record. When sources disagree, the data follows FIFA (see [decision_log.md](decision_log.md)) | `data/raw/wikipedia_2026_squads_snapshot.html`, `data/raw/fifa_*` |
| Wikidata | Birth date, birthplace, position, photo for each player | Open, structured, and links to Commons photos | Cached matcher responses in `data/processed/player_wikidata_matching/cache/` |
| [dcaribou/transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets) (CC0) | Market value for each player | The only openly licensed source of player valuations; its valuations stop on 2026-06-12, so nothing from during the tournament leaks in | `data/raw/transfermarkt_wc2026_snapshot.csv` (only the 1,248 linked rows; the full tables are too large to commit) |

---

## 1. Elo ratings

**What it is.** A running rating for every national team. After each match, the winner takes points from the loser; how many depends on how surprising the result was, how important the match was, and the goal margin. It is the World Football Elo formula published at eloratings.net, rebuilt here from the match history rather than downloaded, so every rating is reproducible and is available as of any date.

**Setup** (`scripts/analysis/team_strength.py`):

- Every team starts at 1500.
- Expected result for the first team: $E = 1 / (10^{-\text{gap}/400} + 1)$, where the gap includes **+100 points for the home side**.
- Points exchanged: $K \times \text{margin multiplier} \times (\text{result} - E)$, with result 1 for a win, 0.5 for a draw, 0 for a loss. A shootout counts as a draw.
- **K by importance:** 60 World Cup, 50 continental finals, 40 qualifiers and Nations Leagues, 30 other tournaments, 20 friendlies.
- **Margin multiplier:** 1 for a one-goal margin, 1.5 for two, $(11 + n)/8$ for $n \ge 3$.
- Only matches between FIFA members count, approximated as every team that has played a World Cup or a World Cup qualifier (this drops sides such as CONIFA members).
- Teams that changed name carry their rating across. martj42 already records West Germany as Germany and FR Yugoslavia as Serbia, and its former-names table maps the rest (the Soviet Union and the CIS to Russia, Zaïre to DR Congo, and so on).
- Teams that ceased to exist with no single successor (Czechoslovakia, last match 1993; Yugoslavia, last match 1992) keep their final rating, frozen, and never play again, so they affect no one after that. Their successors (Czech Republic, Slovakia, Croatia and others) start from 1500 like any new team, or from their own earlier wartime ratings, and climb as they play. This is a known weakness: eloratings.net hands the Czech Republic Czechoslovakia's rating, so here the Czech Republic starts in 1994 at 1500, where Czechoslovakia had stood near 1790, and is still at 1716 when it reaches the Euro 96 final. Those first years overlap the start of the training window in 1994.
- "FIFA member" is a fixed list: every team that has ever played a World Cup or a World Cup qualifier. A team that joined later (Kosovo, Gibraltar) has all its matches counted, including those from before it joined. A side that has never been in FIFA (CONIFA members, island and regional teams) is left out, with every match against it.

**Why it goes into the forecast.** Elo is a one-number summary of a team's whole recent record, weighted towards results that mattered and were surprising. Each 2026 match is forecast from both teams' ratings *just before that match*, so the ratings take in earlier 2026 results, as a forecast made on the day would.

**Results.** Before the tournament the top five were Spain (2209), Argentina (2181), France (2116), England (2081) and Brazil (2059). Spain gained the most over the tournament (+108, to 2317).

**How to read it.** A 100-point gap on neutral ground gives the stronger team an Elo-expected score of 0.64 (a win counts 1 and a draw 0.5). Elo itself does not say how often a match is drawn; that is what model 2 adds.

---

## 2. Match forecast: symmetric ordered logit

**The question.** For each 2026 match, before kick-off: what are the chances of a win, a draw and a loss?

**Why an ordered model.** The three results have a natural order (loss < draw < win), and a single quantity, how much stronger one team is, pushes the probabilities along that order. An ordered logit uses that structure: one linear score moves probability from loss towards draw towards win. A multinomial logit would ignore the order and need twice the parameters.

**The model.** For a match seen from its first-named team, with feature row $x$:

$$\eta = \beta_\text{elo}\cdot\frac{\text{Elo}_1 - \text{Elo}_2}{100} + \beta_\text{home}\cdot\text{home}$$

$$P(\text{win}) = F(\eta - c),\quad P(\text{loss}) = F(-\eta - c),\quad P(\text{draw}) = 1 - P(\text{win}) - P(\text{loss})$$

where $F$ is the logistic function and $c > 0$ is the cut point. Picture a hidden performance margin $\eta + \varepsilon$ with logistic noise: above $+c$ is a win, below $-c$ a loss, in between a draw.

Three design choices make it **symmetric**, so the forecast does not depend on which team happens to be listed first:

1. **Every feature is a difference between the two teams** (first minus second). Swapping the teams flips the sign of every feature.
2. **No intercept.** An intercept would be an advantage for "being listed first", which means nothing.
3. **One cut point, used as $-c$ and $+c$.** The general ordered logit has two free cut points; tying them makes a swap exactly trade the win and loss probabilities.

The home flag is +1 when the first team is at home, −1 when the second team is, and 0 on neutral ground, so it flips with a swap too.

**Data in, and why.**

| Input | Value | Why |
|---|---|---|
| Training matches | 28,252 internationals between FIFA members, 1994-01-01 to 2026-06-10 | Enough data to pin both coefficients down tightly, recent enough to reflect modern football. The Elo ratings use the full 1872+ history so every team is settled by 1994. |
| Features | Elo gap per 100 points; home flag | Elo already summarises form and strength; home advantage is the one well-known effect Elo's gap alone does not carry in the training rows |
| Outcome | Win / draw / loss for the first team, after extra time; shootouts are draws | Matches how Elo scores results |
| Test set | The 104 matches of the 2026 World Cup, never used in fitting | A forecast for a tournament that had not been played when the model was fitted |

**Fit.** Maximum likelihood (statsmodels `GenericLikelihoodModel` with a hand-written score; Newton's method). The fit checks that the gradient is below 1e-6. `tests/test_analyses.py` checks that statsmodels' standard two-cut-point `OrderedModel`, fitted to every match seen from both sides, gives the same estimates.

**Results.**

| Parameter | Estimate | Std. error | Odds ratio (95% interval) |
|---|---|---|---|
| Elo gap, per 100 points | 0.5142 | 0.0064 | 1.672 (1.652–1.693) |
| Home | 0.6099 | 0.0146 | 1.840 (1.788–1.894) |
| Cut point $c$ | 0.6557 | | |

Equal teams on neutral ground draw 31.7% of the time under the model. The training data's overall draw share is 23.6%, lower because most matches are between unequal teams.

**How to read the coefficients.**

- **Elo, odds ratio 1.67 per 100 points.** Each extra 100 Elo points multiplies the odds of the better result by 1.67: the odds of winning rather than drawing-or-losing, and equally the odds of winning-or-drawing rather than losing. (That both odds move by the same factor is the "proportional odds" assumption of the ordered logit.)
- **Home, 0.610.** Worth the same as $0.610/0.514 \times 100 \approx 119$ Elo points, close to the 100 points Elo's own formula gives the home side.
- **Some forecasts:** equal teams on neutral ground 34% / 32% / 34% (win / draw / loss); 100 points better 47% / 30% / 24%; 300 points better 71% / 19% / 10%.

**Evaluation on the 104 matches of 2026.** Three scoring rules, each the mean per match with a 95% bootstrap interval over matches, against two baselines that know nothing about the teams:

| Forecast | Ranked probability score ↓ | Log loss ↓ | Brier score ↓ | Accuracy ↑ |
|---|---|---|---|---|
| **Elo model** | **0.160** (0.137–0.185) | **0.855** (0.755–0.960) | **0.500** (0.428–0.575) | **65.4%** (55.8–74.0%) |
| Draw rate only (23.6% draw, the rest split evenly) | 0.237 | 1.074 | 0.651 | 28.8% |
| One third each | 0.239 | 1.099 | 0.667 | 28.8% |

The paired gap between the Elo model and the draw-rate baseline is 0.077 in RPS (95% interval 0.049–0.103), so the model is clearly better on this tournament.

**Why the ranked probability score is the headline.** The results are ordered, and RPS respects that order: it compares the *cumulative* forecast (P(loss), P(loss or draw)) with the cumulative outcome, so probability placed on a draw when the team won costs less than probability placed on a loss. Log loss and the Brier score treat a draw and a loss as equally wrong. RPS is also a proper scoring rule: a forecaster minimises their expected score by reporting what they actually believe, which accuracy does not reward. RPS runs from 0 (all probability on what happened) to 1.

**Calibration.** Every forecast probability (three per match) against how often that result happened:

| Forecast band | Forecasts | Mean forecast | Share that happened |
|---|---|---|---|
| 0–20% | 86 | 12.5% | 11.6% |
| 20–40% | 139 | 28.7% | 23.0% |
| **40–60%** | **42** | **49.1%** | **66.7%** |
| 60–80% | 34 | 69.1% | 76.5% |
| 80–100% | 11 | 84.0% | 72.7% |

How to read it: a well-calibrated forecaster's "50%" happens about half the time. The 40–60% band is the one clear miss: results the model rated near a coin flip happened two times in three. With 42 forecasts, a 95% (Wilson) interval on that 66.7% is 52–79%, which just excludes 49%, so it is suggestive, not conclusive. The model was underconfident in the middle of the range. The top band leans the other way (84% forecast, 73% happened), but on 11 forecasts that is noise.

**Tested on four World Cups** (`scripts/analysis/forecast_backtest.py`, output `forecast_backtest.json`). 104 matches give wide intervals, so the same model was refitted before each of the 2014, 2018 and 2022 World Cups, on every international from 1994 to that tournament's eve, and scored on its 64 matches. The plan, including the one correction allowed, was written into the decision log before the first run.

| World Cup | Matches | Model RPS (95% interval) | Draw rate only | One third each | Gain over draw rate only (95% interval) | Accuracy |
|---|---|---|---|---|---|---|
| 2014 | 64 | 0.188 (0.161–0.217) | 0.240 | 0.244 | 0.052 (0.021–0.081) | 61% |
| 2018 | 64 | 0.206 (0.175–0.241) | 0.240 | 0.244 | 0.034 (−0.001–0.067) | 56% |
| 2022 | 64 | 0.226 (0.183–0.273) | 0.236 | 0.239 | 0.011 (−0.036–0.054) | 53% |
| 2026 | 104 | 0.160 (0.137–0.184) | 0.237 | 0.239 | 0.077 (0.049–0.103) | 65% |
| **Pooled** | **296** | **0.190 (0.175–0.207)** | **0.238** | **0.241** | **0.048 (0.030–0.064)** | **60%** |

How to read it: the model beats both no-information baselines on every tournament, and clearly so when pooled. But **2026 was its best tournament, not a typical one**: the pooled RPS (0.190) is the fairer headline. 2022 (Saudi Arabia over Argentina, Japan over Germany and Spain, Morocco to the semi-finals) was barely better than knowing the draw rate. The coefficients barely move between training windows (Elo 0.510–0.516 per 100 points, cut 0.650–0.656), so the model is stable; the tournaments differ in how predictable they were.

**Pooled calibration, 296 matches** (chart: `data/processed/analysis/forecast_calibration_pooled.svg`):

| Forecast band | Forecasts | Mean forecast | Share that happened (95% interval) |
|---|---|---|---|
| 0–20% | 190 | 13.2% | 13.7% (9.5–19.3%) |
| 20–40% | 457 | 28.6% | 25.2% (21.4–29.3%) |
| **40–60%** | **142** | **49.4%** | **59.9% (51.6–67.6%)** |
| 60–80% | 83 | 67.7% | 72.3% (61.8–80.8%) |
| 80–100% | 16 | 84.8% | 62.5% (38.6–81.5%) |

The 40–60% miss seen in 2026 holds across four tournaments: results given about even odds happened six times in ten, and the interval excludes 49%. Behind it are two linked patterns: the model expects more draws than World Cups produce (25.9% forecast, 22.0% happened), and favourites win more often than forecast. The model learns its draw rate from all internationals, friendlies included, and World Cup matches are drawn less often.

**The correction, tested walk-forward.** A two-parameter recalibration (a slope on the model's score and a new cut point) was fitted on earlier World Cups only and applied to the next: 2014 for 2018, 2014–2018 for 2022, 2014–2022 for 2026. It learned the pattern above (the cut point fell from 0.65 to about 0.50, fewer draws), but it did not forecast better: its RPS on those 232 matches was 0.1924 against the model's 0.1909, a gap of +0.0015 (95% interval −0.0015 to +0.0046). By the rule fixed in advance it was **not adopted**. The miscalibration is real but small in RPS terms, and 64–192 matches are too few to estimate a correction that beats it.

**Limits.**

- Even pooled, 296 matches leave intervals of about ±0.016 on RPS. Euros and Copas would add more and were left out by choice.
- Two features only. Squad information (model 3) was tested as an addition and did not clearly improve forecasts.
- The forecasts are a model's, not betting odds or an official rating.

---

## 3. Win factors: what went with winning

**The question.** Once you know how strong two teams are (Elo), does anything about their squads (age, international experience, players at big-five league clubs, market value) say more about who won?

**Setup** (`scripts/analysis/win_factors.py`). The same symmetric ordered logit as model 2, but fitted to the 104 matches of 2026 themselves, with each squad factor entered as the difference between the two teams. The factor list was fixed before any model was fitted. Variants:

- `elo_only`: Elo gap and home. The reference.
- `<factor>_alone`: one squad factor and home, the plain association.
- `elo_plus_<factor>`: the factor added to `elo_only`. Does it add anything once strength is known?
- `all_factors`: everything together.
- `elo_plus_big_five_and_confederation`: a check that the big-five result is not just a proxy for being a UEFA or CONMEBOL team.

**Data in, and why.**

| Factor | Definition | Why it was on the list |
|---|---|---|
| Age gap | Mean squad age on 2026-06-11, per year | The "experience vs. legs" question |
| Caps gap | Mean caps before the tournament, per 10 | International experience |
| Big-five gap | Share of the squad at Premier League, La Liga, Bundesliga, Serie A or Ligue 1 clubs, per 10 percentage points | A proxy for the level players train and play at every week |
| Value gap | log2 of the combined Transfermarkt value of each team's 11 most valuable players, so per doubling | Market's view of player quality. Top 11 approximates a starting eleven and depends least on players with no recent valuation |

**Two ways of judging a factor.**

- **Likelihood-ratio test** of `elo_plus_<factor>` against `elo_only`: does the factor improve the fit on these 104 matches?
- **Leave-one-out RPS**: forecast each match from a model fitted to the other 103, then compare with `elo_only` forecast the same way. This asks whether the factor improves *forecasts*, the harder test, with a bootstrap 95% interval over matches.

**Results.**

| Model | Factor's odds ratio (95% interval) | LR test p vs. Elo only | Leave-one-out RPS | Change in RPS vs. Elo only, negative = better forecasts (95% interval) |
|---|---|---|---|---|
| Elo only | Elo 1.94 per 100 (1.54–2.45) | | 0.164 | |
| + age | 0.96 per year (0.73–1.26) | 0.75 | 0.166 | +0.002 (+0.001, +0.003) |
| + caps | 0.73 per 10 caps (0.48–1.11) | 0.13 | 0.163 | −0.001 (−0.009, +0.007) |
| **+ big-five share** | **1.24 per 10 pts (1.07–1.43)** | **0.003** | **0.152** | **−0.012 (−0.029, +0.005)** |
| + market value | 1.40 per doubling (1.05–1.86) | 0.019 | 0.158 | −0.006 (−0.018, +0.006) |
| All factors | | 0.006 | 0.150 | −0.013 (−0.034, +0.008) |
| + big-five + confederation | confederation 0.93 (0.45–1.92) | 0.012 | 0.154 | −0.010 (−0.027, +0.007) |

At team level (48 teams, Spearman correlation with points per match): big-five share 0.73 (0.54–0.85), top-11 market value 0.76 (0.59–0.87), pre-tournament Elo 0.74 (0.58–0.85), age −0.15 and caps 0.17 (both intervals include zero).

**How to read it.**

- **Big-five share is the one factor that clearly adds to Elo in fit** (p = 0.003), and it is not standing in for confederation (the confederation flag adds nothing, 0.93). A team with 10 percentage points more of its squad at big-five clubs had 1.24 times the odds of the better result, at equal Elo.
- **But no factor clearly improves forecasts.** Every leave-one-out interval includes zero. The honest summary is "big-five share explains these 104 results a bit better than Elo alone, but on one tournament we cannot show it would forecast the next one better."
- **Age and caps say nothing** once Elo is known. In `all_factors` they move together (older squads have more caps), so their separate coefficients there are not reliable.
- **Elo's odds ratio within 2026 is 1.94 per 100 points,** a little higher than the 1.67 from 1994–2026, but the 2026 interval (1.54–2.45) includes 1.67.
- All of this is association on one tournament, not cause.

---

## 4. Photo correlates: who has a photo

**The question,** light-hearted: which traits go with a player's Wikidata entry linking a Wikimedia Commons photo? (945 of 1,248 players had one when photos were collected in July 2026.)

**Setup** (`scripts/analysis/photo_correlates.py`). Logistic regression (statsmodels `Logit`), one row per player, outcome = has a photo. Predictors: position (reference: midfielder), age per 5 years, caps entered as log2(1 + caps) so each step is a doubling, big-five club, plays abroad, confederation (reference: UEFA), minutes at the tournament per 90. A second model adds log2 market value, on the 1,130 players with a value set in the 12 months before the tournament.

**Results (main model, 1,248 players).** Cross-validated AUC 0.814 (10 folds; 0.826 in sample), McFadden pseudo-R² 0.23.

| Trait | Odds ratio (95% interval) | Average marginal effect |
|---|---|---|
| Plays in a big-five league | 2.76 (1.87–4.08) | +13.4 points |
| Twice the caps | 1.74 (1.52–1.99) | +7.6 points |
| 5 years older | 1.58 (1.24–2.01) | +6.2 points |
| 90 more minutes at the tournament | 1.14 (1.03–1.26) | +1.8 points |
| CAF team (vs. UEFA) | 0.43 (0.28–0.66) | −12.6 points |
| CONCACAF team (vs. UEFA) | 0.57 (0.33–0.97) | −8.2 points |

With market value added (1,130 players, cross-validated AUC 0.844): each doubling of value goes with 1.69 times the odds (+6.2 points), and the big-five effect shrinks to 1.13 (0.70–1.83). Value and big-five club carry much the same information.

**How to read it.** An odds ratio compares two players who are alike in every other trait in the model. The average marginal effect is the same comparison on the probability scale, in percentage points, averaged over all players. AUC 0.81 means that for a random pair of one player with a photo and one without, the model ranks the one with the photo higher 81% of the time; it is cross-validated, so it is not just fitting noise. The story is visibility: established, well-known players at prominent clubs are photographed more. Nothing here says what causes a photo to be uploaded.

---

## 5. Entity matching: players to Wikidata and Transfermarkt

Not a statistical model, but a scored decision rule, and its errors flow into everything above (birth dates drive age; Wikidata drives photos and birthplaces; Transfermarkt drives market value).

### Wikidata matcher (`scripts/data_pipeline/match_players_to_wikidata.py`)

**Setup.** For each player, search Wikidata by name, then score each candidate on evidence that it is this footballer:

| Evidence | Points |
|---|---|
| Label equals the player's name exactly (or else: search text exact 35, partial name 25) | 45 |
| Occupation is association football player | 35 |
| Plays for a team matching the national team | 30 |
| Description says footballer | 25 |
| Citizenship matches the national team | 20 |
| Sport is association football | 15 |
| Position matches the squad list | 10 |
| Has a birth date / a birthplace / a photo | 5 / 5 / 3 |

**Auto-accept** only when the best candidate scores **85 or more** *and* leads the next candidate by **20 points or more**; otherwise the player goes to a manual review queue.

**Results.** Of 1,248 players in the first run: 1,152 auto-matched, 96 sent to review. In the final squads today: 1,114 rest on the matcher's unchanged pick, 107 were settled by hand and 27 late replacements were matched on name and birth date.

**What went wrong, and how it was caught.** Five auto-accepted players (Alisson, Liam Kelly, Ross Stewart, Jorge Sánchez, Kim Tae-hyeon) had been matched to a **namesake**: another footballer with the same name, same occupation, often a plausible club. They passed every internal consistency check, because the wrong record was consistent with itself. They were caught only by comparing birth dates and positions with a second, independent source (Wikipedia's final squads, which follow FIFA's lists). `tests/test_player_identity.py` now runs that comparison on every player, and every disagreement must be listed in `data/quality/identity_review.csv`.

**How to read it.** The rule's weakness is that it scores "is a footballer from this country" heavily, and a namesake can score just as well. **Measured precision: 98.0% (95% interval 94.3–99.3%)** of automatic matches point to the right person, on a random sample of 150 of the 1,126 automatic matches in the final squads, each checked against its Wikidata entity and FIFA's squad list (`scripts/validation/matcher_precision.py`; sheet `data/quality/matcher_precision_sample.csv`; result `data/processed/analysis/matcher_precision.json`). The plan, including the sample size and seed, was logged before the sample was drawn. The three wrong ones were all namesakes: Alisson (matched to a midfielder born 1993 instead of the Liverpool goalkeeper), Nuno Mendes (to a player born 1978) and Jorge Sánchez. All three had already been corrected in the data, Nuno Mendes during the summer build and the other two in November.

How to read it: about 2 in 100 automatic matches were the wrong person, so across 1,126 that is roughly 20 (between about 8 and 64 by the interval). Twelve automatic matches in the final squads have been changed so far, which fits the low end of that range. Every error found was a namesake, which is the rule's known weakness.

### Transfermarkt linking (`scripts/analysis/market_values.py`)

Linked on birth date, name similarity, citizenship and club, in three tiers (birth date plus a name similarity of at least 0.9, or 0.75 with the same citizenship or club; then birth date, citizenship and club with a weaker name match; then name, citizenship and club when the birth dates differ). A link is kept only when it is the single best candidate and no other squad player takes the same Transfermarkt player.

**Results.** 1,230 of 1,248 linked (1,224 on birth date and name, 5 on birth date, citizenship and club, 1 on name, citizenship and club). 1,172 have a valuation and 1,130 have one set in the 12 months before the tournament, which is the threshold the analyses use.

---

## How the work is checked

- `tests/test_analyses.py` rebuilds every analysis output and fails if a committed file no longer follows from the code and the data. It also checks the symmetric ordered logit against statsmodels' `OrderedModel`.
- `tests/test_player_identity.py` compares each active player with a second source (birth date in Wikipedia's final squads; goalkeeper matched to a goalkeeper).
- `notebooks/ordered_logit_from_scratch.ipynb` re-derives model 2 independently of statsmodels and asserts it lands on the published numbers.
- Baselines are always reported: model 2 against two no-information forecasts, on four World Cups, model 3 against Elo alone, model 4 with cross-validated AUC.
- Evaluation plans are written into `docs/decision_log.md` before they are run, with the number of variants tried.

## How to reproduce

```bash
.venv/bin/pip install -r requirements-analysis.txt
.venv/bin/python scripts/analysis/team_strength.py      # models 1 and 2
.venv/bin/python scripts/analysis/win_factors.py        # model 3
.venv/bin/python scripts/analysis/photo_correlates.py   # model 4
.venv/bin/python scripts/analysis/forecast_backtest.py  # model 2 on 2014, 2018, 2022 and 2026
.venv/bin/pip install -r requirements-dev.txt && .venv/bin/python -m pytest
```

All of them write byte-identical copies of the committed outputs (checked on 2026-12-07 with numpy 2.5.5, scipy 1.18.1 and statsmodels 0.15.0). `market_values.py` needs the full Transfermarkt tables and is only rerun when the squads change.

## Open questions an interviewer might ask

- *Why not a Poisson goals model (Dixon-Coles)?* It forecasts scorelines, which the site does not need, and it needs attack and defence ratings per team. Elo plus an ordered logit gives win, draw and loss directly from one rating, with two parameters.
- *Why fit on 1994 onward and not only on World Cups?* Fewer than 1,000 World Cup finals matches were played before 2026; 28,252 internationals pin the coefficients down far more tightly, and the home flag and K-factors handle the differences between match types. Whether World Cup matches behave differently is what the past-tournament test (P1) will show.
- *Is 65% accuracy good?* Always picking the first-named team would get 48% on these matches (50 of 104), and the baselines in the table get 29%. Accuracy throws away the probabilities, though, which is why RPS is the headline.
- *Why is the model underconfident at 40–60%?* Across four World Cups it forecast more draws than happened (26% against 22%), so favourites won more often than forecast. The likely reason is the training data: friendlies and minor tournaments are drawn more often than World Cup matches. A correction fitted on earlier World Cups learned that, but did not improve forecasts of later ones, so the model was left as it is. A World Cup flag in the model itself is the next thing to try.
