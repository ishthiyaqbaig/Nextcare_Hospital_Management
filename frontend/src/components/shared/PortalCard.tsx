import type { CSSProperties } from "react";

import type { V4PortalMeta } from "@/features/iam/portals";

interface PortalCardProps {
  portal: V4PortalMeta;
  onSelect: (portal: V4PortalMeta) => void;
}

export function PortalCard({ portal, onSelect }: PortalCardProps) {
  return (
    <button
      type="button"
      onClick={() => onSelect(portal)}
      style={{ "--nc-accent": portal.accent } as CSSProperties}
      className="v4-reveal group w-full rounded-2xl border border-line bg-surface p-5 text-left text-ink shadow-sm transition-all duration-200 hover:-translate-y-1 hover:border-[var(--nc-accent)] hover:shadow-lg"
    >
      <span
        className="mb-3 inline-grid h-11 w-11 place-items-center rounded-xl text-2xl transition-transform group-hover:scale-105"
        style={{
          backgroundColor: `color-mix(in srgb, ${portal.accent} 13%, var(--nc-card))`,
          color: portal.accent,
        }}
        aria-hidden="true"
      >
        {portal.symbol}
      </span>
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-base font-semibold">{portal.name}</h3>
        <span className="rounded-full bg-canvas px-2 py-0.5 text-[11px] font-medium text-muted">
          {portal.demoPriority}
        </span>
      </div>
      <p className="mt-1 text-xs text-muted">{portal.tagline}</p>
    </button>
  );
}
