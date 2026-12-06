/**
 * 官网背景大图：税务主题的线稿（折线图 / 分档阶梯 / 报表卷宗）。
 *
 * 参考 bamborder（竹渐）官网的做法：背景不是"一块纹样"，而是**大尺幅的插画**
 * 压在区块两侧、故意出血到屏幕外，再靠遮罩朝内容方向淡出。竹子换成了税务图形：
 * 折线图、分档阶梯、报表纸堆——正好是产品在讲的三件事。
 *
 * 约定：
 *   · 全部内联 SVG，不发请求；线条一律 1px（non-scaling-stroke），放大不失真；
 *   · 颜色只走 CSS 变量 --d-line / --d-line-2 / --d-accent，由所在 band 决定深浅；
 *   · 只有线条和极淡的渐变填充，不画文字（避免字体依赖与"假数据"观感）。
 */
import { useId } from "react";
import type { ReactNode } from "react";

/** 装饰舞台：绝对定位铺满所在 band，两层同图不同速，制造远近纵深。 */
export function DecorStage({
  children,
  className = "",
  blend = "normal",
}: {
  children: ReactNode;
  className?: string;
  blend?: "normal" | "screen" | "multiply";
}) {
  return (
    <div className={`decor-stage ${className}`.trim()} aria-hidden="true" style={{ ["--d-blend" as string]: blend }}>
      <div className="decor-layer decor-layer--far" data-decor="96">
        {children}
      </div>
      <div className="decor-layer decor-layer--mid" data-decor="34">
        {children}
      </div>
    </div>
  );
}

/** 折线图：三条走势 + 数据点 + 门槛虚线 + 柱状基座。宽幅，适合铺在区块底部。 */
export function ChartRise({ className = "" }: { className?: string }) {
  // DecorStage 会把同一张图渲染两遍（远层 / 近层），渐变 id 必须每份都不同，
  // 否则文档里出现重复 id，fill="url(#...)" 会认到另一层那一份。
  const gid = `decor-area-${useId().replace(/:/g, "")}`;
  const A = [
    [40, 258], [150, 236], [260, 246], [370, 202], [480, 211],
    [590, 164], [700, 147], [810, 108], [920, 93], [1030, 58], [1140, 40],
  ];
  const B = [
    [40, 284], [150, 274], [260, 280], [370, 255], [480, 261],
    [590, 232], [700, 222], [810, 200], [920, 192], [1030, 172], [1140, 162],
  ];
  const C = [[40, 294], [260, 288], [480, 279], [700, 266], [920, 248], [1140, 234]];
  const bars = [16, 28, 22, 40, 32, 48, 42, 60, 52, 68];

  const line = (pts: number[][]) => pts.map(([x, y]) => `${x},${y}`).join(" ");
  const area = `${line(A)} 1140,300 40,300`;

  return (
    <svg className={`decor-art ${className}`.trim()} viewBox="0 0 1200 360" fill="none" preserveAspectRatio="xMidYMax meet">
      {/* 横向网格 */}
      <g stroke="var(--d-line-3)" strokeWidth="1">
        <path d="M40 300H1160M40 225H1160M40 150H1160M40 75H1160" />
      </g>

      {/* 柱状基座 */}
      <g fill="var(--d-line-3)">
        {bars.map((h, i) => (
          <rect key={i} x={60 + i * 108} y={300 - h} width="26" height={h} />
        ))}
      </g>

      {/* 面积 */}
      <path d={`M${area}Z`} fill={`url(#${gid})`} />

      {/* 走势线 */}
      <polyline points={line(C)} stroke="var(--d-line-3)" strokeWidth="1" />
      <polyline points={line(B)} stroke="var(--d-line-2)" strokeWidth="1" strokeDasharray="5 7" />
      <polyline points={line(A)} stroke="var(--d-accent)" strokeWidth="1.6" strokeLinejoin="round" />

      {/* 数据点 */}
      <g stroke="var(--d-accent)" strokeWidth="1.2">
        {A.map(([x, y], i) => (
          <circle key={i} cx={x} cy={y} r={i === 7 ? 4.4 : 2.8} fill={i === 7 ? "var(--d-accent)" : "none"} />
        ))}
      </g>

      {/* 门槛虚线 + 标记 */}
      <path d="M810 300V108" stroke="var(--d-line-2)" strokeWidth="1" strokeDasharray="3 6" />
      <path d="M810 108H1160" stroke="var(--d-line-2)" strokeWidth="1" strokeDasharray="3 6" />
      <path d="M810 96l7 7-7 7-7-7z" stroke="var(--d-accent)" strokeWidth="1.2" />

      {/* 基线与刻度 */}
      <path d="M40 300H1160" stroke="var(--d-line)" strokeWidth="1.2" />
      <g stroke="var(--d-line-2)" strokeWidth="1">
        {Array.from({ length: 11 }, (_, i) => (
          <path key={i} d={`M${40 + i * 112} 300v7`} />
        ))}
      </g>
      <path d="M40 300V40" stroke="var(--d-line)" strokeWidth="1.2" />

      <defs>
        <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--d-accent)" stopOpacity="0.16" />
          <stop offset="100%" stopColor="var(--d-accent)" stopOpacity="0" />
        </linearGradient>
      </defs>
    </svg>
  );
}

/** 分档阶梯（横版）：四级台阶 + 门槛虚线 + 剖面斜线，对应"70 分门槛 / 分档退税"。
 *  画成横版而不是竖版，是因为浅色区的空白在标题右侧那一条横带里，
 *  竖版插画放进去只能露出一条竖直的纸边，读不出"台阶"这层意思。 */
export function TierSteps({ className = "" }: { className?: string }) {
  const steps = [
    [40, 330],
    [230, 262],
    [420, 194],
    [610, 126],
    [800, 58],
  ];
  const risers = [
    [230, 330, 262],
    [420, 262, 194],
    [610, 194, 126],
    [800, 126, 58],
  ];

  return (
    <svg className={`decor-art ${className}`.trim()} viewBox="0 0 960 400" fill="none" preserveAspectRatio="xMidYMax meet">
      {/* 台阶轮廓：踏面水平 + 踢面竖直，硬边，跟首屏的平滑折线区分开 */}
      <path
        d="M40 330H230V262H420V194H610V126H800V58H940"
        stroke="var(--d-accent)"
        strokeWidth="1.6"
        strokeLinejoin="miter"
      />
      <path d="M40 352H246V284H436V216H626V148H816V80H940" stroke="var(--d-line-2)" strokeWidth="1" />

      {/* 踢面剖面斜线 */}
      <g stroke="var(--d-line-3)" strokeWidth="1">
        {risers.map(([x, yTop, yBot], i) => (
          <g key={i}>
            {Array.from({ length: 4 }, (_, k) => (
              <path key={k} d={`M${x - 34 + k * 10} ${yBot}l-14 -18`} transform={`translate(0 ${(yTop - yBot) * (k / 4)})`} />
            ))}
          </g>
        ))}
      </g>

      {/* 门槛虚线：70 分那条横线 */}
      <path d="M40 194H940" stroke="var(--d-line-2)" strokeWidth="1" strokeDasharray="4 8" />
      <path d="M420 186l8 8-8 8-8-8z" stroke="var(--d-accent)" strokeWidth="1.2" />

      {/* 踏面端点方块 */}
      <g stroke="var(--d-accent)" strokeWidth="1.2">
        {steps.slice(1).map(([x, y], i) => (
          <rect key={i} x={x - 5} y={y - 5} width="10" height="10" />
        ))}
      </g>

      {/* 竖向参考线 + 基线 */}
      <g stroke="var(--d-line-3)" strokeWidth="1">
        <path d="M230 262V352M420 194V352M610 126V352M800 58V352" />
      </g>
      <path d="M40 352H940" stroke="var(--d-line)" strokeWidth="1.2" />
    </svg>
  );
}

/** 报表账页（横版）：右侧出血的账页 + 行线 + 金额条 + 骑缝方块 + 角落的章。 */
export function LedgerPage({ className = "" }: { className?: string }) {
  const rows = [0, 1, 2, 3, 4, 5, 6];
  const bars = [86, 132, 104, 168, 122, 148, 96];

  return (
    <svg className={`decor-art ${className}`.trim()} viewBox="0 0 960 380" fill="none" preserveAspectRatio="xMidYMax meet">
      {/* 后面两张纸的边缘（只露一条，给"卷宗"的厚度） */}
      <g stroke="var(--d-line-3)" strokeWidth="1">
        <path d="M168 30V10H960" />
        <path d="M188 46V26H960" />
      </g>

      {/* 账页本体：轮廓和抬头线走主色，纸上要"看得出这是一张纸"，
          光靠 --d-line-3 的行线在纸白底上会被自带的点阵纹样吃掉 */}
      <path d="M120 62H960V350H120Z" stroke="var(--d-accent)" strokeWidth="1.2" />
      {/* 抬头横线 + 分栏竖线 */}
      <path d="M156 116H924" stroke="var(--d-accent)" strokeWidth="1.4" />
      <path d="M560 116V318M760 116V318" stroke="var(--d-line-3)" strokeWidth="1" />

      {/* 逐行账目：行线 + 左侧金额条 */}
      <g stroke="var(--d-line-2)" strokeWidth="1">
        {rows.map((r) => (
          <path key={r} d={`M156 ${148 + r * 28}H924`} />
        ))}
      </g>
      {/* 合计行的粗线：没有它整张纸像"横格本"，有了才像报表 */}
      <path d="M156 318H924" stroke="var(--d-accent)" strokeWidth="1.6" />
      <g fill="var(--d-line-3)">
        {bars.map((w, i) => (
          <rect key={i} x={156} y={138 + i * 28} width={w} height={4} rx="2" />
        ))}
      </g>
      {/* 金额列的刻度短线 */}
      <g stroke="var(--d-line-2)" strokeWidth="1">
        {rows.slice(0, 6).map((r) => (
          <path key={r} d={`M790 ${138 + r * 28}h${40 + (r % 3) * 26}`} />
        ))}
      </g>

      {/* 左下角的骑缝方块 */}
      <g fill="var(--d-line-3)">
        {[0, 1, 2, 3, 4].map((k) => (
          <rect key={k} x={132} y={140 + k * 34} width="6" height="6" />
        ))}
      </g>

      {/* 盖章：外圈 + 内虚圈 + 十字 */}
      <g stroke="var(--d-accent)" strokeWidth="1.2">
        <circle cx="640" cy="256" r="46" />
        <circle cx="640" cy="256" r="32" strokeDasharray="2 5" />
        <path d="M620 256h40M640 236v40" />
      </g>

      {/* 底部基线 */}
      <path d="M120 350H960" stroke="var(--d-line)" strokeWidth="1.2" />
    </svg>
  );
}
