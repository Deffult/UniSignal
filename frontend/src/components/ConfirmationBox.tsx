import { useState } from "react";
import { CheckCircle2, ThumbsUp } from "lucide-react";
import { api } from "../api/client";
import { errText, useI18n } from "../i18n";
import type { Incident } from "../types";
import { ErrorBox } from "./ui";

export default function ConfirmationBox({ incident, onChange }: { incident: Incident; onChange: () => void }) {
  const { t } = useI18n();
  const [err, setErr] = useState(""); const [msg, setMsg] = useState(""); const [busy, setBusy] = useState(false);
  const act = async (kind: "confirm" | "resolved") => {
    setBusy(true); setErr(""); setMsg("");
    try { await api.confirm(incident.id, kind); setMsg(kind === "confirm" ? t("cThanks") : t("cThanksFix")); onChange(); }
    catch (x) { setErr(errText(t, x as Error & { status?: number; code?: string })); }
    setBusy(false);
  };
  if (incident.status === "resolved") return <p className="text-sm text-slate-600">{t("cResolved")}</p>;
  const canFix = incident.status !== "reported";
  const bar = (v: number, max: number) => <div className="h-2 w-40 rounded bg-slate-200"><div className="h-2 rounded bg-indigo-500" style={{ width: `${Math.min(100, (v / max) * 100)}%` }} /></div>;
  return (
    <div className="space-y-3">
      <div className="text-sm"><div>{t("cSupporters", { n: incident.confirm_count, m: incident.confirm_threshold })}</div>{bar(incident.confirm_count, incident.confirm_threshold)}</div>
      {canFix && <div className="text-sm"><div>{t("cFixed", { n: incident.resolve_votes, m: incident.resolve_threshold })}</div>{bar(incident.resolve_votes, incident.resolve_threshold)}</div>}
      <div className="flex flex-wrap gap-2">
        <button disabled={busy} onClick={() => act("confirm")} className="flex items-center gap-2 rounded bg-amber-500 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50"><ThumbsUp size={16} />{t("cSee")}</button>
        <button disabled={busy || !canFix} onClick={() => act("resolved")} title={canFix ? "" : t("cLock")} className="flex items-center gap-2 rounded bg-green-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-40"><CheckCircle2 size={16} />{t("cFixedBtn")}</button>
      </div>
      {msg && <p className="text-sm text-green-700">{msg}</p>}<ErrorBox msg={err} />
    </div>
  );
}
