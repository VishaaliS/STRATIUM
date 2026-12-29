import { useCallback, useEffect, useState } from "react";
import {
  ApiError,
  fetchLabCompare,
  fetchLabConfigs,
  fetchLabFixture,
} from "../api";
import type { ExperimentConfig, PairedComparisonReport } from "../types";
import { AdaptationReplaySection } from "./AdaptationReplaySection";
import { AllocationComparisonSection } from "./AllocationComparisonSection";
import { ExecutionStressSection } from "./ExecutionStressSection";
import { ExitsSizingSection } from "./ExitsSizingSection";
import { ExternalSignalsSection } from "./ExternalSignalsSection";
import { FactorSubstitutionsSection } from "./FactorSubstitutionsSection";
import { FlagshipDecisionSection } from "./FlagshipDecisionSection";
import { ForecastAuditSection } from "./ForecastAuditSection";
import { LabelAuditSection } from "./LabelAuditSection";
import { MembershipSection } from "./MembershipSection";
import { StatePanel } from "./StatePanel";

function fmtPct(v: number | null | undefined): string {
  if (v === null || v === undefined) return "N/A";
  return `${(v * 100).toFixed(2)}%`;
}

function fmtInr(v: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(v);
}

export function ResearchLabPanel() {
  const [showExamples, setShowExamples] = useState(false);
  const [configs, setConfigs] = useState<ExperimentConfig[]>([]);
  const [mode, setMode] = useState<"live" | "fixture">("live");
  const [configA, setConfigA] = useState("e1-base-t60");
  const [configB, setConfigB] = useState("e1-strict-t70");
  const [report, setReport] = useState<PairedComparisonReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchLabConfigs(controller.signal)
      .then((list) => setConfigs(list))
      .catch(() => {
        // Non-fatal; fallback options remain usable when viewing fixture.
      });
    return () => controller.abort();
  }, []);

  const loadComparison = useCallback(
    (selectedMode: "live" | "fixture", a: string, b: string) => {
      const controller = new AbortController();
      setLoading(true);
      setError(null);
      const req =
        selectedMode === "fixture"
          ? fetchLabFixture(controller.signal)
          : fetchLabCompare(
              a,
              b,
              "2020-01-01",
              "2022-12-30",
              controller.signal,
            );

      req
        .then((res) => setReport(res))
        .catch((err) => {
          if (err instanceof DOMException && err.name === "AbortError") return;
          setReport(null);
          setError(
            err instanceof ApiError
              ? err.message
              : "Could not load Research Lab comparison.",
          );
        })
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false);
        });

      return () => controller.abort();
    },
    [],
  );

  useEffect(() => {
    return loadComparison(mode, configA, configB);
  }, [mode, configA, configB, loadComparison]);

  if (loading) {
    return (
      <StatePanel
        kind="loading"
        title="Running controlled comparison"
        message="Comparing allowlisted configurations alongside passive and simple controls on identical development dates."
      />
    );
  }

  return (
    <div
      id="receipt-panel"
      role="tabpanel"
      aria-labelledby="tab-research"
      className="grid-stack"
    >
      <p>
        Shared Command Centre baseline · ₹1,00,000 starting capital · 25% stock
        cap · 20-session expiry.
      </p>
      <section className="card">
        <div className="section-head">
          <h2>Research Lab · Controlled Runs</h2>
          <div
            style={{
              display: "flex",
              gap: "0.75rem",
              flexWrap: "wrap",
              alignItems: "center",
            }}
          >
            <label htmlFor="lab-mode" className="eyebrow">
              Mode
            </label>
            <select
              id="lab-mode"
              className="run-select"
              value={mode}
              onChange={(e) => setMode(e.target.value as "live" | "fixture")}
            >
              <option value="live">Development Run (2020–2022)</option>
              <option value="fixture">Fixture Comparison</option>
            </select>

            <label htmlFor="lab-cfg-a" className="eyebrow">
              Config A
            </label>
            <select
              id="lab-cfg-a"
              className="run-select"
              value={configA}
              disabled={mode === "fixture"}
              onChange={(e) => setConfigA(e.target.value)}
            >
              {(configs.length > 0
                ? configs
                : [
                    {
                      config_id: "e1-base-t60",
                      label: "E1 Baseline (thr 0.60)",
                    },
                  ]
              ).map((c) => (
                <option key={c.config_id} value={c.config_id}>
                  {c.config_id}
                </option>
              ))}
            </select>

            <label htmlFor="lab-cfg-b" className="eyebrow">
              Config B
            </label>
            <select
              id="lab-cfg-b"
              className="run-select"
              value={configB}
              disabled={mode === "fixture"}
              onChange={(e) => setConfigB(e.target.value)}
            >
              {(configs.length > 0
                ? configs
                : [
                    {
                      config_id: "e1-strict-t70",
                      label: "E1 Strict (thr 0.70)",
                    },
                  ]
              ).map((c) => (
                <option key={c.config_id} value={c.config_id}>
                  {c.config_id}
                </option>
              ))}
            </select>
          </div>
        </div>

        {error ? (
          <StatePanel
            kind="error"
            title="Comparison rejected"
            message={error}
            actionLabel="Retry"
            onAction={() => loadComparison(mode, configA, configB)}
          />
        ) : report ? (
          <>
            <p className="muted" style={{ marginBottom: "1rem" }}>
              Pair <strong>{report.pair_id}</strong> · {report.start_date} →{" "}
              {report.end_date} ({report.aligned_sessions} sessions ·{" "}
              {report.partition} · sha256: {report.checksum.slice(0, 12)})
            </p>

            <h3 style={{ marginBottom: "0.5rem" }}>
              Configuration Differences
            </h3>
            {report.config_diff.length === 0 ? (
              <p className="muted" style={{ marginBottom: "1rem" }}>
                No configuration parameter differences between Config A and
                Config B.
              </p>
            ) : (
              <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Parameter</th>
                      <th>{report.run_a.config.config_id}</th>
                      <th>{report.run_b.config.config_id}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.config_diff.map((d) => (
                      <tr key={d.field}>
                        <td>
                          <strong>{d.field}</strong>
                        </td>
                        <td className="num">{String(d.value_a)}</td>
                        <td className="num">{String(d.value_b)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <h3 style={{ marginBottom: "0.5rem" }}>Paired Metric Comparison</h3>
            <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>{report.run_a.config.config_id}</th>
                    <th>{report.run_b.config.config_id}</th>
                    <th>Delta (B − A)</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>Total Return</td>
                    <td className="num">{fmtPct(report.run_a.total_return)}</td>
                    <td className="num">{fmtPct(report.run_b.total_return)}</td>
                    <td className="num">
                      {fmtPct(report.metric_deltas.total_return)}
                    </td>
                  </tr>
                  <tr>
                    <td>Max Drawdown</td>
                    <td className="num">{fmtPct(report.run_a.max_drawdown)}</td>
                    <td className="num">{fmtPct(report.run_b.max_drawdown)}</td>
                    <td className="num">
                      {fmtPct(report.metric_deltas.max_drawdown)}
                    </td>
                  </tr>
                  <tr>
                    <td>Turnover (× capital)</td>
                    <td className="num">{report.run_a.turnover.toFixed(2)}×</td>
                    <td className="num">{report.run_b.turnover.toFixed(2)}×</td>
                    <td className="num">
                      {(report.metric_deltas.turnover ?? 0).toFixed(2)}×
                    </td>
                  </tr>
                  <tr>
                    <td>Avg Exposure</td>
                    <td className="num">{fmtPct(report.run_a.avg_exposure)}</td>
                    <td className="num">{fmtPct(report.run_b.avg_exposure)}</td>
                    <td className="num">
                      {fmtPct(report.metric_deltas.avg_exposure)}
                    </td>
                  </tr>
                  <tr>
                    <td>Transaction Costs</td>
                    <td className="num">
                      {fmtInr(report.run_a.total_costs_inr)}
                    </td>
                    <td className="num">
                      {fmtInr(report.run_b.total_costs_inr)}
                    </td>
                    <td className="num">
                      {fmtInr(report.metric_deltas.total_costs_inr ?? 0)}
                    </td>
                  </tr>
                  <tr>
                    <td>Total Fills</td>
                    <td className="num">{report.run_a.total_fills}</td>
                    <td className="num">{report.run_b.total_fills}</td>
                    <td className="num">
                      {report.metric_deltas.total_fills ?? 0}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            <h3 style={{ marginBottom: "0.5rem" }}>
              Passive &amp; Simple Controls (Aligned Dates &amp; Capital)
            </h3>
            <div style={{ overflowX: "auto" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Control</th>
                    <th>Status</th>
                    <th>Return</th>
                    <th>Max DD</th>
                    <th>Avg Exposure</th>
                    <th>Costs</th>
                    <th>E1 A Excess</th>
                  </tr>
                </thead>
                <tbody>
                  {report.controls.map((c) => (
                    <tr key={c.control_id}>
                      <td>
                        <strong>{c.label}</strong>
                        {c.warning ? (
                          <div className="muted" style={{ fontSize: "0.8rem" }}>
                            {c.warning}
                          </div>
                        ) : null}
                      </td>
                      <td>
                        <span
                          className={`pill ${c.retrospective ? "warn" : "ok"}`}
                        >
                          {c.retrospective
                            ? "RETROSPECTIVE · NON-EXEC"
                            : "EXECUTABLE"}
                        </span>
                      </td>
                      <td className="num">{fmtPct(c.total_return)}</td>
                      <td className="num">{fmtPct(c.max_drawdown)}</td>
                      <td className="num">{fmtPct(c.avg_exposure)}</td>
                      <td className="num">{fmtInr(c.total_costs_inr)}</td>
                      <td className="num">{fmtPct(c.excess_vs_e1_a)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : null}
      </section>
      <FlagshipDecisionSection />
      <MembershipSection />
      <button
        className="nav-tab"
        aria-expanded={showExamples}
        onClick={() => setShowExamples(!showExamples)}
      >
        Synthetic diagnostics {showExamples ? "−" : "+"}
      </button>
      {showExamples && (
        <>
          <p>
            Independent synthetic scenarios. These examples do not measure
            portfolio performance.
          </p>
          <ExitsSizingSection />
          <ExecutionStressSection />
          <LabelAuditSection />
          <ForecastAuditSection />
          <AdaptationReplaySection />
          <AllocationComparisonSection />
          <FactorSubstitutionsSection />
          <ExternalSignalsSection />
        </>
      )}
    </div>
  );
}
