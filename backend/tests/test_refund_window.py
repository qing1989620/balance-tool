"""退税资格的时间窗口回归测试。

旧实现把“前 36 个月”“2019-04-01 起”压成布尔值，导致时间口径无法表达。
现在用事件账本 + as_of 计算；没有事件时仍回退旧字段。
"""

from __future__ import annotations

from datetime import date

from engine import refund
from engine.models import (
    CreditGrade,
    EnterpriseProfile,
    Industry,
    TaxEvent,
    TaxEventKind,
)


def make_profile(**kwargs) -> EnterpriseProfile:
    base = dict(
        name="退税时间窗测试企业",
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


class TestFraudWindow:
    def test_old_fraud_event_does_not_block(self) -> None:
        profile = make_profile(
            has_fraud_record=True,
            events=[event(TaxEventKind.FRAUD, date(2020, 1, 1))],
        )
        result = refund.evaluate(profile, CreditGrade.A, as_of=date(2026, 12, 6))
        assert result.eligible is True
        assert result.refundable_amount == 10_000_000

    def test_recent_fraud_event_blocks(self) -> None:
        profile = make_profile(events=[event(TaxEventKind.FRAUD, date(2024, 1, 1))])
        result = refund.evaluate(profile, CreditGrade.A, as_of=date(2026, 12, 6))
        assert result.eligible is False
        assert any("骗取" in item for item in result.blocked_reasons)


class TestPenaltyWindow:
    def test_two_penalties_inside_window_block(self) -> None:
        profile = make_profile(
            events=[
                event(TaxEventKind.PENALTY, date(2024, 1, 1)),
                event(TaxEventKind.PENALTY, date(2024, 6, 1)),
            ]
        )
        result = refund.evaluate(profile, CreditGrade.A, as_of=date(2026, 12, 6))
        assert result.eligible is False
        assert any("两次" in item for item in result.blocked_reasons)

    def test_two_penalties_outside_window_do_not_block(self) -> None:
        profile = make_profile(
            events=[
                event(TaxEventKind.PENALTY, date(2020, 1, 1)),
                event(TaxEventKind.PENALTY, date(2021, 1, 1)),
            ]
        )
        result = refund.evaluate(profile, CreditGrade.A, as_of=date(2026, 12, 6))
        assert result.eligible is True


class TestImmediateRefundWindow:
    def test_before_2019_does_not_block(self) -> None:
        profile = make_profile(
            enjoyed_immediate_refund=True,
            events=[event(TaxEventKind.IMMEDIATE_REFUND, date(2018, 1, 1))],
        )
        result = refund.evaluate(profile, CreditGrade.A, as_of=date(2026, 12, 6))
        assert result.eligible is True

    def test_after_2019_blocks(self) -> None:
        profile = make_profile(
            events=[event(TaxEventKind.IMMEDIATE_REFUND, date(2024, 1, 1))]
        )
        result = refund.evaluate(profile, CreditGrade.A, as_of=date(2026, 12, 6))
        assert result.eligible is False
        assert any("即征即退" in item for item in result.blocked_reasons)


class TestApplicationDateMovesWindow:
    def test_same_event_changes_with_application_date(self) -> None:
        profile = make_profile(events=[event(TaxEventKind.FRAUD, date(2024, 1, 1))])

        # 2026-12-06 申请：36 个月窗口回溯到 2023-12-06，事件在窗口内
        inside = refund.evaluate(profile, CreditGrade.A, as_of=date(2026, 12, 6))
        assert inside.eligible is False

        # 2027-02-06 申请：窗口回溯到 2024-02-06，事件已出窗
        outside = refund.evaluate(profile, CreditGrade.A, as_of=date(2027, 2, 6))
        assert outside.eligible is True


class TestLegacyFallback:
    def test_no_events_still_uses_legacy_flags(self) -> None:
        fraud = make_profile(has_fraud_record=True)
        assert refund.evaluate(fraud, CreditGrade.A, as_of=date(2026, 12, 6)).eligible is False

        penalty = make_profile(tax_penalty_times=2)
        assert refund.evaluate(penalty, CreditGrade.A, as_of=date(2026, 12, 6)).eligible is False

        immediate = make_profile(enjoyed_immediate_refund=True)
        assert refund.evaluate(immediate, CreditGrade.A, as_of=date(2026, 12, 6)).eligible is False
