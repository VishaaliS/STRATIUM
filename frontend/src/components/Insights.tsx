import { OptionBar } from "./OptionBar";
import { palette as colors } from "./Folio";
import { useState } from "react";
import {
  ChartColumn,
  CircleCheck,
  LockKeyhole,
  CircleDashed,
} from "./Icons";
import type data from "../development.json";
import type study from "../advanced.json";

const money = (x: number) =>
  x.toLocaleString("en-IN", { style: "currency", currency: "INR" });
type Metric = {
  label: string;
  values: (number | null)[];
  unit?: "percent" | "money" | "points" | "score" | "count";
};
export function Compare({
  title,
  labels,
  metrics,
}: {
  title: string;
  labels: string[];
  metrics: Metric[];
}) {
  const [mode, set] = useState(0);
  const metric = metrics[mode] ?? metrics[0];
  const { values, unit = "percent" } = metric;
  const signed = values.some((v) => v !== null && v < 0);
  const max = Math.max(0.00001, ...values.map((v) => Math.abs(v ?? 0)));
  const fmt = (v: number) =>
    unit === "money"
      ? money(v)
      : unit === "count"
        ? v.toLocaleString("en-IN")
        : unit === "score"
          ? v.toFixed(3)
          : (v * 100).toFixed(2) + (unit === "points" ? " pp" : "%");
  return (
    <figure className="insight">
      <figcaption>
        <span>
          <ChartColumn size={17} />
          {title}
        </span>
        {metrics.length > 1 ? (
          <OptionBar>
            {metrics.map((m, i) => (
              <button
                key={m.label}
                aria-pressed={i === mode}
                onClick={() => set(i)}
              >
                {m.label}
              </button>
            ))}
          </OptionBar>
        ) : (
          <small>{metric.label}</small>
        )}
      </figcaption>
      <div aria-live="polite">
        {labels.map((name, i) => {
          const v = values[i];
          return (
            <div className="metricrow" key={name}>
              <span>{name}</span>
              <div className="rail">
                {signed && <i />}
                <div
                  style={{
                    width: (Math.abs(v ?? 0) / max) * (signed ? 50 : 100) + "%",
                    ...(v !== null && v < 0
                      ? { right: "50%", background: "#ce796e" }
                      : {
                          left: signed ? "50%" : "0",
                          background: colors[i % 6],
                        }),
                  }}
                />
              </div>
              <b>{v == null ? "N/A" : fmt(v)}</b>
            </div>
          );
        })}
      </div>
    </figure>
  );
}

export function Mix({
  title,
  items,
}: {
  title: string;
  items: [string, number][];
}) {
  const [at, pick] = useState<number | null>(null);
  const total = items.reduce((sum, [, v]) => sum + v, 0);
  if (!total) return null;
  let offset = 0;
  return (
    <figure className="breakdown">
      <figcaption>{title}</figcaption>
      <div className="wheel">
        <svg viewBox="0 0 120 120" role="img" aria-label={title}>
          {items.map(([name, v], i) => {
            const start = offset,
              share = (v / total) * 100;
            offset += share;
            return v > 0 ? (
              <circle
                key={name}
                cx="60"
                cy="60"
                r="49"
                fill="none"
                stroke={colors[i % 6]}
                opacity={at == null || at === i ? 1 : 0.25}
                strokeWidth={at === i ? 19 : 15}
                pathLength="100"
                strokeDasharray={
                  Math.max(0.01, share - (share === 100 ? 0 : 0.45)) + " 100"
                }
                strokeDashoffset={-start}
                transform="rotate(-90 60 60)"
                onPointerEnter={() => pick(i)}
                onPointerLeave={() => pick(null)}
              />
            ) : null;
          })}
        </svg>
        <div>
          <strong>
            {at == null
              ? "100%"
              : ((items[at][1] / total) * 100).toFixed(1) + "%"}
          </strong>
          {at == null ? "Total" : items[at][0]}
        </div>
      </div>
      <div>
        {items.map(([name, v], i) => (
          <button
            className="piece"
            key={name}
            aria-pressed={at === i}
            onClick={() => pick(i === at ? null : i)}
          >
            <i style={{ background: colors[i % 6] }} />
            {name}
            <b>{((v / total) * 100).toFixed(1)}%</b>
          </button>
        ))}
      </div>
    </figure>
  );
}

export function Threshold({ score, limit }: { score: number; limit: number }) {
  return (
    <div className="threshold">
      <div className="bar">
        <b>Score {score.toFixed(2)}</b>
        <span>Threshold {limit.toFixed(2)}</span>
      </div>
      <div className="rail">
        <div
          style={{
            width: score * 100 + "%",
            background: score >= limit ? "#739f7b" : "#be984f",
          }}
        />
        <i style={{ left: limit * 100 + "%" }} />
      </div>
      <div className="bar">
        <small>0</small>
        <small>1</small>
      </div>
    </div>
  );
}

export function Trades({
  entries,
  open,
}: {
  entries: { t: (typeof data.trades)[number]; i: number }[];
  open: (i: number) => void;
}) {
  const [fees, set] = useState(false);
  const [focus, inspect] = useState<number>();
  const points = entries
    .slice()
    .reverse()
    .map(({ t, i }) => ({
      i,
      label: t.exit.execution_date + " · " + t.entry.symbol,
      value: fees
        ? t.entry.cost_inr + t.exit.cost_inr
        : t.entry.net_cash_flow_inr + t.exit.net_cash_flow_inr,
    }));
  if (!points.length) return null;
  const max = Math.max(0.01, ...points.map((p) => Math.abs(p.value)));
  const current = points.find((p) => p.i === focus) ?? points.at(-1)!;
  return (
    <figure className="insight">
      <figcaption>
        <span>Closed trades · oldest first</span>
        <OptionBar>
          {["Net P&L", "Fees"].map((label, i) => (
            <button
              key={label}
              aria-pressed={fees === !!i}
              onClick={() => set(!!i)}
            >
              {label}
            </button>
          ))}
        </OptionBar>
      </figcaption>
      <div className="tradeScroll">
        <div className="tradeplot">
          {points.map((p) => (
            <button
              key={p.i}
              aria-label={"Open receipt " + p.label + " " + money(p.value)}
              onFocus={() => inspect(p.i)}
              onPointerEnter={() => inspect(p.i)}
              onClick={() => open(p.i)}
              style={{ background: p.i === current.i ? "#ece9df" : "" }}
            >
              <i
                style={{
                  height: Math.max(1, (Math.abs(p.value) / max) * 48) + "%",
                  ...(p.value < 0
                    ? { top: "50%", background: "#d48678" }
                    : {
                        bottom: "50%",
                        background: fees ? "#506e94" : "#74a681",
                      }),
                }}
              />
            </button>
          ))}
        </div>
      </div>
      <div className="bar">
        <strong>
          {current.label} · {money(current.value)}
        </strong>
        <small>Select a bar to open its receipt</small>
      </div>
    </figure>
  );
}

export function Intervals({ rows }: { rows: typeof study.intervals }) {
  const max = Math.max(
    ...rows.flatMap((r) => [
      Math.abs(r.ci95_low_bps),
      Math.abs(r.ci95_high_bps),
    ]),
  );
  const [active, set] = useState(0);
  const r = rows[active];
  return (
    <figure className="insight">
      <figcaption>95% confidence intervals · basis points</figcaption>
      {rows.map((v, i) => (
        <button
          className="interval"
          key={i}
          aria-pressed={active === i}
          onClick={() => set(i)}
        >
          <span>{v.block_length} sessions</span>
          <div className="rail">
            <i />
            <div
              style={{
                left: 50 + (50 * v.ci95_low_bps) / max + "%",
                width: (50 * (v.ci95_high_bps - v.ci95_low_bps)) / max + "%",
              }}
            />
            <em style={{ left: 50 + (50 * v.mean_diff_bps) / max + "%" }} />
          </div>
        </button>
      ))}
      <p aria-live="polite">
        {r.block_length}-session blocks · {r.ci95_low_bps} to {r.ci95_high_bps}{" "}
        bps · Mean {r.mean_diff_bps} ·{" "}
        {r.spans_zero ? "Crosses zero" : "Excludes zero"}
      </p>
    </figure>
  );
}

export function Stages({ steps }: { steps: [string, string, boolean][] }) {
  const [focus, set] = useState(0);
  return (
    <div className="stages">
      <OptionBar aria-label="Stages">
        {steps.map(([name, , ok], i) => {
          const Icon = ok
            ? CircleCheck
            : i === steps.length - 1
              ? LockKeyhole
              : CircleDashed;
          return (
            <button
              key={name}
              aria-pressed={focus === i}
              onClick={() => set(i)}
            >
              <Icon size={19} color={ok ? "#608569" : "#63738f"} />
              {name}
            </button>
          );
        })}
      </OptionBar>
      <p aria-live="polite">{steps[focus][1]}</p>
    </div>
  );
}

export function ExposureHistory({
  rows,
  jump,
}: {
  rows: typeof data.equity_curve;
  jump: (n: number) => void;
}) {
  const [hover, inspect] = useState<number>();
  const indices = rows
    .map((r, i) =>
      r.session_date.slice(0, 7) !== rows[i + 1]?.session_date.slice(0, 7)
        ? i
        : -1,
    )
    .filter((i) => i >= 0);
  const index =
    hover !== undefined && indices.includes(hover) ? hover : indices.at(-1)!;
  const point = rows[index];
  return (
    <figure className="insight">
      <figcaption>Monthly allocation · last visible close</figcaption>
      <div className="exposure">
        {indices.map((i) => {
          const p = rows[i],
            share = (p.holdings / p.strategy_equity_inr) * 100;
          return (
            <button
              key={i}
              aria-label={
                "Jump to " +
                p.session_date +
                " · invested " +
                share.toFixed(1) +
                "%"
              }
              onPointerEnter={() => inspect(i)}
              onFocus={() => inspect(i)}
              onClick={() => {
                inspect(undefined);
                jump(i);
              }}
            >
              <i style={{ height: share + "%" }} />
            </button>
          );
        })}
      </div>
      <div className="bar">
        <b>{point.session_date}</b>
        <span>
          Invested {money(point.holdings)} · Cash {money(point.cash)}
        </span>
      </div>
      <small>Select a column to inspect that close.</small>
    </figure>
  );
}
