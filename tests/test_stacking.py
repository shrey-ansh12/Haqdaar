"""Unit tests for Phase 4: Benefit Stacking Optimizer and agent tool integration."""

from __future__ import annotations

from core.agent import YojanaMitraAgent
from core.eligibility import evaluate_all_schemes, load_schemes
from core.profile import (
    ConfidenceLevel,
    ConflictRef,
    EligibilityStatus,
    Scheme,
    SchemeEvaluation,
    UserProfile,
)
from core.stacking import optimize_benefits


def _make_scheme(
    sid: str,
    val: float | None,
    btype: str = "cash",
    conflicts: list[ConflictRef] | None = None,
) -> Scheme:
    return Scheme(
        id=sid,
        name_en=f"Scheme {sid.upper()}",
        name_hi=f"योजना {sid.upper()}",
        category="test",
        description_en="Test scheme",
        description_hi="परीक्षण योजना",
        benefits=f"Benefit for {sid}",
        benefit_type=btype,  # type: ignore[arg-type]
        estimated_annual_value=val,
        conflicts_with=conflicts or [],
        apply_url="https://myscheme.gov.in/",
        source_url="https://myscheme.gov.in/",
        last_verified="2026-12",
    )


def _make_eval(sid: str, status: EligibilityStatus = EligibilityStatus.ELIGIBLE) -> SchemeEvaluation:
    return SchemeEvaluation(
        scheme_id=sid,
        scheme_name_en=f"Scheme {sid.upper()}",
        scheme_name_hi=f"योजना {sid.upper()}",
        category="test",
        status=status,
        confidence=ConfidenceLevel.HIGH,
        source_url="https://myscheme.gov.in/",
        apply_url="https://myscheme.gov.in/",
        last_verified="2026-12",
    )


def test_no_conflicts_stacks_all_and_sums_quantifiable_only() -> None:
    schemes = [
        _make_scheme("a", 6000, "cash"),
        _make_scheme("b", 4000, "cash"),
        _make_scheme("c", None, "insurance"),
    ]
    evals = [_make_eval("a"), _make_eval("b"), _make_eval("c")]
    res = optimize_benefits(evals, schemes)

    assert len(res.recommended_schemes) == 3
    assert len(res.excluded_schemes) == 0
    assert res.total_estimated_annual_value == 10000.0
    assert [s.scheme_id for s in res.non_quantifiable_schemes] == ["c"]
    assert res.method == "exact"


def test_conflict_picks_higher_value_and_records_reason() -> None:
    schemes = [
        _make_scheme(
            "a",
            2400,
            "cash",
            conflicts=[ConflictRef(scheme_id="b", reason_en="Cannot take A and B together", reason_hi="A और B साथ नहीं")],
        ),
        _make_scheme("b", 3600, "cash"),  # symmetric conflict: only A lists B
        _make_scheme("c", 6000, "cash"),
    ]
    evals = [_make_eval("a"), _make_eval("b"), _make_eval("c")]
    res = optimize_benefits(evals, schemes)

    rec_ids = {s.scheme_id for s in res.recommended_schemes}
    assert rec_ids == {"b", "c"}
    assert res.total_estimated_annual_value == 9600.0
    assert len(res.excluded_schemes) == 1
    ex = res.excluded_schemes[0]
    assert ex.scheme_id == "a"
    assert ex.conflict_with_id == "b"
    assert "Cannot take A and B together" in ex.reason_en


def test_all_conflict_picks_single_best_scheme() -> None:
    schemes = [
        _make_scheme(
            "a",
            2000,
            conflicts=[
                ConflictRef(scheme_id="b", reason_en="Overlap AB", reason_hi="AB"),
                ConflictRef(scheme_id="c", reason_en="Overlap AC", reason_hi="AC"),
            ],
        ),
        _make_scheme(
            "b",
            12000,
            conflicts=[ConflictRef(scheme_id="c", reason_en="Overlap BC", reason_hi="BC")],
        ),
        _make_scheme("c", 5000),
    ]
    evals = [_make_eval("a"), _make_eval("b"), _make_eval("c")]
    res = optimize_benefits(evals, schemes)

    assert [s.scheme_id for s in res.recommended_schemes] == ["b"]
    assert res.total_estimated_annual_value == 12000.0
    assert {e.scheme_id for e in res.excluded_schemes} == {"a", "c"}


def test_all_null_values_total_zero_and_listed_separately() -> None:
    schemes = [
        _make_scheme("a", None, "insurance"),
        _make_scheme("b", None, "loan"),
    ]
    evals = [_make_eval("a"), _make_eval("b")]
    res = optimize_benefits(evals, schemes)

    assert res.total_estimated_annual_value == 0.0
    assert len(res.quantifiable_schemes) == 0
    assert len(res.non_quantifiable_schemes) == 2
    assert len(res.excluded_schemes) == 0


def test_real_dataset_scholarship_conflict_resolution() -> None:
    schemes = load_schemes()
    profile = UserProfile(
        age=19,
        gender="female",
        state="Uttar Pradesh",
        category="sc",
        is_student=True,
        occupation="student",
        annual_income=200000,
    )
    evals = evaluate_all_schemes(profile, schemes)
    res = optimize_benefits(evals, schemes)

    rec_ids = {s.scheme_id for s in res.recommended_schemes}
    ex_ids = {e.scheme_id for e in res.excluded_schemes}
    assert "nmms_scholarship" in rec_ids
    assert "nsp_post_matric_sc" in ex_ids
    assert res.total_estimated_annual_value == 12000.0


def test_agent_optimize_benefits_tool() -> None:
    agent = YojanaMitraAgent()
    profile = UserProfile(
        age=19,
        gender="female",
        state="Uttar Pradesh",
        category="sc",
        is_student=True,
        occupation="student",
        annual_income=200000,
    )
    out, _, _ = agent.execute_tool("optimize_benefits", {}, profile)
    assert out["total_estimated_annual_value"] == 12000.0
    assert any(e["scheme_id"] == "nsp_post_matric_sc" for e in out["excluded_schemes"])
