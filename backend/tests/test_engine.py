"""引擎回归测试。

这些用例是"评测"的最小形态：每次改规则或改代码，都必须重跑，
确保推演结果没有悄然漂移。
"""

from __future__ import annotations

import pytest

from engine import cashflow, credit, individual, refund
from engine.models import CreditGrade, DeductionInput, EnterpriseProfile, Industry


def make_profile(**kwargs) -> EnterpriseProfile:
    base = dict(
        name="测试制造企业",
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


class TestCredit:
    def test_c_level_before_repair(self):
        result = credit.evaluate(make_profile())
        assert result.grade == CreditGrade.C
        assert result.final_score == pytest.approx(58.0)

    def test_b_level_after_social_repair(self):
        p = make_profile()
        p.deductions = [d for d in p.deductions if d.item_id != "D03"]
        result = credit.evaluate(p)
        assert result.grade == CreditGrade.B
        assert result.final_score == pytest.approx(73.0)

    def test_direct_d_forces_lowest(self):
        result = credit.evaluate(make_profile(has_direct_d=True))
        assert result.grade == CreditGrade.D

    def test_non_normal_zero_declaration_blocks_a(self):
        p = make_profile(
            deductions=[],
            zero_declaration_months=6,
            zero_declaration_reason="非正常",
        )
        result = credit.evaluate(p)
        assert result.grade == CreditGrade.B
        assert any("非正常原因" in b for b in result.blocks_a)

    def test_liangdi_zero_declaration_does_not_block_a(self):
        p = make_profile(
            deductions=[],
            zero_declaration_months=6,
            zero_declaration_reason="留抵",
        )
        result = credit.evaluate(p)
        assert result.grade == CreditGrade.A
        assert result.blocks_a == []

    def test_repair_ratio_3_days(self):
        preview = credit.repair_preview(make_profile(), ["D03"], days_elapsed=3)
        assert preview["ratio"] == 1.0
        assert preview["after_score"] > preview["before_score"]


class TestRefund:
    def test_c_grade_blocked(self):
        p = make_profile()
        grade = credit.evaluate(p).grade
        result = refund.evaluate(p, grade)
        assert not result.eligible
        assert result.refundable_amount == 0
        assert any("信用等级" in r for r in result.blocked_reasons)

    def test_manufacturing_full_refund(self):
        p = make_profile()
        grade = CreditGrade.B
        result = refund.evaluate(p, grade)
        assert result.eligible
        assert result.refundable_amount == pytest.approx(10_000_000)

    def test_real_estate_60_percent(self):
        p = make_profile(industry=Industry.REAL_ESTATE)
        result = refund.evaluate(p, CreditGrade.A)
        assert result.eligible
        assert result.refundable_amount == pytest.approx(6_000_000)

    def test_other_industry_tiered(self):
        p = make_profile(industry=Industry.OTHER, new_excess_credit=200_000_000)
        result = refund.evaluate(p, CreditGrade.A)
        expected = 100_000_000 * 0.6 + 100_000_000 * 0.3
        assert result.refundable_amount == pytest.approx(expected)

    def test_below_500k_threshold_blocked(self):
        p = make_profile(new_excess_credit=400_000)
        result = refund.evaluate(p, CreditGrade.A)
        assert not result.eligible
        assert any("50万元" in r for r in result.blocked_reasons)

    def test_trace_steps_are_structured(self):
        result = refund.evaluate(make_profile(), CreditGrade.B)
        assert len(result.trace_steps) >= 6
        assert any(step.label == "可退税额" for step in result.trace_steps)
        assert all(
            step.clause and step.rule_version and step.engine_function
            for step in result.trace_steps
        )


class TestDecision:
    def test_recommends_repair_when_net_positive(self):
        decision = cashflow.simulate(make_profile())
        assert decision.recommended_path_id == "P1"
        best = next(p for p in decision.paths if p.id == "P1")
        assert best.net_cash == pytest.approx(9_500_000)
        assert best.final_grade == CreditGrade.B

    def test_no_feasible_path_when_already_blocked_by_fraud(self):
        decision = cashflow.simulate(make_profile(has_fraud_record=True))
        assert all(not p.feasible for p in decision.paths)
        assert decision.recommended_path_id is None

    def test_paths_are_consistent(self):
        decision = cashflow.simulate(make_profile())
        for path in decision.paths:
            assert path.net_cash == pytest.approx(path.refund - path.cost)


def test_empty_profile_has_no_housing_deduction():
    """新用户什么都没填时，不能凭空多出住房租金扣除。"""
    check = individual.deduction_check({})
    codes = {i.code for i in check.items}
    assert "housing_rent" not in codes
    assert "housing_loan" not in codes
    assert check.total_annual == 0


def test_housing_rent_requires_explicit_flag():
    """只有显式声明租房，才计入住房租金。"""
    check = individual.deduction_check({"has_housing_rent": True, "city_tier": "tier1"})
    rent = next(i for i in check.items if i.code == "housing_rent")
    assert rent.annual == 1500 * 12


def test_housing_loan_takes_priority_over_rent():
    """房贷与租金互斥，同时勾选时以贷款为准。"""
    check = individual.deduction_check({"has_housing_loan": True, "has_housing_rent": True})
    codes = {i.code for i in check.items}
    assert "housing_loan" in codes
    assert "housing_rent" not in codes
