"""Independently runnable integration tests for corporate action & session reconciliation."""

from datetime import date

from stratium.data.reconcile import build_reconciliation_demo


def test_reconcile_demo_handles_split_dividend_special_and_missing_without_double_counting() -> None:
    report = build_reconciliation_demo()
    assert report.split_count == 1
    assert report.dividend_count == 1
    assert report.special_session_count == 1
    assert report.missing_quote_count == 1

    by_date = {b.session_date: b for b in report.bars}

    # Pre-split bar: raw close preserved as 204.0, adj_close halved to 102.0, volume doubled to 2000.0
    pre = by_date[date(2022, 10, 20)]
    assert pre.raw_close == 204.0
    assert pre.adj_close == 102.0
    assert pre.adj_volume == 2000.0
    assert pre.status == "ADJUSTED"

    # Ex-split bar: factor is 1.0, raw == adj
    ex_split = by_date[date(2022, 10, 21)]
    assert ex_split.raw_close == 104.0
    assert ex_split.adj_close == 104.0
    assert ex_split.split_factor_applied == 1.0

    # Special session flagged cleanly
    special = by_date[date(2022, 10, 24)]
    assert special.status == "SPECIAL_SESSION"

    # Missing session has no fabricated price
    missing = by_date[date(2022, 10, 25)]
    assert missing.status == "MISSING_QUOTE"
    assert missing.raw_close is None
    assert missing.adj_close is None

    # Dividend credited once in dividend_cash_inr; adj_close stays equal to raw_close (no double counting)
    div_bar = by_date[date(2022, 10, 26)]
    assert div_bar.dividend_cash_inr == 3.0
    assert div_bar.adj_close == div_bar.raw_close == 105.5
