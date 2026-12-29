import type {
  AblationReport,
  AdaptationReplayReport,
  AllocationComparisonReport,
  AssistantContextResponse,
  AssistantFixtureBundle,
  AssistantQueryRequest,
  AssistantResponse,
  ChallengeDecisionReport,
  CounterfactualPolicyMode,
  CoverageReport,
  ExecutionStressReport,
  ExitSizingComparisonReport,
  ExperimentConfig,
  ExternalSignalsReport,
  FactorSubstitutionReport,
  ForecastComparisonReport,
  LabelAuditReport,
  MarketReplayReport,
  SizingAttribution,
  FlagshipDecisionReport,
  MembershipSensitivityReport,
  NetWorthReport,
  PairedComparisonReport,
  RiskCentreReport,
  DailyScoreExplanation,
  DataExposureResponse,
  E0E1ComparisonReport,
  PermittedRangeResponse,
  PortfolioFixtureResponse,
  PositionTimeline,
  PublicStagingReport,
  ReconciliationReport,
  ReleaseRehearsalReport,
  RunManifest,
  SessionScanResult,
  TargetAllocationReport,
  TradeReceipt,
  ValidationCentreReport,
} from "./types";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

async function requestJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: { Accept: "application/json" },
      signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ApiError(
      0,
      "Unable to reach the Stratium API. Confirm the FastAPI server is running on port 8000."
    );
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status}).`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (typeof payload.detail === "string" && payload.detail.length > 0) {
        detail = payload.detail;
      }
    } catch {
      // Keep safe fallback message when error body is not JSON.
    }
    throw new ApiError(response.status, detail);
  }

  return (await response.json()) as T;
}

export function fetchRuns(signal?: AbortSignal): Promise<RunManifest[]> {
  return requestJson<RunManifest[]>("/api/v1/runs", signal);
}

export function fetchReceipt(
  runId: string,
  signal?: AbortSignal
): Promise<TradeReceipt> {
  return requestJson<TradeReceipt>(
    `/api/v1/runs/${encodeURIComponent(runId)}/receipt`,
    signal
  );
}

export function fetchDataExposure(
  signal?: AbortSignal
): Promise<DataExposureResponse> {
  return requestJson<DataExposureResponse>("/api/v1/data/exposure", signal);
}

export function fetchDataCoverage(
  signal?: AbortSignal
): Promise<CoverageReport[]> {
  return requestJson<CoverageReport[]>("/api/v1/data/coverage", signal);
}

export function checkPermittedRange(
  symbol: string,
  start: string,
  end: string,
  signal?: AbortSignal
): Promise<PermittedRangeResponse> {
  const params = new URLSearchParams({ symbol, start, end });
  return requestJson<PermittedRangeResponse>(
    `/api/v1/data/range?${params.toString()}`,
    signal
  );
}

export function fetchFactorScore(
  symbol: string,
  asOfDate: string,
  signal?: AbortSignal
): Promise<DailyScoreExplanation> {
  const params = new URLSearchParams({ symbol, as_of_date: asOfDate });
  return requestJson<DailyScoreExplanation>(
    `/api/v1/factors/score?${params.toString()}`,
    signal
  );
}

export function fetchReconcileDemo(
  signal?: AbortSignal
): Promise<ReconciliationReport> {
  return requestJson<ReconciliationReport>(
    "/api/v1/data/reconcile-demo",
    signal
  );
}

export function fetchSimFixtures(
  signal?: AbortSignal
): Promise<Record<string, PositionTimeline>> {
  return requestJson<Record<string, PositionTimeline>>(
    "/api/v1/sim/fixtures",
    signal
  );
}

export function fetchSimReplay(
  symbol = "INFY",
  start = "2017-01-01",
  end = "2022-12-30",
  signal?: AbortSignal
): Promise<PositionTimeline> {
  const params = new URLSearchParams({ symbol, start, end });
  return requestJson<PositionTimeline>(
    `/api/v1/sim/replay?${params.toString()}`,
    signal
  );
}

export function fetchPortfolioScan(
  asOfDate = "2022-12-30",
  signal?: AbortSignal
): Promise<SessionScanResult> {
  const params = new URLSearchParams({ as_of_date: asOfDate });
  return requestJson<SessionScanResult>(
    `/api/v1/portfolio/scan?${params.toString()}`,
    signal
  );
}

export function fetchPortfolioFixture(
  signal?: AbortSignal
): Promise<PortfolioFixtureResponse> {
  return requestJson<PortfolioFixtureResponse>(
    "/api/v1/portfolio/fixture",
    signal
  );
}

export function fetchE0E1Report(
  start = "2020-01-01",
  end = "2022-12-30",
  signal?: AbortSignal
): Promise<E0E1ComparisonReport> {
  const params = new URLSearchParams({ start, end });
  return requestJson<E0E1ComparisonReport>(
    `/api/v1/reports/e0e1?${params.toString()}`,
    signal
  );
}

export function fetchPerformanceFixture(
  signal?: AbortSignal
): Promise<E0E1ComparisonReport> {
  return requestJson<E0E1ComparisonReport>("/api/v1/reports/fixture", signal);
}

export function getE0E1CsvExportUrl(
  start = "2020-01-01",
  end = "2022-12-30"
): string {
  const params = new URLSearchParams({ start, end });
  return `${API_BASE}/api/v1/reports/e0e1/export?${params.toString()}`;
}

export function fetchAblationReport(
  threshold = 0.6,
  afterThreshold = 0.7,
  signal?: AbortSignal
): Promise<AblationReport> {
  const params = new URLSearchParams({
    threshold: String(threshold),
    recompute: "true",
    after_threshold: String(afterThreshold),
  });
  return requestJson<AblationReport>(
    `/api/v1/reports/ablation?${params.toString()}`,
    signal
  );
}

export function fetchAblationFixture(
  afterThreshold = 0.7,
  signal?: AbortSignal
): Promise<AblationReport> {
  const params = new URLSearchParams({
    after_threshold: String(afterThreshold),
  });
  return requestJson<AblationReport>(
    `/api/v1/reports/ablation/fixture?${params.toString()}`,
    signal
  );
}

export function fetchLabConfigs(
  signal?: AbortSignal
): Promise<ExperimentConfig[]> {
  return requestJson<ExperimentConfig[]>("/api/v1/lab/configs", signal);
}

export function fetchLabFixture(
  signal?: AbortSignal
): Promise<PairedComparisonReport> {
  return requestJson<PairedComparisonReport>("/api/v1/lab/fixture", signal);
}

const comparisons = new Map<string, PairedComparisonReport>();
export function fetchLabCompare(
  configA: string,
  configB: string,
  start = "2020-01-01",
  end = "2022-12-30",
  signal?: AbortSignal
): Promise<PairedComparisonReport> {
  const params = new URLSearchParams({
    config_a: configA,
    config_b: configB,
    start,
    end,
  });
  const path = `/api/v1/lab/compare?${params.toString()}`;
  const cached = comparisons.get(path);
  if (cached) return Promise.resolve(cached);
  return requestJson<PairedComparisonReport>(path,signal).then(result=>{
    if (!signal?.aborted) comparisons.set(path,result);
    return result;
  });
}

export function fetchFlagshipFixture(
  mode: "changed" | "zero_change" = "changed",
  signal?: AbortSignal
): Promise<FlagshipDecisionReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<FlagshipDecisionReport>(
    `/api/v1/lab/flagship/fixture?${params.toString()}`,
    signal
  );
}

export function fetchFlagshipReport(
  start = "2020-01-01",
  end = "2022-12-30",
  signal?: AbortSignal
): Promise<FlagshipDecisionReport> {
  const params = new URLSearchParams({ start, end });
  return requestJson<FlagshipDecisionReport>(
    `/api/v1/lab/flagship?${params.toString()}`,
    signal
  );
}

export function fetchMembershipFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<MembershipSensitivityReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<MembershipSensitivityReport>(
    `/api/v1/membership/fixture?${params.toString()}`,
    signal
  );
}

export function fetchMembershipCompare(
  start = "2019-03-29",
  end = "2022-12-30",
  signal?: AbortSignal
): Promise<MembershipSensitivityReport> {
  const params = new URLSearchParams({ start, end });
  return requestJson<MembershipSensitivityReport>(
    `/api/v1/membership/compare?${params.toString()}`,
    signal
  );
}

export function fetchRiskFixture(
  mode: "veto" | "halt" = "veto",
  signal?: AbortSignal
): Promise<RiskCentreReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<RiskCentreReport>(
    `/api/v1/risk/fixture?${params.toString()}`,
    signal
  );
}

export function fetchExitsSizingFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<ExitSizingComparisonReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<ExitSizingComparisonReport>(
    `/api/v1/exits-sizing/fixture?${params.toString()}`,
    signal
  );
}

export function fetchZeroSharesDemo(
  signal?: AbortSignal
): Promise<SizingAttribution> {
  return requestJson<SizingAttribution>(
    "/api/v1/exits-sizing/zero-shares-demo",
    signal
  );
}

export function fetchStressFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<ExecutionStressReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<ExecutionStressReport>(
    `/api/v1/stress/fixture?${params.toString()}`,
    signal
  );
}

export function fetchLabelsFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<LabelAuditReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<LabelAuditReport>(
    `/api/v1/labels/fixture?${params.toString()}`,
    signal
  );
}

export function fetchForecastsFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<ForecastComparisonReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<ForecastComparisonReport>(
    `/api/v1/forecasts/fixture?${params.toString()}`,
    signal
  );
}

export function fetchAdaptationFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<AdaptationReplayReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<AdaptationReplayReport>(
    `/api/v1/adaptation/fixture?${params.toString()}`,
    signal
  );
}

export function fetchAllocationFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<AllocationComparisonReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<AllocationComparisonReport>(
    `/api/v1/allocation/fixture?${params.toString()}`,
    signal
  );
}

export function fetchSubstitutionsFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<FactorSubstitutionReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<FactorSubstitutionReport>(
    `/api/v1/substitutions/fixture?${params.toString()}`,
    signal
  );
}

export function fetchExternalSignalsFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<ExternalSignalsReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<ExternalSignalsReport>(
    `/api/v1/external-signals/fixture?${params.toString()}`,
    signal
  );
}

export function fetchValidationFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<ValidationCentreReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<ValidationCentreReport>(
    `/api/v1/validation/fixture?${params.toString()}`,
    signal
  );
}

export function fetchNetWorthFixture(
  params: {
    mode?: "success" | "failure";
    startDate?: string;
    asOfDate?: string;
  } = {},
  signal?: AbortSignal
): Promise<NetWorthReport> {
  const query = new URLSearchParams({ mode: params.mode ?? "success" });
  if (params.startDate) query.set("start_date", params.startDate);
  if (params.asOfDate) query.set("as_of_date", params.asOfDate);
  return requestJson<NetWorthReport>(
    `/api/v1/net-worth/fixture?${query.toString()}`,
    signal
  );
}

export function fetchTargetAllocationFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<TargetAllocationReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<TargetAllocationReport>(
    `/api/v1/allocation-view/fixture?${params.toString()}`,
    signal
  );
}

export function fetchMarketReplayFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<MarketReplayReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<MarketReplayReport>(
    `/api/v1/market-replay/fixture?${params.toString()}`,
    signal
  );
}

export function fetchCounterfactualFixture(
  params: {
    mode?: "success" | "failure";
    sectorCapPct?: number;
    policyMode?: CounterfactualPolicyMode;
    buyThreshold?: number;
    otherVetoActive?: boolean;
  } = {},
  signal?: AbortSignal
): Promise<ChallengeDecisionReport> {
  const query = new URLSearchParams({
    mode: params.mode ?? "success",
    sector_cap_pct: String(params.sectorCapPct ?? 35),
    policy_mode: params.policyMode ?? "ALL_OR_NOTHING",
    buy_threshold: String(params.buyThreshold ?? 0.6),
    other_veto_active: String(params.otherVetoActive ?? false),
  });
  return requestJson<ChallengeDecisionReport>(
    `/api/v1/counterfactual/fixture?${query.toString()}`,
    signal
  );
}

export function fetchAssistantContext(
  signal?: AbortSignal
): Promise<AssistantContextResponse> {
  return requestJson<AssistantContextResponse>("/api/v1/assistant/context", signal);
}

export function fetchAssistantFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<AssistantFixtureBundle> {
  const params = new URLSearchParams({ mode });
  return requestJson<AssistantFixtureBundle>(
    `/api/v1/assistant/fixture?${params.toString()}`,
    signal
  );
}

export async function queryAssistant(
  payload: AssistantQueryRequest,
  signal?: AbortSignal
): Promise<AssistantResponse> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/api/v1/assistant/query`, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
      signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ApiError(
      0,
      "Unable to reach the Stratium API. Ensure the local backend is running."
    );
  }
  if (!response.ok) {
    let detail = `Request failed (${response.status}).`;
    try {
      const body = await response.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      // keep default detail
    }
    throw new ApiError(response.status, detail);
  }
  return (await response.json()) as AssistantResponse;
}

export function fetchReleaseFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<ReleaseRehearsalReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<ReleaseRehearsalReport>(
    `/api/v1/release/fixture?${params.toString()}`,
    signal
  );
}

export async function attemptFinalRelease(signal?: AbortSignal): Promise<never> {
  const response = await fetch(`${API_BASE}/api/v1/release/final`, {
    method: "POST",
    headers: { Accept: "application/json" },
    signal,
  });
  let detail = `Final evaluation blocked (${response.status}).`;
  try {
    const body = await response.json();
    if (body?.detail) detail = String(body.detail);
  } catch {
    // keep default
  }
  throw new ApiError(response.status, detail);
}

export function fetchStagingFixture(
  mode: "success" | "failure" = "success",
  signal?: AbortSignal
): Promise<PublicStagingReport> {
  const params = new URLSearchParams({ mode });
  return requestJson<PublicStagingReport>(
    `/api/v1/staging/fixture?${params.toString()}`,
    signal
  );
}

export async function attemptPublicPublish(signal?: AbortSignal): Promise<never> {
  const response = await fetch(`${API_BASE}/api/v1/staging/publish`, {
    method: "POST",
    headers: { Accept: "application/json" },
    signal,
  });
  let detail = `Publication blocked (${response.status}).`;
  try {
    const body = await response.json();
    if (body?.detail) detail = String(body.detail);
  } catch {
    // keep default
  }
  throw new ApiError(response.status, detail);
}
