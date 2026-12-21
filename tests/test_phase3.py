"""Unit tests for Phase 3: structured gap calculation, follow-up prioritisation, verification flags, and confidence."""

from __future__ import annotations

from core.agent import YojanaMitraAgent
from core.eligibility import (
    evaluate_rule,
    evaluate_scheme,
    load_schemes,
    rank_missing_fields_detailed,
)
from core.profile import (
    ConfidenceLevel,
    EligibilityRule,
    EligibilityStatus,
    Operator,
    UserProfile,
)


def test_numeric_gap_over_limit_lte() -> None:
    rule = EligibilityRule(
        field="annual_income",
        operator=Operator.LTE,
        value=250000,
        label_en="Annual income <= 2.5L",
        label_hi="वार्षिक आय <= 2.5 लाख",
    )
    res = evaluate_rule(rule, UserProfile(annual_income=280000))
    assert res.status == "fail"
    assert res.gap == 30000.0
    assert res.gap_direction == "over"
    assert res.actual_value == 280000
    assert res.expected_value == 250000
    assert "30,000" in (res.change_hint_en or "")
    assert "30,000" in (res.change_hint_hi or "")


def test_numeric_gap_under_minimum_gte() -> None:
    rule = EligibilityRule(
        field="age",
        operator=Operator.GTE,
        value=60,
        label_en="Age >= 60",
        label_hi="आयु >= 60",
    )
    res = evaluate_rule(rule, UserProfile(age=54))
    assert res.status == "fail"
    assert res.gap == 6.0
    assert res.gap_direction == "under"
    assert "6" in (res.change_hint_en or "")


def test_non_numeric_fail_has_no_numeric_gap() -> None:
    rule = EligibilityRule(
        field="occupation",
        operator=Operator.IN,
        value=["farmer"],
        label_en="Must be a farmer",
        label_hi="किसान होना चाहिए",
    )
    res = evaluate_rule(rule, UserProfile(occupation="salaried"))
    assert res.status == "fail"
    assert res.gap is None
    assert res.gap_direction is None
    assert "farmer" in (res.change_hint_en or "")


def test_rule_level_needs_verification_propagates_to_scheme() -> None:
    schemes = {s.id: s for s in load_schemes()}
    # pmay_gramin has scheme-level False, but one rule has needs_verification=True
    assert schemes["pmay_gramin"].needs_verification is False
    ev = evaluate_scheme(schemes["pmay_gramin"], UserProfile(area_type="rural"))
    assert ev.needs_verification is True


def test_rank_missing_fields_detailed_orders_by_impact() -> None:
    profile = UserProfile(state="Bihar")
    detailed = rank_missing_fields_detailed(profile, top_k=2)
    assert len(detailed) == 2
    assert detailed[0][1] >= detailed[1][1]
    assert detailed[0][1] > 0
    assert all(f != "state" for f, _ in detailed)


def test_confidence_levels_high_medium_low() -> None:
    schemes = {s.id: s for s in load_schemes()}
    s = schemes["pm_kisan"]

    low = evaluate_scheme(s, UserProfile())
    assert low.confidence == ConfidenceLevel.LOW

    med = evaluate_scheme(s, UserProfile(occupation="farmer"))
    assert med.confidence == ConfidenceLevel.MEDIUM

    high = evaluate_scheme(
        s,
        UserProfile(occupation="farmer", owns_agricultural_land=True, is_income_tax_payer=False),
    )
    assert high.confidence == ConfidenceLevel.HIGH
    assert high.status == EligibilityStatus.ELIGIBLE


def test_agent_check_eligibility_exposes_structured_failed_rules() -> None:
    agent = YojanaMitraAgent()
    profile = UserProfile(category="sc", is_student=True, annual_income=280000)
    out, _, _ = agent.execute_tool("check_eligibility", {}, profile)

    assert len(out["missing_field_impacts"]) <= 2
    nsp = next(r for r in out["results"] if r["id"] == "nsp_post_matric_sc")
    assert nsp["status"] == "not_eligible"
    assert len(nsp["failed_rules"]) == 1
    fr = nsp["failed_rules"][0]
    assert fr["field"] == "annual_income"
    assert fr["gap"] == 30000.0
    assert fr["gap_direction"] == "over"
