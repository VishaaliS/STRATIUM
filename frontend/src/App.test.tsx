import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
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
    fireEvent.click(screen.getByRole("tab", { name: "Sources" }));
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
    fireEvent.click(screen.getByRole("tab", { name: "Offline Demo" }));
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
    fireEvent.click(screen.getByRole("tab", { name: "Research Lab" }));
    await waitFor(() => {
      expect(screen.getByText("Research Lab · Controlled Runs")).toBeInTheDocument();
    });
    expect(screen.getByText("buy_threshold")).toBeInTheDocument();
    expect(screen.getByText("RETROSPECTIVE · NON-EXEC")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText("Flagship Decision · STR-009")).toBeInTheDocument();
    });
    expect(screen.getByText("VERDICT: INCONCLUSIVE")).toBeInTheDocument();
    expect(screen.getByText("Ordered matching halted 188 sessions in 2022.")).toBeInTheDocument();
    expect(screen.getByText("TCS")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText("Membership Sensitivity · STR-010")).toBeInTheDocument();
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
    fireEvent.click(screen.getByRole("tab", { name: "Risk Centre" }));
    await waitFor(() => {
      expect(screen.getByText("Risk Centre · Portfolio Headroom & Vetoes")).toBeInTheDocument();
    });
    expect(screen.getByText("SECTOR_CAP_EXCEEDED")).toBeInTheDocument();
    expect(screen.getByText("ICICIBANK")).toBeInTheDocument();
    expect(screen.getByText("RESET")).toBeInTheDocument();
  });
});
