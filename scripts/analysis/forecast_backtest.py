#!/usr/bin/env python3
"""
The match forecast model tested on four World Cups: 2014, 2018, 2022 and 2026.

The plan was fixed before this was run (docs/decision_log.md, 2026-12-08):

- The model is unchanged: the symmetric ordered logit on the Elo gap and the
  home flag from team_strength.py, refitted for each tournament on every
  international from 1994-01-01 to the eve of that tournament, so no
  tournament is forecast with a model that saw it.
- Each match is forecast from both teams' Elo just before it.
- Scores per tournament and pooled: ranked probability score (RPS), log loss,
  Brier score and accuracy, against a forecast that knows only the training
  draw rate and one that gives a third to each result.
- Calibration pooled over all 296 matches, with 95% Wilson intervals.
- One correction, tested walk-forward: a slope on the model's score and a new
  cut point, fitted on earlier World Cups only and applied to the next one.
  It replaces the model only if its pooled RPS gain has a 95% interval that
  excludes zero.

The 2026 matches come from the same martj42 snapshot as the rest, so the 2026
scores here equal those in match_forecasts_2026.json.

Outputs, in data/processed/analysis:
- forecast_backtest.json: scores, calibration, the recalibration test and
  every match's forecast.
- forecast_calibration_pooled.svg: the pooled calibration chart.

Usage:
    python scripts/analysis/forecast_backtest.py
"""

from __future__ import annotations

import math

import numpy as np

import ordered_logit as ol
import team_strength as ts
from analysis_data import OUTPUT_DIR, REPO_ROOT, rounded, write_output

TOURNAMENTS = {
    "2014": ("2014-06-12", "2014-07-13"),
    "2018": ("2018-06-14", "2018-07-15"),
    "2022": ("2022-11-20", "2022-12-18"),
    "2026": ("2026-06-11", "2026-07-19"),
}
SEED = 2026
CHART = OUTPUT_DIR / "forecast_calibration_pooled.svg"


def wilson(successes: int, n: int, z: float = 1.96) -> list[float]:
    """95% Wilson interval for a share."""
    p = successes / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [centre - half, centre + half]


def calibration(P: np.ndarray, y: np.ndarray) -> list[dict]:
    """team_strength's bands, with a Wilson interval on each share."""
    bands = ts.calibration(P, y)
    forecast, happened = P.ravel(), np.eye(3)[y].ravel()
    for band in bands:
        low, high = band["band"]
        inside = (forecast >= low) & ((forecast < high) if high < 1 else (forecast <= 1))
        if inside.any():
            band["share_ci95"] = [rounded(v) for v in wilson(int(happened[inside].sum()), int(inside.sum()))]
    return bands


def tournament(rows: list[dict], start: str, end: str) -> dict:
    train = [r for r in rows if ts.TRAIN_START <= r["date"] < start]
    X_train, y_train = ts.features(train)
    model = ol.fit(X_train, y_train, ts.FEATURES)
    test = [r for r in rows if r["tournament"] == "FIFA World Cup" and start <= r["date"] <= end]
    X, y = ts.features(test)
    # martj42 lists a host as the first-named team in its home matches, so the
    # home flag is 1 there and 0 on neutral ground.
    return {"model": model, "train_n": len(y_train), "draw_rate": float((y_train == ol.DRAW).mean()),
            "rows": test, "X": X, "y": y, "score": X @ model.beta, "P": model.predict(X)}


def forecasts(t: dict) -> dict[str, np.ndarray]:
    n, d = len(t["y"]), t["draw_rate"]
    return {
        "elo_model": t["P"],
        "draw_rate_only": np.tile([(1 - d) / 2, d, (1 - d) / 2], (n, 1)),
        "one_third_each": np.full((n, 3), 1 / 3),
    }


def recalibrate(results: dict[str, dict]) -> tuple[dict, np.ndarray, np.ndarray, np.ndarray]:
    """Walk forward: for each tournament after the first, fit P(win) = F(a * score - c)
    on the earlier tournaments' model scores and results, and forecast this one."""
    years = list(results)
    steps, base_rps, recal_rps, P_recal = [], [], [], []
    for i, year in enumerate(years[1:], 1):
        earlier = years[:i]
        score = np.concatenate([results[e]["score"] for e in earlier])[:, None]
        y_fit = np.concatenate([results[e]["y"] for e in earlier])
        fit = ol.fit(score, y_fit, ["model_score"], start=np.array([1.0, np.log(0.65)]))
        t = results[year]
        P = fit.predict(t["score"][:, None])
        base = ol.ranked_probability_score(t["P"], t["y"])
        recal = ol.ranked_probability_score(P, t["y"])
        steps.append({
            "forecast": year,
            "fitted_on": earlier,
            "matches_fitted_on": int(len(y_fit)),
            "slope": rounded(fit.beta[0]),
            "slope_ci95": [rounded(fit.beta[0] - 1.96 * fit.bse[0]), rounded(fit.beta[0] + 1.96 * fit.bse[0])],
            "cut": rounded(fit.cut),
            "model_cut": rounded(t["model"].cut),
            "ranked_probability_score": rounded(recal.mean()),
            "ranked_probability_score_model": rounded(base.mean()),
        })
        base_rps.append(base)
        recal_rps.append(recal)
        P_recal.append(P)
    base_all, recal_all = np.concatenate(base_rps), np.concatenate(recal_rps)
    gap = recal_all - base_all
    gap_ci = ol.bootstrap_ci(gap, SEED)
    summary = {
        "how": "P(win) = F(slope x model score - cut), P(loss) = F(-slope x model score - cut), fitted on earlier "
               "World Cups only. A slope above 1 means the model was underconfident (its probabilities should be "
               "further from the middle); below 1, overconfident.",
        "steps": steps,
        "matches_forecast": int(len(gap)),
        "ranked_probability_score": rounded(recal_all.mean()),
        "ranked_probability_score_model": rounded(base_all.mean()),
        "gap": rounded(gap.mean()),
        "gap_ci95": [rounded(v) for v in gap_ci],
        "rule": "Adopt the correction only if the 95% interval of the gap (recalibrated minus model, below zero is "
                "better) lies wholly below zero.",
        "adopted": bool(gap_ci[1] < 0),
    }
    return summary, base_all, recal_all, np.vstack(P_recal)


def chart(bands: list[dict], n_matches: int) -> str:
    """The pooled calibration chart as a self-contained SVG: share that happened
    against mean forecast, one dot per band with its 95% interval, and the
    diagonal a perfectly calibrated forecast would follow."""
    W, H = 640, 544
    left, right, top, bottom = 72, 32, 80, 72
    pw, ph = W - left - right, H - top - bottom
    x = lambda v: left + v * pw
    y = lambda v: top + (1 - v) * ph
    ink, ink2, grid, series = "#191919", "#666666", "#e5e5e5", "#257de0"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'font-family="IBM Plex Sans, Helvetica, Arial, sans-serif" role="img" '
        f'aria-labelledby="title desc">',
        f'<title id="title">Calibration of the match forecasts, four World Cups pooled</title>',
        f'<desc id="desc">Each dot is a band of forecast probabilities: its mean forecast against the share of '
        f'those results that happened, with a 95% interval. Points on the diagonal are perfectly calibrated.</desc>',
        f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
        f'<text x="{left}" y="24" font-size="16" font-weight="600" fill="{ink}">How often forecast results happened</text>',
        f'<text x="{left}" y="43" font-size="12" fill="{ink2}">2014, 2018, 2022 and 2026 World Cups, {n_matches} '
        f'matches, three forecasts each.</text>',
        f'<text x="{left}" y="60" font-size="12" fill="{ink2}">Bars are 95% intervals. On the dashed line, '
        f'forecasts would be perfectly calibrated.</text>',
    ]
    for t in (0, 0.2, 0.4, 0.6, 0.8, 1.0):
        out.append(f'<line x1="{x(0)}" y1="{y(t):.1f}" x2="{x(1)}" y2="{y(t):.1f}" stroke="{grid}" stroke-width="1"/>')
        out.append(f'<text x="{x(0) - 8}" y="{y(t) + 4:.1f}" font-size="12" fill="{ink2}" text-anchor="end">{t:.0%}</text>')
        out.append(f'<text x="{x(t):.1f}" y="{y(0) + 20}" font-size="12" fill="{ink2}" text-anchor="middle">{t:.0%}</text>')
    out.append(f'<line x1="{x(0)}" y1="{y(0)}" x2="{x(1)}" y2="{y(1)}" stroke="{ink2}" stroke-width="1.5" '
               f'stroke-dasharray="5 4"/>')
    for b in bands:
        if not b["forecasts"]:
            continue
        cx, cy = x(b["mean_forecast"]), y(b["share_that_happened"])
        lo, hi = b["share_ci95"]
        out.append(f'<line x1="{cx:.1f}" y1="{y(lo):.1f}" x2="{cx:.1f}" y2="{y(hi):.1f}" stroke="{series}" '
                   f'stroke-width="2" stroke-linecap="round"/>')
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{series}" stroke="#ffffff" stroke-width="2">'
                   f'<title>Forecasts {b["band"][0]:.0%}–{b["band"][1]:.0%}: {b["forecasts"]} forecasts, mean '
                   f'{b["mean_forecast"]:.1%}, happened {b["share_that_happened"]:.1%} '
                   f'(95% interval {lo:.1%}–{hi:.1%})</title></circle>')
        # Label on the side away from the diagonal: left of a dot above it, right of one below.
        above = b["share_that_happened"] > b["mean_forecast"]
        out.append(f'<text x="{cx - 10 if above else cx + 10:.1f}" y="{cy + 4:.1f}" font-size="12" fill="{ink}" '
                   f'text-anchor="{"end" if above else "start"}">n = {b["forecasts"]}</text>')
    out.append(f'<text x="{left + pw / 2}" y="{H - 24}" font-size="13" fill="{ink}" text-anchor="middle">'
               f'Mean forecast probability in the band</text>')
    out.append(f'<text transform="translate(20 {top + ph / 2}) rotate(-90)" font-size="13" fill="{ink}" '
               f'text-anchor="middle">Share that happened</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def build() -> tuple[dict, str]:
    rows, _ = ts.rate(ts.load_results())
    results = {year: tournament(rows, *dates) for year, dates in TOURNAMENTS.items()}

    per_tournament = []
    for year, t in results.items():
        per_tournament.append({
            "tournament": year,
            "matches": int(len(t["y"])),
            "trained_on": {"from": ts.TRAIN_START, "to_before": TOURNAMENTS[year][0], "matches": t["train_n"],
                           "draw_share": rounded(t["draw_rate"])},
            "coefficients": {"elo_gap_per_100": rounded(t["model"].beta[0]), "home": rounded(t["model"].beta[1]),
                             "cut": rounded(t["model"].cut)},
            "results": {name: int((t["y"] == k).sum()) for k, name in enumerate(("losses", "draws", "wins"))},
            "scores": ts.score_table(forecasts(t), t["y"], "elo_model"),
        })

    pooled_forecasts = {name: np.vstack([forecasts(t)[name] for t in results.values()])
                        for name in ("elo_model", "draw_rate_only", "one_third_each")}
    y_all = np.concatenate([t["y"] for t in results.values()])
    pooled = ts.score_table(pooled_forecasts, y_all, "elo_model")
    bands = calibration(pooled_forecasts["elo_model"], y_all)
    recalibration, _, _, _ = recalibrate(results)

    matches = []
    for year, t in results.items():
        for r, x, p, outcome in zip(t["rows"], t["X"], t["P"], t["y"]):
            matches.append({
                "tournament": year,
                "date": r["date"],
                "team": r["home_team"],
                "opponent": r["away_team"],
                "team_elo_before": rounded(r["home_elo"], 1),
                "opponent_elo_before": rounded(r["away_elo"], 1),
                "team_at_home": bool(x[1] > 0),
                "p_win": rounded(p[ol.WIN]),
                "p_draw": rounded(p[ol.DRAW]),
                "p_loss": rounded(p[ol.LOSS]),
                "score": f"{r['home_score']}-{r['away_score']}",
                "result": ("loss", "draw", "win")[outcome],
                "ranked_probability_score": rounded(ol.ranked_probability_score(p[None, :], np.array([outcome]))[0]),
            })

    payload = {
        "about": {
            "what": "The pre-match forecast model of match_forecasts_2026.json tested on the 2014, 2018, 2022 and "
                    "2026 World Cups, each forecast by a model trained only on earlier matches.",
            "source": ts.SOURCE,
            "plan": "Fixed before the run; see docs/decision_log.md, 2026-12-08. Two variants were tried: the model "
                    "as it is and one walk-forward recalibration.",
            "model": "Symmetric ordered logit on the Elo gap (per 100 points) and the home flag, refitted for each "
                     "tournament on every international from 1994-01-01 to its eve (scripts/analysis/ordered_logit.py).",
            "matches": "Each tournament's matches as martj42 lists them, seen from its first-named team. Each is "
                       "forecast from both teams' Elo just before it. Results after extra time; a shootout counts "
                       "as a draw.",
            "scores": "Mean per match, lower is better except accuracy. Intervals are 95% bootstrap intervals over "
                      "matches. *_minus_elo_model is the paired gap to the model: above zero means worse than the model.",
            "calibration": "Every forecast probability (three per match) against how often that result happened, "
                           "with 95% Wilson intervals. Chart: forecast_calibration_pooled.svg.",
        },
        "tournaments": per_tournament,
        "pooled": {"matches": int(len(y_all)), "scores": pooled},
        "calibration_pooled": bands,
        "recalibration": recalibration,
        "matches": matches,
    }
    return payload, chart(bands, int(len(y_all)))


def main() -> None:
    payload, svg = build()
    print(f"Wrote {write_output('forecast_backtest', payload).relative_to(REPO_ROOT)}")
    CHART.write_text(svg, encoding="utf-8")
    print(f"Wrote {CHART.relative_to(REPO_ROOT)}")
    for t in payload["tournaments"] + [{"tournament": "pooled", "matches": payload["pooled"]["matches"],
                                        "scores": payload["pooled"]["scores"]}]:
        model = next(s for s in t["scores"] if s["forecast"] == "elo_model")
        base = next(s for s in t["scores"] if s["forecast"] == "draw_rate_only")
        print(f"{t['tournament']:>6} {t['matches']:4} matches  RPS {model['ranked_probability_score']} "
              f"{model['ranked_probability_score_ci95']}  draw-rate-only {base['ranked_probability_score']}  "
              f"accuracy {model['accuracy']}")
    for b in payload["calibration_pooled"]:
        print(f"  band {b['band']}: {b['forecasts']} forecasts, mean {b['mean_forecast']}, happened "
              f"{b['share_that_happened']} {b.get('share_ci95')}")
    r = payload["recalibration"]
    print(f"recalibration: RPS {r['ranked_probability_score']} vs model {r['ranked_probability_score_model']} "
          f"on {r['matches_forecast']} matches, gap {r['gap']} {r['gap_ci95']}, adopted {r['adopted']}")
    for s in r["steps"]:
        print(f"  {s['forecast']}: slope {s['slope']} {s['slope_ci95']}, cut {s['cut']} (model {s['model_cut']})")


if __name__ == "__main__":
    main()
