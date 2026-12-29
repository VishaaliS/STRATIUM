import { useState } from "react";
import {
  Home,
  Command,
  LayoutGrid,
  ChartNoAxesCombined,
  ChevronDown,
  PanelLeft,
  PlayCircle,
  Workflow,
  Landmark,
  Target,
  GitBranch,
  Microscope,
  History,
  Wallet,
  ChartPie,
  ShieldCheck,
  FlaskConical,
  ScanLine,
  CalendarDays,
  SlidersHorizontal,
  ChartColumn,
  Scale,
  CircleCheck,
  Lock,
  FileText,
} from "./Icons";
import { offline } from "../offline";
import type { RunManifest } from "../types";

export type NavTab =
  | "composition"
  | "worthflow"
  | "income"
  | "incomeflow"
  | "analytics"
  | "study"
  | "decisions"
  | "history"
  | "overview"
  | "networth"
  | "allocation"
  | "replay"
  | "challenge"
  | "factors"
  | "lab"
  | "timeline"
  | "scanner"
  | "performance"
  | "ablation"
  | "research"
  | "validation"
  | "risk"
  | "release"
  | "ledger"
  | "sources";

interface FloatingNavProps {
  activeTab: NavTab;
  menu: boolean;
  expand: (open: boolean) => void;
  demo: () => void;
  onSelectTab: (tab: NavTab) => void;
  runs: RunManifest[];
  selectedRunId: string;
  onSelectRun: (runId: string) => void;
}

export const TABS: { id: NavTab; label: string }[] = [
  { id: "analytics", label: "Portfolio analytics" },
  { id: "study", label: "Research" },
  { id: "decisions", label: "Decisions" },
  { id: "history", label: "Replay" },
  { id: "overview", label: "Overview" },
  { id: "networth", label: "Net Worth" },
  { id: "allocation", label: "Allocation" },
  { id: "replay", label: "Replay demo" },
  { id: "challenge", label: "Challenge" },
  { id: "factors", label: "Sample receipt" },
  { id: "lab", label: "Factor Lab" },
  { id: "timeline", label: "Timeline" },
  { id: "scanner", label: "Scanner" },
  { id: "performance", label: "Performance" },
  { id: "ablation", label: "Factor impact" },
  { id: "research", label: "Research Lab" },
  { id: "validation", label: "Validation" },
  { id: "risk", label: "Risk Centre" },
  { id: "release", label: "Release" },
  { id: "sources", label: "Sources" },
];

const primary = [
  ["overview", "Overview", Home],
  ["performance", "Performance", ChartNoAxesCombined],
  ["decisions", "Decisions", Target],
  ["history", "Market replay", History],
] as const;
const groups = [
  [
    "Portfolio",
    Wallet,
    [
      ["composition", "Composition", ChartPie],
      ["analytics", "Analytics", ChartNoAxesCombined],
      ["worthflow", "Net worth flow", Workflow],
      ["networth", "Net Worth", Wallet],
      ["allocation", "Allocation", ChartColumn],
      ["income", "Income dashboard", Landmark],
      ["incomeflow", "Income flow", GitBranch],
    ],
  ],
  [
    "Research",
    Microscope,
    [
      ["study", "Research", Microscope],
      ["research", "Research Lab", FlaskConical],
      ["lab", "Factor Lab", SlidersHorizontal],
      ["ablation", "Factor impact", ChartColumn],
      ["scanner", "Scanner", ScanLine],
      ["challenge", "Challenge", Scale],
      ["timeline", "Timeline", CalendarDays],
    ],
  ],
  [
    "More tools",
    LayoutGrid,
    [
      ["risk", "Risk Centre", ShieldCheck],
      ["validation", "Validation", CircleCheck],
      ["release", "Release", Lock],
      ["sources", "Sources", FileText],
      ["factors", "Sample receipt", FileText],
      ["replay", "Replay demo", History],
    ],
  ],
] as const;

export function FloatingNav({
  activeTab,
  menu,
  expand,
  demo,
  onSelectTab,
  runs,
  selectedRunId,
  onSelectRun,
}: FloatingNavProps) {
  const current = groups.find(([, , links]) =>
    links.some(([id]) => id === activeTab),
  )?.[0];
  const [open, setOpen] = useState<string | undefined>(current);
  function link([id, label, Icon]: readonly [NavTab, string, typeof Wallet]) {
    return (
      <button
        key={id}
        id={"tab-" + id}
        title={label}
        aria-label={label}
        aria-current={id === activeTab ? "page" : undefined}
        onClick={() => onSelectTab(id)}
      >
        <Icon />
        <span>{label}</span>
      </button>
    );
  }
  return (
    <nav className="frail" aria-label="Primary">
      <button
        className="emblem"
        aria-label="Stratium home"
        onClick={() => onSelectTab("overview")}
      >
        <Command />
        <span>Stratium</span>
      </button>
      <button
        title={menu ? "Collapse sidebar" : "Expand sidebar"}
        aria-label="All tools"
        aria-expanded={menu}
        onClick={() => {
          setOpen(current);
          expand(!menu);
        }}
      >
        <PanelLeft />
        <span>Collapse sidebar</span>
      </button>
      {primary.map(link)}
      {groups.map(([name, Icon, links]) => {
        const shown = menu && open === name;
        return (
          <div className="rail-group" key={name}>
            <button
              title={name}
              aria-label={name + " menu"}
              aria-expanded={shown}
              data-current={current === name && !shown}
              onClick={() => {
                setOpen(shown ? undefined : name);
                expand(true);
              }}
            >
              <Icon />
              <span>{name}</span>
              <ChevronDown />
            </button>
            <div className="rail-children" inert={!shown}>
              <div>
                {links.map((item) =>
                  offline && ["sources", "factors", "replay"].includes(item[0])
                    ? null
                    : link(item),
                )}
              </div>
            </div>
          </div>
        );
      })}
      <button
        title="Start guided demo"
        aria-label="Start guided demo"
        className="tour-start"
        onClick={demo}
      >
        <PlayCircle />
        <span>Guided demo</span>
      </button>
      {menu && activeTab === "factors" && (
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
      )}
    </nav>
  );
}
