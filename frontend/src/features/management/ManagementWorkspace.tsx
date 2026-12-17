import type { V4PortalMeta } from "@/features/iam/portals";
import { PortalArt } from "@/features/iam/PortalArt";
import { ReportingDashboard } from "@/features/reporting/ReportingDashboard";
import { usePreferences } from "@/app/usePreferences";
import type { DashboardLanguage } from "@/lib/i18n/translations";

const COPY: Record<DashboardLanguage, {
  eyebrow: string;
  overview: string;
  overviewSubtitle: string;
  performance: string;
  performanceSubtitle: string;
  reports: string;
  reportsSubtitle: string;
}> = {
  en: {
    eyebrow: "TODAY AT LAKSHMI KISHORE HOSPITAL",
    overview: "Hospital overview",
    overviewSubtitle: "Role-scoped operational information from hospital systems.",
    performance: "Department performance",
    performanceSubtitle: "Aggregate department activity for your authorized scope.",
    reports: "Reports",
    reportsSubtitle: "Current summaries from the reporting service.",
  },
  te: {
    eyebrow: "లక్ష్మీ కిషోర్ ఆసుపత్రిలో ఈ రోజు",
    overview: "ఆసుపత్రి అవలోకనం",
    overviewSubtitle: "ఆసుపత్రి వ్యవస్థల నుంచి పాత్ర పరిధిలోని కార్యకలాపాల సమాచారం.",
    performance: "విభాగ పనితీరు",
    performanceSubtitle: "మీ అనుమతించిన పరిధిలోని విభాగాల సమగ్ర కార్యకలాపాలు.",
    reports: "నివేదికలు",
    reportsSubtitle: "నివేదికల సేవ నుంచి ప్రస్తుత సారాంశాలు.",
  },
  hi: {
    eyebrow: "लक्ष्मी किशोर अस्पताल में आज",
    overview: "अस्पताल का अवलोकन",
    overviewSubtitle: "अस्पताल प्रणालियों से भूमिका-सीमित परिचालन जानकारी।",
    performance: "विभाग प्रदर्शन",
    performanceSubtitle: "आपके अधिकृत दायरे की विभागीय गतिविधियों का समेकित विवरण।",
    reports: "रिपोर्ट",
    reportsSubtitle: "रिपोर्टिंग सेवा से वर्तमान सारांश।",
  },
  ur: {
    eyebrow: "لکشمی کشور ہسپتال میں آج",
    overview: "ہسپتال کا جائزہ",
    overviewSubtitle: "ہسپتال کے نظام سے کردار کے دائرے میں عملی معلومات۔",
    performance: "شعبہ جاتی کارکردگی",
    performanceSubtitle: "آپ کے مجاز دائرے میں شعبہ جاتی سرگرمیوں کا مجموعی جائزہ۔",
    reports: "رپورٹس",
    reportsSubtitle: "رپورٹنگ سروس کے تازہ خلاصے۔",
  },
};

export function ManagementWorkspace({ portal, activeTab }: { portal: V4PortalMeta; activeTab: string }) {
  const { lang } = usePreferences();
  const language = (['en', 'te', 'hi', 'ur'][lang] ?? 'en') as DashboardLanguage;
  const t = COPY[language];
  const sectionKeys = activeTab === "Performance"
    ? ["department_summaries"]
    : activeTab === "Reports"
      ? undefined
      : ["patient_volumes", "clinical_volumes", "appointments", "bed_occupancy", "financial_summary"];
  const title = activeTab === "Performance" ? t.performance : activeTab === "Reports" ? t.reports : t.overview;
  const subtitle = activeTab === "Performance" ? t.performanceSubtitle : activeTab === "Reports" ? t.reportsSubtitle : t.overviewSubtitle;

  return <div className="space-y-5" dir={language === "ur" ? "rtl" : "ltr"}>
    {activeTab !== "Performance" && activeTab !== "Reports" && <section className="v4-hero flex items-center justify-between gap-6 overflow-hidden rounded-3xl p-7 text-white" style={{ "--nc-accent": portal.accent } as CSSProperties}>
      <div>
        <small className="text-xs font-semibold uppercase tracking-wider text-[#b7f2ee]">{t.eyebrow}</small>
        <h2 className="mt-2 text-2xl font-bold md:text-3xl">{title}</h2>
        <p className="mt-2 text-sm text-[#e1f6f6]">{subtitle}</p>
      </div>
      <PortalArt portal={portal} />
    </section>}
    {(activeTab === "Performance" || activeTab === "Reports") && <header>
      <h2 className="text-xl font-bold text-ink">{title}</h2>
      <p className="mt-1 text-sm text-muted">{subtitle}</p>
    </header>}
    <ReportingDashboard language={language} sectionKeys={sectionKeys} />
  </div>;
}
import type { CSSProperties } from "react";
