import { OptionBar } from "./OptionBar";
import { useState } from "react";
import { TABS, type NavTab } from "./FloatingNav";
import { palette } from "./Folio";
import run from "../development.json";
import advanced from "../advanced.json";
import signals from "../signals.json";
import {
  ChartPie,
  ChartNoAxesCombined,
  History,
  Target,
  Microscope,
  FlaskConical,
  ShieldCheck,
  ScanLine,
  CalendarDays,
  Wallet,
  ChartColumn,
  SlidersHorizontal,
  Lock,
  FileText,
  GitBranch,
  Scale,
} from "./Icons";
import "./workspace.css";

const clusters: [NavTab, typeof Target][][] = [
  [
    ["decisions", Target],
    ["history", History],
    ["timeline", CalendarDays],
    ["challenge", Scale],
  ],
  [
    ["research", FlaskConical],
    ["study", Microscope],
    ["lab", SlidersHorizontal],
    ["ablation", ChartColumn],
  ],
  [
    ["analytics", ChartPie],
    ["performance", ChartNoAxesCombined],
    ["networth", Wallet],
    ["allocation", ChartColumn],
  ],
  [
    ["scanner", ScanLine],
    ["risk", ShieldCheck],
    ["validation", GitBranch],
    ["release", Lock],
  ],
  [
    ["factors", FileText],
    ["replay", History],
    ["sources", CalendarDays],
  ],
];
export function WorkspaceTabs({
  page,
  go,
}: {
  page: NavTab;
  go: (id: NavTab) => void;
}) {
  const cluster = clusters.find((group) => group.some(([id]) => id === page));
  if (!cluster) return null;
  return (
    <OptionBar className="workspace-tabs" aria-label="Related pages">
      {cluster.map(([id, Icon]) => {
        const label =
          id === "analytics"
            ? "Analytics"
            : TABS.find((t) => t.id === id)?.label;
        return (
          <button
            key={id}
            aria-label={"Go to " + label}
            aria-pressed={page === id}
            onClick={() => go(id)}
          >
            <Icon size={14} />
            {label}
          </button>
        );
      })}
    </OptionBar>
  );
}
const pct = (n: number) => (n * 100).toFixed(2) + "%";
const cash = (n: number) =>
  n.toLocaleString("en-IN", { style: "currency", currency: "INR" });
export function LabChart() {
  const [index, set] = useState(0),
    [axis, change] = useState(false);
  const rows = advanced.metrics,
    selected = rows[index];
  const maxX = axis
      ? Math.ceil(Math.max(...rows.map((r) => r.costs)) / 1000) * 1000
      : Math.ceil(Math.max(...rows.map((r) => r.drawdown)) * 50) * 2,
    maxY = Math.ceil(Math.max(...rows.map((r) => r.net)) * 100) + 1;
  const x = (n: number) => 45 + (510 * n) / maxX,
    y = (n: number) => 247 - (n * 222) / maxY;
  return (
    <div className="labchart">
      <section className="sheet">
        <div className="bar">
          <h2>Return vs. {axis ? "fees" : "drawdown"}</h2>
          <OptionBar>
            {["Drawdown", "Fees"].map((name, i) => (
              <button
                key={name}
                aria-pressed={axis === !!i}
                onClick={() => change(!!i)}
              >
                {name}
              </button>
            ))}
          </OptionBar>
        </div>
        <svg
          viewBox="0 0 590 280"
          className="scatter"
          aria-label="Scenario returns on the vertical axis"
        >
          {[0, 3, 6, 9, 12].map((n) => (
            <g key={n}>
              <path stroke="#e8e8e6" d={"M45 " + y(n) + "H555"} />
              <text x="2" y={y(n) + 4}>
                {n}%
              </text>
            </g>
          ))}
          {[0, 1, 2, 3, 4].map((j) => (
            <text key={j} textAnchor="middle" x={x((j * maxX) / 4)} y="269">
              {axis ? "₹" + (j * maxX) / 4 : (j * maxX) / 4 + "%"}
            </text>
          ))}
          {rows.map((r, i) => {
            const cx = x(axis ? r.costs : r.drawdown * 100),
              cy = y(r.net * 100);
            return (
              <g
                key={r.name}
                transform={"translate(" + cx + " " + cy + ")"}
                onPointerEnter={() => set(i)}
                onClick={() => set(i)}
              >
                <title>
                  {r.name} · {pct(r.net)}
                </title>
                <circle
                  r={i === index ? 15 : 9}
                  fill={palette[i]}
                  opacity=".2"
                />
                <circle r={i === index ? 9 : 6} fill={palette[i]} />
              </g>
            );
          })}
        </svg>
        <small>
          Net return ↑ · {axis ? "Fees in INR" : "Maximum drawdown"} →
        </small>
      </section>
      <section className="sheet scenario">
        <h2>Scenarios</h2>
        <OptionBar layout="rows" aria-label="Scenarios">
          {rows.map((r, i) => (
            <button
              key={r.name}
              aria-pressed={i === index}
              onClick={() => set(i)}
            >
              <i style={{ background: palette[i] }} />
              {r.name}
              <b>{pct(r.net)}</b>
            </button>
          ))}
        </OptionBar>
        <div aria-live="polite">
          <b>{selected.name}</b>
          <p>
            {pct(selected.drawdown)} drawdown · {cash(selected.costs)} fees
          </p>
          <small>
            {selected.sales} sales · {selected.stops} stops
          </small>
        </div>
      </section>
    </div>
  );
}
export function TradePath({ trade }: { trade: (typeof run.trades)[number] }) {
  const [hover, inspect] = useState<number>();
  const { entry, exit } = trade;
  const start = run.equity_curve.findIndex(
    (d) => d.session_date === entry.execution_date,
  );
  const end = run.equity_curve.findIndex(
    (d) => d.session_date === exit.execution_date,
  );
  const symbol = run.symbols.indexOf(entry.symbol);
  const points = [
    { label: "Entry · " + entry.execution_date, value: entry.price_inr },
    ...signals.frames.slice(start, end).map((f, i) => ({
      label: "Close · " + run.equity_curve[start + i].session_date,
      value: f[symbol][0],
    })),
    { label: "Exit · " + exit.execution_date, value: exit.price_inr },
  ];
  const values = points.map((p) => p.value),
    min = Math.min(...values),
    max = Math.max(...values);
  const x = (i: number) => 12 + (576 * i) / (points.length - 1),
    y = (v: number) => 134 - (114 * (v - min)) / (max - min || 1);
  const i = Math.min(hover ?? points.length - 1, points.length - 1),
    current = points[i],
    positive = exit.price_inr >= entry.price_inr;
  const line = values
    .map((v, j) => (j ? "L" : "M") + x(j) + " " + y(v))
    .join(" ");
  const color = positive ? "#65936a" : "#c97165";
  return (
    <figure className="tradepath">
      <figcaption>
        <span>{current.label}</span>
        <b>{cash(current.value)}</b>
      </figcaption>
      <svg
        viewBox="0 0 600 155"
        role="img"
        aria-label={entry.symbol + " execution prices and intervening closes"}
        onPointerMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          inspect(
            Math.max(
              0,
              Math.round(
                ((((e.clientX - r.left) * 600) / r.width - 12) / 576) *
                  (points.length - 1),
              ),
            ),
          );
        }}
        onPointerLeave={() => inspect(undefined)}
      >
        <defs>
          <linearGradient id="tint" x2="0" y2="1">
            <stop stopColor={color} stopOpacity=".38" />
            <stop offset="1" stopColor={color} stopOpacity="0" />
          </linearGradient>
        </defs>
        <path d={line + "V155H12Z"} fill="url(#tint)" />
        <path d={line} fill="none" strokeWidth="2" stroke={color} />
        <path
          d={"M12 " + y(entry.price_inr) + "H588"}
          stroke="#918d81"
          strokeDasharray="4 5"
        />
        <circle cx={x(i)} cy={y(current.value)} r="5" fill={color} />
      </svg>
      <div className="bar">
        <small>Buy · {cash(entry.price_inr)}</small>
        <small>Sell · {cash(exit.price_inr)}</small>
      </div>
      <input
        className="inspect"
        aria-label="Inspect trade price"
        aria-valuetext={current.label + " " + cash(current.value)}
        type="range"
        min="0"
        max={points.length - 1}
        value={i}
        onChange={(e) => inspect(+e.target.value)}
      />
    </figure>
  );
}
