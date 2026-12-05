import { Users } from "lucide-react";
import type { Incident } from "../types";
import { catLabel, useI18n } from "../i18n";
import { StatusBadge, ago } from "./ui";

export default function IncidentFeed({ incidents, empty }: { incidents: Incident[]; empty?: string }) {
  const { t } = useI18n();
  if (!incidents.length) return <p className="text-sm text-slate-500">{empty ?? t("noIncidents")}</p>;
  return (
    <ul className="divide-y divide-slate-100">
      {incidents.map((i) => (
        <li key={i.id}>
          <a href={`#/incident/${i.id}`} className="flex flex-col gap-1 py-2 hover:bg-slate-50 sm:flex-row sm:items-center sm:justify-between">
            <span><span className="font-medium">{catLabel(t, i.category, i.label)}</span> <span className="text-slate-500">· {i.building_name}{i.location_detail ? ` (${i.location_detail})` : ""}</span></span>
            <span className="flex items-center gap-3 text-xs text-slate-600">
              <StatusBadge s={i.status} />
              <span className="flex items-center gap-1" title={t("supportersTitle")}><Users size={14} />{i.confirm_count}</span>
              <span>{t("severityN", { n: i.severity })}</span><span>{ago(i.last_activity_at, t)}</span>
            </span>
          </a>
        </li>
      ))}
    </ul>
  );
}
