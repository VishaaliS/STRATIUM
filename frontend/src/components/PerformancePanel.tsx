import { Compare } from "./Insights";
import { Flow } from "./Visuals";
import { offline } from "../offline";
import { useCallback, useEffect, useState } from "react";
import { ApiError, fetchPerformanceFixture } from "../api";
import { run, Curve, Months } from "./Dashboard";
import type { E0E1ComparisonReport } from "../types";
import { StatePanel } from "./StatePanel";

function formatInr(value: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(value);
}

function formatPct(value: number | null): string {
  if (value === null) return "N/A";
  return `${(value * 100).toFixed(2)}%`;
}

export function PerformancePanel() {
  const [mode, setMode] = useState<"e0e1" | "fixture">("e0e1");
  const [report, setReport] = useState<E0E1ComparisonReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadReport = useCallback((selected: "e0e1" | "fixture") => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    const req =
      selected === "fixture"
        ? fetchPerformanceFixture(controller.signal)
        : Promise.resolve(run);

    req
      .then((res) => setReport(res))
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setReport(null);
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load performance comparison report.",
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, []);

  useEffect(() => {
    return loadReport(mode);
  }, [mode, loadReport]);

  if (loading) {
    return (
      <StatePanel
        kind="loading"
        title="Computing E1 vs E0 comparison"
        message="Aligning portfolio equity curve, costs, monthly returns and drawdown episode against NIFTY 50."
      />
    );
  }

  return (
    <div
      id="receipt-panel"
      role="tabpanel"
      aria-labelledby="tab-performance"
      className="grid-stack"
    >
      <section className="card">
        <div className="section-head">
          <h2>E1 Portfolio vs E0 NIFTY 50</h2>
          <div
            style={{
              display: "flex",
              gap: "0.75rem",
              flexWrap: "wrap",
              alignItems: "center",
            }}
          >
            <label htmlFor="perf-mode" className="eyebrow">
              Dataset
            </label>
            <select
              id="perf-mode"
              className="run-select"
              value={mode}
              onChange={(e) => setMode(e.target.value as "e0e1" | "fixture")}
            >
              <option value="e0e1">E1 vs E0 (2020–2022, ≥2y)</option>
              {!offline && (
                <option value="fixture">Synthetic example · 9% drawdown</option>
              )}
            </select>
            {mode === "e0e1" ? (
              <a
                className="nav-tab"
                href={
                  "data:text/csv;charset=utf-8," +
                  encodeURIComponent(
                    [
                      Object.keys(run.monthly_rows[0]).join(","),
                      ...run.monthly_rows.map((row) =>
                        Object.values(row).join(","),
                      ),
                    ].join("\n"),
                  )
                }
                download="stratium-e0-e1-monthly.csv"
              >
                Export CSV
              </a>
            ) : null}
          </div>
        </div>

        {error ? (
          <StatePanel
            kind="error"
            title="Report unavailable"
            message={error}
            actionLabel="Retry"
            onAction={() => loadReport(mode)}
          />
        ) : report ? (
          <>
            <p>
              Monthly target {formatPct(report.target_return_monthly)} ·{" "}
              {report.target_hits} of {report.total_months} months reached it ·
              Total costs {formatInr(report.total_costs_inr)}
            </p>
            <details className="chartdetails">
              <summary>Report dates and reconciliation</summary>
              <p>
                {report.report_name} · {report.start_date} → {report.end_date} (
                {report.aligned_sessions} aligned sessions · benchmark aligned:{" "}
                {report.benchmark_dates_aligned ? "YES" : "NO"} · cash
                reconciled: {report.cash_reconciled ? "YES" : "NO"})
              </p>
            </details>

            {mode === "e0e1" && (
              <div className="board">
                <Curve />
                <Months />
                <Flow />
                <p>
                  Shared calendar excludes {run.omitted.join(", ")} without a
                  cached index close. Strategy trailed NIFTY by{" "}
                  {formatPct(-run.excess_total_return)} of starting capital.
                  Fixed membership can introduce survivorship bias.
                </p>
              </div>
            )}
            <div className="kpi-grid" style={{ marginBottom: "1rem" }}>
              <div className="kpi">
                <span className="eyebrow">E1 Return (Net)</span>
                <strong className="num">
                  {formatPct(report.e1_total_return)}
                </strong>
              </div>
              <div className="kpi">
                <span className="eyebrow">E0 NIFTY Return</span>
                <strong className="num">
                  {formatPct(report.e0_total_return)}
                </strong>
              </div>
              <div className="kpi">
                <span className="eyebrow">Max Drawdown</span>
                <strong className="num">
                  {formatPct(report.drawdown_episode.max_drawdown)}
                </strong>
              </div>
              <div className="kpi">
                <span className="eyebrow">Win Rate / Sharpe</span>
                <strong className="num">
                  {formatPct(report.win_rate)} /{" "}
                  {report.sharpe_ratio !== null
                    ? report.sharpe_ratio.toFixed(2)
                    : "N/A"}
                </strong>
              </div>
            </div>

            <p className="muted" style={{ marginBottom: "1rem" }}>
              <strong>Drawdown Episode:</strong> Peak{" "}
              {report.drawdown_episode.peak_date} (
              {formatInr(report.drawdown_episode.peak_equity_inr)}) → Trough{" "}
              {report.drawdown_episode.trough_date} (
              {formatInr(report.drawdown_episode.trough_equity_inr)}) → Recovery{" "}
              {report.drawdown_episode.recovery_date ?? "Unrecovered"}
            </p>

            <h3 style={{ marginBottom: "0.5rem" }}>Annual Summary</h3>
            <Compare
              title="Yearly performance"
              labels={report.annual_rows.map((a) => String(a.year))}
              metrics={[
                {
                  label: "Portfolio",
                  values: report.annual_rows.map((a) => a.strategy_return),
                },
                {
                  label: "NIFTY 50",
                  values: report.annual_rows.map((a) => a.benchmark_return),
                },
                {
                  label: "Target hits",
                  unit: "count",
                  values: report.annual_rows.map((a) => a.target_hits),
                },
                {
                  label: "Fees",
                  unit: "money",
                  values: report.annual_rows.map((a) => a.costs_inr),
                },
              ]}
            />
            <details className="chartdetails">
              <summary>View detailed figures</summary>
              <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Year</th>
                      <th>Months</th>
                      <th>E1 Return</th>
                      <th>E0 Return</th>
                      <th>Excess</th>
                      <th>Target Hits</th>
                      <th>Realized Sales</th>
                      <th>Costs</th>
                      <th>Max DD</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.annual_rows.map((row) => (
                      <tr key={row.year}>
                        <td className="num">
                          <strong>{row.year}</strong>
                        </td>
                        <td className="num">
                          {row.complete_months}/{row.months_count} complete
                        </td>
                        <td className="num">
                          {formatPct(row.strategy_return)}
                        </td>
                        <td className="num">
                          {formatPct(row.benchmark_return)}
                        </td>
                        <td className="num">{formatPct(row.excess_return)}</td>
                        <td className="num">{row.target_hits}</td>
                        <td className="num">{row.realized_sales}</td>
                        <td className="num">{formatInr(row.costs_inr)}</td>
                        <td className="num">{formatPct(row.max_drawdown)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>

            <h3 style={{ marginBottom: "0.5rem" }}>Monthly Drill-Down</h3>
            <details className="chartdetails">
              <summary>View monthly ledger</summary>
              <div style={{ overflowX: "auto" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Month</th>
                      <th>Coverage</th>
                      <th>E1 Return</th>
                      <th>E0 Return</th>
                      <th>Target</th>
                      <th>Realized Sales</th>
                      <th>Costs</th>
                      <th>Net P&amp;L</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.monthly_rows.map((row) => (
                      <tr key={row.year_month}>
                        <td className="num">{row.year_month}</td>
                        <td>
                          {row.is_complete_month ? "Complete" : "Partial"}
                        </td>
                        <td className="num">
                          {formatPct(row.strategy_return)}
                        </td>
                        <td className="num">
                          {formatPct(row.benchmark_return)}
                        </td>
                        <td>
                          <span
                            className={`pill ${row.target_hit ? "ok" : "warn"}`}
                          >
                            {row.target_hit ? "HIT" : "MISS"}
                          </span>
                        </td>
                        <td className="num">{row.realized_sales}</td>
                        <td className="num">{formatInr(row.costs_inr)}</td>
                        <td className="num">{formatInr(row.net_pnl_inr)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          </>
        ) : null}
      </section>
    </div>
  );
}
