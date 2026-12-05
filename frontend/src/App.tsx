import { useEffect, useState } from "react";
import { Map, Megaphone, Radio, ShieldCheck } from "lucide-react";
import { api } from "./api/client";
import { Card } from "./components/ui";
import { useI18n } from "./i18n";
import AdminDashboard from "./pages/AdminDashboard";
import CampusMapView from "./pages/CampusMapView";
import HomeDashboard from "./pages/HomeDashboard";
import IncidentDetails from "./pages/IncidentDetails";
import ReportIncident from "./pages/ReportIncident";

function useHash() {
  const [h, setH] = useState(location.hash.slice(1) || "/");
  useEffect(() => { const f = () => setH(location.hash.slice(1) || "/"); addEventListener("hashchange", f); return () => removeEventListener("hashchange", f); }, []);
  return h;
}
export default function App() {
  const { t, lang, setLang } = useI18n();
  const hash = useHash();
  const [fictional, setFictional] = useState(false);
  useEffect(() => { api.meta().then((m) => setFictional(m.fictional)).catch(() => {}); }, []);
  const [path, query] = hash.split("?");
  const id = /^\/incident\/(\d+)$/.exec(path)?.[1];
  useEffect(() => { window.scrollTo(0, 0); }, [path]);
  const known = ["/", "/map", "/report", "/admin"].includes(path) || !!id;
  const nav = [["/", t("navDashboard"), Radio], ["/map", t("navMap"), Map], ["/report", t("navReport"), Megaphone], ["/admin", t("navStaff"), ShieldCheck]] as const;
  return (
    <div className="min-h-screen">
      {fictional && <div className="bg-amber-300 px-3 py-1 text-center text-xs font-bold text-amber-950" role="status">{t("demoBanner")}</div>}
      <header className="border-b bg-white"><div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-3">
        <a href="#/" className="text-lg font-extrabold text-indigo-700">UniSignal <span className="text-xs font-medium text-slate-500">{t("appTagline")}</span></a>
        <nav className="flex flex-wrap items-center gap-1">{nav.map(([p, l, I]) => <a key={p} href={`#${p}`} className={`flex items-center gap-1 rounded px-3 py-1.5 text-sm ${path === p ? "bg-indigo-600 text-white" : "text-slate-700 hover:bg-slate-100"}`}><I size={15} />{l}</a>)}
          <button onClick={() => setLang(lang === "ar" ? "en" : "ar")} className="ms-2 rounded border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-100" lang={lang === "ar" ? "en" : "ar"}>{t("langName")}</button></nav>
      </div></header>
      <main className="mx-auto max-w-6xl px-4 py-4">
        {path === "/" && <HomeDashboard />}
        {path === "/map" && <CampusMapView />}
        {path === "/report" && <ReportIncident initialBuilding={Number(new URLSearchParams(query).get("b")) || undefined} />}
        {id && <IncidentDetails key={id} id={Number(id)} />}
        {path === "/admin" && <AdminDashboard />}
        {!known && <Card><p className="text-sm">{t("notFound")} <a className="text-indigo-700 underline" href="#/">{t("goHome")}</a></p></Card>}
      </main>
    </div>
  );
}
