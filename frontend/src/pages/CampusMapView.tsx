import { useEffect, useState } from "react";
import { api } from "../api/client";
import CampusMap from "../components/CampusMap";
import IncidentFeed from "../components/IncidentFeed";
import { Card, ErrorBox, HealthBar, Loading, usePoll } from "../components/ui";
import { healthLabel, svcLabel, useI18n } from "../i18n";
import type { Alternative } from "../types";

export default function CampusMapView() {
  const { t } = useI18n();
  const campus = usePoll(api.campus, []);
  const inc = usePoll(() => api.incidents("?active=true"), []);
  const [sel, setSel] = useState<number | undefined>();
  const [alts, setAlts] = useState<Record<string, Alternative[]>>({});
  const b = campus.data?.buildings.find((x) => x.id === sel);
  useEffect(() => {
    setAlts({});
    if (!b) return;
    Promise.all(b.affected.map((s) => api.alternatives(b.id, s).then((r) => [s, r.alternatives] as const))).then((e) => setAlts(Object.fromEntries(e))).catch(() => {});
  }, [sel, campus.data]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!campus.data) return campus.err ? <ErrorBox msg={campus.err} /> : <Loading />;
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <div className="space-y-2 lg:col-span-2">
        <CampusMap buildings={campus.data.buildings} width={campus.data.bounds.width} height={campus.data.bounds.height} selected={sel} onSelect={setSel} />
        <label className="block text-sm">{t("mapPicker")}
          <select className="ms-2 rounded border border-slate-300 p-1 text-sm" value={sel ?? ""} onChange={(e) => setSel(e.target.value ? Number(e.target.value) : undefined)}>
            <option value="">{t("mapPick")}</option>{campus.data.buildings.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
          </select></label>
        <p className="text-xs text-slate-500">{campus.data.campus.fictional ? t("mapFictional") : ""}<span className="text-green-700">■</span> <span className="text-amber-600">■</span> <span className="text-red-600">■</span> {t("mapLegend")}</p>
      </div>
      <Card title={b ? b.name : t("mapSelect")}>
        {!b ? <p className="text-sm text-slate-500">{t("mapHint")}</p> : (
          <div className="space-y-3 text-sm">
            <HealthBar h={b.health} />
            <div className="flex flex-wrap gap-1">{b.services.map((s) => <span key={s} className={`rounded px-2 py-0.5 text-xs ${b.affected.includes(s) ? "bg-red-100 text-red-800" : "bg-green-100 text-green-800"}`}>{svcLabel(t, s)}{b.affected.includes(s) ? " ✕" : " ✓"}</span>)}</div>
            <IncidentFeed incidents={(inc.data ?? []).filter((i) => i.building_id === b.id)} empty={t("mapNoActive")} />
            {b.affected.map((s) => (
              <div key={s}><h3 className="font-semibold">{t("altFor", { svc: svcLabel(t, s) })}</h3>
                {(alts[s] ?? []).length ? <ul className="list-disc ps-5">{(alts[s] ?? []).slice(0, 3).map((a) => <li key={a.building_id}>{t("altLine", { name: a.name, n: a.walk_min, health: healthLabel(t, a.health_label) })}</li>)}</ul> : <p className="text-slate-500">{t("altNone")}</p>}
              </div>))}
            <a href={`#/report?b=${b.id}`} className="inline-block rounded bg-indigo-600 px-3 py-2 text-xs font-semibold text-white">{t("reportHere")}</a>
          </div>)}
      </Card>
    </div>
  );
}
