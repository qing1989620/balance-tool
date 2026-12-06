"""鲁棒决策的回归测试。

锁定：
1. 默认情景集、三目标（期望 / CVaR / 最小最大后悔）都能算；
2. P10 <= P50 <= P90，CVaR <= 期望，最坏值 <= 期望；
3. 全部“未通过”情景下，鲁棒解应选择不花钱的 P0；
4. 自定义情景权重会归一化。
"""

from __future__ import annotations

from datetime import date

import pytest

from engine import decision_robust
from engine.decision_robust import RobustScenario
from engine.models import DeductionInput, EnterpriseProfile, Industry


def make_profile(**kwargs) -> EnterpriseProfile:
    base = dict(
        name="鲁棒决策测试企业",
        industry=Industry.MANUFACTURING,
        established_years=8,
        start_score_tier="S2",
        deductions=[
            DeductionInput(item_id="D03", months=3),
            DeductionInput(item_id="D01", months=2),
            DeductionInput(item_id="D02", months=2),
        ],
        excess_input_credit=10_000_000,
        new_excess_credit=10_000_000,
        input_ratio=1.0,
        social_insurance_arrears=500_000,
    )
    base.update(kwargs)
    return EnterpriseProfile(**base)


class TestDefaultScenarios:
    def test_three_objectives_are_present(self) -> None:
        result = decision_robust.analyze(make_profile(), as_of=date(2026, 12, 6))
        assert len(result["scenarios"]) == 5
        assert len(result["strategies"]) == 4  # N0 + P0/P1/P2
        assert result["recommended"]["expected"] is not None
        assert result["recommended"]["cvar"] is not None
        assert result["recommended"]["robust"] is not None
        assert result["recommended"]["robust"]["id"] in {"P1", "P2", "N0"}

    def test_metrics_are_ordered(self) -> None:
        result = decision_robust.analyze(make_profile(), as_of=date(2026, 12, 6))
        for strategy in result["strategies"]:
            metrics = strategy["metrics"]
            assert metrics["p10"] <= metrics["p50"] <= metrics["p90"]
            assert metrics["cvar"] <= metrics["expected_net"]
            assert metrics["worst_case_net"] <= metrics["expected_net"]
            assert metrics["max_regret"] >= 0
            assert metrics["expected_regret"] >= 0

    def test_reject_scenario_can_make_worst_case_negative(self) -> None:
        result = decision_robust.analyze(make_profile(), as_of=date(2026, 12, 6))
        p1 = next(item for item in result["strategies"] if item["id"] == "P1")
        assert p1["scenario_nets"]["未通过"] < 0
        assert p1["metrics"]["worst_case_net"] < 0

    def test_default_weights_sum_to_one(self) -> None:
        result = decision_robust.analyze(make_profile(), as_of=date(2026, 12, 6))
        assert sum(item["weight"] for item in result["scenarios"]) == pytest.approx(1.0)

    def test_notes_warn_about_uncalibrated_scenarios(self) -> None:
        result = decision_robust.analyze(make_profile(), as_of=date(2026, 12, 6))
        assert any("不是概率预测" in note for note in result["notes"])


class TestCustomScenarios:
    def test_all_reject_prefers_no_repair(self) -> None:
        result = decision_robust.analyze(
            make_profile(),
            as_of=date(2026, 12, 6),
            scenarios=[RobustScenario("全未通过", 0.0, 0, 1.0)],
        )
        # 全部未通过时应选“不操作”基线 N0，而不是不可执行的 P0
        assert result["recommended"]["expected"]["id"] == "N0"
        assert result["recommended"]["robust"]["id"] == "N0"
        p0 = next(item for item in result["strategies"] if item["id"] == "P0")
        p1 = next(item for item in result["strategies"] if item["id"] == "P1")
        assert p0["metrics"]["expected_net"] == 0
        assert p1["metrics"]["expected_net"] < 0

    def test_half_refund_is_reflected(self) -> None:
        result = decision_robust.analyze(
            make_profile(),
            as_of=date(2026, 12, 6),
            scenarios=[RobustScenario("半额", 0.5, 0, 1.0)],
        )
        p1 = next(item for item in result["strategies"] if item["id"] == "P1")
        # 期望 = 500 万 - 补缴成本 - 资金占用（约 1.3 千）
        assert p1["scenario_nets"]["半额"] == pytest.approx(p1["metrics"]["expected_net"])
        assert 4_490_000 < p1["metrics"]["expected_net"] < 4_500_000

    def test_weights_are_normalised(self) -> None:
        result = decision_robust.analyze(
            make_profile(),
            as_of=date(2026, 12, 6),
            scenarios=[
                RobustScenario("a", 1.0, 0, 3.0),
                RobustScenario("b", 0.5, 30, 1.0),
            ],
        )
        assert [item["weight"] for item in result["scenarios"]] == pytest.approx([0.75, 0.25])
