import type { RunManifest } from "../types";

export type NavTab = "overview" | "networth" | "allocation" | "replay" | "challenge" | "factors" | "lab" | "timeline" | "scanner" | "performance" | "ablation" | "research" | "validation" | "risk" | "ledger" | "sources";

interface FloatingNavProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  runs: RunManifest[];
  selectedRunId: string;
  onSelectRun: (runId: string) => void;
}

const TABS: { id: NavTab; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "networth", label: "Net Worth" },
  { id: "allocation", label: "Allocation" },
  { id: "replay", label: "Replay" },
  { id: "challenge", label: "Challenge" },
  { id: "factors", label: "Receipt" },
  { id: "lab", label: "Factor Lab" },
  { id: "timeline", label: "Timeline" },
  { id: "scanner", label: "Scanner" },
  { id: "performance", label: "Performance" },
  { id: "ablation", label: "Offline Demo" },
  { id: "research", label: "Research Lab" },
  { id: "validation", label: "Validation" },
  { id: "risk", label: "Risk Centre" },
  { id: "sources", label: "Sources" },
];

export function FloatingNav({
  activeTab,
  onSelectTab,
  runs,
  selectedRunId,
  onSelectRun,
}: FloatingNavProps) {
  return (
    <header className="nav-wrap">
      <nav className="floating-nav" aria-label="Primary">
        <div className="brand">
          <svg
            className="brand-mark"
            width="24"
            height="24"
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <path
              d="M4 17.5 L12 13 L20 17.5"
              fill="none"
              stroke="#b08b3e"
              strokeWidth="1.6"
              strokeLinecap="round"
            />
            <path
              d="M4 14.2 L12 9.7 L20 14.2"
              fill="none"
              stroke="#4f7c66"
              strokeWidth="1.6"
              strokeLinecap="round"
            />
            <path
              d="M4 10.9 L12 6.4 L20 10.9"
              fill="none"
              stroke="#526478"
              strokeWidth="1.6"
              strokeLinecap="round"
            />
            <path
              d="M6.5 7.6 L12 4.4 L17.5 7.6"
              fill="none"
              stroke="#6f658e"
              strokeWidth="1.5"
              strokeLinecap="round"
            />
            <circle cx="12" cy="19.5" r="1.4" fill="#b86357" />
          </svg>
          <span className="wordmark">Stratium</span>
        </div>

        <div className="nav-tabs" role="tablist" aria-label="Receipt sections">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              id={`tab-${tab.id}`}
              type="button"
              role="tab"
              aria-selected={activeTab === tab.id}
              aria-controls="receipt-panel"
              className={`nav-tab ${activeTab === tab.id ? "is-active" : ""}`}
              onClick={() => onSelectTab(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="nav-context">
          <label htmlFor="run-selector" className="sr-only">
            Select run
          </label>
          <select
            id="run-selector"
            className="run-select"
            value={selectedRunId}
            onChange={(e) => onSelectRun(e.target.value)}
            aria-label="Select run"
            disabled={runs.length === 0}
          >
            {runs.length === 0 ? (
              <option value="">No runs available</option>
            ) : (
              runs.map((run) => (
                <option key={run.run_id} value={run.run_id}>
                  {run.run_id} · {run.as_of_date}
                </option>
              ))
            )}
          </select>
        </div>
      </nav>
    </header>
  );
}
