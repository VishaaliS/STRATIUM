import { useEffect, useState } from "react";
import { fetchSubstitutionsFixture } from "../api";
import type { FactorSubstitutionReport, SubstitutionVerdict } from "../types";
import { StatePanel } from "./StatePanel";

const fmtPct = (v: number): string => `${(v * 100).toFixed(2)}%`;
const fmtSignedPct = (v: number): string => `${v >= 0 ? "+" : ""}${(v * 100).toFixed(2)}%`;
const fmtInr = (v: number): string =>
  `₹${v.toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;

function verdictPillClass(verdict: SubstitutionVerdict): string {
  if (verdict === "IMPROVED") return "ok";
  if (verdict === "UNAVAILABLE_FALLBACK") return "bad";
  return "warn";
}

export function FactorSubstitutionsSection() {
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [report, setReport] = useState<FactorSubstitutionReport | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchSubstitutionsFixture(mode, controller.signal)
      .then((data) => {
        if (!data || !Array.isArray(data.matrix)) {
          setReport(null);
        } else {
          setReport(data);
        }
        setLoading(false);
      })
      .catch((err: unknown) => {
        if ((err as { name?: string })?.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load factor substitutions.");
        setLoading(false);
      });
    return () => controller.abort();
  }, [mode]);

  return (
    <section
      className="card"
      aria-labelledby="factor-substitutions-heading"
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
          <h2 id="factor-substitutions-heading" style={{ margin: 0 }}>
            Five Independent Factor Substitutions (STR-018)
          </h2>
          <p className="muted" style={{ margin: "0.25rem 0 0", fontSize: "0.9rem" }}>
            Replace one S3 factor slot at a time against the same five-slot equal-weight control,
            preserving weak and redundant results alongside improvements.
          </p>
        </div>

        <label
          style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.875rem" }}
        >
          <span>Fixture:</span>
          <select
            aria-label="Factor substitutions fixture mode"
            value={mode}
            onChange={(e) => setMode(e.target.value as "success" | "failure")}
          >
            <option value="success">4-stock multi-regime matrix</option>
            <option value="failure">Sparse sector &amp; missing activity fallback</option>
          </select>
        </label>
      </div>

      {loading ? (
        <StatePanel
          kind="loading"
          title="Loading substitutions"
          message="Loading factor substitution matrix…"
        />
      ) : null}
      {!loading && error ? (
        <StatePanel kind="error" title="Substitutions error" message={error} />
      ) : null}
      {!loading && !error && !report ? (
        <StatePanel
          kind="empty"
          title="No substitution data"
          message="No factor substitution data available."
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
            <span
              className={`pill ${report.single_slot_invariant_verified ? "ok" : "bad"}`}
            >
              {report.single_slot_invariant_verified
                ? "SINGLE-SLOT VERIFIED"
                : "SLOT INVARIANT FAIL"}
            </span>
            <span className="pill ok">NO NEW PROVIDERS</span>
            <span className="pill warn">
              CONTROL {report.baseline_control_id}
            </span>
          </div>

          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Slot</th>
                  <th>Baseline → Challenger</th>
                  <th>Changed / Obs</th>
                  <th>Overlap</th>
                  <th>Fallbacks</th>
                  <th>Δ Net Return</th>
                  <th>Cash (Base → Chal)</th>
                  <th>Verdict</th>
                </tr>
              </thead>
              <tbody>
                {report.matrix.map((row) => (
                  <tr key={row.slot_key}>
                    <td>
                      <strong>
                        F{row.slot_index} · {row.slot_key}
                      </strong>
                    </td>
                    <td>
                      <div>
                        <strong>{row.baseline_name}</strong> → {row.challenger_name}
                      </div>
                      <div className="muted" style={{ fontSize: "0.78rem", marginTop: "0.2rem" }}>
                        {row.origin_and_formula}
                      </div>
                    </td>
                    <td className="num">
                      {row.changed_votes_count} / {row.total_observations}
                    </td>
                    <td className="num">{fmtPct(row.vote_overlap_pct)}</td>
                    <td className="num">{row.missing_or_fallback_count}</td>
                    <td className="num">
                      {fmtSignedPct(row.delta_net_return_pct)}
                      <div className="muted" style={{ fontSize: "0.78rem" }}>
                        Fees {fmtInr(row.costs_baseline_inr)} → {fmtInr(row.costs_challenger_inr)}
                      </div>
                    </td>
                    <td className="num">
                      {fmtPct(row.cash_exposure_baseline_pct)} →{" "}
                      {fmtPct(row.cash_exposure_challenger_pct)}
                    </td>
                    <td>
                      <span className={`pill ${verdictPillClass(row.verdict)}`}>
                        {row.verdict}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {report.changed_vote_samples.length > 0 ? (
            <>
              <h3 style={{ marginBottom: "0.5rem" }}>Sample Changed Votes</h3>
              <div style={{ overflowX: "auto" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Symbol</th>
                      <th>Slot</th>
                      <th>Vote (Base → Chal)</th>
                      <th>Action (Base → Chal)</th>
                      <th>Note</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.changed_vote_samples.map((s, idx) => (
                      <tr key={`${s.session_date}-${s.symbol}-${s.slot_key}-${idx}`}>
                        <td className="num">{s.session_date}</td>
                        <td>
                          <strong>{s.symbol}</strong>
                        </td>
                        <td>{s.slot_key}</td>
                        <td className="num">
                          {s.baseline_vote} → {s.challenger_vote}
                        </td>
                        <td>
                          {s.baseline_action} → {s.challenger_action}
                        </td>
                        <td style={{ fontSize: "0.85rem" }}>{s.note}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
