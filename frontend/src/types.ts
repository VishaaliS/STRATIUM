export type PartitionType =
  | "SYNTHETIC"
  | "DEVELOPMENT"
  | "VALIDATION"
  | "FINAL_SEALED";

export type ActionType = "BUY" | "SELL" | "HOLD" | "STAY_OUT";

export interface FactorVote {
  index: number;
  key: string;
  label: string;
  score: number;
  vote: -1 | 0 | 1;
  weight: number;
  evidence: string;
  available: boolean;
}

export interface FactorSnapshot {
  schema_version: string;
  run_id: string;
  instrument: string;
  cutoff: string;
  votes: FactorVote[];
  normalization: string;
}

export interface Decision {
  schema_version: string;
  decision_id: string;
  run_id: string;
  instrument: string;
  as_of_date: string;
  prior_position_qty: number;
  composite_score: number;
  buy_threshold: number;
  raw_signal: ActionType;
  risk_gate_passed: boolean;
  risk_gate_note: string;
  final_action: ActionType;
  proposed_qty: number;
  approved_qty: number;
  reason: string;
}

export interface ExecutionFill {
  fill_id: string;
  decision_id: string;
  side: "BUY" | "SELL";
  instrument: string;
  quantity: number;
  trade_date: string;
  execution_timing: string;
  price_inr: number;
  fee_rate: number;
  gross_amount_inr: number;
  cost_inr: number;
  net_cash_flow_inr: number;
  status: "FILLED";
}

export interface RunManifest {
  schema_version: string;
  run_id: string;
  parent_run_id: string | null;
  partition: PartitionType;
  mode: string;
  data_source: string;
  synthetic: boolean;
  universe: string;
  start_date: string;
  end_date: string;
  as_of_date: string;
  seed: number;
  config_version: string;
  scoring_mode: string;
  allocation_mode: string;
  risk_mode: string;
  execution_mode: string;
  source_revision: string;
  checksum: string;
  currency: "INR";
  permitted_for_read: boolean;
}

export interface TradeReceipt {
  schema_version: string;
  receipt_id: string;
  run_id: string;
  checksum: string;
  manifest: RunManifest;
  factors: FactorSnapshot;
  decision: Decision;
  entry_fill: ExecutionFill | null;
  exit_fill: ExecutionFill | null;
  starting_cash_inr: number;
  ending_cash_inr: number;
  gross_pnl_inr: number;
  total_costs_inr: number;
  net_pnl_inr: number;
  deployed_return: number;
  portfolio_return: number;
  summary: string;
  provenance_note: string;
  warnings: string[];
}

export interface PartitionBoundary {
  name: string;
  partition: string;
  start_date: string;
  end_date: string;
  permitted_for_dev_read: boolean;
  permitted_actions: string;
}

export interface ExposureRecord {
  record_id: string;
  source: string;
  scope: string;
  date_range: string;
  exposure_type: string;
  impact: string;
  notes: string;
}

export interface DataExposureResponse {
  partitions: PartitionBoundary[];
  exposure_inventory: ExposureRecord[];
}

export interface CoverageReport {
  schema_version: string;
  symbol: string;
  vendor_symbol: string;
  benchmark_symbol: string | null;
  currency: string;
  source: string;
  redistribution_terms: string;
  checksum: string;
  first_date: string;
  last_date: string;
  warmup_bars: number;
  development_bars: number;
  total_bars: number;
  duplicate_count: number;
  impossible_count: number;
  missing_vs_benchmark_count: number;
  offline_reusable: boolean;
}

export interface PermittedRangeResponse {
  symbol: string;
  start: string;
  end: string;
  count: number;
  first_date: string | null;
  last_date: string | null;
  partition_note: string;
}

export interface FactorContribution {
  index: number;
  key: string;
  label: string;
  formula: string;
  lookback: string;
  raw_metric: number | null;
  score: number | null;
  weight: number;
  contribution: number | null;
  source_start: string | null;
  source_end: string | null;
  available: boolean;
  evidence: string;
}

export interface DailyScoreExplanation {
  schema_version: string;
  version: string;
  symbol: string;
  benchmark_symbol: string;
  as_of_date: string;
  eligible: boolean;
  blocked_reason: string | null;
  composite_score: number | null;
  buy_threshold: number;
  signal: "BUY" | "STAY_OUT" | "BLOCKED";
  reason: string;
  factors: FactorContribution[];
}

export interface ReconciledBar {
  session_date: string;
  raw_open: number | null;
  raw_high: number | null;
  raw_low: number | null;
  raw_close: number | null;
  raw_volume: number | null;
  adj_close: number | null;
  adj_volume: number | null;
  dividend_cash_inr: number;
  split_factor_applied: number;
  status: "OK" | "ADJUSTED" | "SPECIAL_SESSION" | "MISSING_QUOTE";
  reasons: string[];
}

export interface ReconciliationReport {
  version: string;
  symbol: string;
  entitlement_policy: string;
  split_count: number;
  dividend_count: number;
  special_session_count: number;
  missing_quote_count: number;
  bars: ReconciledBar[];
}

export interface SimulatedFill {
  fill_id: string;
  side: "BUY" | "SELL";
  signal_date: string;
  execution_date: string;
  quantity: number;
  price_inr: number;
  cost_inr: number;
  net_cash_flow_inr: number;
  exit_type: string;
  overshoot_inr: number;
  reason: string;
}

export interface RiskBreachEvent {
  session_date: string;
  event_type: string;
  peak_equity_inr: number;
  observed_equity_inr: number;
  drawdown: number;
  overshoot_inr: number;
  detail: string;
}

export interface TimelineEvent {
  session_date: string;
  signal_date: string | null;
  execution_date: string | null;
  action: string;
  qty: number;
  price_inr: number | null;
  stop_price_inr: number | null;
  cost_inr: number;
  overshoot_inr: number;
  equity_after_inr: number;
  drawdown: number;
  halted: boolean;
  reason: string;
}

export interface PositionTimeline {
  schema_version: string;
  name: string;
  symbol: string;
  start_date: string;
  end_date: string;
  starting_cash_inr: number;
  ending_cash_inr: number;
  gross_pnl_inr: number;
  total_costs_inr: number;
  net_pnl_inr: number;
  peak_equity_inr: number;
  max_drawdown: number;
  halted: boolean;
  fills: SimulatedFill[];
  risk_events: RiskBreachEvent[];
  timeline: TimelineEvent[];
}

export interface ScanCandidate {
  rank: number;
  symbol: string;
  decision_id: string;
  as_of_date: string;
  eligible: boolean;
  signal: "BUY" | "STAY_OUT" | "UNAVAILABLE";
  composite_score: number | null;
  positive_votes: number;
  total_votes: number;
  close_inr: number | null;
  existing_qty: number;
  skipped_reason: string | null;
  reason: string;
}

export interface SessionScanResult {
  schema_version: string;
  universe_id: string;
  as_of_date: string;
  survivorship_warning: string;
  total_symbols: number;
  eligible_count: number;
  buy_candidate_count: number;
  skipped_count: number;
  missing_symbols: string[];
  candidates: ScanCandidate[];
}

export interface AllocationDecision {
  rank: number;
  symbol: string;
  decision_id: string;
  signal_date: string;
  composite_score: number | null;
  target_budget_inr: number;
  price_inr: number | null;
  planned_qty: number;
  estimated_cost_inr: number;
  estimated_notional_inr: number;
  remaining_cash_after_inr: number;
  status: string;
  reason: string;
}

export interface PortfolioFixtureResponse {
  name: string;
  as_of_date: string;
  starting_cash_inr: number;
  equity_inr: number;
  remaining_cash_inr: number;
  survivorship_warning: string;
  allocations: AllocationDecision[];
}
