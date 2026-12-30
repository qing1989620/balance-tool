import type { OpsState, OpsReply, OpsLevel } from "./pages/AdminOps";
/**
 * API 客户端。
 *
 * 前后端分离后，后端地址由 VITE_API_BASE_URL 决定：
 * - 本地开发留空，走 Vite 代理（/api → http://127.0.0.1:8000）
 * - 独立部署时设为 https://your-api.example.com
 */

import type {
  AuditRecord,
  AuditResult,
  AuditRuleVersion,
  AuditStatus,
  CProfile,
  CreditIndicators,
  DeductionCheckResult,
  KnowledgeGraph,
  MaterialsCheck,
  OcrResult,
  OcrStatus,
  PolicyChanges,
  RepairTier,
  ReportAggregate,
  PensionResult,
  SettlementResult,
  TimelineItem,
  FullResult,
  GraphResult,
  FunnelResult,
  HouseholdInput,
  HouseholdResult,
  HouseholdSaved,
  ImpactResult,
  Meta,
  PciRow,
  PlanResult,
  Profile,
  SmsSendResult,
  PrivateFile, MyFiles, CaseInputs, CaseSchema, FiscalMode, TaxAnswer,
  RatingsResult,
  ValidationResult,
  EconResult,
  EmailSendResult,
  AuthUserDto,
  AdminOverview,
  AdminUserDetail,
  AdminUserSummary,
  AdminUsageOverview,
} from "./types";

const BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";
const PREFIX = "/api/v1";

function url(path: string): string {
  return `${BASE.replace(/\/$/, "")}${PREFIX}${path}`;
}

export const TOKEN_KEY = "tax_agent_token";
const ADMIN_TOKEN_KEY = "tca_admin_token";

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) ?? "";
}

export function setToken(token: string): void {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export function getAdminToken(): string {
  return localStorage.getItem(ADMIN_TOKEN_KEY) ?? "";
}

export function setAdminToken(token: string): void {
  if (token) localStorage.setItem(ADMIN_TOKEN_KEY, token);
  else localStorage.removeItem(ADMIN_TOKEN_KEY);
}

/** 状态码到中文提示的映射。永远不要把上游的英文错误串直接丢给用户。 */
const FRIENDLY: Record<number, string> = {
  400: "提交的信息有问题，请检查后重试",
  401: "用户名或密码不正确",
  403: "没有权限执行这个操作",
  404: "没有找到对应的数据",
  409: "这个用户名已经被注册了，换一个试试",
  422: "填写的内容格式不对，请检查一下",
  429: "操作太频繁，请稍等一会儿再试",
  500: "服务出了点问题，请稍后重试",
  502: "服务器暂时连不上，请稍后重试",
  503: "服务正在维护，请稍后重试",
  504: "请求超时，请稍后重试",
};

/** 把任意异常转成可以直接展示的中文句子。 */
export function errText(e: unknown): string {
  if (e instanceof Error) return e.message.replace(/^(ApiError|Error):\s*/, "");
  return String(e);
}

export class ApiError extends Error {
  status: number;
  path: string;
  constructor(message: string, status: number, path: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.path = path;
  }
}

/** 后端若返回了中文 detail 就直接用，否则回落到状态码文案。 */
function friendlyMessage(status: number, body: string): string {
  try {
    const data = JSON.parse(body) as { detail?: unknown };
    const detail = data?.detail;
    if (typeof detail === "string" && /[\u4e00-\u9fa5]/.test(detail)) return detail;
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0] as { msg?: string };
      if (first?.msg?.includes("pattern") || first?.msg?.includes("password")) {
        return "填写的内容格式不对，请检查一下";
      }
      return FRIENDLY[status] ?? "提交的信息有问题，请检查后重试";
    }
  } catch {
    /* 非 JSON 响应，走状态码文案 */
  }
  return FRIENDLY[status] ?? `请求失败（${status}），请稍后重试`;
}

const RETRYABLE = new Set([502, 503, 504]);
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

/**
 * 重试回调：让页面能显示"第 2/3 次尝试"，而不是让用户对着静止的按钮干等。
 * 参数 (已尝试次数, 总次数)。
 */
export type RetryHook = (attempt: number, total: number) => void;

interface RequestOptions extends RequestInit {
  /** 单次请求上限，默认 20s。认证类传短值，让失败尽快暴露。 */
  timeoutMs?: number;
  onRetry?: RetryHook;
  /** 管理后台用独立 token，避免把普通用户会话带进 /admin。 */
  authToken?: string;
}

/**
 * 认证类请求的超时。
 *
 * 后端登录只要 8ms、境内直连 160ms，正常跨境也就 1–2s；原值 20s 只会在
 * 链路挂住时让用户白等 40s（20s × 2 次）才看到"超时"。压到 7s 后，
 * 失败与重试都能在可接受的时间内发生。
 */
const AUTH_TIMEOUT_MS = 7_000;

async function request<T>(path: string, init?: RequestOptions): Promise<T> {
  const { timeoutMs = 20_000, onRetry, authToken, ...rest } = init ?? {};
  const method = (rest.method ?? "GET").toUpperCase();
  // 只重试读取。写请求即使没有收到响应也可能已执行（例如扣积分、保存快照）。
  const retryLimit = method === "GET" ? 2 : 0;
  const token = authToken ?? getToken();
  const total = retryLimit + 1;

  let lastError: unknown = null;

  for (let attempt = 0; attempt <= retryLimit; attempt += 1) {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), timeoutMs);

    try {
      if (authToken === undefined && getToken() !== token) throw new ApiError("账号已切换", 401, path);
      const res = await fetch(url(path), {
        ...rest,
        signal: controller.signal,
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
          ...(rest.headers ?? {}),
        },
      });
      window.clearTimeout(timer);

      if (!res.ok) {
        if (res.status === 401 && token && authToken === undefined && token === getToken()
          && !path.startsWith("/admin/") && (!path.startsWith("/auth/") || path === "/auth/me")) {
          window.dispatchEvent(new Event("tca:expired"));
        }
        const text = await res.text();
        if (RETRYABLE.has(res.status) && attempt < retryLimit) {
          lastError = new ApiError(friendlyMessage(res.status, text), res.status, path);
          onRetry?.(attempt + 1, total);
          await sleep(400 * (attempt + 1));
          continue;
        }
        throw new ApiError(friendlyMessage(res.status, text), res.status, path);
      }

      if (res.status === 204) return undefined as T;
      return (await res.json()) as T;
    } catch (err) {
      window.clearTimeout(timer);
      if (err instanceof DOMException && err.name === "AbortError") {
        if (attempt < retryLimit) {
          onRetry?.(attempt + 1, total);
          await sleep(400 * (attempt + 1));
          continue;
        }
        throw new ApiError(
          `与服务器连接超时（已尝试 ${total} 次）。请切换网络（例如 5G 与 Wi-Fi 互换）后重试，或稍后再试。`,
          0,
          path
        );
      }
      // 网络层失败（断网、边缘节点连不到源站）也值得重试
      const isNetwork =
        err instanceof TypeError ||
        (err instanceof Error && /Failed to fetch|NetworkError|load failed/i.test(err.message));
      if (isNetwork && attempt < retryLimit) {
        lastError = err;
        onRetry?.(attempt + 1, total);
        await sleep(400 * (attempt + 1));
        continue;
      }
      if (isNetwork) {
        throw new ApiError("网络连接失败，请检查网络后重试", 0, path);
      }
      throw err;
    }
  }

  throw lastError instanceof Error
    ? lastError
    : new ApiError("网络连接失败，请稍后重试", 0, path);
}

const post = <T>(path: string, body: unknown, options?: RequestOptions) =>
  request<T>(path, { ...options, method: "POST", body: JSON.stringify(body) });

export function desk<T>(path: string, body?: unknown) {
  return request<T>(path, {
    ...(path.startsWith("/admin/") ? { authToken:getAdminToken() } : {}),
    ...(body !== undefined ? { method:"POST",body:JSON.stringify(body) } : {}),
  });
}

export function studio<T>(path:string,body?:unknown,method=body===undefined?"GET":"POST"){
  return request<T>("/admin/studio/"+path,{method,authToken:getAdminToken(),timeoutMs:110000,
    body:body===undefined?undefined:JSON.stringify(body)});
}
export async function studioFile(path:string,file?:Blob,part?:{id:string;offset:number;signal:AbortSignal}){
  const form=new FormData();
  if(file)form.append("file",file);
  if(part){form.append("transfer",part.id);form.append("offset",String(part.offset));}
  const r=await fetch(url("/admin/studio/"+path),{method:file?"POST":"GET",
    headers:{Authorization:"Bearer "+getAdminToken()},body:file?form:undefined,signal:part?.signal});
  if(!r.ok)throw new ApiError(friendlyMessage(r.status,await r.text()),r.status,path);
  return r;
}

export interface LlmHealth {
  ok: boolean;
  provider: string;
  model: string;
  model_available?: boolean;
  available_models?: string[];
  latency_ms: number;
  error: string;
  checked_at: number;
  cached: boolean;
}

export const api = {
  meta: () => request<Meta>("/meta"),
  llmHealth: () => request<LlmHealth>("/llm/health?force=true"),
  tools: () => request<{ name: string; description: string; risk: string }[]>("/tools"),
  rules: () => request<Record<string, Record<string, string>>>("/rules/summary"),

  full: (profile: Profile) => post<FullResult>("/decision/full", profile),
  simulate: (profile: Profile) => post<unknown>("/decision/simulate", profile),
  explain: (profile: Profile) => post<unknown>("/decision/explain", profile),

  credit: (profile: Profile) => post<unknown>("/credit/evaluate", profile),
  indicators: () => request<CreditIndicators>("/credit/indicators"),
  impact: (profile: Profile) => post<ImpactResult>("/credit/impact", profile),
  /** 修复预览：后端把 profile 与 item_ids 一起作为具名 body 参数接收 */
  repairPreview: (profile: Profile, itemIds: string[], daysElapsed = 3) =>
    post<{
      before_score: number;
      before_grade: string;
      after_score: number;
      restored_points: number;
      rule: string;
      ratio: number;
      affected_points: number;
      tiers: RepairTier[];
      note: string;
    }>("/credit/repair-preview", { profile, item_ids: itemIds, days_elapsed: daysElapsed }),
  refund: (profile: Profile) => post<unknown>("/refund/evaluate", profile),

  qaFiles:()=>request<MyFiles>("/qa/files"),
  qaRemoveFile:(id:string)=>request<MyFiles>("/qa/files/"+id,{method:"DELETE"}),
  qaRename:(id:string,title:string)=>post<{title:string}>("/qa/sessions/"+id+"/title",{title}),
  qaSchema: () => request<CaseSchema>("/qa/capabilities"),
  ask: (question: string, options?:{session_id:string;message_id:string;mode:FiscalMode;facts?:CaseInputs;confirm:boolean;file_ids?:string[]}) =>
    request<TaxAnswer>("/qa/ask", {method:"POST",timeoutMs:options?.file_ids?.length?240000:85000,body:JSON.stringify({question,...options})}),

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
  auditStatus: () => request<AuditStatus>("/audit/status"),
  auditRules: () => request<AuditRuleVersion[]>("/audit/rules"),
  auditChain: (limit = 20) => request<AuditRecord[]>(`/audit/chain?limit=${limit}`),
  auditExport: (record: AuditRecord) =>
    post<Record<string, unknown>>("/audit/export", { record }),
  graph: () => request<GraphResult>("/analysis/graph"),
  // ---- 认证 ----
  // 认证类一律用短超时：链路挂住时要快速失败并允许重试，而不是让用户干等。
  captcha: () =>
    request<{ captcha_id: string; image: string; expires_in: number }>("/auth/captcha", {
      timeoutMs: AUTH_TIMEOUT_MS,
    }),
  register: (
    username: string,
    password: string,
    displayName = "",
    email = "",
    code = "",
    captchaId = "",
    captchaCode = ""
  ) =>
    post<{ token: string; user: AuthUserDto }>(
      "/auth/register",
      {
        username,
        password,
        display_name: displayName,
        email,
        code,
        captcha_id: captchaId,
        captcha_code: captchaCode,
      },
      { timeoutMs: AUTH_TIMEOUT_MS }
    ),
  login: (username: string, password: string, onRetry?: RetryHook) =>
    post<{ token: string; user: AuthUserDto }>(
      "/auth/login",
      { username, password },
      { timeoutMs: AUTH_TIMEOUT_MS, onRetry }
    ),
  logout: () => post<{ status: string }>("/auth/logout", {}),
  me: () => request<AuthUserDto & { created_at?: string; last_login_at?: string }>("/auth/me"),
  sendEmail: (
    email: string,
    purpose: "register" | "login" | "reset",
    captchaId = "",
    captchaCode = ""
  ) =>
    post<EmailSendResult>(
      "/auth/email/send",
      { email, purpose, captcha_id: captchaId, captcha_code: captchaCode },
      { timeoutMs: AUTH_TIMEOUT_MS }
    ),
  emailLogin: (email: string, code: string, onRetry?: RetryHook) =>
    post<{ token: string; user: AuthUserDto; created: boolean }>(
      "/auth/email/login",
      { email, code },
      { timeoutMs: AUTH_TIMEOUT_MS, onRetry }
    ),
  sendBindEmail: (email: string) =>
    post<EmailSendResult>("/auth/email/bind/send", { email }, { timeoutMs: AUTH_TIMEOUT_MS }),
  bindEmail: (email: string, code: string) =>
    post<{ status: string; email: string; email_verified: boolean }>(
      "/auth/email/bind",
      { email, code },
      { timeoutMs: AUTH_TIMEOUT_MS }
    ),
  resetPassword: (email: string, code: string, newPassword: string) =>
    post<{ status: string; sessions_revoked: boolean }>(
      "/auth/email/reset",
      { email, code, new_password: newPassword },
      { timeoutMs: AUTH_TIMEOUT_MS }
    ),
  /** 登录前的链路预检：比让用户填完密码才发现连不上更友好。 */
  health: (onRetry?: RetryHook) =>
    request<{ status: string }>("/health", { timeoutMs: 4_000, onRetry }),
  sendSms: (phone: string) =>
    post<SmsSendResult>("/auth/sms/send", { phone }, { timeoutMs: AUTH_TIMEOUT_MS }),
  smsLogin: (phone: string, code: string, onRetry?: RetryHook) =>
    post<{ token: string; user: { id: string; username: string; display_name: string }; created: boolean }>(
      "/auth/sms/login",
      { phone, code },
      { timeoutMs: AUTH_TIMEOUT_MS, onRetry }
    ),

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
  household: () => request<HouseholdSaved>("/me/household"),
  saveHousehold: (body: HouseholdInput) =>
    request<HouseholdSaved>("/me/household", { method: "PUT", body: JSON.stringify(body) }),
  householdOptimize: (body: HouseholdInput) =>
    post<HouseholdResult>("/me/household/optimize", body),
  timeline: () => request<TimelineItem[]>("/me/timeline"),

  // ---- 政策图谱 / 原文变更 / 材料 ----
  knowledgeGraph: () => request<KnowledgeGraph>("/analysis/knowledge-graph"),
  policyChanges: () => request<PolicyChanges>("/analysis/policy-changes"),
  materials: (profile: Profile) => post<MaterialsCheck>("/materials/check", profile),

  // ---- 报表 ----
  saveSnapshot: (profile: Profile) => post<{ id: string; period: string; grade: string }>("/reports/snapshots", profile),
  monthly: (year?: number) =>
    request<ReportAggregate>(`/reports/monthly${year ? `?year=${year}` : ""}`),
  annual: (year?: number) =>
    request<ReportAggregate>(`/reports/annual${year ? `?year=${year}` : ""}`),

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

  // ---- 问答会话与笔记（落库，跨设备同步） ----
  qaPoints: () => request<QaPointsDto>("/qa/points"),
  qaClaimPoints: () =>
    request<QaPointsDto & { claimed: boolean; message: string }>("/qa/points/claim", {
      method: "POST",
      body: JSON.stringify({}),
    }),
  qaSessions: () => request<{ items: QaSessionDto[] }>("/qa/sessions"),
  qaCreateSession: (title = "新的对话") =>
    request<QaSessionDto>("/qa/sessions", { method: "POST", body: JSON.stringify({ title }) }),
  qaDeleteSession: (id: string) =>
    request<{ deleted: string }>(`/qa/sessions/${id}`, { method: "DELETE" }),
  qaAddMessage: (
    sessionId: string,
    body: { role: "user" | "assistant"; text: string; answer?: unknown }
  ) =>
    request<QaMessageDto>(`/qa/sessions/${sessionId}/messages`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  qaNotes: () => request<{ items: QaNoteDto[] }>("/qa/notes"),
  qaAddNote: (body: { session_id: string; message_id: string; text: string; doc_no: string }) =>
    request<QaNoteDto>("/qa/notes", { method: "POST", body: JSON.stringify(body) }),
  qaDeleteNote: (id: string) =>
    request<{ deleted: string }>(`/qa/notes/${id}`, { method: "DELETE" }),
  refundPV: (body: Record<string, number | boolean>) =>
    post<EconResult>("/econ/refund-pv", body),
  fiscalDrag: (body: Record<string, number>) => post<EconResult>("/econ/fiscal-drag", body),
  complexityFee: (body: Record<string, number>) => post<EconResult>("/econ/complexity-fee", body),

  // ---- 管理后台（独立 token）----
  opsState: () => request<OpsState>("/admin/ops/state", { authToken: getAdminToken() }),
  opsChat: (message: string) =>
    post<OpsReply>("/admin/ops/chat", { message }, { authToken: getAdminToken(), timeoutMs: 80000 }),
  opsScope: (level: OpsLevel) =>
    post<OpsReply>("/admin/ops/scope", {level}, {authToken:getAdminToken()}),
  opsClear: () => post<OpsReply>("/admin/ops/clear", {}, {authToken:getAdminToken()}),
  opsDecision: (request_id: string, approve: boolean) =>
    post<OpsReply>("/admin/ops/decide", { request_id, decision: approve ? "approve" : "reject" },
      { authToken: getAdminToken(), timeoutMs: 20000 }),
  adminRevoke: (id: string) => post<{count:number}>("/admin/users/" + id + "/revoke", {}, { authToken: getAdminToken() }),
  adminLogin: (username: string, password: string) =>
    post<{ token: string; expires_in_days: number; admin: { id: string; username: string; display_name: string } }>(
      "/admin/login",
      { username, password },
      { timeoutMs: AUTH_TIMEOUT_MS }
    ),
  adminOverview: () =>
    request<AdminOverview>("/admin/overview", { authToken: getAdminToken(), timeoutMs: AUTH_TIMEOUT_MS }),
  adminUsage: () =>
    request<AdminUsageOverview>("/admin/usage", { authToken: getAdminToken(), timeoutMs: AUTH_TIMEOUT_MS }),
  adminUsers: (q = "", limit = 50, offset = 0) =>
    request<{ items: AdminUserSummary[]; total: number; limit: number; offset: number }>(
      `/admin/users?q=${encodeURIComponent(q)}&limit=${limit}&offset=${offset}`,
      { authToken: getAdminToken(), timeoutMs: AUTH_TIMEOUT_MS }
    ),
  adminUser: (id: string) =>
    request<AdminUserDetail>(`/admin/users/${id}`, { authToken: getAdminToken(), timeoutMs: AUTH_TIMEOUT_MS }),
  adminAdjustPoints: (id: string, delta: number, reason: string) =>
    post<{ user_id: string; delta: number; balance: number }>(
      `/admin/users/${id}/points`,
      { delta, reason },
      { authToken: getAdminToken(), timeoutMs: AUTH_TIMEOUT_MS }
    ),
  adminSetActive: (id: string, active: boolean) =>
    post<{ id: string; is_active: boolean }>(
      `/admin/users/${id}/active`,
      { active },
      { authToken: getAdminToken(), timeoutMs: AUTH_TIMEOUT_MS }
    ),
  adminDeleteUser: (id: string) =>
    request<{ deleted: string; username: string }>(`/admin/users/${id}`, {
      method: "DELETE",
      authToken: getAdminToken(),
      timeoutMs: AUTH_TIMEOUT_MS,
    }),
  adminLogout: () =>
    post<{ status: string }>("/auth/logout", {}, { authToken: getAdminToken(), timeoutMs: AUTH_TIMEOUT_MS }),
};

  /** 扫描录入：multipart 上传，不能复用 request()（它会强制 JSON Content-Type） */
export async function ocrStatus(): Promise<OcrStatus> {
  return request<OcrStatus>("/ocr/status");
}

export async function ocrExtract(file: File): Promise<OcrResult> {
  const form = new FormData();
  form.append("file", file);
  const token = getToken();
  const res = await fetch(url("/ocr/extract"), {
    method: "POST",
    body: form,
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) {
    const text = await res.text();
    throw new ApiError(friendlyMessage(res.status, text), res.status, "/ocr/extract");
  }
  return (await res.json()) as OcrResult;
}

export async function extractCase(file:File):Promise<CaseInputs>{
  if (/\.(png|jpe?g|bmp|webp)$/i.test(file.name)){
    const {parsed}=await ocrExtract(file);
    const keys:CaseInputs={excess_input_credit:"balance",input_ratio:"ratio",tax_penalty_times:"penalties",established_years:"years",social_insurance_arrears:"cost"};
    const values:CaseInputs={};
    parsed.fields.forEach(f=>{ if(keys[f.field]) values[keys[f.field]]=String(f.field==="input_ratio"?Number(f.value)*100:f.value) });
    if(parsed.industry_hint) values.industry=String(parsed.industry_hint.value);
    if(!Object.keys(values).length) throw new Error("未识别到匹配字段，请核对图片");
    return values;
  }
  const form=new FormData();
  form.append("file",file);
  const res=await fetch(url("/qa/extract"),{method:"POST",body:form,headers:{Authorization:"Bearer "+getToken()}});
  if(!res.ok)throw new Error(friendlyMessage(res.status,await res.text()));
  return (await res.json()).values;
}

async function privateFetch(path:string,init?:RequestInit){
  const res=await fetch(url(path),{...init,headers:{Authorization:"Bearer "+getToken()},cache:"no-store"});
  if(!res.ok) throw new Error(friendlyMessage(res.status,await res.text()));
  return res;
}
export async function uploadPrivate(file:File,progress:(p:number)=>void,signal:AbortSignal){
  const f=await post<PrivateFile>("/qa/files",{name:file.name,size:file.size});
  try{
    let state=f;
    while(state.received<file.size){
      const from=state.received,form=new FormData();
      form.append("file",file.slice(from,from+524288),"part");
      state=await (await privateFetch("/qa/files/"+f.id+"/parts?offset="+from,{method:"POST",body:form,signal})).json();
      progress(Math.floor(100*state.received/state.size));
    }
    return state;
  }catch(e){await api.qaRemoveFile(f.id).catch(()=>null);throw e}
}
export async function downloadPrivate(file:PrivateFile){
  const data=await (await privateFetch("/qa/files/"+file.id)).blob();
  const a=document.createElement("a");a.download=file.name;a.href=URL.createObjectURL(data);a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000)
}
export const runFull = api.full;
export interface QaMessageDto {
  id: string;
  role: "user" | "assistant";
  text: string;
  answer: TaxAnswer | null;
  created_at: string;
}
export interface QaSessionDto {
  id: string;
  title: string;
  updated_at: string;
  msgs: QaMessageDto[];
}
export interface QaPointsDto {
  balance: number;
  daily_grant: number;
  expire_days: number;
  points_per_cny: number;
  daily_value_cny: number;
  next_expire_at: string | null;
  can_claim_today: boolean;
  claimed_today: boolean;
}
export interface QaNoteDto {
  id: string;
  session_id: string;
  message_id: string;
  text: string;
  doc_no: string;
  created_at: string;
}

export const askPolicy = api.ask;
export const getTools = api.tools;
export const getRules = api.rules;
