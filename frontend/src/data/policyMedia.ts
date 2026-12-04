/**
 * 政策配图与平台关联说明。
 *
 * 图片来源：用本机 Edge 无头模式抓取的官方页面首屏（scripts/capture_policy_shots.py），
 * 不是生成图、不是示意图。每张都对应 policies.ts 里同一个 id 的真实来源链接。
 *
 * why 一栏写的是「这条政策与平台哪个功能对应」，不是政策解读本身——
 * 解读要点仍以 policies.ts 的 actions（人工整理自原文）为准。
 */

export interface PolicyMedia {
  /** 官方页面截图，放在 public/policies/ 下 */
  image: string;
  /** 与平台功能的对应关系 */
  why: string;
}

export const POLICY_MEDIA: Record<string, PolicyMedia> = {
  "b-01": {
    image: "/policies/b-01.jpg",
    why: "平台的信用体检与修复推演，直接按《办法》的起评分、扣分项与修复比例逐条计算，输出可复算的等级变化。",
  },
  "b-02": {
    image: "/policies/b-02.jpg",
    why: "退税测算器按四行业全额、房地产 60%、其他行业 1 亿分档三档计算可退金额，并把进项构成比例单独列出。",
  },
  "b-04": {
    image: "/policies/b-04.jpg",
    why: "用工与治理模块把「五年实缴」做成倒计时，算出剩余天数与实缴缺口比例，提示减资可能触发的股东个税。",
  },
  "b-05": {
    image: "/policies/b-05.jpg",
    why: "残保金测算器按 1.5% 比例算差额人数，再按是否达到 1% 分档，展示「多安排一个人省一半」的临界效应。",
  },
  "b-06": {
    image: "/policies/b-06.jpg",
    why: "年终奖拆分对比单独计税与并入综合所得两种口径，并对六个临界点做跳档损失提示。",
  },
  "c-04": {
    image: "/policies/c-04.jpg",
    why: "养老金测算把 12000 元额度、边际税率与 3% 领取税率放在一起，直接算出净收益，边际税率低于 3% 时会提示不划算。",
  },
  "c-06": {
    image: "/policies/c-06.jpg",
    why: "重点群体资格匹配按人员类型判断是否符合扣减条件，并给出年度上限与可上浮额度。",
  },
};

/** 轮播顺序：先 B 端核心，后 C 端；组内按影响面排序。 */
export const FEATURED_POLICY_IDS = [
  "b-02",
  "b-01",
  "b-06",
  "b-04",
  "c-04",
  "b-05",
  "c-06",
];
