"""Haqdaar — Streamlit entry point."""

from __future__ import annotations

import hashlib

import streamlit as st

from core.agent import YojanaMitraAgent
from core.eligibility import evaluate_all_schemes, load_schemes
from core.i18n import SAMPLE_PROMPTS, detect_language, field_label, t
from core.pdf_filler import generate_draft_pdf
from core.profile import EligibilityStatus, Scheme, SchemeEvaluation, UserProfile
from core.stacking import StackingResult, optimize_benefits
from core.voice import get_stt_mode, is_stt_available, synthesize_speech, transcribe_audio

st.set_page_config(
    page_title="Haqdaar — Apna haq, apni bhasha mein.",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Dark theme + amber (#FFB547) polish matching pitch deck, with Hindi font support
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;600;700&family=Inter:wght@400;600;700&display=swap');
    html, body, [class*="css"] {
        font-family: 'Inter', 'Noto Sans Devanagari', sans-serif;
    }
    .hero-banner {
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-left: 5px solid #FFB547;
        color: #f8fafc;
        padding: 1.25rem 1.5rem;
        border-radius: 14px;
        margin-bottom: 1rem;
    }
    .hero-banner h1 { margin: 0; font-size: 2rem; color: #FFB547; letter-spacing: -0.02em; }
    .hero-tagline { margin: 0.2rem 0 0.35rem; font-size: 1.05rem; font-weight: 600; color: #f8fafc; }
    .hero-sub { margin: 0; font-size: 0.92rem; color: #cbd5e1; }
    .impact-box {
        background: #1e293b;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 0.75rem 1rem;
        text-align: center;
    }
    .impact-num { font-size: 1.22rem; font-weight: 700; color: #FFB547; }
    .impact-lbl { font-size: 0.8rem; color: #cbd5e1; margin-top: 0.15rem; }
    .mode-pill {
        display: inline-block;
        padding: 0.25rem 0.7rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        margin-top: 0.35rem;
    }
    .mode-live { background: rgba(34, 197, 94, 0.16); color: #86efac; border: 1px solid rgba(34, 197, 94, 0.45); }
    .mode-offline { background: rgba(255, 181, 71, 0.15); color: #FFB547; border: 1px solid rgba(255, 181, 71, 0.45); }
    .hiw-card {
        background: #1e293b;
        border: 1px solid #334155;
        border-left: 3px solid #FFB547;
        border-radius: 10px;
        padding: 0.8rem 1rem;
        margin-bottom: 0.65rem;
    }
    .hiw-title { font-weight: 700; color: #f8fafc; font-size: 0.96rem; margin-bottom: 0.15rem; }
    .hiw-desc { color: #cbd5e1; font-size: 0.86rem; }
    .scheme-card {
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 0.95rem 1.1rem;
        margin-bottom: 0.75rem;
        background: #1e293b;
    }
    .scheme-card h4 { color: #f8fafc !important; }
    .scheme-card p { color: #cbd5e1 !important; }
    .badge {
        display: inline-block;
        padding: 0.2rem 0.6rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        margin-right: 0.4rem;
    }
    .badge-eligible { background: rgba(34, 197, 94, 0.18); color: #86efac; }
    .badge-maybe { background: rgba(255, 181, 71, 0.18); color: #fde68a; }
    .badge-not_eligible { background: rgba(239, 68, 68, 0.18); color: #fca5a5; }
    .badge-cat { background: rgba(56, 189, 248, 0.16); color: #7dd3fc; }
    .badge-conf-high { background: rgba(167, 139, 250, 0.18); color: #c4b5fd; }
    .badge-conf-medium { background: rgba(251, 146, 60, 0.18); color: #fdba74; }
    .badge-conf-low { background: rgba(148, 163, 184, 0.18); color: #cbd5e1; }
    .verify-note {
        margin-top: 0.35rem;
        padding: 0.35rem 0.6rem;
        border-radius: 8px;
        background: rgba(255, 181, 71, 0.12);
        border: 1px solid rgba(255, 181, 71, 0.4);
        color: #fde68a;
        font-size: 0.8rem;
    }
    .stack-panel {
        background: linear-gradient(135deg, rgba(16, 185, 129, 0.16) 0%, rgba(255, 181, 71, 0.10) 100%);
        border: 1.5px solid rgba(52, 211, 153, 0.5);
        border-radius: 14px;
        padding: 0.95rem 1.15rem;
        margin-bottom: 0.85rem;
    }
    .stack-panel h4 { color: #6ee7b7 !important; }
    .stack-panel p, .stack-panel div { color: #e2e8f0; }
    .stack-total {
        font-size: 1.35rem;
        font-weight: 700;
        color: #FFB547 !important;
        margin: 0.25rem 0;
    }
    .chip-caption { font-size: 0.78rem; color: #94a3b8; margin-top: 0.25rem; text-align: center; }
    .stButton > button { border-radius: 10px; font-weight: 600; }
    </style>
    """,
    unsafe_allow_html=True,
)


def _init_state() -> None:
    if "schemes" not in st.session_state:
        st.session_state.schemes = load_schemes()
    if "agent" not in st.session_state:
        st.session_state.agent = YojanaMitraAgent(st.session_state.schemes)
    if "profile" not in st.session_state:
        st.session_state.profile = UserProfile()
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "evaluations" not in st.session_state:
        st.session_state.evaluations = []
    if "lang" not in st.session_state:
        st.session_state.lang = "en"
    if "lang_manual" not in st.session_state:
        st.session_state.lang_manual = False
    if "doc_checks" not in st.session_state:
        st.session_state.doc_checks = {}
    if "last_audio_hash" not in st.session_state:
        st.session_state.last_audio_hash = None
    if "pending_transcript" not in st.session_state:
        st.session_state.pending_transcript = ""
    if "audio_cache" not in st.session_state:
        st.session_state.audio_cache = {}


def _reset_session() -> None:
    st.session_state.profile = UserProfile()
    st.session_state.messages = []
    st.session_state.evaluations = []
    st.session_state.doc_checks = {}
    st.session_state.last_audio_hash = None
    st.session_state.pending_transcript = ""
    st.session_state.audio_cache = {}


def _process_user_text(text: str) -> None:
    cleaned = (text or "").strip()
    if not cleaned:
        st.warning(t("empty_input_warning", st.session_state.lang))
        return

    if st.session_state.lang_manual:
        active_lang = st.session_state.lang
    else:
        active_lang = detect_language(cleaned)
        st.session_state.lang = active_lang
    st.session_state.messages.append({"role": "user", "content": cleaned})

    try:
        agent: YojanaMitraAgent = st.session_state.agent
        reply, updated_profile, evaluations = agent.respond(
            user_message=cleaned,
            history=st.session_state.messages[:-1],
            profile=st.session_state.profile,
            lang=active_lang,
        )
        st.session_state.profile = updated_profile
        st.session_state.evaluations = evaluations
        st.session_state.messages.append({"role": "assistant", "content": reply})
    except Exception:
        st.session_state.messages.append(
            {"role": "assistant", "content": t("unexpected_error", active_lang)}
        )


def _load_scripted_demo() -> None:
    """Instant offline scripted demo showcasing eligibility + stacking conflict resolution."""
    _reset_session()
    demo_profile = UserProfile(
        age=65,
        gender="female",
        state="Rajasthan",
        area_type="rural",
        is_bpl=True,
        has_disability=True,
        disability_percentage=80,
        annual_income=60000,
        owns_pucca_house=False,
        has_lpg_connection=False,
        has_bank_account=True,
    )
    schemes: list[Scheme] = st.session_state.schemes
    evals = evaluate_all_schemes(demo_profile, schemes)
    agent: YojanaMitraAgent = st.session_state.agent
    lang = st.session_state.lang

    demo_msg = (
        "मेरी उम्र 65 साल है, मैं राजस्थान के गांव से महिला हूँ, BPL कार्ड है, 80% दिव्यांगता है, कच्चा मकान है, गैस नहीं है और आय ₹60,000 है।"
        if lang == "hi"
        else "I am a 65 year old woman from rural Rajasthan. I have a BPL card, 80% disability, no pucca house, no LPG connection, bank account, and annual income ₹60,000."
    )
    reply = agent._build_fallback_reply(
        demo_profile, evals, demo_profile.model_dump(exclude_none=True), lang
    )
    st.session_state.profile = demo_profile
    st.session_state.evaluations = evals
    st.session_state.messages = [
        {"role": "user", "content": demo_msg},
        {"role": "assistant", "content": reply},
    ]


def _fmt_num_val(val: object, lang: str) -> str:
    if isinstance(val, bool):
        return ("हाँ" if val else "नहीं") if lang == "hi" else ("Yes" if val else "No")
    if isinstance(val, (int, float)):
        return f"{val:,.0f}" if float(val).is_integer() else f"{val:,.2f}"
    if isinstance(val, list):
        return ", ".join(str(x) for x in val)
    return str(val)


def _render_stacking_panel(stack: StackingResult, lang: str) -> None:
    """Signature Feature UI: Best conflict-free combination above scheme cards."""
    if not stack.recommended_schemes:
        return

    total_str = f"₹{stack.total_estimated_annual_value:,.0f}{t('stack_per_year', lang)}"
    st.markdown(
        f"""
        <div class="stack-panel">
            <h4 style="margin:0; color:#064e3b;">✨ {t('stack_title', lang)}</h4>
            <p style="margin:0.15rem 0 0.35rem 0; font-size:0.84rem; color:#334155;">
                {t('stack_subtitle', lang)}
            </p>
            <div style="font-size:0.78rem; color:#475569;">{t('stack_total_label', lang)}</div>
            <div class="stack-total">{total_str}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(f"**✅ {t('stack_recommended', lang)} ({len(stack.recommended_schemes)})**")
    for item in stack.quantifiable_schemes:
        nm = item.name_hi if lang == "hi" else item.name_en
        st.write(
            f"- **{nm}** — `₹{item.estimated_annual_value:,.0f}` {t('stack_per_year', lang)}"
        )

    if stack.non_quantifiable_schemes:
        st.markdown(f"**🧩 {t('stack_non_quant', lang)}**")
        for item in stack.non_quantifiable_schemes:
            nm = item.name_hi if lang == "hi" else item.name_en
            btype = (item.benefit_type or "benefit").replace("_", " ").title()
            st.write(f"- **{nm}** ({btype}, _{t('stack_not_summed_tag', lang)}_) — {item.benefits}")

    with st.expander(f"🔎 {t('stack_why_expander', lang)}", expanded=bool(stack.excluded_schemes)):
        st.caption(stack.note_hi if lang == "hi" else stack.note_en)
        if stack.excluded_schemes:
            st.markdown(f"**⚠️ {t('stack_excluded_title', lang)}**")
            for ex in stack.excluded_schemes:
                ex_nm = ex.name_hi if lang == "hi" else ex.name_en
                win_nm = ex.conflict_with_name_hi if lang == "hi" else ex.conflict_with_name_en
                reason = ex.reason_hi if lang == "hi" else ex.reason_en
                st.warning(f"**{ex_nm}** ↔ **{win_nm}**  \n{reason}")
        else:
            st.success(t("stack_no_conflicts", lang))


def _render_scheme_card(ev: SchemeEvaluation, scheme: Scheme, lang: str) -> None:
    name = ev.scheme_name_hi if lang == "hi" else ev.scheme_name_en
    status_label = t(f"status_{ev.status.value}", lang)
    badge_cls = f"badge-{ev.status.value}"
    cat_label = scheme.category.replace("_", " ").title()
    conf_label = t(f"confidence_{ev.confidence.value}", lang)
    conf_cls = f"badge-conf-{ev.confidence.value}"

    reasons = ev.reasons_hi if lang == "hi" else ev.reasons_en
    primary_reason = reasons[0] if reasons else ""
    verify_html = (
        f'<div class="verify-note">⚠️ {t("needs_verification_warning", lang)}</div>'
        if ev.needs_verification
        else ""
    )

    st.markdown(
        f"""
        <div class="scheme-card">
            <div>
                <span class="badge {badge_cls}">{status_label}</span>
                <span class="badge badge-cat">{cat_label}</span>
                <span class="badge {conf_cls}">{t('confidence_label', lang)}: {conf_label}</span>
            </div>
            <h4 style="margin:0.45rem 0 0.25rem 0; color:#0f172a;">{name}</h4>
            <p style="margin:0.15rem 0; font-size:0.9rem; color:#334155;">
                <strong>{t('benefits_label', lang)}:</strong> {scheme.benefits}
            </p>
            <p style="margin:0.2rem 0 0 0; font-size:0.86rem; color:#475569;">
                <strong>{t('reason_label', lang)}:</strong> {primary_reason}
            </p>
            <p style="margin:0.25rem 0 0 0; font-size:0.78rem; color:#64748b;">
                🗓️ {t('last_verified_label', lang)}: <strong>{ev.last_verified}</strong>
            </p>
            {verify_html}
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Expandable Phase 3 detail panel: Why not eligible, Checklist, How to Apply, Official Links
    with st.expander(f"📋 {t('details_expander', lang)} — {name}", expanded=False):
        if ev.missing_fields:
            missing_txt = ", ".join(field_label(f, lang) for f in ev.missing_fields)
            st.warning(f"{t('missing_info_note', lang)} {missing_txt}")

        # Structured "Why not eligible?" breakdown for FAIL rules
        if ev.failed_rules:
            st.markdown(f"**❌ {t('why_not_eligible_title', lang)}**")
            for r in ev.failed_rules:
                r_label = r.label_hi if lang == "hi" else r.label_en
                u_val = _fmt_num_val(r.actual_value, lang)
                req_val = f"{r.operator} {_fmt_num_val(r.expected_value, lang)}"
                if r.gap is not None and r.gap_direction:
                    dir_lbl = (
                        t("gap_over_label", lang)
                        if r.gap_direction == "over"
                        else t("gap_under_label", lang)
                    )
                    gap_txt = f" | **{t('rule_difference', lang)}:** `{_fmt_num_val(r.gap, lang)}` ({dir_lbl})"
                else:
                    gap_txt = ""
                st.error(
                    f"**{r_label}**  \n"
                    f"{t('rule_user_value', lang)}: `{u_val}` | "
                    f"{t('rule_required_value', lang)}: `{req_val}`{gap_txt}"
                )

        # Document checklist with session-persisted checkboxes and progress bar
        if scheme.required_documents:
            st.markdown(f"**🗂️ {t('documents_title', lang)}**")
            checked_count = 0
            total_docs = len(scheme.required_documents)
            for idx, doc in enumerate(scheme.required_documents):
                doc_key = f"doc_{scheme.id}_{idx}"
                doc_label = doc.name_hi if lang == "hi" else doc.name_en
                prev = bool(st.session_state.doc_checks.get(doc_key, False))
                val = st.checkbox(doc_label, value=prev, key=doc_key)
                st.session_state.doc_checks[doc_key] = val
                if val:
                    checked_count += 1
            st.progress(checked_count / total_docs)
            st.caption(
                t("documents_progress", lang).format(done=checked_count, total=total_docs)
            )

        # Step-by-step how to apply
        if scheme.how_to_apply:
            st.markdown(f"**🧭 {t('how_to_apply_title', lang)}**")
            for step_idx, step_text in enumerate(scheme.how_to_apply, start=1):
                st.write(f"{step_idx}. {step_text}")

        # Full rule-by-rule reasons
        if reasons:
            st.markdown(f"**🔎 {t('reason_label', lang)}**")
            for r_txt in reasons:
                st.write(f"- {r_txt}")

        # Official Apply & Source links + Draft PDF download
        btn1, btn2 = st.columns(2)
        with btn1:
            st.link_button(
                f"🚀 {t('official_apply_btn', lang)}",
                ev.apply_url,
                use_container_width=True,
            )
        with btn2:
            st.link_button(
                f"🔗 {t('official_source_btn', lang)}",
                ev.source_url,
                use_container_width=True,
            )

        pdf_bytes = generate_draft_pdf(scheme, st.session_state.profile, lang=lang)
        a_col, b_col = st.columns([1.4, 1])
        with a_col:
            st.download_button(
                label=f"📄 {t('download_pdf_btn', lang)}",
                data=pdf_bytes,
                file_name=f"haqdaar_draft_{scheme.id}.pdf",
                mime="application/pdf",
                use_container_width=True,
                key=f"pdf_{scheme.id}_{ev.status.value}",
            )
        with b_col:
            tts_key = f"tts_scheme_{scheme.id}_{lang}"
            if st.button(f"🔊 {t('listen_btn', lang)}", use_container_width=True, key=f"btn_{tts_key}"):
                speak_text = (
                    f"{name}. {t('benefits_label', lang)}: {scheme.benefits}. "
                    f"{t('reason_label', lang)}: {primary_reason}"
                )
                mp3, err_key = synthesize_speech(speak_text, lang=lang)
                if mp3:
                    st.session_state.audio_cache[tts_key] = mp3
                else:
                    st.warning(t(err_key or "tts_error", lang))
            if tts_key in st.session_state.audio_cache:
                st.audio(st.session_state.audio_cache[tts_key], format="audio/mp3")


def main() -> None:
    _init_state()
    lang: str = st.session_state.lang
    schemes: list[Scheme] = st.session_state.schemes
    scheme_map: dict[str, Scheme] = {s.id: s for s in schemes}
    agent: YojanaMitraAgent = st.session_state.agent

    # Sidebar: language toggle, mode badge, detected profile, privacy note, reset
    with st.sidebar:
        st.markdown(f"### {t('app_title', lang)}")

        if agent.is_live_llm:
            st.markdown(
                f'<span class="mode-pill mode-live">● {t("sidebar_mode_live", lang)}</span>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f'<span class="mode-pill mode-offline">● {t("sidebar_mode_fallback", lang)}</span>',
                unsafe_allow_html=True,
            )

        st.write("")
        lang_options = {"English": "en", "हिन्दी": "hi"}
        current_label = "हिन्दी" if lang == "hi" else "English"
        picked_label = st.radio(
            t("sidebar_lang_label", lang),
            options=list(lang_options.keys()),
            index=list(lang_options.keys()).index(current_label),
            horizontal=True,
            key="lang_toggle_radio",
        )
        picked_code = lang_options[picked_label]
        if picked_code != lang:
            st.session_state.lang = picked_code
            st.session_state.lang_manual = True
            st.rerun()
        st.caption(t("lang_auto_note", lang))

        st.divider()
        st.markdown(f"#### {t('sidebar_profile', lang)}")
        known = st.session_state.profile.model_dump(exclude_none=True)
        if known:
            for k, v in known.items():
                st.write(f"• **{field_label(k, lang)}**: `{v}`")
        else:
            st.caption(t("sidebar_no_profile", lang))

        st.divider()
        st.markdown(f"#### ⚡ {t('sidebar_demo_title', lang)}")
        if st.button(f"▶️ {t('sidebar_demo_btn', lang)}", use_container_width=True):
            _load_scripted_demo()
            st.rerun()
        st.caption(t("sidebar_demo_caption", lang))

        st.divider()
        st.markdown(f"#### 🔒 {t('sidebar_privacy_title', lang)}")
        st.caption(t("sidebar_privacy_text", lang))

        if st.button(f"🔄 {t('sidebar_reset', lang)}", use_container_width=True):
            _reset_session()
            st.rerun()

    # Hero & Stat Cards
    st.markdown(
        f"""
        <div class="hero-banner">
            <h1>{t('app_title', lang)}</h1>
            <p class="hero-tagline">{t('app_tagline', lang)}</p>
            <p class="hero-sub">{t('app_subtitle', lang)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            f'<div class="impact-box"><div class="impact-num">{len(schemes)} {t("impact_schemes", lang)}</div>'
            f'<div class="impact-lbl">Central Government</div></div>',
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f'<div class="impact-box"><div class="impact-num">{t("impact_languages", lang)}</div>'
            f'<div class="impact-lbl">{t("impact_languages_sub", lang)}</div></div>',
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f'<div class="impact-box"><div class="impact-num">{t("impact_privacy", lang)}</div>'
            f'<div class="impact-lbl">{t("impact_privacy_val", lang)}</div></div>',
            unsafe_allow_html=True,
        )

    st.write("")
    st.caption(f"**{t('try_examples', lang)}**")
    chip_cols = st.columns(len(SAMPLE_PROMPTS))
    for col, sample in zip(chip_cols, SAMPLE_PROMPTS):
        label = sample["label_hi"] if lang == "hi" else sample["label_en"]
        caption = sample["caption_hi"] if lang == "hi" else sample["caption_en"]
        with col:
            if st.button(label, use_container_width=True, key=f"chip_{sample['label_en']}"):
                _process_user_text(sample["text"])
                st.rerun()
            st.markdown(f'<div class="chip-caption">{caption}</div>', unsafe_allow_html=True)

    st.divider()

    # Split Layout: Left = Chat, Right = Results Panel
    left_col, right_col = st.columns([1.05, 1.15], gap="large")

    with left_col:
        st.subheader(f"💬 {t('chat_header', lang)}")
        chat_box = st.container(height=420)
        with chat_box:
            if not st.session_state.messages:
                st.info(t("empty_results", lang))
            for msg in st.session_state.messages:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])

        # Voice Input (local faster-whisper first, Gemini cloud fallback)
        stt_mode = get_stt_mode()
        if stt_mode != "none":
            audio_val = st.audio_input(t("voice_input_label", lang), key="mic_recorder")
            if stt_mode == "cloud":
                st.caption(t("voice_cloud_privacy_caption", lang))
            if audio_val is not None:
                audio_bytes = audio_val.getvalue()
                audio_hash = hashlib.md5(audio_bytes).hexdigest()
                if audio_hash != st.session_state.last_audio_hash:
                    st.session_state.last_audio_hash = audio_hash
                    with st.spinner(t("voice_transcribing", lang)):
                        transcript, err_key = transcribe_audio(audio_bytes, lang_hint="hi")
                    if transcript:
                        st.session_state.pending_transcript = transcript
                    else:
                        st.warning(t(err_key or "voice_stt_error", lang))
        else:
            st.caption(f"🎤 {t('voice_stt_unavailable', lang)}")

        # Editable transcript box so user can correct mis-hearings before sending
        if st.session_state.pending_transcript:
            edited = st.text_area(
                t("voice_edit_label", lang),
                value=st.session_state.pending_transcript,
                key="pending_transcript_editor",
                height=80,
            )
            send_col, clear_col = st.columns([2, 1])
            if send_col.button(f"📤 {t('voice_send_btn', lang)}", use_container_width=True, key="send_transcript_btn"):
                st.session_state.pending_transcript = ""
                _process_user_text(edited)
                st.rerun()
            if clear_col.button(f"✖ {t('voice_discard_btn', lang)}", use_container_width=True, key="clear_transcript_btn"):
                st.session_state.pending_transcript = ""
                st.rerun()

        user_input = st.chat_input(t("chat_placeholder", lang))
        if user_input:
            _process_user_text(user_input)
            st.rerun()

        # Listen button for latest assistant answer
        last_assistant = next(
            (m["content"] for m in reversed(st.session_state.messages) if m["role"] == "assistant"),
            None,
        )
        if last_assistant:
            sum_tts_key = f"tts_last_reply_{len(st.session_state.messages)}_{lang}"
            if st.button(f"🔊 {t('listen_summary_btn', lang)}", key=f"btn_{sum_tts_key}"):
                mp3, err_key = synthesize_speech(last_assistant, lang=lang)
                if mp3:
                    st.session_state.audio_cache[sum_tts_key] = mp3
                else:
                    st.warning(t(err_key or "tts_error", lang))
            if sum_tts_key in st.session_state.audio_cache:
                st.audio(st.session_state.audio_cache[sum_tts_key], format="audio/mp3")

    with right_col:
        st.subheader(f"📋 {t('results_header', lang)}")
        evals: list[SchemeEvaluation] = st.session_state.evaluations
        if not evals:
            st.markdown(f"#### {t('how_it_works_title', lang)}")
            for n in (1, 2, 3):
                st.markdown(
                    f"""
                    <div class="hiw-card">
                        <div class="hiw-title">{t(f'hiw_step{n}_title', lang)}</div>
                        <div class="hiw-desc">{t(f'hiw_step{n}_desc', lang)}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        else:
            eligible = [e for e in evals if e.status == EligibilityStatus.ELIGIBLE]
            maybe = [e for e in evals if e.status == EligibilityStatus.MAYBE]
            not_elig = [e for e in evals if e.status == EligibilityStatus.NOT_ELIGIBLE]

            m1, m2, m3 = st.columns(3)
            m1.metric(f"✅ {t('status_eligible', lang)}", len(eligible))
            m2.metric(f"🟡 {t('status_maybe', lang)}", len(maybe))
            m3.metric(f"🔴 {t('status_not_eligible', lang)}", len(not_elig))

            # Phase 4 Signature Feature: Benefit Stacking Optimizer Panel
            if eligible:
                stack_result = optimize_benefits(eligible, schemes)
                _render_stacking_panel(stack_result, lang)
                st.write("")

            # Show Eligible first, then Maybe, then collapsed Not Eligible count
            for ev in eligible + maybe:
                _render_scheme_card(ev, scheme_map[ev.scheme_id], lang)

            if not_elig:
                with st.expander(f"🔴 {t('status_not_eligible', lang)} ({len(not_elig)})", expanded=False):
                    for ev in not_elig:
                        _render_scheme_card(ev, scheme_map[ev.scheme_id], lang)

            st.caption(f"ℹ️ {t('disclaimer', lang)}")


if __name__ == "__main__":
    main()
