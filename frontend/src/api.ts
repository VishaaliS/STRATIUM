import type {
  CoverageReport,
  DailyScoreExplanation,
  DataExposureResponse,
  PermittedRangeResponse,
  PortfolioFixtureResponse,
  PositionTimeline,
  ReconciliationReport,
  RunManifest,
  SessionScanResult,
  TradeReceipt,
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
