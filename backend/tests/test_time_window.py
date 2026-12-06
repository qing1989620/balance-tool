"""税务事件滚动窗口的回归测试。

锁定三件事：
1. “前 36 个月”按申请日回溯，边界含当天；
2. 有事件账本时以事件为准，没有事件时才回退旧布尔/次数字段；
3. 即征即退按 2019-04-01 起算，而不是“有记录就永久阻断”。
"""

from __future__ import annotations

from datetime import date

from engine import time_window as tw
from engine.models import EnterpriseProfile, Industry, TaxEvent, TaxEventKind


def make_profile(**kwargs) -> EnterpriseProfile:
    base = dict(
        name="时间窗测试企业",
        industry=Industry.MANUFACTURING,
        established_years=8,
        start_score_tier="S1",
        excess_input_credit=10_000_000,
        new_excess_credit=10_000_000,
        input_ratio=1.0,
    )
    base.update(kwargs)
    return EnterpriseProfile(**base)


def event(kind: TaxEventKind, day: date) -> TaxEvent:
    return TaxEvent(kind=kind, occurred_on=day)


class TestMonthShift:
    def test_36_months_back(self) -> None:
        assert tw.shift_months(date(2026, 12, 6), 36) == date(2023, 12, 6)

    def test_month_end_is_clamped(self) -> None:
        assert tw.shift_months(date(2024, 2, 29), 12) == date(2023, 2, 28)

    def test_window_is_inclusive(self) -> None:
        as_of = date(2026, 12, 6)
        assert tw.in_window(date(2023, 12, 6), as_of, 36) is True
        assert tw.in_window(date(2023, 12, 5), as_of, 36) is False
        assert tw.in_window(date(2026, 12, 6), as_of, 36) is True


class TestFraudWindow:
    def test_event_outside_window_does_not_block_even_with_legacy_flag(self) -> None:
        profile = make_profile(
            has_fraud_record=True,
            events=[event(TaxEventKind.FRAUD, date(2020, 1, 1))],
        )
        assert tw.fraud_in_lookback(profile, date(2026, 12, 6)) is False

    def test_event_inside_window_blocks(self) -> None:
        profile = make_profile(events=[event(TaxEventKind.FRAUD, date(2024, 1, 1))])
        assert tw.fraud_in_lookback(profile, date(2026, 12, 6)) is True

    def test_no_events_falls_back_to_legacy_flag(self) -> None:
        assert tw.fraud_in_lookback(make_profile(has_fraud_record=True), date(2026, 12, 6)) is True


class TestPenaltyWindow:
    def test_counts_only_events_inside_window(self) -> None:
        profile = make_profile(
            tax_penalty_times=9,
            events=[
                event(TaxEventKind.PENALTY, date(2020, 1, 1)),
                event(TaxEventKind.PENALTY, date(2024, 1, 1)),
                event(TaxEventKind.PENALTY, date(2024, 6, 1)),
            ],
        )
        assert tw.penalty_count_in_lookback(profile, date(2026, 12, 6)) == 2

    def test_no_events_falls_back_to_legacy_count(self) -> None:
        assert tw.penalty_count_in_lookback(make_profile(tax_penalty_times=3), date(2026, 12, 6)) == 3


class TestImmediateRefund:
    def test_before_2019_cutoff_does_not_block(self) -> None:
        profile = make_profile(
            enjoyed_immediate_refund=True,
            events=[event(TaxEventKind.IMMEDIATE_REFUND, date(2018, 1, 1))],
        )
        assert tw.immediate_refund_since_cutoff(profile, date(2026, 12, 6)) is False

    def test_after_cutoff_blocks(self) -> None:
        profile = make_profile(events=[event(TaxEventKind.IMMEDIATE_REFUND, date(2024, 1, 1))])
        assert tw.immediate_refund_since_cutoff(profile, date(2026, 12, 6)) is True

    def test_no_events_falls_back_to_legacy_flag(self) -> None:
        assert tw.immediate_refund_since_cutoff(
            make_profile(enjoyed_immediate_refund=True), date(2026, 12, 6)
        ) is True


class TestDates:
    def test_application_date_uses_latest_event_not_after_cutoff(self) -> None:
        profile = make_profile(
            events=[
                event(TaxEventKind.APPLICATION, date(2025, 1, 1)),
                event(TaxEventKind.APPLICATION, date(2025, 6, 1)),
            ]
        )
        assert tw.application_date(profile, fallback=date(2024, 12, 31)) == date(2024, 12, 31)
        assert tw.application_date(profile, fallback=date(2026, 1, 1)) == date(2025, 6, 1)

    def test_establishment_date_uses_earliest_event(self) -> None:
        profile = make_profile(
            events=[
                event(TaxEventKind.ESTABLISHMENT, date(2018, 5, 20)),
                event(TaxEventKind.ESTABLISHMENT, date(2020, 1, 1)),
            ]
        )
        assert tw.establishment_date(profile) == date(2018, 5, 20)
