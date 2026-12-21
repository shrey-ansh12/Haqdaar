# Haqdaar

> **Apna haq, apni bhasha mein.** Speak or type in Hindi or English to find Indian government schemes you are eligible for, see why (and why not, with exact numeric gaps), optimize **conflict-free benefit stacking**, tick off required documents, and download a pre-filled **DRAFT** application PDF — with **zero server-side data storage**.

---

## ✨ Key Features
1. **Hybrid Anti-Hallucination AI:** Deterministic JSON rule engine (`core/eligibility.py`) decides eligibility. The LLM (`core/agent.py`, **Google Gemini** via `google-genai` function calling) is used **only** for profile extraction, explanation, and conversation.
2. **Signature Feature — Benefit Stacking Optimizer (`core/stacking.py`):** Pure-Python exact optimizer that detects documented overlaps/conflicts (e.g., `NMMS ↔ Post-Matric SC`, `IGNOAPS ↔ IGNDPS`, `PMAY-G ↔ PMAY-U`), picks the conflict-free combination maximizing **estimated** recurring annual cash benefit, and lists non-quantifiable benefits (insurance cover, loans, training) separately without summing them.
3. **Explainable `"Why Not Eligible?"`:** Exact code-computed numeric gaps (`280,000 vs limit 250,000, difference 30,000 over limit`) and clear rule-by-rule reasons in English & Hindi.
4. **Smart Follow-Up Questions:** Ranks missing fields by how many `"maybe"` schemes they unlock and asks **at most 2** questions per turn.
5. **Document Checklist & Step-by-Step Guide:** Per-scheme session-persisted checkboxes (`2/4 documents ready`), numbered steps, official Apply & Source links, `last_verified` date, confidence badge (`High`/`Medium`/`Low`), and honest `needs_verification` warnings.
6. **In-Memory Hindi/English Draft PDF (`core/pdf_filler.py`):** ReportLab + bundled **Noto Sans Devanagari** font (`assets/fonts/`). Watermarked `"DRAFT - for assistance only. Submit on the official portal."` Missing fields are left blank with hints — never invented.
7. **Voice + Instant Language Toggle (`core/voice.py`, `core/i18n.py`):** `faster-whisper` STT (optional local install) + `gTTS` MP3 playback with safe text fallbacks; full English ↔ हिन्दी sidebar toggle.
8. **Offline / Scripted Demo Mode:** Works even without `GEMINI_API_KEY` or internet via a local HI/EN/Hinglish extractor and a 1-click **"Load Sample Conflict Demo"** button in the sidebar.
9. **Privacy by Design:** Zero personal data persisted on disk or server. Profiles, checklists, PDFs, and TTS audio live solely in session memory (optional local STT creates a short-lived temp WAV deleted immediately in a `finally` block). **Note:** When Live AI mode (`GEMINI_API_KEY`) is enabled, your chat text is sent to the Google Gemini API to extract profile fields and generate explanations; when local `faster-whisper` is unavailable, recorded voice audio (capped at 30s / 2 MB) is sent to Google Gemini for transcription.

---

## 🏗️ Architecture

```mermaid
flowchart TD
    U["Citizen (Text / Mic / 1-Click Demo)"] --> UI["Streamlit UI (app.py)"]
    UI --> V["Voice Layer (core/voice.py: faster-whisper / gTTS)"]
    UI --> A["Gemini Function-Calling Agent (core/agent.py)"]
    A -->|"update_profile"| P["Pydantic UserProfile (core/profile.py)"]
    A -->|"check_eligibility"| E["Deterministic Rule Engine (core/eligibility.py)"]
    E --> D[("data/schemes.json (15 Central Schemes)")]
    A -->|"optimize_benefits"| S["Benefit Stacking Optimizer (core/stacking.py)"]
    A -->|"generate_form_pdf"| PDF["Draft PDF Generator (core/pdf_filler.py + Noto Devanagari)"]
    E --> UI
    S --> UI
    PDF --> UI
```

---

## 🚀 Setup & Run Locally

```powershell
# 1. Install pinned dependencies
pip install -r requirements.txt

# 2. (Optional) Configure live Google Gemini API
copy .env.example .env
# Edit .env and add GEMINI_API_KEY and MODEL_NAME (also supports Streamlit secrets)

# 3. (Optional) Enable local Hindi/English microphone transcription
pip install faster-whisper==1.1.1

# 4. Run the app
streamlit run app.py
```

### Run Tests & Evaluation Harness
```powershell
pytest -v
python eval/run_eval.py   # Writes slide-ready report to eval/RESULTS.md
```

---

## 📊 Evaluation Results

From [`eval/RESULTS.md`](eval/RESULTS.md):

| Metric | Dataset Size | Correct / Total | Accuracy |
| --- | ---: | ---: | ---: |
| Eligibility Engine (Deterministic) | 42 hand-labeled profiles | 122 / 122 | **100.0%** |
| Profile Extraction (HI / EN / Hinglish Fallback) | 32 sentences | 162 / 162 | **100.0%** |

> *The eval harness caught 4 real bugs during Phase 6 (sentence-wide Hindi negation scoping, missing `"no land"` / `"bank nahi"` triggers, and mother vs. daughter age matching). All 4 were fixed in `core/agent.py` without modifying labels.*

---

## ⚠️ Data Verification Note
Scheme rules, thresholds, and URLs in `data/schemes.json` are sourced from official government portals (`pmkisan.gov.in`, `pmfby.gov.in`, `pmjay.gov.in`, `pmayg.nic.in`, `pmay-urban.gov.in`, `pmuy.gov.in`, `nsiindia.gov.in`, `npscra.nsdl.co.in`, `nsap.nic.in`, `skillindiadigital.gov.in`, `mudra.org.in`, `scholarships.gov.in`, `standupmitra.in`). Because state top-ups and SECC/portal rules evolve, **all scheme details must be verified against official portals (e.g., [myscheme.gov.in](https://www.myscheme.gov.in/)) before real-world use**. Any rule or value with nuanced/variable criteria is marked `"needs_verification": true` and surfaced honestly in the UI.

Expected labels in `eval/profiles.json` are hand-derived from documented rules and should also be reviewed by a team member against official portals.

---

## 🎬 2–3 Minute Demo Script
1. **Hook (20s):** *"Citizens don't fail to get government benefits because schemes don't exist — they fail because forms are confusing, English-heavy, and AI chatbots hallucinate eligibility. Meet Haqdaar."*
2. **Demo 1 — Hinglish Intake + Conflict Resolution (45s):** Click **`Priya, 19, student (UP)`**. Show:
   - Auto-detected Hindi UI & structured profile in sidebar.
   - **`Best Combination for You`** panel above the cards: `NMMS (₹12,000/yr estimated)` chosen, `Post-Matric SC` flagged as overlapping/excluded with reason, `PMKVY` & `Stand-Up India` listed separately (`not summed`).
3. **Demo 2 — Farmer Stacking & Senior+Disability Conflict (40s):** Click **`Ramesh, small farmer`** to show stacked benefits (`PM-KISAN + PMFBY + Ayushman + PMAY-G`), or click **`Sunita, 68, widow, disability`** / **`Load Sample Conflict Demo`** in the sidebar (works 100% offline!) to show `IGNDPS (₹3,600/yr)` winning over `IGNOAPS (₹2,400/yr)` with clear NSAP overlap warning.
4. **Demo 3 — Explainability, Checklist & Hindi Draft PDF (45s):** Expand a **Not Eligible** card to show exact numeric gap (`over limit` / `below minimum`). Tick 2 document checkboxes (`2/4 documents ready`). Click **`Download Draft Form PDF`** and open it to show the red **DRAFT** watermark, Devanagari Hindi text, and blank-with-hint fields. Click **`Listen`** for Hindi/English audio playback.
5. **Proof & Privacy (20s):** Show `eval/RESULTS.md` (`122/122` eligibility, `162/162` extraction across 42 profiles & 32 HI/EN/Hinglish sentences) and highlight the sidebar **Zero Server Data** privacy promise.

---

## ❓ 6 Judge-Style Q&A

**Q1. How do you stop the LLM from hallucinating eligibility?**  
**A:** The LLM *never* decides eligibility. Every check runs deterministically in `core/eligibility.py` against structured JSON rules, and every stacking conflict runs in `core/stacking.py`. The LLM only extracts user facts, calls tools, and translates structured tool output into warm, simple language.

**Q2. What makes Benefit Stacking Optimizer different from a normal scheme finder?**  
**A:** Normal portals return a flat list — citizens often waste time applying to mutually exclusive schemes (like `IGNOAPS` vs `IGNDPS` or two NSP scholarships). Our exact branch-and-bound solver finds the highest-value **conflict-free** set and strictly separates non-quantifiable benefits (insurance/loans) so totals are never inflated.

**Q3. How accurate is your system? Isn't testing your own engine circular?**  
**A:** We built an independent eval harness (`eval/profiles.json` + `eval/extraction_cases.json`) with 42 hand-labeled profiles and 32 Hindi/English/Hinglish sentences — never generated by running our engine. It even caught 4 real extraction bugs that we fixed in code, bringing extraction from `97.5%` to `100.0%`.

**Q4. Do you store sensitive citizen data like Aadhaar or income on your servers?**  
**A:** No. Our agent is instructed never to ask for Aadhaar, PAN, or bank numbers. Profiles, document checklists, draft PDFs, and TTS audio exist only in memory during the browser session and are wiped on Reset.

**Q5. What happens if the internet, Gemini API, or microphone fails during a rural user's session?**  
**A:** Every external dependency degrades gracefully: missing/failing Gemini API (429/quota, 503, timeout, or missing key) falls back to our local HI/EN/Hinglish extractor + deterministic rule engine; missing `faster-whisper` or unclear speech falls back smoothly to editable text input; TTS failures show a friendly message while keeping text readable.

**Q6. Why are some scheme values marked `null` or `needs_verification`?**  
**A:** Honesty over guesswork. One-time grants (`PMAY`), insurance covers (`PM-JAY` ₹5L cap), loans (`Mudra`), and variable scholarships (`Post-Matric SC`) are not recurring annual cash income, so summing them would mislead citizens. Anything dependent on state top-ups or SECC lists is flagged `"needs_verification": true` with the official portal link.
