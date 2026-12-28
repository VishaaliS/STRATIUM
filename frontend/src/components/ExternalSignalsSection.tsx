import { useEffect, useState } from "react";
import { fetchExternalSignalsFixture } from "../api";
import type {
  ExternalEligibilityStatus,
  ExternalSignalsReport,
  ExternalVariantStatus,
} from "../types";
import { StatePanel } from "./StatePanel";

const fmtPct = (v: number): string => `${(v * 100).toFixed(1)}%`;
const fmtSignedPct = (v: number): string => `${v >= 0 ? "+" : ""}${(v * 100).toFixed(2)}%`;

function variantPillClass(status: ExternalVariantStatus): string {
  if (status === "EVALUATED") return "ok";
  if (status === "REJECTED_SOURCE") return "bad";
  return "warn";
}

function auditPillClass(status: ExternalEligibilityStatus): string {
  if (status === "ELIGIBLE") return "ok";
  if (status === "REJECTED_RIGHTS" || status === "REJECTED_LATE_RELEASE") return "bad";
  return "warn";
}

export function ExternalSignalsSection() {
  const [mode, setMode] = useState<"success" | "failure">("success");
  const [report, setReport] = useState<ExternalSignalsReport | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    fetchExternalSignalsFixture(mode, controller.signal)
      .then((data) => {
        if (!data || !Array.isArray(data.variants)) {
          setReport(null);
        } else {
          setReport(data);
        }
        setLoading(false);
      })
      .catch((err: unknown) => {
        if ((err as { name?: string })?.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load external signals.");
        setLoading(false);
      });
    return () => controller.abort();
  }, [mode]);

  return (
    <section
      className="card"
      aria-labelledby="external-signals-heading"
      style={{ marginTop: "1.5rem" }}
    >
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "flex-start",
          gap: "0.75rem",
          marginBottom: "1rem",
        }}
      >
        <div>
          <h2 id="external-signals-heading" style={{ margin: 0 }}>
            Point-in-Time External Signals (STR-019)
          </h2>
          <p className="muted" style={{ margin: "0.25rem 0 0", fontSize: "0.9rem" }}>
            Shared as-of adapter evaluating dated filings, macro releases, and deduplicated news
            sentiment inside existing S3 slots — no sixth vote and no invented coverage.
          </p>
        </div>

        <label
          style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontSize: "0.875rem" }}
        >
          <span>Fixture:</span>
          <select
            aria-label="External signals fixture mode"
            value={mode}
            onChange={(e) => setMode(e.target.value as "success" | "failure")}
          >
            <option value="success">Permitted vintages &amp; dedup</option>
            <option value="failure">Restricted, late &amp; missing feeds</option>
          </select>
        </label>
      </div>

      {loading ? (
        <StatePanel
          kind="loading"
          title="Loading external signals"
          message="Evaluating point-in-time external signal vintages…"
        />
      ) : null}
      {!loading && error ? (
        <StatePanel kind="error" title="External signals error" message={error} />
      ) : null}
      {!loading && !error && !report ? (
        <StatePanel
          kind="empty"
          title="No external signal data"
          message="No point-in-time external signal evaluation available."
        />
      ) : null}

      {!loading && !error && report ? (
        <>
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              gap: "0.5rem",
              marginBottom: "1rem",
            }}
          >
            <span className="pill warn">{report.partition}</span>
            <span
              className={`pill ${report.five_slot_invariant_verified ? "ok" : "bad"}`}
            >
              {report.five_slot_invariant_verified
                ? "FIVE-SLOT ONLY · NO 6TH VOTE"
                : "SLOT INVARIANT FAIL"}
            </span>
            <span className="pill ok">ADAPTER {report.adapter_id}</span>
            <span className={`pill ${report.rejected_sources.length > 0 ? "bad" : "ok"}`}>
              REJECTED SOURCES: {report.rejected_sources.length}
            </span>
          </div>

          <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Type → Slot</th>
                  <th>Series &amp; Governance</th>
                  <th>Coverage</th>
                  <th>Guards (Late / Rev / Dup / Rights)</th>
                  <th>Δ Net Return</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {report.variants.map((v) => (
                  <tr key={`${v.signal_type}-${v.source_id}`}>
                    <td>
                      <strong>{v.signal_type}</strong>
                      <div className="muted" style={{ fontSize: "0.78rem" }}>
                        replaces {v.replaced_slot} ({v.active_slot_count} slots)
                      </div>
                    </td>
                    <td>
                      <div>
                        <strong>{v.series_name}</strong>
                      </div>
                      <div className="muted" style={{ fontSize: "0.78rem", marginTop: "0.2rem" }}>
                        {v.original_timezone} · {v.release_lag_summary}
                      </div>
                      <div className="muted" style={{ fontSize: "0.78rem" }}>
                        Rights: {v.license_and_rights}
                      </div>
                    </td>
                    <td className="num">
                      {fmtPct(v.coverage_pct)}
                      <div className="muted" style={{ fontSize: "0.78rem" }}>
                        {v.covered_observations}/{v.total_observations} · fb={v.fallback_count}
                      </div>
                    </td>
                    <td className="num">
                      {v.late_releases_blocked} / {v.revisions_superseded} /{" "}
                      {v.duplicates_dropped} / {v.rights_rejected}
                    </td>
                    <td className="num">
                      {fmtSignedPct(v.delta_net_return_pct)}
                      <div className="muted" style={{ fontSize: "0.78rem" }}>
                        {v.changed_votes_count} vote changes
                      </div>
                    </td>
                    <td>
                      <span className={`pill ${variantPillClass(v.status)}`}>{v.status}</span>
                      <div className="muted" style={{ fontSize: "0.76rem", marginTop: "0.25rem" }}>
                        {v.verdict_note}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {report.rejected_sources.length > 0 ? (
            <>
              <h3 style={{ marginBottom: "0.5rem" }}>Rejected / Disabled Sources</h3>
              <div style={{ overflowX: "auto", marginBottom: "1.25rem" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Source ID</th>
                      <th>Type</th>
                      <th>Reason Code</th>
                      <th>Reproducible Note</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.rejected_sources.map((r) => (
                      <tr key={`${r.source_id}-${r.reason_code}`}>
                        <td>
                          <strong>{r.source_id}</strong>
                        </td>
                        <td>{r.signal_type}</td>
                        <td>
                          <span className="pill bad">{r.reason_code}</span>
                        </td>
                        <td style={{ fontSize: "0.85rem" }}>{r.reproducible_note}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}

          {report.release_audit.length > 0 ? (
            <>
              <h3 style={{ marginBottom: "0.5rem" }}>Sample Release Eligibility Audit</h3>
              <div style={{ overflowX: "auto" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Record</th>
                      <th>Type</th>
                      <th>Cutoff (UTC)</th>
                      <th>Available (UTC)</th>
                      <th>Status</th>
                      <th>Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.release_audit.slice(0, 12).map((e, idx) => (
                      <tr key={`${e.record_id}-${e.status}-${idx}`}>
                        <td>
                          <strong>{e.record_id}</strong>
                          <div className="muted" style={{ fontSize: "0.76rem" }}>
                            v{e.vintage_seq} {e.symbol ? `· ${e.symbol}` : "· market"}
                          </div>
                        </td>
                        <td>{e.signal_type}</td>
                        <td className="num" style={{ fontSize: "0.82rem" }}>
                          {e.cutoff_utc}
                        </td>
                        <td className="num" style={{ fontSize: "0.82rem" }}>
                          {e.available_at_utc}
                        </td>
                        <td>
                          <span className={`pill ${auditPillClass(e.status)}`}>{e.status}</span>
                        </td>
                        <td style={{ fontSize: "0.82rem" }}>{e.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
