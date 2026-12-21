"""Bilingual (English / Hindi) UI strings for YojanaMitra."""

from __future__ import annotations

STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "app_title": "YojanaMitra",
        "app_subtitle": "Discover Indian government schemes you are eligible for — simple, explainable, and private.",
        "impact_schemes": "Schemes Covered",
        "impact_languages": "Languages",
        "impact_privacy": "Data Stored on Server",
        "impact_privacy_val": "Zero (Session Only)",
        "try_examples": "Try an example (1-click demo):",
        "chat_header": "Chat with YojanaMitra",
        "chat_placeholder": "Describe yourself in Hindi or English (e.g. I am a 19 year old girl student from UP, income 2 lakh)...",
        "results_header": "Your Scheme Matches",
        "empty_results": "Tell me a bit about yourself in the chat (age, state, occupation, income) to see matching schemes.",
        "sidebar_profile": "Your Detected Profile",
        "sidebar_no_profile": "No details captured yet.",
        "sidebar_privacy_title": "Privacy Promise",
        "sidebar_privacy_text": "No personal data is saved on any server or disk. Everything stays only in your current browser session.",
        "sidebar_reset": "Reset Session",
        "sidebar_mode_live": "AI Mode: Claude API connected",
        "sidebar_mode_fallback": "Demo Mode: No ANTHROPIC_API_KEY found — using local smart extraction + deterministic rule engine.",
        "status_eligible": "Eligible",
        "status_maybe": "Maybe (Missing Info)",
        "status_not_eligible": "Not Eligible",
        "benefits_label": "Benefits",
        "reason_label": "Why",
        "disclaimer": "Disclaimer: YojanaMitra gives guidance only. Final eligibility is decided by the official government portal.",
        "official_link": "Official Portal",
        "official_apply_btn": "Apply on Official Portal",
        "official_source_btn": "Official Source",
        "last_verified_label": "Last verified",
        "confidence_label": "Confidence",
        "confidence_high": "High",
        "confidence_medium": "Medium",
        "confidence_low": "Low",
        "needs_verification_warning": "Needs verification: some eligibility thresholds or SECC/state criteria should be confirmed on the official portal.",
        "why_not_eligible_title": "Why not eligible?",
        "rule_user_value": "Your value",
        "rule_required_value": "Required",
        "rule_difference": "Difference",
        "gap_over_label": "over limit",
        "gap_under_label": "below minimum",
        "documents_title": "Required Documents Checklist",
        "documents_progress": "{done}/{total} documents ready",
        "how_to_apply_title": "How to Apply (Step-by-step)",
        "details_expander": "Documents, How to Apply & Official Source",
        "missing_info_note": "More info needed to confirm:",
        "stack_title": "Best Combination for You",
        "stack_subtitle": "Conflict-free combination maximizing estimated annual quantifiable benefit.",
        "stack_total_label": "Estimated Yearly Cash Benefit",
        "stack_per_year": "/year (estimated)",
        "stack_recommended": "Recommended Together",
        "stack_non_quant": "Additional Non-Quantifiable Benefits (Not Summed)",
        "stack_why_expander": "Why these? / What overlaps",
        "stack_excluded_title": "Excluded Due to Potential Overlap / Conflict",
        "stack_no_conflicts": "No conflicts detected among your eligible schemes — all can be combined.",
        "stack_estimated_tag": "estimated",
        "stack_not_summed_tag": "not summed",
        "download_pdf_btn": "Download Draft Form PDF",
        "sidebar_lang_label": "Language / भाषा",
        "lang_auto_note": "Auto-matches your message language until you pick manually.",
        "voice_input_label": "Speak your details (Hindi / English)",
        "voice_transcribing": "Listening & transcribing...",
        "voice_heard_prefix": "Heard",
        "voice_stt_unavailable": "Voice input (faster-whisper) is not installed in this environment. You can still type in Hindi or English below!",
        "voice_stt_empty": "Could not hear clearly. Please try speaking again or type your message.",
        "voice_stt_error": "Sorry, voice transcription failed. Please try typing your message instead.",
        "listen_btn": "Listen",
        "listen_summary_btn": "Listen to Answer",
        "tts_unavailable": "Voice output (gTTS) is not installed in this environment.",
        "tts_error": "Could not generate audio right now (check internet connection). Please read the text above.",
        "empty_input_warning": "Please type or speak a short description about yourself first.",
        "sidebar_demo_title": "Offline Demo",
        "sidebar_demo_btn": "Load Sample Conflict Demo",
        "sidebar_demo_caption": "Instant pre-recorded profile (no internet/API needed) showcasing eligibility + Benefit Stacking conflict resolution.",
        "unexpected_error": "Something went wrong while processing that request. Please try again or reset the session.",
    },
    "hi": {
        "app_title": "योजनामित्र",
        "app_subtitle": "जानिए आप किन सरकारी योजनाओं के लिए पात्र हैं — सरल, पारदर्शी और सुरक्षित।",
        "impact_schemes": "कुल योजनाएं",
        "impact_languages": "भाषाएं",
        "impact_privacy": "सर्वर पर सेव डेटा",
        "impact_privacy_val": "शून्य (केवल सेशन)",
        "try_examples": "उदाहरण आज़माएं (1-क्लिक डेमो):",
        "chat_header": "योजनामित्र से बात करें",
        "chat_placeholder": "अपने बारे में हिंदी या इंग्लिश में बताएं (जैसे: मैं 19 साल की लड़की हूँ, यूपी से, आय 2 लाख)...",
        "results_header": "आपके लिए योजनाएं",
        "empty_results": "योजनाएं देखने के लिए चैट में अपने बारे में बताएं (उम्र, राज्य, काम, सालाना आय)।",
        "sidebar_profile": "आपकी प्रोफ़ाइल",
        "sidebar_no_profile": "अभी कोई जानकारी नहीं मिली है।",
        "sidebar_privacy_title": "गोपनीयता (Privacy)",
        "sidebar_privacy_text": "आपका कोई भी व्यक्तिगत डेटा सर्वर या डिस्क पर सेव नहीं किया जाता। सब कुछ केवल इसी सेशन में रहता है।",
        "sidebar_reset": "सेशन रीसेट करें",
        "sidebar_mode_live": "AI मोड: Claude API जुड़ा है",
        "sidebar_mode_fallback": "डेमो मोड: ANTHROPIC_API_KEY नहीं मिला — लोकल स्मार्ट एक्सट्रैक्शन + नियम इंजन चालू है।",
        "status_eligible": "पात्र",
        "status_maybe": "शायद (जानकारी अधूरी)",
        "status_not_eligible": "पात्र नहीं",
        "benefits_label": "लाभ",
        "reason_label": "कारण",
        "disclaimer": "अस्वीकरण: योजनामित्र केवल मार्गदर्शन के लिए है। अंतिम पात्रता आधिकारिक सरकारी पोर्टल तय करेगा।",
        "official_link": "आधिकारिक पोर्टल",
        "official_apply_btn": "आधिकारिक पोर्टल पर आवेदन करें",
        "official_source_btn": "आधिकारिक स्रोत",
        "last_verified_label": "अंतिम सत्यापन",
        "confidence_label": "विश्वसनीयता",
        "confidence_high": "उच्च (High)",
        "confidence_medium": "मध्यम (Medium)",
        "confidence_low": "कम (Low)",
        "needs_verification_warning": "सत्यापन आवश्यक: कुछ पात्रता सीमाएं या राज्य/SECC नियम आधिकारिक पोर्टल पर जरूर जांचें।",
        "why_not_eligible_title": "पात्र क्यों नहीं?",
        "rule_user_value": "आपका मान",
        "rule_required_value": "आवश्यक मान",
        "rule_difference": "अंतर",
        "gap_over_label": "सीमा से अधिक",
        "gap_under_label": "न्यूनतम से कम",
        "documents_title": "आवश्यक दस्तावेज़ चेकलिस्ट",
        "documents_progress": "{done}/{total} दस्तावेज़ तैयार",
        "how_to_apply_title": "आवेदन कैसे करें (चरण-दर-चरण)",
        "details_expander": "दस्तावेज़, आवेदन प्रक्रिया और आधिकारिक स्रोत",
        "missing_info_note": "पुष्टि के लिए ये जानकारी चाहिए:",
        "stack_title": "आपके लिए सर्वोत्तम संयोजन (Best Combination)",
        "stack_subtitle": "बिना आपसी टकराव के अनुमानित अधिकतम वार्षिक लाभ वाला संयोजन।",
        "stack_total_label": "अनुमानित वार्षिक नकद लाभ",
        "stack_per_year": "/वर्ष (अनुमानित)",
        "stack_recommended": "एक साथ लेने योग्य योजनाएं",
        "stack_non_quant": "अन्य अमापनीय लाभ (योग में शामिल नहीं)",
        "stack_why_expander": "यही क्यों? / क्या ओवरलैप होता है?",
        "stack_excluded_title": "संभावित टकराव (Conflict) के कारण अलग रखी गई योजनाएं",
        "stack_no_conflicts": "आपकी पात्र योजनाओं में कोई टकराव नहीं है — सभी को एक साथ लिया जा सकता है।",
        "stack_estimated_tag": "अनुमानित",
        "stack_not_summed_tag": "योग में नहीं",
        "download_pdf_btn": "ड्राफ्ट फॉर्म PDF डाउनलोड करें",
        "sidebar_lang_label": "भाषा / Language",
        "lang_auto_note": "जब तक आप चुनें नहीं, भाषा आपके संदेश के अनुसार बदलती है।",
        "voice_input_label": "बोलकर बताएं (हिंदी / इंग्लिश)",
        "voice_transcribing": "आवाज़ समझी जा रही है...",
        "voice_heard_prefix": "सुना गया",
        "voice_stt_unavailable": "इस सिस्टम में वॉयस इनपुट (faster-whisper) इंस्टॉल नहीं है। आप नीचे हिंदी या इंग्लिश में लिखकर इस्तेमाल जारी रख सकते हैं!",
        "voice_stt_empty": "आवाज़ स्पष्ट नहीं सुनाई दी। कृपया दोबारा बोलें या लिखकर बताएं।",
        "voice_stt_error": "माफ़ करें, आवाज़ ट्रांसक्राइब नहीं हो सकी। कृपया लिखकर बताएं।",
        "listen_btn": "सुनें",
        "listen_summary_btn": "उत्तर सुनें",
        "tts_unavailable": "इस सिस्टम में वॉयस आउटपुट (gTTS) इंस्टॉल नहीं है।",
        "tts_error": "अभी ऑडियो नहीं बन पाया (इंटरनेट जांचें)। कृपया ऊपर दिया गया टेक्स्ट पढ़ें।",
        "empty_input_warning": "कृपया पहले अपने बारे में थोड़ा लिखें या बोलें।",
        "sidebar_demo_title": "ऑफ़लाइन डेमो",
        "sidebar_demo_btn": "सैंपल कॉन्फ्लिक्ट डेमो लोड करें",
        "sidebar_demo_caption": "बिना इंटरनेट/API के तुरंत प्री-रिकॉर्डेड प्रोफ़ाइल लोड करें (पात्रता + बेनिफिट स्टैकिंग कॉन्फ्लिक्ट के साथ)।",
        "unexpected_error": "अनुरोध प्रोसेस करते समय कुछ समस्या आई। कृपया दोबारा कोशिश करें या सेशन रीसेट करें।",
    },
}

SAMPLE_PROMPTS: list[dict[str, str]] = [
    {
        "label_en": "👧 Student Conflict (NMMS vs SC)",
        "label_hi": "👧 छात्रा कॉन्फ्लिक्ट (NMMS बनाम SC)",
        "text": "Main 19 saal ki ladki hoon, UP se, SC category, student hoon, bank account hai aur parivar ki annual income 2 lakh hai.",
    },
    {
        "label_en": "🌾 Farmer Stacking (PM-KISAN + 3)",
        "label_hi": "🌾 किसान स्टैकिंग (PM-KISAN + 3)",
        "text": "I am a 42 year old farmer from rural Bihar. I own agricultural land, have a bank account, BPL card, no pucca house, and I do not pay income tax.",
    },
    {
        "label_en": "♿ Senior+Disability Conflict",
        "label_hi": "♿ वरिष्ठ+दिव्यांग पेंशन कॉन्फ्लिक्ट",
        "text": "Meri umar 65 saal hai, Rajasthan se, BPL card hai, 80% disability hai aur annual income 60000 hai.",
    },
]

FIELD_LABELS: dict[str, dict[str, str]] = {
    "age": {"en": "age", "hi": "उम्र"},
    "gender": {"en": "gender", "hi": "लिंग"},
    "state": {"en": "state", "hi": "राज्य"},
    "area_type": {"en": "rural or urban area", "hi": "ग्रामीण या शहरी क्षेत्र"},
    "annual_income": {"en": "annual household income", "hi": "सालाना पारिवारिक आय"},
    "category": {"en": "social category (General/OBC/SC/ST/Minority)", "hi": "श्रेणी (General/OBC/SC/ST/Minority)"},
    "occupation": {"en": "occupation", "hi": "काम/व्यवसाय"},
    "is_student": {"en": "whether you are currently studying", "hi": "क्या आप अभी पढ़ाई कर रहे हैं"},
    "is_bpl": {"en": "whether you have a BPL card", "hi": "क्या आपके पास BPL कार्ड है"},
    "owns_pucca_house": {"en": "whether you own a pucca house", "hi": "क्या आपका पक्का घर है"},
    "owns_agricultural_land": {"en": "whether your family owns farmland", "hi": "क्या परिवार के पास खेती की ज़मीन है"},
    "has_bank_account": {"en": "whether you have a bank account", "hi": "क्या आपका बैंक खाता है"},
    "has_lpg_connection": {"en": "whether you already have an LPG gas connection", "hi": "क्या घर में पहले से गैस कनेक्शन है"},
    "has_disability": {"en": "whether you have a disability", "hi": "क्या कोई दिव्यांगता है"},
    "disability_percentage": {"en": "disability percentage", "hi": "दिव्यांगता प्रतिशत"},
    "is_income_tax_payer": {"en": "whether you pay income tax", "hi": "क्या आप इनकम टैक्स भरते हैं"},
    "has_girl_child_under_10": {"en": "whether you have a daughter under 10", "hi": "क्या आपकी 10 साल से छोटी बेटी है"},
}


def t(key: str, lang: str = "en") -> str:
    """Fetch localized UI string with English fallback."""
    return STRINGS.get(lang, STRINGS["en"]).get(key, STRINGS["en"].get(key, key))


def field_label(field: str, lang: str = "en") -> str:
    """Human-readable localized name for a UserProfile field."""
    entry = FIELD_LABELS.get(field)
    if entry:
        return entry.get(lang, entry["en"])
    return field.replace("_", " ")


def detect_language(text: str) -> str:
    """Detect Hindi (Devanagari) or Hinglish vs English from user message."""
    if not text:
        return "en"
    # Devanagari Unicode range
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        return "hi"
    hinglish_markers = {
        "main", "hoon", "hu", "hai", "hain", "saal", "umar", "mera", "meri",
        "ladki", "ladka", "kisan", "parivar", "gaon", "se", "aur", "nahi", "kya",
    }
    words = {w.strip(".,!?").lower() for w in text.split()}
    if len(words & hinglish_markers) >= 2:
        return "hi"
    return "en"
