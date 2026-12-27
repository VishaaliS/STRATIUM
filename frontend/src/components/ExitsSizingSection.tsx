import { useCallback, useEffect, useState } from "react";
import {
  ApiError,
  fetchExitsSizingFixture,
  fetchZeroSharesDemo,
} from "../api";
import type { ExitSizingComparisonReport, SizingAttribution } from "../types";
import { StatePanel } from "./StatePanel";

function fmtInr(v: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(v);
}

function fmtPct(v: number): string {
  return `${(v * 100).toFixed(2)}%`;
}

export function ExitsSizingSection() {
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [report, setReport] = useState<ExitSizingComparisonReport | null>(null);
  const [zeroDemo, setZeroDemo] = useState<SizingAttribution | null>(null);
  const [selectedVariantId, setSelectedVariantId] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback((selectedMode: "success" | "failure") => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    Promise.all([
      fetchExitsSizingFixture(selectedMode, controller.signal),
      fetchZeroSharesDemo(controller.signal).catch(() => null),
    ])
      .then(([rep, zd]) => {
        setReport(rep);
        setZeroDemo(zd);
        if (rep.variants.length > 0) {
          setSelectedVariantId(rep.variants[3]?.config.variant_id ?? rep.variants[0].config.variant_id);
        }
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setReport(null);
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load adaptive exit & sizing attribution."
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

  const activeVariant =
    report?.variants.find((v) => v.config.variant_id === selectedVariantId) ??
    report?.variants[0] ??
    null;

  return (
    <section className="card" aria-labelledby="exits-sizing-heading">
      <div className="section-head">
        <div>
          <p className="eyebrow">STR-012 · Q05 &amp; Q17</p>
          <h2 id="exits-sizing-heading">
            Adaptive Exits &amp; Volatility Sizing Attribution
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
          <label htmlFor="exits-sizing-mode" className="eyebrow">
            Scenario
          </label>
          <select
            id="exits-sizing-mode"
            className="run-select"
            value={mode}
            onChange={(e) => setMode(e.target.value as "success" | "failure")}
          >
            <option value="success">Success · Adaptive vs Fixed 5/10/15d (INFY)</option>
            <option value="failure">Failure · Missing Factors &amp; Gap Stop (PAGEIND)</option>
          </select>
        </div>
      </div>

      {loading ? (
        <StatePanel
          kind="loading"
          title="Loading exit and sizing variants"
          message="Comparing matched holding periods and fixed-risk vs ATR volatility sizing."
        />
      ) : error ? (
        <StatePanel
          kind="error"
          title="Exit & sizing attribution unavailable"
          message={error}
          actionLabel="Retry"
          onAction={() => loadData(mode)}
        />
      ) : report ? (
        <>
          <p className="muted" style={{ marginBottom: "1rem" }}>
            Report <strong>{report.report_id}</strong> · {report.symbol} ·{" "}
            {report.partition} · sha256: {report.checksum.slice(0, 12)}
          </p>

          {report.failure_flags.length > 0 ? (
            <div
              role="status"
              style={{
                display: "flex",
                gap: "0.5rem",
                flexWrap: "wrap",
                marginBottom: "1rem",
              }}
            >
              {report.failure_flags.map((flag) => (
                <span key={flag} className="pill warn">
                  {flag}
                </span>
              ))}
            </div>
          ) : null}

          <h3 style={{ marginBottom: "0.5rem" }}>
            Matched Variants · Exit Timing &amp; Quantity Attribution
          </h3>
          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Variant</th>
                  <th>Sizing</th>
                  <th>Stop Dist</th>
                  <th>Shares</th>
                  <th>Residual</th>
                  <th>Constraint</th>
                  <th>Exit Type</th>
                  <th>Hold</th>
                  <th>Net PnL</th>
                  <th>Overshoot</th>
                  <th>Forgone</th>
                </tr>
              </thead>
              <tbody>
                {report.variants.map((v) => (
                  <tr
                    key={v.config.variant_id}
                    aria-selected={activeVariant?.config.variant_id === v.config.variant_id}
                  >
                    <td>
                      <button
                        type="button"
                        className="nav-tab"
                        style={{
                          padding: "0.2rem 0.4rem",
                          fontWeight:
                            activeVariant?.config.variant_id === v.config.variant_id
                              ? 700
                              : 500,
                        }}
                        onClick={() => setSelectedVariantId(v.config.variant_id)}
                      >
                        {v.config.label}
                      </button>
                    </td>
                    <td>{v.sizing.sizing_mode === "ATR_VOLATILITY" ? "ATR 2×" : "Fixed 5%"}</td>
                    <td className="num">
                      {fmtInr(v.sizing.stop_distance_inr)} ({fmtPct(v.sizing.stop_distance_pct)})
                    </td>
                    <td className="num">{v.sizing.approved_shares}</td>
                    <td className="num">{fmtInr(v.sizing.residual_budget_inr)}</td>
                    <td>
                      <span
                        className={`pill ${
                          v.sizing.binding_constraint === "ZERO_AFFORDABLE"
                            ? "bad"
                            : v.sizing.binding_constraint === "STOCK_CAP"
                            ? "warn"
                            : "ok"
                        }`}
                      >
                        {v.sizing.binding_constraint}
                      </span>
                    </td>
                    <td>
                      <span
                        className={`pill ${
                          v.exit_type === "GAP_THROUGH_STOP" || v.exit_type === "STOP_LOSS"
                            ? "bad"
                            : v.exit_type === "FACTOR_WEAKENING_EXIT" || v.exit_type === "VOLATILITY_EXIT"
                            ? "warn"
                            : "ok"
                        }`}
                      >
                        {v.exit_type}
                      </span>
                    </td>
                    <td className="num">{v.hold_sessions}d</td>
                    <td className="num">{fmtInr(v.net_pnl_inr)}</td>
                    <td className="num">{fmtInr(v.overshoot_inr)}</td>
                    <td className="num">{fmtInr(v.forgone_return_inr)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h3 style={{ marginBottom: "0.5rem" }}>
            Controlled Isolation Deltas (One Axis Held Constant)
          </h3>
          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Axis</th>
                  <th>Comparison</th>
                  <th>Held Constant</th>
                  <th>Hold Δ</th>
                  <th>Shares Δ</th>
                  <th>Net PnL Δ</th>
                  <th>Overshoot Δ</th>
                  <th>Forgone Δ</th>
                </tr>
              </thead>
              <tbody>
                {report.deltas.map((d) => (
                  <tr key={d.comparison_id}>
                    <td>
                      <span className={`pill ${d.axis === "SIZING_POLICY" ? "warn" : "ok"}`}>
                        {d.axis === "SIZING_POLICY" ? "SIZING" : "DURATION"}
                      </span>
                    </td>
                    <td>
                      <strong>{d.label}</strong>
                    </td>
                    <td className="muted">{d.held_constant}</td>
                    <td className="num">{d.hold_sessions_delta >= 0 ? `+${d.hold_sessions_delta}` : d.hold_sessions_delta}d</td>
                    <td className="num">{d.shares_delta >= 0 ? `+${d.shares_delta}` : d.shares_delta}</td>
                    <td className="num">{fmtInr(d.net_pnl_delta_inr)}</td>
                    <td className="num">{fmtInr(d.overshoot_delta_inr)}</td>
                    <td className="num">{fmtInr(d.forgone_return_delta_inr)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {activeVariant ? (
            <div style={{ marginBottom: "1.25rem" }}>
              <h3 style={{ marginBottom: "0.5rem" }}>
                Event Trace · {activeVariant.config.label}
              </h3>
              <p className="muted" style={{ marginBottom: "0.5rem" }}>
                Expiry rule: {activeVariant.config.expiry_rule} ·{" "}
                {activeVariant.sizing.policy_note}
              </p>
              <div style={{ overflowX: "auto" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Event</th>
                      <th>Factor</th>
                      <th>Stop</th>
                      <th>Exit Price</th>
                      <th>Detail</th>
                    </tr>
                  </thead>
                  <tbody>
                    {activeVariant.exit_events.map((ev, idx) => (
                      <tr key={`${ev.session_date}-${ev.event_kind}-${idx}`}>
                        <td>{ev.session_date}</td>
                        <td>
                          <strong>{ev.event_kind}</strong>
                        </td>
                        <td className="num">
                          {ev.factor_score === null ? "MISSING" : ev.factor_score.toFixed(2)}
                        </td>
                        <td className="num">
                          {ev.stop_price_inr === null ? "—" : fmtInr(ev.stop_price_inr)}
                        </td>
                        <td className="num">
                          {ev.exit_price_inr === null ? "—" : fmtInr(ev.exit_price_inr)}
                        </td>
                        <td>{ev.detail}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : null}

          {zeroDemo ? (
            <div
              style={{
                borderTop: "1px solid var(--border, #e2e8f0)",
                paddingTop: "1rem",
              }}
            >
              <h3 style={{ marginBottom: "0.35rem" }}>
                Zero Affordable Shares Boundary Check
              </h3>
              <p className="muted">
                <strong>{zeroDemo.symbol}</strong> @ {fmtInr(zeroDemo.entry_price_inr)} with{" "}
                {fmtInr(zeroDemo.available_cash_inr)} cash →{" "}
                <strong>{zeroDemo.approved_shares} shares</strong> (
                <span className="pill bad">{zeroDemo.binding_constraint}</span>) ·
                residual risk budget {fmtInr(zeroDemo.residual_budget_inr)}.
              </p>
            </div>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
