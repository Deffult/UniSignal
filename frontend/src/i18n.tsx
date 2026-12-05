import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { store } from "./api/client";

export type Lang = "en" | "ar";

const en = {
  appTagline: "campus service intelligence", langName: "العربية", agoNow: "just now", agoMin: "{n} min ago", agoH: "{n} h ago", agoD: "{n} d ago",
  navDashboard: "Dashboard", navMap: "Map", navReport: "Report", navStaff: "Staff",
  demoBanner: "True security begins with design and architecture", notFound: "Page not found.", goHome: "Go to the dashboard", loading: "Loading…",
  errTitle: "Something went wrong", errBody: "The page hit an unexpected error. Nothing you submitted was lost.", reload: "Reload",
  errNetwork: "Cannot reach the server. Check your connection and try again.", errTimeout: "The server took too long to answer. Please try again.", errRate: "Too many requests. Please wait a moment and try again.",
  "status.reported": "Reported", "status.confirmed": "Confirmed", "status.investigating": "Investigating", "status.resolved": "Resolved",
  "health.healthy": "healthy", "health.degraded": "degraded", "health.disrupted": "disrupted",
  "cat.wifi": "Wi-Fi outage", "cat.power": "Power outage", "cat.elevator": "Elevator out of service", "cat.printer": "Printer / print station down", "cat.lab_equipment": "Lab equipment fault", "cat.hvac": "Heating / cooling problem", "cat.water": "Water leak / no water", "cat.crowding": "Study space overcrowded",
  "svc.wifi": "Wi-Fi", "svc.elevator": "Elevator", "svc.printer": "Printers", "svc.lab": "Labs", "svc.study": "Study space", "svc.food": "Food", "svc.laundry": "Laundry",
  "actor.community": "community", "actor.admin": "staff", "actor.system": "system",
  homeHealthy: "buildings healthy", homeDegraded: "buildings degraded", homeDisrupted: "buildings disrupted", homeActive: "Active incidents ({n})", homeCampus: "Campus health",
  homeNoActive: "No active incidents right now.", homeNote: "Auto-refreshes every 15 seconds. Status is derived from anonymous student reports and community confirmations — not from real sensors.",
  noIncidents: "No incidents.", supportersTitle: "Distinct anonymous supporters", severityN: "severity {n}",
  mapPicker: "Building (keyboard / screen-reader alternative to the map)", mapPick: "Select a building…", mapFictional: "Fictional campus. ", mapLegend: "healthy / degraded / disrupted. Number = active incidents. Tap a building.",
  mapSelect: "Select a building", mapHint: "Tap a building on the map to see its services, incidents and nearby alternatives.", mapNoActive: "No active incidents here.",
  altFor: "Alternatives for {svc}", altLine: "{name} — ~{n} min walk ({health})", altNone: "No usable alternative found.", reportHere: "Report a problem here",
  altReason: "{svc} not reported as affected; building health {score}/100", altTitle: "Nearby alternatives · {svc}",
  incLocation: "Location: {loc} · ", incMeta: "severity {sev} · {n} report(s) · first reported {when}", incResolution: "Resolution: {r}", incHistory: "Status history", incBy: "by {actor} · {when}",
  incReports: "Anonymous reports (privacy-redacted)", incGrouping: "Grouping explanation", incScore: "score {s}", incConfirm: "Community confirmation",
  summary: "{label} reported at {building}{loc}: {reports} report(s) from {supporters} distinct anonymous student(s). Current status: {status}.", summaryNear: " near {loc}",
  generated: "Generated summary (deterministic template — no AI model used)",
  "r.first": "first report", "r.supporters": "{n} distinct anonymous supporters (threshold 3)", "r.fixed": "{n} distinct community votes say it is fixed", "r.expired": "expired: unconfirmed and no activity for {n} h", "r.staff": "set by staff",
  repTitle: "Report a campus service problem", repResult: "Result", repGrouped: "Added to an existing incident as a duplicate report.", repNew: "New incident created.", repWhy: "Why was it {how}?", repHowGrouped: "grouped", repHowNew: "treated as new", repSupporters: "{n} supporter(s)",
  repHow: "How reporting works", repH1: "Reports are anonymous: no account, and only a salted hash of a random browser id is stored.", repH2: "Similar reports in the same building and category are grouped using a transparent score.",
  repH3: "{c} distinct supporters confirm an incident; {r} “fixed” votes resolve it.", repH4: "Limit: {n} reports per {m} minutes to prevent spam.",
  fBuilding: "Building", fWhat: "What is wrong?", fWhere: "Where exactly?", fWhereHint: "(optional, e.g. “Room 104”)", fDescribe: "Describe it", fMin: "At least 10 characters",
  fPrivacy: "{n}/500 · Please don’t include names, emails or phone numbers — they are removed automatically but best not to type them.", fSend: "Submit anonymous report", fSending: "Sending…",
  cSupporters: "Supporters: {n} / {m} needed to confirm", cFixed: "“Fixed” votes: {n} / {m}", cSee: "I see this too", cFixedBtn: "It’s fixed now", cLock: "Available once the incident is confirmed",
  cThanks: "Thanks — your confirmation was counted.", cThanksFix: "Thanks — your “it’s fixed” vote was counted.", cResolved: "This incident is resolved. If the problem is back, submit a new report.",
  stAccess: "Staff access", stToken: "Admin token", stSignIn: "Sign in", stSignOut: "Sign out", stSignedIn: "Signed in for this browser session.", stMaint: "Run maintenance (expire/purge)", stBad: "That token was not accepted. Check it and sign in again.", stOut: "Signed out.",
  stMaintDone: "Maintenance: {a} automatic transition(s), {p} purged.", stDemo: "Demo mode: the default token is demo-admin-token. Set ADMIN_TOKEN before any real use.",
  stOverview: "Overview", stIncidents: "Incidents", stReports: "Reports", stAvg: "Avg time to confirm", stMin: "min", stBuildings: "Buildings", stTriage: "Incident triage", stReason: "Reason / note for the next status change (optional)",
  stConfirmResolve: "Mark this incident as resolved for everyone?", stDraft: "Draft update (generated)",
  anTitle: "Trends (last {n} days)", anPerDay: "Reports per day", anByCat: "By category", anTop: "Busiest buildings", anResolve: "Avg time to resolve", anOpen: "Open now", anSolved: "Resolved in period", anTotal: "Reports in period", anExport: "Download incidents (CSV)",
  atTitle: "Needs attention first ({n})", atNone: "Nothing is waiting for staff.", atWait: "waiting {h} h", atScore: "priority {s}",
  "lvl.urgent": "urgent", "lvl.high": "high", "lvl.normal": "normal",
  "why.waiting_staff": "confirmed, no staff action yet", "why.stale": "investigating, no staff update for over 24 h", "why.fix_votes": "students say it may be fixed — verify", "why.high_severity": "high severity", "why.near_confirmation": "close to community confirmation",
} as const;
type Key = keyof typeof en;

const ar: Record<Key, string> = {
  appTagline: "ذكاء خدمات الحرم الجامعي", langName: "English", agoNow: "الآن", agoMin: "منذ {n} دقيقة", agoH: "منذ {n} ساعة", agoD: "منذ {n} يوم",
  navDashboard: "اللوحة", navMap: "الخريطة", navReport: "إبلاغ", navStaff: "الموظفون",
  demoBanner: "الامان الحقيقي يبدا من التصميم والمعماريه", notFound: "الصفحة غير موجودة.", goHome: "العودة إلى اللوحة", loading: "جارٍ التحميل…",
  errTitle: "حدث خطأ ما", errBody: "واجهت الصفحة خطأً غير متوقع. لم يضِع أي شيء أرسلته.", reload: "إعادة التحميل",
  errNetwork: "تعذّر الوصول إلى الخادم. تحقّق من اتصالك وحاول مجدداً.", errTimeout: "استغرق الخادم وقتاً طويلاً في الرد. حاول مرة أخرى.", errRate: "طلبات كثيرة جداً. انتظر قليلاً ثم حاول مجدداً.",
  "status.reported": "تم الإبلاغ", "status.confirmed": "مؤكَّد", "status.investigating": "قيد الفحص", "status.resolved": "تم الحل",
  "health.healthy": "سليم", "health.degraded": "متأثر", "health.disrupted": "معطّل",
  "cat.wifi": "انقطاع الواي فاي", "cat.power": "انقطاع الكهرباء", "cat.elevator": "المصعد خارج الخدمة", "cat.printer": "الطابعة / محطة الطباعة معطلة", "cat.lab_equipment": "عطل في أجهزة المعمل", "cat.hvac": "مشكلة تدفئة / تكييف", "cat.water": "تسرّب مياه / انقطاع المياه", "cat.crowding": "ازدحام أماكن المذاكرة",
  "svc.wifi": "الواي فاي", "svc.elevator": "المصعد", "svc.printer": "الطابعات", "svc.lab": "المعامل", "svc.study": "أماكن المذاكرة", "svc.food": "الطعام", "svc.laundry": "المغسلة",
  "actor.community": "المجتمع", "actor.admin": "الموظفون", "actor.system": "النظام",
  homeHealthy: "مبانٍ سليمة", homeDegraded: "مبانٍ متأثرة", homeDisrupted: "مبانٍ معطّلة", homeActive: "البلاغات النشطة ({n})", homeCampus: "حالة الحرم الجامعي",
  homeNoActive: "لا توجد بلاغات نشطة حالياً.", homeNote: "يتحدّث تلقائياً كل 15 ثانية. الحالة مبنية على بلاغات الطلاب المجهولة وتأكيدات المجتمع — وليس على حساسات حقيقية.",
  noIncidents: "لا توجد بلاغات.", supportersTitle: "مؤيدون مجهولون مختلفون", severityN: "الخطورة {n}",
  mapPicker: "المبنى (بديل للوحة المفاتيح وقارئ الشاشة عن الخريطة)", mapPick: "اختر مبنى…", mapFictional: "حرم جامعي وهمي. ", mapLegend: "سليم / متأثر / معطّل. الرقم = البلاغات النشطة. اضغط على مبنى.",
  mapSelect: "اختر مبنى", mapHint: "اضغط على مبنى في الخريطة لعرض خدماته وبلاغاته والبدائل القريبة.", mapNoActive: "لا توجد بلاغات نشطة هنا.",
  altFor: "بدائل لخدمة {svc}", altLine: "{name} — حوالي {n} دقيقة مشياً ({health})", altNone: "لا يوجد بديل صالح.", reportHere: "أبلِغ عن مشكلة هنا",
  altReason: "خدمة {svc} غير متأثرة؛ حالة المبنى {score}/100", altTitle: "بدائل قريبة · {svc}",
  incLocation: "المكان: {loc} · ", incMeta: "الخطورة {sev} · {n} بلاغ · أول بلاغ {when}", incResolution: "الحل: {r}", incHistory: "سجل الحالة", incBy: "بواسطة {actor} · {when}",
  incReports: "البلاغات المجهولة (بعد حذف البيانات الشخصية)", incGrouping: "تفسير التجميع", incScore: "الدرجة {s}", incConfirm: "تأكيد المجتمع",
  summary: "{label} في {building}{loc}: {reports} بلاغ من {supporters} طالب مجهول مختلف. الحالة الحالية: {status}.", summaryNear: " بالقرب من {loc}",
  generated: "ملخص مُولَّد (قالب ثابت — دون أي نموذج ذكاء اصطناعي)",
  "r.first": "أول بلاغ", "r.supporters": "{n} مؤيدين مجهولين مختلفين (الحد 3)", "r.fixed": "{n} أصوات مختلفة من المجتمع تقول إنه أُصلح", "r.expired": "انتهت صلاحيته: غير مؤكَّد ولا نشاط منذ {n} ساعة", "r.staff": "حدّده الموظفون",
  repTitle: "الإبلاغ عن مشكلة في خدمات الحرم", repResult: "النتيجة", repGrouped: "أُضيف إلى بلاغ موجود كبلاغ مكرر.", repNew: "تم إنشاء بلاغ جديد.", repWhy: "لماذا {how}؟", repHowGrouped: "تم التجميع", repHowNew: "اعتُبر جديداً", repSupporters: "{n} مؤيد",
  repHow: "كيف يعمل الإبلاغ", repH1: "البلاغات مجهولة: لا حساب، ويُخزَّن فقط تجزئة مملَّحة لمعرّف عشوائي في المتصفح.", repH2: "تُجمَّع البلاغات المتشابهة في نفس المبنى والفئة بدرجة شفافة.",
  repH3: "يؤكّد البلاغ {c} مؤيدين مختلفين؛ وتحلّه {r} أصوات «تم الإصلاح».", repH4: "الحد: {n} بلاغات كل {m} دقائق لمنع الإزعاج.",
  fBuilding: "المبنى", fWhat: "ما المشكلة؟", fWhere: "أين بالضبط؟", fWhereHint: "(اختياري، مثل «غرفة 104»)", fDescribe: "صِف المشكلة", fMin: "10 أحرف على الأقل",
  fPrivacy: "{n}/500 · من فضلك لا تكتب أسماء أو بريداً إلكترونياً أو أرقام هواتف — تُحذف تلقائياً لكن الأفضل ألا تكتبها.", fSend: "إرسال بلاغ مجهول", fSending: "جارٍ الإرسال…",
  cSupporters: "المؤيدون: {n} / {m} مطلوبة للتأكيد", cFixed: "أصوات «تم الإصلاح»: {n} / {m}", cSee: "أراها أنا أيضاً", cFixedBtn: "تم الإصلاح الآن", cLock: "متاح بعد تأكيد البلاغ",
  cThanks: "شكراً — تم احتساب تأكيدك.", cThanksFix: "شكراً — تم احتساب صوتك «تم الإصلاح».", cResolved: "تم حل هذا البلاغ. إن عادت المشكلة فأرسل بلاغاً جديداً.",
  stAccess: "دخول الموظفين", stToken: "رمز الدخول", stSignIn: "تسجيل الدخول", stSignOut: "تسجيل الخروج", stSignedIn: "تم الدخول في جلسة المتصفح هذه.", stMaint: "تشغيل الصيانة (انتهاء/حذف)", stBad: "لم يُقبل هذا الرمز. تحقّق منه وسجّل الدخول مجدداً.", stOut: "تم تسجيل الخروج.",
  stMaintDone: "الصيانة: {a} تحويل تلقائي، {p} تم حذفها.", stDemo: "وضع تجريبي: الرمز الافتراضي هو demo-admin-token. اضبط ADMIN_TOKEN قبل أي استخدام حقيقي.",
  stOverview: "نظرة عامة", stIncidents: "البلاغات", stReports: "التقارير", stAvg: "متوسط زمن التأكيد", stMin: "دقيقة", stBuildings: "المباني", stTriage: "فرز البلاغات", stReason: "سبب / ملاحظة لتغيير الحالة التالي (اختياري)",
  stConfirmResolve: "تعليم هذا البلاغ كمحلول للجميع؟", stDraft: "مسودة تحديث (مُولَّدة)",
  anTitle: "الاتجاهات (آخر {n} يوماً)", anPerDay: "البلاغات يومياً", anByCat: "حسب الفئة", anTop: "أكثر المباني بلاغات", anResolve: "متوسط زمن الحل", anOpen: "مفتوحة الآن", anSolved: "تم حلها في الفترة", anTotal: "بلاغات الفترة", anExport: "تنزيل البلاغات (CSV)",
  atTitle: "يحتاج انتباهاً أولاً ({n})", atNone: "لا شيء ينتظر الموظفين.", atWait: "ينتظر {h} ساعة", atScore: "الأولوية {s}",
  "lvl.urgent": "عاجل", "lvl.high": "مرتفع", "lvl.normal": "عادي",
  "why.waiting_staff": "مؤكَّد ولم يتدخل الموظفون بعد", "why.stale": "قيد الفحص دون تحديث من الموظفين لأكثر من 24 ساعة", "why.fix_votes": "الطلاب يقولون إنه قد يكون أُصلح — تحقّق", "why.high_severity": "خطورة عالية", "why.near_confirmation": "قريب من تأكيد المجتمع",
};

export type TFn = (k: Key, v?: Record<string, string | number>) => string;
const DICT: Record<Lang, Record<Key, string>> = { en, ar };

function make(lang: Lang): TFn {
  return (k, v) => (DICT[lang][k] ?? en[k]).replace(/\{(\w+)\}/g, (_, n: string) => String(v?.[n] ?? `{${n}}`));
}

interface Ctx { lang: Lang; setLang: (l: Lang) => void; t: TFn; dir: "ltr" | "rtl" }
const I18n = createContext<Ctx>({ lang: "en", setLang: () => {}, t: make("en"), dir: "ltr" });

function initial(): Lang {
  const saved = store.get("localStorage", "unisignal_lang");
  if (saved === "ar" || saved === "en") return saved;
  return (navigator.language || "en").toLowerCase().startsWith("ar") ? "ar" : "en";
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(initial);
  const setLang = useCallback((l: Lang) => { store.set("localStorage", "unisignal_lang", l); setLangState(l); }, []);
  const dir = lang === "ar" ? "rtl" : "ltr";
  useEffect(() => { document.documentElement.lang = lang; document.documentElement.dir = dir; }, [lang, dir]);
  const value = useMemo(() => ({ lang, setLang, t: make(lang), dir } as Ctx), [lang, setLang, dir]);
  return <I18n.Provider value={value}>{children}</I18n.Provider>;
}
export const useI18n = () => useContext(I18n);

/** Server text that is generated from fixed templates is translated here; staff-written text is shown as written. */
export function sysReason(t: TFn, text: string): string {
  let m: RegExpExecArray | null;
  if (text === "first report") return t("r.first");
  if (text === "set by staff") return t("r.staff");
  if ((m = /^(\d+) distinct anonymous supporters/.exec(text))) return t("r.supporters", { n: m[1] });
  if ((m = /^(\d+) distinct community votes say it is fixed/.exec(text))) return t("r.fixed", { n: m[1] });
  if ((m = /^expired: unconfirmed and no activity for (\d+) h/.exec(text))) return t("r.expired", { n: m[1] });
  return text;
}
export const catLabel = (t: TFn, key: string, fallback: string) => { const k = `cat.${key}` as Key; return k in en ? t(k) : fallback; };
export const svcLabel = (t: TFn, key: string) => { const k = `svc.${key}` as Key; return k in en ? t(k) : key; };
export const statusLabel = (t: TFn, s: string) => { const k = `status.${s}` as Key; return k in en ? t(k) : s; };
export const healthLabel = (t: TFn, s: string) => { const k = `health.${s}` as Key; return k in en ? t(k) : s; };
export const whyLabel = (t: TFn, s: string) => { const k = `why.${s}` as Key; return k in en ? t(k) : s; };
export const levelLabel = (t: TFn, s: string) => { const k = `lvl.${s}` as Key; return k in en ? t(k) : s; };
export const actorLabel = (t: TFn, s: string) => { const k = `actor.${s}` as Key; return k in en ? t(k) : s; };
/** Translates a server error message by status; falls back to the server text (English) for specific 4xx explanations. */
export function errText(t: TFn, e: { status?: number; code?: string; message: string }): string {
  if (e.code === "timeout") return t("errTimeout");
  if (e.code === "network") return t("errNetwork");
  if (e.status === 429) return t("errRate");
  return e.message;
}
