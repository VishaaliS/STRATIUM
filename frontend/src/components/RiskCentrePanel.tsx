import { useCallback, useEffect, useState } from "react";
import { ApiError, fetchRiskFixture } from "../api";
import type { RiskCentreReport } from "../types";
import { StatePanel } from "./StatePanel";

function fmtPct(v: number): string {
  return `${(v * 100).toFixed(1)}%`;
}

export function RiskCentrePanel() {
  const [mode, setMode] = useState<"veto" | "halt">("veto");
  const [report, setReport] = useState<RiskCentreReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback((selected: "veto" | "halt") => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchRiskFixture(selected, controller.signal)
      .then((res) => setReport(res))
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setReport(null);
        setError(
          err instanceof ApiError ? err.message : "Could not load Risk Centre report."
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    return load(mode);
  }, [mode, load]);

  if (loading) {
    return (
      <StatePanel
        kind="loading"
        title="Loading Risk Centre"
        message="Checking exposure limits, loss gates, defensive cash reserve, and pairwise correlation history."
      />
    );
  }

  return (
    <div
      id="receipt-panel"
      role="tabpanel"
      aria-labelledby="tab-risk"
      className="grid-stack"
    >
      <section className="card">
        <div className="section-head">
          <h2>Risk Centre · Portfolio Headroom &amp; Vetoes</h2>
          <div style={{ display: "flex", gap: "0.75rem", alignItems: "center", flexWrap: "wrap" }}>
            <label htmlFor="risk-mode" className="eyebrow">
              Scenario
            </label>
            <select
              id="risk-mode"
              className="run-select"
              value={mode}
              onChange={(e) => setMode(e.target.value as "veto" | "halt")}
            >
              <option value="veto">Sector Veto (34% vs 30%) &amp; Weekly Reset</option>
              <option value="halt">Drawdown Halt &amp; Missing Correlation</option>
            </select>
          </div>
        </div>

        {error ? (
          <StatePanel
            kind="error"
            title="Risk Centre unavailable"
            message={error}
            actionLabel="Retry"
            onAction={() => load(mode)}
          />
        ) : report ? (
          <>
            <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", marginBottom: "1rem" }}>
              <span className={`pill ${report.gate_state.permanently_halted ? "err" : "ok"}`}>
                {report.gate_state.permanently_halted ? "PERMANENT HALT" : "ACTIVE"}
              </span>
              <span className={`pill ${report.gate_state.defensive_cash_active ? "warn" : "ok"}`}>
                Defensive Cash: {fmtPct(report.gate_state.required_cash_reserve_pct)}
              </span>
              <span className="pill">
                Risk Multiplier: {report.gate_state.risk_multiplier.toFixed(2)}×
              </span>
              <span className="muted" style={{ fontSize: "0.85rem" }}>
                {report.report_id} · as of {report.as_of_date}
              </span>
            </div>

            <h3 style={{ marginBottom: "0.5rem" }}>Limit Headroom</h3>
            <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>Used / Projected</th>
                    <th>Limit</th>
                    <th>Headroom</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {report.headroom.map((h) => (
                    <tr key={h.metric}>
                      <td>
                        <strong>{h.metric}</strong>
                      </td>
                      <td className="num">{fmtPct(h.used_pct)}</td>
                      <td className="num">{fmtPct(h.limit_pct)}</td>
                      <td className="num">{fmtPct(h.headroom_pct)}</td>
                      <td>
                        <span
                          className={`pill ${
                            h.status === "BREACHED"
                              ? "err"
                              : h.status === "WARNING"
                              ? "warn"
                              : "ok"
                          }`}
                        >
                          {h.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <h3 style={{ marginBottom: "0.5rem" }}>Order Risk Checks (Before / After Exposure)</h3>
            <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Symbol</th>
                    <th>Sector</th>
                    <th>Outcome</th>
                    <th>Policy Rule</th>
                    <th>Sector (Before → After)</th>
                    <th>Headroom</th>
                    <th>Logged Match</th>
                  </tr>
                </thead>
                <tbody>
                  {report.order_checks.map((c) => (
                    <tr key={c.check_id}>
                      <td>
                        <strong>{c.symbol}</strong>
                        <div className="muted" style={{ fontSize: "0.8rem" }}>
                          {c.reason}
                        </div>
                      </td>
                      <td>{c.sector}</td>
                      <td>
                        <span
                          className={`pill ${
                            c.outcome === "VETOED"
                              ? "err"
                              : c.outcome === "CAPPED"
                              ? "warn"
                              : "ok"
                          }`}
                        >
                          {c.outcome}
                        </span>
                      </td>
                      <td>{c.policy_rule}</td>
                      <td className="num">
                        {fmtPct(c.before_sector_weight)} → {fmtPct(c.after_sector_weight)}
                      </td>
                      <td className="num">{fmtPct(c.remaining_headroom_pct)}</td>
                      <td>{c.logged_policy_agrees ? "AGREES" : "MISMATCH"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <h3 style={{ marginBottom: "0.5rem" }}>Loss Gate Events &amp; Resets</h3>
            <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Gate</th>
                    <th>Action</th>
                    <th>Multiplier</th>
                    <th>Detail</th>
                  </tr>
                </thead>
                <tbody>
                  {report.gate_state.events.map((ev, idx) => (
                    <tr key={`${ev.gate}-${ev.action}-${idx}`}>
                      <td>{ev.event_date}</td>
                      <td>{ev.gate}</td>
                      <td>
                        <span className={`pill ${ev.action === "TRIGGERED" ? "err" : "ok"}`}>
                          {ev.action}
                        </span>
                      </td>
                      <td className="num">{ev.risk_multiplier_after.toFixed(2)}×</td>
                      <td>{ev.note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <h3 style={{ marginBottom: "0.5rem" }}>Pairwise Correlation Context</h3>
            <div style={{ overflowX: "auto" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Pair</th>
                    <th>Obs</th>
                    <th>Correlation</th>
                    <th>Status</th>
                    <th>Note</th>
                  </tr>
                </thead>
                <tbody>
                  {report.correlations.map((cr) => (
                    <tr key={`${cr.symbol_a}-${cr.symbol_b}`}>
                      <td>
                        <strong>
                          {cr.symbol_a} / {cr.symbol_b}
                        </strong>
                      </td>
                      <td className="num">{cr.observations}</td>
                      <td className="num">
                        {cr.correlation !== null ? cr.correlation.toFixed(3) : "N/A"}
                      </td>
                      <td>
                        <span className={`pill ${cr.status === "OK" ? "ok" : "warn"}`}>
                          {cr.status}
                        </span>
                      </td>
                      <td>{cr.note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : null}
      </section>
    </div>
  );
}
