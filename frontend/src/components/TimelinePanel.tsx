import { useEffect, useState } from "react";
import { ApiError, fetchSimFixtures, fetchSimReplay } from "../api";
import type { PositionTimeline } from "../types";
import { StatePanel } from "./StatePanel";

type ScenarioKey = "round_trip" | "gap_overshoot" | "permanent_halt" | "infy_dev";

const inr = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const SCENARIOS: { key: ScenarioKey; label: string }[] = [
  { key: "round_trip", label: "Round Trip (₹634.92)" },
  { key: "gap_overshoot", label: "Gap Overshoot" },
  { key: "permanent_halt", label: "Permanent Halt" },
  { key: "infy_dev", label: "INFY (2017–2022)" },
];

export function TimelinePanel() {
  const [selected, setSelected] = useState<ScenarioKey>("round_trip");
  const [fixtures, setFixtures] = useState<Record<string, PositionTimeline>>({});
  const [infyReplay, setInfyReplay] = useState<PositionTimeline | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    Promise.all([
      fetchSimFixtures(controller.signal),
      fetchSimReplay("INFY", "2017-01-01", "2022-12-30", controller.signal),
    ])
      .then(([fx, rep]) => {
        setFixtures(fx);
        setInfyReplay(rep);
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === "AbortError") return;
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load position timelines."
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, []);

  if (loading) {
    return (
      <StatePanel
        kind="loading"
        title="Loading position timelines"
        message="Running deterministic S5 fixtures and the causal INFY development replay."
      />
    );
  }

  if (error) {
    return (
      <StatePanel
        kind="error"
        title="Timelines unavailable"
        message={error}
      />
    );
  }

  const active: PositionTimeline | null =
    selected === "infy_dev" ? infyReplay : fixtures[selected] ?? null;

  if (!active) {
    return (
      <StatePanel
        kind="empty"
        title="Scenario unavailable"
        message="Select another scenario to inspect its position timeline."
      />
    );
  }

  return (
    <div id="receipt-panel" role="tabpanel" aria-labelledby="tab-timeline" className="receipt-grid">
      <section className="panel context-banner" aria-label="Scenario selector">
        <div className="nav-tabs" role="group" aria-label="Simulation scenarios">
          {SCENARIOS.map((s) => (
            <button
              key={s.key}
              type="button"
              className={`nav-tab ${selected === s.key ? "is-active" : ""}`}
              aria-pressed={selected === s.key}
              onClick={() => setSelected(s.key)}
            >
              {s.label}
            </button>
          ))}
        </div>
        <span className={`badge ${active.halted ? "badge-block" : "badge-pass"}`}>
          {active.halted ? "HALTED" : "ACTIVE"}
        </span>
      </section>

      <section className="kpi-strip" aria-label="Timeline metrics">
        <article className="panel kpi-card">
          <p className="kpi-label">Net P&amp;L</p>
          <p className="kpi-value tabular accent-gold">
            {inr.format(active.net_pnl_inr)}
          </p>
          <p className="kpi-sub tabular">Costs {inr.format(active.total_costs_inr)}</p>
        </article>
        <article className="panel kpi-card">
          <p className="kpi-label">Ending Cash</p>
          <p className="kpi-value tabular">{inr.format(active.ending_cash_inr)}</p>
          <p className="kpi-sub tabular">Start {inr.format(active.starting_cash_inr)}</p>
        </article>
        <article className="panel kpi-card">
          <p className="kpi-label">Peak Equity</p>
          <p className="kpi-value tabular">{inr.format(active.peak_equity_inr)}</p>
          <p className="kpi-sub tabular">{active.fills.length} fills</p>
        </article>
        <article className="panel kpi-card">
          <p className="kpi-label">Max Drawdown</p>
          <p className="kpi-value tabular">{(active.max_drawdown * 100).toFixed(2)}%</p>
          <p className="kpi-sub">{active.risk_events.length} risk events</p>
        </article>
      </section>

      {active.risk_events.length > 0 ? (
        <section className="panel decision-card" aria-labelledby="risk-events-heading">
          <div className="section-head">
            <div>
              <p className="eyebrow">Protective Risk Log</p>
              <h2 id="risk-events-heading">Breaches, Overshoots &amp; Halts</h2>
            </div>
          </div>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Date</th>
                  <th scope="col">Event</th>
                  <th scope="col">Peak</th>
                  <th scope="col">Observed</th>
                  <th scope="col">Overshoot</th>
                  <th scope="col">Detail</th>
                </tr>
              </thead>
              <tbody>
                {active.risk_events.map((ev, idx) => (
                  <tr key={`${ev.session_date}-${ev.event_type}-${idx}`}>
                    <td className="tabular">{ev.session_date}</td>
                    <td>
                      <span className="vote-chip tone-coral">{ev.event_type}</span>
                    </td>
                    <td className="tabular">{inr.format(ev.peak_equity_inr)}</td>
                    <td className="tabular">{inr.format(ev.observed_equity_inr)}</td>
                    <td className="tabular">
                      {ev.overshoot_inr > 0 ? inr.format(ev.overshoot_inr) : "—"}
                    </td>
                    <td className="evidence-cell">{ev.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      <section className="panel factors-card" aria-labelledby="timeline-heading">
        <div className="section-head">
          <div>
            <p className="eyebrow">{active.symbol} · Separate Signal &amp; Fill Dates</p>
            <h2 id="timeline-heading">{active.name}</h2>
          </div>
          <span className="meta-pill tabular">
            {active.start_date} → {active.end_date}
          </span>
        </div>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Action</th>
                <th scope="col">Signal Date</th>
                <th scope="col">Fill Date</th>
                <th scope="col">Qty</th>
                <th scope="col">Price</th>
                <th scope="col">Equity After</th>
                <th scope="col">Reason</th>
              </tr>
            </thead>
            <tbody>
              {active.timeline.slice(0, 60).map((ev, idx) => (
                <tr key={`${ev.session_date}-${ev.action}-${idx}`}>
                  <td>
                    <span
                      className={`vote-chip ${
                        ev.action === "BUY"
                          ? "tone-sage"
                          : ev.action.includes("HALT") || ev.action.includes("STOP")
                            ? "tone-coral"
                            : "tone-slate"
                      }`}
                    >
                      {ev.action}
                    </span>
                  </td>
                  <td className="tabular">{ev.signal_date ?? "—"}</td>
                  <td className="tabular">{ev.execution_date ?? "—"}</td>
                  <td className="tabular">{ev.qty || "—"}</td>
                  <td className="tabular">
                    {ev.price_inr !== null ? inr.format(ev.price_inr) : "—"}
                  </td>
                  <td className="tabular">{inr.format(ev.equity_after_inr)}</td>
                  <td className="evidence-cell">{ev.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
