import type { CSSProperties } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { PortalArt } from "@/features/iam/PortalArt";
import type { V4PortalMeta } from "@/features/iam/portals";
import {
  getPortalDisplayName,
  getPortalDisplayTagline,
  useI18n,
  type UiLanguage,
} from "@/lib/i18n/translations";

import { BedManagementPanel } from "./BedManagementPanel";

const IPD_TEXT = {
  en: {
    openBeds: "Manage Live Bed Board",
    phase3Title: "Inpatient Admission & Discharge (FR-IPD — Phase 3)",
    phase3Body:
      "Ward & Bed Management (FR-BED) is live in the Beds tab with real-time occupancy, clean-bed gating, pre-admission reservation, atomic transfer, release-to-cleaning handoffs, and OPD admission recommendations. Full inpatient admission charts, daily bed-charge posting, and IPD discharge workflows are scheduled for FR-IPD (Phase 3).",
  },
  te: {
    openBeds: "పడకల నిర్వహణ తెరవండి",
    phase3Title: "ఇన్‌పేషెంట్ అడ్మిషన్ & డిశ్చార్జ్ (FR-IPD — దశ 3)",
    phase3Body:
      "వార్డు మరియు పడకల నిర్వహణ (FR-BED) ఇప్పుడు ప్రత్యక్షంగా అందుబాటులో ఉంది. పూర్తి IPD అడ్మిషన్ మరియు డిశ్చార్జ్ బిల్లింగ్ వర్క్‌ఫ్లోలు దశ 3 (FR-IPD) లో అందుబాటులోకి వస్తాయి.",
  },
};

export function IpdBedsWorkspace({
  portal,
  activeTab,
  roleCode,
  language,
  onNavigateTab,
}: {
  portal: V4PortalMeta;
  activeTab: string;
  roleCode: string;
  language?: UiLanguage;
  onNavigateTab?: (tab: string) => void;
}) {
  const { language: ctxLang } = useI18n();
  const lang = language ?? ctxLang;
  const t = IPD_TEXT[lang];
  const canUpdateStatus = roleCode === "R-01" || roleCode === "R-04";

  return (
    <div className="space-y-6">
      {(activeTab === "Overview" || activeTab === "Beds") && (
        <section
          className="portal-hero flex flex-col justify-between gap-4 sm:flex-row sm:items-center"
          style={{ "--portal-accent": portal.accent } as CSSProperties}
        >
          <div className="space-y-1">
            <h2 className="text-xl font-semibold text-ink">
              {getPortalDisplayName(portal.slug, portal.name, lang)}
            </h2>
            <p className="text-sm text-muted">
              {getPortalDisplayTagline(portal.slug, portal.tagline, lang)}
            </p>
          </div>
          <PortalArt portal={portal} />
        </section>
      )}

      {(activeTab === "Overview" || activeTab === "Beds") && (
        <BedManagementPanel
          language={lang}
          canConfigure={false}
          canUpdateStatus={canUpdateStatus}
        />
      )}

      {(activeTab === "Admissions" || activeTab === "Discharge") && (
        <Card className="space-y-3">
          <h3 className="text-base font-semibold text-ink">{t.phase3Title}</h3>
          <p className="text-sm text-muted">{t.phase3Body}</p>
          {onNavigateTab && (
            <div>
              <Button type="button" onClick={() => onNavigateTab("Beds")}>
                {t.openBeds}
              </Button>
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
