import type { WorkspaceGrantSummary } from "@/features/iam/authContextHelpers";
import type { V4PortalMeta } from "@/features/iam/portals";
import {
  getCoreText,
  getPortalDisplayName,
  getTabDisplayLabel,
  useI18n,
  type UiLanguage,
} from "@/lib/i18n/translations";

export interface SidebarProps {
  portal: V4PortalMeta;
  userName: string;
  roleCode: string;
  activeTab: string;
  onSelectTab: (tab: string) => void;
  grants: WorkspaceGrantSummary[];
  activeGrantId: string;
  onSwitchGrant: (grantId: string) => void;
  language?: UiLanguage;
}

export function Sidebar({
  portal,
  userName,
  roleCode,
  activeTab,
  onSelectTab,
  grants,
  activeGrantId,
  onSwitchGrant,
  language,
}: SidebarProps) {
  const { language: ctxLanguage } = useI18n();
  const lang = language ?? ctxLanguage;
  const portalName = getPortalDisplayName(portal.slug, portal.name, lang);

  return (
    <aside
      className="border-b md:border-b-0 md:border-r border-line bg-surface p-5 md:min-h-[80vh]"
      style={{
        background: `linear-gradient(160deg, var(--nc-card) 65%, color-mix(in srgb, ${portal.accent} 8%, var(--nc-card)))`,
      }}
    >
      {grants.length > 1 && (
        <div className="mb-4">
          <label
            htmlFor="workspace-switcher"
            className="block text-xs font-semibold uppercase tracking-wide text-muted mb-1"
          >
            {getCoreText(lang, "switchWorkspace")}
          </label>
          <select
            id="workspace-switcher"
            value={activeGrantId}
            onChange={(e) => onSwitchGrant(e.target.value)}
            className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink [color-scheme:light] dark:[color-scheme:dark]"
          >
            {grants.map((g) => (
              <option key={g.grant_id} value={g.grant_id} className="bg-canvas text-ink">
                {getPortalDisplayName(g.workspace_slug, g.workspace_name, lang)} ({g.role_code})
              </option>
            ))}
          </select>
        </div>
      )}

      <div
        className="mb-3 inline-grid h-11 w-11 place-items-center rounded-xl text-2xl"
        style={{
          backgroundColor: `color-mix(in srgb, ${portal.accent} 13%, var(--nc-card))`,
          color: portal.accent,
        }}
        aria-hidden="true"
      >
        {portal.symbol}
      </div>
      <h2 className="text-lg font-bold text-ink">{portalName}</h2>
      <p className="text-xs text-muted mb-4">
        {userName} · {roleCode}
      </p>

      <nav aria-label={`${portalName} navigation`} className="flex md:flex-col gap-1 overflow-x-auto">
        {portal.tabs.map((tab) => {
          const active = tab === activeTab;
          return (
            <button
              key={tab}
              type="button"
              aria-current={active ? "page" : undefined}
              onClick={() => onSelectTab(tab)}
              style={active ? { backgroundColor: portal.accent } : undefined}
              className={`rounded-lg px-3 py-2 text-left text-sm font-medium whitespace-nowrap transition-colors ${
                active
                  ? "text-white"
                  : "text-ink hover:bg-canvas"
              }`}
            >
              {getTabDisplayLabel(tab, lang)}
            </button>
          );
        })}
      </nav>
    </aside>
  );
}
