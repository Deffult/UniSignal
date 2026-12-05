import { useState } from "react";
import { ApiError, adminToken, api } from "../api/client";
import AdminPanel from "../components/AdminPanel";
import { Card, ErrorBox, HealthBar, usePoll } from "../components/ui";
import { catLabel, errText, levelLabel, statusLabel, useI18n, whyLabel } from "../i18n";
import type { Analytics, Attention, Incident, Stats } from "../types";

const LEVEL_STYLE: Record<string, string> = { urgent: "bg-red-100 text-red-800", high: "bg-amber-100 text-amber-800", normal: "bg-slate-100 text-slate-700" };

function AttentionQueue({ q }: { q: Attention }) {
  const { t } = useI18n();
  return (
    <Card title={t("atTitle", { n: q.total })} className="lg:col-span-3">
      {q.items.length === 0 ? <p className="text-sm text-slate-600">{t("atNone")}</p> : (
        <ul className="divide-y text-sm">{q.items.map((i) => (
          <li key={i.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2">
            <span className={`rounded px-2 py-0.5 text-xs font-semibold ${LEVEL_STYLE[i.level]}`}>{levelLabel(t, i.level)}</span>
            <a className="font-medium text-indigo-700 underline" href={`#/incident/${i.id}`}>{catLabel(t, i.category, i.label)} — {i.building_name}</a>
            <span className="text-xs text-slate-500">{statusLabel(t, i.status)} · {t("atWait", { h: i.waiting_hours })} · {t("atScore", { s: i.score })}</span>
            <span className="w-full text-xs text-slate-600">{i.reasons.map((r) => whyLabel(t, r)).join(" · ")}</span>
          </li>))}
        </ul>)}
    </Card>
  );
}

function Trends({ a }: { a: Analytics }) {
  const { t } = useI18n();
  const max = Math.max(1, ...a.days.map((d) => d.count));
  const maxCat = Math.max(1, ...a.by_category.map((c) => c.count));
  return (
    <Card title={t("anTitle", { n: a.period_days })} className="lg:col-span-3">
      <div className="grid gap-4 md:grid-cols-3">
        <div>
          <h3 className="mb-1 text-xs font-semibold text-slate-500">{t("anPerDay")}</h3>
          <div dir="ltr" className="flex h-24 items-end gap-1">{a.days.map((d) => <div key={d.date} title={`${d.date}: ${d.count}`} className="flex-1 rounded-t bg-indigo-500" style={{ height: `${(d.count / max) * 100}%`, minHeight: d.count ? 3 : 0 }} />)}</div>
          <p className="mt-2 text-sm">{t("anTotal")}: <b>{a.total_reports}</b> · {t("anOpen")}: <b>{a.open_now}</b> · {t("anSolved")}: <b>{a.resolved_in_period}</b> · {t("anResolve")}: <b>{a.avg_minutes_to_resolve ?? "n/a"}</b> {a.avg_minutes_to_resolve !== null ? t("stMin") : ""}</p>
        </div>
        <div>
          <h3 className="mb-1 text-xs font-semibold text-slate-500">{t("anByCat")}</h3>
          <ul className="space-y-1 text-sm">{a.by_category.map((c) => <li key={c.category}><div className="flex justify-between"><span>{catLabel(t, c.category, c.category)}</span><b>{c.count}</b></div><div className="h-1.5 rounded bg-slate-200"><div className="h-1.5 rounded bg-amber-500" style={{ width: `${(c.count / maxCat) * 100}%` }} /></div></li>)}</ul>
        </div>
        <div>
          <h3 className="mb-1 text-xs font-semibold text-slate-500">{t("anTop")}</h3>
          <ol className="list-decimal space-y-1 ps-5 text-sm">{a.top_buildings.map((b) => <li key={b.building_id}>{b.name} — <b>{b.count}</b></li>)}</ol>
        </div>
      </div>
    </Card>
  );
}

export default function AdminDashboard() {
  const { t } = useI18n();
  // `token` is the token that was SUBMITTED. Applying it on every keystroke sent each partial token to the server as a
  // failed login, which locked the staff member out after 10 characters.
  const [token, setToken] = useState(adminToken.get());
  const [draft, setDraft] = useState("");
  const [msg, setMsg] = useState("");
  const meta = usePoll(api.meta, [], 600000);
  const signOut = (why = "") => { adminToken.clear(); setToken(""); setMsg(why); };
  const authed = async <T,>(f: () => Promise<T>): Promise<T | null> => {
    try { return await f(); }
    catch (e) {
      if (e instanceof ApiError && (e.status === 401 || e.status === 403)) { signOut(t("stBad")); return null; }  // do not keep retrying a bad token
      throw e;
    }
  };
  const stats = usePoll<Stats | null>(() => (token ? authed(() => api.stats()) : Promise.resolve(null)), [token], 10000);
  const trends = usePoll<Analytics | null>(() => (token ? authed(() => api.analytics(14)) : Promise.resolve(null)), [token], 60000);
  const attention = usePoll<Attention | null>(() => (token ? authed(() => api.attention(10)) : Promise.resolve(null)), [token], 15000);
  const inc = usePoll<Incident[]>(() => (token ? api.incidents() : Promise.resolve([])), [token], 10000);
  const signIn = (e: React.FormEvent) => { e.preventDefault(); const v = draft.trim(); if (!v) return; adminToken.set(v); setToken(v); setDraft(""); setMsg(""); };
  const run = async () => { try { const r = await api.maintenance(); setMsg(t("stMaintDone", { a: r.auto_transitions, p: r.purged_incidents })); stats.reload(); inc.reload(); } catch (e) { setMsg(errText(t, e as Error & { status?: number; code?: string })); } };
  const download = async () => {
    try {
      const blob = await api.exportCsv();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = "unisignal-incidents.csv"; document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) { setMsg(errText(t, e as Error & { status?: number; code?: string })); }
  };
  return (
    <div className="space-y-4">
      <Card title={t("stAccess")}>
        {!token ? (
          <form onSubmit={signIn} className="flex flex-wrap items-end gap-2">
            <label className="text-sm">{t("stToken")}<input type="password" autoComplete="off" dir="ltr" className="ms-2 rounded border border-slate-300 p-2 text-sm" value={draft} onChange={(e) => setDraft(e.target.value)} /></label>
            <button disabled={!draft.trim()} className="rounded bg-indigo-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50">{t("stSignIn")}</button>
          </form>
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm text-slate-600">{t("stSignedIn")}</span>
            <button onClick={run} className="rounded border border-slate-300 px-3 py-2 text-sm hover:bg-slate-100">{t("stMaint")}</button>
            <button onClick={download} className="rounded border border-slate-300 px-3 py-2 text-sm hover:bg-slate-100">{t("anExport")}</button>
            <button onClick={() => signOut(t("stOut"))} className="rounded border border-slate-300 px-3 py-2 text-sm hover:bg-slate-100">{t("stSignOut")}</button>
          </div>
        )}
        {meta.data?.admin_token_is_default && <p className="mt-2 text-xs text-amber-700">{t("stDemo")}</p>}
        {msg && <p role="status" className="mt-2 text-sm">{msg}</p>}
      </Card>
      {stats.err && <ErrorBox msg={stats.err} />}
      {stats.data && (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card title={t("stOverview")}><dl className="space-y-1 text-sm"><div>{t("stIncidents")}: <b>{stats.data.total_incidents}</b> · {t("stReports")}: <b>{stats.data.total_reports}</b></div>
            {Object.entries(stats.data.by_status).map(([k, v]) => <div key={k}>{statusLabel(t, k)}: <b>{v}</b></div>)}
            <div>{t("stAvg")}: <b>{stats.data.avg_minutes_to_confirm ?? "n/a"}</b> {t("stMin")}</div></dl></Card>
          <Card title={t("stBuildings")} className="lg:col-span-2"><ul className="space-y-1 text-sm">{stats.data.buildings.map((b) => <li key={b.id} className="flex items-center justify-between"><span>{b.name}</span><HealthBar h={b.health} /></li>)}</ul></Card>
          {attention.data && <AttentionQueue q={attention.data} />}
          {trends.data && <Trends a={trends.data} />}
          <Card title={t("stTriage")} className="lg:col-span-3"><AdminPanel incidents={inc.data ?? []} onChange={() => { inc.reload(); stats.reload(); trends.reload(); attention.reload(); }} /></Card>
        </div>)}
    </div>
  );
}
