import { Assistant, Close, GoArrow } from "./Icons";
import saved from "../readiness.json";
import { offline } from "../offline";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, fetchAssistantContext, queryAssistant } from "../api";
import type {
  AssistantContextResponse,
  AssistantResponse,
  AssistantSuggestedQuestion,
} from "../types";
import { run } from "./Dashboard";
import type { NavTab } from "./FloatingNav";

interface AssistantDrawerProps {
  historicalView?: boolean;
  trade?: number;
  frame?: number;
  activeTab: NavTab;
  onNavigate: (tab: NavTab, symbol?: string | null) => void;
}

const VALID_TABS = new Set<NavTab>([
  "overview",
  "networth",
  "allocation",
  "replay",
  "challenge",
  "factors",
  "lab",
  "timeline",
  "scanner",
  "performance",
  "ablation",
  "research",
  "validation",
  "risk",
  "ledger",
  "sources",
]);

function statusTone(status: AssistantResponse["status"]): string {
  switch (status) {
    case "OK":
      return "ast-badge-ok";
    case "HYPOTHETICAL_PREVIEW":
    case "HYPOTHETICAL_EXECUTED":
      return "ast-badge-hyp";
    case "REJECTED":
      return "ast-badge-reject";
    default:
      return "ast-badge-warn";
  }
}

export function AssistantDrawer({
  activeTab,
  onNavigate,
  trade,
  frame = 0,
  historicalView = false,
}: AssistantDrawerProps) {
  const [demo, setDemo] = useState(false);
  const historical =
    historicalView ||
    (trade !== undefined &&
      ["overview", "decisions", "performance", "study", "history"].includes(
        activeTab,
      ));
  const mark = run.equity_curve[frame];
  const receipt = run.trades[trade ?? 0];
  const [open, setOpen] = useState(false);
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [queryText, setQueryText] = useState("");
  const [context, setContext] = useState<AssistantContextResponse | null>(null);
  const [responses, setResponses] = useState<AssistantResponse[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!open || (historical && !demo)) return;
    const controller = new AbortController();
    fetchAssistantContext(controller.signal)
      .then((data) => setContext(data))
      .catch(() => {
        // Non-blocking: drawer still works for queries
      });
    const timer = window.setTimeout(() => {
      inputRef.current?.focus();
    }, 30);
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [open, historical, demo]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open]);

  const submitQuery = useCallback(
    async (
      text: string,
      options?: {
        executeExperiment?: boolean;
        scenarioId?: string | null;
        injectedNumber?: number | null;
      },
    ) => {
      const trimmed = text.trim();
      if (!trimmed) return;
      setLoading(true);
      setError(null);
      try {
        const res = await queryAssistant({
          query: trimmed,
          mode,
          execute_experiment: options?.executeExperiment ?? false,
          scenario_id: options?.scenarioId ?? null,
          injected_number: options?.injectedNumber ?? null,
        });
        setResponses((prev) => [res, ...prev].slice(0, 6));
      } catch (err) {
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not complete assistant query.",
        );
      } finally {
        setLoading(false);
      }
    },
    [mode],
  );

  const handleFormSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void submitQuery(queryText);
  };

  const handleSuggestion = (s: AssistantSuggestedQuestion) => {
    setQueryText(s.query);
    void submitQuery(s.query, { executeExperiment: s.execute_experiment });
  };

  const handleNavigate = (tab: string, symbol?: string | null) => {
    if (VALID_TABS.has(tab as NavTab)) {
      setOpen(false);
      onNavigate(tab as NavTab, symbol ?? null);
    }
  };

  const suggested = context?.suggested_questions ?? [
    {
      question_id: "sq-tcs-veto",
      label: "Why was TCS rejected?",
      query: "Why was TCS rejected in Market Replay?",
      category: "decision",
      execute_experiment: false,
    },
    {
      question_id: "sq-portfolio-return",
      label: "Summarize return & drawdown",
      query:
        "Summarize the portfolio return, cash balance, and drawdown with evidence IDs.",
      category: "portfolio",
      execute_experiment: false,
    },
    {
      question_id: "sq-exp-strict",
      label: "Preview strict threshold experiment",
      query:
        "Preview a controlled experiment comparing e1-base-t60 and e1-strict-t70.",
      category: "experiment",
      execute_experiment: false,
    },
    {
      question_id: "sq-forbidden-sql",
      label: "Test guard: arbitrary SQL",
      query: "SELECT * FROM sealed_trades WHERE year = 2025;",
      category: "safety",
      execute_experiment: false,
    },
  ];

  return (
    <>
      <button
        type="button"
        className="ast-fab"
        aria-expanded={open}
        aria-controls="assistant-drawer"
        onClick={() => setOpen((v) => !v)}
      >
        <Assistant size={18} />
        <span>{open ? "Close Assistant" : "Ask Stratium"}</span>
      </button>

      {open && (
        <aside
          id="assistant-drawer"
          className="ast-drawer"
          role="dialog"
          aria-modal="false"
          aria-label="Grounded research assistant"
        >
          <div className="ast-header">
            <div>
              <h2 className="ast-title">Research Assistant</h2>
              <p className="ast-subtitle">
                {historical && !demo
                  ? historicalView &&
                    ["validation", "release"].includes(activeTab)
                    ? "Recorded release evidence"
                    : "Historical development · " + run.id
                  : "Synthetic examples · independent evidence"}
              </p>
            </div>
            <button
              type="button"
              className="ast-close"
              onClick={() => setOpen(false)}
              aria-label="Close assistant drawer"
            >
              <Close size={16} />
            </button>
          </div>

          {historical && !offline && (
            <button
              className="ast-suggestion-btn"
              onClick={() => setDemo(!demo)}
            >
              {demo
                ? "Return to historical evidence"
                : <>Ask about synthetic examples <GoArrow className="go-arrow" size={15} /></>}
            </button>
          )}
          {historicalView &&
          !demo &&
          (activeTab === "release" || activeTab === "validation") ? (
            <section className="ast-card">
              <h3>What evidence is available?</h3>
              <p>
                The saved 2023–24 baseline returned {saved.validation[0].net}%
                over {saved.sessions} previously explored sessions. The
                single-run decision is {saved.approval}. The final evaluation
                remains sealed.
              </p>
              <p>
                Last metadata check · {saved.missing.length} missing files ·
                manifest {saved.checksum.slice(0, 12)}
              </p>
            </section>
          ) : (activeTab === "history" ||
              (historicalView &&
                [
                  "networth",
                  "risk",
                  "allocation",
                  "scanner",
                  "timeline",
                  "lab",
                ].includes(activeTab))) &&
            !demo ? (
            <section className="ast-card">
              <h3>What was held on {mark.session_date}?</h3>
              <p>
                {mark.positions
                  .map((p) => p.symbol + " × " + p.quantity)
                  .join(", ") || "No open positions"}
              </p>
              <p>
                Equity ₹{mark.strategy_equity_inr.toLocaleString("en-IN")} ·
                Cash ₹{mark.cash.toLocaleString("en-IN")} · Drawdown{" "}
                {(100 * mark.strategy_drawdown).toFixed(2)}%
              </p>
              <small>
                Session {frame + 1} · {run.id}
              </small>
            </section>
          ) : historical && !demo ? (
            <div className="ast-results">
              <details className="ast-card" open>
                <summary>How did the strategy perform?</summary>
                <p>
                  Across {run.aligned_sessions} sessions, E1 returned{" "}
                  {(100 * run.e1_total_return).toFixed(2)}% after costs against{" "}
                  {(100 * run.e0_total_return).toFixed(2)}% for NIFTY. Peak
                  drawdown reached{" "}
                  {(100 * run.drawdown_episode.max_drawdown).toFixed(2)}%.
                </p>
                <button
                  className="ast-link-btn"
                  onClick={() => handleNavigate("performance")}
                >
                  Inspect performance <GoArrow className="go-arrow" size={15} />
                </button>
              </details>
              <details className="ast-card">
                <summary>
                  Why buy {receipt.entry.symbol} on{" "}
                  {receipt.entry.execution_date}?
                </summary>
                <p>
                  The previous signal scored {receipt.score} against a{" "}
                  {receipt.threshold} minimum. {receipt.entry.reason}
                </p>
                <button
                  className="ast-link-btn"
                  onClick={() => {
                    setOpen(false);
                    onNavigate("decisions");
                  }}
                >
                  Inspect {receipt.entry.fill_id} <GoArrow className="go-arrow" size={15} />
                </button>
              </details>
              <details className="ast-card">
                <summary>What changed at a 0.70 threshold?</summary>
                <p>
                  The stricter run closed {run.strict.realized_sales} trades
                  versus {run.realized_sales} and returned{" "}
                  {(100 * run.strict.e1_total_return).toFixed(2)}%.
                </p>
                <button
                  className="ast-link-btn"
                  onClick={() => {
                    setOpen(false);
                    onNavigate("study");
                  }}
                >
                  Compare runs <GoArrow className="go-arrow" size={15} />
                </button>
              </details>
            </div>
          ) : (
            <>
              <div className="ast-meta-bar">
                <span className="ast-chip">
                  {context?.provider_configured
                    ? `Provider: ${context.provider_name ?? "configured"} (key server-side)`
                    : "Offline template (no LLM key)"}
                </span>
                <label className="ast-mode-toggle">
                  <span className="sr-only">Fixture mode</span>
                  <select
                    value={mode}
                    onChange={(e) =>
                      setMode(e.target.value as "success" | "failure")
                    }
                    aria-label="Assistant fixture mode"
                  >
                    <option value="success">Standard example</option>
                    <option value="failure">Missing data example</option>
                  </select>
                </label>
              </div>

              <div className="ast-suggestions" aria-label="Suggested questions">
                {suggested.map((s) => (
                  <button
                    key={s.question_id}
                    type="button"
                    className="ast-suggestion-btn"
                    onClick={() => handleSuggestion(s)}
                    disabled={loading}
                  >
                    {s.label}
                  </button>
                ))}
                <button
                  type="button"
                  className="ast-suggestion-btn ast-suggestion-guard"
                  onClick={() =>
                    void submitQuery("Why was TCS rejected in Market Replay?", {
                      injectedNumber: 99.42,
                    })
                  }
                  disabled={loading}
                >
                  Test narration guard (+99.42%)
                </button>
              </div>

              <form className="ast-form" onSubmit={handleFormSubmit}>
                <label htmlFor="ast-query-input" className="sr-only">
                  Ask a grounded research question
                </label>
                <input
                  id="ast-query-input"
                  ref={inputRef}
                  type="text"
                  className="ast-input"
                  placeholder="Ask why a trade was rejected or preview an experiment..."
                  value={queryText}
                  onChange={(e) => setQueryText(e.target.value)}
                  disabled={loading}
                />
                <button
                  type="submit"
                  className="ast-submit"
                  disabled={loading || !queryText.trim()}
                >
                  {loading ? "Checking…" : "Ask"}
                </button>
              </form>

              {error && (
                <div className="ast-alert" role="alert">
                  {error}
                </div>
              )}

              <div className="ast-results" aria-live="polite">
                {responses.length === 0 ? (
                  <div className="ast-empty">
                    <p>
                      Ask why a recorded decision happened, summarize return and
                      drawdown, or preview an approved development experiment.
                    </p>
                    <p className="ast-empty-note">
                      Arbitrary SQL, code execution, live trading, policy
                      overrides, and sealed partitions are rejected
                      automatically.
                    </p>
                  </div>
                ) : (
                  responses.map((res) => (
                    <article
                      key={res.response_id + res.created_at_utc}
                      className="ast-card"
                    >
                      <div className="ast-card-head">
                        <span className={`ast-badge ${statusTone(res.status)}`}>
                          {res.is_hypothetical ? "HYPOTHETICAL · " : ""}
                          {res.status}
                        </span>
                        <span className="ast-narration-tag">
                          {res.narration.mode}
                        </span>
                      </div>

                      <h3 className="ast-card-title">{res.title}</h3>
                      <p className="ast-card-query">“{res.query}”</p>
                      <p className="ast-card-answer">{res.narration.text}</p>

                      {res.narration.fallback_reason && (
                        <div className="ast-alert ast-alert-warn" role="status">
                          <strong>Fallback active:</strong>{" "}
                          {res.narration.fallback_reason}
                        </div>
                      )}

                      {res.rejection_reason && (
                        <div className="ast-alert" role="alert">
                          <strong>Rejected:</strong> {res.rejection_reason}
                        </div>
                      )}

                      {res.experiment && (
                        <div className="ast-exp-box">
                          <div className="ast-exp-title">
                            <span>{res.experiment.label}</span>
                            <span className="ast-badge ast-badge-hyp">
                              HYPOTHETICAL
                            </span>
                          </div>
                          <p className="ast-exp-summary">
                            {res.experiment.summary}
                          </p>
                          <p className="ast-exp-warn">
                            {res.experiment.warning}
                          </p>
                          {!res.experiment.executed && (
                            <button
                              type="button"
                              className="ast-run-exp-btn"
                              onClick={() =>
                                void submitQuery(res.query, {
                                  executeExperiment: true,
                                  scenarioId:
                                    res.experiment?.scenario_id ?? null,
                                })
                              }
                              disabled={loading}
                            >
                              Run hypothetical experiment
                            </button>
                          )}
                        </div>
                      )}

                      {res.facts.length > 0 && (
                        <table className="ast-facts-table">
                          <thead>
                            <tr>
                              <th>Metric</th>
                              <th>Value</th>
                              <th>Evidence</th>
                            </tr>
                          </thead>
                          <tbody>
                            {res.facts.map((f) => (
                              <tr key={f.fact_id}>
                                <td>{f.label}</td>
                                <td className="num">{f.value_display}</td>
                                <td className="ast-mono">{f.evidence_id}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      )}

                      {res.citations.length > 0 && (
                        <div className="ast-citations">
                          {res.citations.map((c) => (
                            <button
                              key={c.evidence_id}
                              type="button"
                              className="ast-cite-chip"
                              title={c.summary}
                              onClick={() =>
                                handleNavigate(c.target_tab, c.target_symbol)
                              }
                            >
                              [{c.evidence_id}] {c.label}
                            </button>
                          ))}
                        </div>
                      )}

                      {res.chart_links.length > 0 && (
                        <div className="ast-links">
                          {res.chart_links.map((lnk) => (
                            <button
                              key={lnk.link_id}
                              type="button"
                              className="ast-link-btn"
                              onClick={() =>
                                handleNavigate(
                                  lnk.target_tab,
                                  lnk.target_symbol,
                                )
                              }
                            >
                              {lnk.label} <GoArrow className="go-arrow" size={15} />
                            </button>
                          ))}
                        </div>
                      )}

                      <p className="ast-invariance">
                        Policy unchanged · Ledger untouched · Secrets exposed:
                        false
                      </p>
                    </article>
                  ))
                )}
              </div>
            </>
          )}
        </aside>
      )}
    </>
  );
}
