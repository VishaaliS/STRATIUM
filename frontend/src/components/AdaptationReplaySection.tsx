import { useCallback, useEffect, useState } from "react";
import { ApiError, fetchAdaptationFixture } from "../api";
import type { AdaptationReplayReport } from "../types";
import { StatePanel } from "./StatePanel";

function fmtWeight(w: number | undefined): string {
  if (w === undefined || Number.isNaN(w)) return "N/A";
  return w.toFixed(3);
}

export function AdaptationReplaySection() {
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [report, setReport] = useState<AdaptationReplayReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback((selectedMode: "success" | "failure") => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchAdaptationFixture(selectedMode, controller.signal)
      .then((rep) => setReport(rep))
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setReport(null);
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load adaptation and drift replay."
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

  const treatments = report?.treatments ?? [];
  const driftReplays = report?.drift_replays ?? [];
  const weightVersions = report?.weight_versions ?? [];
  const timeline = report?.decision_timeline ?? [];

  const highlightedTimeline = timeline.filter(
    (r) =>
      r.drift_state !== "NORMAL" ||
      r.protective_exit_override ||
      r.fallback_active ||
      r.update_reason !== null
  );

  return (
    <section className="card" aria-labelledby="adaptation-replay-heading">
      <div className="section-head">
        <div>
          <p className="eyebrow">STR-016 · Q11, Q12 &amp; Q13</p>
          <h2 id="adaptation-replay-heading">
            Model Adaptation, E2/E3 Fusion &amp; Drift Fallback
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
          <label htmlFor="adaptation-mode" className="eyebrow">
            Fixture
          </label>
          <select
            id="adaptation-mode"
            className="run-select"
            value={mode}
            onChange={(e) => setMode(e.target.value as "success" | "failure")}
          >
            <option value="success">
              Success · 5 E2 Updates, Shift &amp; Recovery
            </option>
            <option value="failure">
              Failure · Sparse Evidence &amp; Missing Model Fallback
            </option>
          </select>
        </div>
      </div>

      {loading ? (
        <StatePanel
          kind="loading"
          title="Replaying adaptation & drift controls"
          message="Evaluating E2 weight updates, E3 hybrid fusion toggles, cooldown, recovery, and protective exits."
        />
      ) : error ? (
        <StatePanel
          kind="error"
          title="Adaptation replay unavailable"
          message={error}
          actionLabel="Retry"
          onAction={() => loadData(mode)}
        />
      ) : report ? (
        <>
          <p className="muted" style={{ marginBottom: "0.75rem" }}>
            Report <strong>{report.report_id}</strong> ·{" "}
            <span
              className={`pill ${report.causal_invariance_verified ? "ok" : "bad"}`}
            >
              {report.causal_invariance_verified
                ? "CAUSAL INVARIANCE PASS"
                : "CAUSAL VIOLATION"}
            </span>{" "}
            <span
              className={`pill ${report.protective_exit_verified ? "ok" : "bad"}`}
            >
              {report.protective_exit_verified
                ? "PROTECTIVE EXIT PASS"
                : "EXIT CHECK FAILED"}
            </span>{" "}
            · Fallback sessions: <strong>{report.fallback_triggered_count}</strong>
          </p>

          <h3 style={{ marginBottom: "0.5rem" }}>
            E1 / E2 / E3 Treatment Toggles (Separate On/Off Matrix)
          </h3>
          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Treatment</th>
                  <th>Weights</th>
                  <th>Model Gate</th>
                  <th>BUY</th>
                  <th>HOLD</th>
                  <th>STAY OUT</th>
                  <th>SELL</th>
                  <th>Prot. Exits</th>
                  <th>Fallbacks</th>
                </tr>
              </thead>
              <tbody>
                {treatments.map((t) => (
                  <tr key={t.treatment_id}>
                    <td>
                      <strong>{t.treatment_id}</strong>
                    </td>
                    <td>{t.uses_adaptive_weights ? "Adaptive" : "Fixed"}</td>
                    <td>{t.uses_model_gate ? "ON" : "OFF"}</td>
                    <td className="num">{t.buy_count}</td>
                    <td className="num">{t.hold_count}</td>
                    <td className="num">{t.stay_out_count}</td>
                    <td className="num">{t.sell_count}</td>
                    <td className="num">{t.protective_exits}</td>
                    <td className="num">{t.fallback_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3 style={{ marginBottom: "0.5rem" }}>
            Scheduled Updates vs Drift Controls
          </h3>
          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Control Mode</th>
                  <th>Refreshes</th>
                  <th>Alerts</th>
                  <th>Cooldown Sess.</th>
                  <th>Recoveries</th>
                  <th>Fallback Sess.</th>
                  <th>Prot. Exits</th>
                </tr>
              </thead>
              <tbody>
                {driftReplays.map((d) => (
                  <tr key={d.drift_mode}>
                    <td>
                      <strong>{d.drift_mode}</strong>
                    </td>
                    <td className="num">{d.refresh_count}</td>
                    <td className="num">{d.alert_count}</td>
                    <td className="num">{d.cooldown_sessions_total}</td>
                    <td className="num">{d.recovery_count}</td>
                    <td className="num">{d.fallback_sessions}</td>
                    <td className="num">{d.protective_exits}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3 style={{ marginBottom: "0.5rem" }}>
            E2 Weight Versions (Traced to Matured Evidence)
          </h3>
          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Version</th>
                  <th>Effective</th>
                  <th>Matured n</th>
                  <th>F1 / F2 / F3 / F4 / F5</th>
                  <th>Status</th>
                  <th>Reason</th>
                </tr>
              </thead>
              <tbody>
                {weightVersions.map((w) => (
                  <tr key={w.weight_version_id}>
                    <td>
                      <strong>{w.weight_version_id}</strong>
                    </td>
                    <td className="num">{w.effective_date}</td>
                    <td className="num">{w.matured_sample_count}</td>
                    <td className="num" style={{ whiteSpace: "nowrap" }}>
                      {fmtWeight(w.weights.direction)} /{" "}
                      {fmtWeight(w.weights.strength)} /{" "}
                      {fmtWeight(w.weights.participation)} /{" "}
                      {fmtWeight(w.weights.relative_performance)} /{" "}
                      {fmtWeight(w.weights.conditions)}
                    </td>
                    <td>
                      <span className={`pill ${w.fallback_active ? "warn" : "ok"}`}>
                        {w.fallback_active ? "FALLBACK" : "ADAPTIVE"}
                      </span>
                    </td>
                    <td className="muted">{w.evidence_note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3 style={{ marginBottom: "0.5rem" }}>
            Decision Timeline Highlights (Alerts, Cooldown, Recovery &amp; Exits)
          </h3>
          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Weight Ver</th>
                  <th>Drift State</th>
                  <th>Drift Score</th>
                  <th>Action</th>
                  <th>Override / Fallback</th>
                  <th>Reasons</th>
                </tr>
              </thead>
              <tbody>
                {(highlightedTimeline.length > 0
                  ? highlightedTimeline
                  : timeline.slice(0, 6)
                ).map((row) => (
                  <tr key={row.decision_id}>
                    <td className="num">{row.session_date}</td>
                    <td>{row.weight_version_id}</td>
                    <td>
                      <span
                        className={`pill ${
                          row.drift_state === "ALERT"
                            ? "bad"
                            : row.drift_state === "COOLDOWN"
                            ? "warn"
                            : "ok"
                        }`}
                      >
                        {row.drift_state}
                      </span>
                    </td>
                    <td className="num">
                      {row.drift_score === null ? "N/A" : row.drift_score.toFixed(3)}
                    </td>
                    <td>
                      <strong>{row.final_action}</strong>
                    </td>
                    <td>
                      {row.protective_exit_override ? (
                        <span className="pill bad">PROTECTIVE EXIT</span>
                      ) : row.fallback_active ? (
                        <span className="pill warn">FALLBACK</span>
                      ) : (
                        <span className="pill ok">OK</span>
                      )}
                    </td>
                    <td className="muted">{row.reason_codes.join(", ")}</td>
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
