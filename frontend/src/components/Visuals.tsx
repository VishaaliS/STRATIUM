import { OptionBar } from "./OptionBar";
import { palette as colors } from "./Folio";
import { useState } from "react";
import data from "../development.json";
import {
  ChartNoAxesColumn,
  Grid2X2,
  ChartPie,
  Wallet,
  ArrowUpRight,
  ArrowDownRight,
} from "./Icons";
const rows = data.equity_curve;
const names = [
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
const cash = (x: number) =>
  x.toLocaleString("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  });
const stamp = (s: string) =>
  new Date(s + "T00:00:00").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });

const parts = data.symbols
  .map((symbol) => ({
    symbol,
    value:
      rows.reduce(
        (a, r) =>
          a +
          (r.positions.find((p) => p.symbol === symbol)?.value ?? 0) /
            r.strategy_equity_inr,
        0,
      ) / rows.length,
  }))
  .sort((a, b) => b.value - a.value);
const invested = parts.reduce((a, p) => a + p.value, 0);
export function AllocationRing() {
  const [focus, pick] = useState(-1);
  let offset = 0;
  return (
    <section className="sheet mix">
      <h2>
        <ChartPie />
        Portfolio mix
      </h2>
      <p>Average invested allocation · 2020–22</p>
      <div className="wheel">
        <svg
          viewBox="0 0 120 120"
          aria-label="Share of average invested weight"
          role="img"
        >
          {parts.map(({ symbol, value }, i) => {
            const start = offset,
              share = (value / invested) * 100;
            offset += share;
            return (
              <circle
                key={symbol}
                cx="60"
                cy="60"
                r="49"
                fill="none"
                stroke={colors[i]}
                opacity={focus < 0 || focus === i ? 1 : 0.35}
                strokeWidth={focus === i ? 19 : 16}
                pathLength="100"
                strokeDasharray={share - 0.55 + " 100"}
                strokeDashoffset={-start}
                transform="rotate(-90 60 60)"
                onPointerEnter={() => pick(i)}
                onPointerLeave={() => pick(-1)}
              />
            );
          })}
        </svg>
        <div>
          <strong>
            {focus < 0
              ? "5"
              : ((parts[focus].value / invested) * 100).toFixed(1) + "%"}
          </strong>
          {focus < 0 ? "Stocks" : parts[focus].symbol}
        </div>
      </div>
      {parts.map(({ symbol, value }, i) => (
        <button
          key={symbol}
          className="slice"
          onFocus={() => pick(i)}
          onBlur={() => pick(-1)}
          onPointerEnter={() => pick(i)}
          onPointerLeave={() => pick(-1)}
          onClick={() => pick(i)}
        >
          <i style={{ background: colors[i] }} />
          {symbol}
          <b>{((value / invested) * 100).toFixed(1)}%</b>
        </button>
      ))}
      <p>Cash averaged {((1 - invested) * 100).toFixed(2)}% of equity.</p>
    </section>
  );
}
export function Balance() {
  const [span, range] = useState(0),
    [hover, inspect] = useState<number>(),
    [dd, toggle] = useState(false);
  const begin = new Date(rows.at(-1)!.session_date);
  begin.setUTCMonth(begin.getUTCMonth() - span);
  const points = span
    ? rows.filter((p) => p.session_date >= begin.toISOString().slice(0, 10))
    : rows;
  const end = points.length - 1,
    i = Math.min(hover ?? end, end),
    point = points[i];
  const values = points.map((p) =>
    dd ? -100 * p.strategy_drawdown : p.strategy_equity_inr,
  );
  const low = Math.min(...values),
    high = Math.max(...values),
    step = dd ? 2 : Math.max(1000, Math.ceil((high - low) / 4000) * 1000);
  const base = Math.floor(low / step) * step,
    top = Math.ceil(high / step) * step;
  const x = (j: number) => 45 + (645 * j) / end,
    y = (n: number) => 12 + (201 * (top - n)) / (top - base || 1);
  const path = values
    .map((n, j) => (j ? "L" : "M") + x(j) + " " + y(n))
    .join("");
  const delta = point.strategy_equity_inr - points[0].strategy_equity_inr;
  return (
    <section className="sheet balance">
      <div className="bar">
        <h2>
          <Wallet />
          Portfolio value
        </h2>
        <OptionBar>
          {["Return", "Drawdown"].map((s, j) => (
            <button
              key={s}
              aria-pressed={dd === !!j}
              onClick={() => toggle(!!j)}
            >
              {s}
            </button>
          ))}
        </OptionBar>
      </div>
      <div className="amount">
        {dd ? values[i].toFixed(2) + "%" : cash(point.strategy_equity_inr)}
      </div>
      <div className="delta">
        {dd ? (
          "From the running peak"
        ) : (
          <span className={delta < 0 ? "loss" : ""}>
            {delta < 0 ? <ArrowDownRight /> : <ArrowUpRight />}
            {cash(delta)} (
            {((100 * delta) / points[0].strategy_equity_inr).toFixed(2)}%)
          </span>
        )}{" "}
        {stamp(point.session_date)}
      </div>
      <svg
        className="wealthplot"
        viewBox="0 0 705 248"
        role="img"
        aria-label={
          dd ? "Drawdown since inception" : "Portfolio value in rupees"
        }
        onPointerLeave={() => inspect(undefined)}
        onPointerMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          inspect(
            Math.max(
              0,
              Math.min(
                end,
                Math.round(
                  ((((e.clientX - r.left) * 705) / r.width - 45) * end) / 645,
                ),
              ),
            ),
          );
        }}
      >
        <defs>
          <linearGradient id="sky" x2="0" y2="1">
            <stop stopColor="#87aa90" stopOpacity=".25" />
            <stop offset="1" stopColor="#87aa90" stopOpacity=".01" />
          </linearGradient>
        </defs>
        {Array.from(
          { length: 1 + Math.round((top - base) / step) },
          (_, j) => base + j * step,
        ).map((n) => (
          <g key={n}>
            <path
              d={"M45 " + y(n) + "h645"}
              stroke="#dfe5ee"
              strokeDasharray="4 5"
            />
            <text x="0" y={y(n) + 4}>
              {dd ? n + "%" : n / 1000 + "k"}
            </text>
          </g>
        ))}
        <path d={path + " L690 213 H45 Z"} fill="url(#sky)" />
        <path
          d={path}
          stroke="#67926c"
          strokeWidth="2.5"
          strokeLinejoin="round"
          fill="none"
        />
        <path
          d={"M" + x(i) + " 12V213"}
          stroke="#95b4df"
          strokeDasharray="3 4"
        />
        <circle
          cx={x(i)}
          cy={y(values[i])}
          r="5"
          fill="#67926c"
          stroke="white"
          strokeWidth="2"
        />
        {[0, 1, 2, 3, 4].map((j) => (
          <text
            key={j}
            x={45 + (645 * j) / 4}
            textAnchor={j === 0 ? "start" : j === 4 ? "end" : "middle"}
            y="239"
          >
            {stamp(points[Math.round((end * j) / 4)].session_date).slice(
              span <= 3 && span ? 0 : -8,
              span <= 3 && span ? -5 : undefined,
            )}
          </text>
        ))}
      </svg>
      <input
        className="inspect"
        type="range"
        aria-label="Inspect portfolio date"
        min={0}
        max={end}
        value={i}
        aria-valuetext={
          stamp(point.session_date) + " " + cash(point.strategy_equity_inr)
        }
        onChange={(e) => inspect(+e.target.value)}
      />
      <OptionBar className="periods">
        {[1, 3, 6, 12, 24, 0].map((n) => (
          <button
            key={n}
            aria-pressed={span === n}
            onClick={() => {
              range(n);
              inspect(undefined);
            }}
          >
            {!n ? "All" : n < 12 ? n + "M" : n / 12 + "Y"}
          </button>
        ))}
      </OptionBar>
    </section>
  );
}
const monthly = data.monthly_rows;
export function Flow() {
  const [idx, set] = useState(35);
  const current = monthly[idx],
    year = Math.floor(idx / 12),
    yearRows = monthly.slice(year * 12, year * 12 + 12);
  const max = Math.max(...yearRows.map((m) => Math.abs(m.net_pnl_inr)));
  return (
    <div className="flows">
      <section className="sheet">
        <div className="bar">
          <h2>
            <Grid2X2 />
            Profit heatmap
          </h2>
          <small>Net P&amp;L · INR</small>
        </div>
        <div className="heat">
          <span />
          {names.map((n) => (
            <small key={n}>
              {n[0]}
              <span>{n.slice(1)}</span>
            </small>
          ))}
          {monthly.map((m, j) => {
            const v = m.net_pnl_inr;
            return (
              <div key={m.year_month} style={{ display: "contents" }}>
                {j % 12 === 0 && <small>{m.year_month.slice(0, 4)}</small>}
                <button
                  aria-label={m.year_month + " " + cash(v)}
                  title={m.year_month + " " + cash(v)}
                  aria-pressed={idx === j}
                  onClick={() => set(j)}
                  onFocus={() => set(j)}
                  style={{
                    background: v
                      ? "color-mix(in srgb," +
                        (v > 0 ? "#76ac86" : "#d78c80") +
                        " " +
                        Math.min(100, 19 + Math.abs(v) / 25) +
                        "%,white)"
                      : "#eef1f6",
                  }}
                >
                  {v > 0 ? "+" : v < 0 ? "−" : ""}
                </button>
              </div>
            );
          })}
        </div>
        <div className="bar heatkey">
          <span>Loss</span>
          {[
            "#d78c80",
            "#f4a3ac",
            "#f9d6da",
            "#eef1f6",
            "#c0ede0",
            "#5ac8a9",
            "#76ac86",
          ].map((c) => (
            <i key={c} style={{ background: c }} />
          ))}
          <span>Gain</span>
        </div>
        <div className="flowread" aria-live="polite">
          <b>
            {names[idx % 12]} {2020 + year}
          </b>{" "}
          · {cash(current.net_pnl_inr)} · {current.realized_sales} sales
        </div>
      </section>
      <section className="sheet">
        <div className="bar">
          <h2>
            <ChartNoAxesColumn />
            Monthly profit
          </h2>
          <select
            aria-label="Profit year"
            value={year}
            onChange={(e) => set(+e.target.value * 12 + (idx % 12))}
          >
            {[2020, 2021, 2022].map((n, j) => (
              <option value={j} key={n}>
                {n}
              </option>
            ))}
          </select>
        </div>
        <div className="profitbars">
          <aside aria-hidden="true">
            <span>+{Math.ceil(max)}</span>
            <span>0</span>
            <span>−{Math.ceil(max)}</span>
          </aside>
          {yearRows.map((m, j) => (
            <button
              key={j}
              aria-pressed={j === idx % 12}
              aria-label={names[j] + " profit " + cash(m.net_pnl_inr)}
              title={cash(m.net_pnl_inr)}
              onClick={() => set(year * 12 + j)}
            >
              <i
                style={{
                  height:
                    (m.net_pnl_inr === 0
                      ? 0
                      : Math.max(0.8, (Math.abs(m.net_pnl_inr) / max) * 48)) +
                    "%",
                  ...(m.net_pnl_inr >= 0
                    ? { bottom: "50%" }
                    : { top: "50%", background: "#d48678" }),
                }}
              />
              <small>
                {names[j][0]}
                <span>{names[j].slice(1)}</span>
              </small>
            </button>
          ))}
        </div>
        <div className="flowread">
          {2020 + year} total{" "}
          <b>
            {cash(
              yearRows.at(-1)!.end_equity_inr - yearRows[0].start_equity_inr,
            )}
          </b>{" "}
          · after fees
        </div>
      </section>
    </div>
  );
}
