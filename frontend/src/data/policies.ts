/**
 * 政策长廊数据。
 *
 * 每条都必须满足三个条件：有官方文号、有真实痛点、有可核验链接。
 * 拿不到官方出处的条目不上墙 —— 这是这个产品最容易翻车的地方。
 */

export type Audience = "c" | "b";

export interface PolicyPoster {
  id: string;
  audience: Audience;
  /** 海报主数字：金额、比例或天数 */
  figure: string;
  figureUnit: string;
  /** 一句话痛点，不超过 18 字 */
  pain: string;
  title: string;
  docNo: string;
  effective: string;
  deadline?: string;
  /** 可执行要点，2–3 条 */
  actions: string[];
  link: string;
  tone: "warm" | "ink" | "sage";
}

export const POLICIES: PolicyPoster[] = [
  {
    id: "c-01",
    audience: "c",
    figure: "12",
    figureUnit: "月 1–31 日",
    pain: "信息没变化，就不用确认？",
    title: "次年专项附加扣除信息确认",
    docNo: "《个人所得税专项附加扣除操作办法（试行）》第九条",
    effective: "每年 12 月",
    deadline: "12 月 31 日",
    actions: [
      "即使信息无变化也要“一键带入”并确认",
      "未确认的，扣缴义务人次年 1 月起暂停扣除",
      "暂停后补确认可恢复，多扣的税在汇算时退",
    ],
    link: "https://news.qq.com/rain/a/20261130A08WED00",
    tone: "warm",
  },
  {
    id: "c-02",
    audience: "c",
    figure: "2000",
    figureUnit: "元 / 月 / 孩",
    pain: "七项扣除，你漏了几项？",
    title: "3 岁以下婴幼儿照护与子女教育扣除",
    docNo: "国务院关于提高个人所得税有关专项附加扣除标准的通知",
    effective: "2023-01-01",
    actions: [
      "3 岁以下照护、子女教育均为每孩每月 2000 元",
      "父母可一方全额扣，也可双方各扣一半",
      "子女满 3 岁至博士研究生阶段均可扣",
    ],
    link: "https://jmkx-www.plus.jlntv.cn/folder7324/folder7326/folder7364/folder11068/2026-11-30/GNWG0cOu3rs9Fdrx.html",
    tone: "warm",
  },
  {
    id: "c-03",
    audience: "c",
    figure: "3000",
    figureUnit: "元 / 月",
    pain: "非独生子女，一个人能全扣吗？",
    title: "赡养老人专项附加扣除",
    docNo: "《个人所得税专项附加扣除暂行办法》第二十二条",
    effective: "2023-01-01",
    actions: [
      "独生子女每月 3000 元",
      "非独生子女分摊 3000 元额度，每人不超过 1500 元",
      "其他兄弟姐妹未申报，也不能由一人独享全部额度",
    ],
    link: "https://news.qq.com/rain/a/20261130A08WED00",
    tone: "warm",
  },
  {
    id: "c-04",
    audience: "c",
    figure: "12000",
    figureUnit: "元 / 年",
    pain: "存进去能省多少税，算得清吗？",
    title: "个人养老金递延纳税优惠",
    docNo: "财政部 税务总局公告 2022 年第 34 号",
    effective: "2024-12-15 全国推开",
    deadline: "当年 12 月 31 日前缴存",
    actions: [
      "缴费按 12000 元/年上限在综合所得中据实扣除",
      "投资收益暂不征税，领取时统一按 3% 计税",
      "当年未缴存不能跨年补缴，错过即失去当年额度",
    ],
    link: "https://rsj.huizhou.gov.cn/ywzt/shbz/sbtzgg/content/post_5904579.html",
    tone: "warm",
  },
  {
    id: "c-05",
    audience: "c",
    figure: "60–300",
    figureUnit: "% 缴费基数",
    pain: "没单位，社保该怎么交才不亏？",
    title: "灵活就业人员参加企业职工养老保险",
    docNo: "湘政发〔2026〕8 号（各地陆续取消户籍限制）",
    effective: "2026-09-01",
    actions: [
      "全面取消灵活就业人员参保户籍限制",
      "缴费基数在当地基准值 60%–300% 之间自选",
      "当年断缴可在次年 3 月底前补缴，年限不断档",
    ],
    link: "https://news.qq.com/rain/a/20260911A0DO4L00",
    tone: "sage",
  },
  {
    id: "c-06",
    audience: "c",
    figure: "24000",
    figureUnit: "元 / 年 限额",
    pain: "毕业创业，这笔钱你申请了吗？",
    title: "重点群体创业税收扣减",
    docNo: "财政部 税务总局 人社部 农业农村部公告 2023 年第 15 号",
    effective: "2023-01-01",
    deadline: "2027-12-31",
    actions: [
      "每户每年 20000 元限额，各省可上浮 20%（多地执行 24000 元）",
      "依次扣减增值税、城建税、教育费附加、地方教育附加、个税",
      "对象含毕业年度高校毕业生、登记失业半年以上人员、脱贫人口",
    ],
    link: "https://www.gaoping.gov.cn/zwgk/wgk/fwgk/hmhqzcybt/hmzczn/202611/t20261125_2377498.html",
    tone: "sage",
  },
  {
    id: "b-01",
    audience: "b",
    figure: "A / B",
    figureUnit: "级才能退",
    pain: "一条社保欠缴，卡住几百万退税",
    title: "纳税缴费信用管理办法",
    docNo: "国家税务总局公告 2025 年第 12 号",
    effective: "2025-07-01",
    actions: [
      "社保费、非税收入纳入信用评价，分 A/B/M/C/D 五级",
      "三级起评分：100 / 93 / 90 分，扣分改为按月计算",
      "首次按新规的评价结果已于 2026 年 4 月发布",
    ],
    link: "https://www.chinatax.gov.cn/chinatax/n810219/n810724/c5240873/content.html",
    tone: "ink",
  },
  {
    id: "b-02",
    audience: "b",
    figure: "100",
    figureUnit: "% 全额退还",
    pain: "制造业能全退，其他行业只能退六成",
    title: "增值税期末留抵退税分档",
    docNo: "财政部 税务总局公告 2025 年第 7 号",
    effective: "2025-09-01",
    actions: [
      "制造业等四行业按月全额退还",
      "房地产仅退 2019-03-31 后新增留抵的 60%",
      "其他行业 1 亿元以内 60%、超出部分 30%，新增留抵门槛 50 万元",
    ],
    link: "https://shanghai.chinatax.gov.cn/zzzb/zcwj/202508/t477459.html",
    tone: "ink",
  },
  {
    id: "b-03",
    audience: "b",
    figure: "36",
    figureUnit: "个月锁定",
    pain: "选错一次，三年不能改",
    title: "留抵退税的选择锁定与资格时点",
    docNo: "国家税务总局公告 2025 年第 20 号",
    effective: "2025-09-01",
    actions: [
      "以提交《退（抵）税申请表》时的信用级别确定资格",
      "一经选择 36 个月内不得变更",
      "前 36 个月不得有骗税、虚开、两次以上偷税处罚",
    ],
    link: "https://shanxi.chinatax.gov.cn/hdjl/detail/sx-11400-519-54775",
    tone: "ink",
  },
  {
    id: "b-04",
    audience: "b",
    figure: "2027",
    figureUnit: "年 6 月 30 日",
    pain: "认缴期限压不进五年，就要实缴",
    title: "存量公司注册资本五年实缴",
    docNo: "国务院令第 784 号",
    effective: "2024-07-01",
    deadline: "2027-06-30",
    actions: [
      "存量公司须在 2027-06-30 前把剩余认缴期压进 5 年",
      "股份有限公司发起人须全额缴纳股款",
      "明显异常的出资期限，登记机关可要求调整并公示",
    ],
    link: "https://www.gov.cn/gongbao/2024/issue_11466/202407/content_6963173.html",
    tone: "ink",
  },
  {
    id: "b-05",
    audience: "b",
    figure: "90",
    figureUnit: "% 应缴额",
    pain: "工资越高、人越多，残保金越贵",
    title: "残疾人就业保障金分档减缴",
    docNo: "财政部公告 2023 年第 8 号",
    effective: "2023-01-01",
    deadline: "2027-12-31",
    actions: [
      "安排比例 1% 以上未达规定比例，按应缴额 50% 缴纳",
      "比例低于 1%，按 90% 缴纳",
      "在职职工 30 人（含）以下免征；欠缴同样进信用评价",
    ],
    link: "https://szs.mof.gov.cn/zt/mlqd_8464/2013yljfcs/202303/t20230327_3874898.htm",
    tone: "ink",
  },
  {
    id: "b-06",
    audience: "b",
    figure: "2027",
    figureUnit: "年 12 月 31 日",
    pain: "年终奖单独计税，到期就没这选项",
    title: "全年一次性奖金单独计税",
    docNo: "财政部 税务总局公告 2023 年第 30 号",
    effective: "2023-01-01",
    deadline: "2027-12-31",
    actions: [
      "奖金除以 12 确定税率与速算扣除数，单独计税",
      "临界点 36000 / 144000 / 300000 / 420000 / 660000 / 960000 元",
      "多发一元可能多缴数千元，发放方案要精确到元",
    ],
    link: "https://www.gov.cn/zhengce/zhengceku/202308/content_6900595.htm",
    tone: "ink",
  },
];
