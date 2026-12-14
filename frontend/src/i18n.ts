import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./locales/en";
import hi from "./locales/hi";
import ta from "./locales/ta";
import te from "./locales/te";
import bn from "./locales/bn";
import kn from "./locales/kn";
import ml from "./locales/ml";
import ja from "./locales/ja";

export const languages = [
  { code: "en", label: "English" },
  { code: "hi", label: "हिन्दी" },
  { code: "ta", label: "தமிழ்" },
  { code: "te", label: "తెలుగు" },
  { code: "bn", label: "বাংলা" },
  { code: "kn", label: "ಕನ್ನಡ" },
  { code: "ml", label: "മലയാളം" },
  { code: "ja", label: "日本語" },
];

const preferenceKey = "butler-language";

function preferredLanguage(): string {
  try {
    const saved = window.localStorage.getItem(preferenceKey);
    return languages.find(({ code }) => code === saved)?.code ?? "en";
  } catch {
    return "en";
  }
}

i18n.on("languageChanged", (language) => {
  if (typeof document !== "undefined") document.documentElement.lang = language;
  try {
    window.localStorage.setItem(preferenceKey, language);
  } catch {
    // Language changes still apply if browser storage is unavailable.
  }
});

void i18n.use(initReactI18next).init({
  resources: {
    en: { translation: en },
    hi: { translation: hi },
    ta: { translation: ta },
    te: { translation: te },
    bn: { translation: bn },
    kn: { translation: kn },
    ml: { translation: ml },
    ja: { translation: ja },
  },
  lng: preferredLanguage(),
  fallbackLng: "en",
  supportedLngs: languages.map(({ code }) => code),
  keySeparator: false,
  nsSeparator: false,
  interpolation: { escapeValue: false },
});

export default i18n;
