"""Unit tests for the YojanaMitra agent, fallback extractor, and tool handlers."""

from __future__ import annotations

from core.agent import YojanaMitraAgent, extract_profile_fallback
from core.i18n import detect_language
from core.profile import EligibilityStatus, UserProfile


def test_detect_language_hindi_hinglish_english() -> None:
    assert detect_language("मैं 19 साल की लड़की हूँ") == "hi"
    assert detect_language("Main 19 saal ki ladki hoon, UP se") == "hi"
    assert detect_language("I am a 42 year old farmer from Bihar") == "en"


def test_extract_profile_fallback_hinglish_student() -> None:
    text = "Main 19 saal ki ladki hoon, UP se, SC category, student hoon aur income 2 lakh hai."
    extracted = extract_profile_fallback(text)
    assert extracted["age"] == 19
    assert extracted["gender"] == "female"
    assert extracted["state"] == "Uttar Pradesh"
    assert extracted["category"] == "sc"
    assert extracted["is_student"] is True
    assert extracted["annual_income"] == 200000.0


def test_extract_profile_fallback_farmer_english() -> None:
    text = "I am a 42 year old farmer from Bihar. I own agricultural land, have a bank account, BPL card, and I do not pay income tax."
    extracted = extract_profile_fallback(text)
    assert extracted["age"] == 42
    assert extracted["occupation"] == "farmer"
    assert extracted["state"] == "Bihar"
    assert extracted["owns_agricultural_land"] is True
    assert extracted["has_bank_account"] is True
    assert extracted["is_bpl"] is True
    assert extracted["is_income_tax_payer"] is False


def test_agent_execute_tools_update_and_check() -> None:
    agent = YojanaMitraAgent()
    profile = UserProfile()

    res, updated, evals = agent.execute_tool(
        "update_profile",
        {"occupation": "farmer", "owns_agricultural_land": True, "is_income_tax_payer": False},
        profile,
    )
    assert res["status"] == "updated"
    assert updated.occupation == "farmer"

    check_res, _, evals2 = agent.execute_tool("check_eligibility", {}, updated)
    assert check_res["eligible_count"] >= 1
    assert len(check_res["next_questions_fields"]) <= 2
    by_id = {e.scheme_id: e for e in evals2}
    assert by_id["pm_kisan"].status == EligibilityStatus.ELIGIBLE


def test_agent_execute_tool_get_scheme_details() -> None:
    agent = YojanaMitraAgent()
    res, _, _ = agent.execute_tool("get_scheme_details", {"scheme_id": "pm_kisan"}, UserProfile())
    assert res["id"] == "pm_kisan"
    assert len(res["required_documents"]) >= 1

    err_res, _, _ = agent.execute_tool("get_scheme_details", {"scheme_id": "nonexistent"}, UserProfile())
    assert "error" in err_res


def test_agent_execute_tool_update_profile_invalid_values() -> None:
    agent = YojanaMitraAgent()
    base = UserProfile(age=30, state="Bihar")
    for bad in ({"age": 999}, {"annual_income": -500}, {"category": "martian"}):
        res, updated, _ = agent.execute_tool("update_profile", bad, base)
        assert res["status"] == "validation_error"
        assert updated == base  # existing valid profile preserved


def test_agent_respond_offline_fallback() -> None:
    agent = YojanaMitraAgent()
    # Force offline mode for deterministic test
    agent.client = None
    reply, updated, evals = agent.respond(
        "Main 19 saal ki ladki hoon, UP se, SC, student hoon, income 2 lakh",
        history=[],
        profile=UserProfile(),
    )
    assert updated.age == 19
    assert updated.category == "sc"
    assert len(evals) >= 15
    assert "अस्वीकरण" in reply or "Disclaimer" in reply


def test_agent_asks_for_missing_state_and_income_instead_of_guessing() -> None:
    agent = YojanaMitraAgent()
    agent.client = None
    reply, updated, _ = agent.respond(
        "I am a 19 year old student",
        history=[],
        profile=UserProfile(),
        lang="en",
    )
    assert updated.state is None
    assert updated.annual_income is None
    assert "state" in reply.lower()
    assert "annual household income" in reply.lower()


def test_gemini_tools_declaration_schema() -> None:
    agent = YojanaMitraAgent()
    tool_obj = agent._build_gemini_tools()
    names = {fd.name for fd in tool_obj.function_declarations}
    assert {
        "update_profile",
        "check_eligibility",
        "get_scheme_details",
        "search_schemes_rag",
        "optimize_benefits",
        "generate_form_pdf",
    }.issubset(names)


def test_gemini_fallback_429_503_timeout() -> None:
    from unittest.mock import MagicMock

    agent = YojanaMitraAgent()
    for err_msg, expected_en, expected_hi in [
        ("429 RESOURCE_EXHAUSTED quota exceeded", "429", "429"),
        ("503 Service Unavailable", "503", "503"),
        ("Request timed out after 30s", "timed out", "timeout"),
    ]:
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = RuntimeError(err_msg)
        agent.client = mock_client

        reply_en, prof_en, _ = agent.respond("I am 30 year old farmer from Bihar", [], UserProfile(), lang="en")
        assert expected_en in reply_en.lower()
        assert prof_en.age == 30

        reply_hi, _, _ = agent.respond("मैं 30 साल का किसान हूँ बिहार से", [], UserProfile(), lang="hi")
        assert expected_hi in reply_hi.lower()


def test_gemini_function_calling_loop() -> None:
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    agent = YojanaMitraAgent()
    fc = SimpleNamespace(name="update_profile", args={"age": 25, "state": "Bihar", "occupation": "farmer"})
    first_resp = SimpleNamespace(
        function_calls=[fc],
        candidates=[SimpleNamespace(content=SimpleNamespace(role="model", parts=[]))],
        text=None,
    )
    second_resp = SimpleNamespace(
        function_calls=[],
        candidates=[],
        text="Aap Bihar ke kisan hain. Final eligibility official portal tay karega.",
    )
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = [first_resp, second_resp]
    agent.client = mock_client

    reply, updated, evals = agent.respond("25yo farmer from Bihar", [], UserProfile(), lang="en")
    assert updated.age == 25
    assert updated.state == "Bihar"
    assert updated.occupation == "farmer"
    assert len(evals) >= 15
    assert "official portal" in reply.lower()
