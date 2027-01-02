"""The copilot's fixed wording in English and Hindi.

The copilot never writes its own answer to a worker: every reply is one of these sentences
(plus the pack's own words). The language is chosen once per message, so the chat code
just calls say().
"""

import re
from contextvars import ContextVar

DEVANAGARI = re.compile(r"[\u0900-\u097f]")

TEXT: dict[str, dict[str, str]] = {
    "en": {
        "refusal": "I cannot give a safety, technical or compliance conclusion. "
        "Please ask a qualified reviewer.",
        "confirm_hint": "I have not changed anything. To skip, say 'skip'. To fix a value, say "
        "'that was wrong'. If you cannot tell, say 'I don't know'.",
        "unclear": "I could not hear that clearly. Please say it again, or type it.",
        "correct_ask": "What is the correct value for {label}?",
        "prompt_optional": "All mandatory steps are done. Optional: {instruction}. "
        "Send your note, say 'skip', or submit.",
        "prompt_missing": "{instruction}. Please tell me: {labels}.",
        "all_done": "All mandatory steps are done. Please review and submit.",
        "check_steps": "Please check these steps in the checklist: {steps}.",
        "nothing_to_correct": "There is nothing to correct yet. {prompt}",
        "corrected": "Corrected. {prompt}",
        "go_back": "Please pick the earlier step in the checklist.",
        "several_values": "This step has several values. Please use the form.",
        "recorded": "Recorded. {prompt}",
        "one_number": "Please give one number for {label}.",
        "wrong_unit": "{label} is measured in {unit}. Please check.",
        "rejected": "Okay, I saved nothing. Please say it again or type it.",
        "saved": "Saved. {prompt}",
        "type_dont_know": "If you cannot tell, please type 'I don't know'.",
        "cannot_voice": "I cannot fill this by voice. Please type it.",
        "read_back_note": 'I heard: "{heard}". Save this as your note and finish this step? Say yes or no.',
        "photo_first": "I saved that. This step still needs a photo.",
        "read_back": "I heard {label}: {value}{unit}. Is that right? Say yes or no.",
        "gap": "I still need {label}. Can you say it, type it or photograph it?",
        "gap_review": "I found a value for {label}. Please check it.",
        "gaps_header": "Here is what is left: {checking} to check, {missing} still missing.",
        "gaps_more": "And {more} more.",
        "no_gaps": "Every required value has an entry. Please review and submit.",
        "escalated": "I have recorded your question for a reviewer.",
        "facts": "Recorded so far: {facts}.",
    },
    "hi": {
        "refusal": "मैं सुरक्षा, तकनीकी या नियमों से जुड़ा कोई निष्कर्ष नहीं दे सकता। कृपया किसी योग्य समीक्षक से पूछें।",
        "confirm_hint": "मैंने कुछ नहीं बदला। छोड़ने के लिए 'छोड़ दो' कहें। किसी मान को ठीक करने के "
        "लिए 'गलत था' कहें। अगर आप बता नहीं सकते, तो 'पता नहीं' कहें।",
        "unclear": "मैं आपकी बात साफ़ नहीं सुन पाया। कृपया दोबारा बोलें या टाइप करें।",
        "correct_ask": "सही मान बताइए: {label}?",
        "prompt_optional": "सभी ज़रूरी चरण पूरे हो गए हैं। वैकल्पिक: {instruction}। "
        "अपना नोट भेजें, 'छोड़ दो' कहें, या जमा करें।",
        "prompt_missing": "{instruction}। कृपया बताइए: {labels}।",
        "all_done": "सभी ज़रूरी चरण पूरे हो गए हैं। कृपया जाँचकर जमा करें।",
        "check_steps": "कृपया चेकलिस्ट में ये चरण देखें: {steps}।",
        "nothing_to_correct": "अभी सुधारने के लिए कुछ नहीं है। {prompt}",
        "corrected": "सुधार दिया गया। {prompt}",
        "go_back": "कृपया चेकलिस्ट में पिछला चरण चुनें।",
        "several_values": "इस चरण में कई मान हैं। कृपया फ़ॉर्म का उपयोग करें।",
        "recorded": "दर्ज किया। {prompt}",
        "one_number": "कृपया {label} के लिए एक ही संख्या बताइए।",
        "wrong_unit": "{label} {unit} में मापा जाता है। कृपया जाँच लें।",
        "rejected": "ठीक है, मैंने कुछ सेव नहीं किया। कृपया दोबारा बोलें या टाइप करें।",
        "saved": "सेव हो गया। {prompt}",
        "type_dont_know": "अगर आप बता नहीं सकते, तो कृपया 'पता नहीं' टाइप करें।",
        "cannot_voice": "मैं इसे आवाज़ से नहीं भर सकता। कृपया टाइप करें।",
        "read_back_note": 'मैंने सुना: "{heard}"। क्या इसे आपके नोट के रूप में सेव करके यह चरण पूरा करूँ? हाँ या नहीं बोलें।',
        "photo_first": "मैंने इसे सेव कर लिया। इस चरण के लिए अभी फ़ोटो चाहिए।",
        "read_back": "मैंने सुना {label}: {value}{unit}। क्या यह सही है? हाँ या नहीं बोलें।",
        "gap": "मुझे अभी {label} चाहिए। क्या आप बोलकर, टाइप करके या फ़ोटो लेकर बता सकते हैं?",
        "gap_review": "मुझे {label} का एक मान मिला है। कृपया जाँच लें।",
        "gaps_header": "अब यह बाकी है: जाँचने के लिए {checking}, अभी तक नहीं मिले {missing}।",
        "gaps_more": "और {more} बाकी हैं।",
        "no_gaps": "सभी ज़रूरी मानों की प्रविष्टि हो गई है। कृपया जाँचकर जमा करें।",
        "escalated": "मैंने आपका सवाल समीक्षक के लिए दर्ज कर लिया है।",
        "facts": "अब तक दर्ज: {facts}।",
    },
}

# Set at the start of each chat request. A ContextVar is private to one request.
_language: ContextVar[str] = ContextVar("reply_language", default="en")


def pick_language(requested: str, text: str, heard: str | None = None) -> str:
    """'en' or 'hi'. The app's choice wins. On 'auto', Hindi script or Whisper's guess decides."""
    if requested in TEXT:
        return requested
    if heard in TEXT:
        return heard
    return "hi" if DEVANAGARI.search(text) else "en"


def set_language(language: str) -> str:
    _language.set(language if language in TEXT else "en")
    return _language.get()


def current_language() -> str:
    return _language.get()


def say(key: str, **values) -> str:
    return TEXT[current_language()][key].format(**values)


def starts_a_correction(text: str) -> bool:
    """True if this is the copilot asking for a corrected value, in any language."""
    return any(
        text.startswith(version["correct_ask"].split("{label}")[0].rstrip())
        for version in TEXT.values()
    )
