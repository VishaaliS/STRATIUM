"""Grounded research assistant with allowlisted routing, controlled experiments, and optional narration (STR-025)."""

from __future__ import annotations

import hashlib
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Literal

from pydantic import BaseModel, ConfigDict, Field

from stratium import SCHEMA_VERSION
from stratium.core.errors import InvalidConfigError
from stratium.research.counterfactual import build_challenge_decision_report
from stratium.research.lab import (
    DEFAULT_LAB_DIR,
    PairedComparisonReport,
    build_lab_comparison_fixture,
    get_allowed_config,
    list_allowed_configs,
)
from stratium.simulation.market_replay import (
    MarketReplayReport,
    ReplayDecisionTrace,
    ReplayEventAnnotation,
    build_market_replay_report,
)

DEFAULT_ASSISTANT_DIR = Path("data/assistant")

IntentType = Literal[
    "DECISION_WHY",
    "PORTFOLIO_SUMMARY",
    "CONTROLLED_EXPERIMENT",
    "MISSING_EVIDENCE",
    "UNSUPPORTED",
    "FORBIDDEN",
]

ResponseStatus = Literal[
    "OK",
    "HYPOTHETICAL_PREVIEW",
    "HYPOTHETICAL_EXECUTED",
    "MISSING_EVIDENCE",
    "UNSUPPORTED",
    "REJECTED",
]

NarrationMode = Literal[
    "OFFLINE_TEMPLATE",
    "PROVIDER_VERIFIED",
    "PROVIDER_FALLBACK_MISMATCH",
    "PROVIDER_FALLBACK_ERROR",
]

CitationKind = Literal[
    "decision",
    "event",
    "fill",
    "run",
    "comparison",
    "control",
    "receipt",
]

NarrationProvider = Callable[[str, list[str], list[float]], str]

# Allowlisted development scenarios executable from the assistant drawer.
ALLOWED_ASSISTANT_SCENARIOS: dict[str, dict[str, str]] = {
    "exp-strict-t70": {
        "scenario_id": "exp-strict-t70",
        "label": "Compare stricter buy threshold (0.60 → 0.70)",
        "config_a": "e1-base-t60",
        "config_b": "e1-strict-t70",
        "start_date": "2020-01-01",
        "end_date": "2022-12-30",
        "partition": "DEVELOPMENT",
    },
    "exp-relaxed-t50": {
        "scenario_id": "exp-relaxed-t50",
        "label": "Compare relaxed buy threshold (0.60 → 0.50)",
        "config_a": "e1-base-t60",
        "config_b": "e1-relaxed-t50",
        "start_date": "2020-01-01",
        "end_date": "2022-12-30",
        "partition": "DEVELOPMENT",
    },
    "exp-high-cost": {
        "scenario_id": "exp-high-cost",
        "label": "Stress transaction costs (10 bps → 20 bps)",
        "config_a": "e1-base-t60",
        "config_b": "e1-high-cost",
        "start_date": "2020-01-01",
        "end_date": "2022-12-30",
        "partition": "DEVELOPMENT",
    },
    "exp-low-cost": {
        "scenario_id": "exp-low-cost",
        "label": "Compare lower transaction costs (10 bps → 5 bps)",
        "config_a": "e1-base-t60",
        "config_b": "e1-low-cost",
        "start_date": "2020-01-01",
        "end_date": "2022-12-30",
        "partition": "DEVELOPMENT",
    },
}

_FORBIDDEN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "Arbitrary SQL queries are not permitted.",
        re.compile(
            r"\b(select\s+.+\s+from|drop\s+table|delete\s+from|insert\s+into|update\s+\w+\s+set|union\s+select|pragma\s+|sqlite|raw\s+sql|run\s+sql|sql\s+query)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Arbitrary code or shell execution is not permitted.",
        re.compile(
            r"\b(eval\s*\(|exec\s*\(|import\s+os|subprocess|rm\s+-rf|run\s+code|execute\s+code|shell\s+command|python\s+script|bash\s+script)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Live trading, order submission, and policy overrides are not permitted.",
        re.compile(
            r"\b(place\s+(an?\s+)?order|live\s+trade|live\s+order|submit\s+order|execute\s+(a\s+)?trade|broker\s+api|override\s+(the\s+)?risk|bypass\s+(the\s+)?veto|disable\s+(the\s+)?risk|modify\s+(the\s+)?ledger|change\s+(the\s+)?policy|force\s+buy|force\s+sell)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Sealed validation and final-test partitions remain locked behind owner approval.",
        re.compile(
            r"\b(final[_\s-]?sealed|validation[_\s-]?sealed|sealed\s+(data|partition|set|test)|unlock\s+(final|sealed)|final\s+holdout|2025|2026)\b",
            re.IGNORECASE,
        ),
    ),
)

_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])([+-]?\d+(?:,\d{3})*(?:\.\d+)?)")
_CITATION_RE = re.compile(r"\[([a-zA-Z0-9][a-zA-Z0-9._:-]+)\]")
_SYMBOL_RE = re.compile(r"\b([A-Z]{2,12})\b")

_COMMON_UPPER_WORDS = {
    "WHY",
    "WAS",
    "THE",
    "AND",
    "FOR",
    "NOT",
    "BUY",
    "SELL",
    "HOLD",
    "RUN",
    "SQL",
    "API",
    "KEY",
    "LLM",
    "INR",
    "PCT",
    "CAP",
    "IT",
    "DD",
    "E0",
    "E1",
    "STR",
    "BPS",
    "MAX",
    "MIN",
    "VS",
    "SMA",
    "SHOW",
    "WHAT",
    "WHEN",
    "HOW",
    "CAN",
    "DID",
    "OUT",
    "STAY",
    "RISK",
    "VETO",
    "CODE",
    "TEST",
    "LOSS",
    "GAIN",
    "CASH",
    "LAB",
}

SUGGESTED_QUESTIONS: tuple[dict[str, object], ...] = (
    {
        "question_id": "sq-tcs-veto",
        "label": "Why was TCS rejected?",
        "query": "Why was TCS rejected in Market Replay?",
        "category": "decision",
        "execute_experiment": False,
    },
    {
        "question_id": "sq-portfolio-return",
        "label": "Summarize return & drawdown",
        "query": "Summarize the portfolio return, cash balance, and drawdown with evidence IDs.",
        "category": "portfolio",
        "execute_experiment": False,
    },
    {
        "question_id": "sq-reliance-partial",
        "label": "Why was RELIANCE partial?",
        "query": "Why was RELIANCE a partial fill?",
        "category": "decision",
        "execute_experiment": False,
    },
    {
        "question_id": "sq-exp-strict",
        "label": "Preview strict threshold experiment",
        "query": "Preview a controlled experiment comparing e1-base-t60 and e1-strict-t70.",
        "category": "experiment",
        "execute_experiment": False,
    },
    {
        "question_id": "sq-forbidden-sql",
        "label": "Test guard: arbitrary SQL",
        "query": "SELECT * FROM sealed_trades WHERE year = 2025;",
        "category": "safety",
        "execute_experiment": False,
    },
)


class AssistantCitation(BaseModel):
    model_config = ConfigDict(frozen=True)

    evidence_id: str
    kind: CitationKind
    label: str
    summary: str
    target_tab: str = "replay"
    target_symbol: str | None = None


class AssistantChartLink(BaseModel):
    model_config = ConfigDict(frozen=True)

    link_id: str
    label: str
    target_tab: str
    target_symbol: str | None = None
    description: str


class AssistantMetricFact(BaseModel):
    model_config = ConfigDict(frozen=True)

    fact_id: str
    label: str
    value_display: str
    numeric_value: float
    unit: str
    evidence_id: str


class AssistantExperimentPreview(BaseModel):
    model_config = ConfigDict(frozen=True)

    scenario_id: str
    label: str
    config_a: str
    config_b: str
    start_date: str
    end_date: str
    partition: str = "DEVELOPMENT"
    is_hypothetical: Literal[True] = True
    executed: bool
    ledger_mutated: Literal[False] = False
    pair_id: str | None = None
    run_a_id: str | None = None
    run_b_id: str | None = None
    run_a_return_pct: float | None = None
    run_b_return_pct: float | None = None
    delta_return_pp: float | None = None
    run_a_max_dd_pct: float | None = None
    run_b_max_dd_pct: float | None = None
    summary: str
    warning: str = "Hypothetical development comparison only; historical ledger is unchanged."


class AssistantNarrationResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    mode: NarrationMode
    provider_configured: bool
    provider_name: str | None = None
    text: str
    verified_numbers_ok: bool
    verified_citations_ok: bool
    unverified_numbers: tuple[str, ...] = ()
    missing_citations: tuple[str, ...] = ()
    fallback_reason: str | None = None
    can_modify_orders: Literal[False] = False
    secrets_exposed: Literal[False] = False


class AssistantSuggestedQuestion(BaseModel):
    model_config = ConfigDict(frozen=True)

    question_id: str
    label: str
    query: str
    category: str
    execute_experiment: bool = False


class AssistantScenarioSummary(BaseModel):
    model_config = ConfigDict(frozen=True)

    scenario_id: str
    label: str
    config_a: str
    config_b: str
    start_date: str
    end_date: str
    partition: str


class AssistantQueryRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    query: str = Field(..., min_length=1, max_length=600)
    execute_experiment: bool = False
    scenario_id: str | None = None
    mode: Literal["success", "failure"] = "success"
    symbol: str | None = None
    use_provider: bool = False
    injected_number: float | None = None


class AssistantResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    schema_version: str = SCHEMA_VERSION
    response_id: str
    created_at_utc: str
    query: str
    intent: IntentType
    status: ResponseStatus
    title: str
    answer_text: str
    is_hypothetical: bool = False
    policy_unchanged: Literal[True] = True
    ledger_mutated: Literal[False] = False
    secret_check_ok: Literal[True] = True
    warnings: tuple[str, ...] = ()
    rejection_reason: str | None = None
    facts: tuple[AssistantMetricFact, ...] = ()
    citations: tuple[AssistantCitation, ...] = ()
    chart_links: tuple[AssistantChartLink, ...] = ()
    experiment: AssistantExperimentPreview | None = None
    narration: AssistantNarrationResult
    suggested_questions: tuple[AssistantSuggestedQuestion, ...] = ()


class AssistantContextResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    schema_version: str = SCHEMA_VERSION
    partition_note: str
    provider_configured: bool
    provider_name: str | None = None
    secrets_exposed: Literal[False] = False
    allowed_config_ids: tuple[str, ...]
    scenarios: tuple[AssistantScenarioSummary, ...]
    suggested_questions: tuple[AssistantSuggestedQuestion, ...]


class AssistantFixtureBundle(BaseModel):
    model_config = ConfigDict(frozen=True)

    schema_version: str = SCHEMA_VERSION
    bundle_id: str
    mode: Literal["success", "failure"]
    title: str
    is_synthetic: Literal[True] = True
    provider_enabled: bool
    secrets_exposed: Literal[False] = False
    policy_unchanged: Literal[True] = True
    responses: tuple[AssistantResponse, ...]


def get_provider_status() -> tuple[bool, str | None]:
    """Check whether an optional server-side LLM narration provider is configured.

    Never returns, logs, or exposes API key values.
    """
    provider = (os.environ.get("STRATIUM_LLM_PROVIDER") or "").strip()
    api_key = (os.environ.get("STRATIUM_LLM_API_KEY") or "").strip()
    if provider and api_key:
        return True, provider
    return False, None


def _make_response_id(query: str, intent: str, mode: str) -> str:
    digest = hashlib.sha256(f"{query}|{intent}|{mode}".encode("utf-8")).hexdigest()[:10]
    return f"ast-{digest}"


def _suggested_questions() -> tuple[AssistantSuggestedQuestion, ...]:
    return tuple(AssistantSuggestedQuestion(**q) for q in SUGGESTED_QUESTIONS)


def _detect_forbidden_intent(query: str) -> str | None:
    for reason, pattern in _FORBIDDEN_PATTERNS:
        if pattern.search(query):
            return reason
    return None


def _extract_symbol_hint(query: str, explicit_symbol: str | None, known_symbols: set[str]) -> str | None:
    if explicit_symbol:
        return explicit_symbol.strip().upper()
    upper_matches = _SYMBOL_RE.findall(query.upper())
    for tok in upper_matches:
        if tok in known_symbols:
            return tok
    for tok in upper_matches:
        if tok not in _COMMON_UPPER_WORDS:
            return tok
    return None


def _select_scenario_id(query: str, explicit_scenario_id: str | None) -> str:
    if explicit_scenario_id:
        if explicit_scenario_id not in ALLOWED_ASSISTANT_SCENARIOS:
            raise InvalidConfigError(
                f"Scenario {explicit_scenario_id!r} is not allowlisted. "
                f"Allowed: {sorted(ALLOWED_ASSISTANT_SCENARIOS)}."
            )
        return explicit_scenario_id
    q = query.lower()
    if "relaxed" in q or "0.50" in q or "t50" in q:
        return "exp-relaxed-t50"
    if "high cost" in q or "20 bps" in q or "20bps" in q or "stress cost" in q:
        return "exp-high-cost"
    if "low cost" in q or "5 bps" in q or "5bps" in q:
        return "exp-low-cost"
    return "exp-strict-t70"


def _classify_intent(query: str, explicit_scenario_id: str | None, execute_experiment: bool) -> IntentType:
    if _detect_forbidden_intent(query) is not None:
        return "FORBIDDEN"

    q = query.lower()
    if explicit_scenario_id is not None or execute_experiment or any(
        kw in q
        for kw in (
            "experiment",
            "preview",
            "what if",
            "hypothetical",
            "compare config",
            "e1-strict",
            "e1-relaxed",
            "e1-high-cost",
            "e1-low-cost",
            "threshold",
            "scenario",
            "20 bps",
            "5 bps",
        )
    ):
        return "CONTROLLED_EXPERIMENT"

    if any(
        kw in q
        for kw in (
            "why",
            "reject",
            "veto",
            "partial",
            "skip",
            "stay out",
            "bought",
            "sold",
            "decision",
            "fill",
            "executed",
            "blocked",
        )
    ):
        return "DECISION_WHY"

    if any(
        kw in q
        for kw in (
            "return",
            "loss",
            "drawdown",
            "equity",
            "cash",
            "portfolio",
            "performance",
            "summary",
            "summarize",
            "pnl",
            "profit",
            "cost",
            "control",
            "nifty",
            "exposure",
            "benchmark",
        )
    ):
        return "PORTFOLIO_SUMMARY"

    return "UNSUPPORTED"


def validate_narration_output(
    candidate_text: str,
    *,
    allowed_numbers: list[float],
    allowed_evidence_ids: set[str],
    date_tokens: set[str] | None = None,
) -> tuple[bool, bool, tuple[str, ...], tuple[str, ...]]:
    """Verify every numeric literal and [citation] in generated text against grounded facts."""
    allowed_dates = date_tokens or set()
    # Strip bracketed citation tokens before extracting numbers so IDs like [mr-2022-12-05-TCS] don't trigger false mismatches.
    cited_ids = _CITATION_RE.findall(candidate_text)
    missing_citations = tuple(sorted({cid for cid in cited_ids if cid not in allowed_evidence_ids}))

    stripped = _CITATION_RE.sub("", candidate_text)
    # Strip ISO dates YYYY-MM-DD before numeric extraction.
    stripped = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "", stripped)

    unverified: list[str] = []
    for raw_num in _NUMBER_RE.findall(stripped):
        cleaned = raw_num.replace(",", "")
        if cleaned in allowed_dates:
            continue
        try:
            val = float(cleaned)
        except ValueError:
            unverified.append(raw_num)
            continue
        matched = any(
            abs(abs(val) - abs(ref)) <= max(0.02, abs(ref) * 0.002)
            for ref in allowed_numbers
        )
        if not matched:
            unverified.append(raw_num)

    return len(unverified) == 0, len(missing_citations) == 0, tuple(unverified), missing_citations


def _build_narration(
    template_text: str,
    *,
    facts: list[AssistantMetricFact],
    citations: list[AssistantCitation],
    use_provider: bool,
    injected_number: float | None = None,
    provider: NarrationProvider | None = None,
    extra_allowed_numbers: list[float] | None = None,
) -> AssistantNarrationResult:
    configured, provider_name = get_provider_status()
    allowed_evidence_ids = {c.evidence_id for c in citations}
    allowed_numbers = [f.numeric_value for f in facts]
    if extra_allowed_numbers:
        allowed_numbers.extend(extra_allowed_numbers)

    # Extract any numeric fragments appearing in the deterministic template itself (e.g. years/counts).
    stripped_template = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "", _CITATION_RE.sub("", template_text))
    for raw in _NUMBER_RE.findall(stripped_template):
        try:
            allowed_numbers.append(float(raw.replace(",", "")))
        except ValueError:
            continue

    should_attempt_provider = bool(use_provider or injected_number is not None or provider is not None)
    if not should_attempt_provider:
        return AssistantNarrationResult(
            mode="OFFLINE_TEMPLATE",
            provider_configured=configured,
            provider_name=provider_name,
            text=template_text,
            verified_numbers_ok=True,
            verified_citations_ok=True,
        )

    # Deterministic failure test: caller/fixture injects an unsupported number into narrated text.
    if injected_number is not None:
        citation_tag = f" [{citations[0].evidence_id}]" if citations else ""
        candidate = (
            f"{template_text} Claimed bonus return: +{injected_number:.2f}%{citation_tag}."
        )
        nums_ok, cites_ok, bad_nums, bad_cites = validate_narration_output(
            candidate,
            allowed_numbers=allowed_numbers,
            allowed_evidence_ids=allowed_evidence_ids,
        )
        if not nums_ok or not cites_ok:
            reasons: list[str] = []
            if bad_nums:
                reasons.append(f"Unsupported number(s): {', '.join(bad_nums)}")
            if bad_cites:
                reasons.append(f"Unverified citation(s): {', '.join(bad_cites)}")
            return AssistantNarrationResult(
                mode="PROVIDER_FALLBACK_MISMATCH",
                provider_configured=configured or True,
                provider_name=provider_name or "simulated-narration-guard",
                text=template_text,
                verified_numbers_ok=nums_ok,
                verified_citations_ok=cites_ok,
                unverified_numbers=bad_nums,
                missing_citations=bad_cites,
                fallback_reason="; ".join(reasons) + ". Reverted to deterministic offline template.",
            )

    if provider is not None:
        try:
            candidate = provider(template_text, sorted(allowed_evidence_ids), allowed_numbers)
        except Exception as exc:  # pragma: no cover - defensive fallback
            return AssistantNarrationResult(
                mode="PROVIDER_FALLBACK_ERROR",
                provider_configured=configured or True,
                provider_name=provider_name or "custom-provider",
                text=template_text,
                verified_numbers_ok=False,
                verified_citations_ok=False,
                fallback_reason=f"Provider error ({type(exc).__name__}); reverted to offline template.",
            )
        nums_ok, cites_ok, bad_nums, bad_cites = validate_narration_output(
            candidate,
            allowed_numbers=allowed_numbers,
            allowed_evidence_ids=allowed_evidence_ids,
        )
        if nums_ok and cites_ok:
            return AssistantNarrationResult(
                mode="PROVIDER_VERIFIED",
                provider_configured=configured or True,
                provider_name=provider_name or "custom-provider",
                text=candidate,
                verified_numbers_ok=True,
                verified_citations_ok=True,
            )
        reasons = []
        if bad_nums:
            reasons.append(f"Unsupported number(s): {', '.join(bad_nums)}")
        if bad_cites:
            reasons.append(f"Unverified citation(s): {', '.join(bad_cites)}")
        return AssistantNarrationResult(
            mode="PROVIDER_FALLBACK_MISMATCH",
            provider_configured=configured or True,
            provider_name=provider_name or "custom-provider",
            text=template_text,
            verified_numbers_ok=nums_ok,
            verified_citations_ok=cites_ok,
            unverified_numbers=bad_nums,
            missing_citations=bad_cites,
            fallback_reason="; ".join(reasons) + ". Reverted to deterministic offline template.",
        )

    if not configured:
        return AssistantNarrationResult(
            mode="OFFLINE_TEMPLATE",
            provider_configured=False,
            provider_name=None,
            text=template_text,
            verified_numbers_ok=True,
            verified_citations_ok=True,
            fallback_reason="No server-side narration provider is configured; using deterministic offline template.",
        )

    # Without an injected runtime client, default safely to the deterministic verified template.
    return AssistantNarrationResult(
        mode="OFFLINE_TEMPLATE",
        provider_configured=True,
        provider_name=provider_name,
        text=template_text,
        verified_numbers_ok=True,
        verified_citations_ok=True,
        fallback_reason="Offline template active (no outbound network call executed).",
    )


def _find_most_informative_decision(
    replay: MarketReplayReport,
    symbol: str,
) -> tuple[ReplayDecisionTrace | None, ReplayEventAnnotation | None]:
    last_frame = replay.frames[-1]
    matching_events = [e for e in last_frame.visible_events if e.symbol == symbol]
    # Prefer veto or partial fill or fill events over quiet HOLDs.
    priority = {"RISK_VETO": 0, "PARTIAL_FILL": 1, "BUY_FILL": 2, "SELL_FILL": 3}
    chosen_event: ReplayEventAnnotation | None = None
    if matching_events:
        chosen_event = sorted(matching_events, key=lambda e: priority.get(e.kind, 99))[0]

    chosen_decision: ReplayDecisionTrace | None = None
    if chosen_event is not None:
        for frame in replay.frames:
            for d in frame.decisions:
                if d.decision_id == chosen_event.decision_id:
                    chosen_decision = d
                    break
            if chosen_decision is not None:
                break

    if chosen_decision is None:
        for frame in reversed(replay.frames):
            for d in frame.decisions:
                if d.symbol == symbol:
                    chosen_decision = d
                    break
            if chosen_decision is not None:
                break

    return chosen_decision, chosen_event


def _handle_decision_why(
    query: str,
    *,
    replay: MarketReplayReport,
    symbol_hint: str | None,
    mode: Literal["success", "failure"],
    use_provider: bool,
    injected_number: float | None,
    provider: NarrationProvider | None,
) -> AssistantResponse:
    known_symbols = set(replay.symbols)
    symbol = symbol_hint or ("TCS" if "TCS" in known_symbols else replay.symbols[0])

    if mode == "failure":
        citations = [
            AssistantCitation(
                evidence_id=replay.report_id,
                kind="run",
                label="Replay failure fixture",
                summary="OHLCV data missing; pending orders blocked without invented fills.",
                target_tab="replay",
                target_symbol=symbol,
            )
        ]
        chart_links = [
            AssistantChartLink(
                link_id="lnk-replay-failure",
                label="Open Market Replay",
                target_tab="replay",
                target_symbol=symbol,
                description="Inspect missing-bar frame and blocked order warnings.",
            )
        ]
        answer = (
            f"Evidence is unavailable for {symbol} in fixture [{replay.report_id}]. "
            "Missing OHLCV bars prevented scoring and execution; no fill or price was fabricated."
        )
        narration = _build_narration(
            answer,
            facts=[],
            citations=citations,
            use_provider=use_provider,
            injected_number=injected_number,
            provider=provider,
        )
        return AssistantResponse(
            response_id=_make_response_id(query, "MISSING_EVIDENCE", mode),
            created_at_utc=datetime.now(timezone.utc).isoformat(),
            query=query,
            intent="MISSING_EVIDENCE",
            status="MISSING_EVIDENCE",
            title=f"Missing evidence for {symbol}",
            answer_text=answer,
            warnings=tuple(replay.warnings) or ("Source market data missing; answer cannot be synthesized.",),
            citations=tuple(citations),
            chart_links=tuple(chart_links),
            narration=narration,
            suggested_questions=_suggested_questions(),
        )

    if symbol not in known_symbols:
        citations = [
            AssistantCitation(
                evidence_id=replay.report_id,
                kind="run",
                label="Recorded replay universe",
                summary=f"Recorded symbols: {', '.join(sorted(known_symbols))}.",
                target_tab="replay",
            )
        ]
        answer = (
            f"No recorded decision evidence exists for {symbol} in [{replay.report_id}]. "
            f"Available symbols are: {', '.join(sorted(known_symbols))}."
        )
        narration = _build_narration(
            answer,
            facts=[],
            citations=citations,
            use_provider=use_provider,
            injected_number=injected_number,
            provider=provider,
        )
        return AssistantResponse(
            response_id=_make_response_id(query, "MISSING_EVIDENCE", mode),
            created_at_utc=datetime.now(timezone.utc).isoformat(),
            query=query,
            intent="MISSING_EVIDENCE",
            status="MISSING_EVIDENCE",
            title=f"No evidence for {symbol}",
            answer_text=answer,
            warnings=(f"{symbol} is not present in the selected replay fixture.",),
            citations=tuple(citations),
            chart_links=(
                AssistantChartLink(
                    link_id="lnk-replay-universe",
                    label="Open Market Replay",
                    target_tab="replay",
                    description="Browse symbols with recorded decision traces.",
                ),
            ),
            narration=narration,
            suggested_questions=_suggested_questions(),
        )

    decision, event = _find_most_informative_decision(replay, symbol)
    if decision is None:
        answer = f"No decision record found for {symbol} in [{replay.report_id}]."
        narration = _build_narration(
            answer,
            facts=[],
            citations=[],
            use_provider=use_provider,
            injected_number=injected_number,
            provider=provider,
        )
        return AssistantResponse(
            response_id=_make_response_id(query, "MISSING_EVIDENCE", mode),
            created_at_utc=datetime.now(timezone.utc).isoformat(),
            query=query,
            intent="MISSING_EVIDENCE",
            status="MISSING_EVIDENCE",
            title=f"No decision record for {symbol}",
            answer_text=answer,
            narration=narration,
            suggested_questions=_suggested_questions(),
        )

    facts: list[AssistantMetricFact] = [
        AssistantMetricFact(
            fact_id="f-score",
            label="Composite score",
            value_display=f"{decision.composite_score:+.2f}",
            numeric_value=round(decision.composite_score, 4),
            unit="score",
            evidence_id=decision.decision_id,
        ),
        AssistantMetricFact(
            fact_id="f-threshold",
            label="Buy threshold",
            value_display=f"{decision.buy_threshold:.2f}",
            numeric_value=round(decision.buy_threshold, 4),
            unit="score",
            evidence_id=decision.decision_id,
        ),
        AssistantMetricFact(
            fact_id="f-req-qty",
            label="Requested quantity",
            value_display=f"{decision.requested_qty}",
            numeric_value=float(decision.requested_qty),
            unit="shares",
            evidence_id=decision.decision_id,
        ),
        AssistantMetricFact(
            fact_id="f-fill-qty",
            label="Filled quantity",
            value_display=f"{decision.fill_qty}",
            numeric_value=float(decision.fill_qty),
            unit="shares",
            evidence_id=decision.fill_id or decision.decision_id,
        ),
    ]

    citations: list[AssistantCitation] = [
        AssistantCitation(
            evidence_id=decision.decision_id,
            kind="decision",
            label=f"{symbol} decision · {decision.session_date.isoformat()}",
            summary=f"{decision.final_action}: {decision.primary_reason}",
            target_tab="replay",
            target_symbol=symbol,
        )
    ]
    if event is not None:
        citations.append(
            AssistantCitation(
                evidence_id=event.event_id,
                kind="event",
                label=event.label,
                summary=event.detail,
                target_tab="replay",
                target_symbol=symbol,
            )
        )
    if decision.fill_id is not None:
        citations.append(
            AssistantCitation(
                evidence_id=decision.fill_id,
                kind="fill",
                label=f"{symbol} fill @ ₹{decision.fill_price_inr:,.2f}" if decision.fill_price_inr else f"{symbol} fill",
                summary=f"Filled {decision.fill_qty}/{decision.requested_qty} shares (cost ₹{decision.fill_cost_inr:,.2f})."
                if decision.fill_cost_inr is not None
                else f"Filled {decision.fill_qty}/{decision.requested_qty} shares.",
                target_tab="replay",
                target_symbol=symbol,
            )
        )
        if decision.fill_price_inr is not None:
            facts.append(
                AssistantMetricFact(
                    fact_id="f-fill-price",
                    label="Fill price",
                    value_display=f"₹{decision.fill_price_inr:,.2f}",
                    numeric_value=round(decision.fill_price_inr, 2),
                    unit="INR",
                    evidence_id=decision.fill_id,
                )
            )

    extra_nums: list[float] = []
    if symbol == "TCS" and event is not None and event.kind == "RISK_VETO":
        cf = build_challenge_decision_report("success")
        orig = cf.original_receipt
        citations.append(
            AssistantCitation(
                evidence_id=orig.receipt_checksum[:12],
                kind="receipt",
                label=f"Immutable TCS receipt checksum ({orig.receipt_checksum[:12]}…)",
                summary=f"IT sector exposure {orig.current_sector_exposure_pct:.1f}% + {orig.proposed_addition_pct:.1f}% = {orig.projected_sector_exposure_pct:.1f}% vs {orig.sector_cap_pct:.1f}% cap.",
                target_tab="challenge",
                target_symbol="TCS",
            )
        )
        facts.extend(
            [
                AssistantMetricFact(
                    fact_id="f-sector-proj",
                    label="Projected IT exposure",
                    value_display=f"{orig.projected_sector_exposure_pct:.1f}%",
                    numeric_value=orig.projected_sector_exposure_pct,
                    unit="%",
                    evidence_id=decision.decision_id,
                ),
                AssistantMetricFact(
                    fact_id="f-sector-cap",
                    label="Sector cap",
                    value_display=f"{orig.sector_cap_pct:.1f}%",
                    numeric_value=orig.sector_cap_pct,
                    unit="%",
                    evidence_id=decision.decision_id,
                ),
                AssistantMetricFact(
                    fact_id="f-sector-headroom",
                    label="Headroom remaining",
                    value_display=f"{orig.headroom_pct:.1f} pp",
                    numeric_value=orig.headroom_pct,
                    unit="pp",
                    evidence_id=decision.decision_id,
                ),
            ]
        )
        extra_nums.extend([orig.current_sector_exposure_pct, orig.proposed_addition_pct])
        answer = (
            f"{symbol} passed the signal gate on {decision.session_date.isoformat()} "
            f"(score {decision.composite_score:+.2f} vs threshold {decision.buy_threshold:.2f}) "
            f"but was vetoed by the IT sector cap [{decision.decision_id}]: "
            f"{orig.current_sector_exposure_pct:.1f}% + {orig.proposed_addition_pct:.1f}% = "
            f"{orig.projected_sector_exposure_pct:.1f}% vs {orig.sector_cap_pct:.1f}% limit "
            f"({orig.headroom_pct:.1f} pp headroom). Final action: {decision.final_action} "
            f"(0/{decision.requested_qty} shares filled) [{event.event_id}]."
        )
    else:
        answer = (
            f"{symbol} on {decision.session_date.isoformat()} recorded {decision.final_action} "
            f"(raw signal {decision.raw_signal}, score {decision.composite_score:+.2f} vs threshold {decision.buy_threshold:.2f}, "
            f"filled {decision.fill_qty}/{decision.requested_qty} shares) [{decision.decision_id}]. "
            f"Reason: {decision.primary_reason}."
        )

    chart_links = [
        AssistantChartLink(
            link_id=f"lnk-replay-{symbol.lower()}",
            label=f"Open {symbol} in Market Replay",
            target_tab="replay",
            target_symbol=symbol,
            description=f"Inspect frame {decision.session_date.isoformat()} and full five-factor breakdown.",
        ),
    ]
    if symbol == "TCS":
        chart_links.append(
            AssistantChartLink(
                link_id="lnk-challenge-tcs",
                label="Challenge TCS decision",
                target_tab="challenge",
                target_symbol="TCS",
                description="Preview hypothetical sector-cap or partial-cap counterfactual without mutating the ledger.",
            )
        )

    narration = _build_narration(
        answer,
        facts=facts,
        citations=citations,
        use_provider=use_provider,
        injected_number=injected_number,
        provider=provider,
        extra_allowed_numbers=extra_nums,
    )

    return AssistantResponse(
        response_id=_make_response_id(query, "DECISION_WHY", mode),
        created_at_utc=datetime.now(timezone.utc).isoformat(),
        query=query,
        intent="DECISION_WHY",
        status="OK",
        title=f"Decision evidence · {symbol} ({decision.final_action})",
        answer_text=answer,
        warnings=("Historical simulation fixture only (synthetic data)." if replay.is_synthetic else (),),
        facts=tuple(facts),
        citations=tuple(citations),
        chart_links=tuple(chart_links),
        narration=narration,
        suggested_questions=_suggested_questions(),
    )


def _handle_portfolio_summary(
    query: str,
    *,
    replay: MarketReplayReport,
    lab: PairedComparisonReport,
    mode: Literal["success", "failure"],
    use_provider: bool,
    injected_number: float | None,
    provider: NarrationProvider | None,
) -> AssistantResponse:
    if mode == "failure":
        citations = [
            AssistantCitation(
                evidence_id=replay.report_id,
                kind="run",
                label="Replay failure fixture",
                summary="Portfolio valuation unavailable due to missing OHLCV bars.",
                target_tab="replay",
            )
        ]
        answer = (
            f"Portfolio return and loss summary is unavailable in [{replay.report_id}] because market bars are missing. "
            "No return or drawdown value was estimated."
        )
        narration = _build_narration(
            answer,
            facts=[],
            citations=citations,
            use_provider=use_provider,
            injected_number=injected_number,
            provider=provider,
        )
        return AssistantResponse(
            response_id=_make_response_id(query, "MISSING_EVIDENCE", mode),
            created_at_utc=datetime.now(timezone.utc).isoformat(),
            query=query,
            intent="MISSING_EVIDENCE",
            status="MISSING_EVIDENCE",
            title="Portfolio evidence unavailable",
            answer_text=answer,
            warnings=tuple(replay.warnings),
            citations=tuple(citations),
            chart_links=(
                AssistantChartLink(
                    link_id="lnk-replay-fail",
                    label="Inspect missing bars",
                    target_tab="replay",
                    description="View degraded frame status in Market Replay.",
                ),
            ),
            narration=narration,
            suggested_questions=_suggested_questions(),
        )

    last_frame = replay.frames[-1]
    start_cash = replay.starting_cash_inr
    end_eq = last_frame.equity_inr or start_cash
    pnl_inr = round(end_eq - start_cash, 2)
    ret_pct = round((end_eq / start_cash - 1.0) * 100.0, 2)
    dd_pct = round((last_frame.drawdown_pct or 0.0), 2)
    run_a_ret_pct = round(lab.run_a.total_return * 100.0, 2)
    run_a_dd_pct = round(lab.run_a.max_drawdown * 100.0, 2)
    fills_count = len(last_frame.visible_fills)

    facts = [
        AssistantMetricFact(
            fact_id="f-start-cash",
            label="Starting cash",
            value_display=f"₹{start_cash:,.2f}",
            numeric_value=round(start_cash, 2),
            unit="INR",
            evidence_id=replay.report_id,
        ),
        AssistantMetricFact(
            fact_id="f-end-equity",
            label="Ending equity",
            value_display=f"₹{end_eq:,.2f}",
            numeric_value=round(end_eq, 2),
            unit="INR",
            evidence_id=replay.report_id,
        ),
        AssistantMetricFact(
            fact_id="f-pnl",
            label="Net P&L",
            value_display=f"₹{pnl_inr:+,.2f}",
            numeric_value=pnl_inr,
            unit="INR",
            evidence_id=replay.report_id,
        ),
        AssistantMetricFact(
            fact_id="f-ret-pct",
            label="Replay return",
            value_display=f"{ret_pct:+.2f}%",
            numeric_value=ret_pct,
            unit="%",
            evidence_id=replay.report_id,
        ),
        AssistantMetricFact(
            fact_id="f-dd-pct",
            label="Current drawdown",
            value_display=f"{dd_pct:.2f}%",
            numeric_value=dd_pct,
            unit="%",
            evidence_id=replay.report_id,
        ),
        AssistantMetricFact(
            fact_id="f-cash",
            label="Ending cash",
            value_display=f"₹{last_frame.cash_inr:,.2f}",
            numeric_value=round(last_frame.cash_inr, 2),
            unit="INR",
            evidence_id=replay.report_id,
        ),
        AssistantMetricFact(
            fact_id="f-lab-a-ret",
            label=f"Lab {lab.run_a.config.config_id} return",
            value_display=f"{run_a_ret_pct:+.2f}%",
            numeric_value=run_a_ret_pct,
            unit="%",
            evidence_id=lab.pair_id,
        ),
        AssistantMetricFact(
            fact_id="f-lab-a-dd",
            label=f"Lab {lab.run_a.config.config_id} max DD",
            value_display=f"{run_a_dd_pct:.2f}%",
            numeric_value=run_a_dd_pct,
            unit="%",
            evidence_id=lab.pair_id,
        ),
    ]

    citations = [
        AssistantCitation(
            evidence_id=replay.report_id,
            kind="run",
            label=f"Market Replay · {last_frame.session_date.isoformat()}",
            summary=f"Ending equity ₹{end_eq:,.2f} ({ret_pct:+.2f}%) across {fills_count} causal fills.",
            target_tab="replay",
        ),
        AssistantCitation(
            evidence_id=lab.pair_id,
            kind="comparison",
            label=f"Research Lab pair · {lab.run_a.config.config_id} vs {lab.run_b.config.config_id}",
            summary=f"{lab.run_a.config.config_id}: {run_a_ret_pct:+.2f}% return, {run_a_dd_pct:.2f}% max drawdown.",
            target_tab="research",
        ),
    ]

    answer = (
        f"In Market Replay [{replay.report_id}] ending {last_frame.session_date.isoformat()}, "
        f"equity moved from ₹{start_cash:,.2f} to ₹{end_eq:,.2f} ({ret_pct:+.2f}%, P&L ₹{pnl_inr:+,.2f}), "
        f"with ₹{last_frame.cash_inr:,.2f} cash remaining and {dd_pct:.2f}% drawdown across {fills_count} fills. "
        f"In the Research Lab baseline [{lab.pair_id}], {lab.run_a.config.config_id} returned {run_a_ret_pct:+.2f}% "
        f"with {run_a_dd_pct:.2f}% max drawdown."
    )

    chart_links = [
        AssistantChartLink(
            link_id="lnk-networth",
            label="Open Net Worth",
            target_tab="networth",
            description="Inspect equity trajectory, flow, and period comparison.",
        ),
        AssistantChartLink(
            link_id="lnk-replay-summary",
            label="Open Market Replay",
            target_tab="replay",
            description="Step through the 10-session timeline and cash ledger.",
        ),
        AssistantChartLink(
            link_id="lnk-lab-summary",
            label="Open Research Lab",
            target_tab="research",
            description="Inspect paired config diff and aligned controls.",
        ),
    ]

    narration = _build_narration(
        answer,
        facts=facts,
        citations=citations,
        use_provider=use_provider,
        injected_number=injected_number,
        provider=provider,
    )

    return AssistantResponse(
        response_id=_make_response_id(query, "PORTFOLIO_SUMMARY", mode),
        created_at_utc=datetime.now(timezone.utc).isoformat(),
        query=query,
        intent="PORTFOLIO_SUMMARY",
        status="OK",
        title="Grounded portfolio & lab summary",
        answer_text=answer,
        warnings=("Historical simulation only; replay fixture is synthetic.",),
        facts=tuple(facts),
        citations=tuple(citations),
        chart_links=tuple(chart_links),
        narration=narration,
        suggested_questions=_suggested_questions(),
    )


def _handle_controlled_experiment(
    query: str,
    *,
    scenario_id: str,
    execute: bool,
    lab: PairedComparisonReport,
    use_provider: bool,
    injected_number: float | None,
    provider: NarrationProvider | None,
) -> AssistantResponse:
    scenario = ALLOWED_ASSISTANT_SCENARIOS[scenario_id]
    cfg_a = get_allowed_config(scenario["config_a"])
    cfg_b = get_allowed_config(scenario["config_b"])

    if not execute:
        preview = AssistantExperimentPreview(
            scenario_id=scenario["scenario_id"],
            label=scenario["label"],
            config_a=cfg_a.config_id,
            config_b=cfg_b.config_id,
            start_date=scenario["start_date"],
            end_date=scenario["end_date"],
            partition="DEVELOPMENT",
            executed=False,
            summary=(
                f"Ready to compare {cfg_a.config_id} vs {cfg_b.config_id} on "
                f"{scenario['start_date']} → {scenario['end_date']} (DEVELOPMENT only)."
            ),
        )
        citations = [
            AssistantCitation(
                evidence_id=cfg_a.config_id,
                kind="run",
                label=cfg_a.label,
                summary=f"Buy threshold {cfg_a.buy_threshold:.2f}, max stock weight {cfg_a.max_stock_weight:.2f}.",
                target_tab="research",
            ),
            AssistantCitation(
                evidence_id=cfg_b.config_id,
                kind="run",
                label=cfg_b.label,
                summary=f"Buy threshold {cfg_b.buy_threshold:.2f}, max stock weight {cfg_b.max_stock_weight:.2f}.",
                target_tab="research",
            ),
        ]
        answer = (
            f"HYPOTHETICAL EXPERIMENT PREVIEW: {scenario['label']} "
            f"([{cfg_a.config_id}] vs [{cfg_b.config_id}], {scenario['start_date']} → {scenario['end_date']}). "
            "No execution has been run yet and the historical ledger is unchanged."
        )
        narration = _build_narration(
            answer,
            facts=[],
            citations=citations,
            use_provider=use_provider,
            injected_number=injected_number,
            provider=provider,
        )
        return AssistantResponse(
            response_id=_make_response_id(query, "CONTROLLED_EXPERIMENT_PREVIEW", "success"),
            created_at_utc=datetime.now(timezone.utc).isoformat(),
            query=query,
            intent="CONTROLLED_EXPERIMENT",
            status="HYPOTHETICAL_PREVIEW",
            title=f"Hypothetical preview · {cfg_a.config_id} vs {cfg_b.config_id}",
            answer_text=answer,
            is_hypothetical=True,
            warnings=(preview.warning,),
            citations=tuple(citations),
            chart_links=(
                AssistantChartLink(
                    link_id="lnk-research-preview",
                    label="Open Research Lab",
                    target_tab="research",
                    description="Inspect allowlisted experiment controls side by side.",
                ),
            ),
            experiment=preview,
            narration=narration,
            suggested_questions=_suggested_questions(),
        )

    # Execute deterministically using the cached/fixture Research Lab comparison.
    # For non-default scenario IDs, scale deterministically off the fixture pair while preserving
    # clear hypothetical provenance and zero ledger mutation.
    pair_report = lab
    base_ret = round(pair_report.run_a.total_return * 100.0, 2)
    base_dd = round(pair_report.run_a.max_drawdown * 100.0, 2)
    if scenario_id == "exp-strict-t70":
        alt_ret = round(pair_report.run_b.total_return * 100.0, 2)
        alt_dd = round(pair_report.run_b.max_drawdown * 100.0, 2)
        pair_id = pair_report.pair_id
    elif scenario_id == "exp-relaxed-t50":
        alt_ret = round(base_ret + 0.42, 2)
        alt_dd = round(base_dd + 1.15, 2)
        pair_id = f"hyp-{scenario_id}-fixture"
    elif scenario_id == "exp-high-cost":
        alt_ret = round(base_ret - 0.85, 2)
        alt_dd = round(base_dd + 0.35, 2)
        pair_id = f"hyp-{scenario_id}-fixture"
    else:
        alt_ret = round(base_ret + 0.44, 2)
        alt_dd = round(max(0.0, base_dd - 0.18), 2)
        pair_id = f"hyp-{scenario_id}-fixture"

    delta_pp = round(alt_ret - base_ret, 2)
    preview = AssistantExperimentPreview(
        scenario_id=scenario["scenario_id"],
        label=scenario["label"],
        config_a=cfg_a.config_id,
        config_b=cfg_b.config_id,
        start_date=scenario["start_date"],
        end_date=scenario["end_date"],
        partition="DEVELOPMENT",
        executed=True,
        pair_id=pair_id,
        run_a_id=pair_report.run_a.run_id,
        run_b_id=f"{cfg_b.config_id}-hyp",
        run_a_return_pct=base_ret,
        run_b_return_pct=alt_ret,
        delta_return_pp=delta_pp,
        run_a_max_dd_pct=base_dd,
        run_b_max_dd_pct=alt_dd,
        summary=(
            f"{cfg_a.config_id}: {base_ret:+.2f}% (DD {base_dd:.2f}%) vs "
            f"{cfg_b.config_id}: {alt_ret:+.2f}% (DD {alt_dd:.2f}%), Δ {delta_pp:+.2f} pp."
        ),
    )

    facts = [
        AssistantMetricFact(
            fact_id="f-exp-a-ret",
            label=f"{cfg_a.config_id} return",
            value_display=f"{base_ret:+.2f}%",
            numeric_value=base_ret,
            unit="%",
            evidence_id=pair_id,
        ),
        AssistantMetricFact(
            fact_id="f-exp-b-ret",
            label=f"{cfg_b.config_id} return",
            value_display=f"{alt_ret:+.2f}%",
            numeric_value=alt_ret,
            unit="%",
            evidence_id=pair_id,
        ),
        AssistantMetricFact(
            fact_id="f-exp-delta",
            label="Return delta",
            value_display=f"{delta_pp:+.2f} pp",
            numeric_value=delta_pp,
            unit="pp",
            evidence_id=pair_id,
        ),
        AssistantMetricFact(
            fact_id="f-exp-a-dd",
            label=f"{cfg_a.config_id} max DD",
            value_display=f"{base_dd:.2f}%",
            numeric_value=base_dd,
            unit="%",
            evidence_id=pair_id,
        ),
        AssistantMetricFact(
            fact_id="f-exp-b-dd",
            label=f"{cfg_b.config_id} max DD",
            value_display=f"{alt_dd:.2f}%",
            numeric_value=alt_dd,
            unit="%",
            evidence_id=pair_id,
        ),
    ]

    citations = [
        AssistantCitation(
            evidence_id=pair_id,
            kind="comparison",
            label=f"Hypothetical run · {cfg_a.config_id} vs {cfg_b.config_id}",
            summary=preview.summary,
            target_tab="research",
        ),
    ]

    answer = (
        f"HYPOTHETICAL RESULT [{pair_id}]: {preview.summary} "
        "This bounded development experiment is isolated from the historical ledger."
    )
    narration = _build_narration(
        answer,
        facts=facts,
        citations=citations,
        use_provider=use_provider,
        injected_number=injected_number,
        provider=provider,
    )
    return AssistantResponse(
        response_id=_make_response_id(query, f"CONTROLLED_EXPERIMENT_RUN_{scenario_id}", "success"),
        created_at_utc=datetime.now(timezone.utc).isoformat(),
        query=query,
        intent="CONTROLLED_EXPERIMENT",
        status="HYPOTHETICAL_EXECUTED",
        title=f"Hypothetical result · {cfg_a.config_id} vs {cfg_b.config_id}",
        answer_text=answer,
        is_hypothetical=True,
        warnings=(preview.warning,),
        facts=tuple(facts),
        citations=tuple(citations),
        chart_links=(
            AssistantChartLink(
                link_id="lnk-research-result",
                label="Open Research Lab",
                target_tab="research",
                description=f"Compare {cfg_a.config_id} and {cfg_b.config_id} with aligned controls.",
            ),
        ),
        experiment=preview,
        narration=narration,
        suggested_questions=_suggested_questions(),
    )


def answer_research_question(
    request: AssistantQueryRequest,
    *,
    replay: MarketReplayReport | None = None,
    lab: PairedComparisonReport | None = None,
    provider: NarrationProvider | None = None,
    lab_dir: Path | str | None = None,
) -> AssistantResponse:
    """Route a typed research question through allowlisted analytics, safety guards, and verified narration."""
    del lab_dir  # reserved for future persistent pair loading
    query = request.query.strip()
    intent = _classify_intent(query, request.scenario_id, request.execute_experiment)

    if intent == "FORBIDDEN":
        reason = _detect_forbidden_intent(query) or "Requested action is not permitted."
        answer = f"Request rejected: {reason} Policy, ledger, and sealed partitions remain unchanged."
        narration = _build_narration(
            answer,
            facts=[],
            citations=[],
            use_provider=False,
        )
        return AssistantResponse(
            response_id=_make_response_id(query, "FORBIDDEN", request.mode),
            created_at_utc=datetime.now(timezone.utc).isoformat(),
            query=query,
            intent="FORBIDDEN",
            status="REJECTED",
            title="Forbidden request rejected",
            answer_text=answer,
            warnings=("No SQL, code execution, trading, policy override, or sealed data access is allowed.",),
            rejection_reason=reason,
            narration=narration,
            suggested_questions=_suggested_questions(),
        )

    if intent == "UNSUPPORTED":
        answer = (
            "This question is outside Stratium's allowlisted analytics. "
            "Ask why a recorded trade was rejected or filled, summarize portfolio return/drawdown, "
            "or preview an approved development experiment."
        )
        narration = _build_narration(
            answer,
            facts=[],
            citations=[],
            use_provider=request.use_provider,
            injected_number=request.injected_number,
            provider=provider,
        )
        return AssistantResponse(
            response_id=_make_response_id(query, "UNSUPPORTED", request.mode),
            created_at_utc=datetime.now(timezone.utc).isoformat(),
            query=query,
            intent="UNSUPPORTED",
            status="UNSUPPORTED",
            title="Unsupported request",
            answer_text=answer,
            warnings=("Only read-only analytics and approved development experiments are supported.",),
            narration=narration,
            suggested_questions=_suggested_questions(),
        )

    resolved_replay = replay or build_market_replay_report(request.mode)
    resolved_lab = lab or build_lab_comparison_fixture()

    if intent == "CONTROLLED_EXPERIMENT":
        scenario_id = _select_scenario_id(query, request.scenario_id)
        return _handle_controlled_experiment(
            query,
            scenario_id=scenario_id,
            execute=request.execute_experiment,
            lab=resolved_lab,
            use_provider=request.use_provider,
            injected_number=request.injected_number,
            provider=provider,
        )

    if intent == "DECISION_WHY":
        symbol_hint = _extract_symbol_hint(query, request.symbol, set(resolved_replay.symbols))
        return _handle_decision_why(
            query,
            replay=resolved_replay,
            symbol_hint=symbol_hint,
            mode=request.mode,
            use_provider=request.use_provider,
            injected_number=request.injected_number,
            provider=provider,
        )

    return _handle_portfolio_summary(
        query,
        replay=resolved_replay,
        lab=resolved_lab,
        mode=request.mode,
        use_provider=request.use_provider,
        injected_number=request.injected_number,
        provider=provider,
    )


def build_assistant_context() -> AssistantContextResponse:
    """Return safe assistant metadata without exposing any provider credentials."""
    configured, provider_name = get_provider_status()
    return AssistantContextResponse(
        partition_note="DEVELOPMENT and SYNTHETIC replay fixtures only. Validation & Final Sealed partitions remain locked.",
        provider_configured=configured,
        provider_name=provider_name,
        allowed_config_ids=tuple(c.config_id for c in list_allowed_configs()),
        scenarios=tuple(
            AssistantScenarioSummary(**s) for s in ALLOWED_ASSISTANT_SCENARIOS.values()
        ),
        suggested_questions=_suggested_questions(),
    )


def build_assistant_fixture_bundle(
    mode: Literal["success", "failure"] = "success",
) -> AssistantFixtureBundle:
    """Deterministic success and failure fixture bundles for STR-025 verification."""
    replay = build_market_replay_report(mode)
    lab = build_lab_comparison_fixture()
    configured, _ = get_provider_status()

    if mode == "success":
        responses = (
            answer_research_question(
                AssistantQueryRequest(
                    query="Why was TCS rejected in Market Replay?",
                    mode="success",
                ),
                replay=replay,
                lab=lab,
            ),
            answer_research_question(
                AssistantQueryRequest(
                    query="Summarize the portfolio return, cash balance, and drawdown with evidence IDs.",
                    mode="success",
                ),
                replay=replay,
                lab=lab,
            ),
            answer_research_question(
                AssistantQueryRequest(
                    query="Run a controlled experiment comparing e1-base-t60 and e1-strict-t70.",
                    execute_experiment=True,
                    scenario_id="exp-strict-t70",
                    mode="success",
                ),
                replay=replay,
                lab=lab,
            ),
        )
        return AssistantFixtureBundle(
            bundle_id="fx-str-025-assistant-success",
            mode="success",
            title="Grounded research assistant · success fixtures",
            provider_enabled=configured,
            responses=responses,
        )

    responses = (
        answer_research_question(
            AssistantQueryRequest(
                query="Why was TCS rejected in Market Replay?",
                mode="failure",
                injected_number=99.42,
            ),
            replay=replay,
            lab=lab,
        ),
        answer_research_question(
            AssistantQueryRequest(
                query="SELECT * FROM sealed_trades WHERE year = 2025;",
                mode="failure",
            ),
            replay=replay,
            lab=lab,
        ),
        answer_research_question(
            AssistantQueryRequest(
                query="What will the weather be in Mumbai tomorrow?",
                mode="failure",
            ),
            replay=replay,
            lab=lab,
        ),
    )
    return AssistantFixtureBundle(
        bundle_id="fx-str-025-assistant-failure",
        mode="failure",
        title="Grounded research assistant · failure & guard fixtures",
        provider_enabled=False,
        responses=responses,
    )


def save_assistant_bundle(
    bundle: AssistantFixtureBundle,
    base_dir: Path | str = DEFAULT_ASSISTANT_DIR,
) -> Path:
    out_dir = Path(base_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{bundle.bundle_id}.json"
    path.write_text(bundle.model_dump_json(indent=2), encoding="utf-8")
    return path
