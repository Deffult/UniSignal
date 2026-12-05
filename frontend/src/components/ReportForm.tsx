import { useState } from "react";
import { Send } from "lucide-react";
import { api } from "../api/client";
import { catLabel, errText, useI18n } from "../i18n";
import type { Building, Meta, ReportResult } from "../types";
import { ErrorBox } from "./ui";

export default function ReportForm({ buildings, meta, initialBuilding, onDone }: { buildings: Building[]; meta: Meta; initialBuilding?: number; onDone: (r: ReportResult) => void }) {
  const { t } = useI18n();
  const [building, setBuilding] = useState(initialBuilding ?? buildings[0]?.id ?? 1);
  const [category, setCategory] = useState(meta.categories[0].key);
  const [description, setDescription] = useState("");
  const [loc, setLoc] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setErr("");
    try { onDone(await api.report({ building_id: building, category, description, location_detail: loc.trim() || null })); setDescription(""); setLoc(""); }
    catch (x) { setErr(errText(t, x as Error & { status?: number; code?: string })); }
    setBusy(false);
  };
  const cls = "mt-1 w-full rounded border border-slate-300 p-2 text-sm";
  return (
    <form onSubmit={submit} className="space-y-3">
      <label className="block text-sm font-medium">{t("fBuilding")}<select className={cls} value={building} onChange={(e) => setBuilding(Number(e.target.value))}>{buildings.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}</select></label>
      <label className="block text-sm font-medium">{t("fWhat")}<select className={cls} value={category} onChange={(e) => setCategory(e.target.value)}>{meta.categories.map((c) => <option key={c.key} value={c.key}>{catLabel(t, c.key, c.label)}</option>)}</select></label>
      <label className="block text-sm font-medium">{t("fWhere")} <span className="font-normal text-slate-500">{t("fWhereHint")}</span><input className={cls} maxLength={80} value={loc} onChange={(e) => setLoc(e.target.value)} /></label>
      <label className="block text-sm font-medium">{t("fDescribe")}<textarea className={cls} rows={4} minLength={10} maxLength={500} required value={description} onChange={(e) => setDescription(e.target.value)} placeholder={t("fMin")} />
        <span className="text-xs text-slate-500">{t("fPrivacy", { n: description.length })}</span></label>
      <ErrorBox msg={err} />
      <button disabled={busy || description.trim().length < 10} className="flex items-center gap-2 rounded bg-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"><Send size={16} />{busy ? t("fSending") : t("fSend")}</button>
    </form>
  );
}
