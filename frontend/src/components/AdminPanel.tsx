import { useState } from "react";
import { api } from "../api/client";
import { catLabel, errText, statusLabel, useI18n } from "../i18n";
import type { Incident, Status } from "../types";
import { ErrorBox, Generated, StatusBadge } from "./ui";

const NEXT: Record<Status, Status[]> = { reported: ["confirmed", "investigating", "resolved"], confirmed: ["investigating", "resolved"], investigating: ["confirmed", "resolved"], resolved: ["investigating"] };

export default function AdminPanel({ incidents, onChange }: { incidents: Incident[]; onChange: () => void }) {
  const { t } = useI18n();
  const [err, setErr] = useState(""); const [reason, setReason] = useState("");
  const [draft, setDraft] = useState<{ id: number; text: string; label: string } | null>(null);
  const fail = (x: unknown) => setErr(errText(t, x as Error & { status?: number; code?: string }));
  const move = async (i: Incident, to: Status) => { if (to === "resolved" && !window.confirm(t("stConfirmResolve"))) return; setErr(""); try { await api.setStatus(i.id, to, reason); setReason(""); onChange(); } catch (x) { fail(x); } };
  const mkDraft = async (i: Incident) => { setErr(""); try { setDraft({ id: i.id, ...(await api.draft(i.id)) }); } catch (x) { fail(x); } };
  return (
    <div className="space-y-3">
      <label className="block text-sm">{t("stReason")}<input className="mt-1 w-full rounded border border-slate-300 p-2 text-sm" maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
      <ErrorBox msg={err} />
      <ul className="divide-y divide-slate-100">
        {incidents.map((i) => (
          <li key={i.id} className="space-y-1 py-2">
            <div className="flex flex-wrap items-center justify-between gap-2"><a href={`#/incident/${i.id}`} className="font-medium hover:underline">{catLabel(t, i.category, i.label)} · {i.building_name}</a><StatusBadge s={i.status} /></div>
            <div className="flex flex-wrap gap-2">
              {NEXT[i.status].map((to) => <button key={to} onClick={() => move(i, to)} className="rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-100">→ {statusLabel(t, to)}</button>)}
              <button onClick={() => mkDraft(i)} className="rounded border border-dashed border-slate-400 px-2 py-1 text-xs hover:bg-slate-100">{t("stDraft")}</button>
            </div>
            {draft?.id === i.id && <Generated g={draft} />}
          </li>
        ))}
      </ul>
    </div>
  );
}
