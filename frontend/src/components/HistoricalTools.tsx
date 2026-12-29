import { GoArrow } from "./Icons";
import { OptionBar } from "./OptionBar";
import { LabChart } from "./Workspace";
import {
  ExposureHistory,
  Compare,
  Mix,
  Threshold,
  Trades,
  Intervals,
  Stages,
} from "./Insights";
import { useState, type ReactNode } from "react";
import advanced from "../advanced.json";
import saved from "../readiness.json";
import signals from "../signals.json";
import { run, Curve } from "./Dashboard";
import type { NavTab } from "./FloatingNav";

export const historicalTabs: NavTab[] = [
  "networth",
  "risk",
  "allocation",
  "validation",
  "release",
  "challenge",
  "timeline",
  "scanner",
  "lab",
  "ablation",
  "research",
];
const curve = run.equity_curve;
const pct = (x: number) => (x * 100).toFixed(2) + "%";
const cash = (x: number) =>
  x.toLocaleString("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  });
const nice = (s: string) => s.replaceAll("_", " ").toLowerCase();
const config = saved.configurations[1];
const heldOrExited = curve.map((mark) => {
  const exits = tradesForDate(mark.session_date);
  return { held: mark.positions.map((p) => p.symbol), exits };
});
function tradesForDate(day: string) {
  return run.trades
    .filter((t) => t.exit.execution_date === day)
    .map((t) => t.entry.symbol);
}
function reason(frame: number, symbol: string, score: number) {
  if (score == null) return "Unavailable";
  if (score < 0.6) return "Below threshold";
  if (frame === curve.length - 1) return "Final close";
  if (heldOrExited[frame].held.includes(symbol)) return "Already held";
  if (heldOrExited[frame].exits.includes(symbol)) return "Exited today";
  return "Eligible for sizing";
}

const trades = run.trades;
const names = trades[0].factors.map((f) => f.label);

function Table({ headers, rows }: { headers: string[]; rows: ReactNode[][] }) {
  return (
    <details className="chartdetails">
      <summary>
        {headers[0]} · {rows.length} records
      </summary>
      <div
        className="study-table"
        tabIndex={0}
        role="region"
        aria-label={headers.join(", ")}
      >
        <table className="data-table">
          <thead>
            <tr>
              {headers.map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i}>
                {row.map((value, k) => (
                  <td key={k}>{value}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

function FactorHistory({ frame, symbol }: { frame: number; symbol: number }) {
  const [cell, inspect] = useState([0, 0]);
  const start = Math.max(0, frame - 19);
  const frames = signals.frames.slice(start, frame + 1);
  const [factor, offset] = cell;
  const day = Math.min(offset, frames.length - 1);
  const value = frames[day][symbol][factor + 2];
  return (
    <figure className="insight">
      <figcaption>
        Factor history · {run.symbols[symbol]}
        <small>Last {frames.length} sessions</small>
      </figcaption>
      <div className="votemap">
        {names.map((name, i) => (
          <div key={name}>
            <span>{name}</span>
            {frames.map((r, j) => {
              const vote = r[symbol][2 + i];
              return (
                <button
                  key={j}
                  aria-label={
                    name +
                    " " +
                    curve[start + j].session_date +
                    " " +
                    (vote ?? "unavailable")
                  }
                  aria-pressed={i === factor && j === day}
                  onClick={() => inspect([i, j])}
                  onFocus={() => inspect([i, j])}
                  onPointerEnter={() => inspect([i, j])}
                  style={{
                    background:
                      vote == null
                        ? "#fff"
                        : vote === 0
                          ? "#e5eaf2"
                          : "color-mix(in srgb," +
                            (vote > 0 ? "#8ab593" : "#d9948a") +
                            " " +
                            (20 + Math.abs(vote) * 80) +
                            "%,white)",
                  }}
                >
                  {vote == null ? "?" : vote > 0 ? "+" : vote < 0 ? "−" : ""}
                </button>
              );
            })}
          </div>
        ))}
      </div>
      <div className="bar">
        <b>
          {curve[start + day].session_date} · {names[factor]} · {value ?? "N/A"}
        </b>
        <small>− Negative · Blank neutral · + Positive</small>
      </div>
    </figure>
  );
}

export function SignalGrid({
  frame,
  history = false,
}: {
  frame: number;
  history?: boolean;
}) {
  const [focus, setFocus] = useState(0);
  const mark = curve[frame];
  const rows = signals.frames[frame].map(([price, score, ...votes], i) => ({
    symbol: run.symbols[i],
    price,
    score,
    votes,
    i,
  }));
  const stock = rows[focus];
  return (
    <section className="sheet">
      <h2>Closing signals · {mark.session_date}</h2>
      <p>
        Ranked by score. A score of 0.60 qualifies for review. Cash, holdings
        and risk checks determine whether an order follows.
      </p>
      <OptionBar className="stock-strip" layout="cards" aria-label="Closing signals">
        {[...rows]
          .sort((a, b) => b.score - a.score)
          .map((r) => (
            <button
              key={r.symbol}
              aria-pressed={focus === r.i}
              style={{
                background:
                  r.score == null
                    ? "#eef2f7"
                    : r.score >= 0.6
                      ? "#dfeae0"
                      : r.score < 0
                        ? "#f3dfdc"
                        : "#edeae2",
              }}
              onClick={() => setFocus(r.i)}
            >
              <b>{r.symbol}</b>
              <strong>{r.score?.toFixed(2) ?? "Unavailable"}</strong>
              {cash(r.price)}
              <small>{reason(frame, r.symbol, r.score)}</small>
            </button>
          ))}
      </OptionBar>
      {history && (
        <FactorHistory key={frame + "-" + focus} frame={frame} symbol={focus} />
      )}
      <h3>
        {stock.symbol} · {reason(frame, stock.symbol, stock.score)}
      </h3>
      <p>
        {mark.positions.find((p) => p.symbol === stock.symbol)?.quantity ?? 0}{" "}
        shares held · Equal factor weights
      </p>
      <Compare
        title={stock.symbol + " · factor profile"}
        labels={names}
        metrics={[
          { label: "Votes", unit: "score", values: stock.votes },
          {
            label: "Weighted",
            unit: "score",
            values: stock.votes.map((v) => (v == null ? null : v * 0.2)),
          },
        ]}
      />
      <p>
        Each contribution equals the factor score × 20%. These signals use only
        information through the selected close.
      </p>
    </section>
  );
}

function Sensitivity() {
  return (
    <section className="sheet">
      <h2>Portfolio stress tests</h2>
      <Compare
        title="Scenario results"
        labels={advanced.metrics.map((m) => m.name)}
        metrics={[
          {
            label: "Return",
            unit: "percent",
            values: advanced.metrics.map((m) => m.net),
          },
          {
            label: "Drawdown",
            unit: "percent",
            values: advanced.metrics.map((m) => m.drawdown),
          },
          {
            label: "Costs",
            unit: "money",
            values: advanced.metrics.map((m) => m.costs),
          },
          {
            label: "Stops",
            unit: "count",
            values: advanced.metrics.map((m) => m.stops),
          },
        ]}
      />
      <p>
        Each row reruns the same 746 sessions with one rule changed. The
        baseline charges 10 basis points per side, risks 0.5% per trade, uses a
        5% stop and expires after {run.policy.max_hold_sessions} sessions. The
        tighter stop is 3%.
      </p>
      <Table
        headers={[
          "Scenario",
          "Return",
          "Max drawdown",
          "Costs",
          "Sales",
          "Stops",
        ]}
        rows={advanced.metrics.map((m) => [
          m.name,
          pct(m.net),
          pct(m.drawdown),
          cash(m.costs),
          m.sales,
          m.stops,
        ])}
      />
    </section>
  );
}

function Ablation() {
  return (
    <section className="sheet">
      <h2>What does each factor contribute?</h2>
      <Compare
        title="Excluded factor"
        labels={advanced.ablation.variants.map((m) => nice(m.excluded_factor))}
        metrics={[
          {
            label: "Impact",
            unit: "points",
            values: advanced.ablation.variants.map(
              (m) => m.delta_return_vs_baseline,
            ),
          },
          {
            label: "Return",
            unit: "percent",
            values: advanced.ablation.variants.map((m) => m.total_return),
          },
          {
            label: "Drawdown",
            unit: "percent",
            values: advanced.ablation.variants.map((m) => m.max_drawdown),
          },
          {
            label: "Sales",
            unit: "count",
            values: advanced.ablation.variants.map((m) => m.realized_sales),
          },
        ]}
      />
      <p>
        Remove one factor at a time and give the remaining four equal weights.
        Changes are relative to the {pct(run.e1_total_return)} baseline. These
        development results do not select a new policy.
      </p>
      <Table
        headers={[
          "Excluded factor",
          "Return",
          "Change (pp)",
          "Max drawdown",
          "Sales",
        ]}
        rows={advanced.ablation.variants.map((v) => [
          nice(v.excluded_factor),
          pct(v.total_return),
          (v.delta_return_vs_baseline * 100).toFixed(2),
          pct(v.max_drawdown),
          v.realized_sales,
        ])}
      />
    </section>
  );
}

function Studies() {
  return (
    <>
      <LabChart />
      <Sensitivity />
      <Ablation />
      <section className="sheet">
        <h2>Forward outcomes and predictions</h2>
        <Compare
          title="Model error"
          labels={advanced.models.map((m) => nice(m.family))}
          metrics={[
            {
              label: "Absolute error",
              unit: "percent",
              values: advanced.models.map((m) => m.mae_pct),
            },
            {
              label: "Brier score",
              unit: "score",
              values: advanced.models.map((m) => m.brier_score),
            },
            {
              label: "Evaluations",
              unit: "count",
              values: advanced.models.map((m) => m.eval_count),
            },
          ]}
        />
        <p>
          Every tenth session, measure the return from the next open through the
          tenth close, after 10 basis points per side. Fit on labels that
          matured by December 2021. Evaluate on 2022 signals and exclude labels
          crossing the split.
        </p>
        <Table
          headers={[
            "Model",
            "Training",
            "Evaluation",
            "Mean absolute error",
            "Brier score",
          ]}
          rows={advanced.models.map((m) => [
            nice(m.family),
            m.train_count,
            m.eval_count,
            pct(m.mae_pct),
            m.brier_score,
          ])}
        />
        <h3>First barrier reached</h3>
        <p>
          Separate 10-session outcome study across all sampled dates, including
          those crossing the model split. Profit barrier 5% · loss barrier 3%.
        </p>
        <Mix
          title="Outcome distribution"
          items={Object.entries(advanced.outcomes).map(([label, n]) => [
            nice(label),
            n,
          ])}
        />
      </section>
      <section className="sheet">
        <h2>Weight adaptation · INFY</h2>
        <Compare
          title="Decisions"
          labels={advanced.adaptation.map((m) =>
            m.uses_adaptive_weights ? "Adaptive" : "Fixed",
          )}
          metrics={[
            {
              label: "Buys",
              unit: "count",
              values: advanced.adaptation.map((m) => m.buy_count),
            },
            {
              label: "Changes",
              unit: "count",
              values: advanced.adaptation.map((m) => m.weight_changes),
            },
            {
              label: "Fallbacks",
              unit: "count",
              values: advanced.adaptation.map((m) => m.fallback_count),
            },
          ]}
        />
        <p>
          Daily signal experiment using matured 10-session returns. Counts
          reflect hypothetical decisions from a flat position. Drift protection
          caused frequent fallbacks, limiting interpretation.
        </p>
        <Table
          headers={[
            "Weights",
            "Signals",
            "Buy signals",
            "Weight changes",
            "Fallbacks",
          ]}
          rows={advanced.adaptation.map((t) => [
            t.uses_adaptive_weights ? "Adaptive" : "Fixed",
            t.total_decisions,
            t.buy_count,
            t.weight_changes,
            t.fallback_count,
          ])}
        />
      </section>
      <section className="sheet">
        <h2>Alternative factor votes</h2>
        <Compare
          title="Vote comparison"
          labels={advanced.slots.map((m) => m.challenger_name)}
          metrics={[
            {
              label: "Changes",
              unit: "count",
              values: advanced.slots.map((m) =>
                m.missing_or_fallback_count === m.total_observations
                  ? null
                  : m.changed_votes_count,
              ),
            },
            {
              label: "Fallbacks",
              unit: "count",
              values: advanced.slots.map((m) => m.missing_or_fallback_count),
            },
          ]}
        />
        <p>
          Independent short-window voting rules applied to the same stocks. The
          peer comparison needs dated sector membership, so fallback votes do
          not establish its value.
        </p>
        <Table
          headers={["Alternative", "Observations", "Changes", "Fallbacks"]}
          rows={advanced.slots.map((s) => [
            s.challenger_name,
            s.total_observations,
            s.missing_or_fallback_count === s.total_observations
              ? "Unavailable"
              : s.changed_votes_count,
            s.missing_or_fallback_count,
          ])}
        />
        <p>
          External signals and dividend income are unavailable. The current
          evidence lacks dated publication, revision and entitlement records.
        </p>
      </section>
    </>
  );
}

function Validation() {
  return (
    <>
      <section className="sheet">
        <h2>Recorded validation · 2023–2024</h2>
        <Compare
          title="Saved results"
          labels={saved.validation.map((m) => m.name)}
          metrics={[
            {
              label: "Net return",
              unit: "percent",
              values: saved.validation.map((m) => m.net / 100),
            },
            {
              label: "Drawdown",
              unit: "percent",
              values: saved.validation.map((m) => m.drawdown / 100),
            },
          ]}
        />
        <p>
          Previously explored period · ₹10,00,000 starting capital ·{" "}
          {saved.sessions} shared sessions. The saved report references the
          verified approval manifest. These figures were read from the report,
          without rerunning validation.
        </p>
        <Table
          headers={["Strategy", "Net return", "Max drawdown"]}
          rows={saved.validation.map((v) => [
            v.name,
            v.net + "%",
            v.drawdown + "%",
          ])}
        />
        <p>
          The selected strategy lost money while the benchmark rose. Keep this
          result separate from the sealed evaluation.
        </p>
      </section>
      <section className="sheet">
        <h2>Uncertainty · 2020–2022</h2>
        <Intervals rows={advanced.intervals} />
        <p>
          Strict minus baseline daily return, in basis points. Each paired block
          bootstrap uses {advanced.intervals[0].repetitions} resamples of the
          same {advanced.intervals[0].n_shared_dates} sessions.
        </p>
        <Table
          headers={[
            "Block length",
            "Mean difference",
            "95% interval",
            "Includes zero",
          ]}
          rows={advanced.intervals.map((v) => [
            v.block_length,
            v.mean_diff_bps,
            v.ci95_low_bps + " to " + v.ci95_high_bps,
            v.spans_zero ? "Yes" : "No",
          ])}
        />
        <p>{advanced.intervals.find((i) => i.block_length === 10)?.note}</p>
      </section>
    </>
  );
}

function Release() {
  return (
    <>
      <section className="sheet">
        <div className="bar">
          <h2>Final evaluation · blocked</h2>
          <b>
            Sealed · {saved.start} → {saved.end}
          </b>
        </div>
        <p>
          Saved single-run decision · {saved.approval}. Public deployment ·{" "}
          {saved.publication ? "authorized" : "not authorized"}. Readiness
          snapshot dated {saved.checked}. No sealed prices were read.
        </p>
        <h3>Before execution</h3>
        <Stages
          steps={[
            [
              "Owner decision",
              saved.approval + " · " + saved.policy,
              saved.approval === "APPROVED",
            ],
            [
              "Calendar",
              saved.windowComplete
                ? "Period ended"
                : "Window incomplete at last check · ends " + saved.end,
              saved.windowComplete,
            ],
            [
              "Input review",
              saved.missing.length +
                " files missing at last check · coverage and rights require review",
              false,
            ],
            [
              "Exposure",
              saved.exposureRecords +
                " records require review before any unseen claim",
              false,
            ],
            ["Final run", "Locked · no execution from this page", false],
          ]}
        />
        <details className="chartdetails">
          <summary>Execution checklist and missing inputs</summary>
          <ol>
            {!saved.windowComplete && (
              <li>
                At the last check the period through {saved.end} had not ended.
                Wait for the complete window before evaluation.
              </li>
            )}
            <li>
              {saved.missing.length
                ? "Missing in data/final_sealed/ at the last check: " +
                  saved.missing.join(", ")
                : "Files present at last check. Coverage and quality remain unverified."}{" "}
              Verify complete dates, warm-up, corporate actions and permissions.
            </li>
            <li>
              Capital, stock cap and expiry match the approved comparison.
              Verify the input hashes and reviewed session calendar against the
              execution lock.
            </li>
            <li>
              Review {saved.exposureRecords} exposure records and document prior
              access before making any claim of an unseen evaluation.
            </li>
            <li>
              The offline runner was rehearsed on development data. A durable
              attempt record blocks retries after a claim, including failures.
              No execution is available from this page.
            </li>
          </ol>
        </details>
        <details>
          <summary>Verified manifest · {saved.policy}</summary>
          <p className="mono">{saved.checksum}</p>
          <p>Execution lock</p>
          <p className="mono">{saved.lock}</p>
        </details>
      </section>
      <section className="sheet">
        <h2>One shared portfolio policy</h2>
        <Table
          headers={["Workspace", "Initial cash", "Stock cap", "Max sessions"]}
          rows={saved.configurations.map((c) => [
            c.name,
            cash(c.cash),
            pct(c.cap),
            c.hold,
          ])}
        />
        <p>
          The approved record reports {saved.recordedNet}% on development. The
          current dashboard reports {pct(run.e1_total_return)}. The current
          calculation excludes the unmatched index date and includes closing
          fees. The archived validation used different capital and remains
          separate.
        </p>
      </section>
    </>
  );
}

type Props = {
  tab: NavTab;
  frame: number;
  setFrame: (i: number) => void;
  trade: number;
  select: (i: number) => void;
  navigate: (t: NavTab) => void;
};
export function HistoricalTools({
  tab,
  frame,
  setFrame,
  trade,
  select,
  navigate,
}: Props) {
  const [target, setTarget] = useState(10);
  const [limit, setLimit] = useState(0.7);
  const [filter, setFilter] = useState("All");
  const [range, setRange] = useState(63);
  const mark = curve[frame];
  const start = curve[Math.max(0, frame - range)];
  const holding = (s: string) =>
    mark.positions.find((p) => p.symbol === s)?.value ?? 0;
  const selected = trades[trade];
  const blocks =
    tab === "risk"
      ? signals.frames
          .slice(0, frame + 1)
          .flatMap((r, i) =>
            r.flatMap((row, j) => {
              const symbol = run.symbols[j],
                status = reason(i, symbol, row[1]);
              return (filter === "All" || filter === symbol) &&
                ["Already held", "Exited today"].includes(status)
                ? [{ symbol, status, score: row[1], i }]
                : [];
            }),
          )
          .reverse()
      : [];
  const exits = trades
    .map((t, i) => ({ t, i }))
    .filter(
      ({ t }) =>
        t.exit.execution_date <= mark.session_date &&
        (filter === "All" || t.entry.symbol === filter),
    )
    .reverse();
  if (advanced.run !== run.id || signals.run !== run.id)
    return (
      <p role="alert">
        Study versions differ. Rebuild the development evidence.
      </p>
    );
  if (tab === "release")
    return (
      <div className="board">
        <Release />
      </div>
    );
  if (tab === "validation")
    return (
      <div className="board">
        <Validation />
      </div>
    );
  if (tab === "research")
    return (
      <div className="board">
        <Studies />
      </div>
    );
  if (tab === "ablation")
    return (
      <div className="board">
        <Ablation />
      </div>
    );
  if (tab === "challenge")
    return (
      <div className="board">
        <section className="sheet">
          <h2>Challenge an entry</h2>
          <Threshold score={selected.score} limit={limit} />
          <p>
            <select
              aria-label="Historical decision"
              value={trade}
              onChange={(e) => select(+e.target.value)}
            >
              {trades.map((t, i) => (
                <option key={i} value={i}>
                  {t.entry.signal_date} · {t.entry.symbol}
                </option>
              ))}
            </select>
          </p>
          <p>
            Recorded score {selected.score.toFixed(2)} · original threshold{" "}
            {selected.threshold.toFixed(2)} · bought {selected.entry.quantity}{" "}
            shares. {selected.entry.reason}
          </p>
          <label>
            Minimum score {limit.toFixed(2)}
            <input
              className="scrub"
              type="range"
              min=".4"
              max="1"
              step=".01"
              value={limit}
              onChange={(e) => setLimit(+e.target.value)}
            />
          </label>
          <p aria-live="polite">
            {selected.score >= limit ? "Signal qualifies" : "Signal blocked"} at
            this threshold. Only the signal is rechecked. The table below shows
            complete portfolio reruns.
          </p>
          <button onClick={() => navigate("decisions")}>
            Original receipt <GoArrow className="go-arrow" size={15} />
          </button>
        </section>
        <Sensitivity />
      </div>
    );
  return (
    <div className="board">
      <section className="sheet">
        <div className="bar">
          <h2>As of {mark.session_date}</h2>
          <select
            value={frame}
            aria-label="Jump to trading date"
            onChange={(e) => setFrame(Number(e.target.value))}
          >
            {curve.map((p, i) => (
              <option key={p.session_date} value={i}>
                {p.session_date}
              </option>
            ))}
          </select>
          <button onClick={() => navigate("history")}>
            Replay this session <GoArrow className="go-arrow" size={15} />
          </button>
        </div>
        <input
          className="scrub"
          aria-label="Historical session"
          aria-valuetext={mark.session_date}
          type="range"
          min="0"
          max={curve.length - 1}
          value={frame}
          onChange={(e) => setFrame(+e.target.value)}
        />
        <div className="bar">
          <span>Equity {cash(mark.strategy_equity_inr)}</span>
          <span>Invested {cash(mark.holdings)}</span>
          <span>Cash {cash(mark.cash)}</span>
        </div>
      </section>
      {(tab === "scanner" || tab === "lab") && (
        <SignalGrid frame={frame} history={tab === "lab"} />
      )}
      {tab === "networth" && (
        <>
          <section className="sheet">
            <div className="bar">
              <h2>Change in net worth</h2>
              <select
                aria-label="Lookback"
                value={range}
                onChange={(e) => setRange(+e.target.value)}
              >
                {[21, 63, 252, curve.length].map((n) => (
                  <option key={n} value={n}>
                    {n === curve.length ? "All history" : n + " sessions"}
                  </option>
                ))}
              </select>
            </div>
            <p>
              Since {start.session_date} ·{" "}
              {cash(mark.strategy_equity_inr - start.strategy_equity_inr)} (
              {pct(mark.strategy_equity_inr / start.strategy_equity_inr - 1)})
            </p>
            <h3>Since inception</h3>
            <div className="stock-strip">
              {[
                [
                  "Realized net",
                  exits.reduce(
                    (sum, { t }) =>
                      sum +
                      t.entry.net_cash_flow_inr +
                      t.exit.net_cash_flow_inr,
                    0,
                  ),
                ],
                [
                  "Open P&L",
                  mark.holdings +
                    trades
                      .filter(
                        (t) =>
                          t.entry.execution_date <= mark.session_date &&
                          t.exit.execution_date > mark.session_date,
                      )
                      .reduce((sum, t) => sum + t.entry.net_cash_flow_inr, 0),
                ],
              ].map(([label, value]) => (
                <div key={label}>
                  {label}
                  <strong>{cash(Number(value))}</strong>
                </div>
              ))}
            </div>
            <p>
              Cash and marked positions make up the entire simulated account. No
              separate dividend or interest ledger is available.
            </p>
          </section>
          <Curve key={range} end={frame} start={Math.max(0, frame - range)} />
        </>
      )}
      {(tab === "allocation" || tab === "networth") && (
        <section className="sheet">
          <h2>Portfolio composition</h2>
          <ExposureHistory rows={curve.slice(0, frame + 1)} jump={setFrame} />
          <Mix
            title="Allocation at close"
            items={[
              ...run.symbols.map((s): [string, number] => [s, holding(s)]),
              ["Cash", mark.cash],
            ]}
          />
          <p>
            Stock limit {pct(config.cap)} at sizing. Portfolio weights can drift
            after entry. Positions close on the last session.
          </p>
          <div className="bar">
            <button onClick={() => setFrame(curve.length - 2)}>
              Before liquidation
            </button>
            {tab === "allocation" && (
              <button
                onClick={() =>
                  setFrame(
                    curve.findIndex(
                      (p) => p.session_date === advanced.allocationDay,
                    ),
                  )
                }
              >
                Compare allocation methods <GoArrow className="go-arrow" size={15} />
              </button>
            )}
          </div>
        </section>
      )}
      {tab === "allocation" && (
        <section className="sheet">
          <div className="bar">
            <h2>Compare with an equal-weight target</h2>
            <b>{target}% per stock</b>
          </div>
          <input
            type="range"
            className="scrub"
            aria-label="Target percent per stock"
            min={0}
            max={Math.min(config.cap * 100, 100 / run.symbols.length)}
            value={target}
            onChange={(e) => setTarget(Number(e.target.value))}
          />
          <Compare
            title="Rebalancing"
            labels={[...run.symbols, "Cash"]}
            metrics={[
              {
                label: "Gap",
                unit: "money",
                values: [...run.symbols, "Cash"].map(
                  (s) =>
                    (s === "Cash"
                      ? 1 - (target * run.symbols.length) / 100
                      : target / 100) *
                      mark.strategy_equity_inr -
                    (s === "Cash" ? mark.cash : holding(s)),
                ),
              },
              {
                label: "Actual",
                values: [
                  ...run.symbols.map(
                    (s) => holding(s) / mark.strategy_equity_inr,
                  ),
                  mark.cash / mark.strategy_equity_inr,
                ],
              },
            ]}
          />
          <p>
            Illustrative weights only. Unallocated capital remains in cash.
            Differences use the selected close before fees and whole-share
            rounding.
          </p>
          <Table
            headers={["Asset", "Actual", "Target", "Target less actual"]}
            rows={[...run.symbols, "Cash"].map((s) => {
              const actual = s === "Cash" ? mark.cash : holding(s);
              const weight =
                s === "Cash"
                  ? 1 - (run.symbols.length * target) / 100
                  : target / 100;
              return [
                s,
                pct(actual / mark.strategy_equity_inr),
                pct(weight),
                cash(weight * mark.strategy_equity_inr - actual),
              ];
            })}
          />
        </section>
      )}
      {tab === "allocation" &&
        frame >=
          curve.findIndex((p) => p.session_date === advanced.allocationDay) && (
          <section className="sheet">
            <h2>Allocation methods · {advanced.allocationDay}</h2>
            <Compare
              title="Proposed portfolios"
              labels={advanced.methods.map((m) => nice(m.method))}
              metrics={[
                {
                  label: "Cash",
                  unit: "percent",
                  values: advanced.methods.map((m) => m.cash_weight_achieved),
                },
                {
                  label: "Turnover fees",
                  unit: "money",
                  values: advanced.methods.map((m) => m.turnover_cost_inr),
                },
              ]}
            />
            <p>
              Independent scenario at this fixed close. Uses the previous 60
              daily returns, a ten-session mean projection and static sector
              groupings. These proposed weights did not change the historical
              ledger.
            </p>
            <Table
              headers={["Method", "Cash", "Turnover fees", "Rounded limits"]}
              rows={advanced.methods.map((m) => [
                nice(m.method),
                pct(m.cash_weight_achieved),
                cash(m.turnover_cost_inr),
                m.constraints_verified_after_rounding ? "Pass" : "Review",
              ])}
            />
          </section>
        )}
      {tab === "risk" && (
        <section className="sheet">
          <h2>Drawdown and exits</h2>
          <Compare
            title="Risk limits"
            labels={[
              "Current loss from peak",
              "Largest decline so far",
              "Trading halt",
            ]}
            metrics={[
              {
                label: "Drawdown",
                values: [
                  mark.strategy_drawdown,
                  Math.max(
                    ...curve
                      .slice(0, frame + 1)
                      .map((p) => p.strategy_drawdown),
                  ),
                  run.risk_limit,
                ],
              },
            ]}
          />
          <Mix
            title="Exit reasons"
            items={Array.from(
              new Set(exits.map(({ t }) => t.exit.exit_type)),
            ).map((type) => [
              nice(type),
              exits.filter(({ t }) => t.exit.exit_type === type).length,
            ])}
          />
          <p>
            Peak equity {cash(mark.peak_equity_inr)} · drawdown{" "}
            {pct(mark.strategy_drawdown)} · halt threshold {pct(run.risk_limit)}
          </p>
          <meter
            aria-label="Drawdown against halt"
            max={run.risk_limit}
            value={mark.strategy_drawdown}
          />
          <p>
            {exits.length} sales through this close ·{" "}
            {exits.filter(({ t }) => t.exit.exit_type.includes("STOP")).length}{" "}
            stop exits. Original per-trade risk budget 0.5%, protective stop
            5%.{" "}
          </p>
          <h3>Skipped entries · {blocks.length}</h3>
          <p>
            Reconstructed from close scores, positions and same-day exits. The
            simulator prevents duplicate entries and re-entry on an exit day.
            Showing the five most recent matches. No sector veto is inferred.
          </p>
          <Table
            headers={["Session", "Symbol", "Score", "Reason"]}
            rows={blocks.slice(0, 5).map((b) => [
              <button
                onClick={() => {
                  setFrame(b.i);
                  navigate("history");
                }}
              >
                {curve[b.i].session_date} <GoArrow className="go-arrow" size={15} />
              </button>,
              b.symbol,
              b.score.toFixed(2),
              b.status,
            ])}
          />
        </section>
      )}
      {(tab === "timeline" || tab === "risk") && (
        <section className="sheet">
          <div className="bar">
            <h2>Realized trades</h2>
            <select
              value={filter}
              aria-label="Filter symbol"
              onChange={(e) => setFilter(e.target.value)}
            >
              {["All", ...run.symbols].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </div>
          <Trades
            entries={exits}
            open={(i) => {
              select(i);
              navigate("decisions");
            }}
          />
          <Table
            headers={["Receipt", "Entry", "Exit", "Reason", "Net P&L"]}
            rows={exits.map(({ t, i }) => [
              <button
                onClick={() => {
                  select(i);
                  navigate("decisions");
                }}
              >
                {t.entry.symbol} <GoArrow className="go-arrow" size={15} />
              </button>,
              t.entry.execution_date,
              t.exit.execution_date,
              nice(t.exit.exit_type),
              cash(t.entry.net_cash_flow_inr + t.exit.net_cash_flow_inr),
            ])}
          />
          {!exits.length && <p>No completed trades for this selection.</p>}
        </section>
      )}
    </div>
  );
}
