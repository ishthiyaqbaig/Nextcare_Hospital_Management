import { createContext, type ReactNode } from "react";

export type PreferencesValue = { lang: number; controls: ReactNode };
export const PreferencesContext = createContext<PreferencesValue | null>(null);
