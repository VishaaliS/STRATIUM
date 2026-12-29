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

export interface DrawdownEpisode {
  peak_date: string;
  peak_equity_inr: number;
  trough_date: string;
  trough_equity_inr: number;
  recovery_date: string | null;
  max_drawdown: number;
  recovered: boolean;
}

export interface MonthlyPerformanceRow {
  year_month: string;
  sessions: number;
  is_complete_month: boolean;
  start_equity_inr: number;
  end_equity_inr: number;
  net_pnl_inr: number;
  strategy_return: number;
  benchmark_return: number;
  excess_return: number;
  target_return: number;
  target_hit: boolean;
  buy_fills: number;
  realized_sales: number;
  costs_inr: number;
}

export interface AnnualPerformanceRow {
  year: number;
  months_count: number;
  complete_months: number;
  strategy_return: number;
  benchmark_return: number;
  excess_return: number;
  target_hits: number;
  realized_sales: number;
  costs_inr: number;
  max_drawdown: number;
}

export interface E0E1ComparisonReport {
  schema_version: string;
  report_name: string;
  universe_id: string;
  start_date: string;
  end_date: string;
  aligned_sessions: number;
  meets_two_year_minimum: boolean;
  starting_cash_inr: number;
  e1_ending_equity_inr: number;
  e0_ending_equity_inr: number;
  e1_total_return: number;
  e0_total_return: number;
  excess_total_return: number;
  total_costs_inr: number;
  total_fills: number;
  realized_sales: number;
  win_rate: number | null;
  profit_factor: number | null;
  sharpe_ratio: number | null;
  target_return_monthly: number;
  target_hits: number;
  total_months: number;
  cash_reconciled: boolean;
  benchmark_dates_aligned: boolean;
  drawdown_episode: DrawdownEpisode;
  monthly_rows: MonthlyPerformanceRow[];
  annual_rows: AnnualPerformanceRow[];
}

export interface FactorAblationVariant {
  variant_id: string;
  label: string;
  excluded_factor: string | null;
  rationale: string;
  weights: Record<string, number>;
  buy_threshold: number;
  total_return: number | null;
  benchmark_return: number | null;
  excess_return: number | null;
  delta_return_vs_baseline: number | null;
  max_drawdown: number | null;
  delta_drawdown_vs_baseline: number | null;
  total_fills: number;
  realized_sales: number;
  delta_fills_vs_baseline: number;
  total_costs_inr: number;
  win_rate: number | null;
  profit_factor: number | null;
  sharpe_ratio: number | null;
  cash_reconciled: boolean;
  outcome: "BASELINE" | "STRONGER" | "WEAKER" | "UNCHANGED" | "FAILED";
  error_detail: string | null;
  explanation: string;
}

export interface ThresholdComparison {
  before_threshold: number;
  after_threshold: number;
  before_return: number;
  after_return: number;
  delta_return: number;
  before_fills: number;
  after_fills: number;
  delta_fills: number;
  before_max_drawdown: number;
  after_max_drawdown: number;
  before_costs_inr: number;
  after_costs_inr: number;
  explanation: string;
}

export interface EvidenceTraceItem {
  trace_id: string;
  symbol: string;
  signal_date: string;
  execution_date: string | null;
  outcome: "LOSING_TRADE" | "WINNING_TRADE" | "SKIPPED_VETO";
  composite_score: number | null;
  buy_threshold: number;
  pnl_inr: number | null;
  evidence_summary: string;
  vote_breakdown: Record<string, number>;
}

export interface AblationReport {
  schema_version: string;
  trial_id: string;
  created_at_utc: string;
  report_name: string;
  universe_id: string;
  start_date: string;
  end_date: string;
  aligned_sessions: number;
  buy_threshold: number;
  offline_ready: boolean;
  requires_api_key: boolean;
  checksum: string;
  baseline: FactorAblationVariant;
  variants: FactorAblationVariant[];
  threshold_comparison: ThresholdComparison | null;
  evidence_traces: EvidenceTraceItem[];
  notes: string[];
}

export interface ExperimentConfig {
  config_id: string;
  config_version: string;
  label: string;
  description: string;
  buy_threshold: number;
  fee_rate: number;
  max_stock_weight: number;
  max_hold_sessions: number;
  stop_distance_pct: number;
  starting_cash_inr: number;
  seed: number;
}

export interface ExperimentRunRecord {
  schema_version: string;
  run_id: string;
  config: ExperimentConfig;
  partition: string;
  universe_id: string;
  symbols: string[];
  start_date: string;
  end_date: string;
  aligned_sessions: number;
  source_revision: string;
  data_checksum: string;
  artifact_checksum: string;
  status: "SUCCEEDED" | "FAILED";
  error_detail: string | null;
  total_return: number;
  benchmark_return: number;
  excess_return: number;
  max_drawdown: number;
  turnover: number;
  avg_exposure: number;
  total_costs_inr: number;
  total_fills: number;
  realized_sales: number;
  win_rate: number | null;
  profit_factor: number | null;
  sharpe_ratio: number | null;
  cash_reconciled: boolean;
}

export interface ControlResult {
  control_id: string;
  label: string;
  kind: string;
  retrospective: boolean;
  executable: boolean;
  warning: string | null;
  total_return: number;
  max_drawdown: number;
  avg_exposure: number;
  total_costs_inr: number;
  excess_vs_e1_a: number;
}

export interface ConfigDiffItem {
  field: string;
  value_a: number | string;
  value_b: number | string;
}

export interface PairedComparisonReport {
  schema_version: string;
  pair_id: string;
  created_at_utc: string;
  universe_id: string;
  partition: string;
  start_date: string;
  end_date: string;
  aligned_sessions: number;
  starting_cash_inr: number;
  seed: number;
  checksum: string;
  run_a: ExperimentRunRecord;
  run_b: ExperimentRunRecord;
  config_diff: ConfigDiffItem[];
  metric_deltas: Record<string, number | null>;
  controls: ControlResult[];
  notes: string[];
}

export interface PriorArtCitation {
  citation_id: string;
  authors_or_source: string;
  title: string;
  url: string;
  relevance: string;
}

export interface PriorEvidenceRow {
  study: string;
  source_path: string;
  linked_net: string;
  sharpe: string;
  max_drawdown: string;
  double_cost_net: string;
  prior_verdict: "DO_NOT_PROMOTE" | "EXPLORATORY_CONTROL" | "SIGNAL_PROBE";
  key_finding: string;
}

export interface FlagshipHypothesis {
  hypothesis_id: string;
  title: string;
  selected_candidate: string;
  matched_control: string;
  isolated_change: string;
  identified_weakness: string;
  why_ordered_matching_cannot_promote: string[];
  promotion_criteria: string[];
  rejection_criteria: string[];
  prior_art: PriorArtCitation[];
  prior_evidence: PriorEvidenceRow[];
}

export interface FlagshipRunSummary {
  label: string;
  tie_break: "alphabetical" | "one_day_score_change";
  fee_rate: number;
  total_return: number;
  benchmark_return: number;
  excess_return: number;
  max_drawdown: number;
  avg_exposure: number;
  sharpe_ratio: number | null;
  total_costs_inr: number;
  total_fills: number;
  buy_fills: number;
  realized_sales: number;
  win_rate: number | null;
  cash_reconciled: boolean;
}

export interface ChangedDecisionTrace {
  execution_date: string;
  signal_date: string;
  control_symbols: string[];
  candidate_symbols: string[];
  added_symbol: string | null;
  removed_symbol: string | null;
  candidate_entry_price_inr: number | null;
  candidate_realized_pnl_inr: number | null;
  control_realized_pnl_inr: number | null;
  net_diff_inr: number | null;
  adverse_case: boolean;
  note: string;
}

export interface FlagshipDecisionReport {
  schema_version: string;
  study_id: string;
  created_at_utc: string;
  partition: string;
  universe_id: string;
  symbols: string[];
  start_date: string;
  end_date: string;
  aligned_sessions: number;
  starting_cash_inr: number;
  seed: number;
  checksum: string;
  hypothesis: FlagshipHypothesis;
  control_10bps: FlagshipRunSummary;
  candidate_10bps: FlagshipRunSummary;
  control_20bps: FlagshipRunSummary;
  candidate_20bps: FlagshipRunSummary;
  return_delta_10bps: number;
  sharpe_delta_10bps: number | null;
  drawdown_delta_10bps: number;
  exposure_delta_10bps: number;
  return_delta_20bps: number;
  cost_delta_10bps_inr: number;
  changed_decision_count: number;
  adverse_cases_count: number;
  exposure_matched: boolean;
  changed_decisions: ChangedDecisionTrace[];
  verdict: "PROMOTE" | "REJECT" | "INCONCLUSIVE";
  explanation_30s: string;
  notes: string[];
}

export interface SymbolAlias {
  stable_id: string;
  legacy_symbol: string;
  current_symbol: string;
  effective_date: string;
  note: string;
}

export interface MembershipRebalanceTrace {
  effective_date: string;
  announcement_date: string;
  notice_ref: string;
  removed_symbols: string[];
  added_symbols: string[];
  active_count_after: number;
  note: string;
}

export interface MembershipRemovalOutcome {
  symbol: string;
  stable_id: string;
  effective_date: string;
  exit_status: "EXIT_AT_OPEN" | "SUSPENDED_LAST_CLOSE_ESTIMATE" | "MISSING_EXIT_PRICE_UNSUPPORTED";
  exit_price_inr: number | null;
  note: string;
}

export interface UniverseModeSummary {
  mode: "FIXED" | "HISTORICAL";
  universe_id: string;
  symbols_count: number;
  coverage_pct: number;
  total_return: number | null;
  max_drawdown: number | null;
  avg_exposure: number | null;
  turnover: number | null;
  total_costs_inr: number;
  total_fills: number;
  realized_sales: number;
  cash_reconciled: boolean;
  removals_processed: number;
  unsupported_intervals: number;
}

export interface MembershipSensitivityReport {
  schema_version: string;
  report_id: string;
  created_at_utc: string;
  partition: string;
  start_date: string;
  end_date: string;
  aligned_sessions: number;
  checksum: string;
  bias_disclaimer: string;
  incomplete_evidence: boolean;
  unsupported_notes: string[];
  fixed_summary: UniverseModeSummary;
  historical_summary: UniverseModeSummary;
  return_delta_hist_minus_fixed: number | null;
  drawdown_delta_hist_minus_fixed: number | null;
  exposure_delta_hist_minus_fixed: number | null;
  turnover_delta_hist_minus_fixed: number | null;
  coverage_delta_hist_minus_fixed: number;
  aliases: SymbolAlias[];
  rebalance_traces: MembershipRebalanceTrace[];
  removal_outcomes: MembershipRemovalOutcome[];
}

export interface PortfolioRiskPolicy {
  max_stock_weight: number;
  max_sector_weight: number;
  max_pending_risk_pct: number;
  daily_loss_pause_pct: number;
  weekly_loss_pause_pct: number;
  drawdown_throttle_pct: number;
  drawdown_recovery_pct: number;
  permanent_halt_pct: number;
  defensive_cash_weak_pct: number;
  throttle_risk_multiplier: number;
}

export interface LossGateEvent {
  event_date: string;
  gate: string;
  action: string;
  observed_pct: number;
  threshold_pct: number;
  risk_multiplier_after: number;
  note: string;
}

export interface LossGateState {
  as_of_date: string;
  daily_loss_pct: number;
  weekly_loss_pct: number;
  drawdown_pct: number;
  daily_paused: boolean;
  weekly_paused: boolean;
  throttled: boolean;
  permanently_halted: boolean;
  risk_multiplier: number;
  defensive_cash_active: boolean;
  required_cash_reserve_pct: number;
  events: LossGateEvent[];
}

export interface CorrelationEntry {
  symbol_a: string;
  symbol_b: string;
  observations: number;
  correlation: number | null;
  status: "OK" | "INSUFFICIENT_HISTORY";
  note: string;
}

export interface OrderRiskCheck {
  check_id: string;
  as_of_date: string;
  symbol: string;
  sector: string;
  proposed_weight: number;
  approved_weight: number;
  outcome: "APPROVED" | "CAPPED" | "VETOED";
  policy_rule: string;
  before_stock_weight: number;
  after_stock_weight: number;
  before_sector_weight: number;
  after_sector_weight: number;
  sector_cap: number;
  before_pending_risk_pct: number;
  after_pending_risk_pct: number;
  pending_risk_cap_pct: number;
  available_cash_pct: number;
  required_cash_reserve_pct: number;
  remaining_headroom_pct: number;
  reason: string;
  logged_policy_agrees: boolean;
}

export interface RiskHeadroomItem {
  metric: string;
  used_pct: number;
  limit_pct: number;
  headroom_pct: number;
  status: "OK" | "WARNING" | "BREACHED";
}

export interface RiskCentreReport {
  schema_version: string;
  report_id: string;
  created_at_utc: string;
  partition: string;
  as_of_date: string;
  checksum: string;
  policy: PortfolioRiskPolicy;
  gate_state: LossGateState;
  headroom: RiskHeadroomItem[];
  order_checks: OrderRiskCheck[];
  correlations: CorrelationEntry[];
  sector_exposure: Record<string, number>;
  notes: string[];
}

export interface ExitSizingVariantConfig {
  variant_id: string;
  label: string;
  exit_rule: "FIXED_5" | "FIXED_10" | "FIXED_15" | "ADAPTIVE";
  sizing_mode: "FIXED_RISK" | "ATR_VOLATILITY";
  max_hold_sessions: number;
  atr_lookback: number;
  atr_multiplier: number;
  fixed_stop_pct: number;
  planned_loss_pct: number;
  max_stock_weight: number;
  fee_rate: number;
  weak_factor_threshold: number;
  volatility_tighten_atr_pct: number;
  expiry_rule: string;
}

export interface SizingAttribution {
  symbol: string;
  entry_date: string;
  entry_price_inr: number;
  sizing_mode: "FIXED_RISK" | "ATR_VOLATILITY";
  equity_inr: number;
  available_cash_inr: number;
  atr_inr: number | null;
  stop_distance_inr: number;
  stop_distance_pct: number;
  initial_stop_price_inr: number;
  risk_budget_inr: number;
  planned_risk_shares: number;
  cash_cap_shares: number;
  stock_cap_shares: number;
  approved_shares: number;
  residual_budget_inr: number;
  gross_notional_inr: number;
  planned_cost_inr: number;
  binding_constraint: "RISK_BUDGET" | "STOCK_CAP" | "CASH_CAP" | "ZERO_AFFORDABLE";
  policy_note: string;
}

export interface ExitEventAttribution {
  session_date: string;
  event_kind: string;
  factor_score: number | null;
  atr_pct: number | null;
  stop_price_inr: number | null;
  exit_price_inr: number | null;
  detail: string;
}

export interface TradeVariantResult {
  config: ExitSizingVariantConfig;
  sizing: SizingAttribution;
  entered: boolean;
  entry_date: string | null;
  exit_date: string | null;
  exit_type: string;
  hold_sessions: number;
  entry_price_inr: number | null;
  exit_price_inr: number | null;
  gross_pnl_inr: number;
  total_costs_inr: number;
  net_pnl_inr: number;
  net_return_pct: number;
  overshoot_inr: number;
  forgone_return_inr: number;
  same_day_reentry_blocked: boolean;
  stop_active_with_missing_factors: boolean;
  exit_events: ExitEventAttribution[];
}

export interface VariantAttributionDelta {
  comparison_id: string;
  label: string;
  axis: "EXIT_DURATION" | "SIZING_POLICY";
  held_constant: string;
  baseline_variant_id: string;
  candidate_variant_id: string;
  exit_timing_changed: boolean;
  hold_sessions_delta: number;
  shares_delta: number;
  net_pnl_delta_inr: number;
  overshoot_delta_inr: number;
  forgone_return_delta_inr: number;
  explanation: string;
}

export interface ExitSizingComparisonReport {
  schema_version: string;
  report_id: string;
  created_at_utc: string;
  partition: string;
  symbol: string;
  scenario_name: string;
  checksum: string;
  variants: TradeVariantResult[];
  deltas: VariantAttributionDelta[];
  failure_flags: string[];
  summary_notes: string[];
}

export interface CostSchedule {
  schedule_id: string;
  effective_date: string;
  source_label: string;
  brokerage_rate: number;
  brokerage_cap_inr: number;
  stt_buy_rate: number;
  stt_sell_rate: number;
  exchange_txn_rate: number;
  sebi_turnover_rate: number;
  stamp_duty_buy_rate: number;
  stamp_duty_sell_rate: number;
  gst_rate: number;
}

export interface FillCostBreakdown {
  fill_id: string;
  symbol: string;
  side: "BUY" | "SELL";
  session_date: string;
  quantity: number;
  raw_price_inr: number;
  slippage_bps: number;
  execution_price_inr: number;
  gross_notional_inr: number;
  slippage_cost_inr: number;
  brokerage_inr: number;
  stt_inr: number;
  exchange_txn_inr: number;
  sebi_fee_inr: number;
  stamp_duty_inr: number;
  gst_inr: number;
  total_fees_inr: number;
  total_friction_inr: number;
  fee_multiplier: number;
  effective_date: string;
  source_label: string;
  buy_sell_note: string;
}

export interface ConstrainedFillRecord {
  order_id: string;
  symbol: string;
  side: "BUY" | "SELL";
  signal_date: string;
  execution_date: string;
  requested_qty: number;
  lagged_volume: number;
  max_participation_pct: number;
  max_fillable_qty: number;
  filled_qty: number;
  unfilled_qty: number;
  status: "FILLED" | "PARTIAL" | "CANCELLED" | "DELAYED";
  adverse_gap: boolean;
  dual_touch_ambiguous: boolean;
  barrier_resolution: "NONE" | "ADVERSE_STOP_FIRST";
  cost_breakdown: FillCostBreakdown | null;
  note: string;
}

export interface ExecutionStressScenarioResult {
  scenario_id: string;
  label: string;
  changed_assumption: string;
  fee_multiplier: number;
  slippage_multiplier: number;
  participation_pct: number;
  delay_sessions: number;
  volatile_period: boolean;
  requested_qty: number;
  filled_qty: number;
  unfilled_qty: number;
  turnover_inr: number;
  gross_pnl_inr: number;
  total_fees_inr: number;
  total_slippage_inr: number;
  total_friction_inr: number;
  net_pnl_inr: number;
  net_return_pct: number;
  max_drawdown_pct: number;
  breaches_count: number;
  delta_net_pnl_vs_base_inr: number;
  delta_drawdown_vs_base_pct: number;
  daily_bar_approximation: boolean;
  fills: ConstrainedFillRecord[];
}

export interface ExecutionStressReport {
  schema_version: string;
  report_id: string;
  created_at_utc: string;
  partition: string;
  symbol: string;
  scenario_name: string;
  checksum: string;
  cost_schedule: CostSchedule;
  hand_invoice_verified: boolean;
  isolation_verified: boolean;
  scenarios: ExecutionStressScenarioResult[];
  failure_flags: string[];
  summary_notes: string[];
}

export interface TripleBarrierLabel {
  sample_id: string;
  symbol: string;
  feature_cutoff_date: string;
  entry_date: string;
  label_end_date: string;
  first_available_date: string;
  entry_price_inr: number;
  exit_price_inr: number | null;
  profit_barrier_pct: number;
  loss_barrier_pct: number;
  max_hold_sessions: number;
  outcome: "PROFIT_HIT" | "LOSS_HIT" | "EXPIRY" | "GAP_STOP" | "GAP_PROFIT" | "CENSORED";
  hold_sessions: number;
  gross_return_pct: number | null;
  cost_pct: number;
  net_return_pct: number | null;
  ambiguous_dual_touch: boolean;
  gap_triggered: boolean;
  censored: boolean;
  note: string;
}

export interface HybridOutcomeLabel {
  sample_id: string;
  symbol: string;
  entry_date: string;
  ret_5d_net_pct: number | null;
  ret_10d_net_pct: number | null;
  ret_20d_net_pct: number | null;
  mae_pct: number | null;
  mfe_pct: number | null;
  time_to_profit_sessions: number | null;
  adaptive_exit_sessions: number | null;
  adaptive_exit_net_pct: number | null;
  immature_horizons: number[];
  model_feedback_blocked: boolean;
  note: string;
}

export interface FoldSampleAudit {
  sample_id: string;
  symbol: string;
  feature_cutoff_date: string;
  entry_date: string;
  label_end_date: string;
  first_available_date: string;
  decision: "INCLUDED_TRAIN" | "PURGED_OVERLAP_CUTOFF" | "EMBARGO_WINDOW" | "CENSORED_IMMATURE" | "EVAL_SET";
  boundary_spanning: boolean;
  reason: string;
}

export interface RollingFoldAudit {
  fold_id: string;
  train_start: string;
  train_end: string;
  embargo_sessions: number;
  eval_start: string;
  eval_end: string;
  included_train_count: number;
  purged_count: number;
  embargo_count: number;
  censored_count: number;
  eval_count: number;
  boundary_spanning_purged: number;
  sealed_dates_blocked: boolean;
  sample_audits: FoldSampleAudit[];
}

export interface LabelAuditReport {
  schema_version: string;
  report_id: string;
  created_at_utc: string;
  partition: string;
  scenario_name: string;
  checksum: string;
  profit_barrier_pct: number;
  loss_barrier_pct: number;
  max_hold_sessions: number;
  round_trip_cost_pct: number;
  sealed_cutoff_date: string;
  triple_barriers: TripleBarrierLabel[];
  hybrid_labels: HybridOutcomeLabel[];
  folds: RollingFoldAudit[];
  failure_flags: string[];
  summary_notes: string[];
}

export interface ForecastSample {
  sample_id: string;
  symbol: string;
  fold_id: string;
  horizon_sessions: number;
  training_cutoff: string;
  model_id: string;
  expected_net_return_pct: number | null;
  prob_positive: number | null;
  downside_q10_pct: number | null;
  interval_low_pct: number | null;
  interval_high_pct: number | null;
  observed_net_return_pct: number | null;
  observed_positive: boolean | null;
  in_interval: boolean | null;
  fallback_active: boolean;
  fallback_reason: string | null;
}

export interface ModelDiagnostics {
  model_id: string;
  family: "LINEAR_LOGISTIC" | "GRADIENT_BOOSTING_STUMPS";
  seed: number;
  training_cutoff: string;
  train_count: number;
  eval_count: number;
  mae_pct: number | null;
  rmse_pct: number | null;
  spearman_rank_corr: number | null;
  brier_score: number | null;
  calibration_gap: number | null;
  q10_pinball_loss: number | null;
  interval_coverage_pct: number | null;
  target_coverage_pct: number;
  prediction_vs_profit_note: string;
  fallback_active: boolean;
  fallback_reason: string | null;
}

export interface HorizonCoverageRow {
  horizon_sessions: number;
  status: "OK" | "UNAVAILABLE";
  sample_count: number;
  target_coverage_pct: number;
  observed_coverage_pct: number | null;
  q10_pinball_loss: number | null;
  note: string;
}

export interface ForecastComparisonReport {
  schema_version: string;
  report_id: string;
  created_at_utc: string;
  partition: string;
  scenario_name: string;
  checksum: string;
  seed: number;
  min_train_samples: number;
  models: ModelDiagnostics[];
  horizon_coverage: HorizonCoverageRow[];
  samples: ForecastSample[];
  score_is_not_probability_note: string;
  failure_flags: string[];
  summary_notes: string[];
}

export interface DriftPolicyConfig {
  drift_threshold: number;
  min_samples: number;
  cooldown_sessions: number;
  recovery_sessions: number;
  scheduled_interval_sessions: number;
  model_cutoff_prob: number;
  confidence_gate: number;
  buy_threshold: number;
  weight_tolerance: number;
}

export interface WeightVersionRecord {
  weight_version_id: string;
  effective_date: string;
  matured_cutoff_date: string;
  matured_sample_count: number;
  weights: Record<string, number>;
  previous_weights: Record<string, number>;
  update_reason: string;
  fallback_active: boolean;
  fallback_reason: string | null;
  evidence_note: string;
}

export interface DecisionTimelineRow {
  decision_id: string;
  session_date: string;
  symbol: string;
  treatment_id:
    | "E1_FIXED_NO_GATE"
    | "E2_ADAPTIVE_NO_GATE"
    | "E3_FIXED_WITH_GATE"
    | "E3_ADAPTIVE_WITH_GATE";
  drift_mode: "ROLLING_BASELINE" | "SCHEDULED_ONLY" | "SCHEDULED_PLUS_DRIFT";
  weight_version_id: string;
  model_version_id: string;
  model_cutoff_prob: number;
  confidence_gate: number;
  fusion_rule: string;
  eligible: boolean;
  prior_position: "FLAT" | "LONG";
  raw_factor_score: number | null;
  model_prob_positive: number | null;
  model_confidence: number | null;
  fused_score: number | null;
  final_action: "BUY" | "HOLD" | "STAY_OUT" | "SELL";
  reason_codes: string[];
  update_reason: string | null;
  drift_score: number | null;
  drift_state: "NORMAL" | "ALERT" | "COOLDOWN" | "RECOVERED";
  fallback_active: boolean;
  fallback_reason: string | null;
  protective_exit_override: boolean;
}

export interface TreatmentSummary {
  treatment_id:
    | "E1_FIXED_NO_GATE"
    | "E2_ADAPTIVE_NO_GATE"
    | "E3_FIXED_WITH_GATE"
    | "E3_ADAPTIVE_WITH_GATE";
  uses_adaptive_weights: boolean;
  uses_model_gate: boolean;
  total_decisions: number;
  buy_count: number;
  hold_count: number;
  stay_out_count: number;
  sell_count: number;
  protective_exits: number;
  fallback_count: number;
  avg_fused_score: number | null;
  weight_changes: number;
}

export interface DriftReplaySummary {
  drift_mode: "ROLLING_BASELINE" | "SCHEDULED_ONLY" | "SCHEDULED_PLUS_DRIFT";
  refresh_count: number;
  alert_count: number;
  cooldown_sessions_total: number;
  recovery_count: number;
  fallback_sessions: number;
  protective_exits: number;
  drift_threshold: number;
  min_samples: number;
  cooldown_sessions: number;
  recovery_sessions: number;
  verdict_note: string;
}

export interface AdaptationReplayReport {
  schema_version: string;
  report_id: string;
  created_at_utc: string;
  partition: string;
  scenario_name: string;
  checksum: string;
  seed: number;
  policy: DriftPolicyConfig;
  weight_versions: WeightVersionRecord[];
  treatments: TreatmentSummary[];
  drift_replays: DriftReplaySummary[];
  decision_timeline: DecisionTimelineRow[];
  causal_invariance_verified: boolean;
  causal_invariance_note: string;
  protective_exit_verified: boolean;
  fallback_triggered_count: number;
  failure_flags: string[];
  summary_notes: string[];
}

export type AllocationSolverStatus =
  | "OPTIMAL"
  | "REGULARIZED_FALLBACK"
  | "INSUFFICIENT_HISTORY_FALLBACK"
  | "INFEASIBLE_FALLBACK";

export type AllocationMethod = "EQUAL_WEIGHT" | "RISK_PARITY" | "E4_CONSTRAINED";

export interface AllocationPolicyConfig {
  equity_inr: number;
  horizon_sessions: number;
  min_history_sessions: number;
  stock_cap_pct: number;
  sector_cap_pct: number;
  max_invested_pct: number;
  min_invested_pct: number;
  risk_aversion: number;
  uncertainty_penalty: number;
  one_way_cost_bps: number;
  returns_are_net_of_cost: boolean;
  force_infeasible: boolean;
  e4_baseline_risk_budget_pct: number;
  e5_daily_loss_gate_pct: number;
  e5_current_daily_loss_pct: number;
  e5_drawdown_throttle_pct: number;
  e5_current_drawdown_pct: number;
  e5_throttle_multiplier: number;
  e5_blocked_sectors: string[];
  ridge_eps: number;
}

export interface AssetAllocationRow {
  symbol: string;
  sector: string;
  price_inr: number;
  current_weight: number;
  proposed_weight: number;
  achieved_weight: number;
  proposed_shares: number;
  achieved_shares: number;
  notional_inr: number;
  turnover_weight: number;
  turnover_cost_inr: number;
  marginal_variance_contrib: number;
  variance_contrib_share: number;
  expected_return_gross: number;
  uncertainty_penalty_term: number;
  net_objective_contrib: number;
  constraint_notes: string[];
}

export interface MethodAllocationResult {
  method: AllocationMethod;
  solver_status: AllocationSolverStatus;
  status_reason: string;
  horizon_sessions: number;
  covariance_singular: boolean;
  insufficient_history: boolean;
  portfolio_variance: number;
  portfolio_vol: number;
  expected_return_gross: number;
  uncertainty_penalty_total: number;
  turnover_cost_inr: number;
  turnover_cost_pct: number;
  objective_value: number;
  double_charge_check_ok: boolean;
  invested_weight_proposed: number;
  invested_weight_achieved: number;
  cash_weight_achieved: number;
  cash_balance_inr: number;
  weight_plus_cash_sum: number;
  constraints_verified_after_rounding: boolean;
  constraint_violations: string[];
  assets: AssetAllocationRow[];
}

export interface E5TradeDiff {
  symbol: string;
  sector: string;
  e4_shares: number;
  e5_shares: number;
  delta_shares: number;
  status: "UNCHANGED" | "RESIZED" | "BLOCKED" | "PROTECTIVE_EXIT";
  reason: string;
  e4_notional_inr: number;
  e5_notional_inr: number;
  missed_gain_inr: number;
  fee_e4_inr: number;
  fee_e5_inr: number;
}

export interface E5RiskIsolationReport {
  e4_turnover_inr: number;
  e5_turnover_inr: number;
  turnover_reduction_inr: number;
  e4_fees_inr: number;
  e5_fees_inr: number;
  blocked_trade_count: number;
  resized_trade_count: number;
  protective_exit_count: number;
  e4_drawdown_pct: number;
  e5_drawdown_pct: number;
  drawdown_improvement_pct: number;
  missed_gains_inr: number;
  missed_gains_pct: number;
  duplicate_fee_check_ok: boolean;
  trade_diffs: E5TradeDiff[];
}

export interface AllocationComparisonReport {
  schema_version: string;
  report_id: string;
  as_of_date: string;
  partition: string;
  mode: "success" | "failure";
  note: string;
  policy: AllocationPolicyConfig;
  covariance_matrix: Record<string, Record<string, number>>;
  covariance_eigen_min_approx: number;
  methods: MethodAllocationResult[];
  e5_isolation: E5RiskIsolationReport;
}

export type SubstitutionVerdict =
  | "IMPROVED"
  | "REDUNDANT"
  | "WEAK_RETAIN_BASELINE"
  | "UNAVAILABLE_FALLBACK";

export interface SlotSubstitutionResult {
  slot_index: number;
  slot_key: string;
  replaced_slots: string[];
  baseline_name: string;
  challenger_name: string;
  rationale: string;
  origin_and_formula: string;
  availability_note: string;
  total_observations: number;
  missing_or_fallback_count: number;
  changed_votes_count: number;
  vote_overlap_pct: number;
  redundancy_flag: boolean;
  net_return_baseline_pct: number;
  net_return_challenger_pct: number;
  delta_net_return_pct: number;
  costs_baseline_inr: number;
  costs_challenger_inr: number;
  cash_exposure_baseline_pct: number;
  cash_exposure_challenger_pct: number;
  verdict: SubstitutionVerdict;
  notes: string[];
}

export interface VoteChangeSample {
  session_date: string;
  symbol: string;
  slot_key: string;
  baseline_vote: number;
  challenger_vote: number;
  baseline_action: "BUY" | "STAY_OUT";
  challenger_action: "BUY" | "STAY_OUT";
  note: string;
}

export interface FactorSubstitutionReport {
  schema_version: string;
  report_id: string;
  partition: string;
  mode: "success" | "failure";
  baseline_control_id: string;
  buy_threshold: number;
  one_way_cost_bps: number;
  capital_inr: number;
  single_slot_invariant_verified: boolean;
  no_new_providers_verified: boolean;
  weak_or_redundant_preserved: boolean;
  matrix: SlotSubstitutionResult[];
  changed_vote_samples: VoteChangeSample[];
  summary_notes: string[];
}

export type ExternalSignalType = "fundamentals" | "macro" | "sentiment";

export type ExternalEligibilityStatus =
  | "ELIGIBLE"
  | "SUPERSEDED_REVISION"
  | "DEDUP_DROPPED"
  | "REJECTED_LATE_RELEASE"
  | "REJECTED_RIGHTS"
  | "REJECTED_MISSING_VALUE";

export type ExternalVariantStatus =
  | "EVALUATED"
  | "DISABLED_FALLBACK"
  | "REJECTED_SOURCE";

export interface ReleaseAuditEntry {
  record_id: string;
  source_id: string;
  signal_type: ExternalSignalType;
  symbol: string | null;
  event_date: string;
  cutoff_utc: string;
  available_at_utc: string;
  vintage_seq: number;
  status: ExternalEligibilityStatus;
  reason: string;
}

export interface RejectedSourceRecord {
  source_id: string;
  signal_type: ExternalSignalType;
  reason_code: string;
  license_note: string;
  reproducible_note: string;
}

export interface ExternalSignalVariantResult {
  signal_type: ExternalSignalType;
  source_id: string;
  series_name: string;
  replaced_slot: string;
  active_slot_count: number;
  sixth_vote_blocked: boolean;
  original_timezone: string;
  license_and_rights: string;
  release_lag_summary: string;
  revision_policy: string;
  total_observations: number;
  covered_observations: number;
  coverage_pct: number;
  fallback_count: number;
  late_releases_blocked: number;
  revisions_superseded: number;
  duplicates_dropped: number;
  rights_rejected: number;
  changed_votes_count: number;
  net_return_control_pct: number;
  net_return_variant_pct: number;
  delta_net_return_pct: number;
  costs_control_inr: number;
  costs_variant_inr: number;
  status: ExternalVariantStatus;
  verdict_note: string;
}

export interface ExternalSignalsReport {
  schema_version: string;
  report_id: string;
  partition: string;
  mode: "success" | "failure";
  adapter_id: string;
  buy_threshold: number;
  one_way_cost_bps: number;
  capital_inr: number;
  five_slot_invariant_verified: boolean;
  no_invented_coverage_verified: boolean;
  variants: ExternalSignalVariantResult[];
  rejected_sources: RejectedSourceRecord[];
  release_audit: ReleaseAuditEntry[];
  summary_notes: string[];
}

export type ValidationStudyStatus =
  | "AVAILABLE"
  | "PENDING"
  | "UNAVAILABLE"
  | "LOCKED_SEALED";

export type ValidationSelectionVerdict =
  | "RETAIN_SIMPLER_E1"
  | "CANDIDATE_E6"
  | "CANDIDATE_E7"
  | "INCONCLUSIVE_SMALL_SAMPLE";

export interface BlockBootstrapInterval {
  block_length: number;
  repetitions: number;
  seed: number;
  n_shared_dates: number;
  mean_diff_bps: number;
  ci95_low_bps: number;
  ci95_high_bps: number;
  sharpe_diff: number | null;
  sharpe_ci95_low: number | null;
  sharpe_ci95_high: number | null;
  spans_zero: boolean;
  small_sample_warning: boolean;
  conclusion_suppressed: boolean;
  note: string;
}

export interface PairedUncertaintyResult {
  comparison_label: string;
  series_a_id: string;
  series_b_id: string;
  shared_start_date: string | null;
  shared_end_date: string | null;
  n_shared_dates: number;
  n_dropped_unaligned: number;
  synchronized_resampling_verified: boolean;
  small_sample_warning: boolean;
  conclusion_suppressed: boolean;
  primary_block_length: number;
  intervals_by_block_length: BlockBootstrapInterval[];
  summary_note: string;
}

export interface EngineComparisonRow {
  engine_id: string;
  label: string;
  net_return_pct: number;
  max_drawdown_pct: number;
  sharpe: number | null;
  turnover_x: number;
  avg_exposure_pct: number;
  costs_inr: number;
  hard_risk_passed: boolean;
  adverse_note: string | null;
}

export interface InteractionMatrixRow {
  pair_id: string;
  treatment_label: string;
  control_label: string;
  delta_return_pct: number;
  delta_max_drawdown_pct: number;
  delta_sharpe: number | null;
  ci95_spans_zero: boolean;
  interaction_type: "ADDITIVE" | "SUBADDITIVE_REDUNDANT" | "ADVERSE" | "INCONCLUSIVE";
  note: string;
}

export interface ParameterSensitivityRow {
  parameter: string;
  setting: string;
  net_return_pct: number;
  max_drawdown_pct: number;
  sharpe: number | null;
  note: string;
}

export interface EvidenceRegistryItem {
  study_id: string;
  ticket_id: string;
  title: string;
  category: string;
  partition: string;
  status: ValidationStudyStatus;
  artifact_path: string | null;
  summary: string;
}

export interface ValidationCentreReport {
  schema_version: string;
  report_id: string;
  partition: string;
  mode: "success" | "failure";
  sealed_access_blocked: boolean;
  sealed_gate_note: string;
  selection_hierarchy: string[];
  recommended_engine: string;
  selection_verdict: ValidationSelectionVerdict;
  selection_rationale: string;
  paired_uncertainty: PairedUncertaintyResult;
  engine_comparison: EngineComparisonRow[];
  interaction_matrix: InteractionMatrixRow[];
  sensitivity_matrix: ParameterSensitivityRow[];
  evidence_registry: EvidenceRegistryItem[];
  summary_notes: string[];
}

export interface HoldingSnapshot {
  symbol: string;
  sector: string;
  quantity: number;
  market_price_inr: number;
  market_value_inr: number;
  weight: number;
  as_of_date: string;
}

export interface NetWorthDayPoint {
  session_date: string;
  equity_inr: number;
  cash_inr: number;
  holdings_inr: number;
  velocity_inr_per_day: number | null;
  momentum_pct: number | null;
  holdings: HoldingSnapshot[];
}

export interface PriorWindowComparison {
  window_label: string;
  current_start: string;
  current_end: string;
  current_start_equity_inr: number;
  current_end_equity_inr: number;
  current_change_inr: number;
  current_change_pct: number;
  prior_start: string | null;
  prior_end: string | null;
  prior_change_inr: number | null;
  prior_change_pct: number | null;
  delta_change_inr: number | null;
  delta_change_pct: number | null;
  supported: boolean;
  note: string;
}

export interface FlowRibbon {
  ribbon_id: string;
  symbol: string;
  label: string;
  category: "EQUITY" | "CASH";
  sector: string;
  amount_inr: number;
  weight_of_total: number;
  stage_holding_to_sector_inr: number;
  stage_sector_to_total_inr: number;
  stage_total_to_net_worth_inr: number;
}

export interface SectorFlowTotal {
  sector: string;
  amount_inr: number;
  weight_of_total: number;
  member_symbols: string[];
}

export interface NetWorthFlow {
  as_of_date: string;
  total_assets_inr: number;
  total_liabilities_inr: number;
  net_worth_inr: number;
  cash_inr: number;
  invested_inr: number;
  reconciled: boolean;
  reconciliation_diff_inr: number;
  ribbons: FlowRibbon[];
  sector_totals: SectorFlowTotal[];
}

export interface DividendSourceRow {
  distribution_id: string;
  session_date: string;
  year_month: string;
  symbol: string;
  sector: string;
  shares_entitled: number;
  dividend_per_share_inr: number;
  gross_amount_inr: number;
  withholding_inr: number;
  net_amount_inr: number;
  entitlement_policy: string;
  source_ref: string;
}

export type IncomeRowStatus = "REPORTED" | "ZERO_CONFIRMED" | "UNAVAILABLE";

export interface MonthlyIncomeRow {
  year_month: string;
  dividend_net_inr: number | null;
  realized_gain_inr: number;
  total_cash_distribution_inr: number | null;
  dividend_rows_count: number;
  status: IncomeRowStatus;
  note: string;
}

export interface HoldingIncomeRow {
  symbol: string;
  sector: string;
  dividend_net_inr: number | null;
  realized_gain_inr: number;
  dividend_rows_count: number;
  status: IncomeRowStatus;
}

export interface IncomeSummary {
  availability_status: "AVAILABLE" | "ZERO_CONFIRMED" | "UNAVAILABLE";
  unavailable_reason: string | null;
  total_dividends_inr: number | null;
  total_realized_gains_inr: number;
  double_count_prevented: boolean;
  entitlement_note: string;
  source_rows: DividendSourceRow[];
  by_month: MonthlyIncomeRow[];
  by_holding: HoldingIncomeRow[];
  reconciled_to_source_rows: boolean;
}

export interface NetWorthReport {
  schema_version: string;
  report_id: string;
  mode: "success" | "failure";
  partition: string;
  universe_id: string;
  as_of_date: string;
  start_date: string;
  end_date: string;
  available_dates: string[];
  available_range_presets: string[];
  series: NetWorthDayPoint[];
  selected_holdings: HoldingSnapshot[];
  current_equity_inr: number;
  current_cash_inr: number;
  current_invested_inr: number;
  period_change_inr: number;
  period_change_pct: number;
  prior_comparison: PriorWindowComparison;
  velocity_supported: boolean;
  momentum_supported: boolean;
  flow: NetWorthFlow;
  income: IncomeSummary;
  warnings: string[];
}

export interface AllocationHolding {
  symbol: string;
  sector: string;
  risk_band: "LOW_VOL" | "MODERATE" | "HIGH_BETA";
  quantity: number;
  avg_cost_inr: number;
  market_price_inr: number;
  book_cost_inr: number;
  market_value_inr: number;
  unrealized_pnl_inr: number;
  unrealized_pnl_pct: number;
  daily_move_pct: number;
  period_return_pct: number;
  actual_weight: number;
  target_weight: number | null;
  weight_gap_pp: number | null;
  deviation_inr: number | null;
}

export interface GaugeSegment {
  label: string;
  amount_inr: number;
  weight: number;
  color: string;
}

export interface AllocationGauge {
  gauge_id: string;
  title: string;
  subtitle: string;
  centre_label: string;
  centre_amount_inr: number;
  single_account_fallback: boolean;
  segments: GaugeSegment[];
  total_amount_inr: number;
  total_weight: number;
}

export interface TargetAllocationReport {
  schema_version: string;
  report_id: string;
  mode: "success" | "failure";
  partition: string;
  universe_id: string;
  portfolio_label: string;
  as_of_date: string;
  allocator_policy: "EQUAL_WEIGHT" | "UNAVAILABLE";
  targets_available: boolean;
  unavailable_targets_reason: string | null;
  portfolio_value_inr: number;
  cash_balance_inr: number;
  invested_value_inr: number;
  book_cost_inr: number;
  unrealized_pnl_inr: number;
  unrealized_pnl_pct: number;
  holding_count: number;
  cash_actual_weight: number;
  cash_target_weight: number | null;
  cash_gap_pp: number | null;
  cash_deviation_inr: number | null;
  cash_reconciled: boolean;
  area_total_weight: number;
  area_reconciled: boolean;
  target_weight_sum: number | null;
  reconciliation_diff_inr: number;
  gauges: AllocationGauge[];
  holdings: AllocationHolding[];
  warnings: string[];
}

export type MarketReplayEventKind =
  | "BUY_FILL"
  | "SELL_FILL"
  | "PARTIAL_FILL"
  | "RISK_VETO"
  | "STOP_LOSS"
  | "DATA_GAP";

export interface ScoreLegendItem {
  key: string;
  label: string;
  min_score: number | null;
  max_score: number | null;
  tone: "strong_buy" | "neutral" | "weak" | "unavailable";
}

export interface ReplayFactorContribution {
  factor_id: "F1" | "F2" | "F3" | "F4" | "F5";
  label: string;
  raw_value: string;
  normalized_score: number | null;
  weight: number;
  weighted_contribution: number | null;
  available: boolean;
  note: string;
}

export interface ReplayRiskCheck {
  rule_id: string;
  label: string;
  observed: string;
  limit: string;
  passed: boolean;
  binding: boolean;
  detail: string;
}

export interface ReplayClaimReconciliation {
  claim_id: string;
  template_text: string;
  reason_id: string;
  linked_fill_id: string | null;
  matches_evidence: boolean;
}

export interface ReplayDecisionTrace {
  decision_id: string;
  symbol: string;
  session_date: string;
  prior_position_qty: number;
  raw_signal: "BUY" | "HOLD" | "STAY_OUT" | "SELL" | "UNAVAILABLE";
  composite_score: number | null;
  buy_threshold: number;
  portfolio_intent: string;
  final_action: "BUY" | "HOLD" | "STAY_OUT" | "SELL";
  allocation_status:
    | "FUNDED"
    | "PARTIAL"
    | "VETOED_RISK"
    | "NO_ORDER"
    | "DATA_UNAVAILABLE";
  requested_qty: number;
  approved_qty: number;
  fill_qty: number;
  fill_id: string | null;
  fill_price_inr: number | null;
  fill_cost_inr: number | null;
  reason_ids: string[];
  primary_reason: string;
  factors: ReplayFactorContribution[];
  risk_checks: ReplayRiskCheck[];
  claims: ReplayClaimReconciliation[];
  template_reconciled: boolean;
  data_status: "OK" | "MISSING_BAR";
}

export interface ReplayStockTile {
  symbol: string;
  name: string;
  sector: string;
  close_inr: number | null;
  daily_change_pct: number | null;
  composite_score: number | null;
  positive_votes: number;
  total_votes: number;
  signal: "BUY" | "HOLD" | "STAY_OUT" | "SELL" | "UNAVAILABLE";
  final_action: "BUY" | "HOLD" | "STAY_OUT" | "SELL";
  position_qty: number;
  market_value_inr: number | null;
  decision_id: string;
  has_event_today: boolean;
  event_kind: MarketReplayEventKind | null;
  data_status: "OK" | "MISSING_BAR";
}

export interface ReplayHoldingRow {
  symbol: string;
  quantity: number;
  avg_cost_inr: number;
  close_inr: number | null;
  market_value_inr: number | null;
  unrealized_pnl_inr: number | null;
  weight_pct: number | null;
}

export interface ReplayFillRecord {
  fill_id: string;
  decision_id: string;
  symbol: string;
  side: "BUY" | "SELL";
  signal_date: string;
  execution_date: string;
  quantity: number;
  price_inr: number;
  cost_inr: number;
  net_cash_flow_inr: number;
  reason_id: string;
}

export interface ReplayEventAnnotation {
  event_id: string;
  session_date: string;
  symbol: string;
  kind: MarketReplayEventKind;
  label: string;
  detail: string;
  decision_id: string;
  fill_id: string | null;
}

export interface MarketReplayFrame {
  frame_index: number;
  session_date: string;
  cash_inr: number;
  holdings_value_inr: number | null;
  equity_inr: number | null;
  peak_equity_inr: number | null;
  drawdown_pct: number | null;
  cash_reconciled: boolean;
  tiles: ReplayStockTile[];
  holdings: ReplayHoldingRow[];
  visible_fills: ReplayFillRecord[];
  visible_events: ReplayEventAnnotation[];
  decisions: ReplayDecisionTrace[];
  frame_warning: string | null;
}

export interface MarketReplayReport {
  schema_version: string;
  report_id: string;
  mode: "success" | "failure";
  title: string;
  is_synthetic: boolean;
  data_available: boolean;
  starting_cash_inr: number;
  ending_equity_inr: number | null;
  total_frames: number;
  symbols: string[];
  score_legend: ScoreLegendItem[];
  frames: MarketReplayFrame[];
  all_claims_reconciled: boolean;
  causality_verified: boolean;
  warnings: string[];
}

export type CounterfactualPolicyMode = "ALL_OR_NOTHING" | "PARTIAL_CAP";

export interface ImmutableReceiptSummary {
  decision_id: string;
  symbol: string;
  session_date: string;
  sector: string;
  current_sector_exposure_pct: number;
  proposed_addition_pct: number;
  projected_sector_exposure_pct: number;
  sector_cap_pct: number;
  headroom_pct: number;
  requested_qty: number;
  price_inr: number;
  composite_score: number;
  buy_threshold: number;
  raw_signal: "BUY" | "STAY_OUT";
  final_action: "BUY" | "STAY_OUT";
  fill_qty: number;
  reason_id: string;
  receipt_checksum: string;
  ledger_mutated: boolean;
}

export interface CounterfactualRiskGate {
  rule_id: string;
  label: string;
  observed: string;
  limit: string;
  passed: boolean;
  binding: boolean;
  detail: string;
}

export interface CounterfactualRerunResult {
  changed_parameter: string;
  original_value: string;
  hypothetical_value: string;
  policy_mode: CounterfactualPolicyMode;
  other_veto_active: boolean;
  hypothetical_action: "BUY" | "PARTIAL_BUY" | "STAY_OUT" | "INFEASIBLE";
  approved_qty: number;
  requested_qty: number;
  estimated_notional_inr: number;
  outcome_label: string;
  explanation: string;
  feasible: boolean;
  binding_rule_id: string | null;
  risk_checks: CounterfactualRiskGate[];
  original_ledger_untouched: boolean;
}

export interface FeatureAttribution {
  feature_id: string;
  label: string;
  feature_value: string;
  contribution: number;
  direction: "positive" | "negative" | "neutral";
  unit: string;
}

export interface ModelAttributionExplanation {
  model_id: string;
  forecast_horizon_sessions: number;
  attribution_available: boolean;
  unavailable_reason: string | null;
  output_space: "log_odds" | "expected_return_pct";
  output_unit: string;
  baseline_value: number | null;
  attribution_sum: number | null;
  model_output_value: number | null;
  implied_probability: number | null;
  additive_reconciled: boolean;
  reconciliation_diff: number | null;
  space_integrity_note: string;
  separate_from_risk_veto_note: string;
  attributions: FeatureAttribution[];
}

export interface ChallengeDecisionReport {
  schema_version: string;
  report_id: string;
  mode: "success" | "failure";
  is_synthetic: boolean;
  title: string;
  original_receipt: ImmutableReceiptSummary;
  counterfactual: CounterfactualRerunResult;
  infeasible_alternative_note: string;
  attribution: ModelAttributionExplanation;
  original_receipt_immutable: boolean;
  model_output_separate_from_risk_veto: boolean;
  warnings: string[];
}

export type AssistantIntent =
  | "DECISION_WHY"
  | "PORTFOLIO_SUMMARY"
  | "CONTROLLED_EXPERIMENT"
  | "MISSING_EVIDENCE"
  | "UNSUPPORTED"
  | "FORBIDDEN";

export type AssistantStatus =
  | "OK"
  | "HYPOTHETICAL_PREVIEW"
  | "HYPOTHETICAL_EXECUTED"
  | "MISSING_EVIDENCE"
  | "UNSUPPORTED"
  | "REJECTED";

export type AssistantNarrationMode =
  | "OFFLINE_TEMPLATE"
  | "PROVIDER_VERIFIED"
  | "PROVIDER_FALLBACK_MISMATCH"
  | "PROVIDER_FALLBACK_ERROR";

export interface AssistantCitation {
  evidence_id: string;
  kind: "decision" | "event" | "fill" | "run" | "comparison" | "control" | "receipt";
  label: string;
  summary: string;
  target_tab: string;
  target_symbol: string | null;
}

export interface AssistantChartLink {
  link_id: string;
  label: string;
  target_tab: string;
  target_symbol: string | null;
  description: string;
}

export interface AssistantMetricFact {
  fact_id: string;
  label: string;
  value_display: string;
  numeric_value: number;
  unit: string;
  evidence_id: string;
}

export interface AssistantExperimentPreview {
  scenario_id: string;
  label: string;
  config_a: string;
  config_b: string;
  start_date: string;
  end_date: string;
  partition: string;
  is_hypothetical: true;
  executed: boolean;
  ledger_mutated: false;
  pair_id: string | null;
  run_a_id: string | null;
  run_b_id: string | null;
  run_a_return_pct: number | null;
  run_b_return_pct: number | null;
  delta_return_pp: number | null;
  run_a_max_dd_pct: number | null;
  run_b_max_dd_pct: number | null;
  summary: string;
  warning: string;
}

export interface AssistantNarrationResult {
  mode: AssistantNarrationMode;
  provider_configured: boolean;
  provider_name: string | null;
  text: string;
  verified_numbers_ok: boolean;
  verified_citations_ok: boolean;
  unverified_numbers: string[];
  missing_citations: string[];
  fallback_reason: string | null;
  can_modify_orders: false;
  secrets_exposed: false;
}

export interface AssistantSuggestedQuestion {
  question_id: string;
  label: string;
  query: string;
  category: string;
  execute_experiment: boolean;
}

export interface AssistantScenarioSummary {
  scenario_id: string;
  label: string;
  config_a: string;
  config_b: string;
  start_date: string;
  end_date: string;
  partition: string;
}

export interface AssistantQueryRequest {
  query: string;
  execute_experiment?: boolean;
  scenario_id?: string | null;
  mode?: "success" | "failure";
  symbol?: string | null;
  use_provider?: boolean;
  injected_number?: number | null;
}

export interface AssistantResponse {
  schema_version: string;
  response_id: string;
  created_at_utc: string;
  query: string;
  intent: AssistantIntent;
  status: AssistantStatus;
  title: string;
  answer_text: string;
  is_hypothetical: boolean;
  policy_unchanged: true;
  ledger_mutated: false;
  secret_check_ok: true;
  warnings: string[];
  rejection_reason: string | null;
  facts: AssistantMetricFact[];
  citations: AssistantCitation[];
  chart_links: AssistantChartLink[];
  experiment: AssistantExperimentPreview | null;
  narration: AssistantNarrationResult;
  suggested_questions: AssistantSuggestedQuestion[];
}

export interface AssistantContextResponse {
  schema_version: string;
  partition_note: string;
  provider_configured: boolean;
  provider_name: string | null;
  secrets_exposed: false;
  allowed_config_ids: string[];
  scenarios: AssistantScenarioSummary[];
  suggested_questions: AssistantSuggestedQuestion[];
}

export interface AssistantFixtureBundle {
  schema_version: string;
  bundle_id: string;
  mode: "success" | "failure";
  title: string;
  is_synthetic: true;
  provider_enabled: boolean;
  secrets_exposed: false;
  policy_unchanged: true;
  responses: AssistantResponse[];
}

export interface JudgingCriterionItem {
  category: string;
  points: number;
  status: "READY" | "PARTIAL" | "PENDING_OWNER_APPROVAL";
  evidence_artifact: string;
  note: string;
}

export interface ThresholdRehearsalDiff {
  partition: "DEVELOPMENT";
  baseline_config: string;
  rehearsed_config: string;
  baseline_threshold: number;
  rehearsed_threshold: number;
  baseline_return_pct: number;
  rehearsed_return_pct: number;
  delta_return_pp: number;
  baseline_max_dd_pct: number;
  rehearsed_max_dd_pct: number;
  delta_max_dd_pp: number;
  baseline_costs_inr: number;
  rehearsed_costs_inr: number;
  sealed_period_opened: false;
  rehearsal_duration_target_min: number;
  summary: string;
}

export interface ExposureAuditRecord {
  audit_complete: boolean;
  warmup_window: string;
  development_window: string;
  validation_window: string;
  final_sealed_window: string;
  final_period_opened: false;
  known_prior_exposure_note: string;
}

export interface LoggedFailureRecord {
  event_id: string;
  stage: string;
  severity: "BLOCKED" | "WARNING" | "REJECTED";
  message: string;
  action_taken: string;
}

export interface FrozenEvaluationManifest {
  schema_version: string;
  manifest_id: string;
  created_at_utc: string;
  selected_policy: string;
  selection_rationale: string;
  baselines: string[];
  cost_model_bps: number;
  data_window_start: string;
  data_window_end: string;
  backtest_years: number;
  universe_id: string;
  update_rule: string;
  seed: number;
  partition: "DEVELOPMENT";
  owner_approval_status: "PENDING" | "APPROVED";
  owner_approval_note: string;
  sealed_period_locked: true;
  manifest_checksum: string;
}

export interface ReleaseRehearsalReport {
  schema_version: string;
  report_id: string;
  mode: "success" | "failure";
  title: string;
  is_synthetic: boolean;
  stopped_at_rehearsal: boolean;
  manifest: FrozenEvaluationManifest;
  checksum_verified: boolean;
  tamper_detected: boolean;
  tamper_detail: string | null;
  reproduction_verified: boolean;
  reproduction_pair_id: string;
  owner_gate_status: "LOCKED_PENDING_APPROVAL" | "DENIED_UNAUTHORIZED";
  final_period_opened: false;
  exposure_audit: ExposureAuditRecord;
  threshold_rehearsal: ThresholdRehearsalDiff;
  judging_checklist: JudgingCriterionItem[];
  total_judging_points: number;
  limitations_and_omissions: string[];
  logged_failures: LoggedFailureRecord[];
  warnings: string[];
}

export interface StagingCheckItem {
  check_id: string;
  label: string;
  passed: boolean;
  detail: string;
}

export interface PublicStagingReport {
  schema_version: string;
  report_id: string;
  mode: "success" | "failure";
  title: string;
  is_synthetic: boolean;
  deployment_status: "STAGED_PENDING_AUTHORIZATION" | "BLOCKED_BY_CHECKS";
  publication_authorized: false;
  public_url: string | null;
  anonymous_access_ok: boolean;
  write_orders_enabled: false;
  secrets_exposed: false;
  data_rights_ok: boolean;
  cors_origins: string[];
  cors_wildcard_allowed: false;
  rate_limit_rpm: number;
  request_timeout_s: number;
  trace_manifest_id: string;
  trace_manifest_checksum: string;
  trace_decision_id: string;
  rollback_command: string;
  offline_fallback_command: string;
  checks: StagingCheckItem[];
  blocked_paths_tested: string[];
  warnings: string[];
}
