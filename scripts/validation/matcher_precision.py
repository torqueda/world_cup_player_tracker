#!/usr/bin/env python3
"""
How often the Wikidata matcher's automatic matches point to the right person.

The matcher (scripts/data_pipeline/match_players_to_wikidata.py) accepts its
best candidate on its own when it scores 85 or more and leads the next one by
20 points. Five of those automatic matches later turned out to be namesakes.
This script measures the precision of the rule on a random sample checked by
hand.

The plan, fixed before the sample was drawn (docs/decision_log.md, 2026-12-08):

- Population: players in the 48 final squads whose first Wikidata match was
  automatic, taking the entity the matcher picked, even where it was later
  corrected. Late replacements, matched by name and birth date, and players
  sent to manual review are not in it.
- Sample: 150 players drawn at random with a fixed seed.
- Check: a person opens each Wikidata entity and decides whether it is the
  squad player, from the entity's birth date, position, clubs and photo
  against the squad list (Wikipedia's final squads, which follow FIFA's).
  Verdicts: correct, wrong or unsure.
- Result: precision = correct / (correct + wrong), with a 95% Wilson
  interval, and the worst case counting every unsure as wrong.

Usage:
    python scripts/validation/matcher_precision.py --draw    # write the sheet to fill in
    python scripts/validation/matcher_precision.py --score   # after filling it in
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_player_identity import linked_players  # noqa: E402

MATCHER_OUTPUT = REPO_ROOT / "data/processed/player_wikidata_matching/players_wikidata_enriched.csv"
SHEET = REPO_ROOT / "data/quality/matcher_precision_sample.csv"
RESULT = REPO_ROOT / "data/processed/analysis/matcher_precision.json"  # the Methodology page reads it
AUTO = "wikidata_auto_match_high"
SAMPLE_SIZE = 150
SEED = 20261208
VERDICTS = ("correct", "wrong", "unsure")
SQUADS_PAGE = "https://en.wikipedia.org/wiki/2026_FIFA_World_Cup_squads"
FIELDS = ["sample_no", "player_id", "display_name", "team", "position", "club", "date_of_birth",
          "matcher_qid", "wikidata_url", "squad_list_url", "verdict", "note"]


def population() -> list[dict]:
    """Active squad players whose first match was automatic, with the matcher's pick
    and the squad list's facts."""
    with MATCHER_OUTPUT.open(encoding="utf-8-sig", newline="") as fh:
        picks = {r["player_id"]: r["wikidata_id"] for r in csv.DictReader(fh)
                 if r["data_confidence"] == AUTO and r["wikidata_id"]}
    rows = []
    for ours, squad in linked_players():
        if ours["player_id"] not in picks:
            continue
        rows.append({
            "player_id": ours["player_id"],
            "display_name": ours["display_name"],
            "team": ours["team"],
            "squad_team": squad["team"],  # Wikipedia's name, which its page anchors use
            "position": squad["position"],
            "club": squad["club"],
            "date_of_birth": squad["date_of_birth"],
            "matcher_qid": picks[ours["player_id"]],
            "current_qid": ours.get("wikidata_id") or "",
        })
    return sorted(rows, key=lambda r: r["player_id"])


def draw() -> None:
    if SHEET.exists():
        sys.exit(f"{SHEET.relative_to(REPO_ROOT)} already exists; it is drawn once. Delete it to draw again.")
    people = population()
    sample = random.Random(SEED).sample(people, SAMPLE_SIZE)
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    with SHEET.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        for i, p in enumerate(sample, 1):
            writer.writerow({
                "sample_no": i,
                **{k: p[k] for k in ("player_id", "display_name", "team", "position", "club", "date_of_birth",
                                     "matcher_qid")},
                "wikidata_url": f"https://www.wikidata.org/wiki/{p['matcher_qid']}",
                "squad_list_url": f"{SQUADS_PAGE}#{p['squad_team'].replace(' ', '_')}",
                "verdict": "",
                "note": "",
            })
    corrected = sum(p["matcher_qid"] != p["current_qid"] for p in people)
    print(f"Population: {len(people)} automatic matches in the final squads ({corrected} since corrected).")
    print(f"Wrote {SAMPLE_SIZE} rows to {SHEET.relative_to(REPO_ROOT)}")


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(centre - half, 4), round(centre + half, 4)]


def score() -> None:
    # utf-8-sig: a spreadsheet app saving "CSV UTF-8" adds a byte-order mark.
    with SHEET.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    verdicts = [r["verdict"].strip().lower() for r in rows]
    missing = [r["sample_no"] for r, v in zip(rows, verdicts) if v not in VERDICTS]
    if missing:
        sys.exit(f"{len(missing)} rows have no verdict ({', '.join(VERDICTS)}): sample_no {', '.join(missing[:10])}...")
    counts = {v: verdicts.count(v) for v in VERDICTS}
    judged = counts["correct"] + counts["wrong"]
    people = population()
    current = {p["player_id"]: p["current_qid"] for p in people}
    wrong_rows = [r for r, v in zip(rows, verdicts) if v == "wrong"]
    result = {
        "what": "Precision of the Wikidata matcher's automatic matches (score 85 or more and a 20-point lead), on a "
                "random sample of the final-squad players it matched automatically, each checked against its Wikidata "
                "entity and FIFA's squad list.",
        "plan": "Fixed before the sample was drawn; see scripts/validation/matcher_precision.py and "
                "docs/decision_log.md, 2026-12-08.",
        "population": len(people),
        "sample": len(rows),
        "seed": SEED,
        "verdicts": counts,
        "precision": round(counts["correct"] / judged, 4),
        "precision_ci95": wilson(counts["correct"], judged),
        "precision_worst_case": round(counts["correct"] / len(rows), 4),
        "wrong_since_corrected": sum(current[r["player_id"]] != r["matcher_qid"] for r in wrong_rows),
        "wrong": [{"sample_no": r["sample_no"], "display_name": r["display_name"], "team": r["team"],
                   "matcher_qid": r["matcher_qid"], "current_qid": current[r["player_id"]], "note": r["note"]}
                  for r in wrong_rows],
    }
    RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lo, hi = result["precision_ci95"]
    print(f"Matcher precision {result['precision']:.1%} (95% interval {lo:.1%}–{hi:.1%}) on {judged} sampled "
          f"players; {counts['unsure']} unsure; worst case {result['precision_worst_case']:.1%}")
    print(f"Wrote {RESULT.relative_to(REPO_ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--draw", action="store_true", help="draw the sample and write the sheet")
    group.add_argument("--score", action="store_true", help="score the filled-in sheet")
    args = parser.parse_args()
    draw() if args.draw else score()


if __name__ == "__main__":
    main()
