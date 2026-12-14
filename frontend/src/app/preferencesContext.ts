import { createContext, type ReactNode } from "react";

export type PreferencesValue = {
  lang: number;
  setLang: (language: number) => void;
  dark: boolean;
  setDark: (dark: boolean) => void;
  controls: ReactNode;
};
export const PreferencesContext = createContext<PreferencesValue>({
  lang: 0,
  setLang: () => undefined,
  dark: false,
  setDark: () => undefined,
  controls: null,
});
