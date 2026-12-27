import { useCallback, useEffect, useState } from "react";
import { ApiError, fetchAblationFixture, fetchAblationReport } from "../api";
import type { AblationReport } from "../types";
import { StatePanel } from "./StatePanel";

function formatPct(value: number | null): string {
  if (value === null) return "FAILED";
  return `${(value * 100).toFixed(2)}%`;
}

function outcomePillClass(outcome: string): string {
  if (outcome === "STRONGER" || outcome === "BASELINE") return "ok";
  if (outcome === "FAILED") return "err";
  return "warn";
}

export function AblationPanel() {
  const [mode, setMode] = useState<"dev" | "fixture">("dev");
  const [afterThreshold, setAfterThreshold] = useState<number>(0.7);
  const [report, setReport] = useState<AblationReport | null>(null);
  const [selectedTraceId, setSelectedTraceId] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadReport = useCallback(
    (selectedMode: "dev" | "fixture", nextThreshold: number) => {
      const controller = new AbortController();
      setLoading(true);
      setError(null);

      const req =
        selectedMode === "fixture"
          ? fetchAblationFixture(nextThreshold, controller.signal)
          : fetchAblationReport(0.6, nextThreshold, controller.signal);

      req
        .then((res) => {
          setReport(res);
          setSelectedTraceId((prev) =>
            res.evidence_traces.some((t) => t.trace_id === prev)
              ? prev
              : (res.evidence_traces[0]?.trace_id ?? "")
          );
        })
        .catch((err) => {
          if (err instanceof DOMException && err.name === "AbortError") return;
          setReport(null);
          setError(
            err instanceof ApiError
              ? err.message
              : "Could not load offline ablation report."
          );
        })
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false);
        });

      return () => controller.abort();
    },
    []
  );

  useEffect(() => {
    return loadReport(mode, afterThreshold);
  }, [mode, afterThreshold, loadReport]);

  if (loading) {
    return (
      <StatePanel
        kind="loading"
        title="Loading offline ablation report"
        message="Reading five renormalized factor removals, threshold comparison and evidence traces."
      />
    );
  }

  const activeTrace =
    report?.evidence_traces.find((t) => t.trace_id === selectedTraceId) ??
    report?.evidence_traces[0] ??
    null;

  return (
    <div
      id="receipt-panel"
      role="tabpanel"
      aria-labelledby="tab-ablation"
      className="grid-stack"
    >
      <section className="card">
        <div className="section-head">
          <h2>Factor Ablation &amp; Offline Judge Demo</h2>
          <div
            style={{
              display: "flex",
              gap: "0.75rem",
              flexWrap: "wrap",
              alignItems: "center",
            }}
          >
            <label htmlFor="ablation-mode" className="eyebrow">
              Source
            </label>
            <select
              id="ablation-mode"
              className="run-select"
              value={mode}
              onChange={(e) => setMode(e.target.value as "dev" | "fixture")}
            >
              <option value="dev">Cached Dev Ablation (2020–2022)</option>
              <option value="fixture">Fixture (incl. WEAKER &amp; FAILED)</option>
            </select>

            <label htmlFor="ablation-threshold" className="eyebrow">
              After Threshold
            </label>
            <select
              id="ablation-threshold"
              className="run-select"
              value={String(afterThreshold)}
              onChange={(e) => setAfterThreshold(Number(e.target.value))}
            >
              <option value="0.5">0.50</option>
              <option value="0.6">0.60</option>
              <option value="0.7">0.70</option>
              <option value="0.8">0.80</option>
            </select>
          </div>
        </div>

        {error ? (
          <StatePanel
            kind="error"
            title="Ablation report unavailable"
            message={error}
            actionLabel="Retry"
            onAction={() => loadReport(mode, afterThreshold)}
          />
        ) : report ? (
          <>
            <p className="muted" style={{ marginBottom: "1rem" }}>
              Trial <strong>{report.trial_id}</strong> · {report.start_date} →{" "}
              {report.end_date} ({report.aligned_sessions} aligned sessions ·
              offline ready: {report.offline_ready ? "YES" : "NO"} · API key
              required: {report.requires_api_key ? "YES" : "NO"} · sha256:{" "}
              {report.checksum.slice(0, 12)})
            </p>

            <div className="kpi-grid" style={{ marginBottom: "1rem" }}>
              <div className="kpi">
                <span className="eyebrow">Baseline Return</span>
                <strong className="num">
                  {formatPct(report.baseline.total_return)}
                </strong>
              </div>
              <div className="kpi">
                <span className="eyebrow">Baseline Fills</span>
                <strong className="num">{report.baseline.total_fills}</strong>
              </div>
              <div className="kpi">
                <span className="eyebrow">Baseline Max DD</span>
                <strong className="num">
                  {formatPct(report.baseline.max_drawdown)}
                </strong>
              </div>
              <div className="kpi">
                <span className="eyebrow">Variants Retained</span>
                <strong className="num">{report.variants.length} / 5</strong>
              </div>
            </div>

            <h3 style={{ marginBottom: "0.5rem" }}>
              Five-Factor Leave-One-Out Comparisons
            </h3>
            <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Variant</th>
                    <th>Outcome</th>
                    <th>Return</th>
                    <th>Delta</th>
                    <th>Fills</th>
                    <th>Max DD</th>
                    <th>Inclusion Rationale</th>
                  </tr>
                </thead>
                <tbody>
                  {report.variants.map((v) => (
                    <tr key={v.variant_id}>
                      <td>
                        <strong>{v.label}</strong>
                        <div className="muted" style={{ fontSize: "0.8rem" }}>
                          {v.explanation}
                        </div>
                      </td>
                      <td>
                        <span className={`pill ${outcomePillClass(v.outcome)}`}>
                          {v.outcome}
                        </span>
                      </td>
                      <td className="num">{formatPct(v.total_return)}</td>
                      <td className="num">
                        {v.delta_return_vs_baseline !== null
                          ? `${v.delta_return_vs_baseline >= 0 ? "+" : ""}${(
                              v.delta_return_vs_baseline * 100
                            ).toFixed(2)}%`
                          : "N/A"}
                      </td>
                      <td className="num">
                        {v.total_fills} ({v.delta_fills_vs_baseline >= 0 ? "+" : ""}
                        {v.delta_fills_vs_baseline})
                      </td>
                      <td className="num">
                        {v.max_drawdown !== null ? formatPct(v.max_drawdown) : "N/A"}
                      </td>
                      <td>{v.rationale}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {report.threshold_comparison ? (
              <div style={{ marginBottom: "1.25rem" }}>
                <h3 style={{ marginBottom: "0.5rem" }}>
                  Threshold Change (Before vs After)
                </h3>
                <p className="muted" style={{ marginBottom: "0.5rem" }}>
                  {report.threshold_comparison.explanation}
                </p>
                <div className="kpi-grid">
                  <div className="kpi">
                    <span className="eyebrow">
                      Before ({report.threshold_comparison.before_threshold.toFixed(2)})
                    </span>
                    <strong className="num">
                      {formatPct(report.threshold_comparison.before_return)} ·{" "}
                      {report.threshold_comparison.before_fills} fills
                    </strong>
                  </div>
                  <div className="kpi">
                    <span className="eyebrow">
                      After ({report.threshold_comparison.after_threshold.toFixed(2)})
                    </span>
                    <strong className="num">
                      {formatPct(report.threshold_comparison.after_return)} ·{" "}
                      {report.threshold_comparison.after_fills} fills
                    </strong>
                  </div>
                </div>
              </div>
            ) : null}

            <h3 style={{ marginBottom: "0.5rem" }}>
              Evidence Trace (Losing Trade / Skipped Veto)
            </h3>
            {report.evidence_traces.length > 0 ? (
              <>
                <div style={{ marginBottom: "0.75rem" }}>
                  <label htmlFor="ablation-trace" className="eyebrow">
                    Trace Record{" "}
                  </label>
                  <select
                    id="ablation-trace"
                    className="run-select"
                    value={activeTrace?.trace_id ?? ""}
                    onChange={(e) => setSelectedTraceId(e.target.value)}
                  >
                    {report.evidence_traces.map((t) => (
                      <option key={t.trace_id} value={t.trace_id}>
                        {t.outcome} · {t.symbol} ({t.signal_date})
                      </option>
                    ))}
                  </select>
                </div>
                {activeTrace ? (
                  <div>
                    <p style={{ marginBottom: "0.5rem" }}>
                      <strong>{activeTrace.evidence_summary}</strong>
                    </p>
                    <p className="muted" style={{ fontSize: "0.85rem" }}>
                      Votes:{" "}
                      {Object.entries(activeTrace.vote_breakdown)
                        .map(([k, val]) => `${k}=${val >= 0 ? "+" : ""}${val.toFixed(2)}`)
                        .join(" · ")}
                    </p>
                  </div>
                ) : null}
              </>
            ) : (
              <p className="muted">No evidence traces recorded in this trial.</p>
            )}
          </>
        ) : null}
      </section>
    </div>
  );
}
