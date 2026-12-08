# How AI coding tools were used

A short, factual record. The full case study, with the moments AI output was wrong and how it was caught, is in [presentation/world_cup_tracker_ai_case_study_draft.md](../presentation/world_cup_tracker_ai_case_study_draft.md) (being finished).

## The workflow

- **July–September 2026 (dataset build):** the data pipeline (ingestion, stable IDs, Wikidata matching, club normalisation, geocoding). Its 11 commits are under Tomas's name (the account was then called Ferenhal). *Tomas: add how AI tools were used in this phase.*
- **October–November 2026 (site and analyses):** Claude Code worked on separate `claude/*` branches. Tomas reviewed each pull request and merged it. Of the 94 commits on `main` as of 2026-11-06, 67 are Claude's; the 16 merge commits that brought them in are Tomas's. That includes the Elo rebuild, the ordered logit, the win-factors and photo analyses, the data contract and the identity tests.
- **December 2026 (polish):** Claude Code wrote `docs/MODELS.md`, the from-scratch notebook's code and these notes; Tomas decides what is merged and does every commit and push himself.

## Guardrails that do not depend on trusting the AI

- **Data contract** (`data/contract/exports.yaml`): every exported field's type, nullability and allowed values, checked on every row in CI.
- **Rebuild test** (`tests/test_analyses.py`): reruns every analysis and fails if a committed output no longer follows from the code and the data.
- **Second-source identity tests** (`tests/test_player_identity.py`): compare each player's birth date and position with Wikipedia's final squads. This is what caught the five wrong-person matches.
- **Independent re-derivation** of the forecast model (`notebooks/ordered_logit_from_scratch.ipynb`), which does not use statsmodels.

## What Tomas decided, and what he caught

*To be written by Tomas from memory. Two or three specific moments, each with what the AI produced, how the problem showed up, and what changed afterwards.*

1. (to fill in)
2. (to fill in)
3. (to fill in)
