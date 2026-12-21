"""Evaluation harness for YojanaMitra (Phase 6).

Runs:
1. Eligibility engine evaluation against hand-labeled `eval/profiles.json`.
2. Profile extraction evaluation against `eval/extraction_cases.json`.
Prints detailed metrics + failures and writes a slide-ready report to `eval/RESULTS.md`.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.agent import extract_profile_fallback
from core.eligibility import evaluate_scheme, load_schemes
from core.profile import UserProfile

EVAL_DIR = Path(__file__).resolve().parent
PROFILES_PATH = EVAL_DIR / "profiles.json"
EXTRACTION_PATH = EVAL_DIR / "extraction_cases.json"
RESULTS_PATH = EVAL_DIR / "RESULTS.md"


def run_eligibility_eval() -> tuple[dict, list[str]]:
    raw = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    profiles = raw["profiles"]
    schemes = {s.id: s for s in load_schemes()}

    total = 0
    correct = 0
    per_scheme: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "correct": 0})
    failures: list[str] = []

    for entry in profiles:
        pid = entry["id"]
        profile = UserProfile.model_validate(entry["profile"])
        for sid, expected_status in entry["expected"].items():
            scheme = schemes.get(sid)
            if scheme is None:
                failures.append(f"[{pid}] Unknown scheme '{sid}'")
                total += 1
                continue
            actual = evaluate_scheme(scheme, profile).status.value
            total += 1
            per_scheme[sid]["total"] += 1
            if actual == expected_status:
                correct += 1
                per_scheme[sid]["correct"] += 1
            else:
                failures.append(
                    f"[{pid}] `{sid}`: expected `{expected_status}`, got `{actual}`"
                )

    summary = {
        "num_profiles": len(profiles),
        "total_checks": total,
        "correct": correct,
        "accuracy": (correct / total * 100.0) if total else 0.0,
        "per_scheme": dict(sorted(per_scheme.items())),
    }
    return summary, failures


def _values_match(expected: object, actual: object) -> bool:
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)) and not isinstance(expected, bool):
        return abs(float(expected) - float(actual)) < 1e-6
    if isinstance(expected, str) and isinstance(actual, str):
        return expected.strip().lower() == actual.strip().lower()
    return expected == actual


def run_extraction_eval() -> tuple[dict, list[str]]:
    raw = json.loads(EXTRACTION_PATH.read_text(encoding="utf-8"))
    cases = raw["cases"]

    total_fields = 0
    correct_fields = 0
    per_field: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "correct": 0})
    failures: list[str] = []

    for case in cases:
        cid = case["id"]
        lang = case["lang"]
        text = case["text"]
        expected = case["expected"]
        extracted = extract_profile_fallback(text)

        for field, exp_val in expected.items():
            act_val = extracted.get(field)
            total_fields += 1
            per_field[field]["total"] += 1
            if _values_match(exp_val, act_val):
                correct_fields += 1
                per_field[field]["correct"] += 1
            else:
                failures.append(
                    f"[{cid} | {lang}] `{field}`: expected `{exp_val}`, got `{act_val}` | text: \"{text}\""
                )

    summary = {
        "num_cases": len(cases),
        "total_fields": total_fields,
        "correct": correct_fields,
        "accuracy": (correct_fields / total_fields * 100.0) if total_fields else 0.0,
        "per_field": dict(sorted(per_field.items())),
    }
    return summary, failures


def write_results_md(
    elig_sum: dict,
    elig_fails: list[str],
    ext_sum: dict,
    ext_fails: list[str],
) -> None:
    lines: list[str] = [
        "# YojanaMitra Evaluation Results",
        "",
        "> **Note:** Expected eligibility labels in `eval/profiles.json` are hand-derived from documented rules and must be reviewed by a team member against official portals (`myscheme.gov.in` and respective ministry sites). Extraction eval tests the deterministic offline fallback extractor (`extract_profile_fallback`).",
        "",
        "## Headline Metrics (Slide-Ready)",
        "",
        "| Metric | Dataset Size | Correct / Total | Accuracy |",
        "| --- | ---: | ---: | ---: |",
        f"| Eligibility Engine (Deterministic) | {elig_sum['num_profiles']} profiles | {elig_sum['correct']} / {elig_sum['total_checks']} | **{elig_sum['accuracy']:.1f}%** |",
        f"| Profile Extraction (HI / EN / Hinglish Fallback) | {ext_sum['num_cases']} sentences | {ext_sum['correct']} / {ext_sum['total_fields']} | **{ext_sum['accuracy']:.1f}%** |",
        "",
        "## Eligibility Accuracy by Scheme",
        "",
        "| Scheme ID | Correct / Total | Accuracy |",
        "| --- | ---: | ---: |",
    ]
    for sid, stats in elig_sum["per_scheme"].items():
        pct = (stats["correct"] / stats["total"] * 100.0) if stats["total"] else 0.0
        lines.append(f"| `{sid}` | {stats['correct']} / {stats['total']} | {pct:.1f}% |")

    lines.extend([
        "",
        "## Extraction Accuracy by Field",
        "",
        "| Field | Correct / Total | Accuracy |",
        "| --- | ---: | ---: |",
    ])
    for field, stats in ext_sum["per_field"].items():
        pct = (stats["correct"] / stats["total"] * 100.0) if stats["total"] else 0.0
        lines.append(f"| `{field}` | {stats['correct']} / {stats['total']} | {pct:.1f}% |")

    lines.extend(["", "## Failures", ""])
    if not elig_fails and not ext_fails:
        lines.append("None! All evaluated checks passed.")
    else:
        if elig_fails:
            lines.append("### Eligibility Failures")
            lines.extend(f"- {f}" for f in elig_fails)
            lines.append("")
        if ext_fails:
            lines.append("### Extraction Failures")
            lines.extend(f"- {f}" for f in ext_fails)
            lines.append("")

    RESULTS_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    elig_sum, elig_fails = run_eligibility_eval()
    ext_sum, ext_fails = run_extraction_eval()
    write_results_md(elig_sum, elig_fails, ext_sum, ext_fails)

    print(
        f"Eligibility: {elig_sum['correct']}/{elig_sum['total_checks']} "
        f"({elig_sum['accuracy']:.1f}%) across {elig_sum['num_profiles']} profiles"
    )
    print(
        f"Extraction : {ext_sum['correct']}/{ext_sum['total_fields']} "
        f"({ext_sum['accuracy']:.1f}%) across {ext_sum['num_cases']} sentences"
    )
    print(f"Report written to: {RESULTS_PATH}")

    if elig_fails:
        print("\nEligibility Failures:")
        for f in elig_fails:
            print("  -", f)
    if ext_fails:
        print("\nExtraction Failures:")
        for f in ext_fails:
            print("  -", f)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
