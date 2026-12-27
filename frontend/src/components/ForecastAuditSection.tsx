import { useCallback, useEffect, useState } from "react";
import { ApiError, fetchForecastsFixture } from "../api";
import type { ForecastComparisonReport } from "../types";
import { StatePanel } from "./StatePanel";

function fmtPct(v: number | null | undefined): string {
  if (v === null || v === undefined) return "N/A";
  return `${(v * 100).toFixed(2)}%`;
}

export function ForecastAuditSection() {
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [report, setReport] = useState<ForecastComparisonReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback((selectedMode: "success" | "failure") => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchForecastsFixture(selectedMode, controller.signal)
      .then((rep) => setReport(rep))
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setReport(null);
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load out-of-fold forecast diagnostics."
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

  const models = report?.models ?? [];

  return (
    <section className="card" aria-labelledby="forecast-audit-heading">
      <div className="section-head">
        <div>
          <p className="eyebrow">STR-015 · Q14, Q16 &amp; Q20</p>
          <h2 id="forecast-audit-heading">
            Forecasts vs Observed Outcomes &amp; Calibration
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
          <label htmlFor="forecast-mode" className="eyebrow">
            Fixture
          </label>
          <select
            id="forecast-mode"
            className="run-select"
            value={mode}
            onChange={(e) => setMode(e.target.value as "success" | "failure")}
          >
            <option value="success">Success · Linear/Logistic vs GBDT (h=10d)</option>
            <option value="failure">Failure · Sparse-Fold Fallback</option>
          </select>
        </div>
      </div>

      {loading ? (
        <StatePanel
          kind="loading"
          title="Loading forecast diagnostics"
          message="Comparing out-of-fold linear/logistic and boosting controls on matching samples."
        />
      ) : error ? (
        <StatePanel
          kind="error"
          title="Forecast diagnostics unavailable"
          message={error}
          actionLabel="Retry"
          onAction={() => loadData(mode)}
        />
      ) : report && models.length > 0 ? (
        <>
          <p className="muted" style={{ marginBottom: "0.75rem" }}>
            Report <strong>{report.report_id}</strong> · seed {report.seed} · min train{" "}
            {report.min_train_samples} · {report.score_is_not_probability_note}
          </p>

          <h3 style={{ marginBottom: "0.5rem" }}>Model Diagnostics (Identical Samples)</h3>
          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Model ID</th>
                  <th>Status</th>
                  <th>Train/Eval</th>
                  <th>MAE</th>
                  <th>Rank ρ</th>
                  <th>Brier</th>
                  <th>Cal Gap</th>
                  <th>q10 Loss</th>
                  <th>Coverage</th>
                </tr>
              </thead>
              <tbody>
                {models.map((m) => (
                  <tr key={m.model_id}>
                    <td>
                      <strong>{m.model_id}</strong>
                    </td>
                    <td>
                      <span className={`pill ${m.fallback_active ? "warn" : "ok"}`}>
                        {m.fallback_active ? "FALLBACK" : "FITTED"}
                      </span>
                    </td>
                    <td className="num">
                      {m.train_count}/{m.eval_count}
                    </td>
                    <td className="num">{fmtPct(m.mae_pct)}</td>
                    <td className="num">
                      {m.spearman_rank_corr === null ? "N/A" : m.spearman_rank_corr.toFixed(3)}
                    </td>
                    <td className="num">{m.brier_score === null ? "N/A" : m.brier_score.toFixed(4)}</td>
                    <td className="num">{fmtPct(m.calibration_gap)}</td>
                    <td className="num">{m.q10_pinball_loss === null ? "N/A" : m.q10_pinball_loss.toFixed(4)}</td>
                    <td className="num">{fmtPct(m.interval_coverage_pct)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3 style={{ marginBottom: "0.5rem" }}>Horizon Coverage &amp; Availability</h3>
          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Horizon</th>
                  <th>Status</th>
                  <th>Samples</th>
                  <th>Target Cov</th>
                  <th>Observed Cov</th>
                  <th>Note</th>
                </tr>
              </thead>
              <tbody>
                {(report.horizon_coverage ?? []).map((h) => (
                  <tr key={h.horizon_sessions}>
                    <td className="num">{h.horizon_sessions}d</td>
                    <td>
                      <span className={`pill ${h.status === "UNAVAILABLE" ? "warn" : "ok"}`}>
                        {h.status}
                      </span>
                    </td>
                    <td className="num">{h.sample_count}</td>
                    <td className="num">{fmtPct(h.target_coverage_pct)}</td>
                    <td className="num">{fmtPct(h.observed_coverage_pct)}</td>
                    <td className="muted">{h.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3 style={{ marginBottom: "0.5rem" }}>Sample Out-of-Fold Forecasts</h3>
          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Sample</th>
                  <th>Model</th>
                  <th>Exp Return</th>
                  <th>P(+)</th>
                  <th>q10 Downside</th>
                  <th>Observed</th>
                  <th>In 80% IV</th>
                </tr>
              </thead>
              <tbody>
                {(report.samples ?? []).slice(0, 8).map((s) => (
                  <tr key={`${s.model_id}-${s.sample_id}`}>
                    <td>
                      <strong>{s.sample_id}</strong> ({s.symbol})
                    </td>
                    <td>{s.model_id}</td>
                    <td className="num">{fmtPct(s.expected_net_return_pct)}</td>
                    <td className="num">{s.prob_positive === null ? "N/A" : s.prob_positive.toFixed(2)}</td>
                    <td className="num">{fmtPct(s.downside_q10_pct)}</td>
                    <td className="num">{fmtPct(s.observed_net_return_pct)}</td>
                    <td>
                      {s.in_interval === null ? (
                        <span className="pill warn">FALLBACK</span>
                      ) : s.in_interval ? (
                        <span className="pill ok">YES</span>
                      ) : (
                        <span className="pill bad">OUTSIDE</span>
                      )}
                    </td>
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
