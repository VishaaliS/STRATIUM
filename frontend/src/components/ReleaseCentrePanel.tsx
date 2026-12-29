import { OptionBar } from "./OptionBar";
import { useEffect, useState } from "react";
import {
  ApiError,
  attemptFinalRelease,
  attemptPublicPublish,
  fetchReleaseFixture,
  fetchStagingFixture,
} from "../api";
import type { PublicStagingReport, ReleaseRehearsalReport } from "../types";
import { StatePanel } from "./StatePanel";

export function ReleaseCentrePanel() {
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [report, setReport] = useState<ReleaseRehearsalReport | null>(null);
  const [staging, setStaging] = useState<PublicStagingReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [gateMessage, setGateMessage] = useState<string | null>(null);
  const [publishMessage, setPublishMessage] = useState<string | null>(null);
  const [gateBusy, setGateBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setGateMessage(null);
    setPublishMessage(null);
    Promise.all([
      fetchReleaseFixture(mode, controller.signal),
      fetchStagingFixture(mode, controller.signal).catch(() => null),
    ])
      .then(([relData, stgData]) => {
        setReport(relData);
        setStaging(stgData);
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load frozen release rehearsal."
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [mode]);

  const handleTestGate = async () => {
    setGateBusy(true);
    setGateMessage(null);
    try {
      await attemptFinalRelease();
    } catch (err) {
      setGateMessage(
        err instanceof ApiError
          ? `HTTP ${err.status}: ${err.message}`
          : "Unauthorized final run blocked."
      );
    } finally {
      setGateBusy(false);
    }
  };

  if (loading && !report) {
    return (
      <StatePanel
        kind="loading"
        title="Loading frozen release rehearsal"
        message="Verifying manifest integrity, exposure audit, and judging package."
      />
    );
  }

  if (error || !report) {
    return (
      <StatePanel
        kind="error"
        title="Release rehearsal unavailable"
        message={error ?? "No rehearsal report returned."}
      />
    );
  }

  const m = report.manifest;
  const tr = report.threshold_rehearsal;

  return (
    <section id="receipt-panel" className="panel" aria-label="Release and Freeze Centre" aria-busy={loading} inert={loading}>
      <div className="panel-head">
        <div>
          <h2>Release &amp; Freeze Rehearsal</h2>
          <p className="panel-sub">{loading ? "Loading rehearsal…" : report.title}</p>
        </div>
        <OptionBar aria-label="Release fixture mode">
          <button
            type="button"
            aria-pressed={mode === "success"}
            onClick={() => setMode("success")}
          >
            Rehearsal fixture
          </button>
          <button
            type="button"
            aria-pressed={mode === "failure"}
            onClick={() => setMode("failure")}
          >
            Tampered fixture
          </button>
        </OptionBar>
      </div>

      {report.tamper_detected && (
        <div className="ast-alert" role="alert" style={{ marginBottom: 12 }}>
          <strong>Tamper detected:</strong> {report.tamper_detail}
        </div>
      )}

      <div className="kpi-strip">
        <div className="kpi-card">
          <span className="kpi-label">Manifest integrity</span>
          <strong className="kpi-val">
            {report.checksum_verified ? "Verified" : "TAMPERED"}
          </strong>
          <span className="kpi-sub">{m.manifest_checksum.slice(0, 12)}…</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Owner approval gate</span>
          <strong className="kpi-val">{m.owner_approval_status}</strong>
          <span className="kpi-sub" title={report.owner_gate_status}>{report.owner_gate_status.replaceAll("_", " ")}</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Final sealed (2025–2026)</span>
          <strong className="kpi-val">LOCKED</strong>
          <span className="kpi-sub">Opened: {String(report.final_period_opened)}</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Dev window</span>
          <strong className="kpi-val">{m.backtest_years.toFixed(1)} yrs</strong>
          <span className="kpi-sub">
            {m.data_window_start} → {m.data_window_end}
          </span>
        </div>
      </div>

      <div className="card-block" style={{ marginTop: 14 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
          <div>
            <h3>Frozen Manifest · {m.manifest_id}</h3>
            <p className="panel-sub">
              Policy: <strong>{m.selected_policy}</strong> · Costs:{" "}
              <strong>{m.cost_model_bps} bps</strong> · Seed: <strong>{m.seed}</strong>
            </p>
          </div>
          <button
            type="button"
            className="btn-pill"
            onClick={() => void handleTestGate()}
            disabled={gateBusy}
          >
            {gateBusy ? "Checking gate…" : "Test final-release gate"}
          </button>
        </div>
        {gateMessage && (
          <div className="ast-alert" role="alert" style={{ marginTop: 8 }}>
            {gateMessage}
          </div>
        )}
        <p style={{ marginTop: 8, fontSize: "0.86rem" }}>{m.selection_rationale}</p>
        <p style={{ marginTop: 4, fontSize: "0.8rem", color: "#5b5a55" }}>
          {m.owner_approval_note}
        </p>
      </div>

      <div className="card-block" style={{ marginTop: 14 }}>
        <h3>15-Minute Development Threshold-Change Rehearsal</h3>
        <p style={{ fontSize: "0.86rem" }}>{tr.summary}</p>
        <table className="data-table">
          <thead>
            <tr>
              <th>Variant</th>
              <th>Threshold</th>
              <th>Net Return</th>
              <th>Max Drawdown</th>
              <th>Costs (INR)</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>{tr.baseline_config}</td>
              <td className="num">{tr.baseline_threshold.toFixed(2)}</td>
              <td className="num">{tr.baseline_return_pct >= 0 ? "+" : ""}{tr.baseline_return_pct.toFixed(2)}%</td>
              <td className="num">{tr.baseline_max_dd_pct.toFixed(2)}%</td>
              <td className="num">₹{tr.baseline_costs_inr.toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
            </tr>
            <tr>
              <td>{tr.rehearsed_config}</td>
              <td className="num">{tr.rehearsed_threshold.toFixed(2)}</td>
              <td className="num">{tr.rehearsed_return_pct >= 0 ? "+" : ""}{tr.rehearsed_return_pct.toFixed(2)}%</td>
              <td className="num">{tr.rehearsed_max_dd_pct.toFixed(2)}%</td>
              <td className="num">₹{tr.rehearsed_costs_inr.toLocaleString("en-IN", { minimumFractionDigits: 2 })}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div className="card-block" style={{ marginTop: 14 }}>
        <h3>Judging Rubric Coverage ({report.total_judging_points} pts)</h3>
        <table className="data-table">
          <thead>
            <tr>
              <th>Category</th>
              <th>Pts</th>
              <th>Status</th>
              <th>Evidence</th>
            </tr>
          </thead>
          <tbody>
            {report.judging_checklist.map((item) => (
              <tr key={item.category}>
                <td>{item.category}</td>
                <td className="num">{item.points}</td>
                <td>{item.status}</td>
                <td>{item.evidence_artifact}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card-block" style={{ marginTop: 14 }}>
        <h3>Logged Failures &amp; Honest Limitations</h3>
        <ul>
          {report.logged_failures.map((lf) => (
            <li key={lf.event_id}>
              <strong>[{lf.severity}] {lf.stage}:</strong> {lf.message} — {lf.action_taken}
            </li>
          ))}
        </ul>
        <ul style={{ marginTop: 8 }}>
          {report.limitations_and_omissions.map((lim) => (
            <li key={lim}>{lim}</li>
          ))}
        </ul>
      </div>

      {staging && (
        <div className="card-block" style={{ marginTop: 14 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
            <div>
              <h3>Public Judge Staging · {staging.deployment_status}</h3>
              <p className="panel-sub">
                Rate limit: <strong>{staging.rate_limit_rpm} rpm</strong> · Timeout:{" "}
                <strong>{staging.request_timeout_s}s</strong> · Anonymous read-only:{" "}
                <strong>{String(staging.anonymous_access_ok)}</strong> · Trace:{" "}
                <span className="ast-mono">{staging.trace_decision_id}</span>
              </p>
            </div>
            <button
              type="button"
              className="btn-pill"
              onClick={async () => {
                setPublishMessage(null);
                try {
                  await attemptPublicPublish();
                } catch (err) {
                  setPublishMessage(
                    err instanceof ApiError
                      ? `HTTP ${err.status}: ${err.message}`
                      : "Public deployment blocked pending authorization."
                  );
                }
              }}
            >
              Test publish gate
            </button>
          </div>
          {publishMessage && (
            <div className="ast-alert" role="alert" style={{ marginTop: 8 }}>
              {publishMessage}
            </div>
          )}
          <table className="data-table" style={{ marginTop: 8 }}>
            <thead>
              <tr>
                <th>Check</th>
                <th>Status</th>
                <th>Detail</th>
              </tr>
            </thead>
            <tbody>
              {staging.checks.map((chk) => (
                <tr key={chk.check_id}>
                  <td>{chk.label}</td>
                  <td>{chk.passed ? "PASS" : "BLOCKED"}</td>
                  <td>{chk.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p style={{ marginTop: 8, fontSize: "0.78rem", color: "#5b5a55" }}>
            Rollback: <code>{staging.rollback_command}</code> · Offline fallback:{" "}
            <code>{staging.offline_fallback_command}</code>
          </p>
        </div>
      )}
    </section>
  );
}
