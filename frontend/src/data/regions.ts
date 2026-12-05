/**
 * 地区标注。
 *
 * 为什么要单独一个文件：policies.ts 里的 12 条政策是"全国口径"的政策本体，
 * 直接往数据里塞地区字段会让人误以为每条政策都有地方差异。
 * 事实上目前只有一份地方文件入库（湖南灵活就业），其余全是全国通用。
 *
 * 所以这里只做两件事：
 * 1. 标注每条政策的适用地区（缺省 = 全国）
 * 2. 明确"哪些地区还没有入库"，避免用户以为"选了就一定有地方政策"
 *
 * 诚实原则：不编造省市政策。没有数据就显示"该地区暂无专项地方政策入库"。
 */

export type RegionScope = "全国" | "湖南省";

/** 政策 → 适用地区。未列出的按全国处理。 */
export const POLICY_REGION: Record<string, RegionScope> = {
  "c-05": "湖南省",
};

export interface RegionOption {
  /** 选择器里的显示名 */
  label: string;
  /** 匹配 POLICY_REGION 的取值；"全国"是兜底 */
  scope: RegionScope;
  /** 是否有地方专项数据 */
  hasLocal: boolean;
}

export const REGIONS: RegionOption[] = [
  { label: "全国（通用口径）", scope: "全国", hasLocal: true },
  { label: "湖南省", scope: "湖南省", hasLocal: true },
  { label: "北京市", scope: "全国", hasLocal: false },
  { label: "上海市", scope: "全国", hasLocal: false },
  { label: "广东省", scope: "全国", hasLocal: false },
  { label: "江苏省", scope: "全国", hasLocal: false },
  { label: "浙江省", scope: "全国", hasLocal: false },
  { label: "四川省", scope: "全国", hasLocal: false },
];

export function regionOf(policyId: string): RegionScope {
  return POLICY_REGION[policyId] ?? "全国";
}

/** 某地区能否命中该政策：全国政策对所有地区都适用，地方政策只适用于本地。 */
export function matchesRegion(policyId: string, selected: RegionScope): boolean {
  const scope = regionOf(policyId);
  return scope === "全国" || scope === selected;
}

/** 该地区是否有地方专项政策（用于给"暂无地方政策"的提示） */
export function localCount(selected: RegionScope): number {
  return Object.values(POLICY_REGION).filter((s) => s === selected).length;
}
