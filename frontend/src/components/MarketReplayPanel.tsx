import { First, Last, Play, Pause, Restart, ChevronLeft, ChevronRight } from "./Icons";
import { OptionBar } from "./OptionBar";
import {Compare} from "./Insights";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ApiError, fetchMarketReplayFixture } from "../api";
import type {
  MarketReplayEventKind,
  MarketReplayFrame,
  MarketReplayReport,
  ReplayStockTile,
} from "../types";
import { StatePanel } from "./StatePanel";

interface MarketReplayPanelProps {
  initialSymbol?: string;
}

const SPEED_OPTIONS = [
  { label: "0.5×", value: 0.5, ms: 1800 },
  { label: "1×", value: 1, ms: 1000 },
  { label: "2×", value: 2, ms: 500 },
  { label: "4×", value: 4, ms: 250 },
] as const;

function formatInr(value: number | null): string {
  if (value === null || !Number.isFinite(value)) return "Unavailable";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(value);
}

function tileToneColors(tile: ReplayStockTile): { bg: string; border: string; label: string } {
  if (tile.data_status === "MISSING_BAR" || tile.composite_score === null) {
    return { bg: "#f1eee9", border: "#c7c0b4", label: "Unavailable" };
  }
  if (tile.composite_score >= 0.6) {
    return { bg: "#edf5f0", border: "#4f7c66", label: "BUY eligible" };
  }
  if (tile.composite_score >= 0.0) {
    return { bg: "#f9f6ef", border: "#b08b3e", label: "Neutral" };
  }
  return { bg: "#f9efee", border: "#b86357", label: "Weak / Exit" };
}

function eventPillStyle(kind: MarketReplayEventKind): { bg: string; color: string; text: string } {
  switch (kind) {
    case "BUY_FILL":
      return { bg: "#e6f2eb", color: "#2d5a42", text: "BUY FILL" };
    case "PARTIAL_FILL":
      return { bg: "#f7f0df", color: "#7a5b1e", text: "PARTIAL" };
    case "SELL_FILL":
      return { bg: "#eaf0f6", color: "#34495e", text: "SELL FILL" };
    case "RISK_VETO":
      return { bg: "#f8e6e4", color: "#8c372e", text: "VETO" };
    case "STOP_LOSS":
      return { bg: "#f8e6e4", color: "#8c372e", text: "STOP" };
    case "DATA_GAP":
      return { bg: "#ece8e1", color: "#5c554a", text: "DATA GAP" };
  }
}

export function MarketReplayPanel({ initialSymbol }: MarketReplayPanelProps) {
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [report, setReport] = useState<MarketReplayReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [frameIndex, setFrameIndex] = useState(0);
  const [selectedSymbol, setSelectedSymbol] = useState(initialSymbol ?? "INFY");
  const [isPlaying, setIsPlaying] = useState(false);
  const [speedValue, setSpeedValue] = useState<number>(1);
  const [reducedMotion, setReducedMotion] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReducedMotion(mq.matches);
    const onChange = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
    mq.addEventListener?.("change", onChange);
    return () => mq.removeEventListener?.("change", onChange);
  }, []);

  useEffect(() => {
    if (initialSymbol) {
      setSelectedSymbol(initialSymbol);
    }
  }, [initialSymbol]);

  const loadReport = useCallback((nextMode: "success" | "failure") => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    setIsPlaying(false);

    fetchMarketReplayFixture(nextMode, controller.signal)
      .then((res) => {
        setReport(res);
        setFrameIndex(0);
        setSelectedSymbol((prev) =>
          res.symbols.includes(prev) ? prev : (res.symbols[0] ?? "INFY")
        );
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setReport(null);
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load market replay fixture."
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, []);

  useEffect(() => {
    return loadReport(mode);
  }, [mode, loadReport]);

  const totalFrames = report?.frames.length ?? 0;
  const maxIndex = Math.max(0, totalFrames - 1);
  const safeIndex = Math.min(Math.max(0, frameIndex), maxIndex);
  const speedMs = useMemo(
    () => SPEED_OPTIONS.find((s) => s.value === speedValue)?.ms ?? 1000,
    [speedValue]
  );

  useEffect(() => {
    if (!isPlaying || totalFrames <= 1) return;
    if (safeIndex >= maxIndex) {
      setIsPlaying(false);
      return;
    }
    const timer = window.setInterval(() => {
      setFrameIndex((prev) => {
        if (prev >= maxIndex) {
          setIsPlaying(false);
          return maxIndex;
        }
        return prev + 1;
      });
    }, speedMs);
    return () => window.clearInterval(timer);
  }, [isPlaying, totalFrames, maxIndex, safeIndex, speedMs]);

  const togglePlay = useCallback(() => {
    if (totalFrames <= 1) return;
    if (!isPlaying && safeIndex >= maxIndex) {
      setFrameIndex(0);
      setIsPlaying(true);
      return;
    }
    setIsPlaying((p) => !p);
  }, [isPlaying, totalFrames, safeIndex, maxIndex]);

  const stepTo = useCallback(
    (next: number) => {
      const clamped = Math.min(Math.max(0, next), maxIndex);
      setFrameIndex(clamped);
      if (clamped >= maxIndex) {
        setIsPlaying(false);
      }
    },
    [maxIndex]
  );

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLDivElement>) => {
      const target = e.target as HTMLElement | null;
      if (target && ["INPUT", "SELECT", "TEXTAREA"].includes(target.tagName)) {
        if (e.key === "Escape") {
          setIsPlaying(false);
        }
        return;
      }
      if (e.key === " ") {
        e.preventDefault();
        togglePlay();
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        stepTo(safeIndex + 1);
      } else if (e.key === "ArrowLeft") {
        e.preventDefault();
        stepTo(safeIndex - 1);
      } else if (e.key === "Home") {
        e.preventDefault();
        stepTo(0);
      } else if (e.key === "End") {
        e.preventDefault();
        stepTo(maxIndex);
      } else if (e.key === "Escape") {
        setIsPlaying(false);
      }
    },
    [togglePlay, stepTo, safeIndex, maxIndex]
  );

  const currentFrame: MarketReplayFrame | null = report ? report.frames[safeIndex] ?? null : null;
  const selectedDecision = useMemo(() => {
    if (!currentFrame) return null;
    return (
      currentFrame.decisions.find((d) => d.symbol === selectedSymbol) ??
      currentFrame.decisions[0] ??
      null
    );
  }, [currentFrame, selectedSymbol]);

  const factorSum = useMemo(() => {
    if (!selectedDecision) return null;
    if (selectedDecision.factors.some((f) => !f.available || f.weighted_contribution === null)) {
      return null;
    }
    return selectedDecision.factors.reduce(
      (acc, f) => acc + (f.weighted_contribution ?? 0),
      0
    );
  }, [selectedDecision]);

  if (loading && !report) {
    return (
      <StatePanel
        kind="loading"
        title="Loading Market Replay"
        message="Preparing causal as-of frames, synchronized holdings, and linked decision receipts."
      />
    );
  }

  if (error || !report || !currentFrame) {
    return (
      <StatePanel
        kind="error"
        title="Market Replay unavailable"
        message={error ?? "No replay frames available."}
        actionLabel="Retry"
        onAction={() => loadReport(mode)}
      />
    );
  }

  const atEnd = safeIndex >= maxIndex;

  return (
    <div
      id="receipt-panel"
      ref={containerRef}
      role="tabpanel"
      aria-labelledby="tab-replay"
      tabIndex={0}
      onKeyDown={handleKeyDown}
      className="grid-stack" aria-busy={loading} inert={loading}
      style={{ outline: "none" }}
      data-reduced-motion={reducedMotion ? "true" : "false"}
    >
      {/* Top Toolbar */}
      <section className="card">
        <div
          className="section-head"
          style={{ gap: "0.75rem", flexWrap: "wrap", alignItems: "center" }}
        >
          <div>
            <h2>Market Replay</h2>
            <p className="muted" style={{ margin: "0.2rem 0 0", fontSize: "0.85rem" }}>
              {loading ? "Loading Market Replay…" : report.title + " · As-of clock prevents any later fill from appearing."}
            </p>
          </div>
          <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
            <span className="pill warn">SYNTHETIC</span>
            <span className={`pill ${report.causality_verified ? "ok" : "bad"}`}>
              {report.causality_verified ? "As-of locked" : "Causality check failed"}
            </span>
            {reducedMotion ? (
              <span className="pill neutral">Reduced motion</span>
            ) : null}
            <OptionBar aria-label="Replay fixture mode">
              <button
                type="button"
                aria-pressed={mode === "success"}
                onClick={() => setMode("success")}
              >
                Standard example
              </button>
              <button
                type="button"
                aria-pressed={mode === "failure"}
                onClick={() => setMode("failure")}
              >
                Missing data example
              </button>
            </OptionBar>
          </div>
        </div>

        {!report.data_available || currentFrame.frame_warning ? (
          <div
            role="alert"
            style={{
              marginTop: "0.75rem",
              padding: "0.75rem 1rem",
              borderRadius: "10px",
              background: "#f8e6e4",
              border: "1px solid #d4a19b",
              color: "#6d2922",
              fontSize: "0.9rem",
            }}
          >
            <strong>Degraded replay frame:</strong>{" "}
            {currentFrame.frame_warning ?? report.warnings[0] ?? "Market data unavailable."}
          </div>
        ) : null}

        {/* Playback Controls */}
        <div
          style={{
            marginTop: "1rem",
            padding: "0.75rem 1rem",
            borderRadius: "12px",
            background: "#faf8f4",
            border: "1px solid #e6dfd4",
            display: "flex",
            flexDirection: "column",
            gap: "0.75rem",
          }}
        >
          <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
            <button
              type="button"
              className="nav-tab"
              aria-label="First frame"
              onClick={() => stepTo(0)}
              disabled={safeIndex === 0}
            >
              <First size={15} /> First
            </button>
            <button
              type="button"
              className="nav-tab"
              aria-label="Step back"
              onClick={() => stepTo(safeIndex - 1)}
              disabled={safeIndex === 0}
            >
              <ChevronLeft size={15} /> Step
            </button>
            <button
              type="button"
              className="nav-tab is-active"
              aria-label={isPlaying ? "Pause replay" : "Play replay"}
              aria-pressed={isPlaying}
              onClick={togglePlay}
            >
              {isPlaying ? <Pause size={14} /> : atEnd ? <Restart size={14} /> : <Play size={14} />}
              {isPlaying ? "Pause" : atEnd ? "Replay" : "Play"}
            </button>
            <button
              type="button"
              className="nav-tab"
              aria-label="Step forward"
              onClick={() => stepTo(safeIndex + 1)}
              disabled={atEnd}
            >
              Step <ChevronRight size={15} />
            </button>
            <button
              type="button"
              className="nav-tab"
              aria-label="Final frame"
              onClick={() => stepTo(maxIndex)}
              disabled={atEnd}
            >
              Last <Last size={15} />
            </button>

            <label
              htmlFor="replay-speed"
              className="eyebrow"
              style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: "0.4rem" }}
            >
              Speed
              <select
                id="replay-speed"
                aria-label="Playback speed"
                className="run-select"
                value={speedValue}
                onChange={(e) => setSpeedValue(Number(e.target.value))}
              >
                {SPEED_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div style={{ display: "flex", gap: "0.75rem", alignItems: "center", flexWrap: "wrap" }}>
            <label htmlFor="replay-seek" className="eyebrow" style={{ minWidth: "130px" }}>
              Frame {safeIndex + 1}/{totalFrames} · {currentFrame.session_date}
            </label>
            <input
              id="replay-seek"
              type="range"
              min={0}
              max={maxIndex}
              step={1}
              value={safeIndex}
              aria-label="Seek replay session"
              aria-valuetext={`Frame ${safeIndex + 1} of ${totalFrames}, ${currentFrame.session_date}`}
              onChange={(e) => stepTo(Number(e.target.value))}
              style={{ flex: 1, minWidth: "180px", accentColor: "#b08b3e" }}
            />
            <span className="muted" style={{ fontSize: "0.78rem" }}>
              Keys: Space play/pause · ←/→ step · Home/End jump
            </span>
          </div>
          {atEnd ? (
            <div role="status" className="muted" style={{ fontSize: "0.82rem" }}>
              End of history reached ({currentFrame.session_date}).
            </div>
          ) : null}
        </div>

        {/* Synchronized Portfolio Summary Strip */}
        <div
          style={{
            marginTop: "1rem",
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
            gap: "0.75rem",
          }}
        >
          <div className="kpi">
            <span className="eyebrow">As-of Date</span>
            <strong className="num">{currentFrame.session_date}</strong>
          </div>
          <div className="kpi">
            <span className="eyebrow">Equity</span>
            <strong className="num">{formatInr(currentFrame.equity_inr)}</strong>
          </div>
          <div className="kpi">
            <span className="eyebrow">Cash</span>
            <strong className="num">{formatInr(currentFrame.cash_inr)}</strong>
          </div>
          <div className="kpi">
            <span className="eyebrow">Holdings Value</span>
            <strong className="num">{formatInr(currentFrame.holdings_value_inr)}</strong>
          </div>
          <div className="kpi">
            <span className="eyebrow">Drawdown</span>
            <strong className="num">
              {currentFrame.drawdown_pct !== null ? `${currentFrame.drawdown_pct.toFixed(2)}%` : "Unavailable"}
            </strong>
          </div>
          <div className="kpi">
            <span className="eyebrow">Visible Fills</span>
            <strong className="num">{currentFrame.visible_fills.length}</strong>
          </div>
        </div>
      </section>

      {/* Stock Tiles & Score Legend */}
      <section className="card">
        <div className="section-head" style={{ flexWrap: "wrap", gap: "0.5rem" }}>
          <h3>Stock Tiles</h3>
          <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", fontSize: "0.8rem" }}>
            {report.score_legend.map((item) => (
              <span key={item.key} style={{ display: "inline-flex", alignItems: "center", gap: "0.35rem" }}>
                <span
                  aria-hidden="true"
                  style={{
                    width: "10px",
                    height: "10px",
                    borderRadius: "3px",
                    border: "1px solid rgba(0,0,0,0.18)",
                    background:
                      item.tone === "strong_buy"
                        ? "#4f7c66"
                        : item.tone === "neutral"
                        ? "#b08b3e"
                        : item.tone === "weak"
                        ? "#b86357"
                        : "#c7c0b4",
                  }}
                />
                <span className="muted">{item.label}</span>
              </span>
            ))}
          </div>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(175px, 1fr))",
            gap: "0.75rem",
            marginTop: "0.75rem",
          }}
        >
          {currentFrame.tiles.map((tile) => {
            const tone = tileToneColors(tile);
            const selected = tile.symbol === selectedSymbol;
            const evStyle = tile.event_kind ? eventPillStyle(tile.event_kind) : null;
            return (
              <button
                key={tile.symbol}
                type="button"
                aria-pressed={selected}
                onClick={() => setSelectedSymbol(tile.symbol)}
                style={{
                  textAlign: "left",
                  padding: "0.85rem",
                  borderRadius: "12px",
                  background: tone.bg,
                  border: selected ? "2px solid #2b2620" : `1px solid ${tone.border}`,
                  cursor: "pointer",
                  transition: reducedMotion ? "none" : "transform 120ms ease, border-color 120ms ease",
                  display: "flex",
                  flexDirection: "column",
                  gap: "0.35rem",
                  color: "#2b2620",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.4rem" }}>
                  <strong>{tile.symbol}</strong>
                  {evStyle ? (
                    <span
                      style={{
                        fontSize: "0.68rem",
                        fontWeight: 600,
                        padding: "0.15rem 0.4rem",
                        borderRadius: "999px",
                        background: evStyle.bg,
                        color: evStyle.color,
                      }}
                    >
                      {evStyle.text}
                    </span>
                  ) : null}
                </div>
                <span className="muted" style={{ fontSize: "0.76rem" }}>
                  {tile.sector} · {tone.label}
                </span>
                <div className="num" style={{ fontSize: "1.05rem", fontWeight: 600 }}>
                  {tile.close_inr !== null ? formatInr(tile.close_inr) : "Missing bar"}
                </div>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    fontSize: "0.8rem",
                  }}
                  className="num"
                >
                  <span>
                    Score: {tile.composite_score !== null ? tile.composite_score.toFixed(2) : "N/A"}
                  </span>
                  <span>
                    {tile.positive_votes}/{tile.total_votes}
                  </span>
                </div>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    fontSize: "0.76rem",
                  }}
                  className="muted"
                >
                  <span>{tile.final_action}</span>
                  <span>Held: {tile.position_qty}</span>
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {/* Synchronized Decision Inspector */}
      {selectedDecision ? (
        <section className="card" aria-label={`Decision inspector for ${selectedDecision.symbol}`}>
          <div className="section-head" style={{ flexWrap: "wrap", gap: "0.5rem" }}>
            <div>
              <h3>
                Decision Inspector · {selectedDecision.symbol} ({selectedDecision.session_date})
              </h3>
              <p className="muted" style={{ margin: "0.2rem 0 0", fontSize: "0.85rem" }}>
                Receipt <code>{selectedDecision.decision_id}</code> · {selectedDecision.primary_reason}
              </p>
            </div>
            <span
              className={`pill ${
                selectedDecision.template_reconciled ? "ok" : "bad"
              }`}
            >
              {selectedDecision.template_reconciled ? "Claims reconciled" : "Mismatch"}
            </span>
          </div>

          <div
            style={{
              marginTop: "0.75rem",
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))",
              gap: "0.6rem",
            }}
          >
            <div className="kpi">
              <span className="eyebrow">Raw Signal</span>
              <strong>{selectedDecision.raw_signal}</strong>
            </div>
            <div className="kpi">
              <span className="eyebrow">Final Action</span>
              <strong>{selectedDecision.final_action}</strong>
            </div>
            <div className="kpi">
              <span className="eyebrow">Allocation</span>
              <strong>{selectedDecision.allocation_status}</strong>
            </div>
            <div className="kpi">
              <span className="eyebrow">Requested / Fill</span>
              <strong className="num">
                {selectedDecision.requested_qty} / {selectedDecision.fill_qty}
              </strong>
            </div>
            <div className="kpi">
              <span className="eyebrow">Linked Fill</span>
              <strong className="num">
                {selectedDecision.fill_id ?? "None"}
              </strong>
            </div>
          </div>

          {/* 5-factor breakdown */}
          <h4 style={{ margin: "1rem 0 0.4rem" }}>Five-factor contributions</h4><Compare title="Replay signal" labels={selectedDecision.factors.map(f=>f.label)} metrics={[{label:"Weighted",unit:"score",values:selectedDecision.factors.map(f=>f.weighted_contribution)},{label:"Normalized",unit:"score",values:selectedDecision.factors.map(f=>f.normalized_score)}]}/>
          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Factor</th>
                  <th>Raw</th>
                  <th>Normalized</th>
                  <th>Weight</th>
                  <th>Contribution</th>
                  <th>Evidence</th>
                </tr>
              </thead>
              <tbody>
                {selectedDecision.factors.map((f) => (
                  <tr key={f.factor_id}>
                    <td>
                      <strong>{f.factor_id}</strong> {f.label}
                    </td>
                    <td className="num">{f.raw_value}</td>
                    <td className="num">
                      {f.normalized_score !== null ? f.normalized_score.toFixed(2) : "N/A"}
                    </td>
                    <td className="num">{f.weight.toFixed(2)}</td>
                    <td className="num">
                      {f.weighted_contribution !== null
                        ? f.weighted_contribution.toFixed(4)
                        : "N/A"}
                    </td>
                    <td className="muted">{f.note}</td>
                  </tr>
                ))}
                <tr>
                  <td colSpan={4}>
                    <strong>Composite Score Sum</strong>
                  </td>
                  <td className="num">
                    <strong>{factorSum !== null ? factorSum.toFixed(4) : "UNAVAILABLE"}</strong>
                  </td>
                  <td className="muted">Threshold ≥ +{selectedDecision.buy_threshold.toFixed(2)}</td>
                </tr>
              </tbody>
            </table>
          </div>

          {/* Risk & allocation gates */}
          {selectedDecision.risk_checks.length > 0 ? (
            <>
              <h4 style={{ margin: "1rem 0 0.4rem" }}>Risk & allocation checks</h4>
              <div style={{ overflowX: "auto" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Rule</th>
                      <th>Observed</th>
                      <th>Limit</th>
                      <th>Result</th>
                      <th>Detail</th>
                    </tr>
                  </thead>
                  <tbody>
                    {selectedDecision.risk_checks.map((rc) => (
                      <tr key={rc.rule_id}>
                        <td>
                          <strong>{rc.rule_id}</strong> {rc.label}
                        </td>
                        <td className="num">{rc.observed}</td>
                        <td className="num">{rc.limit}</td>
                        <td>
                          <span className={`pill ${rc.passed ? "ok" : "bad"}`}>
                            {rc.passed ? "PASS" : rc.binding ? "BINDING BLOCK" : "FAIL"}
                          </span>
                        </td>
                        <td className="muted">{rc.detail}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}

          {/* Template claim reconciliation */}
          <h4 style={{ margin: "1rem 0 0.4rem" }}>Template claim reconciliation</h4>
          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Claim</th>
                  <th>Reason ID</th>
                  <th>Linked Fill ID</th>
                  <th>Verified</th>
                </tr>
              </thead>
              <tbody>
                {selectedDecision.claims.map((clm) => (
                  <tr key={clm.claim_id}>
                    <td>{clm.template_text}</td>
                    <td>
                      <code>{clm.reason_id}</code>
                    </td>
                    <td className="num">{clm.linked_fill_id ?? "No fill"}</td>
                    <td>
                      <span className={`pill ${clm.matches_evidence ? "ok" : "bad"}`}>
                        {clm.matches_evidence ? "MATCH" : "MISMATCH"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      {/* Synchronized Holdings, Events & Fills */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
          gap: "1rem",
        }}
      >
        <section className="card">
          <h3>Holdings (as of {currentFrame.session_date})</h3>
          {currentFrame.holdings.length === 0 ? (
            <p className="muted">No open positions on {currentFrame.session_date}.</p>
          ) : (
            <div style={{ overflowX: "auto" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Symbol</th>
                    <th>Qty</th>
                    <th>Close</th>
                    <th>Value</th>
                    <th>Weight</th>
                  </tr>
                </thead>
                <tbody>
                  {currentFrame.holdings.map((h) => (
                    <tr key={h.symbol}>
                      <td>
                        <strong>{h.symbol}</strong>
                      </td>
                      <td className="num">{h.quantity}</td>
                      <td className="num">{formatInr(h.close_inr)}</td>
                      <td className="num">{formatInr(h.market_value_inr)}</td>
                      <td className="num">
                        {h.weight_pct !== null ? `${h.weight_pct.toFixed(1)}%` : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="card">
          <h3>Event Annotations (≤ {currentFrame.session_date})</h3>
          {currentFrame.visible_events.length === 0 ? (
            <p className="muted">No trade or risk events yet on {currentFrame.session_date}.</p>
          ) : (
            <ul style={{ listStyle: "none", padding: 0, margin: "0.5rem 0 0", display: "flex", flexDirection: "column", gap: "0.5rem" }}>
              {currentFrame.visible_events.map((ev) => {
                const st = eventPillStyle(ev.kind);
                return (
                  <li
                    key={ev.event_id}
                    style={{
                      padding: "0.6rem 0.75rem",
                      borderRadius: "10px",
                      background: "#faf8f4",
                      border: "1px solid #e6dfd4",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem", alignItems: "center" }}>
                      <strong>{ev.label}</strong>
                      <span style={{ fontSize: "0.68rem", fontWeight: 600, padding: "0.15rem 0.4rem", borderRadius: "999px", background: st.bg, color: st.color }}>
                        {st.text}
                      </span>
                    </div>
                    <p className="muted" style={{ margin: "0.25rem 0 0", fontSize: "0.8rem" }}>
                      {ev.session_date} · {ev.detail}
                    </p>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      </div>

      <section className="card">
        <h3>Visible Fills Ledger (strictly ≤ {currentFrame.session_date})</h3>
        {currentFrame.visible_fills.length === 0 ? (
          <p className="muted">No executed fills as of {currentFrame.session_date}.</p>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Fill ID</th>
                  <th>Date</th>
                  <th>Symbol</th>
                  <th>Side</th>
                  <th>Qty</th>
                  <th>Price</th>
                  <th>Cost</th>
                  <th>Cash Flow</th>
                  <th>Reason ID</th>
                </tr>
              </thead>
              <tbody>
                {currentFrame.visible_fills.map((f) => (
                  <tr key={f.fill_id}>
                    <td className="num">{f.fill_id}</td>
                    <td className="num">{f.execution_date}</td>
                    <td>
                      <strong>{f.symbol}</strong>
                    </td>
                    <td>{f.side}</td>
                    <td className="num">{f.quantity}</td>
                    <td className="num">{formatInr(f.price_inr)}</td>
                    <td className="num">{formatInr(f.cost_inr)}</td>
                    <td className="num">{formatInr(f.net_cash_flow_inr)}</td>
                    <td>
                      <code>{f.reason_id}</code>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
