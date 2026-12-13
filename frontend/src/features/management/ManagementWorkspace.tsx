import { useState } from "react";
import { BarChart3, CalendarDays, ChevronRight, FileText, IndianRupee, Users } from "lucide-react";

import { Card } from "@/components/ui/card";
import type { V4PortalMeta } from "@/features/iam/portals";
import { PortalArt } from "@/features/iam/PortalArt";
import { usePreferences } from "@/app/usePreferences";
import type { DashboardLanguage } from "@/lib/i18n/translations";

type Copy = {
  eyebrow: string;
  title: string;
  subtitle: string;
  appointments: string;
  waiting: string;
  occupancy: string;
  collections: string;
  viewDetails: string;
  attention: string;
  attentionSubtitle: string;
  open: string;
  performance: string;
  performanceSubtitle: string;
  reports: string;
  reportsSubtitle: string;
  department: string;
  target: string;
  status: string;
  reportReady: string;
  openReport: string;
  note: string;
  noIssues: string;
  detailsTitle: string;
  appointmentsDetail: string;
  waitingDetail: string;
  occupancyDetail: string;
  collectionsDetail: string;
  close: string;
  downloadReport: string;
  attentionDetail: string;
};

const COPY: Record<DashboardLanguage, Copy> = {
  en: {
    eyebrow: "TODAY AT LAKSHMI KISHORE HOSPITAL", title: "Hospital overview", subtitle: "A clear snapshot for today’s decisions.",
    appointments: "Appointments today", waiting: "Patients waiting", occupancy: "Bed occupancy", collections: "Collections today", viewDetails: "View details",
    attention: "Needs attention", attentionSubtitle: "Items that may need a leadership decision today.", open: "Open",
    performance: "Department performance", performanceSubtitle: "Today’s activity against the daily target.", reports: "Reports", reportsSubtitle: "Download-ready summaries for your review.",
    department: "Department", target: "Daily target", status: "Status", reportReady: "Ready", openReport: "Open report", note: "Showing demo information for preview.", noIssues: "Everything is on track today.",
    detailsTitle: "Today’s details", appointmentsDetail: "42 appointments are scheduled today: 28 confirmed, 9 checked in and 5 awaiting confirmation.", waitingDetail: "11 patients are waiting across reception and OPD. The longest current wait is 32 minutes.", occupancyDetail: "74 of 100 beds are occupied. 12 beds are expected to become available after planned discharges.", collectionsDetail: "₹1.28 lakh has been collected today across cash, card, UPI and insurance payments.", close: "Close",
    downloadReport: "Download report", attentionDetail: "Six laboratory reports are awaiting review beyond the preferred turnaround time. The laboratory supervisor has been notified; the next review checkpoint is in 30 minutes.",
  },
  te: {
    eyebrow: "లక్ష్మీ కిషోర్ ఆసుపత్రిలో ఈ రోజు", title: "ఆసుపత్రి అవలోకనం", subtitle: "ఈ రోజు నిర్ణయాల కోసం స్పష్టమైన సమాచారం.",
    appointments: "ఈ రోజు అపాయింట్‌మెంట్లు", waiting: "వేచి ఉన్న రోగులు", occupancy: "పడకల వినియోగం", collections: "ఈ రోజు వసూళ్లు", viewDetails: "వివరాలు చూడండి",
    attention: "శ్రద్ధ అవసరం", attentionSubtitle: "ఈ రోజు నిర్వహణ నిర్ణయం అవసరమయ్యే అంశాలు.", open: "తెరవండి",
    performance: "విభాగ పనితీరు", performanceSubtitle: "రోజువారీ లక్ష్యంతో పోలిస్తే ఈ రోజు పనితీరు.", reports: "నివేదికలు", reportsSubtitle: "మీ సమీక్ష కోసం సిద్ధంగా ఉన్న సారాంశాలు.",
    department: "విభాగం", target: "రోజువారీ లక్ష్యం", status: "స్థితి", reportReady: "సిద్ధంగా ఉంది", openReport: "నివేదిక తెరవండి", note: "ప్రివ్యూ కోసం డెమో సమాచారం చూపబడుతోంది.", noIssues: "ఈ రోజు అన్నీ సవ్యంగా ఉన్నాయి.",
    detailsTitle: "ఈ రోజు వివరాలు", appointmentsDetail: "ఈ రోజు 42 అపాయింట్‌మెంట్లు ఉన్నాయి: 28 నిర్ధారించబడ్డాయి, 9 చెక్ ఇన్ అయ్యారు మరియు 5 నిర్ధారణ కోసం వేచి ఉన్నాయి.", waitingDetail: "రిసెప్షన్ మరియు OPDలో 11 మంది రోగులు వేచి ఉన్నారు. అత్యధిక వేచిచూసే సమయం 32 నిమిషాలు.", occupancyDetail: "100 పడకలలో 74 నిండి ఉన్నాయి. ప్రణాళికాబద్ధ డిశ్చార్జ్‌ల తర్వాత 12 పడకలు అందుబాటులోకి వస్తాయి.", collectionsDetail: "నగదు, కార్డ్, UPI మరియు బీమా చెల్లింపుల ద్వారా ఈ రోజు ₹1.28 లక్షలు వసూలయ్యాయి.", close: "మూసివేయండి",
    downloadReport: "నివేదిక డౌన్‌లోడ్ చేయండి", attentionDetail: "ఆరు ల్యాబ్ నివేదికలు ప్రాధాన్య సమీక్ష సమయాన్ని దాటాయి. ల్యాబ్ పర్యవేక్షకుడికి సమాచారం అందించబడింది; తదుపరి సమీక్ష 30 నిమిషాల్లో ఉంది.",
  },
  hi: {
    eyebrow: "लक्ष्मी किशोर अस्पताल में आज", title: "अस्पताल का अवलोकन", subtitle: "आज के निर्णयों के लिए एक स्पष्ट तस्वीर।",
    appointments: "आज की अपॉइंटमेंट", waiting: "प्रतीक्षारत मरीज", occupancy: "बेड उपयोग", collections: "आज की वसूली", viewDetails: "विवरण देखें",
    attention: "ध्यान आवश्यक", attentionSubtitle: "वे बातें जिन पर आज प्रबंधन का निर्णय चाहिए।", open: "खोलें",
    performance: "विभाग प्रदर्शन", performanceSubtitle: "दैनिक लक्ष्य के मुकाबले आज की गतिविधि।", reports: "रिपोर्ट", reportsSubtitle: "आपकी समीक्षा के लिए तैयार सारांश।",
    department: "विभाग", target: "दैनिक लक्ष्य", status: "स्थिति", reportReady: "तैयार", openReport: "रिपोर्ट खोलें", note: "पूर्वावलोकन के लिए डेमो जानकारी दिखाई जा रही है।", noIssues: "आज सब कुछ सही चल रहा है।",
    detailsTitle: "आज का विवरण", appointmentsDetail: "आज 42 अपॉइंटमेंट निर्धारित हैं: 28 की पुष्टि हो चुकी है, 9 चेक-इन हैं और 5 की पुष्टि बाकी है।", waitingDetail: "रिसेप्शन और ओपीडी में 11 मरीज प्रतीक्षा कर रहे हैं। सबसे लंबी प्रतीक्षा 32 मिनट है।", occupancyDetail: "100 में से 74 बेड भरे हैं। नियोजित डिस्चार्ज के बाद 12 बेड उपलब्ध होंगे।", collectionsDetail: "नकद, कार्ड, UPI और बीमा भुगतान में आज ₹1.28 लाख की वसूली हुई है।", close: "बंद करें",
    downloadReport: "रिपोर्ट डाउनलोड करें", attentionDetail: "छह लैब रिपोर्ट पसंदीदा समीक्षा समय से अधिक समय से लंबित हैं। लैब पर्यवेक्षक को सूचित किया गया है; अगला समीक्षा बिंदु 30 मिनट में है।",
  },
  ur: {
    eyebrow: "لکشمی کشور ہسپتال میں آج", title: "ہسپتال کا جائزہ", subtitle: "آج کے فیصلوں کے لیے ایک واضح منظر۔",
    appointments: "آج کی اپائنٹمنٹس", waiting: "منتظر مریض", occupancy: "بستروں کا استعمال", collections: "آج کی وصولیاں", viewDetails: "تفصیلات دیکھیں",
    attention: "توجہ درکار", attentionSubtitle: "وہ معاملات جن پر آج انتظامیہ کا فیصلہ درکار ہے۔", open: "کھولیں",
    performance: "شعبہ جاتی کارکردگی", performanceSubtitle: "روزانہ ہدف کے مقابلے میں آج کی سرگرمی۔", reports: "رپورٹس", reportsSubtitle: "آپ کے جائزے کے لیے تیار خلاصے۔",
    department: "شعبہ", target: "روزانہ ہدف", status: "حالت", reportReady: "تیار", openReport: "رپورٹ کھولیں", note: "پیش منظر کے لیے ڈیمو معلومات دکھائی جا رہی ہیں۔", noIssues: "آج سب کچھ درست چل رہا ہے۔",
    detailsTitle: "آج کی تفصیلات", appointmentsDetail: "آج 42 اپائنٹمنٹس طے ہیں: 28 کی تصدیق ہو چکی ہے، 9 چیک اِن ہیں اور 5 تصدیق کے منتظر ہیں۔", waitingDetail: "ریسیپشن اور او پی ڈی میں 11 مریض منتظر ہیں۔ موجودہ طویل ترین انتظار 32 منٹ ہے۔", occupancyDetail: "100 میں سے 74 بستر بھرے ہیں۔ طے شدہ ڈسچارج کے بعد 12 بستر دستیاب ہوں گے۔", collectionsDetail: "نقد، کارڈ، UPI اور انشورنس ادائیگیوں سے آج ₹1.28 لاکھ وصول ہوئے ہیں۔", close: "بند کریں",
    downloadReport: "رپورٹ ڈاؤن لوڈ کریں", attentionDetail: "چھ لیبارٹری رپورٹس ترجیحی جائزے کے وقت سے زیادہ دیر سے منتظر ہیں۔ لیبارٹری سپروائزر کو مطلع کر دیا گیا ہے؛ اگلا جائزہ 30 منٹ میں ہے۔",
  },
};

const metrics = [
  { key: "appointments", value: "42", icon: CalendarDays, detailKey: "appointmentsDetail" },
  { key: "waiting", value: "11", icon: Users, detailKey: "waitingDetail" },
  { key: "occupancy", value: "74%", icon: BarChart3, detailKey: "occupancyDetail" },
  { key: "collections", value: "₹1.28L", icon: IndianRupee, detailKey: "collectionsDetail" },
] as const;

const rows = [
  { department: "Cardiology", value: "88%", tone: "bg-emerald-500", status: "On track" },
  { department: "General Medicine", value: "76%", tone: "bg-cyan-500", status: "On track" },
  { department: "Laboratory", value: "61%", tone: "bg-amber-500", status: "Review capacity" },
];

export function ManagementWorkspace({ portal, activeTab }: { portal: V4PortalMeta; activeTab: string }) {
  const { lang } = usePreferences();
  const language = (["en", "te", "hi", "ur"][lang] ?? "en") as DashboardLanguage;
  const t = COPY[language];
  const [selectedMetric, setSelectedMetric] = useState<(typeof metrics)[number] | null>(null);
  const [attentionOpen, setAttentionOpen] = useState(false);

  const activeContent = activeTab === "Performance" ? "performance" : activeTab === "Reports" ? "reports" : "overview";
  const downloadReport = (report: string) => {
    const content = `${report}\nLakshmi Kishore Super Speciality Hospital\n\nPreview report generated from the Management dashboard.\n\nAppointments today: 42\nPatients waiting: 11\nBed occupancy: 74%\nCollections today: ₹1.28L\n`;
    const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${report.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.txt`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  };

  return <div className="space-y-5" dir={language === "ur" ? "rtl" : "ltr"}>
    {activeContent === "overview" && <>
      <section className="v4-hero flex items-center justify-between gap-6 overflow-hidden rounded-3xl p-7 text-white" style={{ "--nc-accent": portal.accent } as React.CSSProperties}>
        <div>
          <small className="text-xs font-semibold uppercase tracking-wider text-[#b7f2ee]">{t.eyebrow}</small>
          <h2 className="mt-2 text-2xl font-bold md:text-3xl">{t.title}</h2>
          <p className="mt-2 text-sm text-[#e1f6f6]">{t.subtitle}</p>
        </div>
        <PortalArt portal={portal} />
      </section>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {metrics.map((metric) => { const { key, value, icon: Icon } = metric; return <button key={key} type="button" onClick={() => setSelectedMetric(metric)} className="rounded-2xl border border-line bg-surface p-5 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-primary/50">
          <Icon className="mb-3 h-5 w-5 text-primary" aria-hidden="true" /><p className="text-xs font-medium uppercase tracking-wide text-muted">{t[key]}</p><p className="mt-1 text-3xl font-bold text-ink">{value}</p><span className="mt-3 inline-flex text-sm font-semibold text-primary">{t.viewDetails} <ChevronRight className="mt-0.5 h-4 w-4" /></span>
        </button>; })}
      </div>
      {selectedMetric && <div role="dialog" aria-modal="true" aria-label={`${t[selectedMetric.key]} ${t.detailsTitle}`} className="fixed inset-0 z-[120] grid place-items-center bg-slate-950/45 p-4" onClick={() => setSelectedMetric(null)}>
        <section className="w-full max-w-lg rounded-2xl border border-line bg-surface p-6 shadow-2xl" onClick={(event) => event.stopPropagation()}>
          <p className="text-xs font-semibold uppercase tracking-wide text-primary">{t.detailsTitle}</p><h3 className="mt-2 text-xl font-bold text-ink">{t[selectedMetric.key]}: {selectedMetric.value}</h3><p className="mt-3 leading-6 text-muted">{t[selectedMetric.detailKey]}</p>
          <button type="button" onClick={() => setSelectedMetric(null)} className="mt-5 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:opacity-90">{t.close}</button>
        </section>
      </div>}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-[1.2fr_0.8fr]">
        <Card className="space-y-4"><div><h3 className="text-lg font-bold text-ink">{t.attention}</h3><p className="mt-1 text-sm text-muted">{t.attentionSubtitle}</p></div>
          <div className="rounded-xl border border-line bg-canvas p-4"><p className="font-semibold text-ink">Laboratory turnaround time</p><p className="mt-1 text-sm text-muted">6 pending reports have crossed the preferred review time.</p><button type="button" onClick={() => setAttentionOpen(true)} className="mt-3 text-sm font-semibold text-primary">{t.open} →</button></div>
          <p className="text-sm text-muted">{t.noIssues}</p>
        </Card>
        <Card className="space-y-3"><h3 className="text-lg font-bold text-ink">{t.reports}</h3><p className="text-sm text-muted">{t.reportsSubtitle}</p>{["Daily hospital summary", "Revenue collection summary", "Capacity review"].map((report) => <button key={report} type="button" onClick={() => downloadReport(report)} className="flex w-full items-center justify-between rounded-lg border border-line px-3 py-2 text-left text-sm font-medium text-ink hover:bg-canvas"><span>{report}</span><FileText className="h-4 w-4 text-primary" /></button>)}</Card>
      </div>
    </>}
    {activeContent === "performance" && <Card className="space-y-5"><div><h2 className="text-xl font-bold text-ink">{t.performance}</h2><p className="mt-1 text-sm text-muted">{t.performanceSubtitle}</p></div><div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="border-b border-line text-xs uppercase text-muted"><tr><th className="px-3 py-3">{t.department}</th><th className="px-3 py-3">{t.target}</th><th className="px-3 py-3">{t.status}</th></tr></thead><tbody>{rows.map((row) => <tr key={row.department} className="border-b border-line last:border-0"><td className="px-3 py-4 font-semibold text-ink">{row.department}</td><td className="px-3 py-4"><div className="flex items-center gap-3"><div className="h-2 w-32 overflow-hidden rounded-full bg-canvas"><div className={`h-full ${row.tone}`} style={{ width: row.value }} /></div><span className="font-medium text-ink">{row.value}</span></div></td><td className="px-3 py-4 text-muted">{row.status}</td></tr>)}</tbody></table></div></Card>}
    {activeContent === "reports" && <Card className="space-y-4"><div><h2 className="text-xl font-bold text-ink">{t.reports}</h2><p className="mt-1 text-sm text-muted">{t.reportsSubtitle}</p></div>{["Daily hospital summary", "Revenue collection summary", "Capacity review"].map((report) => <div key={report} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line p-4"><div><p className="font-semibold text-ink">{report}</p><p className="text-sm text-muted">{t.reportReady}</p></div><button type="button" onClick={() => downloadReport(report)} className="rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:opacity-90">{t.downloadReport}</button></div>)}</Card>}
    {attentionOpen && <div role="dialog" aria-modal="true" aria-label="Laboratory turnaround time" className="fixed inset-0 z-[120] grid place-items-center bg-slate-950/45 p-4" onClick={() => setAttentionOpen(false)}><section className="w-full max-w-lg rounded-2xl border border-line bg-surface p-6 shadow-2xl" onClick={(event) => event.stopPropagation()}><p className="text-xs font-semibold uppercase tracking-wide text-primary">{t.attention}</p><h3 className="mt-2 text-xl font-bold text-ink">Laboratory turnaround time</h3><p className="mt-3 leading-6 text-muted">{t.attentionDetail}</p><button type="button" onClick={() => setAttentionOpen(false)} className="mt-5 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-white hover:opacity-90">{t.close}</button></section></div>}
  </div>;
}
