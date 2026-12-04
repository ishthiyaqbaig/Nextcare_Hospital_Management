import type { WorkspaceGrantSummary } from "@/features/iam/authContextHelpers";
import type { V4PortalMeta } from "@/features/iam/portals";

export interface SidebarProps {
  portal: V4PortalMeta;
  userName: string;
  roleCode: string;
  activeTab: string;
  onSelectTab: (tab: string) => void;
  grants: WorkspaceGrantSummary[];
  activeGrantId: string;
  onSwitchGrant: (grantId: string) => void;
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
}: SidebarProps) {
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
            Switch workspace
          </label>
          <select
            id="workspace-switcher"
            value={activeGrantId}
            onChange={(e) => onSwitchGrant(e.target.value)}
            className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
          >
            {grants.map((g) => (
              <option key={g.grant_id} value={g.grant_id}>
                {g.workspace_name} ({g.role_code})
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
      <h2 className="text-lg font-bold text-ink">{portal.name}</h2>
      <p className="text-xs text-muted mb-4">
        {userName} · {roleCode}
      </p>

      <nav aria-label={`${portal.name} navigation`} className="flex md:flex-col gap-1 overflow-x-auto">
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
              {tab}
            </button>
          );
        })}
      </nav>
    </aside>
  );
}
