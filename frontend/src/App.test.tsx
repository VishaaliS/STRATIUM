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
});
