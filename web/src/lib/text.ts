import { useSettings } from "./settings";

const HINDI: Record<string, string> = {
  "Start this step": "यह चरण शुरू करें",
  "Mark step done": "चरण पूरा करें",
  "Something is wrong": "कुछ गड़बड़ है",
  "Try again": "दोबारा करें",
  "Reopen this step": "चरण फिर खोलें",
  "Skip this optional step": "यह वैकल्पिक चरण छोड़ें",
  "← Back": "← पीछे",
  "Next →": "आगे →",
  "Submit for review": "जाँच के लिए जमा करें",
  "Details to record": "दर्ज करने की जानकारी",
  Send: "भेजें",
  Repeat: "दोहराएँ",
  "What is needed?": "क्या चाहिए?",
  "I don't know": "पता नहीं",
  "That was wrong": "गलत था",
  "Go back": "वापस जाएँ",
  "Yes, correct": "हाँ, सही है",
  No: "नहीं",
};

/** Hindi when Hindi is chosen, otherwise the English text itself. */
export function useText() {
  const { language } = useSettings();
  return (english: string) => (language === "hi" ? (HINDI[english] ?? english) : english);
}