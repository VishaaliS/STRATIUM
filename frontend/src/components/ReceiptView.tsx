import {Compare} from "./Insights";
import type { NavTab } from "./FloatingNav";
import type { TradeReceipt } from "../types";

interface ReceiptViewProps {
  receipt: TradeReceipt;
  activeTab: NavTab;
}

const inr = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

function formatPct(value: number): string {
  const sign = value >= 0 ? "+" : "";
  return `${sign}${(value * 100).toFixed(4)}%`;
}

function voteLabel(vote: -1 | 0 | 1): string {
  if (vote > 0) return "+1 FAVORABLE";
  if (vote < 0) return "-1 CAUTIOUS";
  return "0 NEUTRAL";
}

function voteTone(vote: -1 | 0 | 1): string {
  if (vote > 0) return "tone-sage";
  if (vote < 0) return "tone-coral";
  return "tone-slate";
}

export function ReceiptView({ receipt, activeTab }: ReceiptViewProps) {
  const { manifest, factors, decision, entry_fill, exit_fill } = receipt;

  const fills = [entry_fill, exit_fill].filter(
    (f): f is NonNullable<typeof f> => f !== null
  );

  return (
    <div
      id="receipt-panel"
      role="tabpanel"
      aria-labelledby={`tab-${activeTab}`}
      className="receipt-grid"
    >
      <section className="panel context-banner" aria-label="Run provenance">
        <div className="context-primary">
          <span
            className={`badge ${manifest.synthetic ? "badge-synthetic" : "badge-dev"}`}
          >
            {manifest.partition}
          </span>
          <span className="context-item">
            <span className="meta-label">Run</span>
            <code className="mono">{receipt.run_id}</code>
          </span>
          <span className="context-item">
            <span className="meta-label">Receipt</span>
            <code className="mono">{receipt.receipt_id}</code>
          </span>
          <span className="context-item">
            <span className="meta-label">As-of</span>
            <span className="tabular">{manifest.as_of_date}</span>
          </span>
        </div>
        <div className="context-source">
          <span className="meta-label">Source</span>
          <code className="mono source-uri">{manifest.data_source}</code>
        </div>
      </section>

      <section className="kpi-strip" aria-label="Reconciled headline measures">
        <article className="panel kpi-card">
          <p className="kpi-label">Net P&amp;L</p>
          <p className="kpi-value tabular accent-gold">
            {inr.format(receipt.net_pnl_inr)}
          </p>
          <p className="kpi-sub tabular">
            {formatPct(receipt.portfolio_return)} of portfolio
          </p>
        </article>
        <article className="panel kpi-card">
          <p className="kpi-label">Ending Cash</p>
          <p className="kpi-value tabular">
            {inr.format(receipt.ending_cash_inr)}
          </p>
          <p className="kpi-sub tabular">
            Start {inr.format(receipt.starting_cash_inr)}
          </p>
        </article>
        <article className="panel kpi-card">
          <p className="kpi-label">Gross P&amp;L</p>
          <p className="kpi-value tabular">{inr.format(receipt.gross_pnl_inr)}</p>
          <p className="kpi-sub tabular">
            Deployed {formatPct(receipt.deployed_return)}
          </p>
        </article>
        <article className="panel kpi-card">
          <p className="kpi-label">Total Costs</p>
          <p className="kpi-value tabular">
            {inr.format(receipt.total_costs_inr)}
          </p>
          <p className="kpi-sub tabular">
            {entry_fill
              ? `${(entry_fill.fee_rate * 100).toFixed(2)}% per side`
              : "No order executed"}
          </p>
        </article>
      </section>

      {(activeTab === "overview" || activeTab === "factors") && (
        <section className="panel decision-card" aria-labelledby="decision-heading">
          <div className="section-head">
            <div>
              <p className="eyebrow">Decision Inspector</p>
              <h2 id="decision-heading">
                {decision.instrument} ·{" "}
                {decision.raw_signal !== decision.final_action
                  ? `${decision.raw_signal} → ${decision.final_action}`
                  : decision.final_action}
              </h2>
            </div>
            <span
              className={`badge ${decision.risk_gate_passed ? "badge-pass" : "badge-block"}`}
            >
              Risk Gate: {decision.risk_gate_passed ? "PASS" : "BLOCK"}
            </span>
          </div>

          <p className="decision-reason">{decision.reason}</p>

          <dl className="detail-row">
            <div>
              <dt>Decision ID</dt>
              <dd className="mono">{decision.decision_id}</dd>
            </div>
            <div>
              <dt>Composite Score</dt>
              <dd className="tabular">
                {decision.composite_score >= 0 ? "+" : ""}
                {decision.composite_score.toFixed(4)}
              </dd>
            </div>
            <div>
              <dt>Buy Threshold</dt>
              <dd className="tabular">
                {decision.buy_threshold >= 0 ? "+" : ""}
                {decision.buy_threshold.toFixed(2)}
              </dd>
            </div>
            <div>
              <dt>Approved Qty</dt>
              <dd className="tabular">{decision.approved_qty} shares</dd>
            </div>
          </dl>

          <p className="gate-note">{decision.risk_gate_note}</p>
        </section>
      )}

      {(activeTab === "overview" || activeTab === "factors") && (
        <section className="panel factors-card" aria-labelledby="factors-heading">
          <div className="section-head">
            <div>
              <p className="eyebrow">Evidence · {factors.normalization}</p>
              <h2 id="factors-heading">Five Factor Votes</h2>
            </div>
            <span className="meta-pill tabular">Cutoff {factors.cutoff}</span>
          </div>

          <Compare title="Sample decision" labels={factors.votes.map(f=>f.label+" · "+f.index)} metrics={[{label:"Votes",unit:"score",values:factors.votes.map(f=>f.score)},{label:"Weighted",unit:"score",values:factors.votes.map(f=>f.score*f.weight)}]}/>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">#</th>
                  <th scope="col">Factor</th>
                  <th scope="col">Score</th>
                  <th scope="col">Vote</th>
                  <th scope="col">Weight</th>
                  <th scope="col">Evidence</th>
                </tr>
              </thead>
              <tbody>
                {factors.votes.map((vote) => (
                  <tr key={vote.key}>
                    <td className="tabular">{vote.index}</td>
                    <td className="factor-name">{vote.label}</td>
                    <td className="tabular">
                      {vote.score >= 0 ? "+" : ""}
                      {vote.score.toFixed(2)}
                    </td>
                    <td>
                      <span className={`vote-chip ${voteTone(vote.vote)}`}>
                        {voteLabel(vote.vote)}
                      </span>
                    </td>
                    <td className="tabular">{vote.weight.toFixed(2)}</td>
                    <td className="evidence-cell">{vote.evidence}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {(activeTab === "overview" || activeTab === "ledger" || activeTab === "factors") && (
        <section className="panel ledger-card" aria-labelledby="ledger-heading">
          <div className="section-head">
            <div>
              <p className="eyebrow">Execution &amp; Ledger</p>
              <h2 id="ledger-heading">Simulated Fills (INR)</h2>
            </div>
            <span className="meta-pill">End-only rounding</span>
          </div>

          {fills.length === 0 ? (
            <p className="gate-note">
              No trade executed — the decision stayed out or was blocked by the
              risk gate, leaving cash unchanged.
            </p>
          ) : (
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Fill ID</th>
                    <th scope="col">Side</th>
                    <th scope="col">Date</th>
                    <th scope="col">Timing</th>
                    <th scope="col">Qty</th>
                    <th scope="col">Price</th>
                    <th scope="col">Cost</th>
                    <th scope="col">Net Cash Flow</th>
                  </tr>
                </thead>
                <tbody>
                  {fills.map((fill) => (
                    <tr key={fill.fill_id}>
                      <td className="mono">{fill.fill_id}</td>
                      <td>
                        <span
                          className={`vote-chip ${fill.side === "BUY" ? "tone-sage" : "tone-lavender"}`}
                        >
                          {fill.side}
                        </span>
                      </td>
                      <td className="tabular">{fill.trade_date}</td>
                      <td>{fill.execution_timing}</td>
                      <td className="tabular">{fill.quantity}</td>
                      <td className="tabular">{inr.format(fill.price_inr)}</td>
                      <td className="tabular">{inr.format(fill.cost_inr)}</td>
                      <td className="tabular">
                        {inr.format(fill.net_cash_flow_inr)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <footer className="provenance-foot">
            <p>{receipt.provenance_note}</p>
            <p className="checksum-line">
              <span className="meta-label">Checksum</span>
              <code className="mono">{receipt.checksum}</code>
            </p>
          </footer>
        </section>
      )}
    </div>
  );
}
