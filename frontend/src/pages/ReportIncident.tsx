import { useState } from "react";
import { api } from "../api/client";
import ReportForm from "../components/ReportForm";
import { Card, ErrorBox, Loading, StatusBadge, usePoll } from "../components/ui";
import { useI18n } from "../i18n";
import type { ReportResult } from "../types";

export default function ReportIncident({ initialBuilding }: { initialBuilding?: number }) {
  const { t } = useI18n();
  const campus = usePoll(api.campus, [], 60000);
  const meta = usePoll(api.meta, [], 600000);
  const [res, setRes] = useState<ReportResult | null>(null);
  if (!campus.data || !meta.data) return campus.err || meta.err ? <ErrorBox msg={campus.err || meta.err} /> : <Loading />;
  const rc = meta.data.rate_limits.report_client;
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card title={t("repTitle")}><ReportForm buildings={campus.data.buildings} meta={meta.data} initialBuilding={initialBuilding} onDone={setRes} /></Card>
      <div className="space-y-4">
        {res && (
          <Card title={t("repResult")}>
            <p className="font-medium">{res.grouped ? t("repGrouped") : t("repNew")}</p>
            <p className="mt-1 text-sm"><a className="text-indigo-700 underline" href={`#/incident/${res.incident.id}`}>{res.incident.title}</a> <StatusBadge s={res.incident.status} /> · {t("repSupporters", { n: res.incident.confirm_count })}</p>
            <details className="mt-2 text-sm"><summary className="cursor-pointer text-slate-600">{t("repWhy", { how: res.grouped ? t("repHowGrouped") : t("repHowNew") })}</summary>
              <p dir="ltr" className="mt-1 text-slate-700">{res.grouping.best?.explanation ?? res.grouping.reason}</p></details>
          </Card>)}
        <Card title={t("repHow")}>
          <ul className="list-disc space-y-1 ps-5 text-sm text-slate-700">
            <li>{t("repH1")}</li>
            <li>{t("repH2")}</li>
            <li>{t("repH3", { c: meta.data.confirm_threshold, r: meta.data.resolve_threshold })}</li>
            <li>{t("repH4", { n: rc.max, m: rc.window_s / 60 })}</li>
          </ul>
        </Card>
      </div>
    </div>
  );
}
