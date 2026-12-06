"""家庭联合优化的回归测试。

锁定：
1. 共享扣除会从低边际税率成员转向高边际税率成员；
2. 房贷/租金互斥，只由一方申报；
3. 年终奖单独/并入会被比较；
4. 单人家庭不产生虚假“分摊节省”。
"""

from __future__ import annotations

import pytest

from engine import household


def two_members(**kwargs) -> household.HouseholdInput:
    base = dict(
        members=[
            household.HouseholdMember(
                name="A",
                annual_income=100_000,
                has_housing_loan=True,
                education_level="degree",
            ),
            household.HouseholdMember(
                name="B",
                annual_income=300_000,
                has_housing_rent=True,
                education_level="certificate",
            ),
        ],
        children_count=1,
        student_count=1,
        elderly_count=1,
        is_only_child=False,
        city_tier="tier1",
        bonus=100_000,
        bonus_owner=0,
    )
    base.update(kwargs)
    return household.HouseholdInput(**base)


class TestHouseholdOptimize:
    def test_shared_deductions_move_to_higher_bracket(self) -> None:
        result = household.optimize(two_members())
        assert result["savings"] > 0
        assert result["optimized"]["total_tax"] <= result["baseline"]["total_tax"]
        targets = {row["to"] for row in result["optimized"]["allocation"]}
        assert "B" in targets or "双方各 50%" in targets

    def test_housing_is_mutually_exclusive(self) -> None:
        result = household.optimize(two_members())
        keys = [row["key"] for row in result["optimized"]["allocation"]]
        assert ("housing_loan" in keys) != ("housing_rent" in keys)

    def test_bonus_mode_is_optimized(self) -> None:
        result = household.optimize(two_members())
        assert result["optimized"]["bonus_mode"] in {"merged", "separate"}

    def test_single_member_has_zero_savings(self) -> None:
        single = household.HouseholdInput(
            members=[
                household.HouseholdMember(
                    name="独自",
                    annual_income=200_000,
                    has_housing_loan=True,
                )
            ],
            children_count=1,
            bonus=0,
        )
        result = household.optimize(single)
        assert result["savings"] == 0
        assert len(result["optimized"]["members"]) == 1
        assert all(row["to"] == "独自" for row in result["optimized"]["allocation"])

    def test_no_shared_no_housing_matches_individual_tax(self) -> None:
        payload = household.HouseholdInput(
            members=[household.HouseholdMember(name="A", annual_income=200_000)]
        )
        result = household.optimize(payload)
        from engine import individual

        expected = individual.tax_liability(max(0.0, 200_000 - individual.BASIC))[0]
        assert result["optimized"]["total_tax"] == pytest.approx(round(expected, 2))

    def test_deterministic(self) -> None:
        a = household.optimize(two_members())
        b = household.optimize(two_members())
        assert a["optimized"]["total_tax"] == b["optimized"]["total_tax"]
        assert a["optimized"]["allocation"] == b["optimized"]["allocation"]

    def test_bonus_owner_must_exist(self) -> None:
        with pytest.raises(ValueError):
            household.HouseholdInput(
                members=[household.HouseholdMember(name="A")],
                bonus_owner=1,
            )
