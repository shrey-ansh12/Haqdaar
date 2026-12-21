"""Deterministic rule-based eligibility engine for YojanaMitra.

The LLM never decides eligibility; only this module evaluates structured
JSON rules against a validated UserProfile to prevent hallucinations.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from core.profile import (
    ConfidenceLevel,
    EligibilityRule,
    EligibilityStatus,
    Operator,
    RuleResult,
    Scheme,
    SchemeEvaluation,
    UserProfile,
)

DEFAULT_SCHEMES_PATH = Path(__file__).resolve().parent.parent / "data" / "schemes.json"


def load_schemes(path: Path | str = DEFAULT_SCHEMES_PATH) -> list[Scheme]:
    """Load and validate schemes from a JSON file."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return [Scheme.model_validate(item) for item in raw]


def _format_value(val: Any, lang: str = "en") -> str:
    """Format rule/profile values into readable English or Hindi text."""
    if isinstance(val, bool):
        if lang == "hi":
            return "हाँ" if val else "नहीं"
        return "Yes" if val else "No"
    if isinstance(val, (int, float)):
        if val >= 1000:
            # Show rupees clearly for large income-like numbers when appropriate
            return f"{val:,.0f}" if float(val).is_integer() else f"{val:,.2f}"
        return str(int(val)) if float(val).is_integer() else str(val)
    if isinstance(val, list):
        return ", ".join(str(x) for x in val)
    return str(val)


def _normalize_comparable(val: Any) -> Any:
    if isinstance(val, str):
        return val.strip().lower()
    return val


def _check_operator(operator: Operator, actual: Any, expected: Any) -> bool:
    """Evaluate a single deterministic comparison operator."""
    op = Operator(operator)
    if op == Operator.EQ:
        return _normalize_comparable(actual) == _normalize_comparable(expected)
    if op == Operator.NEQ:
        return _normalize_comparable(actual) != _normalize_comparable(expected)
    if op == Operator.LT:
        return actual < expected
    if op == Operator.LTE:
        return actual <= expected
    if op == Operator.GT:
        return actual > expected
    if op == Operator.GTE:
        return actual >= expected
    if op == Operator.IN:
        if not isinstance(expected, (list, tuple, set)):
            raise ValueError(f"'in' operator expects a sequence, got {type(expected).__name__}")
        norm_expected = {_normalize_comparable(x) for x in expected}
        return _normalize_comparable(actual) in norm_expected
    if op == Operator.NOT_IN:
        if not isinstance(expected, (list, tuple, set)):
            raise ValueError(f"'not_in' operator expects a sequence, got {type(expected).__name__}")
        norm_expected = {_normalize_comparable(x) for x in expected}
        return _normalize_comparable(actual) not in norm_expected
    raise ValueError(f"Unsupported operator: {operator}")


def _compute_numeric_gap(
    operator: Operator, actual: Any, expected: Any
) -> tuple[float | None, str | None]:
    """Compute exact numeric difference between actual and expected for failed rules."""
    if not isinstance(actual, (int, float)) or isinstance(actual, bool):
        return None, None
    if not isinstance(expected, (int, float)) or isinstance(expected, bool):
        return None, None

    if operator in (Operator.LTE, Operator.LT):
        diff = float(actual) - float(expected)
        return round(abs(diff), 2), "over"
    if operator in (Operator.GTE, Operator.GT):
        diff = float(expected) - float(actual)
        return round(abs(diff), 2), "under"
    return None, None


def _build_change_hint(
    rule: EligibilityRule, actual: Any, gap: float | None = None
) -> tuple[str, str]:
    """Generate actionable 'what would need to change' explanations (EN & HI)."""
    op = rule.operator
    field_en = rule.field.replace("_", " ")
    exp_en = _format_value(rule.value, "en")
    exp_hi = _format_value(rule.value, "hi")
    act_en = _format_value(actual, "en")
    act_hi = _format_value(actual, "hi")
    gap_en = _format_value(gap, "en") if gap is not None else None
    gap_hi = _format_value(gap, "hi") if gap is not None else None

    if op in (Operator.LTE, Operator.LT):
        diff_en = f", difference {gap_en}" if gap_en is not None else ""
        diff_hi = f", अंतर {gap_hi}" if gap_hi is not None else ""
        en = f"{rule.label_en}: limit is {exp_en}, yours is {act_en}{diff_en}."
        hi = f"{rule.label_hi}: सीमा {exp_hi} है, आपका मान {act_hi} है{diff_hi}।"
    elif op in (Operator.GTE, Operator.GT):
        diff_en = f", difference {gap_en}" if gap_en is not None else ""
        diff_hi = f", अंतर {gap_hi}" if gap_hi is not None else ""
        en = f"{rule.label_en}: minimum required is {exp_en}, yours is {act_en}{diff_en}."
        hi = f"{rule.label_hi}: न्यूनतम आवश्यकता {exp_hi} है, आपका मान {act_hi} है{diff_hi}।"
    elif op == Operator.IN:
        en = f"{rule.label_en}: needs to be one of [{exp_en}], yours is '{act_en}'."
        hi = f"{rule.label_hi}: आवश्यक मान [{exp_hi}] में से एक होना चाहिए, आपका मान '{act_hi}' है।"
    elif op == Operator.NOT_IN:
        en = f"{rule.label_en}: must not be in [{exp_en}], yours is '{act_en}'."
        hi = f"{rule.label_hi}: [{exp_hi}] में नहीं होना चाहिए, आपका मान '{act_hi}' है।"
    elif op == Operator.EQ:
        en = f"{rule.label_en}: required '{exp_en}', yours is '{act_en}'."
        hi = f"{rule.label_hi}: आवश्यक मान '{exp_hi}', आपका मान '{act_hi}' है।"
    else:
        en = f"{rule.label_en}: {field_en} must not be '{exp_en}' (currently '{act_en}')."
        hi = f"{rule.label_hi}: मान '{exp_hi}' नहीं होना चाहिए (अभी '{act_hi}' है)।"
    return en, hi


def evaluate_rule(rule: EligibilityRule, profile: UserProfile) -> RuleResult:
    """Evaluate a single EligibilityRule against a UserProfile."""
    profile_data = profile.model_dump()
    actual = profile_data.get(rule.field)

    if actual is None:
        return RuleResult(
            field=rule.field,
            operator=rule.operator.value,
            expected_value=rule.value,
            actual_value=None,
            status="missing",
            label_en=rule.label_en,
            label_hi=rule.label_hi,
            reason_en=f"Missing info: {rule.label_en}.",
            reason_hi=f"जानकारी अधूरी है: {rule.label_hi}।",
            needs_verification=rule.needs_verification,
        )

    passed = _check_operator(rule.operator, actual, rule.value)
    act_en = _format_value(actual, "en")
    act_hi = _format_value(actual, "hi")
    exp_en = _format_value(rule.value, "en")
    exp_hi = _format_value(rule.value, "hi")

    if passed:
        return RuleResult(
            field=rule.field,
            operator=rule.operator.value,
            expected_value=rule.value,
            actual_value=actual,
            status="pass",
            label_en=rule.label_en,
            label_hi=rule.label_hi,
            reason_en=f"Met: {rule.label_en} (yours: {act_en}, rule: {rule.operator.value} {exp_en}).",
            reason_hi=f"पूरा हुआ: {rule.label_hi} (आपका: {act_hi}, नियम: {rule.operator.value} {exp_hi})।",
            needs_verification=rule.needs_verification,
        )

    gap, gap_direction = _compute_numeric_gap(rule.operator, actual, rule.value)
    hint_en, hint_hi = _build_change_hint(rule, actual, gap=gap)
    return RuleResult(
        field=rule.field,
        operator=rule.operator.value,
        expected_value=rule.value,
        actual_value=actual,
        status="fail",
        label_en=rule.label_en,
        label_hi=rule.label_hi,
        reason_en=f"Not met: {hint_en}",
        reason_hi=f"पूरा नहीं हुआ: {hint_hi}",
        change_hint_en=hint_en,
        change_hint_hi=hint_hi,
        gap=gap,
        gap_direction=gap_direction,  # type: ignore[arg-type]
        needs_verification=rule.needs_verification,
    )


def evaluate_scheme(scheme: Scheme, profile: UserProfile) -> SchemeEvaluation:
    """Evaluate all eligibility rules of a scheme against a user profile."""
    matched: list[RuleResult] = []
    failed: list[RuleResult] = []
    missing_rules: list[RuleResult] = []
    missing_fields: list[str] = []

    for rule in scheme.eligibility_rules:
        res = evaluate_rule(rule, profile)
        if res.status == "pass":
            matched.append(res)
        elif res.status == "fail":
            failed.append(res)
        else:
            missing_rules.append(res)
            if rule.field not in missing_fields:
                missing_fields.append(rule.field)

    total_rules = len(scheme.eligibility_rules)
    known_count = len(matched) + len(failed)

    if failed:
        status = EligibilityStatus.NOT_ELIGIBLE
    elif missing_rules:
        status = EligibilityStatus.MAYBE
    else:
        status = EligibilityStatus.ELIGIBLE

    if total_rules == 0 or known_count == total_rules:
        confidence = ConfidenceLevel.HIGH
    elif known_count > 0:
        confidence = ConfidenceLevel.MEDIUM
    else:
        confidence = ConfidenceLevel.LOW

    reasons_en = [r.reason_en for r in matched + failed + missing_rules]
    reasons_hi = [r.reason_hi for r in matched + failed + missing_rules]
    what_to_change_en = [r.change_hint_en for r in failed if r.change_hint_en]
    what_to_change_hi = [r.change_hint_hi for r in failed if r.change_hint_hi]

    any_rule_needs_verification = any(r.needs_verification for r in scheme.eligibility_rules)
    return SchemeEvaluation(
        scheme_id=scheme.id,
        scheme_name_en=scheme.name_en,
        scheme_name_hi=scheme.name_hi,
        category=scheme.category,
        status=status,
        confidence=confidence,
        matched_rules=matched,
        failed_rules=failed,
        missing_fields=missing_fields,
        missing_rules=missing_rules,
        reasons_en=reasons_en,
        reasons_hi=reasons_hi,
        what_to_change_en=what_to_change_en,
        what_to_change_hi=what_to_change_hi,
        source_url=scheme.source_url,
        apply_url=scheme.apply_url,
        last_verified=scheme.last_verified,
        needs_verification=scheme.needs_verification or any_rule_needs_verification,
    )


_STATUS_ORDER = {
    EligibilityStatus.ELIGIBLE: 0,
    EligibilityStatus.MAYBE: 1,
    EligibilityStatus.NOT_ELIGIBLE: 2,
}


def evaluate_all_schemes(
    profile: UserProfile, schemes: list[Scheme] | None = None
) -> list[SchemeEvaluation]:
    """Evaluate all schemes and sort Eligible → Maybe → Not Eligible."""
    scheme_list = schemes if schemes is not None else load_schemes()
    results = [evaluate_scheme(s, profile) for s in scheme_list]
    results.sort(key=lambda r: (_STATUS_ORDER[r.status], len(r.missing_fields), r.scheme_name_en))
    return results


def rank_missing_fields_detailed(
    profile: UserProfile, schemes: list[Scheme] | None = None, top_k: int = 2
) -> list[tuple[str, int]]:
    """Return top-k (field, maybe_scheme_count) pairs ordered by highest impact."""
    evaluations = evaluate_all_schemes(profile, schemes)
    counts: Counter[str] = Counter()
    for ev in evaluations:
        if ev.status == EligibilityStatus.MAYBE:
            for field in ev.missing_fields:
                counts[field] += 1
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return ranked[:top_k]


def rank_missing_fields(
    profile: UserProfile, schemes: list[Scheme] | None = None, top_k: int = 2
) -> list[str]:
    """Return the top-k missing profile fields that would unlock the most 'maybe' schemes."""
    return [field for field, _ in rank_missing_fields_detailed(profile, schemes, top_k=top_k)]
