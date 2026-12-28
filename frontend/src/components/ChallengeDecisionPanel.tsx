import { useCallback, useEffect, useState } from "react";
import { ApiError, fetchCounterfactualFixture } from "../api";
import type { ChallengeDecisionReport, CounterfactualPolicyMode } from "../types";
import { StatePanel } from "./StatePanel";

function formatInr(value: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(value);
}

export function ChallengeDecisionPanel() {
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [sectorCapPct, setSectorCapPct] = useState(35);
  const [policyMode, setPolicyMode] = useState<CounterfactualPolicyMode>("ALL_OR_NOTHING");
  const [buyThreshold, setBuyThreshold] = useState(0.6);
  const [otherVetoActive, setOtherVetoActive] = useState(false);

  const [report, setReport] = useState<ChallengeDecisionReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    fetchCounterfactualFixture(
      {
        mode,
        sectorCapPct,
        policyMode,
        buyThreshold,
        otherVetoActive,
      },
      controller.signal
    )
      .then((res) => setReport(res))
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setReport(null);
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load counterfactual decision report."
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [mode, sectorCapPct, policyMode, buyThreshold, otherVetoActive]);

  useEffect(() => {
    return loadData();
  }, [loadData]);

  if (loading && !report) {
    return (
      <StatePanel
        kind="loading"
        title="Loading decision challenge"
        message="Running counterfactual policy check and verifying additive model attribution."
      />
    );
  }

  if (error || !report) {
    return (
      <StatePanel
        kind="error"
        title="Counterfactual unavailable"
        message={error ?? "No counterfactual report available."}
        actionLabel="Retry"
        onAction={loadData}
      />
    );
  }

  const orig = report.original_receipt;
  const cf = report.counterfactual;
  const attr = report.attribution;
  const maxAbsAttr = Math.max(
    0.01,
    ...attr.attributions.map((a) => Math.abs(a.contribution))
  );

  return (
    <div id="receipt-panel" role="tabpanel" aria-labelledby="tab-challenge" className="grid-stack">
      {/* Header & controls */}
      <section className="card">
        <div className="section-head" style={{ flexWrap: "wrap", gap: "0.75rem", alignItems: "center" }}>
          <div>
            <h2>Challenge Explained Decision</h2>
            <p className="muted" style={{ margin: "0.2rem 0 0", fontSize: "0.85rem" }}>
              {report.title} · Original receipt stays immutable while testing one policy threshold.
            </p>
          </div>
          <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
            <span className="pill warn">SYNTHETIC</span>
            <span className={`pill ${report.original_receipt_immutable ? "ok" : "bad"}`}>
              {report.original_receipt_immutable ? "Receipt immutable" : "Mutated"}
            </span>
            <span className={`pill ${report.model_output_separate_from_risk_veto ? "ok" : "bad"}`}>
              Risk veto separate
            </span>
            <div style={{ display: "flex", gap: "0.25rem" }} role="group" aria-label="Counterfactual fixture mode">
              <button
                type="button"
                className={`nav-tab ${mode === "success" ? "is-active" : ""}`}
                aria-pressed={mode === "success"}
                onClick={() => setMode("success")}
              >
                Success fixture
              </button>
              <button
                type="button"
                className={`nav-tab ${mode === "failure" ? "is-active" : ""}`}
                aria-pressed={mode === "failure"}
                onClick={() => setMode("failure")}
              >
                Failure fixture
              </button>
            </div>
          </div>
        </div>

        {/* Interactive what-if controls (only active in success mode) */}
        <div
          style={{
            marginTop: "1rem",
            padding: "0.85rem 1rem",
            borderRadius: "12px",
            background: "#faf8f4",
            border: "1px solid #e6dfd4",
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
            gap: "0.85rem",
            alignItems: "end",
            opacity: mode === "failure" ? 0.65 : 1,
          }}
        >
          <label style={{ display: "flex", flexDirection: "column", gap: "0.3rem", fontSize: "0.85rem" }}>
            <span className="eyebrow">Counterfactual Sector Cap: {sectorCapPct.toFixed(1)}%</span>
            <input
              type="range"
              aria-label="Counterfactual sector cap percent"
              min={20}
              max={45}
              step={1}
              value={sectorCapPct}
              disabled={mode === "failure"}
              onChange={(e) => setSectorCapPct(Number(e.target.value))}
              style={{ accentColor: "#b08b3e" }}
            />
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.3rem", fontSize: "0.85rem" }}>
            <span className="eyebrow">Allocation Policy</span>
            <select
              aria-label="Counterfactual allocation policy"
              className="run-select"
              value={policyMode}
              disabled={mode === "failure"}
              onChange={(e) => setPolicyMode(e.target.value as CounterfactualPolicyMode)}
            >
              <option value="ALL_OR_NOTHING">ALL_OR_NOTHING</option>
              <option value="PARTIAL_CAP">PARTIAL_CAP</option>
            </select>
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "0.3rem", fontSize: "0.85rem" }}>
            <span className="eyebrow">BUY Threshold</span>
            <select
              aria-label="Counterfactual buy threshold"
              className="run-select"
              value={buyThreshold}
              disabled={mode === "failure"}
              onChange={(e) => setBuyThreshold(Number(e.target.value))}
            >
              <option value={0.6}>0.60 (baseline)</option>
              <option value={0.7}>0.70 (strict)</option>
              <option value={0.8}>0.80 (blocks +0.72)</option>
            </select>
          </label>

          <label style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.84rem", cursor: "pointer" }}>
            <input
              type="checkbox"
              aria-label="Simulate separate cash veto"
              checked={otherVetoActive}
              disabled={mode === "failure"}
              onChange={(e) => setOtherVetoActive(e.target.checked)}
            />
            <span>Simulate separate cash veto (R-CASH-SETTLED)</span>
          </label>
        </div>

        <p className="muted" style={{ margin: "0.6rem 0 0", fontSize: "0.82rem" }}>
          {report.infeasible_alternative_note}
        </p>
      </section>

      {/* Side-by-side comparison */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(290px, 1fr))",
          gap: "1rem",
        }}
      >
        <section className="card" aria-label="Actual immutable receipt">
          <div className="section-head">
            <h3>Actual Immutable Receipt</h3>
            <span className="pill bad">{orig.final_action}</span>
          </div>
          <p className="muted" style={{ fontSize: "0.84rem", marginTop: "0.35rem" }}>
            {orig.symbol} · {orig.session_date} · Sector {orig.sector} (
            {orig.current_sector_exposure_pct.toFixed(1)}% + {orig.proposed_addition_pct.toFixed(1)}% ={" "}
            {orig.projected_sector_exposure_pct.toFixed(1)}% vs {orig.sector_cap_pct.toFixed(1)}% cap)
          </p>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem", marginTop: "0.75rem" }}>
            <div className="kpi">
              <span className="eyebrow">Raw Signal</span>
              <strong>{orig.raw_signal} ({orig.composite_score.toFixed(2)})</strong>
            </div>
            <div className="kpi">
              <span className="eyebrow">Fill Qty</span>
              <strong className="num">{orig.fill_qty} / {orig.requested_qty}</strong>
            </div>
            <div className="kpi">
              <span className="eyebrow">Reason ID</span>
              <code>{orig.reason_id}</code>
            </div>
            <div className="kpi">
              <span className="eyebrow">Ledger Mutated</span>
              <strong>{orig.ledger_mutated ? "Yes" : "No"}</strong>
            </div>
          </div>
          <p className="muted" style={{ marginTop: "0.65rem", fontSize: "0.75rem", wordBreak: "break-all" }}>
            SHA-256: <code>{orig.receipt_checksum}</code>
          </p>
        </section>

        <section className="card" aria-label="Hypothetical counterfactual rerun">
          <div className="section-head">
            <h3>Hypothetical What-If Rerun</h3>
            <span
              className={`pill ${
                cf.hypothetical_action === "BUY" || cf.hypothetical_action === "PARTIAL_BUY"
                  ? "ok"
                  : "warn"
              }`}
            >
              {cf.outcome_label}
            </span>
          </div>
          <p style={{ fontSize: "0.86rem", marginTop: "0.35rem" }}>{cf.explanation}</p>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem", marginTop: "0.75rem" }}>
            <div className="kpi">
              <span className="eyebrow">Parameter Changed</span>
              <strong>{cf.changed_parameter}</strong>
            </div>
            <div className="kpi">
              <span className="eyebrow">Approved Qty</span>
              <strong className="num">{cf.approved_qty} / {cf.requested_qty}</strong>
            </div>
            <div className="kpi">
              <span className="eyebrow">Est. Notional</span>
              <strong className="num">{formatInr(cf.estimated_notional_inr)}</strong>
            </div>
            <div className="kpi">
              <span className="eyebrow">Original Untouched</span>
              <strong>{cf.original_ledger_untouched ? "Verified" : "No"}</strong>
            </div>
          </div>
        </section>
      </div>

      {/* Separate Risk Gate Audit */}
      <section className="card">
        <h3>Separate Risk Gate Audit</h3>
        <p className="muted" style={{ margin: "0.2rem 0 0.7rem", fontSize: "0.84rem" }}>
          Each gate is evaluated independently. Relaxing the sector limit cannot bypass another active veto.
        </p>
        <div style={{ overflowX: "auto" }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Rule</th>
                <th>Observed</th>
                <th>Limit</th>
                <th>Result</th>
                <th>Detail</th>
              </tr>
            </thead>
            <tbody>
              {cf.risk_checks.map((rc) => (
                <tr key={rc.rule_id}>
                  <td>
                    <strong>{rc.rule_id}</strong> {rc.label}
                  </td>
                  <td className="num">{rc.observed}</td>
                  <td className="num">{rc.limit}</td>
                  <td>
                    <span className={`pill ${rc.passed ? "ok" : "bad"}`}>
                      {rc.passed ? "PASS" : rc.binding ? "BINDING BLOCK" : "FAIL"}
                    </span>
                  </td>
                  <td className="muted">{rc.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Model Attribution Panel */}
      <section className="card" aria-label="Model contribution attribution">
        <div className="section-head" style={{ flexWrap: "wrap", gap: "0.5rem" }}>
          <div>
            <h3>Model Contribution Attribution</h3>
            <p className="muted" style={{ margin: "0.2rem 0 0", fontSize: "0.84rem" }}>
              Model <code>{attr.model_id}</code> · Horizon {attr.forecast_horizon_sessions}d · Output space{" "}
              <code>{attr.output_space}</code> ({attr.output_unit})
            </p>
          </div>
          <span className={`pill ${attr.attribution_available && attr.additive_reconciled ? "ok" : "warn"}`}>
            {attr.attribution_available ? "Additive reconciled" : "Attribution unavailable"}
          </span>
        </div>

        <p className="muted" style={{ fontSize: "0.84rem", marginTop: "0.5rem" }}>
          {attr.separate_from_risk_veto_note}
        </p>

        {!attr.attribution_available ? (
          <div
            role="alert"
            style={{
              marginTop: "0.75rem",
              padding: "0.8rem 1rem",
              borderRadius: "10px",
              background: "#f8e6e4",
              border: "1px solid #d4a19b",
              color: "#6d2922",
              fontSize: "0.9rem",
            }}
          >
            <strong>Unavailable attribution:</strong> {attr.unavailable_reason}
          </div>
        ) : (
          <>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
                gap: "0.6rem",
                marginTop: "0.75rem",
              }}
            >
              <div className="kpi">
                <span className="eyebrow">Baseline</span>
                <strong className="num">
                  {attr.baseline_value?.toFixed(2)} {attr.output_unit}
                </strong>
              </div>
              <div className="kpi">
                <span className="eyebrow">Sum of Attributions</span>
                <strong className="num">
                  {attr.attribution_sum !== null
                    ? `${attr.attribution_sum >= 0 ? "+" : ""}${attr.attribution_sum.toFixed(2)}`
                    : "—"}{" "}
                  {attr.output_unit}
                </strong>
              </div>
              <div className="kpi">
                <span className="eyebrow">Model Output</span>
                <strong className="num">
                  {attr.model_output_value?.toFixed(2)} {attr.output_unit}
                </strong>
              </div>
              <div className="kpi">
                <span className="eyebrow">Implied Prob (sigmoid)</span>
                <strong className="num">
                  {attr.implied_probability !== null
                    ? `${(attr.implied_probability * 100).toFixed(2)}%`
                    : "—"}
                </strong>
              </div>
            </div>

            <div style={{ marginTop: "0.9rem", display: "flex", flexDirection: "column", gap: "0.5rem" }}>
              {attr.attributions.map((item) => {
                const widthPct = Math.min(100, (Math.abs(item.contribution) / maxAbsAttr) * 100);
                const isPos = item.contribution >= 0;
                return (
                  <div
                    key={item.feature_id}
                    style={{
                      display: "grid",
                      gridTemplateColumns: "minmax(180px, 2fr) 3fr minmax(95px, 1fr)",
                      gap: "0.75rem",
                      alignItems: "center",
                      fontSize: "0.85rem",
                    }}
                  >
                    <div>
                      <strong>{item.feature_id}</strong> {item.label}{" "}
                      <span className="muted">({item.feature_value})</span>
                    </div>
                    <div
                      aria-hidden="true"
                      style={{
                        height: "10px",
                        background: "#ece6dc",
                        borderRadius: "999px",
                        overflow: "hidden",
                      }}
                    >
                      <div
                        style={{
                          width: `${widthPct}%`,
                          height: "100%",
                          background: isPos ? "#4f7c66" : "#b86357",
                          borderRadius: "999px",
                        }}
                      />
                    </div>
                    <div className="num" style={{ textAlign: "right", fontWeight: 600 }}>
                      {isPos ? "+" : ""}
                      {item.contribution.toFixed(2)} {item.unit}
                    </div>
                  </div>
                );
              })}
            </div>

            <p className="muted" style={{ marginTop: "0.75rem", fontSize: "0.82rem" }}>
              {attr.space_integrity_note}
            </p>
          </>
        )}
      </section>
    </div>
  );
}
