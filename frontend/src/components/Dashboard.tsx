import { GoArrow, Play, Pause, ChevronLeft, ChevronRight } from "./Icons";
import { OptionBar } from "./OptionBar";
import { Arc, Picker } from "./Folio";
import { TradePath } from "./Workspace";
import { Compare, Threshold } from "./Insights";
import { Balance, AllocationRing, Flow } from "./Visuals";
import { useState, useEffect } from "react";
import snapshot from "../development.json";
import type { NavTab } from "./FloatingNav";

export const run = snapshot;
const series = run.equity_curve;
const last = series.length - 1;
const money = (n: number) =>
  "₹" + n.toLocaleString("en-IN", { maximumFractionDigits: 2 });
const pct = (n: number) => (n * 100).toFixed(2) + "%";
const pnl = (t: (typeof run.trades)[number]) =>
  t.entry.net_cash_flow_inr + t.exit.net_cash_flow_inr;
const date = (s: string) =>
  new Date(s + "T00:00:00").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
const months = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
];

export function Curve({
  end: stop = last,
  start = 0,
}: {
  end?: number;
  start?: number;
}) {
  const [compact, setCompact] = useState(window.innerWidth < 600);
  useEffect(() => {
    const resize = () => setCompact(window.innerWidth < 600);
    window.addEventListener("resize", resize);
    return () => window.removeEventListener("resize", resize);
  }, []);
  const width = compact ? 410 : 790;
  const [dd, setDD] = useState(false);
  const [cursor, setCursor] = useState<number>();
  const points = series.slice(start, stop + 1);
  const end = points.length - 1;
  const lines = [
    points.map((p) =>
      dd
        ? -p.strategy_drawdown
        : p.strategy_equity_inr / points[0].strategy_equity_inr - 1,
    ),
    points.map((p) =>
      dd
        ? -p.benchmark_drawdown
        : p.benchmark_equity_inr / points[0].benchmark_equity_inr - 1,
    ),
  ];
  const i = Math.min(end, cursor ?? end);
  const lo = Math.floor(Math.min(0, ...lines.flat()) * 10) / 10;
  const hi = Math.max(
    lo + 0.1,
    Math.ceil(Math.max(0, ...lines.flat()) * 10) / 10,
  );
  const x = (j: number) => 56 + ((width - 70) * j) / Math.max(1, end);
  const y = (v: number) => 14 + (196 * (hi - v)) / (hi - lo);
  return (
    <section className="sheet">
      <div className="bar">
        <h2>{dd ? "Drawdown" : "Cumulative return"}</h2>
        <OptionBar>
          {["Return", "Drawdown"].map((s, k) => (
            <button
              key={s}
              aria-pressed={dd === !!k}
              onClick={() => setDD(!!k)}
            >
              {s}
            </button>
          ))}
        </OptionBar>
      </div>
      {start > 0 && dd && (
        <p>
          Drawdown uses the running peak since inception, including peaks before
          this range.
        </p>
      )}
      <div className="legend">
        <b>● Stratium {pct(lines[0][i])}</b>
        <b>● NIFTY 50 {pct(lines[1][i])}</b>
        <span>{date(points[i].session_date)}</span>
      </div>
      <svg
        className="plot"
        viewBox={"0 0 " + width + " 240"}
        role="img"
        aria-label={
          dd
            ? "Loss from each previous peak"
            : "Growth from equal starting capital"
        }
        onPointerMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          setCursor(
            Math.max(
              0,
              Math.min(
                end,
                Math.round(
                  ((((e.clientX - r.left) * width) / r.width - 56) * end) /
                    (width - 70),
                ),
              ),
            ),
          );
        }}
        onPointerLeave={() => setCursor(undefined)}
      >
        {[0, 1, 2, 3, 4].map((k) => (
          <g key={k}>
            <path
              d={"M56 " + (14 + 49 * k) + "h" + (width - 70)}
              stroke="#e9e7df"
            />
            <text x="0" y={19 + 49 * k}>
              {((hi - ((hi - lo) * k) / 4) * 100).toFixed(1)}%
            </text>
          </g>
        ))}
        <defs>
          <linearGradient id="returns-shade" x2="0" y2="1">
            <stop stopColor="#7996b5" stopOpacity=".28" />
            <stop offset="1" stopColor="#7996b5" stopOpacity=".01" />
          </linearGradient>
        </defs>
        <polygon
          points={[
            [x(0), 210],
            ...lines[0].map((v, j) => [x(j), y(v)]),
            [x(end), 210],
          ]
            .map((pair) => pair.join(","))
            .join(" ")}
          fill="url(#returns-shade)"
        />
        {lines.map((line, k) => (
          <polyline
            key={k}
            fill="none"
            points={line.map((v, j) => x(j) + "," + y(v)).join(" ")}
            stroke={k ? "#b59a50" : "#527299"}
            strokeWidth="2.3"
            strokeLinejoin="round"
          />
        ))}
        <path
          d={"M" + x(i) + " 10v205"}
          stroke="#87857e"
          strokeDasharray="3 4"
        />
        {lines.map((l, k) => (
          <circle
            key={k}
            cx={x(i)}
            cy={y(l[i])}
            r="4"
            fill={k ? "#b59a50" : "#527299"}
          />
        ))}
        {[0, 0.5, 1].map((k) => (
          <text
            key={k}
            textAnchor={k === 0 ? "start" : k === 1 ? "end" : "middle"}
            x={56 + k * (width - 70)}
            y="236"
          >
            {date(points[Math.round(end * k)].session_date)}
          </text>
        ))}
      </svg>
      <input
        className="scrub"
        aria-label="Inspect chart session"
        type="range"
        min="0"
        max={end}
        value={i}
        aria-valuetext={date(points[i].session_date)}
        onChange={(e) => setCursor(+e.target.value)}
      />
    </section>
  );
}

export function Months() {
  const [key, setKey] = useState<"strategy_return" | "excess_return">(
    "strategy_return",
  );
  const max = Math.max(...run.monthly_rows.map((r) => Math.abs(r[key])), 0.001);
  return (
    <section className="sheet">
      <div className="bar">
        <h2>Monthly returns</h2>
        <select
          aria-label="Monthly measure"
          value={key}
          onChange={(e) => setKey(e.target.value as typeof key)}
        >
          <option value="strategy_return">Strategy</option>
          <option value="excess_return">Excess vs NIFTY</option>
        </select>
      </div>
      {run.annual_rows.map((a) => (
        <div key={a.year}>
          <h3>{a.year}</h3>
          <div className="heat">
            {run.monthly_rows
              .filter((r) => r.year_month.startsWith(String(a.year)))
              .map((r) => {
                const v = r[key],
                  power = Math.abs(v) / max;
                return (
                  <div
                    key={r.year_month}
                    style={{
                      backgroundColor:
                        "rgba(" +
                        (v < 0 ? "190,88,63" : "44,139,105") +
                        "," +
                        (0.05 + power * 0.3) +
                        ")",
                    }}
                  >
                    {months[+r.year_month.slice(5) - 1]}
                    <br />
                    <b>{pct(v)}</b>
                    <i
                      style={{
                        width: power * 100 + "%",
                        background: v < 0 ? "#a45146" : "#276b5a",
                      }}
                    />
                  </div>
                );
              })}
          </div>
        </div>
      ))}
    </section>
  );
}

interface Props {
  view: "overview" | "history" | "decisions";
  trade: number;
  frame: number;
  setFrame: (n: number) => void;
  select: (i: number) => void;
  navigate: (tab: NavTab) => void;
}
export function Dashboard({
  view,
  trade,
  frame,
  setFrame,
  select,
  navigate,
}: Props) {
  const [playing, play] = useState(false);
  const [speed, setSpeed] = useState(1);
  const replay = view === "history";
  const end = replay ? frame : last;
  const mark = series[end];
  const day = mark.session_date;
  const [cutoff, setCutoff] = useState(0.6);
  const t = run.trades[trade],
    a = t.entry,
    b = t.exit;
  useEffect(() => {
    if (!replay || frame === last) {
      play(false);
      return;
    }
    if (!playing) return;
    const timer = setTimeout(() => setFrame(frame + 1), 500 / speed);
    return () => clearTimeout(timer);
  }, [playing, frame, speed, replay, setFrame]);
  const closed = run.trades
    .map((t, i) => ({ t, i }))
    .filter(({ t }) => t.exit.execution_date <= day)
    .reverse();
  const open = mark.positions;
  const jump = (d: string) => {
    setFrame(series.findIndex((p) => p.session_date === d));
    navigate("history");
  };
  if (view === "decisions")
    return (
      <div className="board decision-layout">
        <section className="sheet">
          <div className="bar">
            <h2>
              {a.symbol} · {date(a.signal_date)}
            </h2>
            <select
              aria-label="Completed trade"
              value={trade}
              onChange={(e) => select(+e.target.value)}
            >
              {closed.map(({ t, i }) => (
                <option key={i} value={i}>
                  {t.entry.signal_date} · {t.entry.symbol} · {money(pnl(t))}
                </option>
              ))}
            </select>
          </div>
          <TradePath key={trade} trade={t} />
          <p>
            Buy score <b>{t.score.toFixed(2)}</b> cleared the{" "}
            {t.threshold.toFixed(2)} threshold. {a.reason}
          </p>
        </section>
        <section className="sheet votes-card">
          <Compare
            title="Decision drivers"
            labels={t.factors.map((f) => f.label)}
            metrics={[
              {
                label: "Weighted",
                unit: "score",
                values: t.factors.map((f) => f.contribution),
              },
              {
                label: "Votes",
                unit: "score",
                values: t.factors.map((f) => f.score),
              },
            ]}
          />
          <details className="chartdetails">
            <summary>Evidence for all five votes</summary>
            {t.factors.map((f) => (
              <p key={f.label}>
                <b>{f.label}</b> · {f.evidence} · {f.score} × {f.weight} ={" "}
                {f.contribution}
              </p>
            ))}
          </details>
        </section>
        <section className="sheet">
          <div className="bar">
            <h2>Would this signal still qualify?</h2>
            <OptionBar>
              {[0.6, 0.7, 0.8].map((n) => (
                <button
                  key={n}
                  aria-pressed={cutoff === n}
                  onClick={() => setCutoff(n)}
                >
                  {n.toFixed(2)}
                </button>
              ))}
            </OptionBar>
          </div>
          <Threshold score={t.score} limit={cutoff} />
          <p aria-live="polite">
            {t.score >= cutoff ? "Passes" : "Blocked"} at {cutoff.toFixed(2)}{" "}
            with a score of {t.score.toFixed(2)}. This check changes only the
            entry rule. The original trade stays intact.
          </p>
          <button onClick={() => navigate("study")}>
            Compare full portfolio reruns <GoArrow className="go-arrow" size={15} />
          </button>
        </section>
        <section className="sheet">
          <div className="bar">
            <h2>Trade receipt</h2>
            <strong className={pnl(t) >= 0 ? "gain" : "decline"}>
              {money(pnl(t))}
            </strong>
          </div>
          <Compare
            title="Cash impact"
            labels={["Gross profit", "Trading fees", "Net result"]}
            metrics={[
              {
                label: "INR",
                unit: "money",
                values: [
                  (b.price_inr - a.price_inr) * a.quantity,
                  -(a.cost_inr + b.cost_inr),
                  pnl(t),
                ],
              },
            ]}
          />
          <p>
            Bought {a.quantity} shares on {date(a.execution_date)} at{" "}
            {money(a.price_inr)}. Sold on {date(b.execution_date)} at{" "}
            {money(b.price_inr)}. {b.reason}
          </p>
          <p>
            Gross {money((b.price_inr - a.price_inr) * a.quantity)} · Costs{" "}
            {money(a.cost_inr + b.cost_inr)} ·{" "}
            <strong>Net {money(pnl(t))}</strong>
          </p>
          <div className="bar">
            <button onClick={() => jump(a.execution_date)}>
              Replay entry <GoArrow className="go-arrow" size={15} />
            </button>
            {
              <button onClick={() => navigate("challenge")}>
                Challenge this decision <GoArrow className="go-arrow" size={15} />
              </button>
            }
          </div>
        </section>
      </div>
    );
  return (
    <div className={replay ? "board replay-layout" : "board"}>
      {replay && (
        <section className="sheet">
          <div className="bar">
            <Picker
              end={frame}
              set={(i) => {
                play(false);
                setFrame(i);
              }}
            />
            <div className="switch">
              <button
                disabled={!frame}
                onClick={() => {
                  play(false);
                  setFrame(frame - 1);
                }}
              >
                <ChevronLeft size={14} /> Previous
              </button>
              <button
                onClick={() => {
                  if (frame === last) setFrame(0);
                  play(!playing);
                }}
              >
                {playing ? <Pause size={14} /> : <Play size={14} />}
                {playing
                  ? "Pause"
                  : frame === last
                    ? "Play from start"
                    : "Play"}
              </button>
              <button
                disabled={frame === last}
                onClick={() => setFrame(frame + 1)}
              >
                Next <ChevronRight size={14} />
              </button>
              <select
                value={speed}
                aria-label="Playback speed"
                onChange={(e) => setSpeed(+e.target.value)}
              >
                {[1, 2, 4, 8].map((n) => (
                  <option key={n} value={n}>
                    {n}×
                  </option>
                ))}
              </select>
            </div>
          </div>
          <input
            className="scrub"
            aria-label="Replay session"
            type="range"
            max={last}
            value={frame}
            min="0"
            onChange={(e) => {
              play(false);
              setFrame(+e.target.value);
            }}
          />
          <p>
            Session {frame + 1} of {series.length} ·{" "}
            {open.map((t) => t.symbol + " × " + t.quantity).join(" / ") ||
              "No open positions"}
          </p>
        </section>
      )}
      {!replay && (
        <>
          <div className="wealthgrid">
            <Balance />
            <AllocationRing />
          </div>
          <Flow />
        </>
      )}
      <section className="numbers">
        {[
          [
            "Portfolio value",
            money(mark.strategy_equity_inr),
            "Started at " + money(run.starting_cash_inr),
          ],
          [
            "Net return",
            pct(mark.strategy_equity_inr / run.starting_cash_inr - 1),
            "NIFTY 50  " +
              pct(mark.benchmark_equity_inr / run.starting_cash_inr - 1),
          ],
          [
            "Available cash",
            money(mark.cash),
            "Invested " + money(mark.holdings),
          ],
          [
            "Peak drawdown",
            pct(
              Math.max(
                ...series.slice(0, end + 1).map((p) => p.strategy_drawdown),
              ),
            ),
            "Current " + pct(mark.strategy_drawdown),
          ],
        ].map(([k, v, h]) => (
          <div key={k}>
            <span>{k}</span>
            <strong>{v}</strong>
            <small>{h}</small>
          </div>
        ))}
      </section>
      <div className="split">
        <Curve key={view} end={end} />
        <section className="sheet">
          {replay ? (
            <>
              <h2>Positions</h2>
              <p>Portfolio weights · as of {date(day)}</p>
              <Arc
                key={day}
                title="Allocation"
                parts={[
                  ...open.map((p): [string, number] => [p.symbol, p.value]),
                  ["Cash", mark.cash],
                ]}
              />
              <div className="bar">
                <span>Invested</span>
                <b>{pct(mark.holdings / mark.strategy_equity_inr)}</b>
              </div>
              {open.map((p) => (
                <div key={p.symbol} className="position-line">
                  <b>
                    {p.symbol} × {p.quantity}
                  </b>
                  <span>{money(p.value)}</span>
                </div>
              ))}
              {!open.length && frame === last && (
                <button
                  onClick={() => {
                    play(false);
                    setFrame(last - 1);
                  }}
                >
                  Before liquidation <GoArrow className="go-arrow" size={15} />
                </button>
              )}
            </>
          ) : (
            <>
              <h2>Trade outcomes</h2>
              <div
                className="ring"
                style={{
                  background:
                    "conic-gradient(#7caa86 " +
                    run.win_rate * 100 +
                    "%,#d48678 0)",
                }}
              >
                <strong>
                  {pct(run.win_rate)}
                  <small>Win rate</small>
                </strong>
              </div>
              <p>
                {run.trades.filter((t) => pnl(t) > 0).length} wins ·{" "}
                {run.trades.filter((t) => pnl(t) < 0).length} losses
              </p>
              <button onClick={() => navigate("performance")}>
                View performance <GoArrow className="go-arrow" size={15} />
              </button>
            </>
          )}
        </section>
      </div>
      {!replay && (
        <section className="sheet">
          <div className="bar">
            <h2>Holdings · {date(day)}</h2>
            <span>
              {pct(mark.strategy_drawdown)} drawdown / {pct(run.risk_limit)}{" "}
              halt
            </span>
          </div>
          {open.map((pos) => (
            <div key={pos.symbol} className="factor">
              <b>{pos.symbol}</b>
              <span>
                {pos.quantity} shares · {money(pos.value)}
              </span>
              <b>{pct(pos.value / mark.strategy_equity_inr)}</b>
            </div>
          ))}
          {!open.length && (
            <p>
              {end === last
                ? "All positions closed at the end of the simulation."
                : "No shares held at this close."}
            </p>
          )}
          {!replay && (
            <button
              onClick={() => {
                setFrame(last - 1);
                navigate("history");
              }}
            >
              See holdings before liquidation <GoArrow className="go-arrow" size={15} />
            </button>
          )}
        </section>
      )}
      <section className="sheet">
        <div className="bar">
          <h2>Completed trades · {closed.length}</h2>
          {!replay && (
            <button onClick={() => navigate("decisions")}>
              All decisions <GoArrow className="go-arrow" size={15} />
            </button>
          )}
        </div>
        {closed.slice(0, 5).map(({ t, i }) => (
          <button className="trade" key={i} onClick={() => select(i)}>
            <b>{t.entry.symbol}</b>
            <span>{date(t.exit.execution_date)}</span>
            <span>{t.entry.quantity} shares</span>
            <strong
              style={{ color: pnl(t) < 0 ? "var(--coral)" : "var(--sage)" }}
            >
              {money(pnl(t))} →
            </strong>
          </button>
        ))}
        {!closed.length && <p>No exits yet.</p>}
      </section>
      {!replay && (
        <p className="note">
          Fixed five-stock universe · {run.aligned_sessions} shared sessions ·{" "}
          {run.halted ? "Risk halt triggered" : "No drawdown halt"} · Cash
          reconciled. Excluded {run.omitted.join(", ")} because NIFTY had no
          cached close. Terminal sales include costs. Fixed membership can
          introduce survivorship bias.
        </p>
      )}
    </div>
  );
}

export function Study({ navigate }: { navigate: Props["navigate"] }) {
  const [strict, setStrict] = useState(true);
  const scenario = strict ? run.strict : run;
  const diff = (scenario.e1_total_return - run.e1_total_return) * 100;
  return (
    <div className="board">
      <section className="sheet">
        <div className="bar">
          <h2>What changes with a higher buy threshold?</h2>
          <OptionBar>
            {[false, true].map((value) => (
              <button
                key={String(value)}
                aria-pressed={strict === value}
                onClick={() => setStrict(value)}
              >
                {value ? "Strict · 0.70" : "Baseline · 0.60"}
              </button>
            ))}
          </OptionBar>
        </div>
        <p>
          Each simulation starts with {money(run.starting_cash_inr)} and uses
          the same five stocks, costs and {run.aligned_sessions} dates. Only the
          minimum score to buy changes.
        </p>
        <Compare
          title="Strategy comparison"
          labels={["Baseline", "Strict"]}
          metrics={[
            {
              label: "Return",
              values: [run.e1_total_return, run.strict.e1_total_return],
            },
            {
              label: "Drawdown",
              values: [
                run.drawdown_episode.max_drawdown,
                run.strict.drawdown_episode.max_drawdown,
              ],
            },
            {
              label: "Costs",
              unit: "money",
              values: [run.total_costs_inr, run.strict.total_costs_inr],
            },
          ]}
        />
        <div className="numbers" aria-live="polite">
          <div>
            Net return<strong>{pct(scenario.e1_total_return)}</strong>
            <small>Baseline {pct(run.e1_total_return)}</small>
          </div>
          <div>
            Peak drawdown
            <strong>{pct(scenario.drawdown_episode.max_drawdown)}</strong>
            <small>Baseline {pct(run.drawdown_episode.max_drawdown)}</small>
          </div>
          <div>
            Sales<strong>{scenario.realized_sales}</strong>
            <small>Baseline {run.realized_sales}</small>
          </div>
          <div>
            Trading costs<strong>{money(scenario.total_costs_inr)}</strong>
            <small>Baseline {money(run.total_costs_inr)}</small>
          </div>
        </div>
        <p>
          {strict
            ? "Raising the threshold changed net return by " +
              diff.toFixed(2) +
              " percentage points. It reduced both drawdown and trading costs."
            : "This is the baseline used by the Command Centre."}{" "}
          Both runs use development data. Neither establishes future
          performance.
        </p>
        {
          <button onClick={() => navigate("research")}>
            Explore historical studies <GoArrow className="go-arrow" size={15} />
          </button>
        }
      </section>
      <section className="sheet">
        <h2>How decisions work</h2>
        <p>
          Direction, strength, participation, relative performance and market
          conditions each contribute 20% of the score. A qualifying signal still
          needs cash and risk approval. The simulator charges fees at entry and
          exit.
        </p>
        <button onClick={() => navigate("decisions")}>Inspect a trade <GoArrow className="go-arrow" size={15} /></button>
      </section>
    </div>
  );
}
