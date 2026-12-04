/**
 * API 客户端。
 *
 * 前后端分离后，后端地址由 VITE_API_BASE_URL 决定：
 * - 本地开发留空，走 Vite 代理（/api → http://127.0.0.1:8000）
 * - 独立部署时设为 https://your-api.example.com
 */

import type {
  AuditResult,
  CProfile,
  DeductionCheckResult,
  PensionResult,
  SettlementResult,
  TimelineItem,
  FullResult,
  GraphResult,
  FunnelResult,
  Meta,
  PciRow,
  PlanResult,
  Profile,
  TaxAnswer,
  RatingsResult,
  ValidationResult,
  EconResult,
} from "./types";

const BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";
const PREFIX = "/api/v1";

function url(path: string): string {
  return `${BASE.replace(/\/$/, "")}${PREFIX}${path}`;
}

const TOKEN_KEY = "tax_agent_token";

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) ?? "";
}

export function setToken(token: string): void {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getToken();
  const res = await fetch(url(path), {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status} ${text.slice(0, 200)}`);
  }
  return (await res.json()) as T;
}

const post = <T>(path: string, body: unknown) =>
  request<T>(path, { method: "POST", body: JSON.stringify(body) });

export const api = {
  meta: () => request<Meta>("/meta"),
  tools: () => request<{ name: string; description: string; risk: string }[]>("/tools"),
  rules: () => request<Record<string, Record<string, string>>>("/rules/summary"),

  full: (profile: Profile) => post<FullResult>("/decision/full", profile),
  simulate: (profile: Profile) => post<unknown>("/decision/simulate", profile),
  explain: (profile: Profile) => post<unknown>("/decision/explain", profile),

  credit: (profile: Profile) => post<unknown>("/credit/evaluate", profile),
  refund: (profile: Profile) => post<unknown>("/refund/evaluate", profile),

  ask: (question: string) => post<TaxAnswer>("/qa/ask", { question }),

  // ---- 模型 ----
  pci: () => request<PciRow[]>("/analysis/pci"),
  validation: () => request<ValidationResult>("/analysis/validation"),
  plan: (profile: Profile, payDay = 0, horizon = 180) =>
    request<PlanResult>(`/analysis/plan?pay_day=${payDay}&horizon_days=${horizon}`, {
      method: "POST",
      body: JSON.stringify(profile),
    }),
  ratings: () => request<RatingsResult>("/analysis/ratings"),
  audit: () => request<AuditResult>("/analysis/audit"),
  graph: () => request<GraphResult>("/analysis/graph"),
  // ---- 认证 ----
  register: (username: string, password: string, displayName = "") =>
    post<{ token: string; user: { id: string; username: string; display_name: string } }>(
      "/auth/register",
      { username, password, display_name: displayName }
    ),
  login: (username: string, password: string) =>
    post<{ token: string; user: { id: string; username: string; display_name: string } }>(
      "/auth/login",
      { username, password }
    ),
  logout: () => post<{ status: string }>("/auth/logout", {}),
  me: () => request<{ id: string; username: string; display_name: string }>("/auth/me"),

  // ---- C 端 ----
  cProfile: () => request<CProfile>("/me/profile"),
  saveCProfile: (body: CProfile) =>
    request<CProfile>("/me/profile", { method: "PUT", body: JSON.stringify(body) }),
  declarations: () => request<{ codes: string[] }>("/me/declarations"),
  saveDeclarations: (codes: string[]) =>
    request<{ codes: string[] }>("/me/declarations", { method: "PUT", body: JSON.stringify({ codes }) }),
  deductionCheck: () => request<DeductionCheckResult>("/me/deduction-check"),
  pension: () => request<PensionResult>("/me/pension"),
  settlement: (prepaidTax: number) =>
    post<SettlementResult>("/me/settlement", { prepaid_tax: prepaidTax }),
  timeline: () => request<TimelineItem[]>("/me/timeline"),

  funnel: (key: string, correlation = 0) =>
    request<FunnelResult>(`/analysis/funnel/${key}?samples=20000&correlation=${correlation}`),

  // ---- 经济学曲线（文献机制落地） ----
  laffer: (elasticity = 0.79, base = 1_000_000, current_tax_rate = 0.13) =>
    request<EconResult>(
      `/econ/laffer?elasticity=${elasticity}&base=${base}&current_tax_rate=${current_tax_rate}`
    ),
  complianceCycle: (body: Record<string, number>) =>
    post<EconResult>("/econ/compliance-cycle", body),
  adoption: (group = "medium", t0 = 60, k = 0.045, horizon = 180) =>
    request<EconResult>(`/econ/adoption?group=${group}&t0=${t0}&k=${k}&horizon=${horizon}`),
  salience: (s = 0.6) => request<EconResult>(`/econ/salience?s=${s}`),
  refundPV: (body: Record<string, number | boolean>) =>
    post<EconResult>("/econ/refund-pv", body),
  fiscalDrag: (body: Record<string, number>) => post<EconResult>("/econ/fiscal-drag", body),
  complexityFee: (body: Record<string, number>) => post<EconResult>("/econ/complexity-fee", body),
};

export const runFull = api.full;
export const askPolicy = api.ask;
export const getTools = api.tools;
export const getRules = api.rules;
