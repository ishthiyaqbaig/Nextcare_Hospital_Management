import { useEffect, useState, type ReactNode } from "react";
import { UI_LANGUAGE_STORAGE_KEY } from "@/lib/i18n/translations";
import { PreferencesContext } from "./preferencesContext";

const languages = ["English", "తెలుగు", "हिन्दी", "اردو"];
const codes = ["en", "te", "hi", "ur"];
const themeLabels = {
  dark: ["Light mode", "లైట్ మోడ్", "लाइट मोड", "روشن موڈ"],
  light: ["Dark mode", "చీకటి మోడ్", "डार्क मोड", "تاریک موڈ"],
};
function storedLanguageIndex() {
  try {
    const saved =
      localStorage.getItem(UI_LANGUAGE_STORAGE_KEY) ||
      localStorage.getItem("language") ||
      "en";
    return Math.max(0, codes.indexOf(saved));
  } catch {
    return 0;
  }
}

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState(storedLanguageIndex);
  const [dark, setDark] = useState(() => {
    try {
      return localStorage.getItem("theme") === "dark";
    } catch {
      return false;
    }
  });
  useEffect(() => {
    document.documentElement.lang = codes[lang];
    document.documentElement.dir = lang === 3 ? "rtl" : "ltr";
    try {
      localStorage.setItem(UI_LANGUAGE_STORAGE_KEY, codes[lang]);
      localStorage.setItem("language", codes[lang]);
    } catch {
      /* Keep the current page usable without storage. */
    }
  }, [lang]);
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    try {
      localStorage.setItem("theme", dark ? "dark" : "light");
    } catch {
      /* Keep the current page usable without storage. */
    }
  }, [dark]);
  const themeLabel = (dark ? themeLabels.dark : themeLabels.light)[lang];
  const value = {
    lang,
    setLang,
    dark,
    setDark,
    controls: (
      <div className="preferences">
        <label className="language-control">
          <span aria-hidden="true">{codes[lang].toUpperCase()}</span>
          <select
            aria-label="Language"
            value={lang}
            onChange={(event) => setLang(Number(event.target.value))}
          >
            {languages.map((name, index) => (
              <option key={name} value={index}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <button
          className="theme-control"
          aria-label={themeLabel}
          title={themeLabel}
          onClick={() => setDark((value) => !value)}
          type="button"
        >
          <span aria-hidden="true">☀</span>
        </button>
      </div>
    ),
  };
  return (
    <PreferencesContext.Provider value={value}>
      {children}
    </PreferencesContext.Provider>
  );
}
