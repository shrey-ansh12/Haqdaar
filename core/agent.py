"""Google Gemini function-calling agent for YojanaMitra.

The LLM is strictly used for profile extraction, explanation, and conversation.
All eligibility decisions are executed deterministically by `core.eligibility`.
Includes a local fallback extractor when GEMINI_API_KEY is not configured or
if the API hits quota/429, 503, timeout, or network errors.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from dotenv import load_dotenv
from pydantic import ValidationError

from core.eligibility import (
    evaluate_all_schemes,
    load_schemes,
    rank_missing_fields,
    rank_missing_fields_detailed,
)
from core.i18n import detect_language, field_label, t
from core.profile import EligibilityStatus, Scheme, SchemeEvaluation, UserProfile
from core.stacking import optimize_benefits

load_dotenv()

try:
    from google import genai  # type: ignore[import-not-found]
    from google.genai import types as genai_types  # type: ignore[import-not-found]
except ImportError:
    genai = None  # type: ignore[assignment]
    genai_types = None  # type: ignore[assignment]


def _get_config_value(key: str, default: str = "") -> str:
    """Read a config value from env vars, falling back to Streamlit secrets."""
    val = os.getenv(key)
    if val and val.strip():
        return val.strip()
    try:
        import streamlit as st

        if key in st.secrets:
            secret_val = str(st.secrets[key]).strip()
            if secret_val:
                return secret_val
    except Exception:
        pass
    return default


SYSTEM_PROMPT = """You are YojanaMitra, a warm, helpful AI assistant for Indian citizens discovering government schemes (yojanas).
Strict rules:
1. Speak in simple, short sentences suitable for rural / first-time users. Match the user's language (Hindi/Hinglish or English).
2. NEVER decide eligibility yourself. ALWAYS call `update_profile` when the user shares personal facts, ALWAYS call `check_eligibility` to evaluate schemes, and ALWAYS call `optimize_benefits` when recommending combinations or explaining conflicts/overlaps.
3. NEVER invent schemes, benefit amounts, or URLs. Only use facts returned by tools. Always label monetary totals as "estimated".
4. Ask AT MOST 2 follow-up questions at a time. Never guess missing key fields (especially `state` or `annual_income`); always ask the user for them first, then focus on the highest-impact missing fields returned by `check_eligibility`.
5. If unsure about a scheme detail, say so honestly and point the user to the official source URL.
6. Always end scheme recommendations with a brief disclaimer that final eligibility is decided by the official government portal.
7. Do not ask for Aadhaar numbers, PAN numbers, bank account numbers, or passwords.
"""

TOOLS: list[dict[str, Any]] = [
    {
        "name": "update_profile",
        "description": "Extract and merge newly mentioned user facts into the session UserProfile.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "age": {"type": "integer"},
                "gender": {"type": "string", "enum": ["male", "female", "other"]},
                "state": {"type": "string"},
                "area_type": {"type": "string", "enum": ["rural", "urban"]},
                "annual_income": {"type": "number", "description": "Annual household income in INR"},
                "category": {"type": "string", "enum": ["general", "obc", "sc", "st", "minority", "ews"]},
                "occupation": {"type": "string", "description": "e.g. farmer, student, unemployed, salaried, self_employed, labourer, homemaker, retired, artisan"},
                "education": {"type": "string", "enum": ["none", "primary", "middle", "secondary", "higher_secondary", "diploma", "graduate", "postgraduate"]},
                "is_student": {"type": "boolean"},
                "has_disability": {"type": "boolean"},
                "disability_percentage": {"type": "number"},
                "is_bpl": {"type": "boolean"},
                "owns_pucca_house": {"type": "boolean"},
                "owns_agricultural_land": {"type": "boolean"},
                "has_bank_account": {"type": "boolean"},
                "has_lpg_connection": {"type": "boolean"},
                "marital_status": {"type": "string", "enum": ["single", "married", "widowed", "divorced"]},
                "has_girl_child_under_10": {"type": "boolean"},
                "family_size": {"type": "integer"},
                "is_income_tax_payer": {"type": "boolean"},
            },
        },
    },
    {
        "name": "check_eligibility",
        "description": "Run the deterministic rule-based eligibility engine against the current UserProfile. Returns Eligible, Maybe, and Not Eligible schemes plus the top 2 missing fields to ask next.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_scheme_details",
        "description": "Fetch full verified JSON details (benefits, documents, how to apply, URLs) for a specific scheme ID.",
        "input_schema": {
            "type": "object",
            "properties": {"scheme_id": {"type": "string"}},
            "required": ["scheme_id"],
        },
    },
    {
        "name": "search_schemes_rag",
        "description": "Search scheme descriptions for free-form questions (full multilingual RAG enabled in Phase 5).",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "optimize_benefits",
        "description": "Compute the best conflict-free combination of eligible schemes and total estimated annual benefit using the deterministic optimizer. Always call this before advising which schemes to combine.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "generate_form_pdf",
        "description": "Prepare a pre-filled draft application PDF for a scheme (enabled in Phase 4).",
        "input_schema": {
            "type": "object",
            "properties": {"scheme_id": {"type": "string"}},
            "required": ["scheme_id"],
        },
    },
]

_STATE_ALIASES: dict[str, str] = {
    "up": "Uttar Pradesh",
    "u.p.": "Uttar Pradesh",
    "uttar pradesh": "Uttar Pradesh",
    "यूपी": "Uttar Pradesh",
    "उत्तर प्रदेश": "Uttar Pradesh",
    "bihar": "Bihar",
    "बिहार": "Bihar",
    "mp": "Madhya Pradesh",
    "madhya pradesh": "Madhya Pradesh",
    "मध्य प्रदेश": "Madhya Pradesh",
    "rajasthan": "Rajasthan",
    "राजस्थान": "Rajasthan",
    "maharashtra": "Maharashtra",
    "महाराष्ट्र": "Maharashtra",
    "gujarat": "Gujarat",
    "गुजरात": "Gujarat",
    "karnataka": "Karnataka",
    "tamil nadu": "Tamil Nadu",
    "kerala": "Kerala",
    "west bengal": "West Bengal",
    "punjab": "Punjab",
    "haryana": "Haryana",
    "delhi": "Delhi",
    "odisha": "Odisha",
    "jharkhand": "Jharkhand",
    "assam": "Assam",
    "uttarakhand": "Uttarakhand",
    "chhattisgarh": "Chhattisgarh",
    "telangana": "Telangana",
    "andhra pradesh": "Andhra Pradesh",
}


def extract_profile_fallback(text: str) -> dict[str, Any]:
    """Lightweight deterministic Hindi/Hinglish/English profile extractor for demo/offline mode."""
    low = text.lower()
    updates: dict[str, Any] = {}

    # Age
    age_match = re.search(r"(\d{1,2})\s*(?:saal|year|years|yr|yrs|yo|वर्ष|साल)", low)
    if not age_match:
        age_match = re.search(r"(?:age|umar|उम्र)\s*(?:is|hai|:)?\s*(\d{1,2})", low)
    if age_match:
        age_val = int(age_match.group(1))
        if 0 <= age_val <= 120:
            updates["age"] = age_val

    # Gender
    if any(w in low for w in ("ladki", "female", "woman", "girl", "mahila", "लड़की", "महिला", "छात्रा")):
        updates["gender"] = "female"
    elif any(w in low for w in ("ladka", "male", "man", "boy", "purush", "लड़का", "पुरुष")):
        updates["gender"] = "male"

    # State
    for alias, canonical in _STATE_ALIASES.items():
        if re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", low):
            updates["state"] = canonical
            break

    # Area type
    if any(w in low for w in ("rural", "gaon", "village", "gramin", "गांव", "ग्रामीण")):
        updates["area_type"] = "rural"
    elif any(w in low for w in ("urban", "city", "shehar", "shahar", "शहर", "शहरी")):
        updates["area_type"] = "urban"

    # Annual income
    lakh_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lac|lacs|lakhs|लाख)", low)
    if lakh_match:
        updates["annual_income"] = float(lakh_match.group(1)) * 100000
    else:
        inc_match = re.search(r"(?:income|aay|आय|salary|kamai)\s*(?:is|hai|:)?\s*(?:rs\.?|inr|₹)?\s*([\d,]{4,8})", low)
        if inc_match:
            updates["annual_income"] = float(inc_match.group(1).replace(",", ""))

    # Category
    for cat in ("sc", "st", "obc", "ews", "minority", "general"):
        if re.search(rf"(?<!\w){cat}(?!\w)", low):
            updates["category"] = cat
            break

    # Occupation & student
    if any(w in low for w in ("kisan", "farmer", "farming", "kheti", "किसान", "खेती")):
        updates["occupation"] = "farmer"
    elif any(w in low for w in ("student", "padhai", "studying", "college", "school", "छात्र", "छात्रा", "पढ़ाई")):
        updates["occupation"] = "student"
        updates["is_student"] = True
    elif any(w in low for w in ("unemployed", "berojgar", "बेरोजगार")):
        updates["occupation"] = "unemployed"
    elif any(w in low for w in ("business", "shop", "dukan", "self employed", "self-employed", "व्यापार", "दुकान")):
        updates["occupation"] = "self_employed"
    elif any(w in low for w in ("labour", "labor", "mazdoor", "worker", "मजदूर")):
        updates["occupation"] = "labourer"
    elif any(w in low for w in ("artisan", "karigar", "कारीगर")):
        updates["occupation"] = "artisan"

    # Booleans (check local negation near each phrase, not whole sentence)
    if "bpl" in low or "बीपीएल" in low:
        bpl_neg = bool(
            re.search(
                r"(?:no|not)\s+bpl|bpl\s+(?:card\s+)?(?:nahi|nahin|नहीं)|बीपीएल\s+(?:कार्ड\s+)?नहीं",
                low,
            )
        )
        updates["is_bpl"] = not bpl_neg
    if any(w in low for w in ("no land", "zameen nahi", "जमीन नहीं", "ज़मीन नहीं", "landless")):
        updates["owns_agricultural_land"] = False
    elif any(w in low for w in ("own agricultural land", "have land", "zameen hai", "land owner", "ज़मीन", "जमीन", "खेती की जमीन")):
        updates["owns_agricultural_land"] = True
    if any(w in low for w in ("no bank", "bank nahi", "bank khata nahi", "बैंक खाता नहीं", "बैंक नहीं")):
        updates["has_bank_account"] = False
    elif any(w in low for w in ("bank account", "bank khata", "बैंक खाता")):
        updates["has_bank_account"] = True
    if any(w in low for w in ("no pucca house", "kutcha house", "kaccha makan", "no house", "कच्चा मकान", "पक्का घर नहीं")):
        updates["owns_pucca_house"] = False
    elif any(w in low for w in ("pucca house", "पक्का मकान")):
        updates["owns_pucca_house"] = True
    if any(w in low for w in ("do not pay income tax", "not a tax payer", "no tax", "tax nahi", "आयकर नहीं")):
        updates["is_income_tax_payer"] = False
    elif any(w in low for w in ("pay income tax", "income tax payer", "tax payer")):
        updates["is_income_tax_payer"] = True
    if any(w in low for w in ("no lpg", "no gas", "gas nahi", "lpg nahi", "गैस नहीं")):
        updates["has_lpg_connection"] = False
    if any(w in low for w in ("disability", "disabled", "divyang", "विकलांग", "दिव्यांग")):
        updates["has_disability"] = True
        pct_match = re.search(r"(\d{1,3})\s*%", low)
        if pct_match:
            updates["disability_percentage"] = float(pct_match.group(1))
    if any(w in low for w in ("girl child", "beti", "daughter", "बेटी")):
        # Match age specifically attached to daughter/beti/girl child
        child_age = re.search(r"(\d{1,2})\s*(?:saal|year|yr|years|साल)[\s\w-]{0,12}(?:beti|daughter|girl child|बेटी)", low)
        if not child_age:
            child_age = re.search(r"(?:beti|daughter|girl child|बेटी)[\s\w-]{0,12}(\d{1,2})\s*(?:saal|year|yr|years|साल)", low)
        if not child_age or int(child_age.group(1)) < 10:
            updates["has_girl_child_under_10"] = True

    return updates


class YojanaMitraAgent:
    """Orchestrates Google Gemini function calling with a safe deterministic fallback."""

    def __init__(self, schemes: list[Scheme] | None = None) -> None:
        self.schemes: list[Scheme] = schemes if schemes is not None else load_schemes()
        self.scheme_map: dict[str, Scheme] = {s.id: s for s in self.schemes}
        self.api_key: str = _get_config_value("GEMINI_API_KEY", "")
        self.model_name: str = _get_config_value("MODEL_NAME", "gemini-2.5-flash")
        self.client = (
            genai.Client(api_key=self.api_key)
            if genai is not None and self.api_key
            else None
        )

    @property
    def is_live_llm(self) -> bool:
        return self.client is not None

    def execute_tool(
        self, name: str, tool_input: dict[str, Any], profile: UserProfile
    ) -> tuple[dict[str, Any], UserProfile, list[SchemeEvaluation]]:
        """Execute a single agent tool deterministically."""
        evaluations = evaluate_all_schemes(profile, self.schemes)

        if name == "update_profile":
            try:
                updated = profile.merge_updates(tool_input)
            except ValidationError as exc:
                return (
                    {
                        "status": "validation_error",
                        "error": str(exc.errors()[0].get("msg", "Invalid profile value")),
                        "profile": profile.model_dump(exclude_none=True),
                    },
                    profile,
                    evaluations,
                )
            evaluations = evaluate_all_schemes(updated, self.schemes)
            return (
                {"status": "updated", "profile": updated.model_dump(exclude_none=True)},
                updated,
                evaluations,
            )

        if name == "check_eligibility":
            ranked_impacts = rank_missing_fields_detailed(profile, self.schemes, top_k=2)
            top_missing = [f for f, _ in ranked_impacts]
            summary = [
                {
                    "id": ev.scheme_id,
                    "name_en": ev.scheme_name_en,
                    "name_hi": ev.scheme_name_hi,
                    "status": ev.status.value,
                    "confidence": ev.confidence.value,
                    "needs_verification": ev.needs_verification,
                    "last_verified": ev.last_verified,
                    "reasons_en": ev.reasons_en[:3],
                    "failed_rules": [
                        {
                            "field": r.field,
                            "label_en": r.label_en,
                            "label_hi": r.label_hi,
                            "user_value": r.actual_value,
                            "required_value": r.expected_value,
                            "operator": r.operator,
                            "gap": r.gap,
                            "gap_direction": r.gap_direction,
                        }
                        for r in ev.failed_rules
                    ],
                    "what_to_change_en": ev.what_to_change_en,
                    "missing_fields": ev.missing_fields,
                    "source_url": ev.source_url,
                }
                for ev in evaluations
            ]
            return (
                {
                    "total": len(evaluations),
                    "eligible_count": sum(1 for e in evaluations if e.status == EligibilityStatus.ELIGIBLE),
                    "maybe_count": sum(1 for e in evaluations if e.status == EligibilityStatus.MAYBE),
                    "next_questions_fields": top_missing,
                    "missing_field_impacts": [
                        {"field": f, "affected_maybe_schemes": cnt}
                        for f, cnt in ranked_impacts
                    ],
                    "results": summary,
                },
                profile,
                evaluations,
            )

        if name == "get_scheme_details":
            sid = tool_input.get("scheme_id", "")
            scheme = self.scheme_map.get(sid)
            if not scheme:
                return ({"error": f"Scheme '{sid}' not found."}, profile, evaluations)
            return (scheme.model_dump(), profile, evaluations)

        if name == "search_schemes_rag":
            query = tool_input.get("query", "").lower()
            matches = [
                {"id": s.id, "name_en": s.name_en, "name_hi": s.name_hi, "benefits": s.benefits, "source_url": s.source_url}
                for s in self.schemes
                if any(tok in (s.name_en + " " + s.description_en + " " + s.category).lower() for tok in query.split())
            ][:5]
            return ({"matches": matches, "note": "Keyword search active; multilingual vector RAG coming in Phase 5."}, profile, evaluations)

        if name == "optimize_benefits":
            stacking = optimize_benefits(evaluations, self.schemes)
            return (stacking.model_dump(), profile, evaluations)

        if name == "generate_form_pdf":
            sid = tool_input.get("scheme_id", "")
            scheme = self.scheme_map.get(sid)
            if not scheme:
                return ({"error": f"Scheme '{sid}' not found."}, profile, evaluations)
            return (
                {
                    "status": "ready",
                    "scheme_id": sid,
                    "scheme_name_en": scheme.name_en,
                    "form_fields": scheme.form_fields,
                    "missing_form_fields": [
                        f for f in scheme.form_fields if profile.model_dump().get(f) is None
                    ],
                    "note": "Draft PDF is available via the 'Download Draft Form PDF' button on the scheme card. Watermarked DRAFT - for assistance only.",
                },
                profile,
                evaluations,
            )

        return ({"error": f"Unknown tool: {name}"}, profile, evaluations)

    def _build_fallback_reply(
        self,
        profile: UserProfile,
        evaluations: list[SchemeEvaluation],
        new_fields: dict[str, Any],
        lang: str,
    ) -> str:
        eligible = [e for e in evaluations if e.status == EligibilityStatus.ELIGIBLE]
        maybe = [e for e in evaluations if e.status == EligibilityStatus.MAYBE]
        top_missing = rank_missing_fields(profile, self.schemes, top_k=2)

        lines: list[str] = []
        if new_fields:
            pretty = ", ".join(f"{field_label(k, lang)}: {v}" for k, v in new_fields.items())
            if lang == "hi":
                lines.append(f"धन्यवाद! मैंने यह जानकारी नोट की है: **{pretty}**।")
            else:
                lines.append(f"Thank you! I noted: **{pretty}**.")
        else:
            if lang == "hi":
                lines.append("मैंने आपकी जानकारी से सभी योजनाएं जांच ली हैं।")
            else:
                lines.append("I checked all schemes using your current profile.")

        if eligible:
            stacking = optimize_benefits(eligible, self.schemes)
            names = ", ".join(
                (s.name_hi if lang == "hi" else s.name_en) for s in stacking.recommended_schemes[:4]
            )
            if lang == "hi":
                lines.append(f"\n✅ आप **{len(eligible)} योजनाओं** के लिए पात्र दिख रहे हैं। सर्वोत्तम संयोजन: {names}।")
                if stacking.total_estimated_annual_value > 0:
                    lines.append(
                        f"💰 कुल **अनुमानित** वार्षिक नकद लाभ: **₹{stacking.total_estimated_annual_value:,.0f}/वर्ष** "
                        "(बीमा/ऋण/प्रशिक्षण अलग से सूचीबद्ध हैं)।"
                    )
                if stacking.excluded_schemes:
                    lines.append(
                        f"⚠️ {len(stacking.excluded_schemes)} योजना(एं) आपसी टकराव (overlap) के कारण अलग रखी गई हैं।"
                    )
            else:
                lines.append(f"\n✅ You appear **eligible for {len(eligible)} scheme(s)**. Best combination: {names}.")
                if stacking.total_estimated_annual_value > 0:
                    lines.append(
                        f"💰 Total **estimated** annual cash benefit: **₹{stacking.total_estimated_annual_value:,.0f}/year** "
                        "(non-quantifiable benefits like insurance/loans/training are listed separately)."
                    )
                if stacking.excluded_schemes:
                    lines.append(
                        f"⚠️ {len(stacking.excluded_schemes)} overlapping scheme(s) were excluded to avoid conflicts."
                    )
        else:
            if lang == "hi":
                lines.append(f"\n🟡 अभी **{len(maybe)} संभावित योजनाएं** हैं — पुष्टि के लिए थोड़ी और जानकारी चाहिए।")
            else:
                lines.append(f"\n🟡 There are **{len(maybe)} maybe scheme(s)** right now — a bit more info will confirm them.")

        # Ask for missing key fields (state, annual_income) first instead of guessing, max 2 per turn
        profile_dict = profile.model_dump()
        missing_key_fields = [
            f for f in ("state", "annual_income") if profile_dict.get(f) is None
        ]
        if missing_key_fields:
            qs = ", ".join(field_label(f, lang) for f in missing_key_fields[:2])
            if lang == "hi":
                lines.append(f"\nसही जांच के लिए कृपया अपनी यह ज़रूरी जानकारी बताएं: **{qs}**?")
            else:
                lines.append(f"\nTo check accurately without guessing, could you share your **{qs}**?")
        elif top_missing:
            impacts = rank_missing_fields_detailed(profile, self.schemes, top_k=2)
            qs = ", ".join(
                f"{field_label(f, lang)} ({cnt} {'योजनाएं' if lang == 'hi' else 'schemes'})"
                for f, cnt in impacts
            )
            if lang == "hi":
                lines.append(f"\nसबसे ज़रूरी अगली 1-2 जानकारी बताएं: **{qs}**?")
            else:
                lines.append(f"\nTo confirm the most schemes, could you share your **{qs}**?")

        lines.append(f"\n_{t('disclaimer', lang)}_")
        return "\n".join(lines)

    @staticmethod
    def _friendly_fallback_prefix(exc: Exception, lang: str) -> str:
        """Return a friendly EN/HI notice for 429/quota, 503, timeout, or other API failures."""
        msg = f"{type(exc).__name__}: {exc}".lower()
        if any(tok in msg for tok in ("429", "quota", "rate limit", "resource_exhausted")):
            return (
                "⚠️ Gemini API की सीमा (quota/429) पूरी हो गई है — अभी ऑफ़लाइन नियम इंजन से जांच की गई है।\n\n"
                if lang == "hi"
                else "⚠️ Gemini API quota/rate limit (429) was reached — I checked using the offline deterministic rule engine instead.\n\n"
            )
        if any(tok in msg for tok in ("503", "unavailable", "overloaded")):
            return (
                "⚠️ Gemini सेवा अभी अस्थायी रूप से उपलब्ध नहीं है (503) — ऑफ़लाइन नियम इंजन से जांच की गई है।\n\n"
                if lang == "hi"
                else "⚠️ Gemini API is temporarily unavailable (503) — I checked using the offline deterministic rule engine instead.\n\n"
            )
        if "timeout" in msg or "timed out" in msg or "deadline" in msg:
            return (
                "⚠️ Gemini API का जवाब समय पर नहीं आया (timeout) — ऑफ़लाइन नियम इंजन से जांच की गई है।\n\n"
                if lang == "hi"
                else "⚠️ Gemini API timed out — I checked using the offline deterministic rule engine instead.\n\n"
            )
        return (
            "⚠️ AI सेवा अभी उपलब्ध नहीं है — इसलिए मैंने ऑफ़लाइन नियम इंजन से जांच की है।\n\n"
            if lang == "hi"
            else f"⚠️ Gemini API was unavailable ({type(exc).__name__}), so I checked using the offline deterministic rule engine.\n\n"
        )

    def _build_gemini_tools(self) -> Any:
        """Convert TOOLS schema list into Google GenAI FunctionDeclaration tool."""
        declarations = [
            genai_types.FunctionDeclaration(
                name=tool_def["name"],
                description=tool_def["description"],
                parameters_json_schema=tool_def["input_schema"],
            )
            for tool_def in TOOLS
        ]
        return genai_types.Tool(function_declarations=declarations)

    def respond(
        self,
        user_message: str,
        history: list[dict[str, str]],
        profile: UserProfile,
        lang: str | None = None,
    ) -> tuple[str, UserProfile, list[SchemeEvaluation]]:
        """Process a user turn and return (assistant_reply, updated_profile, evaluations)."""
        active_lang = lang or detect_language(user_message)

        if self.client is not None:
            try:
                return self._respond_gemini(user_message, history, profile, active_lang)
            except Exception as exc:
                # Graceful error handling with fallback to deterministic engine
                fallback_updates = extract_profile_fallback(user_message)
                updated_profile = profile.merge_updates(fallback_updates)
                evals = evaluate_all_schemes(updated_profile, self.schemes)
                prefix = self._friendly_fallback_prefix(exc, active_lang)
                reply = prefix + self._build_fallback_reply(updated_profile, evals, fallback_updates, active_lang)
                return reply, updated_profile, evals

        # Offline / Demo Mode (no API key required)
        fallback_updates = extract_profile_fallback(user_message)
        updated_profile = profile.merge_updates(fallback_updates)
        evals = evaluate_all_schemes(updated_profile, self.schemes)
        reply = self._build_fallback_reply(updated_profile, evals, fallback_updates, active_lang)
        return reply, updated_profile, evals

    def _respond_gemini(
        self,
        user_message: str,
        history: list[dict[str, str]],
        profile: UserProfile,
        lang: str,
    ) -> tuple[str, UserProfile, list[SchemeEvaluation]]:
        contents: list[Any] = []
        for m in history[-8:]:
            role = m.get("role")
            text = m.get("content", "")
            if role in ("user", "assistant") and text:
                g_role = "model" if role == "assistant" else "user"
                contents.append(
                    genai_types.Content(
                        role=g_role,
                        parts=[genai_types.Part.from_text(text=text)],
                    )
                )

        profile_context = f"\n[Current profile JSON: {json.dumps(profile.model_dump(exclude_none=True))}]"
        lang_hint = f"\n[Preferred reply language: {'Hindi' if lang == 'hi' else 'English'}]"
        contents.append(
            genai_types.Content(
                role="user",
                parts=[genai_types.Part.from_text(text=user_message + profile_context + lang_hint)],
            )
        )

        config = genai_types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=[self._build_gemini_tools()],
            temperature=0.2,
            max_output_tokens=900,
        )

        current_profile = profile
        evaluations = evaluate_all_schemes(current_profile, self.schemes)
        final_text = ""

        # Function-calling loop (capped to 4 turns for safety)
        for _ in range(4):
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=contents,
                config=config,
            )

            function_calls = getattr(response, "function_calls", None) or []
            if not function_calls:
                final_text = (getattr(response, "text", None) or "").strip()
                break

            # Append model turn (containing function calls)
            candidates = getattr(response, "candidates", None) or []
            if candidates and getattr(candidates[0], "content", None) is not None:
                contents.append(candidates[0].content)

            fn_response_parts = []
            for fc in function_calls:
                fc_args = dict(fc.args) if getattr(fc, "args", None) else {}
                result, current_profile, evaluations = self.execute_tool(
                    fc.name, fc_args, current_profile
                )
                fn_response_parts.append(
                    genai_types.Part.from_function_response(
                        name=fc.name,
                        response=result,
                    )
                )

            contents.append(genai_types.Content(role="user", parts=fn_response_parts))

        if not final_text:
            final_text = self._build_fallback_reply(current_profile, evaluations, {}, lang)

        return final_text, current_profile, evaluations
