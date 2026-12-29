import { OptionBar } from "./OptionBar";
import { useState, type ReactNode } from "react";
import {
  ChartNoAxesCombined,
  ChartPie,
  Wallet,
  Workflow,
  Eye,
  EyeOff,
  CalendarDays,
  ChevronDown,
  ChevronRight,
  SlidersHorizontal,
  ChartColumn,
  Landmark,
} from "./Icons";
import run from "../development.json";
import signals from "../signals.json";
import type { NavTab } from "./FloatingNav";

const days = run.equity_curve,
  last = days.length - 1,
  stocks = run.symbols;
export const palette = [
  "#506e94",
  "#b69a49",
  "#907eb7",
  "#7e96cc",
  "#bc4874",
  "#c0b799",
];
const sector = (s: string) =>
  s.includes("BANK") ? "Banking" : s === "RELIANCE" ? "Energy" : "Technology";
const inr = (n: number) =>
  n.toLocaleString("en-IN", { style: "currency", currency: "INR" });
const pc = (v: number) => (100 * v).toFixed(2) + "%";
const sign = (n: number) => (n < 0 ? "negative" : "positive");
const sum = (ns: number[]) => ns.reduce((x, y) => x + y, 0);
const date = (s: string) =>
  new Date(s + "T00:00:00").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
const periods = ["1D", "1W", "1M", "3M", "6M", "YTD", "1Y", "2Y", "All"];
const tabs = ["Investments", "Net Worth", "Income"];
const routes: NavTab[] = ["overview", "worthflow", "income"];
const icons = [ChartNoAxesCombined, Wallet, Workflow];
type Go = (id: NavTab) => void;
export const folios = [...routes, "composition", "incomeflow"];
function Seg({
  options,
  index,
  on,
  children,
}: {
  options: string[];
  index: number;
  on: (n: number) => void;
  children?: ReactNode;
}) {
  return (
    <OptionBar className="fseg">
      {options.map((v, i) => (
        <button key={v} aria-pressed={index === i} onClick={() => on(i)}>
          {v}
        </button>
      ))}
      {children}
    </OptionBar>
  );
}
function Bar({ values }: { values: number[] }) {
  return (
    <div className="fstack">
      {values.map((v, i) =>
        v > 0 ? (
          <i key={i} style={{ flex: v, background: palette[i % 6] }} />
        ) : null,
      )}
    </div>
  );
}
function rangeStart(end: number, period: number) {
  const d = new Date(days[end].session_date);
  if (period === 8) return 0;
  if (period === 0) return Math.max(end - 1, 0);
  if (period === 1) d.setUTCDate(d.getUTCDate() - 7);
  else if (period === 5) d.setUTCMonth(0, 1);
  else {
    const day = d.getUTCDate();
    d.setUTCMonth(d.getUTCMonth() - [0, 0, 1, 3, 6, 0, 12, 24][period], 1);
    d.setUTCDate(
      Math.min(
        day,
        new Date(
          Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0),
        ).getUTCDate(),
      ),
    );
  }
  return days.findIndex((p) => p.session_date >= d.toISOString().slice(0, 10));
}
export function Picker({
  end,
  set,
}: {
  end: number;
  set: (i: number) => void;
}) {
  return (
    <label className="fdate">
      <CalendarDays />
      <span>{date(days[end].session_date)}</span>
      <select
        aria-label="Portfolio close"
        value={end}
        onChange={(e) => set(+e.target.value)}
      >
        {days.map((d, i) => (
          <option key={i} value={i}>
            {d.session_date}
          </option>
        ))}
      </select>
    </label>
  );
}
function Investments({ go }: { go: Go }) {
  const [end, set] = useState(last),
    [period, pick] = useState(8),
    [hover, focus] = useState<number>(),
    [hide, mask] = useState(false),
    [bench, compare] = useState(false);
  const start = rangeStart(end, period),
    rows = days.slice(start, end + 1),
    i = Math.min(hover ?? rows.length - 1, rows.length - 1);
  const values = rows.map((p) =>
    bench ? p.benchmark_equity_inr : p.strategy_equity_inr,
  );
  const low = Math.min(...values),
    high = Math.max(...values),
    x = (j: number) => (j * 1200) / Math.max(1, values.length - 1),
    y = (n: number) => 22 + (210 * (high - n)) / (high - low || 1);
  const line = values
    .map((n, j) => (j ? "L" : "M") + x(j) + " " + y(n))
    .join("");
  const delta = values[i] - values[0],
    mark = days[end];
  const display = (v: number) => (hide ? "••••••" : inr(v));
  const closed = run.trades.filter(
    (t) => t.exit.execution_date <= mark.session_date,
  );
  const group = stocks
    .map((s) => {
      const trades = closed.filter((t) => t.entry.symbol === s);
      return {
        s,
        n: trades.length,
        net: sum(
          trades.map(
            (t) => t.exit.net_cash_flow_inr + t.entry.net_cash_flow_inr,
          ),
        ),
      };
    })
    .sort((a, b) => b.net - a.net);
  return (
    <>
      <div className="fbalance">
        <div>
          {display(values[i])}
          <button
            aria-label="Toggle balance visibility"
            onClick={() => mask(!hide)}
          >
            {hide ? <EyeOff /> : <Eye />}
          </button>
        </div>
        <span className={sign(delta)}>
          {hide ? "••••" : (delta > 0 ? "+" : "") + inr(delta)}　{" "}
          {pc(delta / values[0])}
        </span>
        {hover == null
          ? (bench ? "NIFTY 50" : "Portfolio") +
            " since " +
            date(rows[0].session_date)
          : date(rows[i].session_date)}
      </div>
      <svg
        className="fgraph"
        role="img"
        aria-label="Historical portfolio chart"
        viewBox="0 0 1200 270"
        preserveAspectRatio="none"
        onPointerMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          focus(
            Math.max(
              0,
              Math.min(
                values.length - 1,
                Math.round(
                  ((e.clientX - r.left) / r.width) * (values.length - 1),
                ),
              ),
            ),
          );
        }}
        onPointerLeave={() => focus(undefined)}
      >
        <defs>
          <linearGradient id="mist" x2="0" y2="1">
            <stop stopColor="#91b098" stopOpacity=".42" />
            <stop offset="1" stopColor="#a5c4a8" stopOpacity="0" />
          </linearGradient>
        </defs>
        <path d={line + " L1200 270H0Z"} fill="url(#mist)" />
        <path
          d={line}
          fill="none"
          stroke="#509861"
          vectorEffect="non-scaling-stroke"
          strokeWidth="1.25"
        />
        {hover != null && (
          <path
            d={"M" + x(i) + " 0V270"}
            stroke="#74957a"
            strokeDasharray="4 4"
          />
        )}
      </svg>
      <div className="fperiod">
        <Seg options={periods} index={period} on={pick} />
        <Picker end={end} set={set} />
        <button
          title="Switch between portfolio and benchmark"
          aria-label="Compare NIFTY 50"
          aria-pressed={bench}
          onClick={() => compare(!bench)}
        >
          <SlidersHorizontal />
        </button>
      </div>
      <div className="fcolumns">
        <div>
          <h3>
            Portfolio mix{" "}
            <button onClick={() => go("composition")}>
              Composition <ChevronRight />
            </button>
          </h3>
          {(
            [
              [
                "Portfolio",
                mark.strategy_equity_inr,
                "Initial capital " + display(run.starting_cash_inr),
              ],
              ["Invested", mark.holdings, mark.positions.length + " holdings"],
              ["Cash", mark.cash, "Available at close"],
              [
                "Trading costs",
                sum(
                  run.fills
                    .filter((f) => f.execution_date <= mark.session_date)
                    .map((f) => f.cost_inr),
                ),
                "Cumulative fees",
              ],
            ] as const
          ).map(([key, v, note]) => (
            <details className="faccount" key={key}>
              <summary>
                <span>
                  {key}
                  <small>{note}</small>
                </span>
                <span>
                  {display(v)}
                  <small className="positive">
                    {key === "Portfolio"
                      ? pc(v / run.starting_cash_inr - 1)
                      : pc(v / mark.strategy_equity_inr) + " of equity"}
                  </small>
                </span>
                <ChevronDown />
              </summary>
              <p>
                {key === "Invested"
                  ? mark.positions
                      .map((p) => p.symbol + " × " + p.quantity)
                      .join(" · ") || "No positions at this close"
                  : key === "Cash"
                    ? "Uninvested balance after fills and fees"
                    : key === "Portfolio"
                      ? "Cash plus positions marked at the close"
                      : "0.10% per side on executed orders"}
              </p>
            </details>
          ))}
        </div>
        <div>
          <h3>
            Realized by stock{" "}
            <button onClick={() => go("timeline")}>
              View all <ChevronRight />
            </button>
          </h3>
          <section>
            {group.map(({ s, n, net }) => (
              <div className="frow" key={s}>
                <i style={{ background: palette[stocks.indexOf(s)] }}>{s[0]}</i>
                <span>
                  {s}
                  <small>{n} closed trades</small>
                </span>
                <b className={sign(net)}>{display(net)}</b>
              </div>
            ))}
          </section>
        </div>
      </div>
    </>
  );
}
type Pair = [string, number];
export function Arc({ title, parts }: { title: string; parts: Pair[] }) {
  const [at, set] = useState(0),
    total = sum(parts.map((p) => p[1])),
    current = parts[at] ?? parts[0];
  let offset = 0;
  return (
    <section className="farc">
      <button
        onClick={() => set((at + 1) % parts.length)}
        aria-label={"Cycle " + title}
      >
        <h4>{title}</h4>
        <svg viewBox="0 0 220 116">
          {parts.map(([name, v], j) => {
            const from = offset,
              share = (v / (total || 1)) * 100;
            offset += share;
            return v > 0 ? (
              <path
                key={name}
                d="M12 108 A98 98 0 0 1 208 108"
                fill="none"
                pathLength="100"
                strokeDasharray={Math.max(0.05, share - 1) + " 100"}
                strokeDashoffset={-from}
                strokeWidth={j === at ? 22 : 19}
                stroke={palette[j % 6]}
                onPointerEnter={() => set(j)}
              >
                <title>
                  {name} · {inr(v)}
                </title>
              </path>
            ) : null;
          })}
        </svg>
        <div>
          {current[0]}
          <b>{inr(current[1])}</b>
          <small>{pc(current[1] / (total || 1))}</small>
        </div>
      </button>
    </section>
  );
}
const fullDay = days.map((p) => p.positions.length).lastIndexOf(5);
function Composition() {
  const [end, set] = useState(fullDay),
    [measure, mode] = useState(0),
    [target, adjust] = useState(10),
    [edit, toggle] = useState(false);
  const mark = days[end],
    equity = mark.strategy_equity_inr;
  const holdings = mark.positions.map((p) => {
    const t = run.trades.find(
      (t) =>
        t.entry.symbol === p.symbol &&
        t.entry.execution_date <= mark.session_date &&
        t.exit.execution_date > mark.session_date,
    )!;
    const basis = -t.entry.net_cash_flow_inr,
      previous =
        signals.frames[Math.max(0, end - 1)][stocks.indexOf(p.symbol)][0];
    return {
      ...p,
      basis,
      profit: p.value - basis,
      daily: p.value / (p.quantity * previous) - 1,
    };
  });
  const book = sum(holdings.map((p) => p.basis)),
    profit = mark.holdings - book;
  const weights: Pair[] = stocks.map((s) => [
    s,
    holdings.find((p) => p.symbol === s)?.value ?? 0,
  ]);
  const groups = (fn: (s: string) => string): Pair[] =>
    Array.from(new Set(stocks.map(fn))).map((g) => [
      g,
      sum(weights.filter(([s]) => fn(s) === g).map(([, v]) => v)),
    ]);
  return (
    <>
      <div className="fperiod">
        <span>Holdings at close</span>
        <Picker end={end} set={set} />
        <button onClick={() => set(fullDay)}>Last fully held basket</button>
      </div>
      <section className="fsummary">
        {(
          [
            ["Portfolio value", equity, holdings.length + " holdings"],
            ["Cash balance", mark.cash, pc(mark.cash / equity)],
            [
              "Invested",
              mark.holdings,
              pc(mark.holdings / equity) + " of portfolio",
            ],
            ["Book cost", book, "Including entry fees"],
            ["Unrealized P&L", profit, "Current holdings"],
          ] as const
        ).map(([k, v, note]) => (
          <div key={k}>
            <h4>{k}</h4>
            <b className={k === "Unrealized P&L" ? sign(v) : ""}>{inr(v)}</b>
            <small>{note}</small>
          </div>
        ))}
      </section>
      <div className="farcs" key={end}>
        <Arc
          title="Assets"
          parts={[
            ["Cash", mark.cash],
            ["Equities", mark.holdings],
          ]}
        />
        <Arc title="Stocks" parts={weights.sort((a, b) => b[1] - a[1])} />
        <Arc title="Sectors" parts={groups(sector)} />
        <Arc
          title="Position P&L"
          parts={["Gaining", "Losing"].map((n, i) => [
            n,
            sum(
              holdings
                .filter((p) => Number(p.profit < 0) === i)
                .map((p) => p.value),
            ),
          ])}
        />
      </div>
      <div className="fcolumns">
        <section>
          <h3>
            Composition{" "}
            <Seg
              options={["Daily", "P&L", "Return"]}
              index={measure}
              on={mode}
            />
          </h3>
          <div className="fmap">
            {[
              holdings.slice(0, Math.ceil(holdings.length / 2)),
              holdings.slice(Math.ceil(holdings.length / 2)),
            ].map((part, i) => (
              <div key={i} style={{ flex: sum(part.map((p) => p.value)) }}>
                {part.map((p) => {
                  const value = [p.daily, p.profit, p.profit / p.basis][
                    measure
                  ];
                  return (
                    <div
                      key={p.symbol}
                      title={inr(p.value) + " · " + p.quantity + " shares"}
                      style={{
                        flex: p.value,
                        background:
                          "color-mix(in srgb," +
                          (value < 0 ? "#c97f73" : "#739880") +
                          " " +
                          Math.min(
                            75,
                            13 +
                              Math.abs(
                                measure === 1 ? value / p.basis : value,
                              ) *
                                1800,
                          ) +
                          "%,white)",
                      }}
                    >
                      {p.symbol}
                      <small>
                        {value > 0 ? "+" : ""}
                        {measure === 1 ? inr(value) : pc(value)}
                      </small>
                    </div>
                  );
                })}
              </div>
            ))}
            {!holdings.length && <p>No open positions at this close.</p>}
          </div>
        </section>
        <section>
          <h3>
            Target allocation
            <button onClick={() => toggle(!edit)}>
              Details <ChevronRight />
            </button>
          </h3>
          <span className="ftag">
            {target * 5}% equity / {100 - target * 5}% cash
          </span>
          {edit && (
            <label>
              Target per stock · {target}%
              <input
                type="range"
                min="0"
                max="20"
                value={target}
                onChange={(e) => adjust(+e.target.value)}
              />
            </label>
          )}
          {([...weights, ["Cash", mark.cash]] as Pair[]).map(([s, v], i) => {
            const aim = s === "Cash" ? 100 - target * 5 : target,
              actual = (100 * v) / equity;
            return (
              <div className="ftarget" key={s}>
                <span>{s}</span>
                <div>
                  <i style={{ width: actual + "%", background: palette[i] }} />
                  <b style={{ left: aim + "%" }} />
                </div>
                <small>{(actual - aim).toFixed(1)} pp</small>
              </div>
            );
          })}
          <h4>Difference from target</h4>
          <p>
            {inr(Math.abs(mark.cash - equity * (1 - target * 0.05)))}{" "}
            {mark.cash >= equity * (1 - target * 0.05) ? "above" : "below"} cash
            target
          </p>
          <small>Illustrative allocation · black markers show targets.</small>
        </section>
      </div>
    </>
  );
}
const months = run.monthly_rows.map((r) => r.year_month);
const trades = run.trades.map((t) => ({
  name: t.entry.symbol,
  month: months.indexOf(t.exit.execution_date.slice(0, 7)),
  net: t.entry.net_cash_flow_inr + t.exit.net_cash_flow_inr,
}));
const monthName = (i: number) =>
  new Date(months[i] + "-01T00:00:00").toLocaleDateString("en-GB", {
    month: "short",
    year: "2-digit",
  });
function Income({ flow, go }: { flow: boolean; go: Go }) {
  const [period, pick] = useState(2),
    [symbol, filter] = useState("All stocks"),
    [by, group] = useState(0),
    [hover, focus] = useState<number>();
  const start = [24, 12, 0][period],
    end = period === 1 ? 24 : 36;
  const available = trades.filter(
    (t) => symbol === "All stocks" || t.name === symbol,
  );
  const selected = available.filter((t) => t.month >= start && t.month < end);
  const wins = selected.filter((t) => t.net > 0);
  const sources: Pair[] = stocks
    .map((s): Pair => [
      s,
      sum(wins.filter((t) => t.name === s).map((t) => t.net)),
    ])
    .sort((a, b) => b[1] - a[1]);
  const total = sum(wins.map((t) => t.net)),
    loss = -sum(selected.filter((t) => t.net < 0).map((t) => t.net)),
    net = total - loss;
  const points = months.slice(start, end).map((_, j) => {
    const idx = j + start;
    const parts = sources.map(([s]) =>
      sum(
        wins.filter((t) => t.name === s && t.month === idx).map((t) => t.net),
      ),
    );
    return {
      idx,
      parts,
      v: sum(parts),
      prev: sum(
        available
          .filter((t) => t.month === idx - 12 && t.net > 0)
          .map((t) => t.net),
      ),
      cum: sum(wins.filter((t) => t.month <= idx).map((t) => t.net)),
    };
  });
  const scale = Math.max(...points.flatMap((p) => [p.v, p.prev]), 1),
    w = 680 / points.length,
    active = hover == null ? null : points[hover];
  const controls = (
    <div className="fperiod">
      <select
        aria-label="Income source"
        value={symbol}
        onChange={(e) => filter(e.target.value)}
      >
        {["All stocks", ...stocks].map((s) => (
          <option key={s}>{s}</option>
        ))}
      </select>
      <Seg options={["2022", "2021", "All Time"]} index={period} on={pick} />
      <button onClick={() => go(flow ? "income" : "incomeflow")}>
        {flow ? "Dashboard" : "Income flow"} <ChevronRight />
      </button>
    </div>
  );
  if (flow)
    return (
      <>
        {controls}
        <FlowView
          sources={sources.filter((p) => p[1] > 0)}
          loss={loss}
          count={points.length}
        />
      </>
    );
  return (
    <>
      {controls}
      <div className="finstats">
        {(
          [
            ["Winning trades", total, wins.length + " wins after fees"],
            [
              "Monthly average",
              total / points.length,
              points.length + " calendar months",
            ],
          ] as const
        ).map(([title, v, n], i) => (
          <section key={title}>
            <h3>{title}</h3>
            <strong>{inr(v)}</strong>
            <small>{n}</small>
            <i
              style={{
                background:
                  "conic-gradient(" +
                  palette[i + 2] +
                  " " +
                  (100 * wins.length) / (selected.length || 1) +
                  "%,#d8d3c9 0)",
              }}
              title="Winning share of closed trades"
            />
          </section>
        ))}
        <section>
          <h3>Realized results</h3>
          {(
            [
              ["Losses", -loss],
              ["Net P&L", net],
            ] as Pair[]
          ).map(([k, v]) => (
            <div key={k}>
              <div className="fbetween">
                {k}
                <b className={sign(v)}>{inr(v)}</b>
              </div>
              <div className="fbar">
                <i
                  style={{
                    width: (Math.abs(v) / Math.max(total, loss, 1)) * 100 + "%",
                    background: k === "Losses" ? palette[0] : palette[1],
                  }}
                />
              </div>
            </div>
          ))}
        </section>
      </div>
      <div className="fcolumns">
        <section>
          <h3>
            Income history
            <Seg options={["Combined", "By stock"]} index={by} on={group} />
          </h3>
          <small>
            {active
              ? monthName(active.idx) +
                " · " +
                inr(active.v) +
                " · Cumulative " +
                inr(active.cum)
              : "Monthly winning trades after fees · " +
                monthName(start) +
                " – " +
                monthName(end - 1)}
          </small>
          <svg
            className="fhist"
            viewBox="0 0 775 426"
            onPointerLeave={() => focus(undefined)}
            role="img"
            aria-label="Monthly winning trade income and cumulative earnings"
          >
            {[0, 1, 2, 3, 4].map((j) => (
              <g key={j}>
                <text x="0" y={378 - 87 * j}>
                  {Math.round((scale * j) / 4)}
                </text>
                <text x="773" textAnchor="end" y={378 - 87 * j} fill="#b38b33">
                  {Math.round((total * j) / 4)}
                </text>
                <path d={"M44 " + (375 - 87 * j) + "h680"} stroke="#f1f1ef" />
              </g>
            ))}
            {points.map(({ idx, parts, v, prev }, j) => {
              let y = 375;
              const x = 44 + j * w;
              return (
                <g
                  key={idx}
                  tabIndex={0}
                  onFocus={() => focus(j)}
                  onPointerEnter={() => focus(j)}
                  aria-label={monthName(idx) + " " + inr(v)}
                >
                  <rect
                    x={x}
                    y="16"
                    width={w}
                    height="364"
                    fill={j === hover ? "#f3f4f6" : "transparent"}
                  />
                  <rect
                    x={x + w * 0.12}
                    y={375 - (348 * prev) / scale}
                    width={w * 0.32}
                    height={(348 * prev) / scale}
                    fill="#d4d3d0"
                    rx="2"
                  />
                  {(by ? parts : [v]).map((n, k) => {
                    const h = (348 * n) / scale;
                    y -= h;
                    return (
                      <rect
                        key={k}
                        x={x + w * 0.47}
                        width={w * 0.36}
                        height={h}
                        y={y}
                        fill={palette[k]}
                        rx={by ? 0 : 2}
                      >
                        <title>
                          {by ? sources[k][0] : "Income"} · {inr(n)}
                        </title>
                      </rect>
                    );
                  })}
                  {j % Math.ceil(points.length / 6) === 0 && (
                    <text x={x} y="400">
                      {monthName(idx)}
                    </text>
                  )}
                </g>
              );
            })}
            <polyline
              pointerEvents="none"
              points={points
                .map(
                  (p, j) =>
                    44 +
                    w * (j + 0.62) +
                    "," +
                    (375 - (348 * p.cum) / (total || 1)),
                )
                .join(" ")}
              fill="none"
              stroke="#be922d"
              strokeWidth="2"
            />
          </svg>
          <div className="flegend">
            <span>━ Cumulative income</span>
            <span>■ Monthly income</span>
            <span>■ Same month last year</span>
          </div>
          <small>
            Left axis · monthly INR　 Right axis · cumulative INR. Prior year
            begins in 2021. No dividend or interest records.
          </small>
        </section>
        <section>
          <h3>Top income sources</h3>
          <Bar values={sources.map((p) => p[1])} />
          {sources
            .filter(([, v]) => v > 0)
            .map(([s, v], i) => (
              <button
                key={s}
                className="fsource"
                onClick={() => filter(symbol === s ? "All stocks" : s)}
              >
                <b style={{ background: by ? palette[i] : "#272725" }}>{s}</b>
                {sector(s)}
                <span>{inr(v)}</span>
              </button>
            ))}
          {total === 0 && <p>No winning trades.</p>}
        </section>
      </div>
    </>
  );
}
function FlowView({
  sources,
  loss = 0,
  count = 1,
  worth = false,
}: {
  sources: Pair[];
  loss?: number;
  count?: number;
  worth?: boolean;
}) {
  const [open, set] = useState(true),
    [focus, pick] = useState("");
  const total = sum(sources.map((p) => p[1])),
    net = total - loss,
    scale = 270 / Math.max(1, total, loss);
  const groups = Array.from(
    new Set(sources.map(([s]) => (s === "Cash" ? s : sector(s)))),
  );
  const names = groups.flatMap((g) =>
    sources.filter(([s]) => (s === "Cash" ? s : sector(s)) === g),
  );
  const gradients: ReactNode[] = [];
  const paths: ReactNode[] = [],
    nodes: ReactNode[] = [];
  const link = (
    id: string,
    x: number,
    y: number,
    to: number,
    z: number,
    v: number,
    c: string,
  ) => {
    const mid = (x + to) / 2,
      h = v * scale;
    const gradient = "ribbon-" + gradients.length;
    gradients.push(
      <linearGradient id={gradient} key={gradient}>
        <stop stopColor={c} />
        <stop offset="1" stopColor={to === 491 ? palette[1] : c} />
      </linearGradient>,
    );
    paths.push(
      <path
        key={id}
        d={
          "M" +
          x +
          " " +
          y +
          " C" +
          mid +
          " " +
          y +
          " " +
          mid +
          " " +
          z +
          " " +
          to +
          " " +
          z +
          " v" +
          h +
          " C" +
          mid +
          " " +
          (z + h) +
          " " +
          mid +
          " " +
          (y + h) +
          " " +
          x +
          " " +
          (y + h) +
          "Z"
        }
        fill={"url(#" + gradient + ")"}
        opacity={
          !focus || focus === id || focus === "Assets" || focus === "Winnings"
            ? 0.49
            : 0.12
        }
        onPointerEnter={() => pick(id)}
      >
        <title>
          {id} · {inr(v)}
        </title>
      </path>,
    );
  };
  const node = (id: string, x: number, y: number, v: number, c: string) => {
    nodes.push(
      <g
        key={id}
        tabIndex={0}
        onPointerEnter={() => pick(id)}
        onFocus={() => pick(id)}
        onBlur={() => pick("")}
      >
        <rect x={x} y={y} width="7" height={Math.max(1, v * scale)} fill={c} />
        <text
          x={x > 690 ? x - 6 : x + 12}
          textAnchor={x > 690 ? "end" : "start"}
          y={y + (v * scale) / 2 + 4}
        >
          {id}
        </text>
        <title>{inr(v)}</title>
      </g>,
    );
  };
  let used = 0,
    offset = 0;
  groups.forEach((g, k) => {
    const c = palette[k],
      start = offset,
      gy = 32 + offset + 32 * k;
    names
      .filter(([s]) => (s === "Cash" ? s : sector(s)) === g)
      .forEach(([s, v]) => {
        const sy = 12 + offset + 24 * used++;
        node(s, 10, sy, v, c);
        link(s, 17, sy, 244, gy + offset - start, v, c);
        offset += v * scale;
      });
    const amount = (offset - start) / scale;
    const label = g === "Cash" ? "Reserve" : g;
    node(label, 244, gy, amount, c);
    link(label, 251, gy, 491, 79 + start, amount, c);
  });
  node(worth ? "Assets" : "Winnings", 491, 79, total, palette[1]);
  if (loss > total) {
    node("Shortfall", 491, 79 + total * scale + 18, loss - total, "#ae7380");
    link(
      "Shortfall",
      498,
      79 + total * scale + 18,
      744,
      121 + total * scale,
      loss - total,
      "#ae7380",
    );
  }
  if (net > 0) {
    const label = worth ? "Net worth" : "Net profit";
    link(label, 498, 79, 744, 48, net, palette[1]);
    node(label, 744, 48, net, palette[1]);
  }
  if (loss) {
    link(
      "Losses",
      498,
      79 + Math.max(0, net) * scale,
      744,
      121 + Math.max(0, net) * scale,
      Math.min(total, loss),
      "#ce6358",
    );
    node("Losses", 744, 121 + Math.max(0, net) * scale, loss, "#c93c34");
  }
  return (
    <>
      <h3>Breakdown</h3>
      <div className="fcolumns">
        <section>
          <h3>
            {worth ? "Assets" : "Winning trades after fees"}
            <span className="positive">{inr(total)}</span>
          </h3>
          <Bar values={names.map((p) => p[1])} />
          <button className="fhide" onClick={() => set(!open)}>
            {open ? "⌃ Hide flow" : "⌄ Show flow"}
          </button>
          {open && (
            <div className="fscroll">
              <svg
                className="fsankey"
                viewBox="0 0 770 430"
                onPointerLeave={() => pick("")}
                aria-label="Flow by stock and sector"
              >
                <defs>{gradients}</defs>
                {paths}
                {nodes}
              </svg>
            </div>
          )}
          <h4>Category</h4>
          {names.map(([s, v]) => (
            <div
              key={s}
              className="frow"
              onPointerEnter={() => pick(s)}
              onPointerLeave={() => pick("")}
            >
              <span>{s}</span>
              {pc(v / total)}
              <b>{inr(v)}</b>
            </div>
          ))}
        </section>
        <section>
          <h3>{worth ? "Net worth" : "Monthly pace"}</h3>
          <strong className={sign(net)}>
            {inr(net / count)}
            {!worth && " / mo"}
          </strong>
          <small>
            {worth
              ? "Cash plus marked positions"
              : inr(net) + " net · " + count + " months"}
          </small>
          <h4>{worth ? "Asset classes" : "Drivers of change"}</h4>
          {(worth
            ? [
                [
                  "Equities",
                  total - (sources.find((p) => p[0] === "Cash")?.[1] ?? 0),
                ],
                ["Cash", sources.find((p) => p[0] === "Cash")?.[1] ?? 0],
              ]
            : ([
                ["Winning trades", total],
                ["Losing trades", -loss],
                ["Net result", net],
              ] as Pair[])
          ).map(([k, v]) => (
            <div key={k}>
              <div className="fbetween">
                {k}
                <b>{inr(+v)}</b>
              </div>
              <div className="fbar">
                <i
                  style={{
                    background: +v < 0 ? "#d28075" : "#74a276",
                    width:
                      (Math.abs(+v) / Math.max(1, total, loss)) * 100 + "%",
                  }}
                />
              </div>
            </div>
          ))}
        </section>
      </div>
    </>
  );
}
export function Folio({ page, go }: { page: NavTab; go: Go }) {
  const [end, set] = useState(fullDay);
  const worth = page === "worthflow",
    mix = page === "composition",
    index = page === "incomeflow" ? 2 : routes.indexOf(page);
  const mark = days[end];
  return (
    <div className={"folio " + page}>
      <div className="ftop">
        <OptionBar className="fseg">
          {(mix ? ["Overview", "Performance", "Income", "Flow"] : tabs).map(
            (t, i) => {
              const I = (
                mix
                  ? [ChartPie, ChartNoAxesCombined, Landmark, Workflow]
                  : icons
              )[i];
              return (
                <button
                  key={t}
                  aria-pressed={mix ? i === 0 : index === i}
                  onClick={() =>
                    go(
                      mix
                        ? (
                            [
                              "composition",
                              "performance",
                              "income",
                              "incomeflow",
                            ] as NavTab[]
                          )[i]
                        : routes[i],
                    )
                  }
                >
                  <I />
                  {t}
                </button>
              );
            },
          )}
        </OptionBar>
        <button
          title="Portfolio analytics"
          aria-label="Portfolio analytics"
          onClick={() => go("analytics")}
        >
          <ChartColumn />
        </button>
      </div>
      {page === "overview" ? (
        <Investments go={go} />
      ) : mix ? (
        <Composition />
      ) : worth ? (
        <>
          <div className="fperiod">
            <Picker end={end} set={set} />
            <button onClick={() => set(last)}>Latest</button>
            <button onClick={() => go("networth")}>
              History <ChevronRight />
            </button>
          </div>
          <FlowView
            worth
            sources={[
              ...mark.positions.map((p): Pair => [p.symbol, p.value]),
              ["Cash", mark.cash],
            ]}
          />
        </>
      ) : (
        <Income flow={page === "incomeflow"} go={go} />
      )}
      <footer>Stratium · Historical simulation · 2020–22 · INR</footer>
    </div>
  );
}
