import {Stages} from "./Insights";
import { useEffect, useState, type FormEvent } from "react";
import {
  ApiError,
  checkPermittedRange,
  fetchDataCoverage,
  fetchDataExposure,
} from "../api";
import type {
  CoverageReport,
  DataExposureResponse,
  PermittedRangeResponse,
} from "../types";
import { StatePanel } from "./StatePanel";

export function SourcesPanel() {
  const [exposure, setExposure] = useState<DataExposureResponse | null>(null);
  const [coverage, setCoverage] = useState<CoverageReport[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [symbol, setSymbol] = useState("INFY");
  const [startDate, setStartDate] = useState("2022-01-01");
  const [endDate, setEndDate] = useState("2022-12-30");
  const [rangeResult, setRangeResult] = useState<PermittedRangeResponse | null>(
    null
  );
  const [rangeError, setRangeError] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    Promise.all([
      fetchDataExposure(controller.signal),
      fetchDataCoverage(controller.signal),
    ])
      .then(([exp, cov]) => {
        setExposure(exp);
        setCoverage(cov);
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load source coverage metadata."
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, []);

  async function handleRangeCheck(e: FormEvent) {
    e.preventDefault();
    setChecking(true);
    setRangeResult(null);
    setRangeError(null);
    try {
      const res = await checkPermittedRange(symbol, startDate, endDate);
      setRangeResult(res);
    } catch (err) {
      setRangeError(
        err instanceof ApiError
          ? err.message
          : "Range check failed safely."
      );
    } finally {
      setChecking(false);
    }
  }

  if (loading) {
    return (
      <StatePanel
        kind="loading"
        title="Loading source coverage"
        message="Checking partition boundaries, exposure audit and offline NSE cache reports."
      />
    );
  }

  if (error || !exposure) {
    return (
      <StatePanel
        kind="error"
        title="Sources unavailable"
        message={error ?? "Exposure inventory could not be loaded."}
      />
    );
  }

  return (
    <div id="receipt-panel" role="tabpanel" aria-labelledby="tab-sources" className="receipt-grid">
      <section className="panel decision-card" aria-labelledby="partitions-heading">
        <div className="section-head">
          <div>
            <p className="eyebrow">Date Partition Policy · SPEC §S2</p>
            <h2 id="partitions-heading">Authorized &amp; Sealed Windows</h2>
          </div>
          <span className="meta-pill">Development max: 2022-12-31</span>
        </div>{exposure.partitions.length>0&&<Stages steps={exposure.partitions.map(p=>[p.name,p.start_date+" → "+p.end_date+" · "+p.permitted_actions,p.permitted_for_dev_read])}/>}

        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Window</th>
                <th scope="col">Dates</th>
                <th scope="col">Access</th>
                <th scope="col">Permitted Actions</th>
              </tr>
            </thead>
            <tbody>
              {exposure.partitions.map((p) => (
                <tr key={p.partition}>
                  <td className="factor-name">{p.name}</td>
                  <td className="tabular">
                    {p.start_date} → {p.end_date}
                  </td>
                  <td>
                    <span
                      className={`vote-chip ${p.permitted_for_dev_read ? "tone-sage" : "tone-coral"}`}
                    >
                      {p.permitted_for_dev_read ? "PERMITTED" : "SEALED"}
                    </span>
                  </td>
                  <td className="evidence-cell">{p.permitted_actions}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel factors-card" aria-labelledby="coverage-heading">
        <div className="section-head">
          <div>
            <p className="eyebrow">Offline Cached Sample</p>
            <h2 id="coverage-heading">Coverage &amp; Data Quality</h2>
          </div>
          <span className="meta-pill">No raw redistribution</span>
        </div>

        {coverage.length === 0 ? (
          <p className="gate-note">
            No offline snapshots cached yet. Run{" "}
            <code className="mono">python -m stratium data snapshot</code>.
          </p>
        ) : (
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Symbol</th>
                  <th scope="col">Range</th>
                  <th scope="col">Warm-up / Dev</th>
                  <th scope="col">Dups / Imp / Miss</th>
                  <th scope="col">Checksum</th>
                </tr>
              </thead>
              <tbody>
                {coverage.map((c) => (
                  <tr key={c.symbol}>
                    <td className="factor-name">
                      {c.symbol}{" "}
                      <span className="meta-label">({c.vendor_symbol})</span>
                    </td>
                    <td className="tabular">
                      {c.first_date} → {c.last_date}
                    </td>
                    <td className="tabular">
                      {c.warmup_bars} / {c.development_bars}
                    </td>
                    <td className="tabular">
                      {c.duplicate_count} / {c.impossible_count} /{" "}
                      {c.missing_vs_benchmark_count}
                    </td>
                    <td className="mono">{c.checksum.slice(0, 12)}…</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="panel ledger-card" aria-labelledby="range-check-heading">
        <div className="section-head">
          <div>
            <p className="eyebrow">Boundary Guard Check</p>
            <h2 id="range-check-heading">Test Permitted Date Range</h2>
          </div>
        </div>

        <form className="range-form" onSubmit={handleRangeCheck}>
          <label>
            <span className="meta-label">Symbol</span>
            <select
              className="range-input"
              value={symbol}
              onChange={(e) => setSymbol(e.target.value)}
            >
              <option value="INFY">INFY</option>
              <option value="NIFTY50">NIFTY50</option>
            </select>
          </label>
          <label>
            <span className="meta-label">Start</span>
            <input
              type="date"
              className="range-input tabular"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              required
            />
          </label>
          <label>
            <span className="meta-label">End</span>
            <input
              type="date"
              className="range-input tabular"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              required
            />
          </label>
          <button type="submit" className="btn-primary" disabled={checking}>
            {checking ? "Checking..." : "Check range"}
          </button>
        </form>

        {rangeResult ? (
          <p className="range-status is-ok" role="status">
            Authorized: {rangeResult.count} bars available for{" "}
            {rangeResult.symbol} ({rangeResult.first_date} →{" "}
            {rangeResult.last_date}).
          </p>
        ) : null}
        {rangeError ? (
          <p className="range-status is-err" role="alert">
            Blocked: {rangeError}
          </p>
        ) : null}
      </section>

      <section className="panel factors-card" aria-labelledby="exposure-heading">
        <div className="section-head">
          <div>
            <p className="eyebrow">Prior Exposure Inventory · SPEC §S2</p>
            <h2 id="exposure-heading">Audit Disclosures</h2>
          </div>
        </div>

        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Source</th>
                <th scope="col">Range</th>
                <th scope="col">Type</th>
                <th scope="col">Impact</th>
              </tr>
            </thead>
            <tbody>
              {exposure.exposure_inventory.map((e) => (
                <tr key={e.record_id}>
                  <td className="mono">{e.source}</td>
                  <td className="tabular">{e.date_range}</td>
                  <td>
                    <span className="vote-chip tone-lavender">
                      {e.exposure_type}
                    </span>
                  </td>
                  <td className="evidence-cell">{e.impact}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
