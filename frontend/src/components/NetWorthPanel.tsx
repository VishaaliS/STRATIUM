import { Eye, EyeOff, ChevronDown } from "./Icons";
import { OptionBar } from "./OptionBar";
import { useEffect, useMemo, useState } from "react";
import { fetchNetWorthFixture } from "../api";
import type { FlowRibbon, IncomeRowStatus, NetWorthReport } from "../types";
import { StatePanel } from "./StatePanel";

const SECTOR_COLORS: Record<string, string> = {
  IT: "#b08b3e",
  Financials: "#4f7c66",
  Energy: "#6f658e",
  Cash: "#526478",
  Other: "#b86357",
};

const MASKED = "₹••••••";

function fmtInr(value: number | null, privateMode: boolean, unavailableLabel = "Unavailable"): string {
  if (value === null || Number.isNaN(value)) return unavailableLabel;
  if (privateMode) return MASKED;
  return `₹${value.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function fmtSignedInr(value: number | null, privateMode: boolean): string {
  if (value === null || Number.isNaN(value)) return "Unavailable";
  if (privateMode) return MASKED;
  const sign = value >= 0 ? "+" : "-";
  return `${sign}₹${Math.abs(value).toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function fmtPct(value: number | null, signed = false): string {
  if (value === null || Number.isNaN(value)) return "Unsupported";
  const prefix = signed && value >= 0 ? "+" : "";
  return `${prefix}${value.toFixed(2)}%`;
}

function incomePillClass(status: IncomeRowStatus | "AVAILABLE"): string {
  if (status === "REPORTED" || status === "AVAILABLE") return "ok";
  if (status === "ZERO_CONFIRMED") return "warn";
  return "bad";
}

function computePresetStart(availableDates: string[], asOfDate: string, preset: string): string {
  const valid = availableDates.filter((d) => d <= asOfDate);
  if (valid.length === 0) return asOfDate;
  if (preset === "ALL") return valid[0];
  const count = preset === "1W" ? 5 : preset === "1M" ? 21 : preset === "3M" ? 63 : valid.length;
  const idx = Math.max(0, valid.length - count);
  return valid[idx];
}

interface SankeyBand {
  ribbon: FlowRibbon;
  y0: number;
  h0: number;
  y1: number;
  h1: number;
  y2: number;
  h2: number;
  y3: number;
  h3: number;
  color: string;
}

function buildSankeyGeometry(report: NetWorthReport, height = 220, padY = 12): SankeyBand[] {
  const total = report.flow.total_assets_inr || 1;
  const usable = height - padY * 2;
  const ribbons = report.flow.ribbons;

  // Stage 0: Holdings / Cash ordered as returned
  let cur0 = padY;
  const stage0 = new Map<string, { y: number; h: number }>();
  for (const r of ribbons) {
    const h = Math.max(4, (r.amount_inr / total) * usable);
    stage0.set(r.ribbon_id, { y: cur0, h });
    cur0 += h;
  }

  // Stage 1: Grouped by Sector
  const sectorOrder = report.flow.sector_totals.map((s) => s.sector);
  let cur1 = padY;
  const stage1 = new Map<string, { y: number; h: number }>();
  for (const sec of sectorOrder) {
    for (const r of ribbons.filter((item) => item.sector === sec)) {
      const h = Math.max(4, (r.amount_inr / total) * usable);
      stage1.set(r.ribbon_id, { y: cur1, h });
      cur1 += h;
    }
  }

  // Stage 2 & 3: Stacked into Total Assets -> Net Worth
  let cur2 = padY;
  const bands: SankeyBand[] = [];
  for (const r of ribbons) {
    const h = Math.max(4, (r.amount_inr / total) * usable);
    const s0 = stage0.get(r.ribbon_id) ?? { y: padY, h };
    const s1 = stage1.get(r.ribbon_id) ?? { y: padY, h };
    bands.push({
      ribbon: r,
      y0: s0.y,
      h0: s0.h,
      y1: s1.y,
      h1: s1.h,
      y2: cur2,
      h2: h,
      y3: cur2,
      h3: h,
      color: SECTOR_COLORS[r.sector] ?? SECTOR_COLORS.Other,
    });
    cur2 += h;
  }
  return bands;
}

function cubicPath(x1: number, y1: number, h1: number, x2: number, y2: number, h2: number): string {
  const mx = (x1 + x2) / 2;
  return [
    `M ${x1} ${y1}`,
    `C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}`,
    `L ${x2} ${y2 + h2}`,
    `C ${mx} ${y2 + h2}, ${mx} ${y1 + h1}, ${x1} ${y1 + h1}`,
    "Z",
  ].join(" ");
}

export function NetWorthPanel() {
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [startDate, setStartDate] = useState<string>("");
  const [asOfDate, setAsOfDate] = useState<string>("");
  const [activePreset, setActivePreset] = useState<string>("ALL");
  const [privateMode, setPrivateMode] = useState<boolean>(false);
  const [flowExpanded, setFlowExpanded] = useState<boolean>(false);
  const [selectedRibbonId, setSelectedRibbonId] = useState<string | null>(null);
  const [scrubIndex, setScrubIndex] = useState<number | null>(null);

  const [report, setReport] = useState<NetWorthReport | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Reset dates cleanly when switching fixture mode
  const handleModeChange = (nextMode: "success" | "failure") => {
    setMode(nextMode);
    setStartDate("");
    setAsOfDate("");
    setActivePreset("ALL");
    setSelectedRibbonId(null);
    setScrubIndex(null);
  };

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchNetWorthFixture(
      {
        mode,
        startDate: startDate || undefined,
        asOfDate: asOfDate || undefined,
      },
      controller.signal
    )
      .then((data) => {
        setReport(data);
        setScrubIndex(data.series.length > 0 ? data.series.length - 1 : null);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if ((err as { name?: string })?.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load net worth data.");
        setLoading(false);
      });
    return () => controller.abort();
  }, [mode, startDate, asOfDate]);

  const handlePreset = (preset: string) => {
    if (!report) return;
    const effAsOf = asOfDate || report.available_dates[report.available_dates.length - 1];
    const nextStart = computePresetStart(report.available_dates, effAsOf, preset);
    setActivePreset(preset);
    setStartDate(nextStart);
  };

  const chartSeries = report?.series ?? [];
  const inspectedPoint =
    chartSeries.length > 0
      ? chartSeries[
          Math.min(
            chartSeries.length - 1,
            Math.max(0, scrubIndex ?? chartSeries.length - 1)
          )
        ]
      : null;

  const sankeyBands = useMemo(
    () => (report ? buildSankeyGeometry(report, 232, 14) : []),
    [report]
  );

  const selectedRibbon = useMemo(() => {
    if (!report || !selectedRibbonId) return null;
    return report.flow.ribbons.find((r) => r.ribbon_id === selectedRibbonId) ?? null;
  }, [report, selectedRibbonId]);

  // SVG area chart geometry
  const chartW = 720;
  const chartH = 220;
  const padL = 16;
  const padR = 16;
  const padT = 18;
  const padB = 26;
  const innerW = chartW - padL - padR;
  const innerH = chartH - padT - padB;

  let linePath = "";
  let areaPath = "";
  let minEq = 0;
  let maxEq = 1;
  let dotX = padL;
  let dotY = padT + innerH;

  if (chartSeries.length > 0) {
    const vals = chartSeries.map((p) => p.equity_inr);
    minEq = Math.min(...vals);
    maxEq = Math.max(...vals);
    const span = Math.max(1, maxEq - minEq);
    const coords = chartSeries.map((p, i) => {
      const x =
        chartSeries.length === 1
          ? padL + innerW / 2
          : padL + (i / (chartSeries.length - 1)) * innerW;
      const y = padT + innerH - ((p.equity_inr - minEq) / span) * innerH;
      return { x, y };
    });
    linePath = coords.map((c, i) => `${i === 0 ? "M" : "L"} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(" ");
    areaPath = `${linePath} L ${coords[coords.length - 1].x.toFixed(1)} ${(padT + innerH).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(padT + innerH).toFixed(1)} Z`;
    const activeIdx = Math.min(coords.length - 1, Math.max(0, scrubIndex ?? coords.length - 1));
    dotX = coords[activeIdx].x;
    dotY = coords[activeIdx].y;
  }

  return (
    <div id="receipt-panel" role="tabpanel" aria-labelledby="tab-networth" className="grid-stack">
      <section className="card" aria-labelledby="networth-heading">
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
            <h2 id="networth-heading" style={{ margin: 0 }}>
              Net Worth, Flow &amp; Income
            </h2>
            <p className="muted" style={{ margin: "0.25rem 0 0", fontSize: "0.9rem" }}>
              Causally sliced equity history, expandable holding-to-sector-to-net-worth Sankey,
              and reconciled dividend income separate from realized trade gains.
            </p>
          </div>

          <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", alignItems: "center" }}>
            <label style={{ display: "flex", alignItems: "center", gap: "0.4rem", fontSize: "0.875rem" }}>
              <span>Example</span>
              <select
                aria-label="Net worth fixture mode"
                value={mode}
                onChange={(e) => handleModeChange(e.target.value as "success" | "failure")}
              >
                <option value="success">90-session reconciled history</option>
                <option value="failure">Short history &amp; unavailable income</option>
              </select>
            </label>

            <button
              type="button"
              className={`nav-tab ${privateMode ? "is-active" : ""}`}
              aria-pressed={privateMode}
              onClick={() => setPrivateMode((prev) => !prev)}
            >
              {privateMode ? <Eye size={16} /> : <EyeOff size={16} />}
              {privateMode ? "Show amounts" : "Hide amounts"}
            </button>
          </div>
        </div>

        {/* Accessible date range controls */}
        {report ? (
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              alignItems: "center",
              justifyContent: "space-between",
              gap: "0.75rem",
              padding: "0.75rem",
              borderRadius: "10px",
              background: "rgba(176, 139, 62, 0.06)",
              marginBottom: "1rem",
            }}
          >
            <OptionBar aria-label="Date range presets">
              {report.available_range_presets.map((preset) => (
                <button
                  key={preset}
                  type="button"
                  aria-pressed={activePreset === preset}
                  onClick={() => handlePreset(preset)}
                >
                  {preset}
                </button>
              ))}
            </OptionBar>

            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.75rem", alignItems: "center", fontSize: "0.85rem" }}>
              <label style={{ display: "flex", alignItems: "center", gap: "0.35rem" }}>
                <span>Start:</span>
                <input
                  type="date"
                  aria-label="Start date"
                  value={startDate || report.start_date}
                  min={report.available_dates[0]}
                  max={asOfDate || report.available_dates[report.available_dates.length - 1]}
                  onChange={(e) => {
                    setActivePreset("CUSTOM");
                    setStartDate(e.target.value);
                  }}
                />
              </label>
              <label style={{ display: "flex", alignItems: "center", gap: "0.35rem" }}>
                <span>As of:</span>
                <input
                  type="date"
                  aria-label="As-of date"
                  value={asOfDate || report.as_of_date}
                  min={startDate || report.available_dates[0]}
                  max={report.available_dates[report.available_dates.length - 1]}
                  onChange={(e) => {
                    setActivePreset("CUSTOM");
                    setAsOfDate(e.target.value);
                  }}
                />
              </label>
            </div>
          </div>
        ) : null}

        {loading ? (
          <StatePanel
            kind="loading"
            title="Loading net worth history"
            message="Fetching causally sliced equity, flow reconciliation, and income records…"
          />
        ) : null}
        {!loading && error ? (
          <StatePanel kind="error" title="Net worth unavailable" message={error} />
        ) : null}
        {!loading && !error && !report ? (
          <StatePanel kind="empty" title="No net worth data" message="No report returned for this selection." />
        ) : null}

        {!loading && !error && report ? (
          <>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.45rem", marginBottom: "1rem" }}>
              <span className="pill warn">{report.partition}</span>
              <span className="pill ok">AS OF {report.as_of_date}</span>
              <span className={`pill ${report.flow.reconciled ? "ok" : "bad"}`}>
                FLOW {report.flow.reconciled ? "RECONCILED" : "MISMATCH"}
              </span>
              <span className={`pill ${incomePillClass(report.income.availability_status)}`}>
                INCOME: {report.income.availability_status}
              </span>
              {privateMode ? <span className="pill warn">PRIVACY MASK ON</span> : null}
            </div>

            {/* KPI Strip */}
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))",
                gap: "0.75rem",
                marginBottom: "1.25rem",
              }}
            >
              <div className="card" style={{ padding: "0.85rem", margin: 0 }}>
                <div className="muted" style={{ fontSize: "0.8rem" }}>Net Worth (No Debt)</div>
                <div style={{ fontSize: "1.25rem", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                  {fmtInr(report.current_equity_inr, privateMode)}
                </div>
                <div className="muted" style={{ fontSize: "0.78rem" }}>
                  {report.selected_holdings.length} holding(s)
                </div>
              </div>
              <div className="card" style={{ padding: "0.85rem", margin: 0 }}>
                <div className="muted" style={{ fontSize: "0.8rem" }}>Invested Value</div>
                <div style={{ fontSize: "1.15rem", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                  {fmtInr(report.current_invested_inr, privateMode)}
                </div>
              </div>
              <div className="card" style={{ padding: "0.85rem", margin: 0 }}>
                <div className="muted" style={{ fontSize: "0.8rem" }}>Cash Reserve</div>
                <div style={{ fontSize: "1.15rem", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                  {fmtInr(report.current_cash_inr, privateMode)}
                </div>
              </div>
              <div className="card" style={{ padding: "0.85rem", margin: 0 }}>
                <div className="muted" style={{ fontSize: "0.8rem" }}>Period Change</div>
                <div style={{ fontSize: "1.15rem", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                  {fmtSignedInr(report.period_change_inr, privateMode)}
                </div>
                <div className="muted" style={{ fontSize: "0.78rem", fontVariantNumeric: "tabular-nums" }}>
                  {fmtPct(report.period_change_pct, true)}
                </div>
              </div>
            </div>

            {/* Area Chart + Keyboard Scrubber */}
            <h3 style={{ margin: "0 0 0.5rem" }}>Equity History Area Chart</h3>
            <div style={{ border: "1px solid var(--border, #e5e1d8)", borderRadius: "10px", padding: "0.75rem", background: "#fff", marginBottom: "1rem" }}>
              <svg
                viewBox={`0 0 ${chartW} ${chartH}`}
                width="100%"
                height="220"
                role="img"
                aria-label={`Net worth equity curve from ${report.start_date} to ${report.as_of_date}`}
                style={{ display: "block" }}
              >
                <defs>
                  <linearGradient id="nw-area-fill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#b08b3e" stopOpacity="0.28" />
                    <stop offset="100%" stopColor="#b08b3e" stopOpacity="0.02" />
                  </linearGradient>
                </defs>
                {areaPath ? <path d={areaPath} fill="url(#nw-area-fill)" /> : null}
                {linePath ? (
                  <path d={linePath} fill="none" stroke="#b08b3e" strokeWidth="2.2" strokeLinejoin="round" />
                ) : null}
                <line x1={dotX} y1={padT} x2={dotX} y2={padT + innerH} stroke="#526478" strokeDasharray="3 3" strokeWidth="1" />
                <circle cx={dotX} cy={dotY} r="4.5" fill="#b08b3e" stroke="#fff" strokeWidth="1.5" />
                <text x={padL} y={chartH - 6} fontSize="11" fill="#526478">
                  {report.start_date}
                </text>
                <text x={chartW - padR} y={chartH - 6} fontSize="11" fill="#526478" textAnchor="end">
                  {report.as_of_date}
                </text>
              </svg>

              {chartSeries.length > 1 ? (
                <div style={{ marginTop: "0.5rem" }}>
                  <label htmlFor="nw-scrubber" style={{ display: "flex", justifyContent: "space-between", fontSize: "0.82rem", marginBottom: "0.25rem" }}>
                    <span>Inspect session ({inspectedPoint?.session_date}):</span>
                    <span style={{ fontVariantNumeric: "tabular-nums" }}>
                      Equity {fmtInr(inspectedPoint?.equity_inr ?? null, privateMode)} ·
                      Velocity{" "}
                      {inspectedPoint?.velocity_inr_per_day !== null && inspectedPoint?.velocity_inr_per_day !== undefined
                        ? `${fmtSignedInr(inspectedPoint.velocity_inr_per_day, privateMode)}/day`
                        : "Unsupported"}{" "}
                      · Momentum {fmtPct(inspectedPoint?.momentum_pct ?? null, true)}
                    </span>
                  </label>
                  <input
                    id="nw-scrubber"
                    type="range"
                    min={0}
                    max={chartSeries.length - 1}
                    value={Math.min(chartSeries.length - 1, Math.max(0, scrubIndex ?? chartSeries.length - 1))}
                    onChange={(e) => setScrubIndex(Number(e.target.value))}
                    aria-label="Scrub net worth session date"
                    style={{ width: "100%" }}
                  />
                </div>
              ) : null}
            </div>

            {/* Prior-window comparison & indicators */}
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))",
                gap: "0.75rem",
                marginBottom: "1.25rem",
              }}
            >
              <div className="card" style={{ padding: "0.85rem", margin: 0 }}>
                <div style={{ fontWeight: 600, marginBottom: "0.25rem", fontSize: "0.9rem" }}>
                  Prior-Window Comparison ({report.prior_comparison.window_label})
                </div>
                {report.prior_comparison.supported ? (
                  <div style={{ fontSize: "0.86rem", fontVariantNumeric: "tabular-nums" }}>
                    Current: {fmtSignedInr(report.prior_comparison.current_change_inr, privateMode)} (
                    {fmtPct(report.prior_comparison.current_change_pct, true)})
                    <br />
                    Prior ({report.prior_comparison.prior_start} → {report.prior_comparison.prior_end}):{" "}
                    {fmtSignedInr(report.prior_comparison.prior_change_inr, privateMode)} (
                    {fmtPct(report.prior_comparison.prior_change_pct, true)})
                    <br />
                    Delta: {fmtSignedInr(report.prior_comparison.delta_change_inr, privateMode)} (
                    {fmtPct(report.prior_comparison.delta_change_pct, true)})
                  </div>
                ) : (
                  <div className="muted" style={{ fontSize: "0.85rem" }}>
                    <strong>Unsupported:</strong> {report.prior_comparison.note}
                  </div>
                )}
              </div>
              <div className="card" style={{ padding: "0.85rem", margin: 0 }}>
                <div style={{ fontWeight: 600, marginBottom: "0.25rem", fontSize: "0.9rem" }}>
                  Indicator Support
                </div>
                <div style={{ fontSize: "0.86rem" }}>
                  5-session velocity:{" "}
                  <strong>{report.velocity_supported ? "Supported" : "Unsupported (short window)"}</strong>
                  <br />
                  20-session momentum:{" "}
                  <strong>{report.momentum_supported ? "Supported" : "Unsupported (short window)"}</strong>
                </div>
              </div>
            </div>

            {/* Holdings as of date */}
            <h3 style={{ margin: "0 0 0.5rem" }}>Holdings as of {report.as_of_date}</h3>
            <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
              <table className="data-table" aria-label={`Holdings as of ${report.as_of_date}`}>
                <thead>
                  <tr>
                    <th>Symbol</th>
                    <th>Sector</th>
                    <th style={{ textAlign: "right" }}>Qty</th>
                    <th style={{ textAlign: "right" }}>Price</th>
                    <th style={{ textAlign: "right" }}>Value</th>
                    <th style={{ textAlign: "right" }}>Weight</th>
                  </tr>
                </thead>
                <tbody>
                  {report.selected_holdings.map((h) => (
                    <tr key={h.symbol}>
                      <td><strong>{h.symbol}</strong></td>
                      <td>{h.sector}</td>
                      <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{h.quantity}</td>
                      <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                        {fmtInr(h.market_price_inr, privateMode)}
                      </td>
                      <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                        {fmtInr(h.market_value_inr, privateMode)}
                      </td>
                      <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                        {(h.weight * 100).toFixed(2)}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Net Worth Flow Composition Bar & Expandable Sankey */}
            <h3 style={{ margin: "0 0 0.5rem" }}>Net Worth Flow · Holding → Sector → Total Equity</h3>
            <button
              type="button"
              onClick={() => setFlowExpanded((prev) => !prev)}
              aria-expanded={flowExpanded}
              aria-controls="networth-flow-panel"
              style={{
                width: "100%",
                padding: 0,
                border: "1px solid var(--border, #e5e1d8)",
                borderRadius: "10px",
                overflow: "hidden",
                background: "transparent",
                cursor: "pointer",
                marginBottom: "0.5rem",
                textAlign: "left",
              }}
            >
              <div style={{ display: "flex", height: "28px", width: "100%" }}>
                {report.flow.ribbons.map((r) => (
                  <div
                    key={r.ribbon_id}
                    title={`${r.label}: ${(r.weight_of_total * 100).toFixed(1)}%`}
                    style={{
                      width: `${Math.max(1, r.weight_of_total * 100)}%`,
                      background: SECTOR_COLORS[r.sector] ?? SECTOR_COLORS.Other,
                      opacity: selectedRibbonId && selectedRibbonId !== r.ribbon_id ? 0.35 : 0.92,
                      borderRight: "1px solid rgba(255,255,255,0.65)",
                    }}
                  />
                ))}
              </div>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: "0.45rem 0.75rem",
                  background: "#fff",
                  fontSize: "0.84rem",
                }}
              >
                <span>
                  {flowExpanded ? "Hide proportional Sankey flow" : "Expand proportional Sankey flow"} <ChevronDown size={15} className="disclosure-arrow" />
                </span>
                <span style={{ fontVariantNumeric: "tabular-nums" }}>
                  Total Assets = Net Worth: {fmtInr(report.flow.net_worth_inr, privateMode)}
                </span>
              </div>
            </button>

            {flowExpanded ? (
              <div id="networth-flow-panel" style={{ marginBottom: "1.25rem" }}>
                <div style={{ border: "1px solid var(--border, #e5e1d8)", borderRadius: "10px", padding: "0.75rem", background: "#fff", marginBottom: "0.75rem", overflowX: "auto" }}>
                  <svg
                    viewBox="0 0 720 260"
                    width="100%"
                    height="240"
                    role="img"
                    aria-label="Proportional Sankey flow from holdings and cash through sectors to total assets and net worth"
                    style={{ minWidth: "520px", display: "block" }}
                  >
                    {/* Column labels */}
                    <text x="16" y="10" fontSize="10.5" fill="#526478" fontWeight="600">HOLDING / CASH</text>
                    <text x="235" y="10" fontSize="10.5" fill="#526478" fontWeight="600">SECTOR</text>
                    <text x="460" y="10" fontSize="10.5" fill="#526478" fontWeight="600">TOTAL ASSETS</text>
                    <text x="640" y="10" fontSize="10.5" fill="#526478" fontWeight="600">NET WORTH</text>

                    {sankeyBands.map((b) => {
                      const isSel = selectedRibbonId === b.ribbon.ribbon_id;
                      const opacity = selectedRibbonId ? (isSel ? 0.85 : 0.16) : 0.48;
                      return (
                        <g
                          key={b.ribbon.ribbon_id}
                          onClick={() => setSelectedRibbonId(isSel ? null : b.ribbon.ribbon_id)}
                          style={{ cursor: "pointer" }}
                        >
                          <path d={cubicPath(120, b.y0 + 12, b.h0, 230, b.y1 + 12, b.h1)} fill={b.color} opacity={opacity} />
                          <path d={cubicPath(260, b.y1 + 12, b.h1, 460, b.y2 + 12, b.h2)} fill={b.color} opacity={opacity} />
                          <path d={cubicPath(490, b.y2 + 12, b.h2, 635, b.y3 + 12, b.h3)} fill={b.color} opacity={opacity} />
                          <rect x="16" y={b.y0 + 12} width="104" height={b.h0} rx="3" fill={b.color} opacity={isSel ? 1 : 0.88} />
                          <text x="22" y={b.y0 + 12 + b.h0 / 2 + 4} fontSize="10.5" fill="#fff" fontWeight="600">
                            {b.ribbon.symbol}
                          </text>
                          <rect x="230" y={b.y1 + 12} width="30" height={b.h1} fill={b.color} opacity={0.9} />
                          <rect x="460" y={b.y2 + 12} width="30" height={b.h2} fill="#4f7c66" opacity={0.85} />
                          <rect x="635" y={b.y3 + 12} width="68" height={b.h3} fill="#2c2a29" opacity={0.88} />
                        </g>
                      );
                    })}
                  </svg>
                </div>

                {selectedRibbon ? (
                  <div
                    role="status"
                    style={{
                      padding: "0.7rem 0.9rem",
                      borderRadius: "8px",
                      border: `2px solid ${SECTOR_COLORS[selectedRibbon.sector] ?? "#b08b3e"}`,
                      background: "#fff",
                      marginBottom: "0.75rem",
                      fontSize: "0.88rem",
                    }}
                  >
                    <strong>Selected ribbon:</strong> {selectedRibbon.label} → {selectedRibbon.sector} → Total Assets → Net Worth ·{" "}
                    <span style={{ fontVariantNumeric: "tabular-nums" }}>
                      {fmtInr(selectedRibbon.amount_inr, privateMode)} ({(selectedRibbon.weight_of_total * 100).toFixed(2)}%)
                    </span>
                  </div>
                ) : null}

                {/* Accessible equivalent table */}
                <div style={{ overflowX: "auto" }}>
                  <table className="data-table" aria-label="Accessible net worth flow reconciliation table">
                    <thead>
                      <tr>
                        <th>Select Ribbon</th>
                        <th>Sector</th>
                        <th>Category</th>
                        <th style={{ textAlign: "right" }}>Amount</th>
                        <th style={{ textAlign: "right" }}>Weight</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.flow.ribbons.map((r) => {
                        const isSel = selectedRibbonId === r.ribbon_id;
                        return (
                          <tr key={r.ribbon_id} style={{ background: isSel ? "rgba(176,139,62,0.12)" : undefined }}>
                            <td>
                              <button
                                type="button"
                                className={`nav-tab ${isSel ? "is-active" : ""}`}
                                aria-pressed={isSel}
                                onClick={() => setSelectedRibbonId(isSel ? null : r.ribbon_id)}
                              >
                                {r.label}
                              </button>
                            </td>
                            <td>{r.sector}</td>
                            <td>{r.category}</td>
                            <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                              {fmtInr(r.amount_inr, privateMode)}
                            </td>
                            <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                              {(r.weight_of_total * 100).toFixed(2)}%
                            </td>
                          </tr>
                        );
                      })}
                      <tr style={{ fontWeight: 600 }}>
                        <td colSpan={3}>Total Assets = Net Worth (Liabilities: {fmtInr(report.flow.total_liabilities_inr, privateMode)})</td>
                        <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                          {fmtInr(report.flow.net_worth_inr, privateMode)}
                        </td>
                        <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>100.00%</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </div>
            ) : null}

            {/* Dividend Income Section */}
            <h3 style={{ margin: "0 0 0.5rem" }}>Dividend Income (Separate from Realized Gains)</h3>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.45rem", marginBottom: "0.75rem" }}>
              <span className="pill ok">
                {report.income.double_count_prevented ? "DOUBLE-COUNT PREVENTED" : "CHECK REQUIRED"}
              </span>
              <span className={`pill ${report.income.reconciled_to_source_rows ? "ok" : "bad"}`}>
                {report.income.reconciled_to_source_rows ? "SOURCE ROWS RECONCILED" : "RECONCILIATION ERROR"}
              </span>
            </div>

            {report.income.unavailable_reason ? (
              <div className="pill bad" style={{ display: "inline-block", marginBottom: "0.75rem", whiteSpace: "normal" }}>
                {report.income.unavailable_reason}
              </div>
            ) : null}

            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
                gap: "0.75rem",
                marginBottom: "1rem",
              }}
            >
              <div className="card" style={{ padding: "0.85rem", margin: 0 }}>
                <div className="muted" style={{ fontSize: "0.8rem" }}>Total Dividend Income</div>
                <div style={{ fontSize: "1.18rem", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                  {fmtInr(report.income.total_dividends_inr, privateMode, "Unavailable (not zero)")}
                </div>
              </div>
              <div className="card" style={{ padding: "0.85rem", margin: 0 }}>
                <div className="muted" style={{ fontSize: "0.8rem" }}>Realized Trade Gains (Separate)</div>
                <div style={{ fontSize: "1.18rem", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
                  {fmtSignedInr(report.income.total_realized_gains_inr, privateMode)}
                </div>
              </div>
            </div>

            <div style={{ overflowX: "auto", marginBottom: "1rem" }}>
              <table className="data-table" aria-label="Monthly dividend income and separate realized gains">
                <thead>
                  <tr>
                    <th>Month</th>
                    <th>Status</th>
                    <th style={{ textAlign: "right" }}>Dividend Income</th>
                    <th style={{ textAlign: "right" }}>Realized Gains (Separate)</th>
                    <th>Note</th>
                  </tr>
                </thead>
                <tbody>
                  {report.income.by_month.map((m) => (
                    <tr key={m.year_month}>
                      <td><strong>{m.year_month}</strong></td>
                      <td>
                        <span className={`pill ${incomePillClass(m.status)}`}>{m.status}</span>
                      </td>
                      <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                        {m.status === "UNAVAILABLE"
                          ? "Unavailable"
                          : fmtInr(m.dividend_net_inr, privateMode)}
                      </td>
                      <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                        {fmtSignedInr(m.realized_gain_inr, privateMode)}
                      </td>
                      <td className="muted" style={{ fontSize: "0.82rem" }}>{m.note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <h4 style={{ margin: "0 0 0.4rem" }}>By Holding</h4>
            <div style={{ overflowX: "auto", marginBottom: "1rem" }}>
              <table className="data-table" aria-label="Dividend income by holding">
                <thead>
                  <tr>
                    <th>Symbol</th>
                    <th>Sector</th>
                    <th>Status</th>
                    <th style={{ textAlign: "right" }}>Dividends</th>
                    <th style={{ textAlign: "right" }}>Realized Gains (Separate)</th>
                  </tr>
                </thead>
                <tbody>
                  {report.income.by_holding.map((h) => (
                    <tr key={h.symbol}>
                      <td><strong>{h.symbol}</strong></td>
                      <td>{h.sector}</td>
                      <td>
                        <span className={`pill ${incomePillClass(h.status)}`}>{h.status}</span>
                      </td>
                      <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                        {h.status === "UNAVAILABLE"
                          ? "Unavailable"
                          : fmtInr(h.dividend_net_inr, privateMode)}
                      </td>
                      <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                        {fmtSignedInr(h.realized_gain_inr, privateMode)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {report.income.source_rows.length > 0 ? (
              <>
                <h4 style={{ margin: "0 0 0.4rem" }}>Reconciled Dividend Source Rows</h4>
                <div style={{ overflowX: "auto" }}>
                  <table className="data-table" aria-label="Dividend source rows for reconciliation">
                    <thead>
                      <tr>
                        <th>Date</th>
                        <th>Symbol</th>
                        <th style={{ textAlign: "right" }}>Shares</th>
                        <th style={{ textAlign: "right" }}>DPS</th>
                        <th style={{ textAlign: "right" }}>Gross</th>
                        <th style={{ textAlign: "right" }}>Withholding</th>
                        <th style={{ textAlign: "right" }}>Net</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.income.source_rows.map((row) => (
                        <tr key={row.distribution_id}>
                          <td>{row.session_date}</td>
                          <td><strong>{row.symbol}</strong></td>
                          <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{row.shares_entitled}</td>
                          <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                            {fmtInr(row.dividend_per_share_inr, privateMode)}
                          </td>
                          <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                            {fmtInr(row.gross_amount_inr, privateMode)}
                          </td>
                          <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                            {fmtInr(row.withholding_inr, privateMode)}
                          </td>
                          <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                            {fmtInr(row.net_amount_inr, privateMode)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            ) : null}
          </>
        ) : null}
      </section>
    </div>
  );
}
