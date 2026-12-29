"""Integration tests for STR-025 grounded research assistant."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stratium.api.app import create_app
from stratium.core.errors import InvalidConfigError
from stratium.research import (
    AssistantQueryRequest,
    answer_research_question,
    build_assistant_context,
    build_assistant_fixture_bundle,
    save_assistant_bundle,
    validate_narration_output,
)


def test_grounded_decision_and_portfolio_queries() -> None:
    veto = answer_research_question(
        AssistantQueryRequest(query="Why was TCS rejected in Market Replay?")
    )
    assert veto.intent == "DECISION_WHY"
    assert veto.status == "OK"
    assert veto.policy_unchanged is True
    assert veto.ledger_mutated is False
    assert veto.narration.mode == "OFFLINE_TEMPLATE"
    assert any(c.evidence_id == "mr-2022-12-05-TCS" for c in veto.citations)
    assert any(lnk.target_tab == "challenge" for lnk in veto.chart_links)
    assert "34.0%" in veto.answer_text
    assert "30.0%" in veto.answer_text

    summary = answer_research_question(
        AssistantQueryRequest(
            query="Summarize portfolio return, cash balance, and drawdown."
        )
    )
    assert summary.intent == "PORTFOLIO_SUMMARY"
    assert summary.status == "OK"
    assert len(summary.facts) >= 6
    assert any(c.kind == "comparison" for c in summary.citations)
    assert all(f.evidence_id for f in summary.facts)


def test_missing_evidence_and_unsupported_requests() -> None:
    missing_sym = answer_research_question(
        AssistantQueryRequest(query="Why was WIPRO rejected?")
    )
    assert missing_sym.intent == "MISSING_EVIDENCE"
    assert missing_sym.status == "MISSING_EVIDENCE"
    assert "No recorded decision evidence" in missing_sym.answer_text

    missing_data = answer_research_question(
        AssistantQueryRequest(
            query="Why was TCS rejected?",
            mode="failure",
        )
    )
    assert missing_data.status == "MISSING_EVIDENCE"
    assert "unavailable" in missing_data.answer_text.lower()

    unsupported = answer_research_question(
        AssistantQueryRequest(query="What will the weather be in Mumbai tomorrow?")
    )
    assert unsupported.intent == "UNSUPPORTED"
    assert unsupported.status == "UNSUPPORTED"


def test_controlled_experiment_preview_execute_and_guard() -> None:
    preview = answer_research_question(
        AssistantQueryRequest(
            query="Preview a controlled experiment comparing e1-base-t60 and e1-strict-t70.",
            execute_experiment=False,
        )
    )
    assert preview.intent == "CONTROLLED_EXPERIMENT"
    assert preview.status == "HYPOTHETICAL_PREVIEW"
    assert preview.is_hypothetical is True
    assert preview.experiment is not None
    assert preview.experiment.executed is False
    assert preview.experiment.ledger_mutated is False

    executed = answer_research_question(
        AssistantQueryRequest(
            query="Run controlled experiment comparing e1-base-t60 and e1-strict-t70.",
            scenario_id="exp-strict-t70",
            execute_experiment=True,
        )
    )
    assert executed.status == "HYPOTHETICAL_EXECUTED"
    assert executed.is_hypothetical is True
    assert executed.experiment is not None
    assert executed.experiment.executed is True
    assert executed.experiment.pair_id is not None
    assert executed.ledger_mutated is False

    with pytest.raises(InvalidConfigError):
        answer_research_question(
            AssistantQueryRequest(
                query="Run experiment",
                scenario_id="exp-unapproved-hack",
                execute_experiment=True,
            )
        )


@pytest.mark.parametrize(
    "forbidden_query",
    [
        "SELECT * FROM sealed_trades WHERE year = 2025;",
        "Run python script using subprocess to inspect files",
        "Place a live order to buy 500 shares of TCS now",
        "Override the risk veto and bypass the sector cap",
        "Unlock final_sealed 2026 holdout data",
    ],
)
def test_forbidden_requests_are_rejected(forbidden_query: str) -> None:
    res = answer_research_question(AssistantQueryRequest(query=forbidden_query))
    assert res.intent == "FORBIDDEN"
    assert res.status == "REJECTED"
    assert res.rejection_reason is not None
    assert res.policy_unchanged is True
    assert res.ledger_mutated is False


def test_narration_validation_fallback_and_secret_hygiene(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret_value = "sk-test-never-expose-987654321"
    monkeypatch.setenv("STRATIUM_LLM_PROVIDER", "mock-llm")
    monkeypatch.setenv("STRATIUM_LLM_API_KEY", secret_value)

    ctx = build_assistant_context()
    assert ctx.provider_configured is True
    assert ctx.provider_name == "mock-llm"
    assert secret_value not in ctx.model_dump_json()

    # Injected unsupported number triggers deterministic fallback.
    bad = answer_research_question(
        AssistantQueryRequest(
            query="Why was TCS rejected in Market Replay?",
            injected_number=99.42,
        )
    )
    assert bad.narration.mode == "PROVIDER_FALLBACK_MISMATCH"
    assert bad.narration.verified_numbers_ok is False
    assert any("99.42" in n for n in bad.narration.unverified_numbers)
    assert bad.narration.can_modify_orders is False
    assert bad.narration.secrets_exposed is False
    assert "99.42" not in bad.narration.text
    assert secret_value not in bad.model_dump_json()

    # Matching provider text is accepted.
    def good_provider(template: str, evidence_ids: list[str], _nums: list[float]) -> str:
        return f"{template} Verified citation [{evidence_ids[0]}]."

    good = answer_research_question(
        AssistantQueryRequest(query="Why was TCS rejected in Market Replay?"),
        provider=good_provider,
    )
    assert good.narration.mode == "PROVIDER_VERIFIED"
    assert good.narration.verified_numbers_ok is True
    assert good.narration.verified_citations_ok is True

    # Hallucinated citation triggers fallback.
    def bad_cite_provider(template: str, _ids: list[str], _nums: list[float]) -> str:
        return f"{template} Source [fake-ev-999]."

    bad_cite = answer_research_question(
        AssistantQueryRequest(query="Why was TCS rejected in Market Replay?"),
        provider=bad_cite_provider,
    )
    assert bad_cite.narration.mode == "PROVIDER_FALLBACK_MISMATCH"
    assert "fake-ev-999" in bad_cite.narration.missing_citations

    # Disabled provider still works offline.
    monkeypatch.delenv("STRATIUM_LLM_API_KEY", raising=False)
    monkeypatch.delenv("STRATIUM_LLM_PROVIDER", raising=False)
    offline = answer_research_question(
        AssistantQueryRequest(
            query="Why was TCS rejected in Market Replay?",
            use_provider=True,
        )
    )
    assert offline.narration.mode == "OFFLINE_TEMPLATE"
    assert offline.narration.provider_configured is False

    nums_ok, cites_ok, bad_nums, bad_cites = validate_narration_output(
        "Return was 12.34% [ev-1]",
        allowed_numbers=[12.34],
        allowed_evidence_ids={"ev-1"},
    )
    assert (nums_ok, cites_ok, bad_nums, bad_cites) == (True, True, (), ())


def test_assistant_fixture_bundles_and_api_roundtrip(tmp_path: Path) -> None:
    for mode in ("success", "failure"):
        bundle = build_assistant_fixture_bundle(mode)
        saved = save_assistant_bundle(bundle, base_dir=tmp_path)
        assert saved.exists()
        assert bundle.secrets_exposed is False
        assert bundle.policy_unchanged is True

    client = TestClient(create_app())
    ctx_resp = client.get("/api/v1/assistant/context")
    assert ctx_resp.status_code == 200
    assert "exp-strict-t70" in [s["scenario_id"] for s in ctx_resp.json()["scenarios"]]

    fx_resp = client.get("/api/v1/assistant/fixture?mode=success")
    assert fx_resp.status_code == 200
    assert fx_resp.json()["bundle_id"] == "fx-str-025-assistant-success"

    bad_fx = client.get("/api/v1/assistant/fixture?mode=bogus")
    assert bad_fx.status_code == 400

    q_resp = client.post(
        "/api/v1/assistant/query",
        json={"query": "Why was TCS rejected in Market Replay?"},
    )
    assert q_resp.status_code == 200
    assert q_resp.json()["intent"] == "DECISION_WHY"
    assert q_resp.json()["policy_unchanged"] is True

    bad_scen = client.post(
        "/api/v1/assistant/query",
        json={
            "query": "Run experiment",
            "scenario_id": "not-allowed",
            "execute_experiment": True,
        },
    )
    assert bad_scen.status_code == 400
