import { Activity, AlertTriangle, CheckCircle2 } from "lucide-react";
import { api } from "../api/client";
import IncidentFeed from "../components/IncidentFeed";
import { Card, ErrorBox, HealthBar, usePoll } from "../components/ui";
import { useI18n } from "../i18n";

export default function HomeDashboard() {
  const { t } = useI18n();
  const campus = usePoll(api.campus, []);
  const inc = usePoll(() => api.incidents("?active=true"), []);
  const b = campus.data?.buildings ?? [];
  const n = (l: string) => b.filter((x) => x.health.label === l).length;
  const stat = (icon: JSX.Element, v: number, label: string) => <Card><div className="flex items-center gap-3">{icon}<div><div className="text-2xl font-bold">{v}</div><div className="text-xs text-slate-500">{label}</div></div></div></Card>;
  return (
    <div className="space-y-4">
      <ErrorBox msg={campus.err || inc.err} />
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {stat(<CheckCircle2 className="text-green-600" />, n("healthy"), t("homeHealthy"))}
        {stat(<Activity className="text-amber-500" />, n("degraded"), t("homeDegraded"))}
        {stat(<AlertTriangle className="text-red-600" />, n("disrupted"), t("homeDisrupted"))}
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <Card title={t("homeActive", { n: inc.data?.length ?? 0 })} className="lg:col-span-2"><IncidentFeed incidents={inc.data ?? []} empty={t("homeNoActive")} /></Card>
        <Card title={t("homeCampus")}><ul className="space-y-2">{b.map((x) => <li key={x.id} className="flex items-center justify-between text-sm"><span>{x.name}</span><HealthBar h={x.health} /></li>)}</ul></Card>
      </div>
      <p className="text-xs text-slate-500">{t("homeNote")}</p>
    </div>
  );
}
