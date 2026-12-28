import { useEffect, useState } from "react";
import { fetchValidationFixture } from "../api";
import type { ValidationCentreReport, ValidationStudyStatus } from "../types";
import { StatePanel } from "./StatePanel";

const fmtPct = (v: number): string => `${(v * 100).toFixed(2)}%`;
const fmtSignedPct = (v: number): string => `${v >= 0 ? "+" : ""}${(v * 100).toFixed(2)}%`;

function studyPillClass(status: ValidationStudyStatus): string {
  if (status === "AVAILABLE") return "ok";
  if (status === "LOCKED_SEALED") return "bad";
  return "warn";
}

export function ValidationCentrePanel() {
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [report, setReport] = useState<ValidationCentreReport | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchValidationFixture(mode, controller.signal)
      .then((data) => {
        if (!data || !Array.isArray(data.evidence_registry)) {
          setReport(null);
        } else {
          setReport(data);
        }
        setLoading(false);
      })
      .catch((err: unknown) => {
        if ((err as { name?: string })?.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load Validation Centre.");
        setLoading(false);
      });
    return () => controller.abort();
  }, [mode]);

  return (
    <div id="receipt-panel" role="tabpanel" aria-labelledby="tab-validation" className="grid-stack">
      <section className="card" aria-labelledby="validation-centre-heading">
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
            <h2 id="validation-centre-heading" style={{ margin: 0 }}>
              Validation Centre · Integrated Evidence &amp; Uncertainty (STR-020)
            </h2>
            <p className="muted" style={{ margin: "0.25rem 0 0", fontSize: "0.9rem" }}>
              Paired block-bootstrap intervals, E6/E7 interaction checks, selection rationale, and
              study availability registry with sealed final reports locked.
            </p>
          </div>

          <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.875rem" }}>
            <span>Fixture:</span>
            <select
              aria-label="Validation Centre fixture mode"
              value={mode}
              onChange={(e) => setMode(e.target.value as "success" | "failure")}
            >
              <option value="success">Synchronized 180-session evidence</option>
              <option value="failure">Tiny-sample &amp; missing studies</option>
            </select>
          </label>
        </div>

        {loading ? (
          <StatePanel
            kind="loading"
            title="Loading Validation Centre"
            message="Computing paired block-bootstrap intervals and checking study registry…"
          />
        ) : null}
        {!loading && error ? (
          <StatePanel kind="error" title="Validation Centre error" message={error} />
        ) : null}
        {!loading && !error && !report ? (
          <StatePanel
            kind="empty"
            title="No validation evidence"
            message="No Validation Centre payload available."
          />
        ) : null}

        {!loading && !error && report ? (
          <>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", marginBottom: "1rem" }}>
              <span className="pill warn">{report.partition}</span>
              <span className="pill ok">RECOMMENDED: {report.recommended_engine}</span>
              <span
                className={`pill ${
                  report.selection_verdict === "INCONCLUSIVE_SMALL_SAMPLE" ? "warn" : "ok"
                }`}
              >
                {report.selection_verdict}
              </span>
              <span className="pill bad">
                {report.sealed_access_blocked ? "FINAL_SEALED LOCKED" : "SEALED OPEN"}
              </span>
              {report.paired_uncertainty.small_sample_warning ? (
                <span className="pill warn">SMALL SAMPLE · SUPPRESSED</span>
              ) : null}
            </div>

            <p style={{ margin: "0 0 1.25rem", fontSize: "0.92rem" }}>
              <strong>Selection rationale:</strong> {report.selection_rationale}
            </p>

            <h3 style={{ marginBottom: "0.5rem" }}>
              Paired Block Bootstrap ({report.paired_uncertainty.comparison_label})
            </h3>
            <p className="muted" style={{ margin: "0 0 0.5rem", fontSize: "0.85rem" }}>
              {report.paired_uncertainty.summary_note}
            </p>
            <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Block Len</th>
                    <th>Shared Dates</th>
                    <th>Mean Diff (bps/d)</th>
                    <th>95% CI (bps/d)</th>
                    <th>Spans Zero</th>
                    <th>Note</th>
                  </tr>
                </thead>
                <tbody>
                  {report.paired_uncertainty.intervals_by_block_length.map((ci) => (
                    <tr key={ci.block_length}>
                      <td className="num">{ci.block_length} sessions</td>
                      <td className="num">{ci.n_shared_dates}</td>
                      <td className="num">
                        {ci.mean_diff_bps >= 0 ? "+" : ""}
                        {ci.mean_diff_bps.toFixed(2)}
                      </td>
                      <td className="num">
                        [{ci.ci95_low_bps >= 0 ? "+" : ""}
                        {ci.ci95_low_bps.toFixed(2)}, {ci.ci95_high_bps >= 0 ? "+" : ""}
                        {ci.ci95_high_bps.toFixed(2)}]
                      </td>
                      <td>
                        <span className={`pill ${ci.conclusion_suppressed ? "warn" : ci.spans_zero ? "warn" : "ok"}`}>
                          {ci.conclusion_suppressed ? "SUPPRESSED" : ci.spans_zero ? "YES (NOISE)" : "NO"}
                        </span>
                      </td>
                      <td style={{ fontSize: "0.82rem" }}>{ci.note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <h3 style={{ marginBottom: "0.5rem" }}>E6 / E7 vs Controls</h3>
            <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Engine</th>
                    <th>Net Return</th>
                    <th>Max DD</th>
                    <th>Sharpe</th>
                    <th>Turnover</th>
                    <th>Exposure</th>
                    <th>Hard Risk</th>
                    <th>Adverse Note</th>
                  </tr>
                </thead>
                <tbody>
                  {report.engine_comparison.map((e) => (
                    <tr key={e.engine_id}>
                      <td>
                        <strong>{e.engine_id}</strong> · {e.label}
                      </td>
                      <td className="num">{fmtPct(e.net_return_pct)}</td>
                      <td className="num">{fmtPct(e.max_drawdown_pct)}</td>
                      <td className="num">{e.sharpe !== null ? e.sharpe.toFixed(3) : "N/A"}</td>
                      <td className="num">{e.turnover_x.toFixed(2)}×</td>
                      <td className="num">{fmtPct(e.avg_exposure_pct)}</td>
                      <td>
                        <span className={`pill ${e.hard_risk_passed ? "ok" : "bad"}`}>
                          {e.hard_risk_passed ? "PASS" : "BREACH"}
                        </span>
                      </td>
                      <td style={{ fontSize: "0.82rem" }}>{e.adverse_note ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <h3 style={{ marginBottom: "0.5rem" }}>Interaction Matrix</h3>
            <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Pair</th>
                    <th>Δ Return</th>
                    <th>Δ Max DD</th>
                    <th>Type</th>
                    <th>Note</th>
                  </tr>
                </thead>
                <tbody>
                  {report.interaction_matrix.map((row) => (
                    <tr key={row.pair_id}>
                      <td>
                        <strong>{row.treatment_label}</strong> vs {row.control_label}
                      </td>
                      <td className="num">{fmtSignedPct(row.delta_return_pct)}</td>
                      <td className="num">{fmtSignedPct(row.delta_max_drawdown_pct)}</td>
                      <td>
                        <span className={`pill ${row.interaction_type === "ADVERSE" ? "bad" : "warn"}`}>
                          {row.interaction_type}
                        </span>
                      </td>
                      <td style={{ fontSize: "0.82rem" }}>{row.note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <h3 style={{ marginBottom: "0.5rem" }}>Evidence Registry &amp; Sealed Gate</h3>
            <div style={{ overflowX: "auto" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Ticket</th>
                    <th>Study</th>
                    <th>Partition</th>
                    <th>Status</th>
                    <th>Summary</th>
                  </tr>
                </thead>
                <tbody>
                  {report.evidence_registry.map((item) => (
                    <tr key={item.study_id}>
                      <td>
                        <strong>{item.ticket_id}</strong>
                      </td>
                      <td>{item.title}</td>
                      <td>
                        <span className="pill warn">{item.partition}</span>
                      </td>
                      <td>
                        <span className={`pill ${studyPillClass(item.status)}`}>{item.status}</span>
                      </td>
                      <td style={{ fontSize: "0.82rem" }}>{item.summary}</td>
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
