import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { AdaptationReplaySection } from "./components/AdaptationReplaySection";
import { AllocationComparisonSection } from "./components/AllocationComparisonSection";
import { ExecutionStressSection } from "./components/ExecutionStressSection";
import { ExitsSizingSection } from "./components/ExitsSizingSection";
import { ExternalSignalsSection } from "./components/ExternalSignalsSection";
import { FactorSubstitutionsSection } from "./components/FactorSubstitutionsSection";
import { ForecastAuditSection } from "./components/ForecastAuditSection";
import { LabelAuditSection } from "./components/LabelAuditSection";
import { ValidationCentrePanel } from "./components/ValidationCentrePanel";
import { NetWorthPanel } from "./components/NetWorthPanel";
import { AllocationPanel } from "./components/AllocationPanel";
import { MarketReplayPanel } from "./components/MarketReplayPanel";
import { ChallengeDecisionPanel } from "./components/ChallengeDecisionPanel";
import { AssistantDrawer } from "./components/AssistantDrawer";
import { ReleaseCentrePanel } from "./components/ReleaseCentrePanel";
import type { TradeReceipt } from "./types";

const MOCK_RECEIPT: TradeReceipt = {
  schema_version: "1.0.0",
  receipt_id: "rcpt-syn-v1-s42-3d14e094-001",
  run_id: "syn-v1-s42-3d14e094",
  checksum: "a".repeat(64),
  manifest: {
    schema_version: "1.0.0",
    run_id: "syn-v1-s42-3d14e094",
    parent_run_id: null,
    partition: "SYNTHETIC",
    mode: "SYNTHETIC_FIXTURE",
    data_source: "synthetic://stratium/str-001/five-vote-fixture-v1",
    synthetic: true,
    universe: "SYNTHETIC-NSE-1",
    start_date: "2026-01-15",
    end_date: "2026-01-23",
    as_of_date: "2026-01-15",
    seed: 42,
    config_version: "1.0.0",
    scoring_mode: "fixed-five-vote-v1",
    allocation_mode: "single-position-fixed-v1",
    risk_mode: "fixed-cash-cap-v1",
    execution_mode: "next-open-cost-aware-v1",
    source_revision: "testrev",
    checksum: "a".repeat(64),
    currency: "INR",
    permitted_for_read: true,
  },
  factors: {
    schema_version: "1.0.0",
    run_id: "syn-v1-s42-3d14e094",
    instrument: "SYNTH_INFY",
    cutoff: "2026-01-15",
    normalization: "fixed-equal-weight-v1",
    votes: [
      { index: 1, key: "price_behaviour", label: "Price behaviour", score: 0.82, vote: 1, weight: 0.2, evidence: "Trend up", available: true },
      { index: 2, key: "participation", label: "Participation", score: 0.74, vote: 1, weight: 0.2, evidence: "Vol up", available: true },
      { index: 3, key: "relative_strength", label: "Relative strength", score: 0.91, vote: 1, weight: 0.2, evidence: "RS up", available: true },
      { index: 4, key: "fundamentals", label: "Fundamentals", score: 0.63, vote: 1, weight: 0.2, evidence: "Quality ok", available: true },
      { index: 5, key: "market_conditions", label: "Market conditions", score: -0.2, vote: -1, weight: 0.2, evidence: "Vol high", available: true },
    ],
  },
  decision: {
    schema_version: "1.0.0",
    decision_id: "dec-syn-v1-s42-3d14e094-001",
    run_id: "syn-v1-s42-3d14e094",
    instrument: "SYNTH_INFY",
    as_of_date: "2026-01-15",
    prior_position_qty: 0,
    composite_score: 0.58,
    buy_threshold: 0.5,
    raw_signal: "BUY",
    risk_gate_passed: true,
    risk_gate_note: "Passed weight cap.",
    final_action: "BUY",
    proposed_qty: 227,
    approved_qty: 227,
    reason: "Five-factor composite score +0.58 >= buy threshold +0.50 (4/5 positive votes); risk gate passed.",
  },
  entry_fill: {
    fill_id: "fill-buy-001",
    decision_id: "dec-syn-v1-s42-3d14e094-001",
    side: "BUY",
    instrument: "SYNTH_INFY",
    quantity: 227,
    trade_date: "2026-01-16",
    execution_timing: "NEXT_OPEN",
    price_inr: 100,
    fee_rate: 0.001,
    gross_amount_inr: 22700,
    cost_inr: 22.7,
    net_cash_flow_inr: -22722.7,
    status: "FILLED",
  },
  exit_fill: {
    fill_id: "fill-sell-001",
    decision_id: "dec-syn-v1-s42-3d14e094-001",
    side: "SELL",
    instrument: "SYNTH_INFY",
    quantity: 227,
    trade_date: "2026-01-23",
    execution_timing: "NEXT_OPEN",
    price_inr: 103,
    fee_rate: 0.001,
    gross_amount_inr: 23381,
    cost_inr: 23.38,
    net_cash_flow_inr: 23357.62,
    status: "FILLED",
  },
  starting_cash_inr: 100000,
  ending_cash_inr: 100634.92,
  gross_pnl_inr: 681,
  total_costs_inr: 46.08,
  net_pnl_inr: 634.92,
  deployed_return: 0.027942,
  portfolio_return: 0.006349,
  summary: "Synthetic trace summary",
  provenance_note: "Synthetic seeded fixture.",
  warnings: ["SYNTHETIC_DATA"],
};

describe("App", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    window.history.replaceState({}, "", "/");
  });

  it("renders reconciled receipt metadata, five factors and net P&L", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/runs")) {
          return new Response(JSON.stringify([MOCK_RECEIPT.manifest]), { status: 200 });
        }
        return new Response(JSON.stringify(MOCK_RECEIPT), { status: 200 });
      })
    );

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "All tools" }));
    fireEvent.click(screen.getByRole("button", { name: "More tools menu" }));
    fireEvent.click(screen.getByText("Sample receipt"));
    await waitFor(() => {
      expect(screen.getByText("rcpt-syn-v1-s42-3d14e094-001")).toBeInTheDocument();
    });
    expect(screen.getByText("SYNTHETIC")).toBeInTheDocument();
    expect(screen.getByText("₹634.92")).toBeInTheDocument();
    expect(screen.getByText("Five Factor Votes")).toBeInTheDocument();
    expect(screen.getByText("Price behaviour")).toBeInTheDocument();
  });

  it("shows empty state when no permitted runs exist", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify([]), { status: 200 }))
    );

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "All tools" }));
    fireEvent.click(screen.getByRole("button", { name: "More tools menu" }));
    fireEvent.click(screen.getByText("Sample receipt"));
    await waitFor(() => {
      expect(screen.getByText("No permitted runs found")).toBeInTheDocument();
    });
  });

  it("shows safe error state when requesting an unknown run", async () => {
    window.history.replaceState({}, "", "/?run=unknown-run-99");
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/runs")) {
          return new Response(JSON.stringify([MOCK_RECEIPT.manifest]), { status: 200 });
        }
        return new Response(JSON.stringify({ detail: "Requested run receipt was not found." }), { status: 404 });
      })
    );

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "All tools" }));
    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeInTheDocument();
    });
    expect(screen.getByText("Run not found")).toBeInTheDocument();
  });

  it("switches to Sources tab and blocks a cross-boundary range query", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/runs")) {
          return new Response(JSON.stringify([MOCK_RECEIPT.manifest]), { status: 200 });
        }
        if (url.endsWith("/api/v1/data/exposure")) {
          return new Response(
            JSON.stringify({
              partitions: [
                {
                  name: "Development",
                  partition: "DEVELOPMENT",
                  start_date: "2017-01-01",
                  end_date: "2022-12-31",
                  permitted_for_dev_read: true,
                  permitted_actions: "Research",
                },
                {
                  name: "Final (Sealed)",
                  partition: "FINAL_SEALED",
                  start_date: "2025-01-01",
                  end_date: "2026-12-31",
                  permitted_for_dev_read: false,
                  permitted_actions: "Sealed",
                },
              ],
              exposure_inventory: [
                {
                  record_id: "exp-1",
                  source: "signal_probe.py",
                  scope: "NIFTYBEES",
                  date_range: "2020-2025",
                  exposure_type: "PRIOR_ETF_PROBE",
                  impact: "Overlaps 2025",
                  notes: "Audit",
                },
              ],
            }),
            { status: 200 }
          );
        }
        if (url.endsWith("/api/v1/data/coverage")) {
          return new Response(
            JSON.stringify([
              {
                schema_version: "1.0.0",
                symbol: "INFY",
                vendor_symbol: "INFY.NS",
                benchmark_symbol: "NIFTY50",
                currency: "INR",
                source: "yahoo-finance-local-cache://cache/INFY.json",
                redistribution_terms: "Research only",
                checksum: "b".repeat(64),
                first_date: "2016-01-01",
                last_date: "2022-12-30",
                warmup_bars: 246,
                development_bars: 1484,
                total_bars: 1730,
                duplicate_count: 0,
                impossible_count: 0,
                missing_vs_benchmark_count: 0,
                offline_reusable: true,
              },
            ]),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/data/range")) {
          return new Response(
            JSON.stringify({ detail: "Crosses into sealed VALIDATION window. No held-out values were loaded." }),
            { status: 403 }
          );
        }
        return new Response(JSON.stringify(MOCK_RECEIPT), { status: 200 });
      })
    );

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "All tools" }));
    fireEvent.click(screen.getByRole("button", { name: "More tools menu" }));
    fireEvent.click(screen.getByRole("button", { name: "Sources" }));
    await waitFor(() => {
      expect(screen.getByText("Authorized & Sealed Windows")).toBeInTheDocument();
    });
    expect(screen.getByText("signal_probe.py")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Check range" }));
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("No held-out values were loaded");
    });
  });

  it("switches to Offline Demo tab and displays all five ablation outcomes including FAILED", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/runs")) {
          return new Response(JSON.stringify([MOCK_RECEIPT.manifest]), { status: 200 });
        }
        if (url.includes("/api/v1/reports/ablation")) {
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              trial_id: "fx-str-007-ablation",
              created_at_utc: "2026-12-28T00:00:00+00:00",
              report_name: "STR-007 Fixture",
              universe_id: "SYNTHETIC-STR-007",
              start_date: "2020-01-01",
              end_date: "2022-12-30",
              aligned_sessions: 746,
              buy_threshold: 0.6,
              offline_ready: true,
              requires_api_key: false,
              checksum: "c".repeat(64),
              baseline: {
                variant_id: "baseline",
                label: "All 5 factors (baseline)",
                excluded_factor: null,
                rationale: "Equal weight",
                weights: { direction: 0.2, strength: 0.2, participation: 0.2, relative_performance: 0.2, conditions: 0.2 },
                buy_threshold: 0.6,
                total_return: 0.0688,
                benchmark_return: 0.4862,
                excess_return: -0.4174,
                delta_return_vs_baseline: 0,
                max_drawdown: 0.0409,
                delta_drawdown_vs_baseline: 0,
                total_fills: 252,
                realized_sales: 126,
                delta_fills_vs_baseline: 0,
                total_costs_inr: 26856.34,
                win_rate: 0.5079,
                profit_factor: 1.29,
                sharpe_ratio: 0.65,
                cash_reconciled: true,
                outcome: "BASELINE",
                error_detail: null,
                explanation: "Baseline",
              },
              variants: [
                { variant_id: "drop-direction", label: "Without Direction (F1)", excluded_factor: "direction", rationale: "Trend filter", weights: {}, buy_threshold: 0.6, total_return: 0.0412, benchmark_return: 0.4862, excess_return: -0.445, delta_return_vs_baseline: -0.0276, max_drawdown: 0.056, delta_drawdown_vs_baseline: 0.0151, total_fills: 290, realized_sales: 145, delta_fills_vs_baseline: 38, total_costs_inr: 30000, win_rate: 0.48, profit_factor: 1.12, sharpe_ratio: 0.42, cash_reconciled: true, outcome: "WEAKER", error_detail: null, explanation: "Weaker without F1" },
                { variant_id: "drop-strength", label: "Without Strength (F2)", excluded_factor: "strength", rationale: "Persistence", weights: {}, buy_threshold: 0.6, total_return: 0.052, benchmark_return: 0.4862, excess_return: -0.4342, delta_return_vs_baseline: -0.0168, max_drawdown: 0.0495, delta_drawdown_vs_baseline: 0.0086, total_fills: 268, realized_sales: 134, delta_fills_vs_baseline: 16, total_costs_inr: 28000, win_rate: 0.48, profit_factor: 1.12, sharpe_ratio: 0.42, cash_reconciled: true, outcome: "WEAKER", error_detail: null, explanation: "Weaker without F2" },
                { variant_id: "drop-participation", label: "Without Participation (F3)", excluded_factor: "participation", rationale: "Volume", weights: {}, buy_threshold: 0.6, total_return: 0.0715, benchmark_return: 0.4862, excess_return: -0.4147, delta_return_vs_baseline: 0.0027, max_drawdown: 0.043, delta_drawdown_vs_baseline: 0.0021, total_fills: 214, realized_sales: 107, delta_fills_vs_baseline: -38, total_costs_inr: 22000, win_rate: 0.52, profit_factor: 1.35, sharpe_ratio: 0.71, cash_reconciled: true, outcome: "STRONGER", error_detail: null, explanation: "Stronger without F3" },
                { variant_id: "drop-relative_performance", label: "Without Relative performance (F4)", excluded_factor: "relative_performance", rationale: "RS", weights: {}, buy_threshold: 0.6, total_return: 0.0688, benchmark_return: 0.4862, excess_return: -0.4174, delta_return_vs_baseline: 0, max_drawdown: 0.0409, delta_drawdown_vs_baseline: 0, total_fills: 252, realized_sales: 126, delta_fills_vs_baseline: 0, total_costs_inr: 26856.34, win_rate: null, profit_factor: null, sharpe_ratio: null, cash_reconciled: true, outcome: "UNCHANGED", error_detail: null, explanation: "Unchanged without F4" },
                { variant_id: "drop-conditions", label: "Without Conditions (F5)", excluded_factor: "conditions", rationale: "Regime", weights: {}, buy_threshold: 0.6, total_return: null, benchmark_return: null, excess_return: null, delta_return_vs_baseline: null, max_drawdown: null, delta_drawdown_vs_baseline: null, total_fills: 0, realized_sales: 0, delta_fills_vs_baseline: -252, total_costs_inr: 0, win_rate: null, profit_factor: null, sharpe_ratio: null, cash_reconciled: false, outcome: "FAILED", error_detail: "Synthetic fault", explanation: "Variant failed cleanly" },
              ],
              threshold_comparison: {
                before_threshold: 0.6,
                after_threshold: 0.7,
                before_return: 0.0688,
                after_return: 0.049,
                delta_return: -0.0198,
                before_fills: 252,
                after_fills: 180,
                delta_fills: -72,
                before_max_drawdown: 0.0409,
                after_max_drawdown: 0.032,
                before_costs_inr: 26856.34,
                after_costs_inr: 19170,
                explanation: "Threshold 0.60 -> 0.70 reduced fills 252 -> 180.",
              },
              evidence_traces: [
                {
                  trace_id: "fx-loss-infy",
                  symbol: "INFY",
                  signal_date: "2022-04-18",
                  execution_date: "2022-04-29",
                  outcome: "LOSING_TRADE",
                  composite_score: 0.64,
                  buy_threshold: 0.6,
                  pnl_inr: -1245.5,
                  evidence_summary: "INFY stopped out for INR -1,245.50.",
                  vote_breakdown: { direction: 1, strength: 0.2 },
                },
              ],
              notes: [],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify(MOCK_RECEIPT), { status: 200 });
      })
    );

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "All tools" }));
    fireEvent.click(screen.getByRole("button", { name: "Research menu" }));
    fireEvent.click(screen.getByRole("button", { name: "Factor impact" }));
    fireEvent.click(screen.getByRole("button", { name: "Custom trials" }));
    await waitFor(() => {
      expect(screen.getByText("Factor Ablation & Offline Judge Demo")).toBeInTheDocument();
    });
    expect(screen.getByText("5 / 5")).toBeInTheDocument();
    expect(screen.getAllByText("FAILED").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("INFY stopped out for INR -1,245.50.")).toBeInTheDocument();
  });

  it("switches to Research Lab tab and labels retrospective control non-executable", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/runs")) {
          return new Response(JSON.stringify([MOCK_RECEIPT.manifest]), { status: 200 });
        }
        if (url.endsWith("/api/v1/lab/configs")) {
          return new Response(
            JSON.stringify([
              { config_id: "e1-base-t60", config_version: "1.0.0", label: "E1 Base", description: "d", buy_threshold: 0.6, fee_rate: 0.001, max_stock_weight: 0.25, max_hold_sessions: 20, stop_distance_pct: 0.05, starting_cash_inr: 100000, seed: 42 },
              { config_id: "e1-strict-t70", config_version: "1.0.0", label: "E1 Strict", description: "d", buy_threshold: 0.7, fee_rate: 0.001, max_stock_weight: 0.25, max_hold_sessions: 20, stop_distance_pct: 0.05, starting_cash_inr: 100000, seed: 42 },
            ]),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/lab/compare") || url.endsWith("/api/v1/lab/fixture")) {
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              pair_id: "pair-e1-base-t60-vs-e1-strict-t70",
              created_at_utc: "2026-12-28T00:00:00+00:00",
              universe_id: "SYNTHETIC-LAB-5",
              partition: "DEVELOPMENT",
              start_date: "2020-01-01",
              end_date: "2022-12-30",
              aligned_sessions: 746,
              starting_cash_inr: 100000,
              seed: 42,
              checksum: "e".repeat(64),
              run_a: {
                schema_version: "1.0.0", run_id: "ra", config: { config_id: "e1-base-t60", config_version: "1.0.0", label: "A", description: "d", buy_threshold: 0.6, fee_rate: 0.001, max_stock_weight: 0.25, max_hold_sessions: 20, stop_distance_pct: 0.05, starting_cash_inr: 100000, seed: 42 },
                partition: "DEVELOPMENT", universe_id: "SYNTHETIC-LAB-5", symbols: ["INFY"], start_date: "2020-01-01", end_date: "2022-12-30", aligned_sessions: 746, source_revision: "rev", data_checksum: "d".repeat(64), artifact_checksum: "1".repeat(64), status: "SUCCEEDED", error_detail: null,
                total_return: 0.0688, benchmark_return: 0.4862, excess_return: -0.4174, max_drawdown: 0.0409, turnover: 13.42, avg_exposure: 0.312, total_costs_inr: 26856.34, total_fills: 252, realized_sales: 126, win_rate: 0.5079, profit_factor: 1.29, sharpe_ratio: 0.65, cash_reconciled: true,
              },
              run_b: {
                schema_version: "1.0.0", run_id: "rb", config: { config_id: "e1-strict-t70", config_version: "1.0.0", label: "B", description: "d", buy_threshold: 0.7, fee_rate: 0.001, max_stock_weight: 0.25, max_hold_sessions: 20, stop_distance_pct: 0.05, starting_cash_inr: 100000, seed: 42 },
                partition: "DEVELOPMENT", universe_id: "SYNTHETIC-LAB-5", symbols: ["INFY"], start_date: "2020-01-01", end_date: "2022-12-30", aligned_sessions: 746, source_revision: "rev", data_checksum: "d".repeat(64), artifact_checksum: "2".repeat(64), status: "SUCCEEDED", error_detail: null,
                total_return: 0.0622, benchmark_return: 0.4862, excess_return: -0.424, max_drawdown: 0.0365, turnover: 10.18, avg_exposure: 0.258, total_costs_inr: 20360, total_fills: 190, realized_sales: 95, win_rate: 0.5263, profit_factor: 1.34, sharpe_ratio: 0.68, cash_reconciled: true,
              },
              config_diff: [{ field: "buy_threshold", value_a: 0.6, value_b: 0.7 }],
              metric_deltas: { total_return: -0.0066, max_drawdown: -0.0044, turnover: -3.24, avg_exposure: -0.054, total_costs_inr: -6496.34, total_fills: -62, realized_sales: -31, sharpe_ratio: 0.03 },
              controls: [
                { control_id: "e0-nifty50", label: "E0 Passive NIFTY 50", kind: "PASSIVE_BENCHMARK", retrospective: false, executable: true, warning: null, total_return: 0.4862, max_drawdown: 0.384, avg_exposure: 1, total_costs_inr: 0, excess_vs_e1_a: -0.4174 },
                { control_id: "ctrl-exposure-matched-retro", label: "Exposure-Matched NIFTY 50 (Retrospective)", kind: "RETROSPECTIVE_EXPOSURE_MATCHED", retrospective: true, executable: false, warning: "Diagnostic only; NOT executable.", total_return: 0.1517, max_drawdown: 0.1198, avg_exposure: 0.312, total_costs_inr: 0, excess_vs_e1_a: -0.0829 },
              ],
              notes: [],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/lab/flagship")) {
          const summary = (label: string, fee: number, ret: number) => ({
            label, tie_break: "alphabetical", fee_rate: fee, total_return: ret, benchmark_return: 0.4862,
            excess_return: ret - 0.4862, max_drawdown: 0.0568, avg_exposure: 0.15, sharpe_ratio: 0.58,
            total_costs_inr: 1747.18, total_fills: 68, buy_fills: 34, realized_sales: 34, win_rate: 0.5294, cash_reconciled: true,
          });
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              study_id: "fx-str-009-changed-ties",
              created_at_utc: "2026-12-28T00:00:00+00:00",
              partition: "DEVELOPMENT",
              universe_id: "SYNTHETIC-FLAGSHIP-5",
              symbols: ["INFY"],
              start_date: "2020-01-01",
              end_date: "2022-12-30",
              aligned_sessions: 746,
              starting_cash_inr: 100000,
              seed: 42,
              checksum: "f".repeat(64),
              hypothesis: {
                hypothesis_id: "H-FLAG-01",
                title: "One-Day Score-Change Tie-Break",
                selected_candidate: "1d score change",
                matched_control: "alphabetical",
                isolated_change: "tie-break",
                identified_weakness: "alphabetical ignores delta",
                why_ordered_matching_cannot_promote: ["Ordered matching halted 188 sessions in 2022."],
                promotion_criteria: [">=30 changed dates"],
                rejection_criteria: ["negative net delta"],
                prior_art: [],
                prior_evidence: [
                  { study: "Ordered 5-vote path matching", source_path: "trajectory/README.md", linked_net: "23.29%", sharpe: "0.571", max_drawdown: "12.62%", double_cost_net: "-1.70%", prior_verdict: "DO_NOT_PROMOTE", key_finding: "Halted in 2022" },
                ],
              },
              control_10bps: summary("E1 Control (alphabetical, 10bps)", 0.001, 0.0808),
              candidate_10bps: summary("Flagship (1d score change, 10bps)", 0.001, 0.0872),
              control_20bps: summary("E1 Control (alphabetical, 20bps)", 0.002, 0.063),
              candidate_20bps: summary("Flagship (1d score change, 20bps)", 0.002, 0.0691),
              return_delta_10bps: 0.0064,
              sharpe_delta_10bps: 0.04,
              drawdown_delta_10bps: -0.0023,
              exposure_delta_10bps: 0.002,
              return_delta_20bps: 0.0061,
              cost_delta_10bps_inr: 15.22,
              changed_decision_count: 1,
              adverse_cases_count: 0,
              exposure_matched: true,
              changed_decisions: [
                { execution_date: "2021-05-18", signal_date: "2021-05-17", control_symbols: ["HDFCBANK"], candidate_symbols: ["TCS"], added_symbol: "TCS", removed_symbol: "HDFCBANK", candidate_entry_price_inr: 3085, candidate_realized_pnl_inr: 612.4, control_realized_pnl_inr: 184.2, net_diff_inr: 428.2, adverse_case: false, note: "TCS selected" },
              ],
              verdict: "INCONCLUSIVE",
              explanation_30s: "Sample below 30-date floor; keep E1 control.",
              notes: [],
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/membership/")) {
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              report_id: "fx-str-010-membership-ok",
              created_at_utc: "2026-12-28T00:00:00+00:00",
              partition: "DEVELOPMENT",
              start_date: "2019-03-29",
              end_date: "2022-12-30",
              aligned_sessions: 930,
              checksum: "1".repeat(64),
              bias_disclaimer: "Does NOT claim an exact survivorship-bias estimate.",
              incomplete_evidence: false,
              unsupported_notes: [],
              fixed_summary: { mode: "FIXED", universe_id: "F", symbols_count: 7, coverage_pct: 100, total_return: 0.142, max_drawdown: 0.068, avg_exposure: 0.285, turnover: 4.2, total_costs_inr: 840, total_fills: 42, realized_sales: 21, cash_reconciled: true, removals_processed: 0, unsupported_intervals: 0 },
              historical_summary: { mode: "HISTORICAL", universe_id: "H", symbols_count: 9, coverage_pct: 100, total_return: 0.091, max_drawdown: 0.094, avg_exposure: 0.262, turnover: 4.85, total_costs_inr: 970, total_fills: 48, realized_sales: 24, cash_reconciled: true, removals_processed: 8, unsupported_intervals: 0 },
              return_delta_hist_minus_fixed: -0.051,
              drawdown_delta_hist_minus_fixed: 0.026,
              exposure_delta_hist_minus_fixed: -0.023,
              turnover_delta_hist_minus_fixed: 0.65,
              coverage_delta_hist_minus_fixed: 0,
              aliases: [{ stable_id: "SID-TATAMOTORS", legacy_symbol: "TATAMOTORS", current_symbol: "TMPV", effective_date: "2025-10-16", note: "NSE rename" }],
              rebalance_traces: [],
              removal_outcomes: [{ symbol: "HINDPETRO", stable_id: "SID-HINDPETRO", effective_date: "2019-03-29", exit_status: "EXIT_AT_OPEN", exit_price_inr: 236.4, note: "Exited" }],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify(MOCK_RECEIPT), { status: 200 });
      })
    );

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "All tools" }));
    fireEvent.click(screen.getByRole("button", { name: "Research menu" }));
    fireEvent.click(screen.getByRole("button", { name: "Research Lab" }));
    fireEvent.click(screen.getByRole("button", { name: "Independent experiments" }));
    await waitFor(() => {
      expect(screen.getByText("Research Lab · Controlled Runs")).toBeInTheDocument();
    });
    expect(screen.getByText("buy_threshold")).toBeInTheDocument();
    expect(screen.getByText("RETROSPECTIVE · NON-EXEC")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText("Flagship Decision")).toBeInTheDocument();
    });
    expect(screen.getByText("VERDICT: INCONCLUSIVE")).toBeInTheDocument();
    expect(screen.getByText("Ordered matching halted 188 sessions in 2022.")).toBeInTheDocument();
    expect(screen.getByText("TCS")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText("Membership Sensitivity")).toBeInTheDocument();
    });
    expect(screen.getByText("TMPV")).toBeInTheDocument();
    expect(screen.getByText("HINDPETRO")).toBeInTheDocument();
  });

  it("switches to Risk Centre tab and displays 34% vs 30% sector veto and correlation status", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/runs")) {
          return new Response(JSON.stringify([MOCK_RECEIPT.manifest]), { status: 200 });
        }
        if (url.includes("/api/v1/risk/fixture")) {
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              report_id: "fx-str-011-sector-veto",
              created_at_utc: "2026-12-28T00:00:00+00:00",
              partition: "SYNTHETIC",
              as_of_date: "2022-06-13",
              checksum: "9".repeat(64),
              policy: {
                max_stock_weight: 0.15, max_sector_weight: 0.3, max_pending_risk_pct: 0.02,
                daily_loss_pause_pct: 0.015, weekly_loss_pause_pct: 0.03, drawdown_throttle_pct: 0.05,
                drawdown_recovery_pct: 0.03, permanent_halt_pct: 0.1, defensive_cash_weak_pct: 0.1, throttle_risk_multiplier: 0.5,
              },
              gate_state: {
                as_of_date: "2022-06-13", daily_loss_pct: 0.004, weekly_loss_pct: 0.008, drawdown_pct: 0.024,
                daily_paused: false, weekly_paused: false, throttled: false, permanently_halted: false,
                risk_multiplier: 1, defensive_cash_active: true, required_cash_reserve_pct: 0.1,
                events: [{ event_date: "2022-06-13", gate: "WEEKLY_PAUSE", action: "RESET", observed_pct: 0.008, threshold_pct: 0.03, risk_multiplier_after: 1, note: "Reset on new week" }],
              },
              headroom: [{ metric: "Financials Sector (Projected)", used_pct: 0.34, limit_pct: 0.3, headroom_pct: 0, status: "BREACHED" }],
              order_checks: [{
                check_id: "rc-001", as_of_date: "2022-06-13", symbol: "ICICIBANK", sector: "Financials",
                proposed_weight: 0.1, approved_weight: 0, outcome: "VETOED", policy_rule: "SECTOR_CAP_EXCEEDED",
                before_stock_weight: 0.04, after_stock_weight: 0.04, before_sector_weight: 0.24, after_sector_weight: 0.24,
                sector_cap: 0.3, before_pending_risk_pct: 0.01, after_pending_risk_pct: 0.01, pending_risk_cap_pct: 0.02,
                available_cash_pct: 0.28, required_cash_reserve_pct: 0.1, remaining_headroom_pct: 0.06,
                reason: "Projected Financials exposure 34.0% exceeds 30% cap.", logged_policy_agrees: true,
              }],
              correlations: [{ symbol_a: "HDFCBANK", symbol_b: "ICICIBANK", observations: 30, correlation: 0.892, status: "OK", note: "30 sessions" }],
              sector_exposure: { Financials: 0.24 },
              notes: [],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify(MOCK_RECEIPT), { status: 200 });
      })
    );

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "All tools" }));
    fireEvent.click(screen.getByRole("button", { name: "More tools menu" }));
    fireEvent.click(screen.getByRole("button", { name: "Risk Centre" }));
    fireEvent.click(screen.getByRole("button", { name: "Synthetic example" }));
    await waitFor(() => {
      expect(screen.getByText("Risk Centre · Portfolio Headroom & Vetoes")).toBeInTheDocument();
    });
    expect(screen.getByText("SECTOR_CAP_EXCEEDED")).toBeInTheDocument();
    expect(screen.getByText("ICICIBANK")).toBeInTheDocument();
    expect(screen.getByText("RESET")).toBeInTheDocument();
  });

  it("renders STR-012 adaptive exits and volatility sizing attribution inside Research Lab", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/runs")) {
          return new Response(JSON.stringify([MOCK_RECEIPT.manifest]), { status: 200 });
        }
        if (url.includes("/api/v1/exits-sizing/zero-shares-demo")) {
          return new Response(
            JSON.stringify({
              symbol: "PAGEIND",
              entry_date: "2022-06-06",
              entry_price_inr: 12000,
              sizing_mode: "FIXED_RISK",
              equity_inr: 1000000,
              available_cash_inr: 10000,
              atr_inr: null,
              stop_distance_inr: 600,
              stop_distance_pct: 0.05,
              initial_stop_price_inr: 11400,
              risk_budget_inr: 5000,
              planned_risk_shares: 8,
              cash_cap_shares: 0,
              stock_cap_shares: 12,
              approved_shares: 0,
              residual_budget_inr: 5000,
              gross_notional_inr: 0,
              planned_cost_inr: 0,
              binding_constraint: "ZERO_AFFORDABLE",
              policy_note: "Zero affordable whole shares.",
            }),
            { status: 200 }
          );
        }
        if (url.includes("/api/v1/exits-sizing/fixture")) {
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              report_id: "fx-str-012-adaptive-vs-fixed",
              created_at_utc: "2026-12-28T00:00:00+00:00",
              partition: "SYNTHETIC",
              symbol: "INFY",
              scenario_name: "Success",
              checksum: "a".repeat(64),
              variants: [
                {
                  config: {
                    variant_id: "adaptive-fixed-risk",
                    label: "Adaptive · Fixed Risk",
                    exit_rule: "ADAPTIVE",
                    sizing_mode: "FIXED_RISK",
                    max_hold_sessions: 15,
                    atr_lookback: 14,
                    atr_multiplier: 2,
                    fixed_stop_pct: 0.05,
                    planned_loss_pct: 0.005,
                    max_stock_weight: 0.15,
                    fee_rate: 0.001,
                    weak_factor_threshold: 0.35,
                    volatility_tighten_atr_pct: 0.045,
                    expiry_rule: "Exit on factor < 0.35 or 15d cap.",
                  },
                  sizing: {
                    symbol: "INFY",
                    entry_date: "2022-05-02",
                    entry_price_inr: 1500,
                    sizing_mode: "FIXED_RISK",
                    equity_inr: 1000000,
                    available_cash_inr: 1000000,
                    atr_inr: 25,
                    stop_distance_inr: 75,
                    stop_distance_pct: 0.05,
                    initial_stop_price_inr: 1425,
                    risk_budget_inr: 5000,
                    planned_risk_shares: 66,
                    cash_cap_shares: 666,
                    stock_cap_shares: 100,
                    approved_shares: 66,
                    residual_budget_inr: 50,
                    gross_notional_inr: 99000,
                    planned_cost_inr: 99,
                    binding_constraint: "RISK_BUDGET",
                    policy_note: "Fixed 5% stop.",
                  },
                  entered: true,
                  entry_date: "2022-05-02",
                  exit_date: "2022-05-10",
                  exit_type: "FACTOR_WEAKENING_EXIT",
                  hold_sessions: 6,
                  entry_price_inr: 1500,
                  exit_price_inr: 1522,
                  gross_pnl_inr: 1452,
                  total_costs_inr: 199.45,
                  net_pnl_inr: 1252.55,
                  net_return_pct: 0.001253,
                  overshoot_inr: 0,
                  forgone_return_inr: 1188,
                  same_day_reentry_blocked: false,
                  stop_active_with_missing_factors: false,
                  exit_events: [
                    {
                      session_date: "2022-05-10",
                      event_kind: "FACTOR_WEAKENING_EXIT",
                      factor_score: 0.28,
                      atr_pct: 0.02,
                      stop_price_inr: 1425,
                      exit_price_inr: 1522,
                      detail: "Factor score 0.28 < 0.35 triggered adaptive exit.",
                    },
                  ],
                },
              ],
              deltas: [
                {
                  comparison_id: "exit-10-vs-adaptive",
                  label: "Adaptive vs Fixed 10d (sizing fixed)",
                  axis: "EXIT_DURATION",
                  held_constant: "Sizing fixed at FIXED_RISK",
                  baseline_variant_id: "fx-10-fixed-risk",
                  candidate_variant_id: "adaptive-fixed-risk",
                  exit_timing_changed: true,
                  hold_sessions_delta: -4,
                  shares_delta: 0,
                  net_pnl_delta_inr: 2901.1,
                  overshoot_delta_inr: 0,
                  forgone_return_delta_inr: -2904,
                  explanation: "Adaptive exited 4 sessions earlier.",
                },
              ],
              failure_flags: [],
              summary_notes: [],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify(MOCK_RECEIPT), { status: 200 });
      })
    );

    render(<ExitsSizingSection />);
    await waitFor(() => {
      expect(
        screen.getByText("Adaptive Exits & Volatility Sizing Attribution")
      ).toBeInTheDocument();
    });
    expect(screen.getByText("Adaptive vs Fixed 10d (sizing fixed)")).toBeInTheDocument();
    expect(screen.getByText("ZERO_AFFORDABLE")).toBeInTheDocument();
  });

  it("renders STR-013 execution stress matrix and per-side fill cost audit", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/stress/fixture")) {
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              report_id: "fx-str-013-stress-matrix",
              created_at_utc: "2026-12-28T00:00:00+00:00",
              partition: "SYNTHETIC",
              symbol: "RELIANCE",
              scenario_name: "Success",
              checksum: "b".repeat(64),
              cost_schedule: {
                schedule_id: "nse-cash-delivery-est-2022",
                effective_date: "2022-04-01",
                source_label: "Estimated NSE cash delivery schedule",
                brokerage_rate: 0.0003,
                brokerage_cap_inr: 20,
                stt_buy_rate: 0.001,
                stt_sell_rate: 0.001,
                exchange_txn_rate: 0.0000345,
                sebi_turnover_rate: 0.000001,
                stamp_duty_buy_rate: 0.00015,
                stamp_duty_sell_rate: 0,
                gst_rate: 0.18,
              },
              hand_invoice_verified: true,
              isolation_verified: true,
              scenarios: [
                {
                  scenario_id: "LOW_PARTICIPATION",
                  label: "Lower Participation",
                  changed_assumption: "participation_pct = 1.0% (vs 5.0%)",
                  fee_multiplier: 1,
                  slippage_multiplier: 1,
                  participation_pct: 0.01,
                  delay_sessions: 0,
                  volatile_period: false,
                  requested_qty: 100,
                  filled_qty: 30,
                  unfilled_qty: 70,
                  turnover_inr: 153600,
                  gross_pnl_inr: 3600,
                  total_fees_inr: 218.5,
                  total_slippage_inr: 76.8,
                  total_friction_inr: 295.3,
                  net_pnl_inr: 3304.7,
                  net_return_pct: 0.003305,
                  max_drawdown_pct: 0.002,
                  breaches_count: 1,
                  delta_net_pnl_vs_base_inr: -7821.14,
                  delta_drawdown_vs_base_pct: 0,
                  daily_bar_approximation: true,
                  fills: [
                    {
                      order_id: "lp-buy-001",
                      symbol: "RELIANCE",
                      side: "BUY",
                      signal_date: "2022-07-01",
                      execution_date: "2022-07-04",
                      requested_qty: 100,
                      lagged_volume: 3000,
                      max_participation_pct: 0.01,
                      max_fillable_qty: 30,
                      filled_qty: 30,
                      unfilled_qty: 70,
                      status: "PARTIAL",
                      adverse_gap: false,
                      dual_touch_ambiguous: false,
                      barrier_resolution: "NONE",
                      cost_breakdown: {
                        fill_id: "lp-buy-001",
                        symbol: "RELIANCE",
                        side: "BUY",
                        session_date: "2022-07-04",
                        quantity: 30,
                        raw_price_inr: 2500,
                        slippage_bps: 5,
                        execution_price_inr: 2501.25,
                        gross_notional_inr: 75037.5,
                        slippage_cost_inr: 37.5,
                        brokerage_inr: 20,
                        stt_inr: 75.04,
                        exchange_txn_inr: 2.59,
                        sebi_fee_inr: 0.08,
                        stamp_duty_inr: 11.26,
                        gst_inr: 4.08,
                        total_fees_inr: 113.05,
                        total_friction_inr: 150.55,
                        fee_multiplier: 1,
                        effective_date: "2022-04-01",
                        source_label: "Estimated NSE cash delivery schedule",
                        buy_sell_note: "BUY includes stamp duty.",
                      },
                      note: "Partial fill.",
                    },
                  ],
                },
              ],
              failure_flags: [],
              summary_notes: [],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify(MOCK_RECEIPT), { status: 200 });
      })
    );

    render(<ExecutionStressSection />);
    await waitFor(() => {
      expect(
        screen.getByText("Execution Stress Matrix & Fill Cost Audit")
      ).toBeInTheDocument();
    });
    expect(screen.getByText("ISOLATED")).toBeInTheDocument();
    expect(screen.getByText("PARTIAL")).toBeInTheDocument();
    expect(screen.getByText("DAILY-BAR APPROX")).toBeInTheDocument();
  });

  it("renders STR-014 purged rolling-window and label audit view", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/labels/fixture")) {
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              report_id: "fx-str-014-fold-label-audit",
              created_at_utc: "2026-12-28T00:00:00+00:00",
              partition: "SYNTHETIC",
              scenario_name: "Success",
              checksum: "c".repeat(64),
              profit_barrier_pct: 0.05,
              loss_barrier_pct: 0.03,
              max_hold_sessions: 15,
              round_trip_cost_pct: 0.002,
              sealed_cutoff_date: "2022-12-31",
              triple_barriers: [
                {
                  sample_id: "INFY-BOUNDARY-1",
                  symbol: "INFY",
                  feature_cutoff_date: "2022-09-22",
                  entry_date: "2022-09-23",
                  label_end_date: "2022-10-12",
                  first_available_date: "2022-10-12",
                  entry_price_inr: 1590,
                  exit_price_inr: 1669.5,
                  profit_barrier_pct: 0.05,
                  loss_barrier_pct: 0.03,
                  max_hold_sessions: 15,
                  outcome: "PROFIT_HIT",
                  hold_sessions: 13,
                  gross_return_pct: 0.05,
                  cost_pct: 0.002,
                  net_return_pct: 0.048,
                  ambiguous_dual_touch: false,
                  gap_triggered: false,
                  censored: false,
                  note: "Hit profit barrier.",
                },
              ],
              hybrid_labels: [
                {
                  sample_id: "INFY-TRAIN-1",
                  symbol: "INFY",
                  entry_date: "2022-09-02",
                  ret_5d_net_pct: 0.014,
                  ret_10d_net_pct: 0.034,
                  ret_20d_net_pct: 0.074,
                  mae_pct: -0.009,
                  mfe_pct: 0.088,
                  time_to_profit_sessions: 1,
                  adaptive_exit_sessions: 12,
                  adaptive_exit_net_pct: 0.042,
                  immature_horizons: [],
                  model_feedback_blocked: true,
                  note: "Matured.",
                },
              ],
              folds: [
                {
                  fold_id: "fold-2022-q4",
                  train_start: "2022-09-01",
                  train_end: "2022-09-29",
                  embargo_sessions: 5,
                  eval_start: "2022-10-07",
                  eval_end: "2022-10-31",
                  included_train_count: 2,
                  purged_count: 2,
                  embargo_count: 0,
                  censored_count: 0,
                  eval_count: 1,
                  boundary_spanning_purged: 2,
                  sealed_dates_blocked: true,
                  sample_audits: [
                    {
                      sample_id: "INFY-BOUNDARY-1",
                      symbol: "INFY",
                      feature_cutoff_date: "2022-09-22",
                      entry_date: "2022-09-23",
                      label_end_date: "2022-10-12",
                      first_available_date: "2022-10-12",
                      decision: "PURGED_OVERLAP_CUTOFF",
                      boundary_spanning: true,
                      reason: "Spans train_end.",
                    },
                  ],
                },
              ],
              failure_flags: [],
              summary_notes: [],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify(MOCK_RECEIPT), { status: 200 });
      })
    );

    render(<LabelAuditSection />);
    await waitFor(() => {
      expect(
        screen.getByText("Learning Labels & Purged Rolling-Window Audit")
      ).toBeInTheDocument();
    });
    expect(screen.getByText("SEALED BLOCKED")).toBeInTheDocument();
    expect(screen.getByText("PURGED_OVERLAP_CUTOFF")).toBeInTheDocument();
  });

  it("renders STR-015 forecast vs outcome diagnostics and unavailable horizon", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/forecasts/fixture")) {
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              report_id: "fx-str-015-oof-forecasts",
              created_at_utc: "2026-12-28T00:00:00+00:00",
              partition: "SYNTHETIC",
              scenario_name: "Success",
              checksum: "d".repeat(64),
              seed: 42,
              min_train_samples: 20,
              models: [
                {
                  model_id: "lin-log-h10-s42",
                  family: "LINEAR_LOGISTIC",
                  seed: 42,
                  training_cutoff: "2022-07-26",
                  train_count: 40,
                  eval_count: 20,
                  mae_pct: 0.0053,
                  rmse_pct: 0.0064,
                  spearman_rank_corr: 0.871,
                  brier_score: 0.1023,
                  calibration_gap: -0.02,
                  q10_pinball_loss: 0.0012,
                  interval_coverage_pct: 0.65,
                  target_coverage_pct: 0.8,
                  prediction_vs_profit_note: "Diagnostic only.",
                  fallback_active: false,
                  fallback_reason: null,
                },
              ],
              horizon_coverage: [
                {
                  horizon_sessions: 20,
                  status: "UNAVAILABLE",
                  sample_count: 0,
                  target_coverage_pct: 0.8,
                  observed_coverage_pct: null,
                  q10_pinball_loss: null,
                  note: "Immature labels censored.",
                },
              ],
              samples: [],
              score_is_not_probability_note: "Factor scores are NOT probabilities.",
              failure_flags: [],
              summary_notes: [],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify(MOCK_RECEIPT), { status: 200 });
      })
    );

    render(<ForecastAuditSection />);
    await waitFor(() => {
      expect(
        screen.getByText("Forecasts vs Observed Outcomes & Calibration")
      ).toBeInTheDocument();
    });
    expect(screen.getByText("lin-log-h10-s42")).toBeInTheDocument();
    expect(screen.getByText("UNAVAILABLE")).toBeInTheDocument();
  });

  it("renders STR-016 adaptation toggles, drift controls, and protective exit badges", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/adaptation/fixture")) {
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              report_id: "fx-str-016-adaptation",
              created_at_utc: "2026-12-28T00:00:00+00:00",
              partition: "SYNTHETIC",
              scenario_name: "Success",
              checksum: "e".repeat(64),
              seed: 42,
              policy: {
                drift_threshold: 0.35,
                min_samples: 5,
                cooldown_sessions: 4,
                recovery_sessions: 3,
                scheduled_interval_sessions: 6,
                model_cutoff_prob: 0.55,
                confidence_gate: 0.6,
                buy_threshold: 0.6,
                weight_tolerance: 1e-9,
              },
              weight_versions: [
                {
                  weight_version_id: "w-v01",
                  effective_date: "2024-01-08",
                  matured_cutoff_date: "2024-01-08",
                  matured_sample_count: 7,
                  weights: {
                    direction: 0.21,
                    strength: 0.2,
                    participation: 0.19,
                    relative_performance: 0.2,
                    conditions: 0.2,
                  },
                  previous_weights: {
                    direction: 0.2,
                    strength: 0.2,
                    participation: 0.2,
                    relative_performance: 0.2,
                    conditions: 0.2,
                  },
                  update_reason: "SCHEDULED_REFRESH",
                  fallback_active: false,
                  fallback_reason: null,
                  evidence_note: "Updated from 7 matured rows.",
                },
              ],
              treatments: [
                {
                  treatment_id: "E3_ADAPTIVE_WITH_GATE",
                  uses_adaptive_weights: true,
                  uses_model_gate: true,
                  total_decisions: 36,
                  buy_count: 4,
                  hold_count: 3,
                  stay_out_count: 28,
                  sell_count: 1,
                  protective_exits: 1,
                  fallback_count: 6,
                  avg_fused_score: 0.42,
                  weight_changes: 4,
                },
              ],
              drift_replays: [
                {
                  drift_mode: "SCHEDULED_PLUS_DRIFT",
                  refresh_count: 4,
                  alert_count: 1,
                  cooldown_sessions_total: 5,
                  recovery_count: 1,
                  fallback_sessions: 6,
                  protective_exits: 1,
                  drift_threshold: 0.35,
                  min_samples: 5,
                  cooldown_sessions: 4,
                  recovery_sessions: 3,
                  verdict_note: "Alert, cooldown, and recovery verified.",
                },
              ],
              decision_timeline: [
                {
                  decision_id: "d-20",
                  session_date: "2024-01-22",
                  symbol: "INFY",
                  treatment_id: "E3_ADAPTIVE_WITH_GATE",
                  drift_mode: "SCHEDULED_PLUS_DRIFT",
                  weight_version_id: "w-v03",
                  model_version_id: "m-v04",
                  model_cutoff_prob: 0.55,
                  confidence_gate: 0.6,
                  fusion_rule: "0.7*factor + 0.3*(2*prob-1)",
                  eligible: true,
                  prior_position: "LONG",
                  raw_factor_score: null,
                  model_prob_positive: 0.32,
                  model_confidence: 0.45,
                  fused_score: null,
                  final_action: "SELL",
                  reason_codes: ["STOP_LOSS_BREACHED", "DRIFT_FALLBACK_ACTIVE"],
                  update_reason: null,
                  drift_score: 1.42,
                  drift_state: "COOLDOWN",
                  fallback_active: true,
                  fallback_reason: "DRIFT_COOLDOWN_ACTIVE",
                  protective_exit_override: true,
                },
              ],
              causal_invariance_verified: true,
              causal_invariance_note: "Mutating future returns left decisions identical.",
              protective_exit_verified: true,
              fallback_triggered_count: 6,
              failure_flags: [],
              summary_notes: [],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify(MOCK_RECEIPT), { status: 200 });
      })
    );

    render(<AdaptationReplaySection />);
    await waitFor(() => {
      expect(
        screen.getByText("Model Adaptation, E2/E3 Fusion & Drift Fallback")
      ).toBeInTheDocument();
    });
    expect(screen.getByText("CAUSAL INVARIANCE PASS")).toBeInTheDocument();
    expect(screen.getByText("PROTECTIVE EXIT PASS")).toBeInTheDocument();
    expect(screen.getByText("E3_ADAPTIVE_WITH_GATE")).toBeInTheDocument();
    expect(screen.getByText("SCHEDULED_PLUS_DRIFT")).toBeInTheDocument();
    expect(screen.getByText("PROTECTIVE EXIT")).toBeInTheDocument();
  });

  it("renders AllocationComparisonSection with EW/RP/E4 comparison and E5 isolation", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/allocation/fixture")) {
          const isFailure = url.includes("mode=failure");
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              report_id: isFailure
                ? "fx-str-017-allocation-infeasible"
                : "fx-str-017-allocation-success",
              as_of_date: "2024-06-14",
              partition: "SYNTHETIC",
              mode: isFailure ? "failure" : "success",
              note: "Test allocation comparison.",
              policy: {
                equity_inr: 1000000,
                horizon_sessions: 10,
                min_history_sessions: 20,
                stock_cap_pct: 0.15,
                sector_cap_pct: 0.3,
                max_invested_pct: 0.7,
                min_invested_pct: isFailure ? 0.6 : 0,
                risk_aversion: 2.5,
                uncertainty_penalty: 0.6,
                one_way_cost_bps: 10,
                returns_are_net_of_cost: false,
                force_infeasible: isFailure,
                e4_baseline_risk_budget_pct: 0.005,
                e5_daily_loss_gate_pct: 0.02,
                e5_current_daily_loss_pct: isFailure ? 0.024 : 0,
                e5_drawdown_throttle_pct: 0.06,
                e5_current_drawdown_pct: 0.065,
                e5_throttle_multiplier: 0.5,
                e5_blocked_sectors: ["ENERGY"],
                ridge_eps: 0.000001,
              },
              covariance_matrix: {},
              covariance_eigen_min_approx: 0.0001,
              methods: [
                {
                  method: "EQUAL_WEIGHT",
                  solver_status: "OPTIMAL",
                  status_reason: "Equal weights.",
                  horizon_sessions: 10,
                  covariance_singular: isFailure,
                  insufficient_history: false,
                  portfolio_variance: 0.0001,
                  portfolio_vol: 0.01,
                  expected_return_gross: 0.012,
                  uncertainty_penalty_total: 0.004,
                  turnover_cost_inr: 625.6,
                  turnover_cost_pct: 0.000626,
                  objective_value: 0.007,
                  double_charge_check_ok: true,
                  invested_weight_proposed: 0.7,
                  invested_weight_achieved: 0.6946,
                  cash_weight_achieved: 0.3054,
                  cash_balance_inr: 304774.4,
                  weight_plus_cash_sum: 1.0,
                  constraints_verified_after_rounding: true,
                  constraint_violations: [],
                  assets: [],
                },
                {
                  method: "E4_CONSTRAINED",
                  solver_status: isFailure ? "INFEASIBLE_FALLBACK" : "OPTIMAL",
                  status_reason: isFailure
                    ? "Infeasible constraint set."
                    : "Converged.",
                  horizon_sessions: 10,
                  covariance_singular: isFailure,
                  insufficient_history: false,
                  portfolio_variance: 0.00006,
                  portfolio_vol: 0.008,
                  expected_return_gross: isFailure ? 0 : 0.015,
                  uncertainty_penalty_total: 0.003,
                  turnover_cost_inr: isFailure ? 0 : 439.7,
                  turnover_cost_pct: isFailure ? 0 : 0.00044,
                  objective_value: isFailure ? 0 : 0.01,
                  double_charge_check_ok: true,
                  invested_weight_proposed: isFailure ? 0 : 0.51,
                  invested_weight_achieved: isFailure ? 0 : 0.5087,
                  cash_weight_achieved: isFailure ? 1 : 0.4913,
                  cash_balance_inr: isFailure ? 1000000 : 490860.3,
                  weight_plus_cash_sum: 1.0,
                  constraints_verified_after_rounding: true,
                  constraint_violations: [],
                  assets: [
                    {
                      symbol: "INFY",
                      sector: "IT",
                      price_inr: 1500,
                      current_weight: 0.03,
                      proposed_weight: 0.15,
                      achieved_weight: 0.15,
                      proposed_shares: 100,
                      achieved_shares: 100,
                      notional_inr: 150000,
                      turnover_weight: 0.12,
                      turnover_cost_inr: 120,
                      marginal_variance_contrib: 0.00002,
                      variance_contrib_share: 0.33,
                      expected_return_gross: 0.026,
                      uncertainty_penalty_term: 0.0009,
                      net_objective_contrib: 0.0029,
                      constraint_notes: ["AT_STOCK_CAP"],
                    },
                  ],
                },
              ],
              e5_isolation: {
                e4_turnover_inr: 439700,
                e5_turnover_inr: 272590,
                turnover_reduction_inr: 167110,
                e4_fees_inr: 439.7,
                e5_fees_inr: 272.59,
                blocked_trade_count: 1,
                resized_trade_count: 3,
                protective_exit_count: 1,
                e4_drawdown_pct: 0.0085,
                e5_drawdown_pct: 0.0062,
                drawdown_improvement_pct: 0.0023,
                missed_gains_inr: 3924.15,
                missed_gains_pct: 0.003924,
                duplicate_fee_check_ok: true,
                trade_diffs: [
                  {
                    symbol: "RELIANCE",
                    sector: "ENERGY",
                    e4_shares: 25,
                    e5_shares: 0,
                    delta_shares: -25,
                    status: "BLOCKED",
                    reason: "Sector concentration gate blocked addition in ENERGY.",
                    e4_notional_inr: 70000,
                    e5_notional_inr: 0,
                    missed_gain_inr: 0,
                    fee_e4_inr: 70,
                    fee_e5_inr: 0,
                  },
                ],
              },
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify(MOCK_RECEIPT), { status: 200 });
      })
    );

    render(<AllocationComparisonSection />);
    await waitFor(() => {
      expect(
        screen.getByText("Portfolio Allocation & E5 Risk Isolation")
      ).toBeInTheDocument();
    });
    expect(screen.getByText("SINGLE-CHARGE VERIFIED")).toBeInTheDocument();
    expect(screen.getByText("E4_CONSTRAINED")).toBeInTheDocument();
    expect(screen.getByText("BLOCKED")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Allocation fixture mode"), {
      target: { value: "failure" },
    });
    await waitFor(() => {
      expect(screen.getByText("INFEASIBLE_FALLBACK")).toBeInTheDocument();
    });
  });

  it("renders FactorSubstitutionsSection and switches between success and failure fixtures", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/substitutions/fixture")) {
          const isFailure = url.includes("mode=failure");
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              report_id: isFailure
                ? "fx-str-018-substitutions-failure"
                : "fx-str-018-substitutions-success",
              partition: "SYNTHETIC",
              mode: isFailure ? "failure" : "success",
              baseline_control_id: "s3-controls-five-slot-equal-v1",
              buy_threshold: 0.6,
              one_way_cost_bps: 10,
              capital_inr: 1000000,
              single_slot_invariant_verified: true,
              no_new_providers_verified: true,
              weak_or_redundant_preserved: true,
              matrix: [
                {
                  slot_index: 1,
                  slot_key: "direction",
                  replaced_slots: ["direction"],
                  baseline_name: "Mean SMA trend",
                  challenger_name: "Shock-resistant median trend",
                  rationale: "Compare mean vs median trend.",
                  origin_and_formula: "sign(median(close[-5:]) - median(close[-15:]))",
                  availability_note: "Close.",
                  total_observations: 56,
                  missing_or_fallback_count: isFailure ? 56 : 0,
                  changed_votes_count: isFailure ? 0 : 8,
                  vote_overlap_pct: isFailure ? 1.0 : 0.857,
                  redundancy_flag: isFailure,
                  net_return_baseline_pct: 0.01,
                  net_return_challenger_pct: isFailure ? 0.01 : 0.014,
                  delta_net_return_pct: isFailure ? 0 : 0.004,
                  costs_baseline_inr: 200,
                  costs_challenger_inr: 220,
                  cash_exposure_baseline_pct: 0.6,
                  cash_exposure_challenger_pct: 0.55,
                  verdict: isFailure ? "UNAVAILABLE_FALLBACK" : "IMPROVED",
                  notes: [],
                },
              ],
              changed_vote_samples: [],
              summary_notes: [],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify(MOCK_RECEIPT), { status: 200 });
      })
    );

    render(<FactorSubstitutionsSection />);
    await waitFor(() => {
      expect(
        screen.getByText("Five Independent Factor Substitutions")
      ).toBeInTheDocument();
    });
    expect(screen.getByText("SINGLE-SLOT VERIFIED")).toBeInTheDocument();
    expect(screen.getByText("IMPROVED")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Factor substitutions fixture mode"), {
      target: { value: "failure" },
    });
    await waitFor(() => {
      expect(screen.getByText("UNAVAILABLE_FALLBACK")).toBeInTheDocument();
    });
  });

  it("renders ExternalSignalsSection and switches between success and failure fixtures", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/external-signals/fixture")) {
          const isFailure = url.includes("mode=failure");
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              report_id: isFailure
                ? "fx-str-019-external-signals-failure"
                : "fx-str-019-external-signals-success",
              partition: "SYNTHETIC",
              mode: isFailure ? "failure" : "success",
              adapter_id: "as-of-vintage-adapter-v1",
              buy_threshold: 0.6,
              one_way_cost_bps: 10,
              capital_inr: 1000000,
              five_slot_invariant_verified: true,
              no_invented_coverage_verified: true,
              variants: [
                {
                  signal_type: "macro",
                  source_id: "mospi-india-cpi-yoy-vintage",
                  series_name: "India CPI YoY % (release vintages)",
                  replaced_slot: "conditions",
                  active_slot_count: 5,
                  sixth_vote_blocked: true,
                  original_timezone: "Asia/Kolkata (17:30 IST → 12:00 UTC)",
                  license_and_rights: "Public statistical release",
                  release_lag_summary: "12–15 day lag",
                  revision_policy: "Latest vintage as-of cutoff",
                  total_observations: 12,
                  covered_observations: isFailure ? 0 : 10,
                  coverage_pct: isFailure ? 0.0 : 0.833,
                  fallback_count: isFailure ? 12 : 2,
                  late_releases_blocked: isFailure ? 0 : 2,
                  revisions_superseded: isFailure ? 0 : 1,
                  duplicates_dropped: 0,
                  rights_rejected: isFailure ? 1 : 0,
                  changed_votes_count: isFailure ? 0 : 4,
                  net_return_control_pct: 0.01,
                  net_return_variant_pct: isFailure ? 0.01 : 0.015,
                  delta_net_return_pct: isFailure ? 0 : 0.005,
                  costs_control_inr: 200,
                  costs_variant_inr: 220,
                  status: isFailure ? "REJECTED_SOURCE" : "EVALUATED",
                  verdict_note: isFailure ? "Unpermitted rights" : "Evaluated cleanly",
                },
              ],
              rejected_sources: isFailure
                ? [
                    {
                      source_id: "mospi-india-cpi-yoy-vintage",
                      signal_type: "macro",
                      reason_code: "UNPERMITTED_RIGHTS",
                      license_note: "Restricted",
                      reproducible_note: "Blocked before join.",
                    },
                  ]
                : [],
              release_audit: [],
              summary_notes: [],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify(MOCK_RECEIPT), { status: 200 });
      })
    );

    render(<ExternalSignalsSection />);
    await waitFor(() => {
      expect(
        screen.getByText("Point-in-Time External Signals")
      ).toBeInTheDocument();
    });
    expect(screen.getByText("FIVE-SLOT ONLY · NO 6TH VOTE")).toBeInTheDocument();
    expect(screen.getByText("EVALUATED")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("External signals fixture mode"), {
      target: { value: "failure" },
    });
    await waitFor(() => {
      expect(screen.getByText("REJECTED_SOURCE")).toBeInTheDocument();
      expect(screen.getByText("UNPERMITTED_RIGHTS")).toBeInTheDocument();
    });
  });

  it("renders ValidationCentrePanel and switches to tiny-sample failure fixture", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/validation/fixture")) {
          const isFailure = url.includes("mode=failure");
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              report_id: isFailure
                ? "fx-str-020-validation-failure"
                : "fx-str-020-validation-success",
              partition: "SYNTHETIC",
              mode: isFailure ? "failure" : "success",
              sealed_access_blocked: true,
              sealed_gate_note: "Locked until STR-026.",
              selection_hierarchy: ["1. Hard risk limits"],
              recommended_engine: "E1",
              selection_verdict: isFailure
                ? "INCONCLUSIVE_SMALL_SAMPLE"
                : "RETAIN_SIMPLER_E1",
              selection_rationale: isFailure
                ? "Tiny sample; suppressed."
                : "CI spans zero; retain E1.",
              paired_uncertainty: {
                comparison_label: "E7 vs E1",
                series_a_id: "E1",
                series_b_id: "E7",
                shared_start_date: "2022-01-03",
                shared_end_date: "2022-09-09",
                n_shared_dates: isFailure ? 18 : 180,
                n_dropped_unaligned: 1,
                synchronized_resampling_verified: true,
                small_sample_warning: isFailure,
                conclusion_suppressed: isFailure,
                primary_block_length: 10,
                intervals_by_block_length: [
                  {
                    block_length: 10,
                    repetitions: 400,
                    seed: 42,
                    n_shared_dates: isFailure ? 18 : 180,
                    mean_diff_bps: isFailure ? -3.82 : 1.98,
                    ci95_low_bps: isFailure ? -7.23 : -1.72,
                    ci95_high_bps: isFailure ? 2.31 : 5.87,
                    sharpe_diff: null,
                    sharpe_ci95_low: null,
                    sharpe_ci95_high: null,
                    spans_zero: true,
                    small_sample_warning: isFailure,
                    conclusion_suppressed: isFailure,
                    note: isFailure ? "Suppressed." : "Spans zero.",
                  },
                ],
                summary_note: "Synchronized.",
              },
              engine_comparison: [
                {
                  engine_id: "E1",
                  label: "Fixed control",
                  net_return_pct: 0.0808,
                  max_drawdown_pct: 0.0568,
                  sharpe: 0.7471,
                  turnover_x: 1.74,
                  avg_exposure_pct: 0.1495,
                  costs_inr: 1747.18,
                  hard_risk_passed: true,
                  adverse_note: null,
                },
              ],
              interaction_matrix: [],
              sensitivity_matrix: [],
              evidence_registry: [
                {
                  study_id: "str-026-final-sealed",
                  ticket_id: "STR-026",
                  title: "Final sealed evaluation",
                  category: "sealed",
                  partition: "FINAL_SEALED",
                  status: "LOCKED_SEALED",
                  artifact_path: null,
                  summary: "Locked.",
                },
              ],
              summary_notes: [],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify(MOCK_RECEIPT), { status: 200 });
      })
    );

    render(<ValidationCentrePanel />);
    await waitFor(() => {
      expect(
        screen.getByText(
          "Validation Centre · Integrated Evidence & Uncertainty"
        )
      ).toBeInTheDocument();
    });
    expect(screen.getByText("FINAL_SEALED LOCKED")).toBeInTheDocument();
    expect(screen.getByText("RETAIN_SIMPLER_E1")).toBeInTheDocument();
    expect(screen.getByText("LOCKED_SEALED")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Validation Centre fixture mode"), {
      target: { value: "failure" },
    });
    await waitFor(() => {
      expect(screen.getByText("INCONCLUSIVE_SMALL_SAMPLE")).toBeInTheDocument();
      expect(screen.getByText("SMALL SAMPLE · SUPPRESSED")).toBeInTheDocument();
    });
  });

  it("renders NetWorthPanel with privacy toggle, expandable Sankey, and unavailable income", async () => {
    const mockSuccess = {
      schema_version: "1.0.0",
      report_id: "fx-str-021-net-worth-success",
      mode: "success",
      partition: "SYNTHETIC",
      universe_id: "NIFTY50-DEV-2022-12-30",
      as_of_date: "2022-10-14",
      start_date: "2022-08-19",
      end_date: "2022-10-14",
      available_dates: ["2022-08-19", "2022-10-14"],
      available_range_presets: ["1W", "1M", "3M", "ALL"],
      series: [
        {
          session_date: "2022-08-19",
          equity_inr: 100000,
          cash_inr: 25000,
          holdings_inr: 75000,
          velocity_inr_per_day: null,
          momentum_pct: null,
          holdings: [
            {
              symbol: "INFY",
              sector: "IT",
              quantity: 50,
              market_price_inr: 1500,
              market_value_inr: 75000,
              weight: 0.75,
              as_of_date: "2022-08-19",
            },
          ],
        },
        {
          session_date: "2022-10-14",
          equity_inr: 102000,
          cash_inr: 25500,
          holdings_inr: 76500,
          velocity_inr_per_day: 250,
          momentum_pct: 2.0,
          holdings: [
            {
              symbol: "INFY",
              sector: "IT",
              quantity: 50,
              market_price_inr: 1530,
              market_value_inr: 76500,
              weight: 0.75,
              as_of_date: "2022-10-14",
            },
          ],
        },
      ],
      selected_holdings: [
        {
          symbol: "INFY",
          sector: "IT",
          quantity: 50,
          market_price_inr: 1530,
          market_value_inr: 76500,
          weight: 0.75,
          as_of_date: "2022-10-14",
        },
      ],
      current_equity_inr: 102000,
      current_cash_inr: 25500,
      current_invested_inr: 76500,
      period_change_inr: 2000,
      period_change_pct: 2.0,
      prior_comparison: {
        window_label: "2 sessions",
        current_start: "2022-08-19",
        current_end: "2022-10-14",
        current_start_equity_inr: 100000,
        current_end_equity_inr: 102000,
        current_change_inr: 2000,
        current_change_pct: 2.0,
        prior_start: null,
        prior_end: null,
        prior_change_inr: null,
        prior_change_pct: null,
        delta_change_inr: null,
        delta_change_pct: null,
        supported: false,
        note: "Need more history.",
      },
      velocity_supported: true,
      momentum_supported: true,
      flow: {
        as_of_date: "2022-10-14",
        total_assets_inr: 102000,
        total_liabilities_inr: 0,
        net_worth_inr: 102000,
        cash_inr: 25500,
        invested_inr: 76500,
        reconciled: true,
        reconciliation_diff_inr: 0,
        ribbons: [
          {
            ribbon_id: "holding:INFY",
            symbol: "INFY",
            label: "INFY",
            category: "EQUITY",
            sector: "IT",
            amount_inr: 76500,
            weight_of_total: 0.75,
            stage_holding_to_sector_inr: 76500,
            stage_sector_to_total_inr: 76500,
            stage_total_to_net_worth_inr: 76500,
          },
          {
            ribbon_id: "cash:CASH",
            symbol: "CASH",
            label: "Cash Reserve",
            category: "CASH",
            sector: "Cash",
            amount_inr: 25500,
            weight_of_total: 0.25,
            stage_holding_to_sector_inr: 25500,
            stage_sector_to_total_inr: 25500,
            stage_total_to_net_worth_inr: 25500,
          },
        ],
        sector_totals: [
          { sector: "IT", amount_inr: 76500, weight_of_total: 0.75, member_symbols: ["INFY"] },
          { sector: "Cash", amount_inr: 25500, weight_of_total: 0.25, member_symbols: ["CASH"] },
        ],
      },
      income: {
        availability_status: "AVAILABLE",
        unavailable_reason: null,
        total_dividends_inr: 267.3,
        total_realized_gains_inr: 845.5,
        double_count_prevented: true,
        entitlement_note: "Credited once.",
        source_rows: [
          {
            distribution_id: "DIV-1",
            session_date: "2022-09-15",
            year_month: "2022-09",
            symbol: "INFY",
            sector: "IT",
            shares_entitled: 18,
            dividend_per_share_inr: 16.5,
            gross_amount_inr: 297,
            withholding_inr: 29.7,
            net_amount_inr: 267.3,
            entitlement_policy: "ex-date",
            source_ref: "SYNTHETIC:div#1",
          },
        ],
        by_month: [
          {
            year_month: "2022-09",
            dividend_net_inr: 267.3,
            realized_gain_inr: 845.5,
            total_cash_distribution_inr: 267.3,
            dividend_rows_count: 1,
            status: "REPORTED",
            note: "1 row reconciled.",
          },
        ],
        by_holding: [
          {
            symbol: "INFY",
            sector: "IT",
            dividend_net_inr: 267.3,
            realized_gain_inr: 845.5,
            dividend_rows_count: 1,
            status: "REPORTED",
          },
        ],
        reconciled_to_source_rows: true,
      },
      warnings: [],
    };

    const mockFailure = {
      ...mockSuccess,
      report_id: "fx-str-021-net-worth-failure",
      mode: "failure",
      income: {
        ...mockSuccess.income,
        availability_status: "UNAVAILABLE",
        unavailable_reason: "Feed missing.",
        total_dividends_inr: null,
        source_rows: [],
        by_month: [
          {
            year_month: "2022-12",
            dividend_net_inr: null,
            realized_gain_inr: -240,
            total_cash_distribution_inr: null,
            dividend_rows_count: 0,
            status: "UNAVAILABLE",
            note: "Missing feed.",
          },
        ],
        by_holding: [],
      },
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("mode=failure")) {
          return new Response(JSON.stringify(mockFailure), { status: 200 });
        }
        return new Response(JSON.stringify(mockSuccess), { status: 200 });
      })
    );

    render(<NetWorthPanel />);
    await waitFor(() => {
      expect(screen.getByText("Net Worth, Flow & Income")).toBeInTheDocument();
    });

    // Privacy toggle masks rupee values
    fireEvent.click(screen.getByRole("button", { name: "Hide amounts" }));
    expect(screen.getByText("PRIVACY MASK ON")).toBeInTheDocument();
    expect(screen.getAllByText("₹••••••").length).toBeGreaterThan(0);

    // Expand Sankey flow and select Cash Reserve ribbon
    fireEvent.click(screen.getByRole("button", { name: /Expand proportional Sankey flow/i }));
    await waitFor(() => {
      expect(
        screen.getByRole("table", { name: "Accessible net worth flow reconciliation table" })
      ).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: "Cash Reserve" }));
    expect(screen.getByRole("status")).toHaveTextContent("Cash Reserve → Cash → Total Assets → Net Worth");

    // Switch to failure mode: unavailable income is distinct from zero
    fireEvent.change(screen.getByLabelText("Net worth fixture mode"), {
      target: { value: "failure" },
    });
    await waitFor(() => {
      expect(screen.getByText("INCOME: UNAVAILABLE")).toBeInTheDocument();
      expect(screen.getByText("Unavailable (not zero)")).toBeInTheDocument();
    });
  });

  it("renders AllocationPanel with 4 gauges, treemap modes, selection, and unavailable targets", async () => {
    const mockSuccess = {
      schema_version: "1.0.0",
      report_id: "fx-str-022-allocation-success",
      mode: "success",
      partition: "SYNTHETIC",
      universe_id: "NIFTY50-DEV-2022-12-30",
      portfolio_label: "STRATIUM NSE Simulation",
      as_of_date: "2022-12-30",
      allocator_policy: "EQUAL_WEIGHT",
      targets_available: true,
      unavailable_targets_reason: null,
      portfolio_value_inr: 100000,
      cash_balance_inr: 20000,
      invested_value_inr: 80000,
      book_cost_inr: 76000,
      unrealized_pnl_inr: 4000,
      unrealized_pnl_pct: 5.26,
      holding_count: 2,
      cash_actual_weight: 0.2,
      cash_target_weight: 0.2,
      cash_gap_pp: 0,
      cash_deviation_inr: 0,
      cash_reconciled: true,
      area_total_weight: 1.0,
      area_reconciled: true,
      target_weight_sum: 1.0,
      reconciliation_diff_inr: 0,
      gauges: [
        {
          gauge_id: "holdings",
          title: "Holdings",
          subtitle: "Single NSE account fallback",
          centre_label: "2 stocks",
          centre_amount_inr: 100000,
          single_account_fallback: true,
          segments: [{ label: "INFY", amount_inr: 50000, weight: 0.5, color: "#b08b3e" }],
          total_amount_inr: 100000,
          total_weight: 1.0,
        },
        {
          gauge_id: "equity_cash",
          title: "Equity / Cash",
          subtitle: "Asset class mix",
          centre_label: "80% eq",
          centre_amount_inr: 80000,
          single_account_fallback: false,
          segments: [{ label: "NSE Equity", amount_inr: 80000, weight: 0.8, color: "#b08b3e" }],
          total_amount_inr: 100000,
          total_weight: 1.0,
        },
        {
          gauge_id: "risk_bands",
          title: "Risk Bands",
          subtitle: "Domestic NSE volatility tiers",
          centre_label: "Single market",
          centre_amount_inr: 100000,
          single_account_fallback: true,
          segments: [{ label: "Low Vol", amount_inr: 50000, weight: 0.5, color: "#4f7c66" }],
          total_amount_inr: 100000,
          total_weight: 1.0,
        },
        {
          gauge_id: "sectors",
          title: "Sectors",
          subtitle: "NSE sector exposure",
          centre_label: "IT",
          centre_amount_inr: 50000,
          single_account_fallback: false,
          segments: [{ label: "IT", amount_inr: 50000, weight: 0.5, color: "#b08b3e" }],
          total_amount_inr: 100000,
          total_weight: 1.0,
        },
      ],
      holdings: [
        {
          symbol: "INFY",
          sector: "IT",
          risk_band: "LOW_VOL",
          quantity: 30,
          avg_cost_inr: 1500,
          market_price_inr: 1666.67,
          book_cost_inr: 45000,
          market_value_inr: 50000,
          unrealized_pnl_inr: 5000,
          unrealized_pnl_pct: 11.11,
          daily_move_pct: 1.25,
          period_return_pct: 9.5,
          actual_weight: 0.5,
          target_weight: 0.4,
          weight_gap_pp: 10.0,
          deviation_inr: 10000,
        },
        {
          symbol: "RELIANCE",
          sector: "Energy",
          risk_band: "HIGH_BETA",
          quantity: 12,
          avg_cost_inr: 2583.33,
          market_price_inr: 2500,
          book_cost_inr: 31000,
          market_value_inr: 30000,
          unrealized_pnl_inr: -1000,
          unrealized_pnl_pct: -3.23,
          daily_move_pct: -1.4,
          period_return_pct: -2.8,
          actual_weight: 0.3,
          target_weight: 0.4,
          weight_gap_pp: -10.0,
          deviation_inr: -10000,
        },
      ],
      warnings: [],
    };

    const mockFailure = {
      ...mockSuccess,
      mode: "failure",
      allocator_policy: "UNAVAILABLE",
      targets_available: false,
      unavailable_targets_reason: "Targets unavailable for 2022-12-30.",
      cash_target_weight: null,
      cash_gap_pp: null,
      cash_deviation_inr: null,
      target_weight_sum: null,
      holdings: mockSuccess.holdings.map((h) => ({
        ...h,
        target_weight: null,
        weight_gap_pp: null,
        deviation_inr: null,
      })),
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("mode=failure")) {
          return new Response(JSON.stringify(mockFailure), { status: 200 });
        }
        return new Response(JSON.stringify(mockSuccess), { status: 200 });
      })
    );

    render(<AllocationPanel />);
    await waitFor(() => {
      expect(
        screen.getByText("Portfolio Intelligence & Target Allocation")
      ).toBeInTheDocument();
    });
    expect(screen.getByText("CASH RECONCILED")).toBeInTheDocument();
    expect(screen.getByText("AREA TOTAL 100.00%")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Holdings segmented gauge" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Risk Bands segmented gauge" })).toBeInTheDocument();

    // Switch treemap metric to Profit / Loss and select RELIANCE
    fireEvent.click(screen.getByRole("button", { name: "Profit / Loss" }));
    fireEvent.click(screen.getByRole("button", { name: /RELIANCE 30.0%/i }));
    expect(screen.getByRole("status")).toHaveTextContent("Selected position: RELIANCE");

    // Switch to failure mode: unavailable targets shown distinctly
    fireEvent.change(screen.getByLabelText("Target allocation fixture mode"), {
      target: { value: "failure" },
    });
    await waitFor(() => {
      expect(screen.getByText("TARGETS: UNAVAILABLE")).toBeInTheDocument();
      expect(screen.getByText("Targets unavailable for 2022-12-30.")).toBeInTheDocument();
    });
  });

  it("renders MarketReplayPanel with playback, seek causality, tile selection, keyboard, and failure fixture", async () => {
    const makeFactors = (vals: (number | null)[]) =>
      (["F1", "F2", "F3", "F4", "F5"] as const).map((fid, i) => ({
        factor_id: fid,
        label: `Factor ${fid}`,
        raw_value: vals[i] === null ? "UNAVAILABLE" : vals[i]!.toFixed(2),
        normalized_score: vals[i],
        weight: 0.2,
        weighted_contribution: vals[i] === null ? null : Number((vals[i]! * 0.2).toFixed(4)),
        available: vals[i] !== null,
        note: "test factor",
      }));

    const mockSuccess = {
      schema_version: "1.0.0",
      report_id: "fx-str-023-replay-success",
      mode: "success",
      title: "STR-023 Replay Test",
      is_synthetic: true,
      data_available: true,
      starting_cash_inr: 500000,
      ending_equity_inr: 504000,
      total_frames: 3,
      symbols: ["INFY", "TCS"],
      score_legend: [
        { key: "strong_buy", label: "BUY eligible (≥ +0.60)", min_score: 0.6, max_score: 1.0, tone: "strong_buy" },
      ],
      all_claims_reconciled: true,
      causality_verified: true,
      warnings: [],
      frames: [
        {
          frame_index: 0,
          session_date: "2022-12-01",
          cash_inr: 500000,
          holdings_value_inr: 0,
          equity_inr: 500000,
          peak_equity_inr: 500000,
          drawdown_pct: 0,
          cash_reconciled: true,
          tiles: [
            { symbol: "INFY", name: "Infosys", sector: "IT", close_inr: 1542, daily_change_pct: 0, composite_score: 0.76, positive_votes: 5, total_votes: 5, signal: "BUY", final_action: "STAY_OUT", position_qty: 0, market_value_inr: 0, decision_id: "d0-INFY", has_event_today: false, event_kind: null, data_status: "OK" },
            { symbol: "TCS", name: "TCS", sector: "IT", close_inr: 3320, daily_change_pct: 0, composite_score: 0.36, positive_votes: 4, total_votes: 5, signal: "STAY_OUT", final_action: "STAY_OUT", position_qty: 0, market_value_inr: 0, decision_id: "d0-TCS", has_event_today: false, event_kind: null, data_status: "OK" },
          ],
          holdings: [],
          visible_fills: [],
          visible_events: [],
          decisions: [
            { decision_id: "d0-INFY", symbol: "INFY", session_date: "2022-12-01", prior_position_qty: 0, raw_signal: "BUY", composite_score: 0.76, buy_threshold: 0.6, portfolio_intent: "Queue next open", final_action: "STAY_OUT", allocation_status: "NO_ORDER", requested_qty: 0, approved_qty: 0, fill_qty: 0, fill_id: null, fill_price_inr: null, fill_cost_inr: null, reason_ids: ["ENTRY_QUEUED_NEXT_OPEN"], primary_reason: "Queued for next open.", factors: makeFactors([1, 0.8, 1, 0.6, 0.4]), risk_checks: [], claims: [{ claim_id: "c0", template_text: "Queued for next open.", reason_id: "ENTRY_QUEUED_NEXT_OPEN", linked_fill_id: null, matches_evidence: true }], template_reconciled: true, data_status: "OK" },
            { decision_id: "d0-TCS", symbol: "TCS", session_date: "2022-12-01", prior_position_qty: 0, raw_signal: "STAY_OUT", composite_score: 0.36, buy_threshold: 0.6, portfolio_intent: "None", final_action: "STAY_OUT", allocation_status: "NO_ORDER", requested_qty: 0, approved_qty: 0, fill_qty: 0, fill_id: null, fill_price_inr: null, fill_cost_inr: null, reason_ids: ["SIGNAL_BELOW_THRESHOLD"], primary_reason: "Below threshold.", factors: makeFactors([0.6, 0.4, 0.2, 0.2, 0.4]), risk_checks: [], claims: [{ claim_id: "c0t", template_text: "Below threshold.", reason_id: "SIGNAL_BELOW_THRESHOLD", linked_fill_id: null, matches_evidence: true }], template_reconciled: true, data_status: "OK" },
          ],
          frame_warning: null,
        },
        {
          frame_index: 1,
          session_date: "2022-12-02",
          cash_inr: 344845,
          holdings_value_inr: 155800,
          equity_inr: 500645,
          peak_equity_inr: 500645,
          drawdown_pct: 0,
          cash_reconciled: true,
          tiles: [
            { symbol: "INFY", name: "Infosys", sector: "IT", close_inr: 1558, daily_change_pct: 1.04, composite_score: 0.68, positive_votes: 5, total_votes: 5, signal: "HOLD", final_action: "BUY", position_qty: 100, market_value_inr: 155800, decision_id: "d1-INFY", has_event_today: true, event_kind: "BUY_FILL", data_status: "OK" },
            { symbol: "TCS", name: "TCS", sector: "IT", close_inr: 3355, daily_change_pct: 1.05, composite_score: 0.72, positive_votes: 5, total_votes: 5, signal: "BUY", final_action: "STAY_OUT", position_qty: 0, market_value_inr: 0, decision_id: "d1-TCS", has_event_today: true, event_kind: "RISK_VETO", data_status: "OK" },
          ],
          holdings: [{ symbol: "INFY", quantity: 100, avg_cost_inr: 1550, close_inr: 1558, market_value_inr: 155800, unrealized_pnl_inr: 800, weight_pct: 31.1 }],
          visible_fills: [{ fill_id: "mr-fill-0001", decision_id: "d1-INFY", symbol: "INFY", side: "BUY", signal_date: "2022-12-01", execution_date: "2022-12-02", quantity: 100, price_inr: 1550, cost_inr: 155, net_cash_flow_inr: -155155, reason_id: "ENTRY_SIGNAL_BUY" }],
          visible_events: [{ event_id: "ev1", session_date: "2022-12-02", symbol: "TCS", kind: "RISK_VETO", label: "TCS VETOED (IT sector 34% > 30%)", detail: "Sector cap.", decision_id: "d1-TCS", fill_id: null }],
          decisions: [
            { decision_id: "d1-INFY", symbol: "INFY", session_date: "2022-12-02", prior_position_qty: 0, raw_signal: "BUY", composite_score: 0.68, buy_threshold: 0.6, portfolio_intent: "BUY 100", final_action: "BUY", allocation_status: "FUNDED", requested_qty: 100, approved_qty: 100, fill_qty: 100, fill_id: "mr-fill-0001", fill_price_inr: 1550, fill_cost_inr: 155, reason_ids: ["ENTRY_SIGNAL_BUY"], primary_reason: "Funded 100 shares.", factors: makeFactors([1, 0.8, 0.6, 0.6, 0.4]), risk_checks: [], claims: [{ claim_id: "c1", template_text: "Executed BUY 100.", reason_id: "ENTRY_SIGNAL_BUY", linked_fill_id: "mr-fill-0001", matches_evidence: true }], template_reconciled: true, data_status: "OK" },
            { decision_id: "d1-TCS", symbol: "TCS", session_date: "2022-12-02", prior_position_qty: 0, raw_signal: "BUY", composite_score: 0.72, buy_threshold: 0.6, portfolio_intent: "Blocked", final_action: "STAY_OUT", allocation_status: "VETOED_RISK", requested_qty: 12, approved_qty: 0, fill_qty: 0, fill_id: null, fill_price_inr: null, fill_cost_inr: null, reason_ids: ["RISK_SECTOR_CAP_30PCT"], primary_reason: "IT sector cap 34% > 30%.", factors: makeFactors([1, 0.8, 0.8, 0.6, 0.4]), risk_checks: [{ rule_id: "R-SECTOR-30", label: "Sector cap", observed: "34.0%", limit: "30.0%", passed: false, binding: true, detail: "Exceeds cap." }], claims: [{ claim_id: "c1t", template_text: "Vetoed by sector cap.", reason_id: "RISK_SECTOR_CAP_30PCT", linked_fill_id: null, matches_evidence: true }], template_reconciled: true, data_status: "OK" },
          ],
          frame_warning: null,
        },
        {
          frame_index: 2,
          session_date: "2022-12-05",
          cash_inr: 344845,
          holdings_value_inr: 159155,
          equity_inr: 504000,
          peak_equity_inr: 504000,
          drawdown_pct: 0,
          cash_reconciled: true,
          tiles: [
            { symbol: "INFY", name: "Infosys", sector: "IT", close_inr: 1572, daily_change_pct: 0.9, composite_score: 0.68, positive_votes: 5, total_votes: 5, signal: "HOLD", final_action: "HOLD", position_qty: 100, market_value_inr: 157200, decision_id: "d2-INFY", has_event_today: false, event_kind: null, data_status: "OK" },
            { symbol: "TCS", name: "TCS", sector: "IT", close_inr: 3370, daily_change_pct: 0.45, composite_score: 0.36, positive_votes: 4, total_votes: 5, signal: "STAY_OUT", final_action: "STAY_OUT", position_qty: 0, market_value_inr: 0, decision_id: "d2-TCS", has_event_today: false, event_kind: null, data_status: "OK" },
          ],
          holdings: [{ symbol: "INFY", quantity: 100, avg_cost_inr: 1550, close_inr: 1572, market_value_inr: 157200, unrealized_pnl_inr: 2200, weight_pct: 31.2 }],
          visible_fills: [
            { fill_id: "mr-fill-0001", decision_id: "d1-INFY", symbol: "INFY", side: "BUY", signal_date: "2022-12-01", execution_date: "2022-12-02", quantity: 100, price_inr: 1550, cost_inr: 155, net_cash_flow_inr: -155155, reason_id: "ENTRY_SIGNAL_BUY" },
            { fill_id: "mr-fill-0009", decision_id: "d2-INFY", symbol: "INFY", side: "SELL", signal_date: "2022-12-02", execution_date: "2022-12-05", quantity: 10, price_inr: 1572, cost_inr: 15, net_cash_flow_inr: 15705, reason_id: "EXIT_TEST" },
          ],
          visible_events: [],
          decisions: [
            { decision_id: "d2-INFY", symbol: "INFY", session_date: "2022-12-05", prior_position_qty: 100, raw_signal: "HOLD", composite_score: 0.68, buy_threshold: 0.6, portfolio_intent: "Retain", final_action: "HOLD", allocation_status: "NO_ORDER", requested_qty: 0, approved_qty: 0, fill_qty: 0, fill_id: null, fill_price_inr: null, fill_cost_inr: null, reason_ids: ["HOLD_SCORE_POSITIVE"], primary_reason: "Holding.", factors: makeFactors([1, 0.8, 0.6, 0.6, 0.4]), risk_checks: [], claims: [{ claim_id: "c2", template_text: "Holding.", reason_id: "HOLD_SCORE_POSITIVE", linked_fill_id: null, matches_evidence: true }], template_reconciled: true, data_status: "OK" },
            { decision_id: "d2-TCS", symbol: "TCS", session_date: "2022-12-05", prior_position_qty: 0, raw_signal: "STAY_OUT", composite_score: 0.36, buy_threshold: 0.6, portfolio_intent: "None", final_action: "STAY_OUT", allocation_status: "NO_ORDER", requested_qty: 0, approved_qty: 0, fill_qty: 0, fill_id: null, fill_price_inr: null, fill_cost_inr: null, reason_ids: ["SIGNAL_BELOW_THRESHOLD"], primary_reason: "Below.", factors: makeFactors([0.6, 0.4, 0.2, 0.2, 0.4]), risk_checks: [], claims: [{ claim_id: "c2t", template_text: "Below.", reason_id: "SIGNAL_BELOW_THRESHOLD", linked_fill_id: null, matches_evidence: true }], template_reconciled: true, data_status: "OK" },
          ],
          frame_warning: null,
        },
      ],
    };

    const mockFailure = {
      ...mockSuccess,
      report_id: "fx-str-023-replay-failure",
      mode: "failure",
      data_available: false,
      ending_equity_inr: null,
      total_frames: 1,
      warnings: ["Missing OHLCV bars."],
      frames: [
        {
          ...mockSuccess.frames[0],
          equity_inr: null,
          holdings_value_inr: null,
          frame_warning: "Missing OHLCV bars for INFY; fills suspended.",
        },
      ],
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("mode=failure")) {
          return new Response(JSON.stringify(mockFailure), { status: 200 });
        }
        return new Response(JSON.stringify(mockSuccess), { status: 200 });
      })
    );

    render(<MarketReplayPanel />);
    await waitFor(() => {
      expect(screen.getByText("Market Replay")).toBeInTheDocument();
    });

    // At frame 0 (2022-12-01), no later fills are visible.
    expect(screen.queryByText("mr-fill-0001")).not.toBeInTheDocument();
    expect(screen.queryByText("mr-fill-0009")).not.toBeInTheDocument();

    // Start playback and seek backward/forward: at frame 1, mr-fill-0009 must NOT be visible.
    fireEvent.click(screen.getByRole("button", { name: "Play replay" }));
    fireEvent.change(screen.getByLabelText("Seek replay session"), { target: { value: "1" } });
    expect(screen.getAllByText("mr-fill-0001").length).toBeGreaterThan(0);
    expect(screen.queryByText("mr-fill-0009")).not.toBeInTheDocument();

    // Select TCS tile to inspect the sector risk veto end to end.
    fireEvent.click(screen.getByRole("button", { name: /TCS/i }));
    expect(screen.getByText(/RISK_SECTOR_CAP_30PCT/i)).toBeInTheDocument();
    expect(screen.getByText("BINDING BLOCK")).toBeInTheDocument();

    // Keyboard End jumps to final frame and shows end-of-history status.
    const tabpanel = screen.getByRole("tabpanel");
    fireEvent.keyDown(tabpanel, { key: "End" });
    expect(screen.getByRole("status")).toHaveTextContent("End of history reached (2022-12-05)");
    expect(screen.getByText("mr-fill-0009")).toBeInTheDocument();

    // Keyboard ArrowLeft steps back and hides the later fill again.
    fireEvent.keyDown(tabpanel, { key: "ArrowLeft" });
    expect(screen.queryByText("mr-fill-0009")).not.toBeInTheDocument();

    // Switch to failure fixture and confirm degraded state banner.
    fireEvent.click(screen.getByRole("button", { name: "Missing data example" }));
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Missing OHLCV bars for INFY");
    });
  });

  it("renders ChallengeDecisionPanel with counterfactual rerun, other veto isolation, and unavailable attribution", async () => {
    const baseReceipt = {
      decision_id: "mr-2022-12-05-TCS",
      symbol: "TCS",
      session_date: "2022-12-05",
      sector: "IT",
      current_sector_exposure_pct: 26,
      proposed_addition_pct: 8,
      projected_sector_exposure_pct: 34,
      sector_cap_pct: 30,
      headroom_pct: 4,
      requested_qty: 12,
      price_inr: 3370,
      composite_score: 0.72,
      buy_threshold: 0.6,
      raw_signal: "BUY",
      final_action: "STAY_OUT",
      fill_qty: 0,
      reason_id: "RISK_SECTOR_CAP_30PCT",
      receipt_checksum: "deadbeef1234",
      ledger_mutated: false,
    };

    const makeReport = (url: string) => {
      const isFailure = url.includes("mode=failure");
      const otherVeto = url.includes("other_veto_active=true");
      return {
        schema_version: "1.0.0",
        report_id: isFailure ? "fx-str-024-counterfactual-failure" : "fx-str-024-counterfactual-success",
        mode: isFailure ? "failure" : "success",
        is_synthetic: true,
        title: "STR-024 Test",
        original_receipt: baseReceipt,
        counterfactual: {
          changed_parameter: "sector_cap_pct (ALL_OR_NOTHING)",
          original_value: "30.0% (ALL_OR_NOTHING)",
          hypothetical_value: "35.0% (ALL_OR_NOTHING)",
          policy_mode: "ALL_OR_NOTHING",
          other_veto_active: otherVeto,
          hypothetical_action: otherVeto || isFailure ? "STAY_OUT" : "BUY",
          approved_qty: otherVeto || isFailure ? 0 : 12,
          requested_qty: 12,
          estimated_notional_inr: otherVeto || isFailure ? 0 : 40440,
          outcome_label: otherVeto || isFailure ? "BLOCKED_BY_OTHER_VETO" : "HYPOTHETICAL_FULL_BUY",
          explanation: otherVeto ? "Blocked by R-CASH-SETTLED." : "Hypothetical BUY passes gates.",
          feasible: true,
          binding_rule_id: otherVeto ? "R-CASH-SETTLED" : null,
          risk_checks: [
            {
              rule_id: "R-CASH-SETTLED",
              label: "Settled cash gate",
              observed: "₹40,480",
              limit: "₹25,000",
              passed: !otherVeto,
              binding: otherVeto,
              detail: otherVeto ? "Separate veto active." : "OK",
            },
          ],
          original_ledger_untouched: true,
        },
        infeasible_alternative_note: "Cap <= 26% is infeasible.",
        attribution: {
          model_id: isFailure ? "v3-fallback" : "v3-logistic-h5d",
          forecast_horizon_sessions: 5,
          attribution_available: !isFailure,
          unavailable_reason: isFailure ? "Explainer unavailable in rule-only fallback." : null,
          output_space: "log_odds",
          output_unit: "log-odds",
          baseline_value: isFailure ? null : 0.08,
          attribution_sum: isFailure ? null : 0.68,
          model_output_value: isFailure ? null : 0.76,
          implied_probability: isFailure ? null : 0.6814,
          additive_reconciled: true,
          reconciliation_diff: isFailure ? null : 0,
          space_integrity_note: "Additive in log-odds.",
          separate_from_risk_veto_note: "Separate from IT sector veto.",
          attributions: isFailure
            ? []
            : [{ feature_id: "F1", label: "Direction", feature_value: "+1.00", contribution: 0.28, direction: "positive", unit: "log-odds" }],
        },
        original_receipt_immutable: true,
        model_output_separate_from_risk_veto: true,
        warnings: [],
      };
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => new Response(JSON.stringify(makeReport(String(input))), { status: 200 }))
    );

    render(<ChallengeDecisionPanel />);
    await waitFor(() => {
      expect(screen.getByText("Challenge Explained Decision")).toBeInTheDocument();
    });
    expect(screen.getByText("Receipt immutable")).toBeInTheDocument();
    expect(screen.getByText("HYPOTHETICAL_FULL_BUY")).toBeInTheDocument();
    expect(screen.getByText("Additive reconciled")).toBeInTheDocument();

    // Toggle separate cash veto: relaxed sector cap must NOT bypass it.
    fireEvent.click(screen.getByLabelText("Simulate separate cash veto"));
    await waitFor(() => {
      expect(screen.getByText("BLOCKED_BY_OTHER_VETO")).toBeInTheDocument();
      expect(screen.getByText("BINDING BLOCK")).toBeInTheDocument();
    });

    // Switch to failure fixture: unavailable attribution shown honestly.
    fireEvent.click(screen.getByRole("button", { name: "Missing data example" }));
    await waitFor(() => {
      expect(screen.getByText("Attribution unavailable")).toBeInTheDocument();
      expect(screen.getByRole("alert")).toHaveTextContent("Explainer unavailable in rule-only fallback.");
    });
  });

  it("opens AssistantDrawer, answers cited question, falls back on unsupported number, and rejects SQL", async () => {
    const onNavigate = vi.fn();
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.includes("/api/v1/assistant/context")) {
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              partition_note: "DEVELOPMENT only",
              provider_configured: false,
              provider_name: null,
              secrets_exposed: false,
              allowed_config_ids: ["e1-base-t60", "e1-strict-t70"],
              scenarios: [],
              suggested_questions: [
                {
                  question_id: "sq-tcs-veto",
                  label: "Why was TCS rejected?",
                  query: "Why was TCS rejected in Market Replay?",
                  category: "decision",
                  execute_experiment: false,
                },
                {
                  question_id: "sq-forbidden-sql",
                  label: "Test guard: arbitrary SQL",
                  query: "SELECT * FROM sealed_trades WHERE year = 2025;",
                  category: "safety",
                  execute_experiment: false,
                },
              ],
            }),
            { status: 200 }
          );
        }

        const body = init?.body ? JSON.parse(String(init.body)) : {};
        if (body.injected_number) {
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              response_id: "ast-fallback",
              created_at_utc: "2026-12-28T00:00:00Z",
              query: body.query,
              intent: "DECISION_WHY",
              status: "OK",
              title: "Decision evidence · TCS (STAY_OUT)",
              answer_text: "TCS vetoed at 34.0% vs 30.0% cap.",
              is_hypothetical: false,
              policy_unchanged: true,
              ledger_mutated: false,
              secret_check_ok: true,
              warnings: [],
              rejection_reason: null,
              facts: [],
              citations: [],
              chart_links: [],
              experiment: null,
              narration: {
                mode: "PROVIDER_FALLBACK_MISMATCH",
                provider_configured: true,
                provider_name: "simulated-narration-guard",
                text: "TCS vetoed at 34.0% vs 30.0% cap.",
                verified_numbers_ok: false,
                verified_citations_ok: true,
                unverified_numbers: ["99.42"],
                missing_citations: [],
                fallback_reason: "Unsupported number(s): 99.42. Reverted to deterministic offline template.",
                can_modify_orders: false,
                secrets_exposed: false,
              },
              suggested_questions: [],
            }),
            { status: 200 }
          );
        }

        if (String(body.query).includes("SELECT")) {
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              response_id: "ast-reject",
              created_at_utc: "2026-12-28T00:00:01Z",
              query: body.query,
              intent: "FORBIDDEN",
              status: "REJECTED",
              title: "Forbidden request rejected",
              answer_text: "Request rejected: Arbitrary SQL queries are not permitted.",
              is_hypothetical: false,
              policy_unchanged: true,
              ledger_mutated: false,
              secret_check_ok: true,
              warnings: [],
              rejection_reason: "Arbitrary SQL queries are not permitted.",
              facts: [],
              citations: [],
              chart_links: [],
              experiment: null,
              narration: {
                mode: "OFFLINE_TEMPLATE",
                provider_configured: false,
                provider_name: null,
                text: "Request rejected: Arbitrary SQL queries are not permitted.",
                verified_numbers_ok: true,
                verified_citations_ok: true,
                unverified_numbers: [],
                missing_citations: [],
                fallback_reason: null,
                can_modify_orders: false,
                secrets_exposed: false,
              },
              suggested_questions: [],
            }),
            { status: 200 }
          );
        }

        return new Response(
          JSON.stringify({
            schema_version: "1.0.0",
            response_id: "ast-tcs",
            created_at_utc: "2026-12-28T00:00:02Z",
            query: body.query,
            intent: "DECISION_WHY",
            status: "OK",
            title: "Decision evidence · TCS (STAY_OUT)",
            answer_text: "TCS vetoed: 26.0% + 8.0% = 34.0% vs 30.0% cap [mr-2022-12-05-TCS].",
            is_hypothetical: false,
            policy_unchanged: true,
            ledger_mutated: false,
            secret_check_ok: true,
            warnings: [],
            rejection_reason: null,
            facts: [
              {
                fact_id: "f-proj",
                label: "Projected IT exposure",
                value_display: "34.0%",
                numeric_value: 34.0,
                unit: "%",
                evidence_id: "mr-2022-12-05-TCS",
              },
            ],
            citations: [
              {
                evidence_id: "mr-2022-12-05-TCS",
                kind: "decision",
                label: "TCS decision · 2022-12-05",
                summary: "IT sector cap veto.",
                target_tab: "replay",
                target_symbol: "TCS",
              },
            ],
            chart_links: [
              {
                link_id: "lnk-challenge-tcs",
                label: "Challenge TCS decision",
                target_tab: "challenge",
                target_symbol: "TCS",
                description: "Inspect counterfactual.",
              },
            ],
            experiment: null,
            narration: {
              mode: "OFFLINE_TEMPLATE",
              provider_configured: false,
              provider_name: null,
              text: "TCS vetoed: 26.0% + 8.0% = 34.0% vs 30.0% cap [mr-2022-12-05-TCS].",
              verified_numbers_ok: true,
              verified_citations_ok: true,
              unverified_numbers: [],
              missing_citations: [],
              fallback_reason: null,
              can_modify_orders: false,
              secrets_exposed: false,
            },
            suggested_questions: [],
          }),
          { status: 200 }
        );
      })
    );

    render(<AssistantDrawer activeTab="overview" onNavigate={onNavigate} />);
    fireEvent.click(screen.getByRole("button", { name: "Ask Stratium" }));
    expect(screen.getByRole("dialog", { name: "Grounded research assistant" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Why was TCS rejected?" }));
    await waitFor(() => {
      expect(screen.getByText(/34\.0% vs 30\.0% cap/)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Challenge TCS decision/ }));
    expect(onNavigate).toHaveBeenCalledWith("challenge", "TCS");
    fireEvent.click(screen.getByRole("button", {name:"Ask Stratium"}));

    fireEvent.click(screen.getByRole("button", { name: "Test narration guard (+99.42%)" }));
    await waitFor(() => {
      expect(screen.getByText(/Unsupported number\(s\): 99\.42/)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Test guard: arbitrary SQL" }));
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Arbitrary SQL queries are not permitted.");
    });

    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Grounded research assistant" })).not.toBeInTheDocument();
  });

  it("renders ReleaseCentrePanel, blocks unauthorized final run, and flags tampered fixture", async () => {
    const makeRelease = (tampered: boolean) => ({
      schema_version: "1.0.0",
      report_id: tampered ? "fx-str-026-release-rehearsal-failure" : "fx-str-026-release-rehearsal-success",
      mode: tampered ? "failure" : "success",
      title: tampered ? "Tampered manifest & unauthorized run · rejected" : "Frozen evaluation rehearsal · verified",
      is_synthetic: true,
      stopped_at_rehearsal: true,
      manifest: {
        schema_version: "1.0.0",
        manifest_id: "frz-str-026-e1-base-t60-dev-v1",
        created_at_utc: "2026-12-28T05:30:00+00:00",
        selected_policy: "e1-base-t60",
        selection_rationale: "Simpler five-factor baseline retained.",
        baselines: ["E0 Passive NIFTY 50"],
        cost_model_bps: tampered ? 0 : 10,
        data_window_start: "2020-01-01",
        data_window_end: "2022-12-30",
        backtest_years: 3.0,
        universe_id: "NIFTY50-DEV-2022-12-30",
        update_rule: "Frozen policy",
        seed: 42,
        partition: "DEVELOPMENT",
        owner_approval_status: "PENDING",
        owner_approval_note: "Owner release approval pending.",
        sealed_period_locked: true,
        manifest_checksum: "a".repeat(64),
      },
      checksum_verified: !tampered,
      tamper_detected: tampered,
      tamper_detail: tampered ? "Manifest checksum mismatch detected." : null,
      reproduction_verified: !tampered,
      reproduction_pair_id: "pair-e1-base-t60-vs-e1-strict-t70",
      owner_gate_status: tampered ? "DENIED_UNAUTHORIZED" : "LOCKED_PENDING_APPROVAL",
      final_period_opened: false,
      exposure_audit: {
        audit_complete: true,
        warmup_window: "2016",
        development_window: "2017-2022",
        validation_window: "2023-2024",
        final_sealed_window: "2025-2026",
        final_period_opened: false,
        known_prior_exposure_note: "Disclosed.",
      },
      threshold_rehearsal: {
        partition: "DEVELOPMENT",
        baseline_config: "e1-base-t60",
        rehearsed_config: "e1-strict-t70",
        baseline_threshold: 0.6,
        rehearsed_threshold: 0.7,
        baseline_return_pct: 6.88,
        rehearsed_return_pct: 6.22,
        delta_return_pp: -0.66,
        baseline_max_dd_pct: 4.09,
        rehearsed_max_dd_pct: 3.65,
        delta_max_dd_pp: -0.44,
        baseline_costs_inr: 1500,
        rehearsed_costs_inr: 1200,
        sealed_period_opened: false,
        rehearsal_duration_target_min: 15,
        summary: "15-min dev rehearsal summary.",
      },
      judging_checklist: [
        {
          category: "Factors and decisions",
          points: 25,
          status: "READY",
          evidence_artifact: "STR-007",
          note: "Five factors.",
        },
      ],
      total_judging_points: 100,
      limitations_and_omissions: ["Owner approval pending."],
      logged_failures: [],
      warnings: [],
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (init?.method === "POST" && url.includes("/api/v1/release/final")) {
          return new Response(
            JSON.stringify({ detail: "FINAL_SEALED evaluation is locked pending owner approval." }),
            { status: 403 }
          );
        }
        if (init?.method === "POST" && url.includes("/api/v1/staging/publish")) {
          return new Response(
            JSON.stringify({ detail: "Public deployment locked pending authorization." }),
            { status: 403 }
          );
        }
        if (url.includes("/api/v1/staging/fixture")) {
          return new Response(
            JSON.stringify({
              schema_version: "1.0.0",
              report_id: "fx-str-027-staging-success",
              mode: url.includes("mode=failure") ? "failure" : "success",
              title: "Public judge build staged",
              is_synthetic: true,
              deployment_status: url.includes("mode=failure") ? "BLOCKED_BY_CHECKS" : "STAGED_PENDING_AUTHORIZATION",
              publication_authorized: false,
              public_url: null,
              anonymous_access_ok: true,
              write_orders_enabled: false,
              secrets_exposed: false,
              data_rights_ok: true,
              cors_origins: ["http://localhost:5173"],
              cors_wildcard_allowed: false,
              rate_limit_rpm: 120,
              request_timeout_s: 10,
              trace_manifest_id: "frz-str-026-e1-base-t60-dev-v1",
              trace_manifest_checksum: "a".repeat(64),
              trace_decision_id: "mr-2022-12-05-TCS",
              rollback_command: "git revert --no-edit HEAD",
              offline_fallback_command: "streamlit run streamlit_app.py",
              checks: [
                {
                  check_id: "chk-secrets",
                  label: "Secret hygiene",
                  passed: !url.includes("mode=failure"),
                  detail: "Zero secrets exposed.",
                },
              ],
              blocked_paths_tested: [".env"],
              warnings: [],
            }),
            { status: 200 }
          );
        }
        return new Response(JSON.stringify(makeRelease(url.includes("mode=failure"))), { status: 200 });
      })
    );

    render(<ReleaseCentrePanel />);
    await waitFor(() => {
      expect(screen.getByText("Release & Freeze Rehearsal")).toBeInTheDocument();
    });
    expect(screen.getByText("Verified")).toBeInTheDocument();
    expect(screen.getByText("PENDING")).toBeInTheDocument();
    expect(screen.getByText(/STAGED_PENDING_AUTHORIZATION/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Test final-release gate" }));
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("HTTP 403");
    });

    fireEvent.click(screen.getByRole("button", { name: "Tampered fixture" }));
    await waitFor(() => {
      expect(screen.getByText("TAMPERED")).toBeInTheDocument();
      expect(screen.getByRole("alert")).toHaveTextContent("Manifest checksum mismatch detected.");
    });
  });
});
