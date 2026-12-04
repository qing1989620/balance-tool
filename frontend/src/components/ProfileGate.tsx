/**
 * 建档引导页。
 *
 * 新账号的档案是全空的，此时任何测算都没有意义——如果直接渲染，
 * 用户看到的是「别人的数字」。所以业务页面前加一道门：
 * 要么去填写，要么显式载入示例数据（并明确标注这是示例）。
 */
import { Reveal } from "../motion";

export default function ProfileGate({
  onFill,
  onDemo,
}: {
  onFill: () => void;
  onDemo: () => void;
}) {
  return (
    <div className="gate-page">
      <Reveal>
        <div className="card gate-card">
          <div className="gate-badge">尚未建档</div>
          <h2>先填几个数，才谈得上推演</h2>
          <p className="muted">
            你现在还没有填写任何企业信息。信用得分、退税资格、三条路径的净现金流都依赖
            行业、经营年限、扣分项、留抵税额这几个字段——空档案算出来的数字没有意义，
            所以我们不展示任何结果。
          </p>

          <div className="gate-facts">
            <div>
              <strong>4 项</strong>
              <span>最少必填：行业、年限、起评分档、新增留抵</span>
            </div>
            <div>
              <strong>约 2 分钟</strong>
              <span>填完立即出结果，可随时改</span>
            </div>
            <div>
              <strong>不采集</strong>
              <span>不需要企业名称、税号、任何真实涉税数据</span>
            </div>
          </div>

          <div className="gate-actions">
            <button className="btn-primary" onClick={onFill}>
              去填写企业信息
            </button>
            <button className="btn-ghost" onClick={onDemo}>
              载入示例数据看看效果
            </button>
          </div>

          <p className="gate-note">
            示例数据是虚构的「示例制造企业」，仅用于演示，可随时清空重填。
          </p>
        </div>
      </Reveal>
    </div>
  );
}
