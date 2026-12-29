import { OptionBar } from "./components/OptionBar";
import { WorkspaceTabs } from "./components/Workspace";
import { Folio, folios } from "./components/Folio";
import "./folio.css";
import {
  HistoricalTools,
  historicalTabs,
  SignalGrid,
} from "./components/HistoricalTools";
import { offline } from "./offline";
import { useCallback, useEffect, useState } from "react";
import { ApiError, fetchReceipt, fetchRuns } from "./api";
import { AblationPanel } from "./components/AblationPanel";
import { AssistantDrawer } from "./components/AssistantDrawer";
import { Dashboard, Study, run } from "./components/Dashboard";
import { FloatingNav, TABS, type NavTab } from "./components/FloatingNav";
import { AllocationPanel } from "./components/AllocationPanel";
import { MarketReplayPanel } from "./components/MarketReplayPanel";
import { ChallengeDecisionPanel } from "./components/ChallengeDecisionPanel";
import { FactorLabPanel } from "./components/FactorLabPanel";
import { NetWorthPanel } from "./components/NetWorthPanel";
import { PerformancePanel } from "./components/PerformancePanel";
import { ReceiptView } from "./components/ReceiptView";
import { ReleaseCentrePanel } from "./components/ReleaseCentrePanel";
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

const tour: [NavTab, string, string][] = [
  [
    "overview",
    "Compare the two paths",
    "Stratium held cash when few stocks qualified. Its net return trailed NIFTY. Switch to Drawdown to compare losses from each peak.",
  ],
  [
    "decisions",
    "Trace a purchase",
    "Three positive contributions put HDFCBANK exactly at 0.60 on 2 December. Scroll to the receipt to see how the simulator charged both fills.",
  ],
  [
    "history",
    "Replay the next open",
    "The order filled on 5 December. Step back one session to see the portfolio before entry, then move forward to see the change in cash.",
  ],
  [
    "challenge",
    "Change the rule",
    "Move the minimum score from 0.70 to 0.60. The signal qualifies again. The original ledger stays unchanged.",
  ],
  [
    "ablation",
    "Test each factor",
    "Removing relative performance hurt the result most. Removing direction improved it. These comparisons are development evidence only.",
  ],
  [
    "performance",
    "Check the target",
    "The strategy reached its 1% monthly target in eight months out of 36. Inspect the monthly grid and annual results.",
  ],
  [
    "validation",
    "Report the loss",
    "The previously explored validation lost 7.53% with a different starting balance. The sealed period remains untested.",
  ],
];

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>(
    initialRunIdFromUrl() ? "factors" : "overview",
  );
  const [trade, setTrade] = useState(run.trades.length - 1);
  const [frame, setFrame] = useState(run.equity_curve.length - 1);
  const [examples, setExamples] = useState(false);
  const supportsHistory = historicalTabs.includes(activeTab);
  const historical = supportsHistory && !examples;
  const [menu, expand] = useState(false);
  const [step, setStep] = useState(-1);
  const navigate = (tab: NavTab) => {
    if (window.innerWidth <= 700) expand(false);
    setStep(-1);
    setExamples(false);
    setActiveTab(tab);
    document.documentElement.scrollTop = 0;
    document.documentElement.scrollLeft = 0;
    document.getElementById("main-content")?.focus({ preventScroll: true });
  };
  const showStep = (i: number) => {
    if (i < 0 || i >= tour.length) {
      navigate("overview");
      return;
    }
    const sample = run.trades.length - 1;
    setTrade(sample);
    setFrame(
      tour[i][0] === "history"
        ? run.equity_curve.findIndex(
            (p) => p.session_date === run.trades[sample].entry.execution_date,
          )
        : run.equity_curve.length - 1,
    );
    navigate(tour[i][0]);
    setStep(i);
  };
  const [replaySymbol, setReplaySymbol] = useState<string>("INFY");
  const [runs, setRuns] = useState<RunManifest[]>([]);
  const [selectedRunId, setSelectedRunId] =
    useState<string>(initialRunIdFromUrl);
  const [receipt, setReceipt] = useState<TradeReceipt | null>(null);
  const [loadingRuns, setLoadingRuns] = useState(true);
  const [loadingReceipt, setLoadingReceipt] = useState(false);
  const [error, setError] = useState<{ title: string; message: string } | null>(
    null,
  );
  const [reloadNonce, setReloadNonce] = useState(0);

  const loadRuns = useCallback(() => {
    setReloadNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    if (activeTab !== "factors" && activeTab !== "ledger") return;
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
  }, [reloadNonce, activeTab]);

  useEffect(() => {
    if (!selectedRunId) {
      setReceipt(null);
      return;
    }

    if (activeTab !== "factors" && activeTab !== "ledger") return;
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
  }, [selectedRunId, reloadNonce, activeTab]);

  const handleSelectRun = useCallback((runId: string) => {
    setSelectedRunId(runId);
    const url = new URL(window.location.href);
    url.searchParams.set("run", runId);
    window.history.replaceState({}, "", url.toString());
  }, []);

  return (
    <div
      className={"app-shell studio " + (menu ? "expanded" : "")}
      onKeyDown={(e) => {
        if (e.key === "Escape") expand(false);
      }}
    >
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>

      <FloatingNav
        menu={menu}
        expand={expand}
        demo={() => showStep(0)}
        activeTab={activeTab}
        onSelectTab={navigate}
        runs={runs}
        selectedRunId={selectedRunId}
        onSelectRun={handleSelectRun}
      />

      <main
        id="main-content"
        tabIndex={-1}
        className={
          folios.includes(activeTab) && step < 0
            ? "container"
            : "container workspace page-" +
              activeTab +
              (historical ? " recorded" : "")
        }
      >
        {folios.includes(activeTab) && step < 0 ? (
          <Folio page={activeTab} go={navigate} />
        ) : (
          <>
            {step < 0 && <WorkspaceTabs page={activeTab} go={navigate} />}
            <div key={step >= 0 ? "tour" : "head-" + activeTab} className="page-head">
              <p className="tagline">
                {historical && activeTab === "release"
                  ? "Owner records · Final evaluation locked"
                  : historical && activeTab === "validation"
                    ? "Recorded validation / 2023–24 · Development uncertainty / 2020–22"
                    : historical ||
                        [
                          "analytics",
                          "overview",
                          "history",
                          "decisions",
                          "performance",
                          "study",
                        ].includes(activeTab)
                      ? "Historical simulation · Development / 2020–22"
                      : [
                            "research",
                            "scanner",
                            "lab",
                            "ablation",
                            "sources",
                            "timeline",
                          ].includes(activeTab)
                        ? "Independent studies · Separate datasets"
                        : "Synthetic example · Separate from the historical portfolio"}
              </p>
              <div className="bar">
                <h1>
                  {activeTab === "overview"
                    ? "Command Centre"
                    : activeTab === "history"
                      ? "Market replay"
                      : TABS.find((t) => t.id === activeTab)?.label}
                </h1>
                {activeTab === "overview" && step < 0 && (
                  <button className="tour-start" onClick={() => showStep(0)}>
                    Start guided demo →
                  </button>
                )}
              </div>
              {step >= 0 && (
                <section className="tour" aria-live="polite">
                  <div className="bar">
                    <strong>
                      {step + 1} / {tour.length} · {tour[step][1]}
                    </strong>
                    <div>
                      {step > 0 && (
                        <button onClick={() => showStep(step - 1)}>Back</button>
                      )}
                      <button onClick={() => showStep(step + 1)}>
                        {step === tour.length - 1 ? "Finish" : "Next →"}
                      </button>
                      <button onClick={() => setStep(-1)}>Exit demo</button>
                    </div>
                  </div>
                  <p>{tour[step][2]}</p>
                </section>
              )}
            </div>
            {supportsHistory && step < 0 && !offline && (
              <div className="bar evidence-switch">
                <OptionBar>
                  <button
                    aria-pressed={historical}
                    onClick={() => setExamples(false)}
                  >
                    {activeTab === "release"
                      ? "Readiness"
                      : activeTab === "validation"
                        ? "Saved evidence"
                        : "Historical data"}
                  </button>
                  <button
                    aria-pressed={examples}
                    onClick={() => setExamples(true)}
                  >
                    {activeTab === "research"
                      ? "Independent experiments"
                      : activeTab === "scanner"
                        ? "Wider universe"
                        : activeTab === "lab"
                          ? "INFY inspector"
                          : activeTab === "ablation"
                            ? "Custom trials"
                            : activeTab === "timeline"
                              ? "Single-stock study"
                              : activeTab === "release"
                                ? "Rehearsal example"
                                : "Synthetic example"}
                  </button>
                </OptionBar>
              </div>
            )}
            {historical ? (
              <HistoricalTools
                key={activeTab}
                tab={activeTab}
                frame={frame}
                setFrame={setFrame}
                trade={trade}
                select={setTrade}
                navigate={navigate}
              />
            ) : activeTab === "study" ? (
              <Study navigate={navigate} />
            ) : activeTab === "analytics" ||
              activeTab === "overview" ||
              activeTab === "decisions" ||
              activeTab === "history" ? (
              <Dashboard
                view={activeTab === "analytics" ? "overview" : activeTab}
                trade={trade}
                frame={frame}
                setFrame={setFrame}
                select={(i) => {
                  setTrade(i);
                  navigate("decisions");
                }}
                navigate={navigate}
              />
            ) : activeTab === "sources" ? (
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
              <ScannerPanel />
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
            ) : activeTab === "release" ? (
              <ReleaseCentrePanel />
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
            {activeTab === "history" && <SignalGrid frame={frame} />}
          </>
        )}
      </main>

      <AssistantDrawer
        key={activeTab + String(examples)}
        historicalView={historical}
        frame={frame}
        trade={trade}
        activeTab={activeTab}
        onNavigate={(tab, symbol) => {
          if (symbol) setReplaySymbol(symbol);
          navigate(tab);
          if (symbol) setExamples(true);
        }}
      />
    </div>
  );
}

export default App;
