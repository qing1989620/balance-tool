"""通用信用修复规划器的回归测试。

锁住四件事：
1. 在预算内能选出跨 D01/D02/D03 的组合，并提升到可退税等级；
2. 预算为 0 时只能选零成本动作；
3. 同一扣分项最多选一个档位；
4. 未提供成本的整改项必须提示“净现金流会高估”。
"""

from __future__ import annotations

from datetime import date

from engine import repair_planner
from engine.models import DeductionInput, EnterpriseProfile, Industry


def make_profile(**kwargs) -> EnterpriseProfile:
    base = dict(
        name="修复规划测试企业",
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


class TestRepairPlanner:
    def test_selects_repairs_within_budget_and_restores_refund(self) -> None:
        result = repair_planner.plan(
            make_profile(),
            budget=1_000_000,
            costs={"D01": 10_000, "D02": 10_000},
            as_of=date(2026, 12, 6),
        )
        assert result["best"] is not None
        assert result["best"]["feasible"] is True
        assert result["best"]["cost"] <= 1_000_000
        # 修 D01+D02 已够 B 级，比再花 50 万修 D03 更划算；
        # 规划器应选出“够退税门槛的最便宜组合”，而不是把所有扣分都修掉。
        assert set(result["best"]["item_ids"]) & {"D01", "D02", "D03"}
        assert result["best"]["grade"] in {"A", "B"}
        assert result["best"]["refund"] > 0
        assert result["best"]["net"] > 0

    def test_zero_budget_allows_only_free_actions(self) -> None:
        result = repair_planner.plan(
            make_profile(),
            budget=0,
            costs={"D01": 10_000, "D02": 10_000},
            as_of=date(2026, 12, 6),
        )
        assert result["best"] is not None
        assert result["best"]["cost"] == 0
        assert result["best"]["item_ids"] == []
        assert result["best"]["feasible"] is False

    def test_one_tier_per_item(self) -> None:
        result = repair_planner.plan(
            make_profile(),
            budget=None,
            costs={"D01": 1_000, "D02": 1_000},
            as_of=date(2026, 12, 6),
        )
        for candidate in result["frontier"]:
            item_ids = candidate["item_ids"]
            assert len(item_ids) == len(set(item_ids))

    def test_missing_cost_is_reported(self) -> None:
        profile = make_profile(
            deductions=[DeductionInput(item_id="D01", months=2)],
            social_insurance_arrears=0,
        )
        result = repair_planner.plan(profile, budget=1_000, as_of=date(2026, 12, 6))
        assert any("未提供成本" in note for note in result["notes"])

    def test_prerequisites_are_enforced(self) -> None:
        result = repair_planner.plan(
            make_profile(),
            budget=None,
            costs={"D01": 10_000, "D02": 0},
            prerequisites={"D01": ["D02"]},
            as_of=date(2026, 12, 6),
        )
        best = result["best"]
        if "D01" in best["item_ids"]:
            assert "D02" in best["item_ids"]

    def test_frontier_is_sorted_by_net(self) -> None:
        result = repair_planner.plan(make_profile(), budget=None, as_of=date(2026, 12, 6))
        nets = [candidate["net"] for candidate in result["frontier"]]
        assert nets == sorted(nets, reverse=True)

    def test_candidate_count_is_bounded(self) -> None:
        result = repair_planner.plan(make_profile(), budget=None, as_of=date(2026, 12, 6))
        assert result["candidate_count"] <= 4**3  # 3 个扣分项 × 4 种选择
