/** 票据底纹。保持为静态矢量，缩放时不重绘画布。 */
export default function Engraving() {
  return (
    <svg className="engraving" viewBox="0 0 1440 700" preserveAspectRatio="none" aria-hidden="true">
      <g fill="none" stroke="currentColor" strokeWidth=".75">
        {Array.from({length: 55}, (_, i) => (
          <path key={i} d={`M -30 ${490 + i * 5} C 290 ${805 - i * 5.5} 440 ${392 + i * 6} 780 ${530 + i * 2} S 1100 ${110 + i * 12} 1500 ${124 + 7 * i}`} />
        ))}
      </g>
    </svg>
  );
}
