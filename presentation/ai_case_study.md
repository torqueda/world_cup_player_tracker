# Building the World Cup tracker with Claude Code: a one-page case study

*Draft. The sections marked **Tomas** are his to write from memory. The older slide-by-slide draft from June 2026 is kept in [world_cup_tracker_ai_case_study_draft.md](world_cup_tracker_ai_case_study_draft.md).*

## The project in one line

A public dataset and site for the 2026 World Cup (48 squads, 1,248 players, their clubs, matches and statistics) with Elo ratings, a match forecast model and two statistical analyses, live at https://worldcupplayertracker.netlify.app/.

## How the work was split

- **Data pipeline (July–September 2026):** squad ingestion, stable IDs, Wikidata matching, club normalisation and geocoding. 11 commits under Tomas's name. **Tomas:** say how AI tools were used here.
- **Site and analyses (October–November 2026):** Claude Code worked on separate `claude/*` branches, one pull request per change. Tomas reviewed and merged each pull request. **Tomas:** say what you looked for when reviewing. 67 of the 94 commits on `main` by 2026-11-06 are Claude's, merged through 16 pull requests.
- **Interview polish (December 2026):** Claude Code drafted the models reference, the from-scratch notebook's code and the past-tournament backtest. Tomas wrote the notebook's explanations and made every commit and push himself. He checked all 150 players in the matcher sample himself, then had Codex proofread his verdicts (it changed none; many players had moved clubs since the tournament, so he wanted a second pass) and write the evidence note for each row.

## The guardrails, and why they don't depend on trusting the AI

| Guardrail | What it catches |
|---|---|
| Data contract (`data/contract/exports.yaml`), checked on every exported row in CI | A field with the wrong type, a null where none is allowed, a broken reference between tables |
| Rebuild test (`tests/test_analyses.py`) | A committed analysis result that no longer follows from the code and the data |
| Second-source identity tests (`tests/test_player_identity.py`) | A player matched to the wrong person: compares birth date and position with Wikipedia's final squads |
| Plans written before results (`docs/decision_log.md`) | Choosing the evaluation after seeing which one looks best |
| Independent re-derivation (`notebooks/ordered_logit_from_scratch.ipynb`) | A model that runs but is not the model described |

The lesson behind the third row: **consistency checks cannot catch a record that is consistently wrong.** Five players had been matched to a namesake on Wikidata. Each wrong record agreed with itself and passed every integrity check. Only comparing with an independent source exposed them.

## Moments the AI was wrong or incomplete, and how they were caught

**Tomas:** write two or three, from memory, each in three parts: what Claude produced, how the problem showed up, and what changed afterwards (a test, a rule, a habit). Keep only moments you remember first-hand.

Candidates from the repository's history, to jog memory (check each before using it):

- The five wrong-person matches: four fixed in one pull request (`04001da`), then a fifth, Kim Tae-hyeon, found afterwards (`19be99b`). Why did the first sweep miss him?
- The rule "when sources disagree, follow FIFA" set 27 birth dates to FIFA's, and one was reverted (`1672453`): FIFA's 1 January for Abdulaziz Hatem was a placeholder.
- Home page counts ("Roughly 500 player records…") that no file in the repo backed, replaced by computed counts (decision log, 2026-11-05).
- The README saying the site did not show the analyses "yet", after the analysis pages had gone live (fixed 2026-12-07).

1. (to fill in)
2. (to fill in)
3. (to fill in)

## What I would do the same way again

**Tomas:** one or two sentences.
