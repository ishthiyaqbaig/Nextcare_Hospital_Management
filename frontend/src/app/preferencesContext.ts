import { createContext, type ReactNode } from "react";

export type PreferencesValue = { lang: number; setLang: (language: number) => void; controls: ReactNode };
export const PreferencesContext = createContext<PreferencesValue | null>(null);
