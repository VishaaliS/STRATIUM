import { useEffect, useMemo, useState } from "react";
import { fetchTargetAllocationFixture } from "../api";
import type { AllocationGauge, AllocationHolding, TargetAllocationReport } from "../types";
import { StatePanel } from "./StatePanel";

type TreemapMetric = "move" | "profit" | "return";

function fmtInr(value: number | null): string {
  if (value === null || Number.isNaN(value)) return "Unavailable";
  return `₹${value.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function fmtSignedInr(value: number | null): string {
  if (value === null || Number.isNaN(value)) return "Unavailable";
  const sign = value >= 0 ? "+" : "-";
  return `${sign}₹${Math.abs(value).toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function fmtSignedPct(value: number | null, suffix = "%"): string {
  if (value === null || Number.isNaN(value)) return "Unavailable";
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)}${suffix}`;
}

function metricValue(h: AllocationHolding, metric: TreemapMetric): number {
  if (metric === "move") return h.daily_move_pct;
  if (metric === "profit") return h.unrealized_pnl_pct;
  return h.period_return_pct;
}

function metricBg(value: number): string {
  if (value > 0.2) return "rgba(79, 124, 102, 0.22)"; // sage positive
  if (value < -0.2) return "rgba(184, 99, 87, 0.22)"; // soft coral negative
  return "rgba(82, 100, 120, 0.16)"; // slate neutral
}

function metricBorder(value: number): string {
  if (value > 0.2) return "#4f7c66";
  if (value < -0.2) return "#b86357";
  return "#526478";
}

function polarToCartesian(cx: number, cy: number, r: number, angleDeg: number) {
  const rad = (angleDeg * Math.PI) / 180;
  return { x: cx + r * Math.cos(rad), y: cy - r * Math.sin(rad) };
}

function arcPath(cx: number, cy: number, r: number, startAngle: number, endAngle: number): string {
  const start = polarToCartesian(cx, cy, r, startAngle);
  const end = polarToCartesian(cx, cy, r, endAngle);
  const largeArc = Math.abs(startAngle - endAngle) > 180 ? 1 : 0;
  return `M ${start.x.toFixed(2)} ${start.y.toFixed(2)} A ${r} ${r} 0 ${largeArc} 1 ${end.x.toFixed(2)} ${end.y.toFixed(2)}`;
}

function SemicircleGaugeCard({ gauge }: { gauge: AllocationGauge }) {
  const cx = 100;
  const cy = 96;
  const radius = 72;
  const gapDeg = 2.4;
  const totalAngle = 180;

  let cursor = 180;
  const arcs = gauge.segments.map((seg) => {
    const sweep = Math.max(0, seg.weight * totalAngle);
    const start = cursor - gapDeg * 0.5;
    const end = cursor - sweep + gapDeg * 0.5;
    cursor -= sweep;
    const valid = start > end;
    return {
      seg,
      d: valid ? arcPath(cx, cy, radius, start, end) : arcPath(cx, cy, radius, cursor + sweep, cursor),
    };
  });

  return (
    <div className="card" style={{ padding: "0.9rem", margin: 0, display: "flex", flexDirection: "column", justifyContent: "space-between" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.35rem", marginBottom: "0.35rem" }}>
        <div>
          <h3 style={{ margin: 0, fontSize: "0.96rem" }}>{gauge.title}</h3>
          <div className="muted" style={{ fontSize: "0.76rem" }}>{gauge.subtitle}</div>
        </div>
        {gauge.single_account_fallback ? (
          <span className="pill warn" style={{ fontSize: "0.66rem", padding: "0.15rem 0.4rem" }}>
            Fallback
          </span>
        ) : null}
      </div>

      <svg
        viewBox="0 0 200 112"
        width="100%"
        height="112"
        role="img"
        aria-label={`${gauge.title} segmented gauge`}
        style={{ display: "block", margin: "0 auto" }}
      >
        {arcs.map(({ seg, d }) => (
          <path
            key={seg.label}
            d={d}
            fill="none"
            stroke={seg.color}
            strokeWidth="16"
            strokeLinecap="butt"
          >
            <title>
              {seg.label}: {(seg.weight * 100).toFixed(1)}% ({fmtInr(seg.amount_inr)})
            </title>
          </path>
        ))}
        <text x={cx} y={cy - 18} textAnchor="middle" fontSize="11" fill="#526478" fontWeight="600">
          {gauge.centre_label}
        </text>
        <text x={cx} y={cy - 2} textAnchor="middle" fontSize="11.5" fill="#2c2a29" fontWeight="700">
          {fmtInr(gauge.centre_amount_inr)}
        </text>
      </svg>

      <div style={{ display: "grid", gap: "0.2rem", marginTop: "0.35rem", fontSize: "0.78rem" }}>
        {gauge.segments.map((seg) => (
          <div key={seg.label} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.4rem" }}>
            <span style={{ display: "flex", alignItems: "center", gap: "0.35rem" }}>
              <span
                aria-hidden="true"
                style={{ width: "8px", height: "8px", borderRadius: "2px", background: seg.color, display: "inline-block" }}
              />
              {seg.label}
            </span>
            <span style={{ fontVariantNumeric: "tabular-nums" }}>{(seg.weight * 100).toFixed(1)}%</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function AllocationPanel() {
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [metric, setMetric] = useState<TreemapMetric>("move");
  const [selectedSymbol, setSelectedSymbol] = useState<string | null>(null);
  const [report, setReport] = useState<TargetAllocationReport | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchTargetAllocationFixture(mode, controller.signal)
      .then((data) => {
        setReport(data);
        setSelectedSymbol((prev) =>
          prev && (prev === "CASH" || data.holdings.some((h) => h.symbol === prev))
            ? prev
            : data.holdings[0]?.symbol ?? null
        );
        setLoading(false);
      })
      .catch((err: unknown) => {
        if ((err as { name?: string })?.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load allocation view.");
        setLoading(false);
      });
    return () => controller.abort();
  }, [mode]);

  const selectedHolding = useMemo(() => {
    if (!report || !selectedSymbol || selectedSymbol === "CASH") return null;
    return report.holdings.find((h) => h.symbol === selectedSymbol) ?? null;
  }, [report, selectedSymbol]);

  return (
    <div id="receipt-panel" role="tabpanel" aria-labelledby="tab-allocation" className="grid-stack">
      <section className="card" aria-labelledby="allocation-heading">
        {/* Toolbar */}
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "space-between",
            alignItems: "flex-start",
            gap: "0.75rem",
            marginBottom: "1rem",
          }}
        >
          <div>
            <h2 id="allocation-heading" style={{ margin: 0 }}>
              Portfolio Intelligence &amp; Target Allocation (STR-022)
            </h2>
            <p className="muted" style={{ margin: "0.25rem 0 0", fontSize: "0.9rem" }}>
              Summary strip, four genuine NSE single-account gauges, proportional treemap,
              and same-date target deviations with cash reconciliation.
            </p>
          </div>

          <label style={{ display: "flex", alignItems: "center", gap: "0.45rem", fontSize: "0.875rem" }}>
            <span>Fixture:</span>
            <select
              aria-label="Target allocation fixture mode"
              value={mode}
              onChange={(e) => setMode(e.target.value as "success" | "failure")}
            >
              <option value="success">Equal-weight targets (reconciled)</option>
              <option value="failure">Unavailable allocator targets</option>
            </select>
          </label>
        </div>

        {loading ? (
          <StatePanel
            kind="loading"
            title="Loading target allocation"
            message="Computing summary strip, segmented gauges, treemap weights, and target ticks…"
          />
        ) : null}
        {!loading && error ? (
          <StatePanel kind="error" title="Allocation unavailable" message={error} />
        ) : null}
        {!loading && !error && !report ? (
          <StatePanel kind="empty" title="No allocation data" message="No allocation report available." />
        ) : null}

        {!loading && !error && report ? (
          <>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.45rem", marginBottom: "1rem" }}>
              <span className="pill warn">{report.partition}</span>
              <span className="pill ok">AS OF {report.as_of_date}</span>
              <span className={`pill ${report.cash_reconciled ? "ok" : "bad"}`}>
                CASH {report.cash_reconciled ? "RECONCILED" : "MISMATCH"}
              </span>
              <span className={`pill ${report.area_reconciled ? "ok" : "bad"}`}>
                AREA TOTAL {(report.area_total_weight * 100).toFixed(2)}%
              </span>
              <span className={`pill ${report.targets_available ? "ok" : "bad"}`}>
                TARGETS: {report.allocator_policy}
              </span>
            </div>

            {report.unavailable_targets_reason ? (
              <div className="pill bad" style={{ display: "inline-block", marginBottom: "1rem", whiteSpace: "normal" }}>
                {report.unavailable_targets_reason}
              </div>
            ) : null}

            {/* 5-metric Summary Strip */}
            <div
              aria-label="Portfolio summary strip"
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(155px, 1fr))",
                gap: "0.65rem",
                marginBottom: "1.15rem",
              }}
            >
              <div className="card" style={{ padding: "0.8rem", margin: 0 }}>
                <div className="muted" style={{ fontSize: "0.78rem" }}>Portfolio Value</div>
                <div style={{ fontSize: "1.15rem", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                  {fmtInr(report.portfolio_value_inr)}
                </div>
                <div className="muted" style={{ fontSize: "0.75rem" }}>INR · {report.holding_count} holdings</div>
              </div>
              <div className="card" style={{ padding: "0.8rem", margin: 0 }}>
                <div className="muted" style={{ fontSize: "0.78rem" }}>Cash Balance</div>
                <div style={{ fontSize: "1.1rem", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                  {fmtInr(report.cash_balance_inr)}
                </div>
                <div className="muted" style={{ fontSize: "0.75rem", fontVariantNumeric: "tabular-nums" }}>
                  {(report.cash_actual_weight * 100).toFixed(2)}% of total
                </div>
              </div>
              <div className="card" style={{ padding: "0.8rem", margin: 0 }}>
                <div className="muted" style={{ fontSize: "0.78rem" }}>Invested Value</div>
                <div style={{ fontSize: "1.1rem", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                  {fmtInr(report.invested_value_inr)}
                </div>
                <div className="muted" style={{ fontSize: "0.75rem", fontVariantNumeric: "tabular-nums" }}>
                  {((report.invested_value_inr / report.portfolio_value_inr) * 100).toFixed(2)}% invested
                </div>
              </div>
              <div className="card" style={{ padding: "0.8rem", margin: 0 }}>
                <div className="muted" style={{ fontSize: "0.78rem" }}>Book Cost</div>
                <div style={{ fontSize: "1.1rem", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                  {fmtInr(report.book_cost_inr)}
                </div>
                <div className="muted" style={{ fontSize: "0.75rem" }}>Cost basis</div>
              </div>
              <div className="card" style={{ padding: "0.8rem", margin: 0 }}>
                <div className="muted" style={{ fontSize: "0.78rem" }}>Unrealized P&amp;L</div>
                <div style={{ fontSize: "1.1rem", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                  {fmtSignedInr(report.unrealized_pnl_inr)}
                </div>
                <div className="muted" style={{ fontSize: "0.75rem", fontVariantNumeric: "tabular-nums" }}>
                  {fmtSignedPct(report.unrealized_pnl_pct)}
                </div>
              </div>
            </div>

            {/* Four equal segmented semicircular gauge cards */}
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(215px, 1fr))",
                gap: "0.75rem",
                marginBottom: "1.25rem",
              }}
            >
              {report.gauges.map((g) => (
                <SemicircleGaugeCard key={g.gauge_id} gauge={g} />
              ))}
            </div>

            {/* Wide Treemap + Narrow Target Deviation Panel */}
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(290px, 1fr))",
                gap: "1rem",
                alignItems: "start",
              }}
            >
              {/* Composition Treemap */}
              <div>
                <div
                  style={{
                    display: "flex",
                    flexWrap: "wrap",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "0.5rem",
                    marginBottom: "0.6rem",
                  }}
                >
                  <h3 style={{ margin: 0 }}>Composition Treemap</h3>
                  <div role="group" aria-label="Treemap metric mode" style={{ display: "flex", gap: "0.3rem" }}>
                    {([
                      { id: "move", label: "Daily Move" },
                      { id: "profit", label: "Profit / Loss" },
                      { id: "return", label: "Period Return" },
                    ] as const).map((m) => (
                      <button
                        key={m.id}
                        type="button"
                        className={`nav-tab ${metric === m.id ? "is-active" : ""}`}
                        aria-pressed={metric === m.id}
                        onClick={() => setMetric(m.id)}
                      >
                        {m.label}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Proportional area flex treemap (holdings + cash = 100%) */}
                <div
                  role="group"
                  aria-label="Holdings composition treemap"
                  style={{
                    display: "flex",
                    flexWrap: "wrap",
                    gap: "6px",
                    marginBottom: "0.75rem",
                  }}
                >
                  {report.holdings.map((h) => {
                    const val = metricValue(h, metric);
                    const isSel = selectedSymbol === h.symbol;
                    const basisPct = Math.max(18, h.actual_weight * 100);
                    return (
                      <button
                        key={h.symbol}
                        type="button"
                        aria-pressed={isSel}
                        onClick={() => setSelectedSymbol(h.symbol)}
                        style={{
                          flex: `${h.actual_weight} 1 ${basisPct.toFixed(1)}%`,
                          minHeight: "96px",
                          padding: "0.75rem",
                          borderRadius: "10px",
                          border: isSel ? `2.5px solid #2c2a29` : `1.5px solid ${metricBorder(val)}`,
                          background: metricBg(val),
                          color: "#2c2a29",
                          textAlign: "left",
                          cursor: "pointer",
                          display: "flex",
                          flexDirection: "column",
                          justifyContent: "space-between",
                        }}
                      >
                        <div style={{ display: "flex", justifyContent: "space-between", width: "100%", fontWeight: 700 }}>
                          <span>{h.symbol}</span>
                          <span style={{ fontVariantNumeric: "tabular-nums" }}>
                            {(h.actual_weight * 100).toFixed(1)}%
                          </span>
                        </div>
                        <div style={{ fontSize: "0.84rem", fontVariantNumeric: "tabular-nums" }}>
                          {fmtSignedPct(val)}
                        </div>
                        <div className="muted" style={{ fontSize: "0.74rem", fontVariantNumeric: "tabular-nums" }}>
                          {h.sector} · {fmtInr(h.market_value_inr)}
                        </div>
                      </button>
                    );
                  })}
                  <button
                    type="button"
                    aria-pressed={selectedSymbol === "CASH"}
                    onClick={() => setSelectedSymbol("CASH")}
                    style={{
                      flex: `${report.cash_actual_weight} 1 ${Math.max(16, report.cash_actual_weight * 100).toFixed(1)}%`,
                      minHeight: "96px",
                      padding: "0.75rem",
                      borderRadius: "10px",
                      border: selectedSymbol === "CASH" ? "2.5px solid #2c2a29" : "1.5px solid #526478",
                      background: "rgba(82, 100, 120, 0.14)",
                      color: "#2c2a29",
                      textAlign: "left",
                      cursor: "pointer",
                      display: "flex",
                      flexDirection: "column",
                      justifyContent: "space-between",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", width: "100%", fontWeight: 700 }}>
                      <span>CASH</span>
                      <span style={{ fontVariantNumeric: "tabular-nums" }}>
                        {(report.cash_actual_weight * 100).toFixed(1)}%
                      </span>
                    </div>
                    <div style={{ fontSize: "0.82rem" }}>Reserve</div>
                    <div className="muted" style={{ fontSize: "0.74rem", fontVariantNumeric: "tabular-nums" }}>
                      {fmtInr(report.cash_balance_inr)}
                    </div>
                  </button>
                </div>

                {/* Selected Position Inspector */}
                {selectedHolding ? (
                  <div
                    role="status"
                    className="card"
                    style={{ padding: "0.85rem", margin: 0, borderLeft: "4px solid #b08b3e" }}
                  >
                    <div style={{ fontWeight: 700, marginBottom: "0.25rem" }}>
                      Selected position: {selectedHolding.symbol} ({selectedHolding.sector} · {selectedHolding.risk_band})
                    </div>
                    <div style={{ fontSize: "0.85rem", fontVariantNumeric: "tabular-nums" }}>
                      Weight: <strong>{(selectedHolding.actual_weight * 100).toFixed(2)}%</strong> ·
                      Target:{" "}
                      <strong>
                        {selectedHolding.target_weight !== null
                          ? `${(selectedHolding.target_weight * 100).toFixed(2)}%`
                          : "Unavailable"}
                      </strong>{" "}
                      · Gap:{" "}
                      <strong>
                        {selectedHolding.weight_gap_pp !== null
                          ? fmtSignedPct(selectedHolding.weight_gap_pp, " pp")
                          : "Unavailable"}
                      </strong>{" "}
                      ({fmtSignedInr(selectedHolding.deviation_inr)})
                      <br />
                      Qty: {selectedHolding.quantity} · Avg cost {fmtInr(selectedHolding.avg_cost_inr)} ·
                      Price {fmtInr(selectedHolding.market_price_inr)} ·
                      Unrealized {fmtSignedInr(selectedHolding.unrealized_pnl_inr)} ({fmtSignedPct(selectedHolding.unrealized_pnl_pct)})
                    </div>
                  </div>
                ) : selectedSymbol === "CASH" ? (
                  <div
                    role="status"
                    className="card"
                    style={{ padding: "0.85rem", margin: 0, borderLeft: "4px solid #526478" }}
                  >
                    <div style={{ fontWeight: 700, marginBottom: "0.25rem" }}>Selected: Cash Reserve</div>
                    <div style={{ fontSize: "0.85rem", fontVariantNumeric: "tabular-nums" }}>
                      Balance: {fmtInr(report.cash_balance_inr)} ·
                      Weight: {(report.cash_actual_weight * 100).toFixed(2)}% ·
                      Target:{" "}
                      {report.cash_target_weight !== null
                        ? `${(report.cash_target_weight * 100).toFixed(2)}%`
                        : "Unavailable"}{" "}
                      · Gap:{" "}
                      {report.cash_gap_pp !== null
                        ? `${fmtSignedPct(report.cash_gap_pp, " pp")} (${fmtSignedInr(report.cash_deviation_inr)})`
                        : "Unavailable"}
                    </div>
                  </div>
                ) : null}
              </div>

              {/* Target Deviations Panel */}
              <div className="card" style={{ padding: "0.9rem", margin: 0 }}>
                <h3 style={{ margin: "0 0 0.25rem" }}>Target Deviations</h3>
                <p className="muted" style={{ margin: "0 0 0.75rem", fontSize: "0.8rem" }}>
                  Same-date weights vs {report.targets_available ? "equal-weight target ticks" : "unavailable targets"}.
                </p>

                <div style={{ display: "grid", gap: "0.75rem" }}>
                  {[
                    ...report.holdings.map((h) => ({
                      key: h.symbol,
                      label: h.symbol,
                      actual: h.actual_weight,
                      target: h.target_weight,
                      gapPp: h.weight_gap_pp,
                      devInr: h.deviation_inr,
                    })),
                    {
                      key: "CASH",
                      label: "CASH",
                      actual: report.cash_actual_weight,
                      target: report.cash_target_weight,
                      gapPp: report.cash_gap_pp,
                      devInr: report.cash_deviation_inr,
                    },
                  ].map((row) => {
                    const barScaleMax = 0.4; // 40% max visual track for crisp spacing
                    const actualPct = Math.min(100, (row.actual / barScaleMax) * 100);
                    const targetPct =
                      row.target !== null ? Math.min(100, (row.target / barScaleMax) * 100) : null;
                    return (
                      <div key={row.key}>
                        <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.84rem", marginBottom: "0.2rem" }}>
                          <button
                            type="button"
                            onClick={() => setSelectedSymbol(row.key)}
                            style={{
                              background: "none",
                              border: "none",
                              padding: 0,
                              fontWeight: 700,
                              cursor: "pointer",
                              color: "inherit",
                              textDecoration: selectedSymbol === row.key ? "underline" : "none",
                            }}
                          >
                            {row.label}
                          </button>
                          <span style={{ fontVariantNumeric: "tabular-nums" }}>
                            {(row.actual * 100).toFixed(2)}%
                            {row.gapPp !== null ? (
                              <span className="muted"> ({fmtSignedPct(row.gapPp, " pp")})</span>
                            ) : (
                              <span className="muted"> (target n/a)</span>
                            )}
                          </span>
                        </div>
                        <div
                          style={{
                            position: "relative",
                            height: "10px",
                            borderRadius: "999px",
                            background: "#ece7dc",
                            overflow: "visible",
                          }}
                        >
                          <div
                            style={{
                              width: `${actualPct.toFixed(1)}%`,
                              height: "100%",
                              borderRadius: "999px",
                              background: row.key === "CASH" ? "#526478" : "#b08b3e",
                            }}
                          />
                          {targetPct !== null ? (
                            <div
                              title={`Target ${(row.target! * 100).toFixed(1)}%`}
                              style={{
                                position: "absolute",
                                left: `${targetPct.toFixed(1)}%`,
                                top: "-3px",
                                width: "2px",
                                height: "16px",
                                background: "#2c2a29",
                              }}
                            />
                          ) : null}
                        </div>
                        <div className="muted" style={{ fontSize: "0.75rem", marginTop: "0.15rem", fontVariantNumeric: "tabular-nums" }}>
                          {row.devInr !== null ? `Deviation: ${fmtSignedInr(row.devInr)}` : "Deviation: Unavailable"}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          </>
        ) : null}
      </section>
    </div>
  );
}
