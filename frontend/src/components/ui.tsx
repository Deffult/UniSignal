import { useEffect, useRef, useState, type ReactNode } from "react";
import type { Health, Status } from "../types";
import { errText, healthLabel, statusLabel, useI18n, type TFn } from "../i18n";

export const ago = (iso: string, t: TFn) => {
  const s = (Date.now() - new Date(/Z|[+-]\d\d:\d\d$/.test(iso) ? iso : iso + "Z").getTime()) / 1000;
  if (s < 90) return t("agoNow");
  if (s < 5400) return t("agoMin", { n: Math.round(s / 60) });
  if (s < 129600) return t("agoH", { n: Math.round(s / 3600) });
  return t("agoD", { n: Math.round(s / 86400) });
};
const SC: Record<Status, string> = { reported: "bg-slate-200 text-slate-800", confirmed: "bg-amber-200 text-amber-900", investigating: "bg-indigo-200 text-indigo-900", resolved: "bg-green-200 text-green-900" };
export const StatusBadge = ({ s }: { s: Status }) => { const { t } = useI18n(); return <span className={`rounded px-2 py-0.5 text-xs font-semibold ${SC[s]}`}>{statusLabel(t, s)}</span>; };
export const HC: Record<Health["label"], string> = { healthy: "#16a34a", degraded: "#f59e0b", disrupted: "#dc2626" };
export const HealthBar = ({ h }: { h: Health }) => {
  const { t } = useI18n();
  const label = healthLabel(t, h.label);
  return (
    <div className="flex items-center gap-2" title={`${label} (${h.score}/100)`}>
      <div className="h-2 w-24 rounded bg-slate-200"><div className="h-2 rounded" style={{ width: `${h.score}%`, background: HC[h.label] }} /></div>
      <span className="text-xs text-slate-600">{h.score} · {label}</span>
    </div>
  );
};
export const Card = ({ title, children, className = "" }: { title?: string; children: ReactNode; className?: string }) => (
  <section className={`rounded-lg border border-slate-200 bg-white p-4 shadow-sm ${className}`}>{title && <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide text-slate-500">{title}</h2>}{children}</section>
);
export const ErrorBox = ({ msg }: { msg: string }) => msg ? <p role="alert" className="rounded border border-red-300 bg-red-50 p-2 text-sm text-red-800">{msg}</p> : null;
export const Generated = ({ g }: { g: { text: string; label: string } }) => (
  <div className="rounded border border-dashed border-slate-300 bg-slate-50 p-2 text-sm"><p>{g.text}</p><p className="mt-1 text-xs italic text-slate-500">🤖 {g.label}</p></div>
);
export const Loading = ({ msg }: { msg?: string }) => { const { t } = useI18n(); return <p role="status" className="text-sm text-slate-500">{msg ?? t("loading")}</p>; };
/** Polls `fn` every `ms`. Pauses while the tab is hidden (saves the server and phone batteries) and refreshes when it returns. */
export function usePoll<T>(fn: () => Promise<T>, deps: unknown[] = [], ms = 15000) {
  const { t } = useI18n();
  const [data, setData] = useState<T | null>(null);
  const [err, setErr] = useState("");
  const [tick, setTick] = useState(0);
  const fnRef = useRef(fn);
  const tRef = useRef(t);
  fnRef.current = fn;  // always call the latest closure, never a stale one
  tRef.current = t;
  useEffect(() => {
    let alive = true;
    const run = () => {
      if (document.hidden) return;
      fnRef.current().then((d) => { if (alive) { setData(d); setErr(""); } }).catch((e: Error & { status?: number; code?: string }) => { if (alive) setErr(errText(tRef.current, e)); });
    };
    run();
    const id = setInterval(run, ms);
    const onVisible = () => { if (!document.hidden) run(); };
    document.addEventListener("visibilitychange", onVisible);
    return () => { alive = false; clearInterval(id); document.removeEventListener("visibilitychange", onVisible); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick, ms]);
  return { data, err, reload: () => setTick((x) => x + 1) };
}
