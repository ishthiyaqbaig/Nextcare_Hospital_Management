import { useEffect, useState, type ReactNode } from "react";
import { Moon, Sun } from "lucide-react";

import type { WorkspaceGrantSummary } from "@/features/iam/authContextHelpers";
import type { V4PortalMeta } from "@/features/iam/portals";
import { NotificationBell } from "@/features/notifications/NotificationBell";
import {
  getCoreText,
  getPortalDisplayName,
  getTabDisplayLabel,
} from "@/lib/i18n/translations";

import { Sidebar } from "./Sidebar";

export interface AppShellProps {
  portal: V4PortalMeta;
  userName: string;
  roleCode: string;
  departmentId?: string | null;
  language?: "en" | "te";
  onNavigatePath?: (path: string) => void;
  activeTab: string;
  onSelectTab: (tab: string) => void;
  grants: WorkspaceGrantSummary[];
  activeGrantId: string;
  onSwitchGrant: (grantId: string) => void;
  children: ReactNode;
}

export function AppShell({
  portal,
  userName,
  roleCode,
  departmentId = null,
  language = "en",
  onNavigatePath,
  activeTab,
  onSelectTab,
  grants,
  activeGrantId,
  onSwitchGrant,
  children,
}: AppShellProps) {
  const portalDisplayName = getPortalDisplayName(portal.slug, portal.name, language);
  const [collapsed, setCollapsed] = useState(false);
  const [dark, setDark] = useState(() => localStorage.getItem("theme") === "dark");
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("theme", dark ? "dark" : "light");
  }, [dark]);
  return (
    <div className={`grid grid-cols-1 ${collapsed ? "md:grid-cols-[72px_1fr]" : "md:grid-cols-[240px_1fr]"} flex-1 transition-[grid-template-columns] duration-200`}>
      <Sidebar
        portal={portal}
        userName={userName}
        roleCode={roleCode}
        activeTab={activeTab}
        onSelectTab={onSelectTab}
        grants={grants}
        activeGrantId={activeGrantId}
        onSwitchGrant={onSwitchGrant}
        language={language}
        collapsed={collapsed}
        onToggleCollapsed={() => setCollapsed((value) => !value)}
      />
      <section className="min-w-0 p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-muted">
              {getCoreText(language, "workspacePrefix")} / {portalDisplayName.toUpperCase()}
            </p>
            <h1 className="text-2xl font-bold text-ink">
              {getTabDisplayLabel(activeTab, language)}
            </h1>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" aria-label={dark ? "Light mode" : "Dark mode"} title={dark ? "Light mode" : "Dark mode"} onClick={() => setDark((value) => !value)} className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-line bg-surface text-ink hover:bg-canvas">
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <NotificationBell
              workspaceSlug={portal.slug}
              departmentId={departmentId}
              onNavigatePath={onNavigatePath}
              language={language}
            />
            <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-3 py-1 text-xs font-medium text-ink">
              <span className="h-2 w-2 rounded-full bg-success" aria-hidden="true" />
              {userName}
            </span>
          </div>
        </div>
        {children}
      </section>
    </div>
  );
}
