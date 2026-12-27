import { useEffect, useState } from "react";
import { fetchAllocationFixture } from "../api";
import type { AllocationComparisonReport, MethodAllocationResult } from "../types";
import { StatePanel } from "./StatePanel";

const fmtPct = (v: number): string => `${(v * 100).toFixed(2)}%`;
const fmtInr = (v: number): string =>
  `₹${v.toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;

function solverPillClass(status: MethodAllocationResult["solver_status"]): string {
  if (status === "OPTIMAL") return "ok";
  if (status === "INFEASIBLE_FALLBACK") return "bad";
  return "warn";
}

function diffPillClass(status: string): string {
  if (status === "UNCHANGED") return "ok";
  if (status === "BLOCKED") return "bad";
  return "warn";
}

export function AllocationComparisonSection() {
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [report, setReport] = useState<AllocationComparisonReport | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchAllocationFixture(mode, controller.signal)
      .then((data) => {
        if (!data || !Array.isArray(data.methods) || !data.e5_isolation || !data.policy) {
          setReport(null);
        } else {
          setReport(data);
        }
        setLoading(false);
      })
      .catch((err: unknown) => {
        if ((err as { name?: string })?.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load allocation fixture.");
        setLoading(false);
      });
    return () => controller.abort();
  }, [mode]);

  const e4 = report?.methods?.find((m) => m.method === "E4_CONSTRAINED") ?? null;

  return (
    <section
      className="card"
      aria-labelledby="allocation-comparison-heading"
      style={{ marginTop: "1.5rem" }}
    >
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
          <h2 id="allocation-comparison-heading" style={{ margin: 0 }}>
            Portfolio Allocation &amp; E5 Risk Isolation (STR-017)
          </h2>
          <p className="muted" style={{ margin: "0.25rem 0 0", fontSize: "0.9rem" }}>
            Compare Equal Weight, Risk Parity, and E4 constrained optimization with shared cash,
            variance contributions, rounded-share checks, and isolated E5 layered risk diffs.
          </p>
        </div>

        <label
          style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.875rem" }}
        >
          <span>Fixture:</span>
          <select
            aria-label="Allocation fixture mode"
            value={mode}
            onChange={(e) => setMode(e.target.value as "success" | "failure")}
          >
            <option value="success">5-stock success (EW / RP / E4 / E5)</option>
            <option value="failure">Singular cov &amp; infeasible solver fallback</option>
          </select>
        </label>
      </div>

      {loading ? (
        <StatePanel
          kind="loading"
          title="Loading allocation"
          message="Loading allocation comparison…"
        />
      ) : null}
      {!loading && error ? (
        <StatePanel kind="error" title="Allocation error" message={error} />
      ) : null}
      {!loading && !error && !report ? (
        <StatePanel
          kind="empty"
          title="No allocation data"
          message="No allocation comparison data available."
        />
      ) : null}

      {!loading && !error && report ? (
        <>
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              gap: "0.5rem",
              marginBottom: "1rem",
            }}
          >
            <span className="pill warn">{report.partition}</span>
            <span className="pill ok">HORIZON {report.policy.horizon_sessions}S</span>
            <span
              className={`pill ${
                report.e5_isolation.duplicate_fee_check_ok ? "ok" : "bad"
              }`}
            >
              {report.e5_isolation.duplicate_fee_check_ok
                ? "SINGLE-CHARGE VERIFIED"
                : "FEE RECONCILIATION MISMATCH"}
            </span>
            <span className="pill warn">
              EQUITY {fmtInr(report.policy.equity_inr)}
            </span>
          </div>
          <p className="muted" style={{ fontSize: "0.85rem", marginTop: 0 }}>
            {report.note}
          </p>

          <h3 style={{ marginBottom: "0.5rem" }}>Method Summary (After Share Rounding)</h3>
          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Method</th>
                  <th>Solver Status</th>
                  <th>Invested</th>
                  <th>Cash</th>
                  <th>Vol (H)</th>
                  <th>Gross μ</th>
                  <th>Unc. Penalty</th>
                  <th>Fees</th>
                  <th>Objective</th>
                  <th>Rounded OK</th>
                </tr>
              </thead>
              <tbody>
                {report.methods.map((m) => (
                  <tr key={m.method}>
                    <td>
                      <strong>{m.method}</strong>
                    </td>
                    <td>
                      <span className={`pill ${solverPillClass(m.solver_status)}`}>
                        {m.solver_status}
                      </span>
                      <div className="muted" style={{ fontSize: "0.78rem", marginTop: "0.2rem" }}>
                        {m.status_reason}
                      </div>
                    </td>
                    <td className="num">{fmtPct(m.invested_weight_achieved)}</td>
                    <td className="num">
                      {fmtPct(m.cash_weight_achieved)}
                      <div className="muted" style={{ fontSize: "0.78rem" }}>
                        {fmtInr(m.cash_balance_inr)}
                      </div>
                    </td>
                    <td className="num">{fmtPct(m.portfolio_vol)}</td>
                    <td className="num">{fmtPct(m.expected_return_gross)}</td>
                    <td className="num">{fmtPct(m.uncertainty_penalty_total)}</td>
                    <td className="num">{fmtInr(m.turnover_cost_inr)}</td>
                    <td className="num">{m.objective_value.toFixed(5)}</td>
                    <td>
                      <span
                        className={`pill ${
                          m.constraints_verified_after_rounding ? "ok" : "bad"
                        }`}
                      >
                        {m.constraints_verified_after_rounding ? "PASS" : "FAIL"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {e4 ? (
            <>
              <h3 style={{ marginBottom: "0.5rem" }}>
                Asset Weights &amp; Variance Contributions (E4 Constrained)
              </h3>
              <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Symbol</th>
                      <th>Sector</th>
                      <th>Proposed Wt</th>
                      <th>Achieved Wt</th>
                      <th>Shares (Prop → Ach)</th>
                      <th>Var Share</th>
                      <th>Unc. Term</th>
                      <th>Fee</th>
                      <th>Notes</th>
                    </tr>
                  </thead>
                  <tbody>
                    {e4.assets.map((a) => (
                      <tr key={a.symbol}>
                        <td>
                          <strong>{a.symbol}</strong>
                        </td>
                        <td>{a.sector}</td>
                        <td className="num">{fmtPct(a.proposed_weight)}</td>
                        <td className="num">{fmtPct(a.achieved_weight)}</td>
                        <td className="num">
                          {a.proposed_shares} → {a.achieved_shares}
                        </td>
                        <td className="num">{fmtPct(a.variance_contrib_share)}</td>
                        <td className="num">{a.uncertainty_penalty_term.toFixed(5)}</td>
                        <td className="num">{fmtInr(a.turnover_cost_inr)}</td>
                        <td>
                          {a.constraint_notes.length > 0
                            ? a.constraint_notes.join(", ")
                            : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}

          <h3 style={{ marginBottom: "0.5rem" }}>
            E5 Layered Risk Isolation (vs E4 Baseline Sizing)
          </h3>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
              gap: "0.75rem",
              marginBottom: "1rem",
            }}
          >
            <div className="stat-box">
              <div className="muted" style={{ fontSize: "0.78rem" }}>
                Turnover Δ
              </div>
              <div className="num" style={{ fontWeight: 600 }}>
                {fmtInr(report.e5_isolation.turnover_reduction_inr)}
              </div>
            </div>
            <div className="stat-box">
              <div className="muted" style={{ fontSize: "0.78rem" }}>
                Blocked / Resized / Exits
              </div>
              <div className="num" style={{ fontWeight: 600 }}>
                {report.e5_isolation.blocked_trade_count} /{" "}
                {report.e5_isolation.resized_trade_count} /{" "}
                {report.e5_isolation.protective_exit_count}
              </div>
            </div>
            <div className="stat-box">
              <div className="muted" style={{ fontSize: "0.78rem" }}>
                Drawdown (E4 → E5)
              </div>
              <div className="num" style={{ fontWeight: 600 }}>
                {fmtPct(report.e5_isolation.e4_drawdown_pct)} →{" "}
                {fmtPct(report.e5_isolation.e5_drawdown_pct)}
              </div>
            </div>
            <div className="stat-box">
              <div className="muted" style={{ fontSize: "0.78rem" }}>
                Missed Gains
              </div>
              <div className="num" style={{ fontWeight: 600 }}>
                {fmtInr(report.e5_isolation.missed_gains_inr)} (
                {fmtPct(report.e5_isolation.missed_gains_pct)})
              </div>
            </div>
          </div>

          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Symbol</th>
                  <th>Status</th>
                  <th>Shares (E4 → E5)</th>
                  <th>Fee (E4 → E5)</th>
                  <th>Missed Gain</th>
                  <th>Reason</th>
                </tr>
              </thead>
              <tbody>
                {report.e5_isolation.trade_diffs.map((d) => (
                  <tr key={d.symbol}>
                    <td>
                      <strong>{d.symbol}</strong>
                      <div className="muted" style={{ fontSize: "0.78rem" }}>
                        {d.sector}
                      </div>
                    </td>
                    <td>
                      <span className={`pill ${diffPillClass(d.status)}`}>{d.status}</span>
                    </td>
                    <td className="num">
                      {d.e4_shares} → {d.e5_shares}
                    </td>
                    <td className="num">
                      {fmtInr(d.fee_e4_inr)} → {fmtInr(d.fee_e5_inr)}
                    </td>
                    <td className="num">{fmtInr(d.missed_gain_inr)}</td>
                    <td style={{ fontSize: "0.85rem" }}>{d.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : null}
    </section>
  );
}
