import { useCallback, useEffect, useState } from "react";
import { ApiError, fetchReceipt, fetchRuns } from "./api";
import { AblationPanel } from "./components/AblationPanel";
import { FloatingNav, type NavTab } from "./components/FloatingNav";
import { AllocationPanel } from "./components/AllocationPanel";
import { MarketReplayPanel } from "./components/MarketReplayPanel";
import { ChallengeDecisionPanel } from "./components/ChallengeDecisionPanel";
import { FactorLabPanel } from "./components/FactorLabPanel";
import { NetWorthPanel } from "./components/NetWorthPanel";
import { PerformancePanel } from "./components/PerformancePanel";
import { ReceiptView } from "./components/ReceiptView";
import { ResearchLabPanel } from "./components/ResearchLabPanel";
import { RiskCentrePanel } from "./components/RiskCentrePanel";
import { ScannerPanel } from "./components/ScannerPanel";
import { SourcesPanel } from "./components/SourcesPanel";
import { StatePanel } from "./components/StatePanel";
import { TimelinePanel } from "./components/TimelinePanel";
import { ValidationCentrePanel } from "./components/ValidationCentrePanel";
import type { RunManifest, TradeReceipt } from "./types";

function initialRunIdFromUrl(): string {
  const params = new URLSearchParams(window.location.search);
  return params.get("run")?.trim() ?? "";
}

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("overview");
  const [replaySymbol, setReplaySymbol] = useState<string>("INFY");
  const [runs, setRuns] = useState<RunManifest[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string>(initialRunIdFromUrl);
  const [receipt, setReceipt] = useState<TradeReceipt | null>(null);
  const [loadingRuns, setLoadingRuns] = useState(true);
  const [loadingReceipt, setLoadingReceipt] = useState(false);
  const [error, setError] = useState<{ title: string; message: string } | null>(
    null
  );
  const [reloadNonce, setReloadNonce] = useState(0);

  const loadRuns = useCallback(() => {
    setReloadNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setLoadingRuns(true);
    setError(null);

    fetchRuns(controller.signal)
      .then((data) => {
        setRuns(data);
        const fromUrl = initialRunIdFromUrl();
        if (fromUrl) {
          setSelectedRunId(fromUrl);
        } else if (data.length > 0) {
          setSelectedRunId((prev) => prev || data[0].run_id);
        }
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        const message =
          err instanceof ApiError
            ? err.message
            : "Could not load available runs.";
        setError({ title: "Runs unavailable", message });
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoadingRuns(false);
        }
      });

    return () => controller.abort();
  }, [reloadNonce]);

  useEffect(() => {
    if (!selectedRunId) {
      setReceipt(null);
      return;
    }

    const controller = new AbortController();
    setLoadingReceipt(true);
    setError(null);

    fetchReceipt(selectedRunId, controller.signal)
      .then((data) => {
        setReceipt(data);
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setReceipt(null);
        if (err instanceof ApiError && err.status === 404) {
          setError({
            title: "Run not found",
            message: `No permitted receipt exists for run "${selectedRunId}". Select a valid run from the top bar.`,
          });
        } else if (err instanceof ApiError && err.status === 403) {
          setError({
            title: "Access restricted",
            message: "This run partition is sealed and cannot be viewed here.",
          });
        } else if (err instanceof ApiError && err.status === 400) {
          setError({
            title: "Invalid run identifier",
            message: "The requested run ID is not in a valid format.",
          });
        } else {
          setError({
            title: "Receipt unavailable",
            message:
              err instanceof ApiError
                ? err.message
                : "Could not load the decision receipt.",
          });
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoadingReceipt(false);
        }
      });

    return () => controller.abort();
  }, [selectedRunId, reloadNonce]);

  const handleSelectRun = useCallback((runId: string) => {
    setSelectedRunId(runId);
    const url = new URL(window.location.href);
    url.searchParams.set("run", runId);
    window.history.replaceState({}, "", url.toString());
  }, []);

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Skip to receipt
      </a>

      <FloatingNav
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        runs={runs}
        selectedRunId={selectedRunId}
        onSelectRun={handleSelectRun}
      />

      <main id="main-content" className="container">
        <div className="page-head">
          <p className="tagline">Intelligence behind every decision.</p>
          <h1>Decision Receipt Overview</h1>
          <p className="page-sub">
            Verify one deterministic five-factor trade from evidence through
            risk approval and cost-aware execution.
          </p>
        </div>

        {activeTab === "sources" ? (
          <SourcesPanel />
        ) : activeTab === "allocation" ? (
          <AllocationPanel />
        ) : activeTab === "replay" ? (
          <MarketReplayPanel initialSymbol={replaySymbol} />
        ) : activeTab === "challenge" ? (
          <ChallengeDecisionPanel />
        ) : activeTab === "networth" ? (
          <NetWorthPanel />
        ) : activeTab === "lab" ? (
          <FactorLabPanel />
        ) : activeTab === "timeline" ? (
          <TimelinePanel />
        ) : activeTab === "scanner" ? (
          <ScannerPanel
            onInspectInReplay={(sym) => {
              setReplaySymbol(sym);
              setActiveTab("replay");
            }}
          />
        ) : activeTab === "performance" ? (
          <PerformancePanel />
        ) : activeTab === "ablation" ? (
          <AblationPanel />
        ) : activeTab === "research" ? (
          <ResearchLabPanel />
        ) : activeTab === "validation" ? (
          <ValidationCentrePanel />
        ) : activeTab === "risk" ? (
          <RiskCentrePanel />
        ) : loadingRuns || loadingReceipt ? (
          <StatePanel
            kind="loading"
            title="Loading decision receipt"
            message="Fetching verified run metadata and receipt from the Stratium service."
          />
        ) : error ? (
          <StatePanel
            kind="error"
            title={error.title}
            message={error.message}
            actionLabel="Retry"
            onAction={loadRuns}
          />
        ) : !receipt ? (
          <StatePanel
            kind="empty"
            title="No permitted runs found"
            message="Run `python -m stratium trace` from the project root to generate the seeded synthetic receipt, then refresh."
            actionLabel="Refresh"
            onAction={loadRuns}
          />
        ) : (
          <ReceiptView receipt={receipt} activeTab={activeTab} />
        )}
      </main>
    </div>
  );
}

export default App;
