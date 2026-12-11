import { Link } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { getCoreText } from "@/lib/i18n/translations";

export interface TopbarProps {
  language: "en" | "te";
  onToggleLanguage: () => void;
  dark: boolean;
  onToggleTheme: () => void;
  authenticatedUserName?: string | null;
  onLogout?: () => void;
}

export function Topbar({
  language,
  onToggleLanguage,
  dark,
  onToggleTheme,
  authenticatedUserName,
  onLogout,
}: TopbarProps) {
  return (
    <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-surface px-[5%] py-4">
      <Link
        to="/gateway"
        className="text-2xl font-extrabold tracking-tight text-ink no-underline"
      >
        <span className="text-primary">✚</span> Next
        <span className="text-[#0a9998]">Care</span>
      </Link>
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" variant="secondary" onClick={onToggleLanguage}>
          {language === "en" ? "తెలుగు" : "English"}
        </Button>
        <Button
          type="button"
          variant="secondary"
          aria-pressed={dark}
          onClick={onToggleTheme}
        >
          ◐ {getCoreText(language, "themeToggle")}
        </Button>
        <Link
          to="/gateway"
          className="inline-flex items-center justify-center rounded-md border border-line bg-surface px-4 py-2.5 text-sm font-medium text-ink hover:bg-canvas"
        >
          {getCoreText(language, "workspaceGateway")}
        </Link>
        {authenticatedUserName && onLogout && (
          <Button type="button" onClick={onLogout}>
            {getCoreText(language, "signOut")} ({authenticatedUserName})
          </Button>
        )}
      </div>
    </header>
  );
}
