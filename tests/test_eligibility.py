"""Unit tests for schemas, data/schemes.json, and deterministic eligibility engine."""

from __future__ import annotations

import pytest

from core.eligibility import (
    evaluate_all_schemes,
    evaluate_rule,
    evaluate_scheme,
    load_schemes,
    rank_missing_fields,
)
from core.profile import (
    ConfidenceLevel,
    EligibilityRule,
    EligibilityStatus,
    Operator,
    UserProfile,
)


def test_load_schemes_valid_and_at_least_15() -> None:
    schemes = load_schemes()
    assert len(schemes) >= 15
    ids = [s.id for s in schemes]
    assert len(ids) == len(set(ids)), "Scheme IDs must be unique"

    # Every rule field must exist on UserProfile
    profile_fields = set(UserProfile.model_fields.keys())
    for scheme in schemes:
        assert scheme.name_en and scheme.name_hi
        assert scheme.apply_url.startswith("https://")
        assert scheme.source_url.startswith("https://")
        assert len(scheme.required_documents) > 0
        assert len(scheme.how_to_apply) > 0
        for rule in scheme.eligibility_rules:
            assert (
                rule.field in profile_fields
            ), f"Unknown profile field '{rule.field}' in scheme '{scheme.id}'"


@pytest.mark.parametrize(
    "operator,expected,actual,expected_status",
    [
        (Operator.EQ, True, True, "pass"),
        (Operator.EQ, True, False, "fail"),
        (Operator.NEQ, "urban", "rural", "pass"),
        (Operator.NEQ, "urban", "urban", "fail"),
        (Operator.LT, 250000, 200000, "pass"),
        (Operator.LT, 250000, 250000, "fail"),
        (Operator.LTE, 250000, 250000, "pass"),
        (Operator.LTE, 250000, 280000, "fail"),
        (Operator.GT, 18, 19, "pass"),
        (Operator.GT, 18, 18, "fail"),
        (Operator.GTE, 18, 18, "pass"),
        (Operator.GTE, 18, 17, "fail"),
        (Operator.IN, ["farmer", "artisan"], "farmer", "pass"),
        (Operator.IN, ["farmer", "artisan"], "salaried", "fail"),
        (Operator.NOT_IN, ["general"], "sc", "pass"),
        (Operator.NOT_IN, ["general"], "general", "fail"),
    ],
)
def test_all_operators(
    operator: Operator, expected, actual, expected_status: str
) -> None:
    if isinstance(expected, bool):
        field = "is_bpl"
    elif isinstance(expected, str):
        field = "area_type"
    elif isinstance(expected, int):
        field = "annual_income" if expected >= 1000 else "age"
    else:
        field = "category" if expected == ["general"] else "occupation"
    rule = EligibilityRule(
        field=field,
        operator=operator,
        value=expected,
        label_en="Test rule",
        label_hi="परीक्षण नियम",
    )
    profile = UserProfile.model_validate({field: actual})
    res = evaluate_rule(rule, profile)
    assert res.status == expected_status


def test_missing_field_produces_maybe_and_medium_confidence() -> None:
    schemes = {s.id: s for s in load_schemes()}
    profile = UserProfile(occupation="farmer", owns_agricultural_land=True)
    # is_income_tax_payer is missing -> maybe, medium confidence
    ev = evaluate_scheme(schemes["pm_kisan"], profile)
    assert ev.status == EligibilityStatus.MAYBE
    assert ev.confidence == ConfidenceLevel.MEDIUM
    assert "is_income_tax_payer" in ev.missing_fields


def test_empty_profile_produces_low_confidence() -> None:
    schemes = {s.id: s for s in load_schemes()}
    ev = evaluate_scheme(schemes["pm_kisan"], UserProfile())
    assert ev.status == EligibilityStatus.MAYBE
    assert ev.confidence == ConfidenceLevel.LOW
    assert len(ev.missing_fields) == 3


def test_pm_kisan_eligible_high_confidence() -> None:
    schemes = {s.id: s for s in load_schemes()}
    profile = UserProfile(
        occupation="farmer",
        owns_agricultural_land=True,
        is_income_tax_payer=False,
    )
    ev = evaluate_scheme(schemes["pm_kisan"], profile)
    assert ev.status == EligibilityStatus.ELIGIBLE
    assert ev.confidence == ConfidenceLevel.HIGH
    assert not ev.missing_fields
    assert not ev.failed_rules


def test_why_not_eligible_income_over_limit() -> None:
    schemes = {s.id: s for s in load_schemes()}
    profile = UserProfile(
        category="sc",
        is_student=True,
        annual_income=280000,
    )
    ev = evaluate_scheme(schemes["nsp_post_matric_sc"], profile)
    assert ev.status == EligibilityStatus.NOT_ELIGIBLE
    assert ev.confidence == ConfidenceLevel.HIGH
    assert any("250,000" in msg and "280,000" in msg for msg in ev.what_to_change_en)
    assert any("250,000" in msg and "280,000" in msg for msg in ev.what_to_change_hi)


def test_persona_rural_girl_student_up() -> None:
    profile = UserProfile(
        age=19,
        gender="female",
        state="uttar pradesh",
        area_type="rural",
        annual_income=200000,
        category="sc",
        is_student=True,
        occupation="student",
    )
    assert profile.state == "Uttar Pradesh"  # normalized by validator
    results = evaluate_all_schemes(profile)
    by_id = {r.scheme_id: r for r in results}

    assert by_id["nsp_post_matric_sc"].status == EligibilityStatus.ELIGIBLE
    assert by_id["nmms_scholarship"].status == EligibilityStatus.ELIGIBLE
    assert by_id["pmkvy"].status == EligibilityStatus.ELIGIBLE
    assert by_id["pm_kisan"].status == EligibilityStatus.NOT_ELIGIBLE
    assert by_id["ignoaps_old_age"].status == EligibilityStatus.NOT_ELIGIBLE

    # Eligible schemes should come first in sorted output
    assert results[0].status == EligibilityStatus.ELIGIBLE


def test_rank_missing_fields_returns_at_most_2() -> None:
    profile = UserProfile(age=30, state="Bihar")
    top = rank_missing_fields(profile, top_k=2)
    assert len(top) == 2
    assert all(f not in ("age", "state") for f in top)


def test_profile_merge_updates_preserves_existing() -> None:
    p1 = UserProfile(age=19, gender="female", state="UP")
    p2 = p1.merge_updates({"annual_income": 200000, "gender": None})
    assert p2.age == 19
    assert p2.gender == "female"
    assert p2.annual_income == 200000
