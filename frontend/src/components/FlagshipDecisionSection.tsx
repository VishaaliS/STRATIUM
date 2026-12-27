import { useCallback, useEffect, useState } from "react";
import { ApiError, fetchFlagshipFixture, fetchFlagshipReport } from "../api";
import type { FlagshipDecisionReport } from "../types";
import { StatePanel } from "./StatePanel";

function fmtPct(v: number | null | undefined): string {
  if (v === null || v === undefined) return "N/A";
  return `${(v * 100).toFixed(2)}%`;
}

function fmtSignedPct(v: number | null | undefined): string {
  if (v === null || v === undefined) return "N/A";
  const sign = v > 0 ? "+" : "";
  return `${sign}${(v * 100).toFixed(2)}%`;
}

function fmtInr(v: number | null | undefined): string {
  if (v === null || v === undefined) return "N/A";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(v);
}

function verdictPillClass(verdict: FlagshipDecisionReport["verdict"]): string {
  if (verdict === "PROMOTE") return "ok";
  if (verdict === "REJECT") return "err";
  return "warn";
}

export function FlagshipDecisionSection() {
  const [mode, setMode] = useState<"live" | "changed" | "zero_change">("live");
  const [report, setReport] = useState<FlagshipDecisionReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback((selected: "live" | "changed" | "zero_change") => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    const req =
      selected === "live"
        ? fetchFlagshipReport("2020-01-01", "2022-12-30", controller.signal)
        : fetchFlagshipFixture(selected, controller.signal);

    req
      .then((res) => setReport(res))
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setReport(null);
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load flagship evaluation."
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

  return (
    <section className="card" aria-labelledby="flagship-heading">
      <div className="section-head">
        <h2 id="flagship-heading">Flagship Decision · STR-009</h2>
        <div
          style={{
            display: "flex",
            gap: "0.75rem",
            flexWrap: "wrap",
            alignItems: "center",
          }}
        >
          <label htmlFor="flagship-mode" className="eyebrow">
            Evidence
          </label>
          <select
            id="flagship-mode"
            className="run-select"
            value={mode}
            onChange={(e) =>
              setMode(e.target.value as "live" | "changed" | "zero_change")
            }
          >
            <option value="live">Development Run (2020–2022)</option>
            <option value="changed">Changed-Ties Fixture</option>
            <option value="zero_change">Zero-Change Fixture</option>
          </select>
        </div>
      </div>

      {loading ? (
        <StatePanel
          kind="loading"
          title="Evaluating flagship hypothesis"
          message="Comparing the isolated one-day score-change tie-break against the matched E1 alphabetical control at 10 bps and 20 bps/side."
        />
      ) : error ? (
        <StatePanel
          kind="error"
          title="Flagship evaluation unavailable"
          message={error}
          actionLabel="Retry"
          onAction={() => load(mode)}
        />
      ) : report ? (
        <>
          <div
            style={{
              display: "flex",
              gap: "0.75rem",
              alignItems: "center",
              flexWrap: "wrap",
              marginBottom: "0.75rem",
            }}
          >
            <span className={`pill ${verdictPillClass(report.verdict)}`}>
              VERDICT: {report.verdict}
            </span>
            <span className="pill">
              {report.hypothesis.hypothesis_id} · {report.partition}
            </span>
            <span className="muted" style={{ fontSize: "0.85rem" }}>
              Changed dates: <strong>{report.changed_decision_count}</strong> ·
              Adverse cases: <strong>{report.adverse_cases_count}</strong> ·
              Exposure matched:{" "}
              <strong>{report.exposure_matched ? "YES" : "NO"}</strong>
            </span>
          </div>

          <p style={{ marginBottom: "1rem", lineHeight: 1.5 }}>
            <strong>30-second explanation:</strong> {report.explanation_30s}
          </p>

          <h3 style={{ marginBottom: "0.5rem" }}>
            Matched Control vs Isolated Substitution (10 bps &amp; 20 bps/side)
          </h3>
          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Run</th>
                  <th>Fee / side</th>
                  <th>Total Return</th>
                  <th>Max DD</th>
                  <th>Avg Exposure</th>
                  <th>Sharpe</th>
                  <th>Costs</th>
                  <th>Fills</th>
                </tr>
              </thead>
              <tbody>
                {[
                  report.control_10bps,
                  report.candidate_10bps,
                  report.control_20bps,
                  report.candidate_20bps,
                ].map((r) => (
                  <tr key={r.label}>
                    <td>
                      <strong>{r.label}</strong>
                    </td>
                    <td className="num">{(r.fee_rate * 10000).toFixed(0)} bps</td>
                    <td className="num">{fmtPct(r.total_return)}</td>
                    <td className="num">{fmtPct(r.max_drawdown)}</td>
                    <td className="num">{fmtPct(r.avg_exposure)}</td>
                    <td className="num">
                      {r.sharpe_ratio !== null ? r.sharpe_ratio.toFixed(2) : "N/A"}
                    </td>
                    <td className="num">{fmtInr(r.total_costs_inr)}</td>
                    <td className="num">{r.total_fills}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3 style={{ marginBottom: "0.5rem" }}>
            Changed Decisions Trace ({report.changed_decision_count})
          </h3>
          {report.changed_decisions.length === 0 ? (
            <p className="muted" style={{ marginBottom: "1.25rem" }}>
              Zero changed BUY decisions occurred between the alphabetical control
              and the one-day score-change tie-break on this window. Both
              portfolios executed identical trades, costs, and exposure.
            </p>
          ) : (
            <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Exec Date</th>
                    <th>Added</th>
                    <th>Removed</th>
                    <th>Cand. P&amp;L</th>
                    <th>Ctrl. P&amp;L</th>
                    <th>Diff</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {report.changed_decisions.map((t) => (
                    <tr key={`${t.execution_date}-${t.added_symbol ?? "none"}`}>
                      <td>{t.execution_date}</td>
                      <td>{t.added_symbol ?? "—"}</td>
                      <td>{t.removed_symbol ?? "—"}</td>
                      <td className="num">{fmtInr(t.candidate_realized_pnl_inr)}</td>
                      <td className="num">{fmtInr(t.control_realized_pnl_inr)}</td>
                      <td className="num">{fmtInr(t.net_diff_inr)}</td>
                      <td>
                        <span className={`pill ${t.adverse_case ? "warn" : "ok"}`}>
                          {t.adverse_case ? "ADVERSE" : "NEUTRAL/GAIN"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <h3 style={{ marginBottom: "0.5rem" }}>
            Why Ordered Matching Cannot Justify Promotion (Prior Evidence)
          </h3>
          <ul
            style={{
              margin: "0 0 1.25rem 1.25rem",
              padding: 0,
              lineHeight: 1.5,
            }}
          >
            {report.hypothesis.why_ordered_matching_cannot_promote.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>

          <div style={{ overflowX: "auto", marginBottom: "1rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Prior Study</th>
                  <th>Linked Net</th>
                  <th>Sharpe</th>
                  <th>Max DD</th>
                  <th>2× Cost Net</th>
                  <th>Verdict</th>
                </tr>
              </thead>
              <tbody>
                {report.hypothesis.prior_evidence.map((ev) => (
                  <tr key={ev.study}>
                    <td>
                      <strong>{ev.study}</strong>
                      <div className="muted" style={{ fontSize: "0.8rem" }}>
                        {ev.key_finding}
                      </div>
                    </td>
                    <td>{ev.linked_net}</td>
                    <td>{ev.sharpe}</td>
                    <td>{ev.max_drawdown}</td>
                    <td>{ev.double_cost_net}</td>
                    <td>
                      <span
                        className={`pill ${
                          ev.prior_verdict === "DO_NOT_PROMOTE" ? "err" : "warn"
                        }`}
                      >
                        {ev.prior_verdict}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className="muted" style={{ fontSize: "0.85rem" }}>
            Delta summary (10 bps): return{" "}
            <strong>{fmtSignedPct(report.return_delta_10bps)}</strong> · DD{" "}
            <strong>{fmtSignedPct(report.drawdown_delta_10bps)}</strong> ·
            exposure <strong>{fmtSignedPct(report.exposure_delta_10bps)}</strong> ·
            20 bps return <strong>{fmtSignedPct(report.return_delta_20bps)}</strong>{" "}
            · sha256: {report.checksum.slice(0, 12)}
          </p>
        </>
      ) : null}
    </section>
  );
}
