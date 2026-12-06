"""注册资本实缴倒计时的边界测试。

存量公司与新设公司的截止日不是同一个：
- 2024-06-30 前：2027-06-30 前把剩余认缴期限调整到 5 年内；
- 2024-07-01 后：自成立之日起 5 年内缴足。

接口只有成立年份时，必须明确返回“估算/歧义”，不能把 2027-06-30
当成所有企业的实缴日。
"""

from __future__ import annotations

from datetime import date

from engine import employer


def test_existing_company_uses_transition_deadline() -> None:
    result = employer.capital_deadline(
        registered_capital=10_000_000,
        paid_in=2_000_000,
        established_year=2018,
        as_of=date(2026, 12, 6),
    )
    assert result["deadline"] == "2027-06-30"
    assert result["deadline_kind"] == "adjust_existing_period"
    assert result["ambiguous"] is False
    assert result["days_left"] == (date(2027, 6, 30) - date(2026, 12, 6)).days


def test_new_company_deadline_is_five_years_from_establishment() -> None:
    result = employer.capital_deadline(
        registered_capital=10_000_000,
        paid_in=0,
        established_year=2025,
        as_of=date(2026, 12, 6),
    )
    assert result["deadline"] == "2030-01-01"
    assert result["deadline_kind"] == "pay_in"
    assert result["deadline_range"] == ["2030-01-01", "2030-12-31"]
    assert result["ambiguous"] is True
    assert result["established_before_cutoff"] is False


def test_2024_is_ambiguous_because_month_is_unknown() -> None:
    result = employer.capital_deadline(
        registered_capital=10_000_000,
        paid_in=0,
        established_year=2024,
        as_of=date(2026, 12, 6),
    )
    assert result["deadline"] == "2027-06-30"
    assert result["deadline_kind"] == "ambiguous"
    assert result["ambiguous"] is True
    assert result["deadline_range"][0] == "2027-06-30"
    assert result["deadline_range"][1] == "2029-12-31"


def test_missing_establishment_year_is_explicitly_an_assumption() -> None:
    result = employer.capital_deadline(
        registered_capital=10_000_000,
        paid_in=0,
        established_year=None,
        as_of=date(2026, 12, 6),
    )
    assert result["ambiguous"] is True
    assert "未提供成立年份" in result["assumption"]


def test_exact_establishment_date_before_cutoff_uses_transition_deadline() -> None:
    result = employer.capital_deadline(
        registered_capital=10_000_000,
        paid_in=0,
        established_on=date(2024, 6, 30),
        as_of=date(2026, 12, 6),
    )
    assert result["deadline"] == "2027-06-30"
    assert result["deadline_kind"] == "adjust_existing_period"
    assert result["ambiguous"] is False
    assert result["established_before_cutoff"] is True


def test_exact_establishment_date_after_cutoff_uses_five_year_deadline() -> None:
    result = employer.capital_deadline(
        registered_capital=10_000_000,
        paid_in=0,
        established_on=date(2024, 7, 1),
        as_of=date(2026, 12, 6),
    )
    assert result["deadline"] == "2029-07-01"
    assert result["deadline_kind"] == "pay_in"
    assert result["ambiguous"] is False
    assert result["established_before_cutoff"] is False


def test_leap_day_establishment_is_clamped() -> None:
    # 2024-02-29 在切点之前，属于存量公司，不能拿来测“新设 +5 年”；
    # 用 2028-02-29 测闰日收敛到 2033-02-28。
    result = employer.capital_deadline(
        registered_capital=10_000_000,
        paid_in=0,
        established_on=date(2028, 2, 29),
        as_of=date(2026, 12, 6),
    )
    assert result["deadline"] == "2033-02-28"
