"""信用修复档位测试。

规则库 `credit_rules.json` 的 repair_rules 有 100/80/60/40 四档，
但引擎早期只硬编码了前三档 —— 规则库与服务代码各说一套。
这里锁住"档位由规则库驱动"这条边界。
"""

from __future__ import annotations

import pytest

from engine import credit
from engine.models import DeductionInput, EnterpriseProfile, Industry


def make_profile() -> EnterpriseProfile:
    return EnterpriseProfile(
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


def test_all_ratio_tiers_come_from_rules() -> None:
    """规则库有 4 个带比例的档位，引擎就必须吐出 4 个，不能少。"""
    preview = credit.repair_preview(make_profile(), ["D03"], days_elapsed=3)
    ratios = [t["ratio"] for t in preview["tiers"]]
    assert ratios == [1.0, 0.8, 0.6, 0.4]


def test_day_thresholds_select_expected_tier() -> None:
    """按天数选档：3 日内 100%、30 日内 80%、超 30 日落到 60%（不是 40%）。"""
    cases = {0: 1.0, 3: 1.0, 4: 0.8, 30: 0.8, 31: 0.6, 365: 0.6}
    for days, expected in cases.items():
        preview = credit.repair_preview(make_profile(), ["D03"], days_elapsed=days)
        assert preview["ratio"] == expected, f"days={days}"


def test_lowest_tier_needs_manual_confirmation() -> None:
    """40% 档与 60% 档条件表述相同，必须标记为不自动套用。"""
    preview = credit.repair_preview(make_profile(), ["D03"], days_elapsed=3)
    by_ratio = {t["ratio"]: t for t in preview["tiers"]}
    assert by_ratio[0.4]["auto_apply"] is False
    assert by_ratio[0.6]["auto_apply"] is True
    # 任何一个档位都不该在超期场景里被自动选中
    assert by_ratio[0.4]["applicable"] is False


def test_only_one_tier_marked_applicable() -> None:
    preview = credit.repair_preview(make_profile(), ["D03"], days_elapsed=60)
    applicable = [t for t in preview["tiers"] if t["applicable"]]
    assert len(applicable) == 1
    assert applicable[0]["ratio"] == preview["ratio"]


def test_after_score_decreases_with_ratio() -> None:
    """比例越低修复后得分越低，且都不超过 100。"""
    preview = credit.repair_preview(make_profile(), ["D03"], days_elapsed=3)
    scores = [t["after_score"] for t in preview["tiers"]]
    assert scores == sorted(scores, reverse=True)
    assert all(s <= 100.0 for s in scores)
    assert scores[-1] > preview["before_score"]


def test_no_item_selected_restores_nothing() -> None:
    preview = credit.repair_preview(make_profile(), [], days_elapsed=3)
    assert preview["restored_points"] == 0
    assert preview["after_score"] == pytest.approx(preview["before_score"])


def test_restore_from_raw_score_when_deductions_exceed_start() -> None:
    """扣分超过起评分时，修复必须从 raw_score 加回，不能从截到 0 的 final_score 加回。

    起评分 100，D01 21 个月 = 105 分，D02 2 个月 = 10 分，raw = -15。
    只修 D01：raw -15 + 105 = 90；按 60% 档：raw -15 + 63 = 48。
    """
    profile = make_profile()
    profile.start_score_tier = "S1"
    profile.deductions = [
        DeductionInput(item_id="D01", months=21),
        DeductionInput(item_id="D02", months=2),
    ]
    profile.social_insurance_arrears = 0

    fast = credit.repair_preview(profile, ["D01"], days_elapsed=3)
    assert fast["before_score"] == 0
    assert fast["after_score"] == 90

    slow = credit.repair_preview(profile, ["D01"], days_elapsed=31)
    assert slow["after_score"] == 48
