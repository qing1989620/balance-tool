export type Industry =
  | "制造业"
  | "科学研究和技术服务业"
  | "软件和信息技术服务业"
  | "生态保护和环境治理业"
  | "房地产开发经营业"
  | "其他";

export type Grade = "A" | "B" | "M" | "C" | "D";

export interface DeductionInput {
  item_id: string;
  months: number;
  times: number;
}

export interface Profile {
  name: string;
  industry: Industry;
  established_years: number;
  start_score_tier: "S1" | "S2" | "S3";
  deductions: DeductionInput[];
  zero_declaration_months: number;
  zero_declaration_reason: "留抵" | "加计抵减" | "季节性" | "政策性减免" | "非正常";
  has_direct_d: boolean;
  can_account_accurately: boolean;
  excess_input_credit: number;
  new_excess_credit: number;
  input_ratio: number;
  has_fraud_record: boolean;
  tax_penalty_times: number;
  enjoyed_immediate_refund: boolean;
  social_insurance_arrears: number;
}

export interface DeductionDetail {
  item_id: string;
  name: string;
  deduct: number;
  months: number;
  times: number;
  points: number;
  clause: string;
}

export interface CreditResult {
  start_score: number;
  total_deduction: number;
  raw_score: number;
  final_score: number;
  grade: Grade;
  deduction_details: DeductionDetail[];
  blocks_a: string[];
  notes: string[];
  policy_citations: string[];
}

export interface EligibilityItem {
  id: string;
  name: string;
  passed: boolean;
  condition: string;
  detail: string;
}

export interface TraceStep {
  label: string;
  value: number | string | boolean | null;
  formula: string;
  clause: string;
  rule_version: string;
  engine_function: string;
}

export interface RefundResult {
  eligible: boolean;
  industry_tier: string;
  refundable_amount: number;
  tier_description: string;
  eligibility: EligibilityItem[];
  blocked_reasons: string[];
  calculation_trace: string[];
  trace_steps?: TraceStep[];
  policy_citations: string[];
  assumptions: string[];
}

export interface PathOption {
  id: string;
  name: string;
  actions: string[];
  cost: number;
  refund: number;
  net_cash: number;
  final_grade: Grade;
  feasible: boolean;
  timeline_days: number;
  notes: string[];
}

export interface DecisionResult {
  baseline: CreditResult;
  refund_without_repair: RefundResult;
  paths: PathOption[];
  recommended_path_id: string | null;
  summary: string;
  policy_citations: string[];
  assumptions: string[];
  generated_at: string;
}

export interface FullResult {
  credit: CreditResult;
  refund: RefundResult;
  decision: DecisionResult;
  trace: { trace_id: string; spans: { name: string; kind: string; duration_ms: number; status: string }[] };
}

export interface Meta {
  app: string;
  version: string;
  api_prefix: string;
  llm: {
    provider: string;
    model: string;
    ready: boolean;
    /** 真实探测结果：true 可达、false 异常、null 尚未探测 */
    reachable?: boolean | null;
    timeout?: number;
    note: string;
  };
  rule_set_version: string;
}

export interface PciRow {
  id: string;
  title: string;
  audience: "c" | "b";
  chars: number;
  score: number;
  difficulty: number;
  level: string;
  advice: string;
  url: string;
}

export interface ValidationResult {
  documents: number;
  spearman: Record<string, number>;
  diagnosis: string;
  limitations: string[];
  rows: PciRow[];
}

export interface PlanPoint {
  apply_day: number;
  score: number;
  grade: Grade;
  refundable: number;
  capital_cost: number;
  net: number;
  eligible: boolean;
}

export interface PlanResult {
  available: boolean;
  reason?: string;
  base_score_after_repair: number;
  base_grade_after_repair: Grade;
  curve: PlanPoint[];
  best: PlanPoint | null;
  window: { start_day: number; end_day: number; days: number } | null;
  transitions: { day: number; grade: Grade; score: number }[];
  assumptions: string[];
}

export interface FunnelLayerResult {
  layer: string;
  ratio_mid: number;
  remain: number;
  basis: string;
}

export interface FunnelResult {
  key: string;
  title: string;
  audience: "c" | "b";
  total: number;
  total_unit: string;
  total_basis: string;
  layers: { name: string; low: number; high: number; basis: string }[];
  funnel: FunnelLayerResult[];
  estimate: { p10: number; p50: number; p90: number; unit: string };
  coverage_p50: number;
  interval_width: number;
  correlation: number;
  samples: number;
  caveats: string[];
}

export interface RatingsResult {
  rated_documents: number;
  persons: string[];
  inter_rater_agreement: number;
  spearman_pci_vs_llm: number;
  spread_mean: number;
  verdict: string;
  rows: { id: string; title: string; pci: number; llm_mean: number; llm_spread: number }[];
}

export interface AuditResult {
  coverage: {
    total_policies: number; rule_like: number; narrative: number;
    modelled: number; coverage_rate: number;
  };
  elements: { modelled_quant: number; unmodelled_quant: number; modelled_share: number };
  rule_sets: { rule_set: string; version: string; effective_from: string; verified_at: string }[];
  limitations: string[];
}

export interface GraphResult {
  stats: { nodes: number; edges: number; cites: number; supersedes: number; refines: number };
  edges: { source: string; target: string; kind: string; confidence: number; evidence: string }[];
  most_cited: { title: string; in_degree: number }[];
}

export interface HouseholdMember {
  name: string;
  annual_income: number;
  social_insurance?: number;
  has_housing_loan?: boolean;
  has_housing_rent?: boolean;
  education_level?: "none" | "degree" | "certificate";
  medical_self_paid?: number;
  pension_deposit?: number;
}

export interface HouseholdInput {
  members: HouseholdMember[];
  children_count?: number;
  student_count?: number;
  elderly_count?: number;
  is_only_child?: boolean;
  city_tier?: "tier1" | "tier2" | "tier3";
  bonus?: number;
  bonus_owner?: number;
}

export interface HouseholdAllocation {
  key: string;
  name: string;
  annual: number;
  to: string;
  share: number;
}

export interface HouseholdMemberResult {
  name: string;
  annual_income: number;
  shared_deduction: number;
  taxable: number;
  tax: number;
  base_tax: number;
  bonus_tax: number;
  pension: number;
  own_deductions: number;
}

export interface HouseholdScenario {
  members: HouseholdMemberResult[];
  total_tax: number;
  allocation: HouseholdAllocation[];
  housing: string | null;
  bonus_mode: "merged" | "separate" | "none";
}

export interface HouseholdResult {
  optimized: HouseholdScenario;
  baseline: HouseholdScenario;
  savings: number;
  inputs: Record<string, number>;
  notes: string[];
  policy_citations: string[];
}

export interface HouseholdSaved {
  saved: boolean;
  payload: HouseholdInput | null;
  updated_at: string | null;
}

export interface AuditRuleVersion {
  name: string;
  version: string;
  effective_from: string;
  effective_to: string | null;
  checksum: string;
  expressions: string[];
}

export interface AuditStatus {
  records: number;
  head: string;
  valid: boolean;
  errors: { index: number; record_id?: string; error: string }[];
}

export interface AuditRecord {
  schema: string;
  record_id: string;
  created_at: string;
  tenant_id: string;
  action: string;
  engine_version: string;
  input_hash: string;
  output_hash: string;
  rule_versions: AuditRuleVersion[];
  spans: { name: string; kind: string; duration_ms: number; status: string; error: string }[];
  citations: string[];
  prev_hash: string;
  hash: string;
  persisted: boolean;
}

export interface CProfile {
  annual_income: number;
  social_insurance: number;
  city_tier: "tier1" | "tier2" | "tier3";
  has_housing_loan: boolean;
  has_housing_rent: boolean;
  children_count: number;
  student_count: number;
  elderly_count: number;
  is_only_child: boolean;
  education_level: "none" | "degree" | "certificate";
  medical_self_paid: number;
  pension_deposit: number;
  updated_at?: string;
}

export interface DeductionItemResult {
  code: string;
  name: string;
  monthly: number;
  annual: number;
  basis: string;
  declared: boolean;
  note: string;
}

export interface DeductionCheckResult {
  items: DeductionItemResult[];
  total_annual: number;
  declared_annual: number;
  missed_annual: number;
  missed_items: string[];
  taxable_before: number;
  taxable_after: number;
  tax_before: number;
  tax_after: number;
  saved_tax: number;
  lost_tax: number;
  marginal_rate: number;
  policy_citations: string[];
  trace: { trace_id: string; spans: { name: string; duration_ms: number; status: string }[] };
}

export interface PensionResult {
  cap: number;
  deposit: number;
  saved_tax: number;
  withdraw_tax: number;
  net_benefit: number;
  marginal_rate: number;
  if_max: { deposit: number; saved_tax: number; net_benefit: number };
  note: string;
  policy_citations: string[];
}

export interface SettlementResult {
  annual_income: number;
  taxable_income: number;
  payable: number;
  prepaid: number;
  balance: number;
  result: string;
  exempt: boolean;
  exempt_reason: string;
}

export interface TimelineItem {
  code: string;
  title: string;
  window: string;
  consequence: string;
  clause: string;
  start_date: string;
  end_date: string;
  days_left: number;
  status: "open" | "upcoming" | "closed";
}

export interface Citation {
  doc_no: string;
  clause: string;
  quote: string;
}

export type FiscalMode = "auto"|"policy"|"credit"|"repair"|"refund"|"paths";
export type CaseInputs = Record<string,string>;
export type FiscalStep = {id:string;name:string;after:string[];state:string;detail?:string};
export type CaseSchema = {nodes:FiscalStep[]; fields:Record<string,{key:string;label:string;options:string[];max:number;unit:string;whole:boolean}>};
export type FiscalFlow = {route:FiscalMode;version:string;steps:FiscalStep[];status:string;
  paths?:{name:string;grade:string;net:string|null}[];fields?:string[];values?:CaseInputs;errors?:string[];missing?:string[];
  versions?:{name:string;checksum:string;version:string;effective:string;url:string;filing?:string}[];
};
export type PrivateFile={id:string;name:string;size:number;received:number;updated_at:string};
export type MyFiles={items:PrivateFile[];used:number;quota:number;part:number;accepted:string[]};
export interface TaxAnswer {
  attachments?:PrivateFile[];
  workflow?:FiscalFlow;
  saved?:{id:string;created_at:string};
  references?: {title:string; url:string; category:string; publisher:string; published:string}[];
  conclusion: string;
  basis: Citation[];
  caveats: string[];
  confidence: "high" | "medium" | "low";
  needs_human_review: boolean;
}

export const DEDUCTION_LABELS: Record<string, string> = {
  D01: "未按期申报",
  D02: "未按期缴纳税款",
  D03: "社保费欠缴",
  D04: "非税收入欠缴",
  D05: "发票管理违规",
  D06: "银行账户报告不及时",
};

export const emptyProfile = (): Profile => ({
  name: "",
  industry: "其他",
  established_years: 0,
  start_score_tier: "S1",
  deductions: [],
  zero_declaration_months: 0,
  zero_declaration_reason: "留抵",
  has_direct_d: false,
  can_account_accurately: true,
  excess_input_credit: 0,
  new_excess_credit: 0,
  input_ratio: 1,
  has_fraud_record: false,
  tax_penalty_times: 0,
  enjoyed_immediate_refund: false,
  social_insurance_arrears: 0,
});

/** 用户是否已经填过任何能影响结果的信息。 */
export function isProfileFilled(p: Profile): boolean {
  return Boolean(
    p.industry !== "其他" ||
      p.start_score_tier !== "S1" ||
      !p.can_account_accurately ||
      p.input_ratio !== 1 ||
      p.established_years > 0 ||
      p.deductions.length > 0 ||
      p.new_excess_credit > 0 ||
      p.excess_input_credit > 0 ||
      p.social_insurance_arrears > 0 ||
      p.zero_declaration_months > 0 ||
      p.has_direct_d ||
      p.has_fraud_record ||
      p.tax_penalty_times > 0 ||
      p.enjoyed_immediate_refund
  );
}


/** 经济学曲线接口的通用返回：不同曲线字段不同，统一用可索引对象承接。 */
export type EconResult = Record<string, any>;

/** 单项扣分对福利的影响：预计少获得的退税额。 */
export interface ImpactItem {
  item_id: string;
  name: string;
  points: number;
  grade_without: Grade;
  grade_with: Grade;
  grade_dropped: boolean;
  refund_without: number;
  refund_with: number;
  refund_delta: number;
  clause: string;
}

export interface ImpactResult {
  current_grade: Grade;
  current_score: number;
  current_refund: number;
  items: ImpactItem[];
  total_estimated_loss: number;
  blockers: string[];
  grade_thresholds: { grade: Grade; min_score: number; note: string }[];
  caveats: string[];
}

/** 短信验证码发送结果。dev_code 只在本地演示模式下出现。 */
export interface SmsSendResult {
  sent: boolean;
  phone: string;
  ttl_seconds: number;
  resend_after: number;
  dev_code?: string;
  dev_note?: string;
}

/** 邮箱验证码发送结果。dev_code 只在 DEBUG + EMAIL_DEV_MODE 下出现。 */
export interface EmailSendResult {
  sent: boolean;
  email: string;
  ttl_seconds: number;
  resend_after: number;
  dev_code?: string;
  dev_note?: string;
}

/** 认证接口返回的用户信息（邮箱字段为后加，老接口可能没有）。 */
export interface AuthUserDto {
  id: string;
  username: string;
  display_name: string;
  email?: string | null;
  email_verified?: boolean;
}

/** 规则库里的扣分指标与修复规则（口径唯一来源，前端不另写一份）。 */
export interface CreditIndicators {
  meta: { rule_set?: string; version?: string; source?: string; verified_at?: string; effective_from?: string };
  items: { id: string; name: string; deduct: number; unit: string; clause: string; note: string }[];
  no_a_conditions: { id: string; name: string; clause: string; exception?: string }[];
  repair_rules: { id: string; name: string; condition: string; restore_ratio: number; note?: string }[];
  review_timeline: { annual_result_month?: number; repair_deadline?: string; review_working_days?: number; note?: string };
}

/** ---------- 知识图谱 ---------- */
export interface GraphNode {
  id: string;
  type: "policy" | "rule" | "right";
  title: string;
  audience?: "c" | "b";
  year?: number;
  chars?: number;
  coverage?: "modelled" | "rule_like_unmodelled" | "narrative";
  in_degree?: number;
  version?: string;
  effective_from?: string;
  verified_at?: string;
  source?: string;
  policy_count?: number;
  desc?: string;
  clause?: string;
}

export interface KnowledgeGraph {
  nodes: GraphNode[];
  edges: { source: string; target: string; kind: string; confidence: number; evidence: string }[];
  stats: {
    policies: number;
    rules: number;
    rights: number;
    modelled: number;
    rule_like_unmodelled: number;
    edges: number;
  };
  gaps: { id: string; title: string }[];
  note: string;
}

/** ---------- 政策原文变更 ---------- */
export interface PolicyChanges {
  baseline_created_at: string | null;
  checked_at: string;
  documents: number;
  unchanged: number;
  changed: {
    id: string;
    title: string;
    old_sha: string;
    new_sha: string;
    char_delta: number;
    fetched_at: string;
  }[];
  added: { id: string; title: string; chars: number }[];
  removed: { id: string; title: string }[];
  total_changes: number;
  verdict: string;
  note: string;
  /** 每日定时抓取原文的自我比对结果 */
  auto?: PolicyAutoCheck;
}

export interface PolicyAutoCheck {
  last_run_at: string | null;
  last_summary: {
    at: string;
    documents: number;
    changed: number;
    added: number;
    removed: number;
    errors: number;
  } | null;
  history: { at: string; documents: number; changed: number; added: number; removed: number; errors: number }[];
  documents: number;
  has_alert: boolean;
}

/** ---------- 备查材料 ---------- */
export interface MaterialItem {
  id: string;
  name: string;
  why: string;
  basis: string;
}

export interface MaterialSet {
  key: string;
  title: string;
  policy_ids: string[];
  materials: MaterialItem[];
  steps: string[];
  priority: string;
  reason: string;
}

export interface MaterialsCheck {
  applicable: MaterialSet[];
  gaps: {
    condition_id: string;
    condition: string;
    requirement: string;
    current: string;
    need_materials: MaterialItem[];
    advice: string;
  }[];
  gap_count: number;
  common: string[];
  note: string;
  review_status: string;
  verified_by: string;
}

/** ---------- 报表 ---------- */
export interface MonthRow {
  period: string;
  saved: boolean;
  saves: number;
  grade: string;
  final_score: number | null;
  refundable: number | null;
  estimated_loss: number | null;
  net_cash: number | null;
  refund_eligible: boolean | null;
}

export interface ReportAggregate {
  year: number;
  months: MonthRow[];
  saved_months: number;
  latest: MonthRow | null;
  score_change: number | null;
  refund_change: number | null;
  total_refundable_latest: number;
  total_estimated_loss_latest: number;
  note: string;
  summary?: {
    saved_months: number;
    best_month: MonthRow | null;
    worst_month: MonthRow | null;
    eligible_months: number;
    avg_score: number | null;
    max_refundable: number;
  };
}

/** ---------- 信用修复档位 ---------- */
export interface RepairTier {
  id: string;
  name: string;
  condition: string;
  ratio: number;
  restored_points: number;
  after_score: number;
  /** 规则条件明确、引擎会自动套用；false 表示需主管机关认定 */
  auto_apply: boolean;
  /** 是否就是当前选择的天数所对应的一档 */
  applicable: boolean;
  note: string;
}

/** ---------- 扫描录入 ---------- */
export interface OcrStatus {
  enabled: boolean;
  provider: string;
  max_bytes: number;
  daily_limit: number;
  note: string;
}

export interface OcrFieldSuggestion {
  field: string;
  label: string;
  value: string | number;
  display: string;
  line: string;
  confidence: "high" | "medium";
}

export interface OcrResult {
  provider: string;
  text: string;
  parsed: {
    fields: OcrFieldSuggestion[];
    industry_hint: OcrFieldSuggestion | null;
    suggest_count: number;
    note: string;
  };
  quota?: { used_today: number; daily_limit: number };
}

/** 管理后台：用户列表里的聚合计数。 */
export interface AdminUserCounts {
  sessions: number;
  deductions: number;
  actions: number;
  snapshots: number;
  qa_sessions: number;
  qa_messages: number;
  qa_notes: number;
  audit_logs: number;
}

export interface AdminUserSummary {
  id: string;
  username: string;
  display_name: string;
  email: string | null;
  email_verified: boolean;
  phone: string | null;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
  profile_filled: boolean;
  last_ip: string;
  points_balance: number;
  counts: AdminUserCounts;
}

export interface AdminOverview {
  server_time: string;
  db_bytes: number;
  users: {
    total: number;
    active: number;
    new_7d: number;
    new_30d: number;
    with_email: number;
  };
  sessions_active: number;
  profiles_filled: number;
  deductions: number;
  snapshots: number;
  qa_sessions: number;
  qa_messages: number;
  qa_notes: number;
  audit_logs: number;
  recent_audit: {
    id: string;
    user_id: string | null;
    action: string;
    detail: string;
    ip: string;
    created_at: string;
  }[];
  recent_users: AdminUserSummary[];
}

export interface AdminPointGrant {
  id: string;
  amount: number;
  remaining: number;
  source: string;
  reason: string;
  created_at: string;
  expires_at: string | null;
}

export interface AdminPointTransaction {
  id: string;
  delta: number;
  kind: string;
  reason: string;
  balance_after: number;
  ref: string | null;
  created_at: string;
}

export interface AdminPoints {
  balance: number;
  daily_grant: number;
  expire_days: number;
  points_per_cny: number;
  daily_value_cny: number;
  next_expire_at: string | null;
  grants: AdminPointGrant[];
  transactions: AdminPointTransaction[];
}

export interface AdminUserDetail extends AdminUserSummary {
  email: string | null;
  phone: string | null;
  points: AdminPoints;
  profile: {
    annual_income: number;
    social_insurance: number;
    city_tier: string;
    has_housing_loan: boolean;
    has_housing_rent: boolean;
    children_count: number;
    student_count: number;
    elderly_count: number;
    is_only_child: boolean;
    education_level: string;
    medical_self_paid: number;
    pension_deposit: number;
    updated_at: string | null;
  } | null;
  declarations: {
    item_code: string;
    monthly_amount: number;
    months: number;
    declared: boolean;
    updated_at: string | null;
  }[];
  household: Record<string, unknown> | null;
  snapshots: {
    id: string;
    period: string;
    kind: string;
    grade: string;
    final_score: number;
    refundable: number;
    estimated_loss: number;
    net_cash: number;
    refund_eligible: boolean;
    created_at: string;
  }[];
  qa_sessions: { id: string; title: string; updated_at: string; messages: number }[];
  audit_logs: { action: string; detail: string; ip: string; created_at: string }[];
  sessions: { created_at: string; expires_at: string; revoked: boolean }[];
}

export interface AdminUsageByKind {
  calls: number;
  success: number;
  fail: number;
  tokens_in: number;
  tokens_out: number;
  cost_cny: number;
  duration_ms: number;
}

export interface AdminUsageRecent {
  id: string;
  kind: string;
  provider: string;
  model: string;
  status: string;
  tokens_in: number;
  tokens_out: number;
  cost_cny: number;
  duration_ms: number;
  question: string;
  answer_summary: string;
  error: string;
  created_at: string;
}

export interface AdminUsageOverview {
  by_kind: Record<string, AdminUsageByKind>;
  recent: AdminUsageRecent[];
}
