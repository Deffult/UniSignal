import type { Alternative, Analytics, Attention, Campus, Incident, IncidentDetail, Meta, ReportResult, Stats } from "../types";

export class ApiError extends Error { constructor(public status: number, message: string, public code?: "timeout" | "network") { super(message); } }

const TIMEOUT_MS = 12000;

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), TIMEOUT_MS);
  let r: Response;
  try {
    r = await fetch("/api" + path, { ...init, signal: ctl.signal });
  } catch (e) {
    const timeout = (e as Error).name === "AbortError";
    throw new ApiError(0, timeout ? "The server took too long to answer. Please try again." : "Cannot reach the server. Check your connection and try again.", timeout ? "timeout" : "network");
  } finally {
    clearTimeout(timer);
  }
  if (!r.ok) {
    const j: { detail?: unknown } = await r.json().catch(() => ({}));
    const d = j.detail;
    throw new ApiError(r.status, typeof d === "string" ? d : Array.isArray(d) ? d.map((x: { msg: string }) => x.msg).join("; ") : r.statusText || `Error ${r.status}`);
  }
  return r.json() as Promise<T>;
}

// Browser storage can throw (private mode, blocked cookies). Fall back to memory instead of crashing the whole app.
type Area = "localStorage" | "sessionStorage";
const mem: Record<string, string> = {};
function getItem(area: Area, k: string): string | null {
  try { return window[area].getItem(k); } catch { return mem[area + k] ?? null; }
}
function setItem(area: Area, k: string, v: string) {
  mem[area + k] = v;
  try { window[area].setItem(k, v); } catch { /* keep the in-memory copy */ }
}
function removeItem(area: Area, k: string) {
  delete mem[area + k];
  try { window[area].removeItem(k); } catch { /* ignore */ }
}
export const store = { get: getItem, set: setItem };
function randomId(): string {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const b = new Uint8Array(16);
  crypto.getRandomValues(b);
  return Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
}
/** Random anonymous id kept only in this browser. The server stores a salted hash of it, never the raw value. */
export function clientId(): string {
  let id = getItem("localStorage", "unisignal_client_id");
  if (!id || id.length < 16) { id = randomId(); setItem("localStorage", "unisignal_client_id", id); }
  return id;
}
export const adminToken = {
  get: () => getItem("sessionStorage", "unisignal_admin") ?? "",
  set: (v: string) => setItem("sessionStorage", "unisignal_admin", v),
  clear: () => removeItem("sessionStorage", "unisignal_admin"),
};
const JSONH = { "Content-Type": "application/json" };
const A = () => ({ ...JSONH, "X-Admin-Token": adminToken.get() });
export const api = {
  meta: () => req<Meta>("/meta"),
  campus: () => req<Campus>("/campus"),
  incidents: (q = "") => req<Incident[]>("/incidents" + q),
  incident: (id: number) => req<IncidentDetail>(`/incidents/${id}`),
  report: (b: { building_id: number; category: string; description: string; location_detail: string | null }) =>
    req<ReportResult>("/reports", { method: "POST", headers: JSONH, body: JSON.stringify({ ...b, client_id: clientId() }) }),
  confirm: (id: number, kind: "confirm" | "resolved") => req<Incident>(`/incidents/${id}/confirm`, { method: "POST", headers: JSONH, body: JSON.stringify({ client_id: clientId(), kind }) }),
  alternatives: (bid: number, service: string) => req<{ alternatives: Alternative[] }>(`/buildings/${bid}/alternatives?service=${encodeURIComponent(service)}`),
  setStatus: (id: number, to: string, reason: string) => req<Incident>(`/admin/incidents/${id}/status`, { method: "POST", headers: A(), body: JSON.stringify({ to, reason }) }),
  draft: (id: number) => req<{ text: string; label: string }>(`/admin/incidents/${id}/draft-update`, { headers: A() }),
  stats: () => req<Stats>("/admin/stats", { headers: A() }),
  analytics: (days = 14) => req<Analytics>(`/admin/analytics?days=${days}`, { headers: A() }),
  attention: (limit = 10) => req<Attention>(`/admin/attention?limit=${limit}`, { headers: A() }),
  exportCsv: async (): Promise<Blob> => {
    const r = await fetch("/api/admin/export/incidents.csv", { headers: A() });
    if (!r.ok) throw new ApiError(r.status, r.statusText || `Error ${r.status}`);
    return r.blob();
  },
  maintenance: () => req<{ auto_transitions: number; purged_incidents: number }>("/admin/maintenance", { method: "POST", headers: A() }),
};
