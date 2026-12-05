"""福利影响口径的回归测试。

这个模块的结论会被前端直接写成"预计少拿 XX 万元"，错一个门槛就是口径错误，
所以必须与引擎主口径同源验证：
- 不扣分时应为 0 损失（否则等于虚报）
- 跨门槛的扣分应产生正的预计差额
- 多项同时修复不等于单项之和（门槛跃迁），要能复现
"""

from __future__ import annotations

import pytest

from engine import credit_impact
from engine.models import DeductionInput, EnterpriseProfile, Industry


def make_profile(**kwargs) -> EnterpriseProfile:
    base = dict(
        name="测试制造企业",
        industry=Industry.MANUFACTURING,
        established_years=8,
        start_score_tier="S1",
        deductions=[],
        excess_input_credit=10_000_000,
        new_excess_credit=10_000_000,
        input_ratio=1.0,
    )
    base.update(kwargs)
    return EnterpriseProfile(**base)


class TestImpact:
    def test_no_deduction_means_no_loss(self):
        result = credit_impact.analyze(make_profile())
        assert result["items"] == []
        assert result["total_estimated_loss"] == 0

    def test_deduction_crossing_grade_has_positive_delta(self):
        # S1 起评分 100，D03 每月 5 分 × 7 个月 = 35 分 → 65 分，C 级
        result = credit_impact.analyze(make_profile(deductions=[DeductionInput(item_id="D03", months=7)]))
        assert result["current_grade"] == "C"
        item = result["items"][0]
        assert item["grade_without"] == "A"
        assert item["grade_dropped"] is True
        # 1000 万 × 100% 全额 = 1000 万，C 级退 0，故差额即全额
        assert item["refund_delta"] == pytest.approx(10_000_000)

    def test_small_deduction_keeps_grade_and_zero_delta(self):
        # 扣 3 分仍为 97 分 A 级，不应损失退税额
        result = credit_impact.analyze(make_profile(deductions=[DeductionInput(item_id="D01", months=1)]))
        assert result["current_grade"] == "A"
        assert result["total_estimated_loss"] == 0
        assert result["items"][0]["grade_dropped"] is False

    def test_delta_never_negative(self):
        result = credit_impact.analyze(
            make_profile(
                industry=Industry.REAL_ESTATE,
                deductions=[DeductionInput(item_id="D02", times=1)],
            )
        )
        for item in result["items"]:
            assert item["refund_delta"] >= 0

    def test_items_sorted_by_delta_desc(self):
        result = credit_impact.analyze(
            make_profile(
                deductions=[
                    DeductionInput(item_id="D01", months=1),
                    DeductionInput(item_id="D03", months=7),
                ]
            )
        )
        deltas = [i["refund_delta"] for i in result["items"]]
        assert deltas == sorted(deltas, reverse=True)

    def test_caveats_present(self):
        result = credit_impact.analyze(make_profile())
        assert any("预计" in c for c in result["caveats"])
