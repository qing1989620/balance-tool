/**
 * 全局免责声明。
 *
 * 放在每个业务页底部而不是埋进"关于"页：判断资格、算金额的地方，
 * 用户最可能截屏转发，声明必须和数字同屏出现。
 */
export default function Disclaimer({ compact = false }: { compact?: boolean }) {
  if (compact) {
    return (
      <p className="app-disclaimer compact">
        以上为参考信息，不代表官方最终结果；金额与时间为预计/估算值，以主管部门审核为准。
      </p>
    );
  }

  return (
    <footer className="app-disclaimer">
      <div className="app-disclaimer-main">
        <strong>参考信息，非官方结论。</strong>
        本页所有资格判断、金额测算与恢复时间均为<strong>预计 / 估算 / 参考</strong>结果，
        依据现行公开政策与确定性规则引擎推算，<strong>不代表税务机关的最终认定</strong>，
        最终结果以相关主管部门的审核为准。
      </div>
      <div className="app-disclaimer-sub">
        请使用脱敏资料。会话及确认字段随账号保存，政策问题可能发送至模型服务。平台未接入电子税务局。
      </div>
    </footer>
  );
}
