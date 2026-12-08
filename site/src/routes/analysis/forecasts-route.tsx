import forecastsJson from "@analysis/match_forecasts_2026.json";
import backtestJson from "@analysis/forecast_backtest.json";
import { CountryFlag } from "@/components/country-flag";
import { MetricCard, SectionHeader, SortableTable } from "@/components/ui";
import { formatPct } from "@/lib/format";
import { stageLabel, stageRank } from "@/lib/data/stages";
import { AnalysisPage, IntervalCell, sourceNote } from "@/routes/analysis/shared";

// From scripts/analysis/team_strength.py (the 2026 forecasts) and
// scripts/analysis/forecast_backtest.py (the same model on four World Cups).
// The JSON's own types come from the files, so a renamed key fails the typecheck.
const forecasts = forecastsJson;
const backtest = backtestJson;
type Match = (typeof forecasts.matches)[number];
type ScoreRow = (typeof backtest.pooled.scores)[number];
type Band = (typeof backtest.calibration_pooled)[number];
type TournamentRow = (typeof backtest.tournaments)[number];

function score(rows: ScoreRow[], name: string): ScoreRow {
  const found = rows.find((row) => row.forecast === name);
  if (!found) {
    throw new Error(`no ${name} forecast in the scores`);
  }
  return found;
}

const rps = (value: number) => value.toFixed(3);
const rpsWithInterval = (value: number, [low, high]: number[]) => `${rps(value)} (${rps(low)} to ${rps(high)})`;

const model2026 = score(forecasts.scores, "elo_model");
const base2026 = score(forecasts.scores, "draw_rate_only");
const pooledModel = score(backtest.pooled.scores, "elo_model");
const pooledBase = score(backtest.pooled.scores, "draw_rate_only");
const recal = backtest.recalibration;

// Draws: the model's average draw chance against the share of matches drawn,
// over the four World Cups.
const drawsForecast = backtest.matches.reduce((sum, m) => sum + m.p_draw, 0) / backtest.matches.length;
const drawsHappened = backtest.matches.filter((m) => m.result === "draw").length / backtest.matches.length;

const RESULT_LABEL: Record<string, string> = { home_win: "home win", draw: "draw", away_win: "away win" };

function resultProbability(match: Match, outcome: "home_win" | "draw" | "away_win"): number {
  return outcome === "home_win" ? match.p_home_win : outcome === "draw" ? match.p_draw : match.p_away_win;
}

// A probability cell; the result that happened is in bold.
function probabilityCell(match: Match, outcome: "home_win" | "draw" | "away_win") {
  const value = formatPct(resultProbability(match, outcome));
  return match.result === outcome ? <strong>{value}</strong> : value;
}

const surprises = [...forecasts.matches].sort((a, b) => a.p_result - b.p_result).slice(0, 5);

const tournamentRows = backtest.tournaments.map((t) => ({
  key: t.tournament,
  label: `${t.tournament} World Cup`,
  matches: t.matches,
  model: score(t.scores, "elo_model"),
  base: score(t.scores, "draw_rate_only"),
  uniform: score(t.scores, "one_third_each"),
}));
type TournamentScore = (typeof tournamentRows)[number];
const pooledRow: TournamentScore = {
  key: "pooled",
  label: "All four",
  matches: backtest.pooled.matches,
  model: pooledModel,
  base: pooledBase,
  uniform: score(backtest.pooled.scores, "one_third_each"),
};
const weakest = [...backtest.tournaments].sort(
  (a: TournamentRow, b: TournamentRow) =>
    score(b.scores, "elo_model").ranked_probability_score - score(a.scores, "elo_model").ranked_probability_score,
)[0];

// Share that happened against mean forecast, one dot per band with its 95%
// interval; on the dashed diagonal a forecast is perfectly calibrated.
function CalibrationChart({ bands }: { bands: Band[] }) {
  const width = 560;
  const height = 420;
  const pad = { left: 56, right: 16, top: 16, bottom: 52 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;
  const x = (v: number) => pad.left + v * plotW;
  const y = (v: number) => pad.top + (1 - v) * plotH;
  const ticks = [0, 0.2, 0.4, 0.6, 0.8, 1];
  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="calibration-chart"
      role="img"
      aria-label="Calibration chart: for each band of forecast probabilities, the share of results that happened. The table below gives the same numbers."
    >
      {ticks.map((t) => (
        <g key={t}>
          <line x1={x(0)} x2={x(1)} y1={y(t)} y2={y(t)} stroke="var(--border)" strokeWidth={1} />
          <text x={x(0) - 8} y={y(t) + 4} textAnchor="end" className="calibration-tick">
            {formatPct(t)}
          </text>
          <text x={x(t)} y={y(0) + 20} textAnchor="middle" className="calibration-tick">
            {formatPct(t)}
          </text>
        </g>
      ))}
      <line x1={x(0)} y1={y(0)} x2={x(1)} y2={y(1)} stroke="var(--text-muted)" strokeWidth={1.5} strokeDasharray="5 4" />
      {bands
        .filter((band) => band.forecasts > 0 && band.mean_forecast !== null && band.share_that_happened !== null)
        .map((band) => {
          const mean = band.mean_forecast as number;
          const share = band.share_that_happened as number;
          const [low, high] = band.share_ci95 ?? [share, share];
          const above = share > mean;
          const label = `Forecasts of ${formatPct(band.band[0])} to ${formatPct(band.band[1])}: ${band.forecasts} forecasts, averaging ${formatPct(mean, 1)}; ${formatPct(share, 1)} happened (95% interval ${formatPct(low, 1)} to ${formatPct(high, 1)})`;
          return (
            <g key={band.band.join("-")} className="calibration-point">
              <title>{label}</title>
              {/* A wider invisible target than the mark, for hovering. */}
              <rect x={x(mean) - 14} y={y(high) - 6} width={28} height={y(low) - y(high) + 12} fill="transparent" />
              <line x1={x(mean)} x2={x(mean)} y1={y(low)} y2={y(high)} stroke="var(--accent)" strokeWidth={2} strokeLinecap="round" />
              <circle cx={x(mean)} cy={y(share)} r={5} fill="var(--accent)" stroke="var(--surface)" strokeWidth={2} />
              <text
                x={above ? x(mean) - 10 : x(mean) + 10}
                y={y(share) + 4}
                textAnchor={above ? "end" : "start"}
                className="calibration-label"
              >
                n = {band.forecasts}
              </text>
            </g>
          );
        })}
      <text x={pad.left + plotW / 2} y={height - 8} textAnchor="middle" className="calibration-axis">
        Mean forecast probability in the band
      </text>
      <text transform={`translate(14 ${pad.top + plotH / 2}) rotate(-90)`} textAnchor="middle" className="calibration-axis">
        Share that happened
      </text>
    </svg>
  );
}

export function ForecastsRoute() {
  return (
    <AnalysisPage
      slug="forecasts"
      className="forecasts-page"
      intro={`Before each of the ${forecasts.matches.length} matches, a model of Elo ratings gave the chances of a win, a draw and a loss. Here is every forecast next to what happened, and how the same model did at the three World Cups before. A model's forecast, not betting odds.`}
    >
      <section id="scores" className="content-panel reveal">
        <SectionHeader
          title="How good were the forecasts?"
          note="Scored with the ranked probability score: 0 is every result called with certainty, and lower is better. It credits a forecast for putting its probability near the result, so calling a draw when a team won costs less than calling a loss."
        />
        <div className="metrics-grid metrics-grid-centered metrics-grid-4">
          <MetricCard
            label="2026 World Cup"
            value={rps(model2026.ranked_probability_score)}
            note={`against ${rps(base2026.ranked_probability_score)} for a forecast that knows only how often matches are drawn`}
          />
          <MetricCard
            label="Four World Cups, 2014 to 2026"
            value={rps(pooledModel.ranked_probability_score)}
            note={`against ${rps(pooledBase.ranked_probability_score)}, over ${backtest.pooled.matches} matches`}
          />
          <MetricCard
            label="Most likely result happened"
            value={formatPct(model2026.accuracy)}
            note={`of 2026 matches; ${formatPct(pooledModel.accuracy)} over all four`}
          />
          <MetricCard
            label="Draws, four World Cups"
            value={`${formatPct(drawsForecast)} / ${formatPct(drawsHappened)}`}
            note="forecast on average, against the share of matches drawn"
          />
        </div>
        <SortableTable
          focusable
          className="wide-table"
          rows={[...tournamentRows, pooledRow]}
          getRowKey={(row) => row.key}
          caption="Ranked probability score by World Cup"
          columns={[
            { key: "label", label: "World Cup", render: (row) => (row.key === "pooled" ? <strong>{row.label}</strong> : row.label) },
            { key: "matches", label: "Matches", align: "right", render: (row) => row.matches },
            {
              key: "model",
              label: "Elo model",
              align: "right",
              render: (row) => <IntervalCell text={rpsWithInterval(row.model.ranked_probability_score, row.model.ranked_probability_score_ci95)} />,
            },
            { key: "base", label: "Draw rate only", align: "right", render: (row) => rps(row.base.ranked_probability_score) },
            { key: "uniform", label: "A third each", align: "right", render: (row) => rps(row.uniform.ranked_probability_score) },
            { key: "accuracy", label: "Most likely happened", align: "right", render: (row) => formatPct(row.model.accuracy) },
          ]}
        />
        <p className="insight-note note-spaced">
          Each World Cup was forecast by a model trained only on matches before it. The model beat both baselines at every
          tournament, but 2026 was its best one, not a typical one: the score over all four is the fairer guide. Its
          weakest was {weakest.tournament}, barely better than knowing the draw rate. The smaller figures are 95% intervals.
        </p>
      </section>

      <section id="calibration" className="content-panel reveal">
        <div className="calibration-layout">
          <div className="calibration-main">
            <SectionHeader
              title="When it said 50%, did it happen half the time?"
              note={
                <>
                  Every forecast probability, three per match over {backtest.pooled.matches} matches at four World Cups,
                  grouped into bands. On the dashed line, forecasts would be perfectly calibrated.{" "}
                  <span className="nowrap">Bars are 95% intervals.</span>
                </>
              }
            />
            <figure className="calibration-figure">
              <CalibrationChart bands={backtest.calibration_pooled} />
            </figure>
          </div>
          <div className="calibration-side">
            <h3 className="subsection-heading">The numbers behind the chart</h3>
            <SortableTable
              rows={backtest.calibration_pooled}
              getRowKey={(row) => row.band.join("-")}
              caption="Calibration over four World Cups"
              columns={[
                { key: "band", label: "Forecast band", render: (row) => `${formatPct(row.band[0])} to ${formatPct(row.band[1])}` },
                { key: "n", label: "Forecasts", align: "right", render: (row) => row.forecasts },
                { key: "mean", label: "Mean forecast", align: "right", render: (row) => formatPct(row.mean_forecast, 1) },
                {
                  key: "share",
                  label: "Happened",
                  align: "right",
                  render: (row) =>
                    row.share_ci95 ? (
                      <IntervalCell
                        text={`${formatPct(row.share_that_happened, 1)} (${formatPct(row.share_ci95[0], 1)} to ${formatPct(row.share_ci95[1], 1)})`}
                      />
                    ) : (
                      formatPct(row.share_that_happened, 1)
                    ),
                },
              ]}
            />
          <p className="insight-note">
            Results the model gave about even odds happened six times in ten. It
            expects more draws than World Cups produce, because it learns from all internationals, friendlies included, and
            World Cup matches are drawn less often. A correction fitted on earlier World Cups did not forecast later ones
            better (ranked probability score {rps(recal.ranked_probability_score)} against {rps(recal.ranked_probability_score_model)} on{" "}
            {recal.matches_forecast} matches). Thus, the model was left as it is.
          </p>
          </div>
        </div>
      </section>

      <section id="matches" className="content-panel reveal">
        <SectionHeader
          title="Every 2026 match"
          note="The chances before kick-off, from both teams' ratings just before the match. The result that happened is in bold. Sort by the last column to find the surprises."
        />
        <div className="forecast-layout">
          <SortableTable<Match>
            focusable
            className="wide-table forecast-table"
            rows={forecasts.matches}
            getRowKey={(row) => row.match_id}
            initialSortKey="date"
            caption="Pre-match forecasts and results, 2026 World Cup"
            columns={[
              {
                key: "date",
                label: "Date",
                sortValue: (row) => `${row.match_date} ${String(stageRank(row.stage)).padStart(2, "0")} ${row.match_id}`,
                render: (row) => (
                  <>
                    {row.match_date}
                    <span className="table-cell-note">{stageLabel(row.stage)}</span>
                  </>
                ),
              },
              {
                key: "match",
                label: "Match",
                sortValue: (row) => row.home_team,
                render: (row) => (
                  <span className="forecast-match">
                    <span className="team-cell">
                      <CountryFlag country={row.home_team} />
                      {row.home_team}
                    </span>
                    <span className="forecast-score">
                      {row.home_score}–{row.away_score}
                    </span>
                    <span className="team-cell">
                      <CountryFlag country={row.away_team} />
                      {row.away_team}
                    </span>
                  </span>
                ),
              },
              { key: "home", label: "Home win", align: "right", sortValue: (row) => row.p_home_win, initialAsc: false, render: (row) => probabilityCell(row, "home_win") },
              { key: "draw", label: "Draw", align: "right", sortValue: (row) => row.p_draw, initialAsc: false, render: (row) => probabilityCell(row, "draw") },
              { key: "away", label: "Away win", align: "right", sortValue: (row) => row.p_away_win, initialAsc: false, render: (row) => probabilityCell(row, "away_win") },
              {
                key: "surprise",
                label: "Chance of what happened",
                align: "right",
                sortValue: (row) => row.p_result,
                render: (row) => formatPct(row.p_result),
              },
            ]}
          />
          <aside className="forecast-surprises" aria-labelledby="surprises-heading">
            <h3 id="surprises-heading" className="subsection-heading">
              The biggest surprises
            </h3>
            {surprises.map((match) => (
              <MetricCard
                key={match.match_id}
                label={`${match.home_team} ${match.home_score}–${match.away_score} ${match.away_team}`}
                value={formatPct(match.p_result)}
                note={`chance the model gave a ${RESULT_LABEL[match.result]} (${stageLabel(match.stage).toLowerCase()})`}
              />
            ))}
          </aside>
        </div>
      </section>

      <section id="method" className="content-panel reveal">
        <SectionHeader
          title="How this was calculated"
          note="The data, the model and how it was tested, for every chart and table on this page."
        />
        <div className="method-cols">
          <dl className="definition-list">
            <div className="definition-item">
              <dt>Ratings</dt>
              <dd>
                World Football Elo ratings rebuilt from every men&apos;s international since 1872 ({forecasts.about.source.name},
                CC0). Each match uses both teams&apos; ratings just before it, so the ratings take in earlier results at the
                same tournament.
              </dd>
            </div>
            <div className="definition-item">
              <dt>Model</dt>
              <dd>
                An ordered logistic regression on the Elo gap and playing at home, trained on {forecasts.about.trained_on.matches.toLocaleString("en-US")}{" "}
                internationals from 1994 to the eve of the tournament. Every 100 Elo points multiplies the odds of the
                better result by {forecasts.about.coefficients[0].odds_ratio.toFixed(2)}; two equal teams on neutral ground
                draw {formatPct(forecasts.about.draw_chance_between_equal_teams)} of the time.
              </dd>
            </div>
            <div className="definition-item">
              <dt>Limits</dt>
              <dd>
                Even over four World Cups the intervals are wide, and the model knows only ratings and home ground: not
                injuries, line-ups or anything about the squads.
              </dd>
            </div>
          </dl>
          <div>
            <dl className="definition-list">
              <div className="definition-item">
                <dt>Results</dt>
                <dd>{forecasts.about.results}</dd>
              </div>
              <div className="definition-item">
                <dt>Testing</dt>
                <dd>
                  The same model was refitted before the 2014, 2018 and 2022 World Cups on matches before each, and scored on
                  them. The plan, including the one correction tried, was written down before the test was run.
                </dd>
              </div>
            </dl>
            <div className="method-source">
              {sourceNote(
                  "Pre-match win, draw and loss probabilities from an ordered logistic regression on Elo ratings.",
                  `The ${forecasts.matches.length} matches of 2026, and the 64 of each of 2014, 2018 and 2022 as a test.`,
                  "95% intervals",
                )}
            </div>
          </div>
        </div>
      </section>
    </AnalysisPage>
  );
}
