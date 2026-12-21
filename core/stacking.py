"""Pure-Python Benefit Stacking Optimizer for YojanaMitra.

No LLM is used here. Given eligible schemes, this module:
1. Detects documented conflicts / mutual-exclusivity pairs symmetrically.
2. Finds the conflict-free combination that maximises total estimated annual
   quantifiable value (exact search for <= 16 schemes, greedy fallback above).
3. Keeps non-quantifiable benefits (insurance cover, loans, training, one-time
   grants, or unknown amounts) listed separately and NEVER sums them.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

from core.profile import EligibilityStatus, Scheme, SchemeEvaluation


class ConflictPair(BaseModel):
    """A pair of eligible schemes that cannot be taken together."""

    scheme_a_id: str
    scheme_a_name_en: str
    scheme_a_name_hi: str
    scheme_b_id: str
    scheme_b_name_en: str
    scheme_b_name_hi: str
    reason_en: str
    reason_hi: str


class StackedSchemeItem(BaseModel):
    """A scheme selected in the recommended conflict-free combination."""

    scheme_id: str
    name_en: str
    name_hi: str
    benefit_type: Optional[str] = None
    estimated_annual_value: Optional[float] = None
    is_quantifiable: bool
    benefits: str
    stackable_notes: Optional[str] = None


class ExcludedSchemeItem(BaseModel):
    """An eligible scheme excluded from the recommended set due to a conflict."""

    scheme_id: str
    name_en: str
    name_hi: str
    benefit_type: Optional[str] = None
    estimated_annual_value: Optional[float] = None
    conflict_with_id: str
    conflict_with_name_en: str
    conflict_with_name_hi: str
    reason_en: str
    reason_hi: str


class StackingResult(BaseModel):
    """Output of the deterministic benefit stacking optimizer."""

    recommended_schemes: list[StackedSchemeItem] = Field(default_factory=list)
    quantifiable_schemes: list[StackedSchemeItem] = Field(default_factory=list)
    non_quantifiable_schemes: list[StackedSchemeItem] = Field(default_factory=list)
    excluded_schemes: list[ExcludedSchemeItem] = Field(default_factory=list)
    conflicting_pairs: list[ConflictPair] = Field(default_factory=list)
    total_estimated_annual_value: float = 0.0
    method: Literal["exact", "greedy"] = "exact"
    note_en: str = (
        "Total includes only documented, recurring estimated annual cash values. "
        "Non-quantifiable benefits (insurance cover, loans, training, one-time grants, "
        "or variable amounts) are listed separately and NOT summed."
    )
    note_hi: str = (
        "कुल योग में केवल दर्ज की गई अनुमानित वार्षिक नकद राशि शामिल है। "
        "अमापनीय लाभ (बीमा कवर, ऋण, प्रशिक्षण, एकमुश्त अनुदान या परिवर्तनशील राशि) "
        "अलग से सूचीबद्ध हैं और उन्हें जोड़ा नहीं गया है।"
    )


def _build_conflict_map(
    eligible_ids: set[str], scheme_map: dict[str, Scheme]
) -> tuple[dict[str, set[str]], dict[tuple[str, str], tuple[str, str]]]:
    """Build symmetric adjacency map and reasons for conflicts inside eligible_ids."""
    adj: dict[str, set[str]] = {sid: set() for sid in eligible_ids}
    reasons: dict[tuple[str, str], tuple[str, str]] = {}

    for sid in sorted(eligible_ids):
        scheme = scheme_map.get(sid)
        if not scheme:
            continue
        for ref in scheme.conflicts_with:
            other = ref.scheme_id
            if other in eligible_ids and other != sid:
                adj[sid].add(other)
                adj[other].add(sid)
                pair_key = (min(sid, other), max(sid, other))
                if pair_key not in reasons:
                    reasons[pair_key] = (ref.reason_en, ref.reason_hi)

    return adj, reasons


def _solve_exact(
    ordered_ids: list[str],
    adj: dict[str, set[str]],
    values: dict[str, float],
) -> list[str]:
    """Exact maximum-weight independent set via branch-and-bound."""
    n = len(ordered_ids)
    # Precompute suffix max possible value for pruning
    suffix_sum = [0.0] * (n + 1)
    for i in range(n - 1, -1, -1):
        suffix_sum[i] = suffix_sum[i + 1] + values[ordered_ids[i]]

    best_score: tuple[float, int, tuple[str, ...]] = (-1.0, -1, ())
    chosen: list[str] = []

    def dfs(idx: int, current_val: float, blocked: dict[str, int]) -> None:
        nonlocal best_score
        if idx == n:
            cand = (current_val, len(chosen), tuple(chosen))
            # Prefer higher total estimated value, then more schemes, then lexicographically earlier IDs
            if (
                cand[0] > best_score[0]
                or (cand[0] == best_score[0] and cand[1] > best_score[1])
                or (cand[0] == best_score[0] and cand[1] == best_score[1] and cand[2] < best_score[2])
            ):
                best_score = cand
            return

        # Prune only when strictly worse even if all remaining items were taken
        if current_val + suffix_sum[idx] < best_score[0]:
            return

        sid = ordered_ids[idx]
        # Branch 1: include sid if not blocked by an already-chosen conflicting scheme
        if blocked.get(sid, 0) == 0:
            chosen.append(sid)
            for nb in adj[sid]:
                blocked[nb] = blocked.get(nb, 0) + 1
            dfs(idx + 1, current_val + values[sid], blocked)
            for nb in adj[sid]:
                blocked[nb] -= 1
            chosen.pop()

        # Branch 2: exclude sid
        dfs(idx + 1, current_val, blocked)

    dfs(0, 0.0, {})
    return list(best_score[2])


def _solve_greedy(
    ordered_ids: list[str],
    adj: dict[str, set[str]],
    values: dict[str, float],
) -> list[str]:
    """Greedy fallback for large scheme sets: pick highest value, fewest conflicts first."""
    ranked = sorted(ordered_ids, key=lambda sid: (-values[sid], len(adj[sid]), sid))
    selected: list[str] = []
    blocked: set[str] = set()
    for sid in ranked:
        if sid not in blocked:
            selected.append(sid)
            blocked.update(adj[sid])
    return sorted(selected)


def optimize_benefits(
    eligible_evaluations: list[SchemeEvaluation],
    schemes: list[Scheme],
    exact_limit: int = 16,
) -> StackingResult:
    """Compute the optimal conflict-free combination of eligible schemes.

    Filters input to ELIGIBLE status automatically so callers can pass either
    only eligible evaluations or the full evaluation list safely.
    """
    scheme_map = {s.id: s for s in schemes}
    eligible_ids_set = {
        ev.scheme_id
        for ev in eligible_evaluations
        if ev.status == EligibilityStatus.ELIGIBLE and ev.scheme_id in scheme_map
    }

    if not eligible_ids_set:
        return StackingResult()

    ordered_ids = sorted(eligible_ids_set)
    adj, pair_reasons = _build_conflict_map(eligible_ids_set, scheme_map)

    values: dict[str, float] = {}
    for sid in ordered_ids:
        val = scheme_map[sid].estimated_annual_value
        values[sid] = float(val) if val is not None else 0.0

    if len(ordered_ids) <= exact_limit:
        selected_ids = _solve_exact(ordered_ids, adj, values)
        method: Literal["exact", "greedy"] = "exact"
    else:
        selected_ids = _solve_greedy(ordered_ids, adj, values)
        method = "greedy"

    selected_set = set(selected_ids)

    conflicting_pairs: list[ConflictPair] = []
    for (a_id, b_id), (r_en, r_hi) in sorted(pair_reasons.items()):
        sa, sb = scheme_map[a_id], scheme_map[b_id]
        conflicting_pairs.append(
            ConflictPair(
                scheme_a_id=a_id,
                scheme_a_name_en=sa.name_en,
                scheme_a_name_hi=sa.name_hi,
                scheme_b_id=b_id,
                scheme_b_name_en=sb.name_en,
                scheme_b_name_hi=sb.name_hi,
                reason_en=r_en,
                reason_hi=r_hi,
            )
        )

    recommended: list[StackedSchemeItem] = []
    quantifiable: list[StackedSchemeItem] = []
    non_quantifiable: list[StackedSchemeItem] = []
    total = 0.0

    for sid in sorted(selected_set, key=lambda x: (-values[x], x)):
        s = scheme_map[sid]
        is_q = s.estimated_annual_value is not None
        item = StackedSchemeItem(
            scheme_id=s.id,
            name_en=s.name_en,
            name_hi=s.name_hi,
            benefit_type=s.benefit_type,
            estimated_annual_value=s.estimated_annual_value,
            is_quantifiable=is_q,
            benefits=s.benefits,
            stackable_notes=s.stackable_notes,
        )
        recommended.append(item)
        if is_q and s.estimated_annual_value is not None:
            quantifiable.append(item)
            total += float(s.estimated_annual_value)
        else:
            non_quantifiable.append(item)

    excluded: list[ExcludedSchemeItem] = []
    for sid in ordered_ids:
        if sid in selected_set:
            continue
        s = scheme_map[sid]
        # Attribute conflict to the highest-value selected neighbor
        blocking_neighbors = sorted(
            [nb for nb in adj[sid] if nb in selected_set],
            key=lambda nb: (-values[nb], nb),
        )
        winner_id = blocking_neighbors[0] if blocking_neighbors else sid
        winner = scheme_map[winner_id]
        pair_key = (min(sid, winner_id), max(sid, winner_id))
        r_en, r_hi = pair_reasons.get(
            pair_key,
            (
                f"Overlaps with {winner.name_en}; confirm eligibility rules on official portal.",
                f"{winner.name_hi} के साथ ओवरलैप; आधिकारिक पोर्टल पर नियम जांचें।",
            ),
        )
        excluded.append(
            ExcludedSchemeItem(
                scheme_id=s.id,
                name_en=s.name_en,
                name_hi=s.name_hi,
                benefit_type=s.benefit_type,
                estimated_annual_value=s.estimated_annual_value,
                conflict_with_id=winner_id,
                conflict_with_name_en=winner.name_en,
                conflict_with_name_hi=winner.name_hi,
                reason_en=r_en,
                reason_hi=r_hi,
            )
        )

    return StackingResult(
        recommended_schemes=recommended,
        quantifiable_schemes=quantifiable,
        non_quantifiable_schemes=non_quantifiable,
        excluded_schemes=excluded,
        conflicting_pairs=conflicting_pairs,
        total_estimated_annual_value=round(total, 2),
        method=method,
    )
