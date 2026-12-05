import { api } from "../api/client";
import ConfirmationBox from "../components/ConfirmationBox";
import { Card, ErrorBox, Generated, Loading, StatusBadge, ago, usePoll } from "../components/ui";
import { actorLabel, catLabel, healthLabel, statusLabel, svcLabel, sysReason, useI18n } from "../i18n";

export default function IncidentDetails({ id }: { id: number }) {
  const { t, lang } = useI18n();
  const { data: d, err, reload } = usePoll(() => api.incident(id), [id], 10000);
  if (!d) return err ? <ErrorBox msg={err} /> : <Loading />;
  const label = catLabel(t, d.category, d.label);
  const summary = lang === "ar"
    ? { text: t("summary", { label, building: d.building_name, loc: d.location_detail ? t("summaryNear", { loc: d.location_detail }) : "", reports: d.report_count, supporters: d.confirm_count, status: statusLabel(t, d.status) }), label: t("generated") }
    : d.summary;
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <div className="space-y-4 lg:col-span-2">
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-2"><h1 className="text-xl font-bold">{lang === "ar" ? `${label} — ${d.building_name}` : d.title}</h1><StatusBadge s={d.status} /></div>
          <p className="mt-1 text-sm text-slate-600">{d.location_detail ? t("incLocation", { loc: d.location_detail }) : ""}{t("incMeta", { sev: d.severity, n: d.report_count, when: ago(d.created_at, t) })}</p>
          <div className="mt-3"><Generated g={summary} /></div>
          {d.resolution_reason && <p className="mt-2 text-sm text-green-800">{t("incResolution", { r: sysReason(t, d.resolution_reason) })}</p>}
        </Card>
        <Card title={t("incHistory")}><ol className="space-y-1 text-sm">{d.history.map((h, i) => <li key={i}><StatusBadge s={h.to_status} /> <span className="text-slate-600">{t("incBy", { actor: actorLabel(t, h.actor), when: ago(h.created_at, t) })}{h.reason ? ` — ${sysReason(t, h.reason)}` : ""}</span></li>)}</ol></Card>
        <Card title={t("incReports")}>
          <ul className="space-y-3 text-sm">{d.reports.map((r) => (
            <li key={r.id}><p>{r.description}</p><p className="text-xs text-slate-500">{ago(r.created_at, t)}{r.location_detail ? ` · ${r.location_detail}` : ""}</p>
              <details className="text-xs text-slate-600"><summary className="cursor-pointer">{t("incGrouping")}{r.grouping_score !== null ? ` (${t("incScore", { s: r.grouping_score })})` : ""}</summary><span dir="ltr" className="block">{r.grouping_explanation}</span></details></li>))}</ul>
        </Card>
      </div>
      <div className="space-y-4">
        <Card title={t("incConfirm")}><ConfirmationBox incident={d} onChange={reload} /></Card>
        {Object.entries(d.alternatives).map(([svc, list]) => (
          <Card key={svc} title={t("altTitle", { svc: svcLabel(t, svc) })}>{list.length ? <ul className="space-y-1 text-sm">{list.slice(0, 4).map((a) => <li key={a.building_id}><b>{a.name}</b> — {t("altLine", { name: "", n: a.walk_min, health: healthLabel(t, a.health_label) }).replace(/^\s*—\s*/, "")}<div className="text-xs text-slate-500">{t("altReason", { svc: svcLabel(t, svc), score: a.health })}</div></li>)}</ul> : <p className="text-sm text-slate-500">{t("altNone")}</p>}</Card>))}
        <ErrorBox msg={err} />
      </div>
    </div>
  );
}
