"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

export type Lang = "en" | "hi";

const STORAGE_KEY = "gigguard_lang";

type Dict = Record<string, { en: string; hi: string }>;

const TRANSLATIONS: Dict = {
  "nav.home": { en: "Home", hi: "होम" },
  "nav.checkin": { en: "Weekly Check-in", hi: "साप्ताहिक चेक-इन" },
  "nav.dashboard": { en: "Dashboard", hi: "डैशबोर्ड" },
  "nav.policy": { en: "Cover & Payouts", hi: "कवर और भुगतान" },
  "nav.admin": { en: "Admin", hi: "एडमिन" },
  "talk.button": { en: "Talk to someone", hi: "किसी से बात करें" },
  "talk.title": { en: "Want a call back from our team?", hi: "क्या आप हमारी टीम से कॉल चाहते हैं?" },
  "talk.desc": {
    en: "A real person from GIG-Guard will call you to help. No bots.",
    hi: "GIG-Guard की टीम से एक असली व्यक्ति आपकी मदद के लिए कॉल करेगा।",
  },
  "talk.phone": { en: "Phone number", hi: "फ़ोन नंबर" },
  "talk.note": { en: "What do you need help with? (optional)", hi: "आपको किस बात में मदद चाहिए? (वैकल्पिक)" },
  "talk.send": { en: "Request a call-back", hi: "कॉल बैक का अनुरोध करें" },
  "talk.sent": {
    en: "Got it. Someone from our team will call you within 2 hours (9 AM – 8 PM).",
    hi: "ठीक है। हमारी टीम से कोई व्यक्ति आपको 2 घंटे के अंदर (सुबह 9 से रात 8 बजे) कॉल करेगा।",
  },
  "welcome.step1.title": { en: "Why we exist", hi: "हम क्यों हैं" },
  "welcome.step1.body": {
    en: "When rain, heat or smoke stops your work, you still lose your day. GIG-Guard helps cover that.",
    hi: "जब तेज़ बारिश, लू या धुएं की वजह से काम रुकता है, तो आपकी दिहाड़ी का नुकसान होता है। GIG-Guard उसमें आपकी मदद करता है।",
  },
  "welcome.step2.title": { en: "How it works", hi: "यह कैसे काम करता है" },
  "welcome.step2.body": {
    en: "You tell us about your week. We set a fair price. When a disruption hits your city, we pay you automatically. No forms and no phone calls.",
    hi: "आप हमें अपने हफ्ते की कमाई बताते हैं। हम एक सही साप्ताहिक कीमत तय करते हैं। जब आपके शहर में मौसम खराब होता है, तो पैसे अपने आप आ जाते हैं — कोई फ़ॉर्म नहीं, कोई फ़ोन कॉल नहीं।",
  },
  "welcome.step3.title": { en: "What you get", hi: "आपको क्या मिलता है" },
  "welcome.step3.body": {
    en: "Money sent the same day, a price made for your own week, and a real person if you need help.",
    hi: "उसी दिन पैसे, आपके काम के हिसाब से सही कीमत, और मदद के लिए हमेशा एक असली इंसान।",
  },
  "welcome.example.title": { en: "Example (illustration only)", hi: "उदाहरण (केवल समझने के लिए)" },
  "welcome.example.body": {
    en: "A worker earning ₹500 a day, when 60 mm of rain hits for 8 hours, gets ₹262.50. Your actual amount depends on the disruption and your own cover.",
    hi: "अगर कोई साथी रोज़ ₹500 कमाता है और 8 घंटे में 60 मिमी बारिश होती है, तो उसे ₹262.50 मिलते हैं। असली राशि मौसम और आपके कवर पर निर्भर करती है।",
  },
  "welcome.cta": { en: "Protect my income", hi: "मेरी कमाई सुरक्षित करें" },
  "welcome.later": { en: "Maybe later", hi: "बाद में देखेंगे" },
  "checkin.title": { en: "Your weekly check-in", hi: "आपका साप्ताहिक चेक-इन" },
  "checkin.subtitle": {
    en: "Tell us about last week so we can set a fair price for this week.",
    hi: "पिछले हफ्ते के बारे में बताएं ताकि हम इस हफ्ते की सही कीमत तय कर सकें।",
  },
  "checkin.noWork": { en: "I did not work this week", hi: "मैंने इस हफ्ते काम नहीं किया" },
  "checkin.submit": { en: "Submit my week", hi: "मेरा हफ्ता भेजें" },
  "price.heading": { en: "Your cover for this week costs", hi: "इस हफ्ते के कवर की कीमत है" },
  "price.sub": { en: "Here's how we got there.", hi: "यह कीमत कैसे बनी, यहाँ देखें।" },
};

interface LangContextValue {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: (key: string) => string;
}

const LangContext = createContext<LangContextValue>({
  lang: "en",
  setLang: () => {},
  t: (k) => TRANSLATIONS[k]?.en ?? k,
});

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>("en");

  useEffect(() => {
    const id = setTimeout(() => {
      try {
        const saved = window.localStorage.getItem(STORAGE_KEY);
        if (saved === "hi" || saved === "en") setLangState(saved);
      } catch {
        // ignore storage errors
      }
    }, 0);
    return () => clearTimeout(id);
  }, []);

  function setLang(next: Lang) {
    setLangState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // ignore
    }
  }

  function t(key: string): string {
    return TRANSLATIONS[key]?.[lang] ?? TRANSLATIONS[key]?.en ?? key;
  }

  return (
    <LangContext.Provider value={{ lang, setLang, t }}>
      {children}
    </LangContext.Provider>
  );
}

export function useLang() {
  return useContext(LangContext);
}

export function LanguageToggle() {
  const { lang, setLang } = useLang();
  return (
    <div
      className="inline-flex items-center rounded-full border border-ink/15 bg-paper p-0.5 text-xs font-semibold"
      role="group"
      aria-label="Language"
    >
      <button
        type="button"
        onClick={() => setLang("en")}
        className={`rounded-full px-2.5 py-1 transition ${
          lang === "en" ? "bg-forest text-paper" : "text-muted hover:text-ink"
        }`}
      >
        EN
      </button>
      <button
        type="button"
        onClick={() => setLang("hi")}
        className={`rounded-full px-2.5 py-1 transition ${
          lang === "hi" ? "bg-forest text-paper" : "text-muted hover:text-ink"
        }`}
      >
        हिं
      </button>
    </div>
  );
}
