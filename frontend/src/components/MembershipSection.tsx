import { useCallback, useEffect, useState } from "react";
import { ApiError, fetchMembershipCompare, fetchMembershipFixture } from "../api";
import type { MembershipSensitivityReport } from "../types";
import { StatePanel } from "./StatePanel";

function fmtPct(v: number | null | undefined): string {
  if (v === null || v === undefined) return "N/A";
  return `${(v * 100).toFixed(2)}%`;
}

function fmtInr(v: number | null | undefined): string {
  if (v === null || v === undefined) return "N/A";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(v);
}

export function MembershipSection() {
  const [mode, setMode] = useState<"live" | "success" | "failure">("live");
  const [report, setReport] = useState<MembershipSensitivityReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback((selected: "live" | "success" | "failure") => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    const req =
      selected === "live"
        ? fetchMembershipCompare("2019-03-29", "2022-12-30", controller.signal)
        : fetchMembershipFixture(selected, controller.signal);

    req
      .then((res) => setReport(res))
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setReport(null);
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load membership sensitivity comparison."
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
    <section className="card" aria-labelledby="membership-heading">
      <div className="section-head">
        <h2 id="membership-heading">Membership Sensitivity · STR-010</h2>
        <div
          style={{
            display: "flex",
            gap: "0.75rem",
            flexWrap: "wrap",
            alignItems: "center",
          }}
        >
          <label htmlFor="membership-mode" className="eyebrow">
            Universe Mode
          </label>
          <select
            id="membership-mode"
            className="run-select"
            value={mode}
            onChange={(e) =>
              setMode(e.target.value as "live" | "success" | "failure")
            }
          >
            <option value="live">Historical vs Fixed (2019–2022)</option>
            <option value="success">Verified Fixture</option>
            <option value="failure">Suspended / Missing Fixture</option>
          </select>
        </div>
      </div>

      {loading ? (
        <StatePanel
          kind="loading"
          title="Comparing fixed and historical membership"
          message="Loading verified rebalance intervals and removal outcomes over the common development window."
        />
      ) : error ? (
        <StatePanel
          kind="error"
          title="Membership comparison failed"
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
              flexWrap: "wrap",
              alignItems: "center",
              marginBottom: "0.75rem",
            }}
          >
            <span className={`pill ${report.incomplete_evidence ? "err" : "ok"}`}>
              {report.incomplete_evidence ? "INCOMPLETE EVIDENCE" : "VERIFIED INTERVAL"}
            </span>
            <span className="muted" style={{ fontSize: "0.85rem" }}>
              {report.start_date} → {report.end_date} ({report.aligned_sessions} sessions)
            </span>
          </div>

          <p className="muted" style={{ marginBottom: "1rem", fontSize: "0.9rem" }}>
            {report.bias_disclaimer}
          </p>

          {report.unsupported_notes.length > 0 ? (
            <div
              role="alert"
              style={{
                border: "1px solid var(--accent-warn, #d97706)",
                borderRadius: "8px",
                padding: "0.75rem 1rem",
                marginBottom: "1rem",
              }}
            >
              <strong>Unsupported / Incomplete Intervals:</strong>
              <ul style={{ margin: "0.4rem 0 0 1.2rem", padding: 0 }}>
                {report.unsupported_notes.map((n) => (
                  <li key={n}>{n}</li>
                ))}
              </ul>
            </div>
          ) : null}

          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Mode</th>
                  <th>Symbols</th>
                  <th>Coverage</th>
                  <th>Return</th>
                  <th>Max DD</th>
                  <th>Exposure</th>
                  <th>Turnover</th>
                  <th>Removals</th>
                </tr>
              </thead>
              <tbody>
                {[report.fixed_summary, report.historical_summary].map((s) => (
                  <tr key={s.mode}>
                    <td>
                      <strong>{s.mode}</strong>
                    </td>
                    <td className="num">{s.symbols_count}</td>
                    <td className="num">{s.coverage_pct.toFixed(1)}%</td>
                    <td className="num">{fmtPct(s.total_return)}</td>
                    <td className="num">{fmtPct(s.max_drawdown)}</td>
                    <td className="num">{fmtPct(s.avg_exposure)}</td>
                    <td className="num">
                      {s.turnover !== null ? `${s.turnover.toFixed(2)}×` : "N/A"}
                    </td>
                    <td className="num">{s.removals_processed}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {report.removal_outcomes.length > 0 ? (
            <>
              <h3 style={{ marginBottom: "0.5rem" }}>Removal Exit Outcomes</h3>
              <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Symbol</th>
                      <th>Stable ID</th>
                      <th>Effective Date</th>
                      <th>Exit Status</th>
                      <th>Exit Price</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.removal_outcomes.map((ro) => (
                      <tr key={`${ro.symbol}-${ro.effective_date}`}>
                        <td>
                          <strong>{ro.symbol}</strong>
                        </td>
                        <td>{ro.stable_id}</td>
                        <td>{ro.effective_date}</td>
                        <td>
                          <span
                            className={`pill ${
                              ro.exit_status === "EXIT_AT_OPEN" ? "ok" : "err"
                            }`}
                          >
                            {ro.exit_status}
                          </span>
                        </td>
                        <td className="num">{fmtInr(ro.exit_price_inr)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}

          <h3 style={{ marginBottom: "0.5rem" }}>Symbol Rename Aliases</h3>
          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Stable ID</th>
                  <th>Legacy</th>
                  <th>Current</th>
                  <th>Effective</th>
                  <th>Note</th>
                </tr>
              </thead>
              <tbody>
                {report.aliases.map((a) => (
                  <tr key={a.stable_id}>
                    <td>{a.stable_id}</td>
                    <td>{a.legacy_symbol}</td>
                    <td>
                      <strong>{a.current_symbol}</strong>
                    </td>
                    <td>{a.effective_date}</td>
                    <td>{a.note}</td>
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
