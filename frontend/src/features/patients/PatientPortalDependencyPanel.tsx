import { useCallback, useEffect, useState, type FormEvent } from "react";

import { EmptyState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { DashboardLanguage } from "@/lib/i18n/translations";
import { isMockMode } from "@/services/mock/provider";

import {
  createPatientContactRequest,
  getPatientPortalCoverage,
  listPatientPortalContactRequests,
  listPatientPortalHealthProgress,
  type PatientContactCategory,
  type PatientContactRequest,
  type PatientHealthProgressEvent,
  type PatientPortalCoverage,
} from "./patientPortalApi";

const COPY = {
  en: {
    demo: "Synthetic preview data. It does not confirm insurance eligibility, guarantee payment, or replace clinical advice.",
    unavailable: "This sample section is available in the connected demo preview.",
    coverage: "Insurance information (demo)", progress: "Treatment & health progress (demo)", contact: "Contact Reception",
    payer: "Insurer", plan: "Plan", policy: "Policy number", member: "Member ID", status: "Sample status", dates: "Coverage dates", limit: "Sample limit",
    readOnly: "Read-only timeline of sample care events. Ask your care team if you need help interpreting a report.",
    category: "Topic", message: "How can Reception help?", submit: "Send demo request", sending: "Sending…", requestNote: "Requests are stored only in this local demo preview and are not sent outside it.",
    categories: { appointment: "Appointments", profile: "Profile correction", records: "Medical records", billing: "Billing / insurance", other: "Other" },
    empty: "No requests yet.", received: "Received", under_review: "Under review", resolved: "Resolved", required: "Enter a short message before sending.", sent: "Your demo request was added to the Reception inbox.",
  },
  te: {
    demo: "కల్పిత ప్రివ్యూ సమాచారం. ఇది బీమా అర్హతను లేదా చెల్లింపును నిర్ధారించదు; వైద్య సలహాకు బదులుకాదు.", unavailable: "ఈ నమూనా విభాగం కనెక్ట్ చేసిన డెమో ప్రివ్యూలో మాత్రమే అందుబాటులో ఉంది.",
    coverage: "బీమా సమాచారం (డెమో)", progress: "చికిత్స & ఆరోగ్య పురోగతి (డెమో)", contact: "రిసెప్షన్‌ను సంప్రదించండి", payer: "బీమా సంస్థ", plan: "పథకం", policy: "పాలసీ నంబర్", member: "సభ్యుని ID", status: "నమూనా స్థితి", dates: "కవరేజ్ తేదీలు", limit: "నమూనా పరిమితి", readOnly: "నమూనా చికిత్స సంఘటనల వీక్షణ మాత్రమే. నివేదికను అర్థం చేసుకోవడంలో సహాయం కావాలంటే మీ వైద్య బృందాన్ని అడగండి.", category: "విషయం", message: "రిసెప్షన్ మీకు ఎలా సహాయపడగలదు?", submit: "డెమో అభ్యర్థన పంపండి", sending: "పంపుతోంది…", requestNote: "అభ్యర్థనలు ఈ స్థానిక డెమోలో మాత్రమే ఉంటాయి; బయటకు పంపబడవు.", categories: { appointment: "అపాయింట్‌మెంట్లు", profile: "ప్రొఫైల్ సవరణ", records: "వైద్య రికార్డులు", billing: "బిల్లింగ్ / బీమా", other: "ఇతర" }, empty: "ఇంకా అభ్యర్థనలు లేవు.", received: "అందింది", under_review: "సమీక్షలో ఉంది", resolved: "పరిష్కరించబడింది", required: "పంపడానికి చిన్న సందేశం నమోదు చేయండి.", sent: "మీ డెమో అభ్యర్థన రిసెప్షన్ ఇన్‌బాక్స్‌లో చేర్చబడింది." },
  hi: {
    demo: "सिमुलेटेड प्रीव्यू जानकारी। यह बीमा पात्रता या भुगतान की पुष्टि नहीं करती और चिकित्सकीय सलाह का विकल्प नहीं है।", unavailable: "यह नमूना अनुभाग जुड़े हुए डेमो प्रीव्यू में उपलब्ध है।",
    coverage: "बीमा जानकारी (डेमो)", progress: "उपचार और स्वास्थ्य प्रगति (डेमो)", contact: "रिसेप्शन से संपर्क", payer: "बीमाकर्ता", plan: "योजना", policy: "पॉलिसी नंबर", member: "सदस्य ID", status: "नमूना स्थिति", dates: "कवरेज तिथियाँ", limit: "नमूना सीमा", readOnly: "नमूना देखभाल घटनाओं की केवल-पठन समयरेखा। रिपोर्ट समझने के लिए अपनी देखभाल टीम से पूछें।", category: "विषय", message: "रिसेप्शन आपकी कैसे मदद करे?", submit: "डेमो अनुरोध भेजें", sending: "भेजा जा रहा है…", requestNote: "अनुरोध केवल इस स्थानीय डेमो में रहते हैं और बाहर नहीं भेजे जाते।", categories: { appointment: "अपॉइंटमेंट", profile: "प्रोफ़ाइल सुधार", records: "चिकित्सा रिकॉर्ड", billing: "बिलिंग / बीमा", other: "अन्य" }, empty: "अभी कोई अनुरोध नहीं।", received: "प्राप्त", under_review: "समीक्षाधीन", resolved: "हल किया गया", required: "भेजने से पहले छोटा संदेश लिखें।", sent: "आपका डेमो अनुरोध रिसेप्शन इनबॉक्स में जोड़ दिया गया है।" },
  ur: {
    demo: "فرضی پیش نظارہ معلومات۔ یہ انشورنس اہلیت یا ادائیگی کی تصدیق نہیں کرتی اور طبی مشورے کا متبادل نہیں۔", unavailable: "یہ نمونہ حصہ منسلک ڈیمو پیش نظارہ میں دستیاب ہے۔",
    coverage: "انشورنس کی معلومات (ڈیمو)", progress: "علاج اور صحت کی پیش رفت (ڈیمو)", contact: "ریسیپشن سے رابطہ", payer: "انشورنس کمپنی", plan: "منصوبہ", policy: "پالیسی نمبر", member: "ممبر ID", status: "نمونہ حالت", dates: "کوریج کی تاریخیں", limit: "نمونہ حد", readOnly: "نمونہ طبی واقعات کی صرف مطالعہ کی ٹائم لائن۔ رپورٹ سمجھنے کے لیے اپنی نگہداشت ٹیم سے پوچھیں۔", category: "موضوع", message: "ریسیپشن آپ کی کیا مدد کرے؟", submit: "ڈیمو درخواست بھیجیں", sending: "بھیجا جا رہا ہے…", requestNote: "درخواستیں صرف اس مقامی ڈیمو میں محفوظ ہوتی ہیں اور باہر نہیں بھیجی جاتیں۔", categories: { appointment: "اپائنٹمنٹس", profile: "پروفائل کی درستگی", records: "طبی ریکارڈ", billing: "بلنگ / انشورنس", other: "دیگر" }, empty: "ابھی کوئی درخواست نہیں۔", received: "موصول", under_review: "جائزے میں", resolved: "حل شدہ", required: "بھیجنے سے پہلے مختصر پیغام لکھیں۔", sent: "آپ کی ڈیمو درخواست ریسیپشن اِن باکس میں شامل کر دی گئی ہے۔" },
} as const;

type Props = { tab: "Health Progress" | "Insurance Information" | "Help & Contact"; language: DashboardLanguage; initialCategory?: PatientContactCategory };

export function PatientPortalDependencyPanel({ tab, language, initialCategory = "other" }: Props) {
  const t = COPY[language];
  const [coverage, setCoverage] = useState<PatientPortalCoverage | null>(null);
  const [events, setEvents] = useState<PatientHealthProgressEvent[]>([]);
  const [requests, setRequests] = useState<PatientContactRequest[]>([]);
  const [category, setCategory] = useState<PatientContactCategory>(initialCategory);
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => { setCategory(initialCategory); }, [initialCategory]);
  const loadRequests = useCallback(async () => {
    try { setRequests((await listPatientPortalContactRequests()).items); } catch { setRequests([]); }
  }, []);
  useEffect(() => {
    if (!isMockMode) return;
    if (tab === "Insurance Information") void getPatientPortalCoverage().then(setCoverage).catch(() => setCoverage(null));
    if (tab === "Health Progress") void listPatientPortalHealthProgress().then(setEvents).catch(() => setEvents([]));
    if (tab === "Help & Contact") void loadRequests();
  }, [tab, loadRequests]);

  async function submit(e: FormEvent) {
    e.preventDefault(); setError(""); setNotice("");
    if (!message.trim()) { setError(t.required); return; }
    setSending(true);
    try { await createPatientContactRequest({ category, message: message.trim() }); setMessage(""); setNotice(t.sent); await loadRequests(); }
    catch { setError(t.unavailable); }
    finally { setSending(false); }
  }

  const title = tab === "Insurance Information" ? t.coverage : tab === "Health Progress" ? t.progress : t.contact;
  if (!isMockMode) return <Card className="space-y-2 p-6"><h2 className="text-lg font-bold">{title}</h2><p className="text-sm text-muted">{t.unavailable}</p></Card>;

  if (tab === "Insurance Information") return <Card className="space-y-4 p-6"><div><h2 className="text-lg font-bold text-ink">{t.coverage}</h2><p className="text-sm text-muted">{t.demo}</p></div>{coverage ? <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{[[t.payer, coverage.payer_name], [t.plan, coverage.plan_name], [t.policy, coverage.policy_number], [t.member, coverage.member_id], [t.status, coverage.status], [t.dates, `${coverage.valid_from} — ${coverage.valid_to}`], [t.limit, `₹${coverage.coverage_limit_inr}`]].map(([label, value]) => <div key={label}><dt className="text-xs font-semibold uppercase text-muted">{label}</dt><dd className="mt-1 font-medium">{value}</dd></div>)}</dl> : <p>{t.unavailable}</p>}<p className="text-xs text-muted">{coverage?.note}</p></Card>;
  if (tab === "Health Progress") return <Card className="space-y-4 p-6"><div><h2 className="text-lg font-bold text-ink">{t.progress}</h2><p className="text-sm text-muted">{t.readOnly} {t.demo}</p></div>{events.length ? <ol className="space-y-3">{events.map((event) => <li key={event.id} className="rounded-xl border border-line p-4"><div className="flex flex-wrap justify-between gap-2"><strong>{event.title}</strong><StatusBadge label={event.status} tone="neutral" /></div><p className="text-xs text-muted">{event.occurred_at} · {event.category} · {event.provider}</p><p className="mt-2 text-sm">{event.summary}</p></li>)}</ol> : <EmptyState title={t.progress} description={t.unavailable} />}</Card>;
  return <div className="space-y-4"><Card className="space-y-4 p-6"><div><h2 className="text-lg font-bold text-ink">{t.contact}</h2><p className="text-sm text-muted">{t.requestNote}</p></div><form className="space-y-3" onSubmit={(e) => void submit(e)}><label className="block text-sm font-medium">{t.category}<select className="mt-1 block w-full rounded-lg border border-line bg-canvas p-2" value={category} onChange={(e) => setCategory(e.target.value as PatientContactCategory)}>{(Object.keys(t.categories) as PatientContactCategory[]).map((key) => <option key={key} value={key}>{t.categories[key]}</option>)}</select></label><label className="block text-sm font-medium">{t.message}<textarea className="mt-1 block w-full rounded-lg border border-line bg-canvas p-2" maxLength={1000} rows={4} value={message} onChange={(e) => setMessage(e.target.value)} /></label>{error && <p role="alert" className="text-sm text-red-700">{error}</p>}{notice && <p role="status" className="text-sm text-emerald-700">{notice}</p>}<Button type="submit" disabled={sending}>{sending ? t.sending : t.submit}</Button></form></Card><Card className="space-y-3 p-6"><h3 className="font-semibold">{t.contact} · {t.demo}</h3>{requests.length ? requests.map((request) => <div key={request.id} className="rounded-lg border border-line p-3"><div className="flex justify-between gap-2"><strong>{request.reference}</strong><StatusBadge label={t[request.status]} tone={request.status === "resolved" ? "ok" : request.status === "received" ? "warn" : "neutral"} /></div><p className="text-sm">{request.message}</p><p className="text-xs text-muted">{t.categories[request.category]} · {request.created_at_ist}</p></div>) : <EmptyState title={t.contact} description={t.empty} />}</Card></div>;
}
