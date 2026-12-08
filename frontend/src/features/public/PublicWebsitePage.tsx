import type { CSSProperties } from "react";
import { Link } from "react-router-dom";

import { Card } from "@/components/ui/card";
import { useI18n } from "@/lib/i18n/translations";

import { PortalArt } from "../iam/PortalArt";
import { V4_PORTALS } from "../iam/portals";

const TEXT = {
  en: {
    eyebrow: "PUBLIC INFORMATION • NO WORKSPACE GRANT REQUIRED",
    title: "Lakshmi Kishore Super Speciality Hospital",
    subtitle:
      "Single-hospital care connected across outpatient clinics, nursing, diagnostics, and transparent billing.",
    patientCta: "Patient portal",
    staffCta: "Staff workspace gateway",
    aboutTitle: "About NextCare Hospital Platform",
    aboutBody:
      "Lakshmi Kishore Super Speciality Hospital operates a unified digital hospital system with isolated patient and public access.",
    servicesTitle: "Clinical & Operational Services",
    services: [
      "Reception & Appointment Scheduling",
      "Outpatient Consultation & EMR",
      "Outpatient Nursing & Vitals Handoff",
      "Prescriptions & Formulary Review",
      "Transparent INR Billing & Receipts",
      "Emergency, IPD & Diagnostics (Planned Phases)",
    ],
    noticeTitle: "Access & Privacy Notice",
    noticeBody:
      "Public website access is anonymous and isolated from internal staff, clinical, and financial APIs. Hospital contact and public CMS booking remain deferred pending hospital sign-off.",
  },
  te: {
    eyebrow: "పబ్లిక్ సమాచారం • లాగిన్ అవసరం లేదు",
    title: "Lakshmi Kishore Super Speciality Hospital (లక్ష్మీ కిషోర్ సూపర్ స్పెషాలిటీ ఆసుపత్రి)",
    subtitle:
      "అవుట్‌పేషెంట్ సేవలు, నర్సింగ్, రోగ నిర్ధారణ మరియు పారదర్శక బిల్లింగ్‌ను అనుసంధానించే ఏకీకృత ఆసుపత్రి వ్యవస్థ.",
    patientCta: "రోగి పోర్టల్ (Patient Portal)",
    staffCta: "సిబ్బంది పోర్టల్ గేట్‌వే",
    aboutTitle: "ఆసుపత్రి డిజిటల్ వేదిక గురించి",
    aboutBody:
      "లక్ష్మీ కిషోర్ సూపర్ స్పెషాలిటీ ఆసుపత్రిలో రోగుల మరియు పబ్లిక్ ప్రవేశం సిబ్బంది వ్యవస్థల నుండి వేరుగా ఉంటుంది.",
    servicesTitle: "ఆసుపత్రి సేవలు మరియు విభాగాలు",
    services: [
      "రిసెప్షన్ & అపాయింట్‌మెంట్ నమోదు",
      "అవుట్‌పేషెంట్ వైద్య సేవలు & EMR",
      "నర్సింగ్ & వైటల్స్ పర్యవేక్షణ",
      "ప్రిస్క్రిప్షన్ & మందుల సమీక్ష",
      "పారదర్శక బిల్లింగ్ & రసీదులు",
      "అత్యవసర, ఇన్‌పేషెంట్ & డయాగ్నోస్టిక్స్ (తదుపరి దశలు)",
    ],
    noticeTitle: "ప్రవేశం మరియు గోప్యతా సూచన",
    noticeBody:
      "పబ్లిక్ వెబ్‌సైట్ అనామక సమాచారం మాత్రమే అందిస్తుంది; అంతర్గత క్లినికల్ మరియు ఆర్థిక డేటా సురక్షితంగా వేరుచేయబడింది.",
  },
};

export function PublicWebsitePage() {
  const { language } = useI18n();
  const t = TEXT[language];
  const publicPortal = V4_PORTALS[23];
  return (
    <main className="mx-auto w-full max-w-[1300px] flex-1 px-6 pb-10 space-y-6">
      <section
        className="v4-hero my-6 flex items-center justify-between gap-6 overflow-hidden rounded-3xl p-8 md:p-11 text-white"
        style={{ "--nc-accent": publicPortal.accent } as CSSProperties}
      >
        <div>
          <small className="text-xs font-semibold uppercase tracking-wider text-[#b7f2ee]">
            {t.eyebrow}
          </small>
          <h1 className="mt-2 text-3xl md:text-4xl font-bold tracking-tight">
            {t.title}
          </h1>
          <p className="mt-2 text-sm md:text-base text-[#e1f6f6]">
            {t.subtitle}
          </p>
          <div className="mt-5 flex flex-wrap gap-3">
            <Link
              to="/login/patient"
              className="inline-flex items-center rounded-lg bg-white px-4 py-2.5 text-sm font-semibold text-secondary hover:bg-teal-50"
            >
              {t.patientCta}
            </Link>
            <Link
              to="/"
              className="inline-flex items-center rounded-lg border border-white/40 px-4 py-2.5 text-sm font-medium text-white hover:bg-white/10"
            >
              {t.staffCta}
            </Link>
          </div>
        </div>
        <PortalArt portal={publicPortal} />
      </section>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Card className="space-y-2">
          <h2 className="text-lg font-semibold text-ink">{t.aboutTitle}</h2>
          <p className="text-sm text-muted">{t.aboutBody}</p>
        </Card>
        <Card className="space-y-2">
          <h2 className="text-lg font-semibold text-ink">{t.noticeTitle}</h2>
          <p className="text-xs text-muted">{t.noticeBody}</p>
        </Card>
      </div>

      <Card className="space-y-3">
        <h2 className="text-lg font-semibold text-ink">{t.servicesTitle}</h2>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {t.services.map((svc) => (
            <div
              key={svc}
              className="rounded-xl border border-line bg-canvas px-4 py-3 text-sm font-medium text-ink"
            >
              {svc}
            </div>
          ))}
        </div>
      </Card>
    </main>
  );
}
