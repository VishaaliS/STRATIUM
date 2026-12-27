import { useEffect, useState, type FormEvent } from "react";
import { ApiError, fetchFactorScore, fetchReconcileDemo } from "../api";
import type { DailyScoreExplanation, ReconciliationReport } from "../types";
import { StatePanel } from "./StatePanel";

export function FactorLabPanel() {
  const [symbol] = useState("INFY");
  const [asOfDate, setAsOfDate] = useState("2022-12-30");
  const [score, setScore] = useState<DailyScoreExplanation | null>(null);
  const [reconcile, setReconcile] = useState<ReconciliationReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadScore = async (targetDate: string) => {
    setLoading(true);
    setError(null);
    try {
      const [s, r] = await Promise.all([
        fetchFactorScore(symbol, targetDate),
        reconcile ? Promise.resolve(reconcile) : fetchReconcileDemo(),
      ]);
      setScore(s);
      setReconcile(r);
    } catch (err) {
      setScore(null);
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not compute the daily five-factor score."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadScore(asOfDate);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    void loadScore(asOfDate);
  }

  return (
    <div id="receipt-panel" role="tabpanel" aria-labelledby="tab-lab" className="receipt-grid">
      <section className="panel decision-card" aria-labelledby="s3-heading">
        <div className="section-head">
          <div>
            <p className="eyebrow">Daily S3 Controls · SPEC §S3</p>
            <h2 id="s3-heading">Five-Factor Score Inspector ({symbol})</h2>
          </div>
          {score ? (
            <span
              className={`badge ${
                score.signal === "BUY"
                  ? "badge-pass"
                  : score.signal === "BLOCKED"
                    ? "badge-block"
                    : "badge-dev"
              }`}
            >
              {score.signal}
            </span>
          ) : null}
        </div>

        <form className="range-form" onSubmit={handleSubmit}>
          <label>
            <span className="meta-label">As-of Date (2016–2022)</span>
            <input
              type="date"
              className="range-input tabular"
              value={asOfDate}
              onChange={(e) => setAsOfDate(e.target.value)}
              required
            />
          </label>
          <button type="submit" className="btn-primary" disabled={loading}>
            {loading ? "Computing..." : "Inspect score"}
          </button>
        </form>

        {error ? (
          <p className="range-status is-err" role="alert">
            Blocked: {error}
          </p>
        ) : null}
      </section>

      {loading && !score ? (
        <StatePanel
          kind="loading"
          title="Computing five-factor score"
          message="Evaluating causal S3 controls strictly as of the selected date."
        />
      ) : score ? (
        <section className="panel factors-card" aria-labelledby="s3-table-heading">
          <div className="section-head">
            <div>
              <p className="eyebrow">
                {score.version} · Benchmark {score.benchmark_symbol}
              </p>
              <h2 id="s3-table-heading">
                Composite:{" "}
                {score.composite_score !== null
                  ? `${score.composite_score >= 0 ? "+" : ""}${score.composite_score.toFixed(4)}`
                  : "BLOCKED"}{" "}
                <span className="meta-label">
                  (threshold {score.buy_threshold.toFixed(2)})
                </span>
              </h2>
            </div>
            <span className="meta-pill tabular">{score.as_of_date}</span>
          </div>

          <p className="decision-reason">{score.reason}</p>

          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Slot</th>
                  <th scope="col">Score</th>
                  <th scope="col">Weight</th>
                  <th scope="col">Contribution</th>
                  <th scope="col">Source Dates</th>
                  <th scope="col">Evidence</th>
                </tr>
              </thead>
              <tbody>
                {score.factors.map((f) => (
                  <tr key={f.key}>
                    <td className="factor-name">
                      F{f.index} {f.label}
                    </td>
                    <td className="tabular">
                      {f.score !== null
                        ? `${f.score >= 0 ? "+" : ""}${f.score.toFixed(4)}`
                        : "N/A"}
                    </td>
                    <td className="tabular">{f.weight.toFixed(2)}</td>
                    <td className="tabular">
                      {f.contribution !== null
                        ? `${f.contribution >= 0 ? "+" : ""}${f.contribution.toFixed(4)}`
                        : "N/A"}
                    </td>
                    <td className="tabular">
                      {f.source_start && f.source_end
                        ? `${f.source_start} → ${f.source_end}`
                        : "Insufficient"}
                    </td>
                    <td className="evidence-cell">{f.evidence}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      {reconcile ? (
        <section className="panel ledger-card" aria-labelledby="reconcile-heading">
          <div className="section-head">
            <div>
              <p className="eyebrow">Corporate Actions &amp; Sessions · {reconcile.version}</p>
              <h2 id="reconcile-heading">Raw vs Reconciled Demo ({reconcile.symbol})</h2>
            </div>
            <span className="meta-pill">
              Splits {reconcile.split_count} · Div {reconcile.dividend_count} · Special{" "}
              {reconcile.special_session_count} · Missing {reconcile.missing_quote_count}
            </span>
          </div>
          <p className="gate-note">{reconcile.entitlement_policy}</p>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Date</th>
                  <th scope="col">Raw Close</th>
                  <th scope="col">Adj Close</th>
                  <th scope="col">Div (INR)</th>
                  <th scope="col">Status</th>
                  <th scope="col">Audit Reason</th>
                </tr>
              </thead>
              <tbody>
                {reconcile.bars.map((b) => (
                  <tr key={b.session_date}>
                    <td className="tabular">{b.session_date}</td>
                    <td className="tabular">
                      {b.raw_close !== null ? b.raw_close.toFixed(2) : "—"}
                    </td>
                    <td className="tabular">
                      {b.adj_close !== null ? b.adj_close.toFixed(2) : "—"}
                    </td>
                    <td className="tabular">{b.dividend_cash_inr.toFixed(2)}</td>
                    <td>
                      <span
                        className={`vote-chip ${
                          b.status === "MISSING_QUOTE"
                            ? "tone-coral"
                            : b.status === "ADJUSTED"
                              ? "tone-sage"
                              : b.status === "SPECIAL_SESSION"
                                ? "tone-lavender"
                                : "tone-slate"
                        }`}
                      >
                        {b.status}
                      </span>
                    </td>
                    <td className="evidence-cell">
                      {b.reasons.length > 0 ? b.reasons.join(" · ") : "Clean session"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}
    </div>
  );
}
