import { useCallback, useEffect, useState } from "react";
import { ApiError, fetchLabelsFixture } from "../api";
import type { LabelAuditReport } from "../types";
import { StatePanel } from "./StatePanel";

function fmtPct(v: number | null | undefined): string {
  if (v === null || v === undefined) return "CENSORED";
  return `${(v * 100).toFixed(2)}%`;
}

export function LabelAuditSection() {
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [report, setReport] = useState<LabelAuditReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback((selectedMode: "success" | "failure") => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchLabelsFixture(selectedMode, controller.signal)
      .then((rep) => setReport(rep))
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setReport(null);
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load rolling-window label audit."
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

  const fold = report?.folds?.[0] ?? null;

  return (
    <section className="card" aria-labelledby="label-audit-heading">
      <div className="section-head">
        <div>
          <p className="eyebrow">STR-014 · Q13, Q15 &amp; Q20</p>
          <h2 id="label-audit-heading">
            Learning Labels &amp; Purged Rolling-Window Audit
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
          <label htmlFor="label-audit-mode" className="eyebrow">
            Fixture
          </label>
          <select
            id="label-audit-mode"
            className="run-select"
            value={mode}
            onChange={(e) => setMode(e.target.value as "success" | "failure")}
          >
            <option value="success">Success · Purged Fold &amp; Hybrid (INFY + TCS)</option>
            <option value="failure">Failure · Dual-Touch, Gap &amp; Censored</option>
          </select>
        </div>
      </div>

      {loading ? (
        <StatePanel
          kind="loading"
          title="Auditing learning labels"
          message="Checking maturity dates, overlap purging, embargo windows, and triple-barrier/hybrid labels."
        />
      ) : error ? (
        <StatePanel
          kind="error"
          title="Label audit unavailable"
          message={error}
          actionLabel="Retry"
          onAction={() => loadData(mode)}
        />
      ) : report && fold ? (
        <>
          <p className="muted" style={{ marginBottom: "0.75rem" }}>
            Fold <strong>{fold.fold_id}</strong> · Train {fold.train_start} → {fold.train_end} ·
            Embargo {fold.embargo_sessions}d · Eval {fold.eval_start} → {fold.eval_end} ·
            Sealed cutoff <strong>{report.sealed_cutoff_date}</strong> ·{" "}
            <span className="pill ok">SEALED BLOCKED</span>
          </p>

          <div
            style={{
              display: "flex",
              gap: "0.5rem",
              flexWrap: "wrap",
              marginBottom: "1rem",
            }}
          >
            <span className="pill ok">Train: {fold.included_train_count}</span>
            <span className="pill bad">Purged: {fold.purged_count}</span>
            <span className="pill warn">Embargo: {fold.embargo_count}</span>
            <span className="pill warn">Censored: {fold.censored_count}</span>
            <span className="pill ok">Eval: {fold.eval_count}</span>
          </div>

          <h3 style={{ marginBottom: "0.5rem" }}>
            Fold Decisions (Date-Split Across All Symbols)
          </h3>
          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Sample</th>
                  <th>Symbol</th>
                  <th>Entry</th>
                  <th>Label End</th>
                  <th>Available</th>
                  <th>Decision</th>
                  <th>Reason</th>
                </tr>
              </thead>
              <tbody>
                {fold.sample_audits.map((s) => (
                  <tr key={s.sample_id}>
                    <td>
                      <strong>{s.sample_id}</strong>
                    </td>
                    <td>{s.symbol}</td>
                    <td>{s.entry_date}</td>
                    <td>{s.label_end_date}</td>
                    <td>{s.first_available_date}</td>
                    <td>
                      <span
                        className={`pill ${
                          s.decision === "PURGED_OVERLAP_CUTOFF"
                            ? "bad"
                            : s.decision === "CENSORED_IMMATURE" || s.decision === "EMBARGO_WINDOW"
                            ? "warn"
                            : "ok"
                        }`}
                      >
                        {s.decision}
                      </span>
                    </td>
                    <td className="muted">{s.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3 style={{ marginBottom: "0.5rem" }}>
            Triple-Barrier Labels (+{(report.profit_barrier_pct * 100).toFixed(0)}% / −
            {(report.loss_barrier_pct * 100).toFixed(0)}% / {report.max_hold_sessions}d)
          </h3>
          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Sample</th>
                  <th>Outcome</th>
                  <th>Hold</th>
                  <th>Gross</th>
                  <th>Net</th>
                  <th>Flags</th>
                </tr>
              </thead>
              <tbody>
                {report.triple_barriers.map((t) => (
                  <tr key={t.sample_id}>
                    <td>
                      <strong>{t.sample_id}</strong>
                    </td>
                    <td>
                      <span
                        className={`pill ${
                          t.outcome === "LOSS_HIT" || t.outcome === "GAP_STOP"
                            ? "bad"
                            : t.outcome === "CENSORED"
                            ? "warn"
                            : "ok"
                        }`}
                      >
                        {t.outcome}
                      </span>
                    </td>
                    <td className="num">{t.hold_sessions}d</td>
                    <td className="num">{fmtPct(t.gross_return_pct)}</td>
                    <td className="num">{fmtPct(t.net_return_pct)}</td>
                    <td>
                      {t.ambiguous_dual_touch ? <span className="pill bad">DUAL_TOUCH</span> : null}{" "}
                      {t.gap_triggered ? <span className="pill warn">GAP</span> : null}{" "}
                      {t.censored ? <span className="pill warn">CENSORED</span> : null}
                      {!t.ambiguous_dual_touch && !t.gap_triggered && !t.censored ? "—" : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3 style={{ marginBottom: "0.5rem" }}>
            Hybrid Outcome Labels (5 / 10 / 20d, MAE/MFE, Fixed Adaptive Exit)
          </h3>
          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Sample</th>
                  <th>5d Net</th>
                  <th>10d Net</th>
                  <th>20d Net</th>
                  <th>MAE</th>
                  <th>MFE</th>
                  <th>TTP</th>
                  <th>Adaptive Net</th>
                </tr>
              </thead>
              <tbody>
                {report.hybrid_labels.map((h) => (
                  <tr key={h.sample_id}>
                    <td>
                      <strong>{h.sample_id}</strong>
                    </td>
                    <td className="num">{fmtPct(h.ret_5d_net_pct)}</td>
                    <td className="num">{fmtPct(h.ret_10d_net_pct)}</td>
                    <td className="num">{fmtPct(h.ret_20d_net_pct)}</td>
                    <td className="num">{fmtPct(h.mae_pct)}</td>
                    <td className="num">{fmtPct(h.mfe_pct)}</td>
                    <td className="num">
                      {h.time_to_profit_sessions === null ? "—" : `${h.time_to_profit_sessions}d`}
                    </td>
                    <td className="num">{fmtPct(h.adaptive_exit_net_pct)}</td>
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
