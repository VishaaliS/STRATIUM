import { useCallback, useEffect, useMemo, useState } from "react";
import { ApiError, fetchPortfolioFixture, fetchPortfolioScan } from "../api";
import type { PortfolioFixtureResponse, SessionScanResult } from "../types";
import { StatePanel } from "./StatePanel";

type SortKey = "rank" | "votes" | "score" | "decision" | "symbol";

function formatInr(value: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(value);
}

export interface ScannerPanelProps {
  onInspectInReplay?: (symbol: string) => void;
}

export function ScannerPanel({ onInspectInReplay }: ScannerPanelProps = {}) {
  const [asOfDate, setAsOfDate] = useState("2022-12-30");
  const [sortBy, setSortBy] = useState<SortKey>("rank");
  const [scan, setScan] = useState<SessionScanResult | null>(null);
  const [fixture, setFixture] = useState<PortfolioFixtureResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback((targetDate: string) => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    Promise.all([
      fetchPortfolioScan(targetDate, controller.signal),
      fetchPortfolioFixture(controller.signal),
    ])
      .then(([scanRes, fxRes]) => {
        setScan(scanRes);
        setFixture(fxRes);
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setScan(null);
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load historical portfolio scan."
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, []);

  useEffect(() => {
    return loadData(asOfDate);
  }, [asOfDate, loadData]);

  const sortedCandidates = useMemo(() => {
    if (!scan) return [];
    const copy = [...scan.candidates];
    copy.sort((a, b) => {
      if (sortBy === "votes") {
        return b.positive_votes - a.positive_votes || a.rank - b.rank;
      }
      if (sortBy === "score") {
        const sa = a.composite_score ?? -1e9;
        const sb = b.composite_score ?? -1e9;
        return sb - sa || a.rank - b.rank;
      }
      if (sortBy === "decision") {
        return a.signal.localeCompare(b.signal) || a.rank - b.rank;
      }
      if (sortBy === "symbol") {
        return a.symbol.localeCompare(b.symbol);
      }
      return a.rank - b.rank;
    });
    return copy;
  }, [scan, sortBy]);

  if (loading) {
    return (
      <StatePanel
        kind="loading"
        title="Scanning NIFTY 50 fixed universe"
        message={`Evaluating as-of S3 five-factor votes for ${asOfDate} without future data.`}
      />
    );
  }

  return (
    <div id="receipt-panel" role="tabpanel" aria-labelledby="tab-scanner" className="grid-stack">
      <section className="card">
        <div className="section-head">
          <h2>Historical Market Scanner</h2>
          <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap", alignItems: "center" }}>
            <label htmlFor="scan-date" className="eyebrow">
              As-of date
            </label>
            <input
              id="scan-date"
              type="date"
              value={asOfDate}
              max="2022-12-31"
              min="2016-01-01"
              onChange={(e) => setAsOfDate(e.target.value)}
              className="run-select"
            />
            <label htmlFor="scan-sort" className="eyebrow">
              Sort by
            </label>
            <select
              id="scan-sort"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as SortKey)}
              className="run-select"
            >
              <option value="rank">Rank (default)</option>
              <option value="votes">Positive votes</option>
              <option value="score">Composite score</option>
              <option value="decision">Decision</option>
              <option value="symbol">Symbol (A–Z)</option>
            </select>
          </div>
        </div>

        {error ? (
          <StatePanel
            kind="error"
            title="Scan blocked or unavailable"
            message={error}
            actionLabel="Reset to 2022-12-30"
            onAction={() => setAsOfDate("2022-12-30")}
          />
        ) : scan ? (
          <>
            <p className="muted" style={{ marginBottom: "1rem" }}>
              <strong>Survivorship warning:</strong> {scan.survivorship_warning}
            </p>
            <div className="kpi-grid" style={{ marginBottom: "1rem" }}>
              <div className="kpi">
                <span className="eyebrow">Universe</span>
                <strong className="num">{scan.universe_id}</strong>
              </div>
              <div className="kpi">
                <span className="eyebrow">Total / Eligible</span>
                <strong className="num">
                  {scan.total_symbols} / {scan.eligible_count}
                </strong>
              </div>
              <div className="kpi">
                <span className="eyebrow">BUY Candidates</span>
                <strong className="num">{scan.buy_candidate_count}</strong>
              </div>
              <div className="kpi">
                <span className="eyebrow">Skipped / Missing</span>
                <strong className="num">{scan.skipped_count}</strong>
              </div>
            </div>

            <div style={{ overflowX: "auto" }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Rank</th>
                    <th>Symbol</th>
                    <th>Decision</th>
                    <th>Score</th>
                    <th>Votes</th>
                    <th>Close</th>
                    <th>Held</th>
                    <th>Status / Receipt</th>
                  </tr>
                </thead>
                <tbody>
                  {sortedCandidates.slice(0, 25).map((row) => (
                    <tr key={row.decision_id}>
                      <td className="num">#{row.rank}</td>
                      <td>
                        <strong>{row.symbol}</strong>
                      </td>
                      <td>
                        <span className={`pill ${row.signal === "BUY" ? "ok" : "warn"}`}>
                          {row.signal}
                        </span>
                      </td>
                      <td className="num">
                        {row.composite_score !== null
                          ? row.composite_score.toFixed(4)
                          : "N/A"}
                      </td>
                      <td className="num">
                        {row.positive_votes}/{row.total_votes}
                      </td>
                      <td className="num">
                        {row.close_inr !== null ? formatInr(row.close_inr) : "—"}
                      </td>
                      <td className="num">{row.existing_qty}</td>
                      <td className="muted">
                        {row.skipped_reason ? row.skipped_reason : row.decision_id}
                        {onInspectInReplay ? (
                          <button
                            type="button"
                            className="nav-tab"
                            style={{ marginLeft: "0.5rem", fontSize: "0.72rem", padding: "0.15rem 0.45rem" }}
                            onClick={() => onInspectInReplay(row.symbol)}
                          >
                            Replay
                          </button>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : null}
      </section>

      {fixture ? (
        <section className="card">
          <div className="section-head">
            <h2>{fixture.name}</h2>
            <span className="muted num">
              Shared cash {formatInr(fixture.starting_cash_inr)} → remaining{" "}
              {formatInr(fixture.remaining_cash_inr)}
            </span>
          </div>
          <div style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Rank</th>
                  <th>Symbol</th>
                  <th>Status</th>
                  <th>Target</th>
                  <th>Qty</th>
                  <th>Notional + Cost</th>
                  <th>Cash After</th>
                </tr>
              </thead>
              <tbody>
                {fixture.allocations.map((a) => (
                  <tr key={a.decision_id}>
                    <td className="num">#{a.rank}</td>
                    <td>
                      <strong>{a.symbol}</strong>
                    </td>
                    <td>{a.status}</td>
                    <td className="num">{formatInr(a.target_budget_inr)}</td>
                    <td className="num">{a.planned_qty}</td>
                    <td className="num">
                      {formatInr(a.estimated_notional_inr + a.estimated_cost_inr)}
                    </td>
                    <td className="num">{formatInr(a.remaining_cash_after_inr)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}
    </div>
  );
}
