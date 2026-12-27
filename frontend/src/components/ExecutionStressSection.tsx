import { useCallback, useEffect, useState } from "react";
import { ApiError, fetchStressFixture } from "../api";
import type { ExecutionStressReport } from "../types";
import { StatePanel } from "./StatePanel";

function fmtInr(v: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(v);
}

function fmtPct(v: number): string {
  return `${(v * 100).toFixed(2)}%`;
}

export function ExecutionStressSection() {
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [report, setReport] = useState<ExecutionStressReport | null>(null);
  const [selectedScenarioId, setSelectedScenarioId] = useState<string>("LOW_PARTICIPATION");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback((selectedMode: "success" | "failure") => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchStressFixture(selectedMode, controller.signal)
      .then((rep) => {
        setReport(rep);
        if (rep.scenarios.length > 0) {
          setSelectedScenarioId("LOW_PARTICIPATION");
        }
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setReport(null);
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load execution stress matrix."
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    return loadData(mode);
  }, [mode, loadData]);

  const activeScenario =
    report?.scenarios.find((s) => s.scenario_id === selectedScenarioId) ??
    report?.scenarios[0] ??
    null;

  return (
    <section className="card" aria-labelledby="exec-stress-heading">
      <div className="section-head">
        <div>
          <p className="eyebrow">STR-013 · Q19 &amp; Q20</p>
          <h2 id="exec-stress-heading">
            Execution Stress Matrix &amp; Fill Cost Audit
          </h2>
        </div>
        <div
          style={{
            display: "flex",
            gap: "0.75rem",
            flexWrap: "wrap",
            alignItems: "center",
          }}
        >
          <label htmlFor="stress-mode" className="eyebrow">
            Fixture
          </label>
          <select
            id="stress-mode"
            className="run-select"
            value={mode}
            onChange={(e) => setMode(e.target.value as "success" | "failure")}
          >
            <option value="success">Success · 6-Scenario Matrix (RELIANCE)</option>
            <option value="failure">Failure · Illiquid Cancel &amp; Dual-Touch</option>
          </select>
        </div>
      </div>

      {loading ? (
        <StatePanel
          kind="loading"
          title="Running execution stress matrix"
          message="Auditing dated per-side fee components, lagged-volume participation caps, and stress deltas."
        />
      ) : error ? (
        <StatePanel
          kind="error"
          title="Execution stress unavailable"
          message={error}
          actionLabel="Retry"
          onAction={() => loadData(mode)}
        />
      ) : report ? (
        <>
          <p className="muted" style={{ marginBottom: "0.75rem" }}>
            Report <strong>{report.report_id}</strong> · {report.symbol} ·{" "}
            {report.cost_schedule.schedule_id} (eff. {report.cost_schedule.effective_date}) ·{" "}
            <span className={`pill ${report.isolation_verified ? "ok" : "bad"}`}>
              {report.isolation_verified ? "ISOLATED" : "NOT ISOLATED"}
            </span>{" "}
            <span className="pill warn">DAILY-BAR APPROX</span>
          </p>

          {report.failure_flags.length > 0 ? (
            <div
              role="status"
              style={{
                display: "flex",
                gap: "0.5rem",
                flexWrap: "wrap",
                marginBottom: "1rem",
              }}
            >
              {report.failure_flags.map((flag) => (
                <span key={flag} className="pill bad">
                  {flag}
                </span>
              ))}
            </div>
          ) : null}

          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Scenario</th>
                  <th>Changed Assumption</th>
                  <th>Filled</th>
                  <th>Unfilled</th>
                  <th>Fees</th>
                  <th>Slippage</th>
                  <th>Net PnL</th>
                  <th>Δ vs Base</th>
                  <th>Max DD</th>
                  <th>Breaches</th>
                </tr>
              </thead>
              <tbody>
                {report.scenarios.map((s) => (
                  <tr
                    key={s.scenario_id}
                    aria-selected={activeScenario?.scenario_id === s.scenario_id}
                  >
                    <td>
                      <button
                        type="button"
                        className="nav-tab"
                        style={{
                          padding: "0.2rem 0.4rem",
                          fontWeight:
                            activeScenario?.scenario_id === s.scenario_id ? 700 : 500,
                        }}
                        onClick={() => setSelectedScenarioId(s.scenario_id)}
                      >
                        {s.label}
                      </button>
                    </td>
                    <td className="muted">{s.changed_assumption}</td>
                    <td className="num">
                      {s.filled_qty}/{s.requested_qty}
                    </td>
                    <td className="num">{s.unfilled_qty}</td>
                    <td className="num">{fmtInr(s.total_fees_inr)}</td>
                    <td className="num">{fmtInr(s.total_slippage_inr)}</td>
                    <td className="num">{fmtInr(s.net_pnl_inr)}</td>
                    <td className="num">{fmtInr(s.delta_net_pnl_vs_base_inr)}</td>
                    <td className="num">{fmtPct(s.max_drawdown_pct)}</td>
                    <td className="num">{s.breaches_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {activeScenario ? (
            <div>
              <h3 style={{ marginBottom: "0.5rem" }}>
                Fill &amp; Cost Breakdown · {activeScenario.label}
              </h3>
              <div style={{ overflowX: "auto" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Order / Side</th>
                      <th>Status</th>
                      <th>Lagged Vol</th>
                      <th>Filled</th>
                      <th>Exec Price</th>
                      <th>Brokerage</th>
                      <th>STT</th>
                      <th>Exch+SEBI</th>
                      <th>Stamp</th>
                      <th>GST</th>
                      <th>Total Fees</th>
                      <th>Slippage</th>
                    </tr>
                  </thead>
                  <tbody>
                    {activeScenario.fills.map((f) => {
                      const c = f.cost_breakdown;
                      return (
                        <tr key={f.order_id}>
                          <td>
                            <strong>{f.side}</strong>{" "}
                            <span className="muted">({f.execution_date})</span>
                            {f.dual_touch_ambiguous ? (
                              <div>
                                <span className="pill bad">{f.barrier_resolution}</span>
                              </div>
                            ) : null}
                          </td>
                          <td>
                            <span
                              className={`pill ${
                                f.status === "CANCELLED"
                                  ? "bad"
                                  : f.status === "PARTIAL" || f.status === "DELAYED"
                                  ? "warn"
                                  : "ok"
                              }`}
                            >
                              {f.status}
                            </span>
                          </td>
                          <td className="num">{f.lagged_volume.toLocaleString("en-IN")}</td>
                          <td className="num">
                            {f.filled_qty}/{f.requested_qty}
                          </td>
                          <td className="num">{c ? fmtInr(c.execution_price_inr) : "—"}</td>
                          <td className="num">{c ? fmtInr(c.brokerage_inr) : "—"}</td>
                          <td className="num">{c ? fmtInr(c.stt_inr) : "—"}</td>
                          <td className="num">
                            {c ? fmtInr(c.exchange_txn_inr + c.sebi_fee_inr) : "—"}
                          </td>
                          <td className="num">{c ? fmtInr(c.stamp_duty_inr) : "—"}</td>
                          <td className="num">{c ? fmtInr(c.gst_inr) : "—"}</td>
                          <td className="num">{c ? fmtInr(c.total_fees_inr) : "—"}</td>
                          <td className="num">{c ? fmtInr(c.slippage_cost_inr) : "—"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <p className="muted" style={{ marginTop: "0.5rem", fontSize: "0.85rem" }}>
                Source: {report.cost_schedule.source_label}. Stamp duty applies on BUY only;
                18% GST applies strictly to brokerage + exchange txn + SEBI turnover (never STT or stamp duty).
              </p>
            </div>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
