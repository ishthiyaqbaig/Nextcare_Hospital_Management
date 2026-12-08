import type { CSSProperties } from "react";
import { Link } from "react-router-dom";

import { StatusBadge } from "@/components/shared/StatusBadge";
import { Card } from "@/components/ui/card";
import { useI18n } from "@/lib/i18n/translations";

import { PortalArt } from "../iam/PortalArt";
import { V4_PORTALS } from "../iam/portals";

interface VerifiedHospitalContact {
  hospitalName: string;
  hospitalCode: string;
  registrationCode: string;
  region: string;
  currency: string;
  timezone: string;
  phone: string | null;
  emergencyPhone: string | null;
  email: string | null;
  address: string | null;
  visitingHours: string | null;
}

/**
 * Verified source facts from `TN-LKSH-NC-BRD-FRD-001` (`docs/specifications/05_team_implementation_and_prompts.md`)
 * and `HospitalProfile` (`hospital_code="LKSH"`). Official phone, emergency number, email,
 * street address, and general visiting hours remain blank/unconfigured and are omitted rather than invented.
 */
const VERIFIED_HOSPITAL_PROFILE: VerifiedHospitalContact = {
  hospitalName: "Lakshmi Kishore Super Speciality Hospital",
  hospitalCode: "LKSH",
  registrationCode: "DEMO-REG-001",
  region: "Andhra Pradesh, India",
  currency: "INR (₹)",
  timezone: "IST (Asia/Kolkata)",
  phone: null,
  emergencyPhone: null,
  email: null,
  address: null,
  visitingHours: null,
};

const TEXT = {
  en: {
    eyebrow: "LAKSHMI KISHORE SUPER SPECIALITY HOSPITAL • SINGLE-HOSPITAL CARE",
    title: "Lakshmi Kishore Super Speciality Hospital",
    subtitle:
      "Integrated single-hospital care connecting outpatient clinics, nursing, diagnostics, pharmacy, and transparent billing for urban, semi-urban, and rural communities.",
    navAbout: "About Us",
    navServices: "Specialities & Services",
    navSchedule: "OPD Reference",
    navContact: "Contact & Access",
    patientCta: "Patient Portal Sign In",
    staffCta: "Staff Portal Gateway",
    aboutTitle: "About the Hospital",
    aboutBody:
      "Lakshmi Kishore Super Speciality Hospital is planned as a unified single-hospital Super Speciality ecosystem in Andhra Pradesh supporting the complete care journey — registration, appointments, consultations, diagnostics, pharmacy, inpatient care, nursing, billing, discharge, and follow-up.",
    purposeTitle: "Documented Care & System Objectives",
    purposeItems: [
      "Centralized longitudinal patient records across hospital departments (BR-002 / BR-003)",
      "Accessible outpatient registration for rural and urban patients without mandatory phone or email (BR-012 / FR-PAT)",
      "Appointment scheduling and waiting queue coordination (BR-005)",
      "Transparent INR billing, receipts, and financial reconciliation (BR-006)",
      "Strict confidentiality and role-scoped separation from public pages (BR-011 / FR-WEB)",
    ],
    operationalTitle: "Available Patient & Hospital Services (Sprint 1 Operational Scope)",
    operationalBadge: "Live Demo Scope",
    operationalServices: [
      {
        title: "Reception & Patient Registration",
        detail: "Assisted registration, UHID allocation, appointment booking, and waiting queue tokens.",
      },
      {
        title: "General Medicine OPD (OPD-GEN)",
        detail: "Outpatient clinical consultations, diagnosis recording, and electronic medical records.",
      },
      {
        title: "Outpatient Nursing Care",
        detail: "Vitals recording, nursing care assessments, and structured shift handover.",
      },
      {
        title: "Pharmacy & Prescriptions Review",
        detail: "Finalized electronic prescriptions and medicine formulary inspection.",
      },
      {
        title: "Billing, Payments & Receipts",
        detail: "Tariff-based INR invoicing, payment collections, receipts, and controlled refunds.",
      },
      {
        title: "Hospital Administration & Audit",
        detail: "Master department/tariff configuration, IAM access control, and read-only audit oversight.",
      },
    ],
    plannedTitle: "Hospital Departments & Specialities (Approved Scope — Planned Phases)",
    plannedBadge: "Pending Hospital Rollout",
    plannedNote:
      "The following departments belong to the approved hospital scope (BRD/FRD §4.2) and remain deferred beyond the current operational baseline:",
    plannedDepartments: [
      "Emergency & Casualty",
      "Inpatient & Ward Care (IPD)",
      "Intensive Care Unit (ICU)",
      "Operation Theatre (OT)",
      "Maternity & Newborn Care",
      "Central Laboratory",
      "Radiology & Imaging",
      "Blood Bank",
      "Telemedicine Services",
      "Rural Healthcare Outreach",
    ],
    scheduleTitle: "Outpatient Reference Schedule & Clinician Info",
    scheduleBadge: "Demo Reference Schedule",
    scheduleBody:
      "General Medicine outpatient reference slot configuration (OPD-GEN • OPD Room 1 • Doctor Demo LKSH-DEMO-DOC-001): Monday–Saturday, 09:00–17:00 IST (Sundays excluded). Hospital-wide visiting hours and approved practitioner directories/qualifications will appear after formal clinical onboarding.",
    contactTitle: "Official Contact, Location & Emergency Notice",
    contactRegionLabel: "Region & Registration Reference",
    contactHoursLabel: "General Visiting & Emergency Numbers",
    contactPendingNotice:
      "Official hospital telephone numbers, emergency helpline, email address, full street address, and general visiting hours are pending formal hospital approval in HospitalProfile.",
    contactPhoneLabel: "Hospital Telephone",
    contactEmergencyLabel: "Emergency Helpline",
    contactEmailLabel: "Official Email",
    contactAddressLabel: "Hospital Address",
    portalTitle: "Connected Portal Entry",
    portalBody:
      "Public visitors cannot access confidential patient or hospital operational APIs. Authenticated patients and authorized staff must sign in via their separate NextCare V4 portal entry.",
    privacyTitle: "Privacy & Scope Notice",
    privacyBody:
      "Public online appointment submission, public CMS pages, accreditations, statistics, and hospital legal policies (Privacy Policy / Terms of Use) are omitted here because they require formal hospital approval.",
    footerHospital: "Lakshmi Kishore Super Speciality Hospital",
    footerAttribution: "Powered by NextCare Hospital Management System (Proposed by Technext)",
  },
  te: {
    eyebrow: "లక్ష్మీ కిషోర్ సూపర్ స్పెషాలిటీ ఆసుపత్రి • ఏకీకృత వైద్య సేవలు",
    title: "Lakshmi Kishore Super Speciality Hospital (లక్ష్మీ కిషోర్ సూపర్ స్పెషాలిటీ ఆసుపత్రి)",
    subtitle:
      "పట్టణ మరియు గ్రామీణ ప్రజలందరికీ అవుట్‌పేషెంట్ సేవలు, నర్సింగ్, రోగ నిర్ధారణ, ఫార్మసీ మరియు పారదర్శక బిల్లింగ్‌ను అనుసంధానించే ఏకీకృత ఆసుపత్రి వ్యవస్థ.",
    navAbout: "మా గురించి",
    navServices: "విభాగాలు & సేవలు",
    navSchedule: "OPD వేళలు",
    navContact: "సంప్రదింపు & పోర్టల్",
    patientCta: "రోగి పోర్టల్ లాగిన్",
    staffCta: "సిబ్బంది పోర్టల్ గేట్‌వే",
    aboutTitle: "ఆసుపత్రి పరిచయం",
    aboutBody:
      "లక్ష్మీ కిషోర్ సూపర్ స్పెషాలిటీ ఆసుపత్రి ఆంధ్రప్రదేశ్‌లో ఏకీకృత ఆసుపత్రి వేదికగా నమోదు నుండి అపాయింట్‌మెంట్లు, వైద్య పరీక్షలు, ఫార్మసీ, నర్సింగ్, బిల్లింగ్ మరియు ఫాలో-అప్ వరకు సంపూర్ణ సేవలను అందించడానికి రూపొందించబడింది.",
    purposeTitle: "డాక్యుమెంట్ చేయబడిన ఆసుపత్రి లక్ష్యాలు",
    purposeItems: [
      "అన్ని విభాగాలలో కేంద్రీకృత రోగి వైద్య రికార్డుల నిర్వహణ (BR-002 / BR-003)",
      "ఫోన్ లేదా ఇమెయిల్ లేకపోయినా గ్రామీణ మరియు పట్టణ రోగులకు సులభమైన నమోదు (BR-012 / FR-PAT)",
      "క్రమబద్ధమైన అపాయింట్‌మెంట్ మరియు క్యూ టోకెన్ నిర్వహణ (BR-005)",
      "పారదర్శక INR బిల్లింగ్, రసీదులు మరియు ఖాతాల సమన్వయం (BR-006)",
      "రోగుల గోప్యత రక్షణ మరియు పబ్లిక్ వెబ్‌సైట్‌తో వేరు చేసిన ప్రవేశం (BR-011 / FR-WEB)",
    ],
    operationalTitle: "ప్రస్తుతం అందుబాటులో ఉన్న ఆసుపత్రి సేవలు (Sprint 1)",
    operationalBadge: "అందుబాటులో ఉన్న సేవలు",
    operationalServices: [
      {
        title: "రిసెప్షన్ & రోగుల నమోదు",
        detail: "సహాయక నమోదు, UHID కేటాయింపు, అపాయింట్‌మెంట్ బుకింగ్ మరియు క్యూ టోకెన్లు.",
      },
      {
        title: "జనరల్ మెడిసిన్ OPD (OPD-GEN)",
        detail: "అవుట్‌పేషెంట్ వైద్య సంప్రదింపులు, వ్యాధి నిర్ధారణ మరియు ఎలక్ట్రానిక్ వైద్య రికార్డులు.",
      },
      {
        title: "అవుట్‌పేషెంట్ నర్సింగ్ సంరక్షణ",
        detail: "వైటల్స్ నమోదు, నర్సింగ్ అసెస్‌మెంట్ మరియు షిఫ్ట్ హ్యాండోవర్.",
      },
      {
        title: "ఫార్మసీ & ప్రిస్క్రిప్షన్ సమీక్ష",
        detail: "ఖరారు చేయబడిన మందుల చీటీలు మరియు మందుల జాబితా పరిశీలన.",
      },
      {
        title: "బిల్లింగ్, చెల్లింపులు & రసీదులు",
        detail: "టారిఫ్ ఆధారిత INR బిల్లులు, వసూళ్లు, రసీదులు మరియు రీఫండ్ ప్రక్రియలు.",
      },
      {
        title: "పరిపాలన & ఆడిట్ పర్యవేక్షణ",
        detail: "విభాగాలు మరియు టారిఫ్‌ల నిర్వహణ, యాక్సెస్ నియంత్రణ మరియు ఆడిట్ పరిశీలన.",
      },
    ],
    plannedTitle: "ఆమోదిత ఆసుపత్రి విభాగాలు (తదుపరి దశలు)",
    plannedBadge: "తదుపరి దశలు",
    plannedNote:
      "క్రింది విభాగాలు ఆమోదిత ఆసుపత్రి పరిధిలో (BRD/FRD §4.2) ఉన్నాయి మరియు తదుపరి దశల్లో ప్రారంభించబడతాయి:",
    plannedDepartments: [
      "అత్యవసర & క్యాజువాలిటీ విభాగం",
      "ఇన్‌పేషెంట్ & వార్డు సంరక్షణ (IPD)",
      "ఇంటెన్సివ్ కేర్ యూనిట్ (ICU)",
      "ఆపరేషన్ థియేటర్ (OT)",
      "ప్రసూతి & నవజాత శిశు సంరక్షణ",
      "కేంద్ర ప్రయోగశాల (Laboratory)",
      "రేడియాలజీ & స్కానింగ్",
      "బ్లడ్ బ్యాంక్",
      "టెలిమెడిసిన్ సేవలు",
      "గ్రామీణ ఆరోగ్య సేవలు",
    ],
    scheduleTitle: "OPD వేళలు మరియు వైద్యుల సమాచారం",
    scheduleBadge: "డెమో సూచన వేళలు",
    scheduleBody:
      "జనరల్ మెడిసిన్ అవుట్‌పేషెంట్ సూచన సమయాలు (OPD-GEN • OPD Room 1 • Doctor Demo LKSH-DEMO-DOC-001): సోమవారం నుండి శనివారం వరకు, 09:00–17:00 IST (ఆదివారం సెలవు). ఆసుపత్రి అధికారిక సందర్శన వేళలు మరియు వైద్యుల వివరాలు ఆసుపత్రి ఆమోదం తర్వాత ప్రచురించబడతాయి.",
    contactTitle: "సంప్రదింపు, చిరునామా & అత్యవసర సూచన",
    contactRegionLabel: "ప్రాంతం మరియు రిజిస్ట్రేషన్ సూచన",
    contactHoursLabel: "సంప్రదింపు నంబర్లు & సందర్శన వేళలు",
    contactPendingNotice:
      "అధికారిక ఫోన్ నంబర్లు, అత్యవసర హెల్ప్‌లైన్, ఇమెయిల్, పూర్తి చిరునామా మరియు సందర్శన వేళలు ఆసుపత్రి ఆమోదం కోసం వేచి ఉన్నాయి (HospitalProfile లో ఖాళీగా ఉన్నాయి).",
    contactPhoneLabel: "ఆసుపత్రి ఫోన్",
    contactEmergencyLabel: "అత్యవసర హెల్ప్‌లైన్",
    contactEmailLabel: "అధికారిక ఇమెయిల్",
    contactAddressLabel: "ఆసుపత్రి చిరునామా",
    portalTitle: "పోర్టల్ ప్రవేశం",
    portalBody:
      "పబ్లిక్ సందర్శకులకు రోగుల లేదా సిబ్బంది గోప్యమైన API లకు ప్రవేశం ఉండదు. రోగులు మరియు సిబ్బంది వేర్వేరు NextCare V4 లాగిన్ ద్వారా ప్రవేశించాలి.",
    privacyTitle: "గోప్యత & పరిధి సూచన",
    privacyBody:
      "ఆన్‌లైన్ అపాయింట్‌మెంట్ అభ్యర్థన ఫారం, CMS నిర్వహణ, గుర్తింపులు మరియు చట్టపరమైన విధానాలు ఆసుపత్రి ఆమోదం కోసం పెండింగ్‌లో ఉన్నాయి.",
    footerHospital: "లక్ష్మీ కిషోర్ సూపర్ స్పెషాలిటీ ఆసుపత్రి (Lakshmi Kishore Super Speciality Hospital)",
    footerAttribution: "NextCare హాస్పిటల్ మేనేజ్‌మెంట్ సిస్టమ్ ద్వారా నిర్వహించబడుతోంది (Technext)",
  },
};

export function PublicWebsitePage() {
  const { language } = useI18n();
  const t = TEXT[language];
  const publicPortal = V4_PORTALS[23];
  const contact = VERIFIED_HOSPITAL_PROFILE;

  return (
    <main className="mx-auto w-full max-w-[1300px] flex-1 px-4 sm:px-6 pb-10 space-y-6">
      <nav
        aria-label="Hospital website sections"
        className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-line bg-card px-4 py-3 text-sm"
      >
        <div className="flex flex-wrap items-center gap-4 font-medium text-ink">
          <a href="#about" className="hover:text-primary">
            {t.navAbout}
          </a>
          <a href="#services" className="hover:text-primary">
            {t.navServices}
          </a>
          <a href="#schedule" className="hover:text-primary">
            {t.navSchedule}
          </a>
          <a href="#hospital-contact" className="hover:text-primary">
            {t.navContact}
          </a>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            to="/login/patient"
            className="rounded-lg bg-primary px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90"
          >
            {t.patientCta}
          </Link>
          <Link
            to="/"
            className="rounded-lg border border-line bg-canvas px-3 py-1.5 text-xs font-medium text-ink hover:border-primary"
          >
            {t.staffCta}
          </Link>
        </div>
      </nav>

      <section
        className="v4-hero flex flex-wrap items-center justify-between gap-6 overflow-hidden rounded-3xl p-7 md:p-10 text-white"
        style={{ "--nc-accent": publicPortal.accent } as CSSProperties}
      >
        <div className="max-w-2xl">
          <small className="text-xs font-semibold uppercase tracking-wider text-[#b7f2ee]">
            {t.eyebrow}
          </small>
          <h1 className="mt-2 text-3xl md:text-4xl font-bold tracking-tight">
            {t.title}
          </h1>
          <p className="mt-2 text-sm md:text-base text-[#e1f6f6]">{t.subtitle}</p>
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

      <section id="about" className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Card className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold text-ink">{t.aboutTitle}</h2>
            <StatusBadge label={contact.hospitalCode} tone="ok" />
          </div>
          <p className="text-sm text-muted">{t.aboutBody}</p>
          <div className="rounded-xl border border-line bg-canvas p-3 text-xs text-muted">
            {contact.region} • {contact.currency} • {contact.timezone}
          </div>
        </Card>

        <Card className="space-y-3">
          <h2 className="text-lg font-semibold text-ink">{t.purposeTitle}</h2>
          <ul className="list-disc pl-5 space-y-1.5 text-sm text-muted">
            {t.purposeItems.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </Card>
      </section>

      <section id="services" className="space-y-4">
        <Card className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold text-ink">{t.operationalTitle}</h2>
            <StatusBadge label={t.operationalBadge} tone="ok" />
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {t.operationalServices.map((svc) => (
              <div
                key={svc.title}
                className="rounded-xl border border-line bg-canvas p-4 space-y-1"
              >
                <h3 className="text-sm font-semibold text-ink">{svc.title}</h3>
                <p className="text-xs text-muted">{svc.detail}</p>
              </div>
            ))}
          </div>
        </Card>

        <Card className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold text-ink">{t.plannedTitle}</h2>
            <StatusBadge label={t.plannedBadge} tone="warn" />
          </div>
          <p className="text-xs text-muted">{t.plannedNote}</p>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-5">
            {t.plannedDepartments.map((dept) => (
              <div
                key={dept}
                className="rounded-lg border border-line bg-canvas px-3 py-2 text-xs font-medium text-ink"
              >
                {dept}
              </div>
            ))}
          </div>
        </Card>
      </section>

      <section id="schedule" className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Card className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold text-ink">{t.scheduleTitle}</h2>
            <StatusBadge label={t.scheduleBadge} tone="warn" />
          </div>
          <p className="text-sm text-muted">{t.scheduleBody}</p>
        </Card>

        <Card className="space-y-2">
          <h2 className="text-lg font-semibold text-ink">{t.portalTitle}</h2>
          <p className="text-sm text-muted">{t.portalBody}</p>
          <div className="flex flex-wrap gap-2 pt-1">
            <Link
              to="/login/patient"
              className="inline-flex items-center rounded-lg bg-primary px-3 py-2 text-xs font-semibold text-white hover:opacity-90"
            >
              {t.patientCta}
            </Link>
            <Link
              to="/"
              className="inline-flex items-center rounded-lg border border-line bg-canvas px-3 py-2 text-xs font-medium text-ink hover:border-primary"
            >
              {t.staffCta}
            </Link>
          </div>
        </Card>
      </section>

      <section id="hospital-contact" className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="text-lg font-semibold text-ink">{t.contactTitle}</h2>
          <div className="space-y-1 text-sm text-ink">
            <div className="text-xs uppercase tracking-wide text-muted">
              {t.contactRegionLabel}
            </div>
            <p className="font-medium">
              {contact.region} ({contact.hospitalCode} / {contact.registrationCode})
            </p>
          </div>
          {(contact.phone || contact.emergencyPhone || contact.email || contact.address) ? (
            <div className="space-y-2 text-sm text-ink">
              {contact.phone && (
                <p>
                  <span className="text-muted">{t.contactPhoneLabel}: </span>
                  <a href={`tel:${contact.phone}`} className="font-medium text-primary underline">
                    {contact.phone}
                  </a>
                </p>
              )}
              {contact.emergencyPhone && (
                <p>
                  <span className="text-muted">{t.contactEmergencyLabel}: </span>
                  <a
                    href={`tel:${contact.emergencyPhone}`}
                    className="font-medium text-primary underline"
                  >
                    {contact.emergencyPhone}
                  </a>
                </p>
              )}
              {contact.email && (
                <p>
                  <span className="text-muted">{t.contactEmailLabel}: </span>
                  <a
                    href={`mailto:${contact.email}`}
                    className="font-medium text-primary underline"
                  >
                    {contact.email}
                  </a>
                </p>
              )}
              {contact.address && (
                <p>
                  <span className="text-muted">{t.contactAddressLabel}: </span>
                  <span>{contact.address}</span>
                </p>
              )}
            </div>
          ) : (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-100">
              {t.contactPendingNotice}
            </div>
          )}
        </Card>

        <Card className="space-y-3">
          <h2 className="text-lg font-semibold text-ink">{t.privacyTitle}</h2>
          <p className="text-sm text-muted">{t.privacyBody}</p>
          <div className="border-t border-line pt-3 text-xs text-muted">
            © {t.footerHospital} • {t.footerAttribution}
          </div>
        </Card>
      </section>
    </main>
  );
}
