"""时点决策模型的回归测试。

两个关键行为必须锁住：
1. 补缴后立即够级 → 最优申请日 = 修复完成日（不是"等加分"）
2. 补缴后仍不够级 → 最优申请日 = 跨级当天，之前全部不可行
"""

from __future__ import annotations

from datetime import date

import pytest

from engine.credit_plan import compare_pay_days, plan
from engine.models import DeductionInput, EnterpriseProfile, Industry, TaxEvent, TaxEventKind


def profile_sufficient() -> EnterpriseProfile:
    """补缴后 73 分 B 级，立即够资格。"""
    return EnterpriseProfile(
        name="补缴即够级",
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


def profile_needs_wait() -> EnterpriseProfile:
    """补缴后 65 分 C 级，需等守信加分跨到 70 分 B 级。"""
    return EnterpriseProfile(
        name="需等待跨级",
        industry=Industry.MANUFACTURING,
        established_years=8,
        start_score_tier="S3",
        deductions=[
            DeductionInput(item_id="D03", months=3),
            DeductionInput(item_id="D01", months=3),
            DeductionInput(item_id="D02", months=2),
        ],
        excess_input_credit=10_000_000,
        new_excess_credit=10_000_000,
        input_ratio=1.0,
        social_insurance_arrears=500_000,
    )


class TestPlan:
    def test_no_arrears_returns_unavailable(self):
        p = profile_sufficient()
        p.social_insurance_arrears = 0
        result = plan(p)
        assert result["available"] is False

    def test_sufficient_repair_apply_immediately(self):
        result = plan(profile_sufficient(), pay_day=0, horizon_days=180)
        assert result["base_grade_after_repair"] == "B"
        # 修复 3 日完成，次日即可申请；等待只会增加资金成本
        assert result["best"]["apply_day"] == 3
        assert result["best"]["grade"] == "B"

    def test_waiting_costs_money_not_gain(self):
        result = plan(profile_sufficient(), pay_day=0, horizon_days=180)
        nets = [p["net"] for p in result["curve"]]
        assert nets[0] == max(nets), "净收益应随等待时间单调下降"
        assert nets[-1] < nets[0]

    def test_need_wait_jumps_at_transition(self):
        result = plan(profile_needs_wait(), pay_day=0, horizon_days=200)
        assert result["base_grade_after_repair"] == "C"
        transitions = result["transitions"]
        assert len(transitions) == 2
        jump_day = transitions[1]["day"]
        assert transitions[1]["grade"] == "B"

        # 跨级前全部不可行，跨级当天起可行
        before = [p for p in result["curve"] if p["apply_day"] < jump_day]
        after = [p for p in result["curve"] if p["apply_day"] >= jump_day]
        assert before and all(not p["eligible"] for p in before)
        assert after and all(p["eligible"] for p in after)
        assert result["best"]["apply_day"] == jump_day

    def test_window_starts_at_transition(self):
        result = plan(profile_needs_wait(), pay_day=0, horizon_days=200)
        assert result["window"] is not None
        assert result["window"]["start_day"] == result["transitions"][1]["day"]

    def test_compare_pay_days_returns_recommendation(self):
        result = compare_pay_days(profile_sufficient(), [0, 30, 60])
        assert len(result["rows"]) == 3
        assert result["recommendation"] is not None
        assert result["recommendation"]["best_net"] == pytest.approx(9_499_753.42, rel=1e-6)

    def test_larger_arrears_make_timing_matter(self):
        """补缴金额越大，早补的资金成本越明显，但仍不该等到加分。"""
        p = profile_sufficient()
        p.social_insurance_arrears = 50_000_000
        p.excess_input_credit = 200_000_000
        p.new_excess_credit = 200_000_000
        result = plan(p, pay_day=0, horizon_days=180)
        assert result["best"]["apply_day"] == 3

    def test_event_aging_changes_eligibility_with_application_date(self):
        """一笔 2024-01-01 的骗税事件，在 2026-12-06 申请时仍在 36 个月窗口内；
        等到 2027-01-02 申请，窗口回溯到 2024-01-02，事件出窗，才恢复资格。
        """
        p = profile_sufficient()
        p.events = [
            TaxEvent(kind=TaxEventKind.FRAUD, occurred_on=date(2024, 1, 1))
        ]
        result = plan(p, pay_day=0, horizon_days=60, as_of=date(2026, 12, 6))

        before = [p for p in result["curve"] if p["application_on"] < "2027-01-02"]
        after = [p for p in result["curve"] if p["application_on"] >= "2027-01-02"]
        assert before and all(not p["eligible"] for p in before)
        assert after and all(p["eligible"] for p in after)
        assert result["best"]["apply_day"] == 27
        assert result["best"]["application_on"] == "2027-01-02"
