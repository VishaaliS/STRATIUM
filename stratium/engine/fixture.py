"""Seeded synthetic five-vote fixture for STR-001.

Uses the exact arithmetic example from SPEC.md (Testing Decisions):
buying 227 shares at INR 100 and selling at INR 103 with 0.1% cost per side
yields INR 634.92 net profit with end-only rounding.

This fixture is strictly SYNTHETIC and segregated from historical NSE data.
"""

from __future__ import annotations

from dataclasses import dataclass

from stratium.core.contracts import FactorVote

FIXTURE_VERSION = "syn-fixture-v1"
FIXTURE_SOURCE = "synthetic://stratium/str-001/five-vote-fixture-v1"
FIXTURE_INSTRUMENT = "SYNTH_INFY"
FIXTURE_AS_OF_DATE = "2026-01-15"
FIXTURE_ENTRY_DATE = "2026-01-16"
FIXTURE_EXIT_DATE = "2026-01-23"
FIXTURE_ENTRY_PRICE_INR = 100.0
FIXTURE_EXIT_PRICE_INR = 103.0
FIXTURE_QUANTITY = 227


@dataclass(frozen=True)
class SeededFixture:
    fixture_version: str
    data_source: str
    instrument: str
    start_date: str
    end_date: str
    as_of_date: str
    entry_date: str
    exit_date: str
    entry_price_inr: float
    exit_price_inr: float
    quantity: int
    votes: tuple[FactorVote, FactorVote, FactorVote, FactorVote, FactorVote]


def load_seeded_five_vote_fixture() -> SeededFixture:
    """Return the deterministic, offline, synthetic five-vote fixture."""
    votes = (
        FactorVote(
            index=1,
            key="price_behaviour",
            label="Price behaviour",
            score=0.82,
            vote=1,
            weight=0.20,
            evidence="Synthetic 20-day close above rising 50-day trend (+2.4%).",
            available=True,
        ),
        FactorVote(
            index=2,
            key="participation",
            label="Participation",
            score=0.74,
            vote=1,
            weight=0.20,
            evidence="Synthetic volume ratio 1.38x above 20-day median.",
            available=True,
        ),
        FactorVote(
            index=3,
            key="relative_strength",
            label="Relative strength",
            score=0.91,
            vote=1,
            weight=0.20,
            evidence="Synthetic 15-session excess return +3.1% vs benchmark.",
            available=True,
        ),
        FactorVote(
            index=4,
            key="fundamentals",
            label="Fundamentals",
            score=0.63,
            vote=1,
            weight=0.20,
            evidence="Synthetic quality/earnings stability score 0.63 (point-in-time mock).",
            available=True,
        ),
        FactorVote(
            index=5,
            key="market_conditions",
            label="Market conditions",
            score=-0.20,
            vote=-1,
            weight=0.20,
            evidence="Synthetic broad-market volatility elevated slightly above baseline.",
            available=True,
        ),
    )
    return SeededFixture(
        fixture_version=FIXTURE_VERSION,
        data_source=FIXTURE_SOURCE,
        instrument=FIXTURE_INSTRUMENT,
        start_date=FIXTURE_AS_OF_DATE,
        end_date=FIXTURE_EXIT_DATE,
        as_of_date=FIXTURE_AS_OF_DATE,
        entry_date=FIXTURE_ENTRY_DATE,
        exit_date=FIXTURE_EXIT_DATE,
        entry_price_inr=FIXTURE_ENTRY_PRICE_INR,
        exit_price_inr=FIXTURE_EXIT_PRICE_INR,
        quantity=FIXTURE_QUANTITY,
        votes=votes,
    )
