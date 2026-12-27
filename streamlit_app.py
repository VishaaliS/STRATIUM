"""Offline Streamlit judge demo fallback for STRATIUM (STR-007).

Reads the exact same persisted `AblationReport` JSON served to the FastAPI/React
web UI (`data/ablations/latest.json`). Falls back cleanly to the deterministic
STR-007 fixture when no cached trial exists. Zero API keys or external services
are required.

Usage:
    pip install streamlit
    streamlit run streamlit_app.py
"""

from __future__ import annotations

from pathlib import Path

from stratium.core.errors import RunNotFoundError
from stratium.reporting.ablation import (
    DEFAULT_ABLATIONS_DIR,
    AblationReport,
    build_ablation_fixture_report,
    list_ablation_trials,
    load_ablation_report,
)


def load_offline_demo_report(
    *,
    after_threshold: float = 0.70,
    ablations_dir: Path | str = DEFAULT_ABLATIONS_DIR,
    use_fixture: bool = False,
) -> tuple[AblationReport, str]:
    """Pure loader tested independently without requiring a Streamlit server."""
    if use_fixture:
        return build_ablation_fixture_report(after_threshold=after_threshold), "FIXTURE"
    try:
        report = load_ablation_report(base_dir=ablations_dir)
        return report, "CACHED_DEV"
    except RunNotFoundError:
        return build_ablation_fixture_report(after_threshold=after_threshold), "FIXTURE_FALLBACK"


def _fmt_pct(value: float | None) -> str:
    return "FAILED" if value is None else f"{value:+.2%}"


def main() -> None:
    import streamlit as st  # Imported lazily so pure loader tests run without Streamlit

    st.set_page_config(page_title="STRATIUM Offline Judge Demo", layout="wide")
    st.title("STRATIUM · Offline Factor Ablation & Judge Demo")
    st.caption(
        "100% offline historical simulation · Zero API keys required · "
        "Same report object served to the React web comparison."
    )

    with st.sidebar:
        st.header("Offline Controls")
        source_mode = st.radio(
            "Report source",
            options=["Cached development report", "Deterministic fixture (incl. FAILED)"],
        )
        after_threshold = st.slider(
            "Development buy threshold (after)",
            min_value=0.20,
            max_value=0.90,
            value=0.70,
            step=0.05,
        )
        trials = list_ablation_trials()
        st.metric("Retained trials", len(trials))

    report, origin = load_offline_demo_report(
        after_threshold=after_threshold,
        use_fixture=source_mode.startswith("Deterministic"),
    )
    st.info(
        f"Source: `{origin}` · Trial: `{report.trial_id}` · "
        f"Window: `{report.start_date} → {report.end_date}` · "
        f"Checksum: `{report.checksum[:12]}`"
    )

    b = report.baseline
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Baseline Return (Net)", _fmt_pct(b.total_return))
    c2.metric("Baseline Max Drawdown", f"{b.max_drawdown:.2%}" if b.max_drawdown is not None else "N/A")
    c3.metric("Baseline Fills", b.total_fills)
    c4.metric("API Key Required", "NO")

    st.subheader("Five-Factor Leave-One-Out Comparisons (All Outcomes Retained)")
    rows = []
    for v in report.variants:
        rows.append(
            {
                "Variant": v.label,
                "Outcome": v.outcome,
                "Return": _fmt_pct(v.total_return),
                "Delta vs Baseline": _fmt_pct(v.delta_return_vs_baseline),
                "Fills": v.total_fills,
                "Delta Fills": v.delta_fills_vs_baseline,
                "Max DD": f"{v.max_drawdown:.2%}" if v.max_drawdown is not None else "N/A",
                "Rationale": v.rationale,
                "Explanation": v.explanation,
            }
        )
    st.dataframe(rows, use_container_width=True)

    if report.threshold_comparison is not None:
        tc = report.threshold_comparison
        st.subheader("Threshold Change (Before vs After)")
        t1, t2, t3 = st.columns(3)
        t1.metric(
            f"Threshold {tc.before_threshold:.2f} → {tc.after_threshold:.2f}",
            f"{tc.after_return:+.2%}",
            delta=f"{tc.delta_return:+.2%}",
        )
        t2.metric(
            "Total Fills",
            tc.after_fills,
            delta=tc.delta_fills,
        )
        t3.metric(
            "Max Drawdown",
            f"{tc.after_max_drawdown:.2%}",
            delta=f"{tc.after_max_drawdown - tc.before_max_drawdown:+.2%}",
        )
        st.write(tc.explanation)

    st.subheader("Evidence Trace (Losing Trade / Skipped Veto)")
    if report.evidence_traces:
        options = {f"{t.outcome} · {t.symbol} ({t.signal_date})": t for t in report.evidence_traces}
        selected_label = st.selectbox("Select recorded evidence trace", list(options.keys()))
        trace = options[selected_label]
        st.write(f"**Summary:** {trace.evidence_summary}")
        st.json(
            {
                "trace_id": trace.trace_id,
                "symbol": trace.symbol,
                "signal_date": trace.signal_date.isoformat(),
                "execution_date": trace.execution_date.isoformat() if trace.execution_date else None,
                "composite_score": trace.composite_score,
                "buy_threshold": trace.buy_threshold,
                "pnl_inr": trace.pnl_inr,
                "vote_breakdown": trace.vote_breakdown,
            }
        )
    else:
        st.warning("No evidence traces recorded in this trial.")


if __name__ == "__main__":
    main()
