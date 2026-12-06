"""税务事件的滚动时间窗。

背景：政策里的资格条件大量是“前 36 个月”“2019-04-01 起”，但旧输入只有
布尔值/次数。结果是十年前的处罚永久阻断，近期事件反而无法按日期判断。
这个模块只做一件事：给定事件账本与申请日，算出“窗口内有没有/有几条”。

刻意不做的事：
- 不猜缺失事件：没有事件日期就回退到旧字段，并在 assumptions 里说明；
- 不把“连续 3 个月”伪装成“累计 3 个月”：连续/累计需要月度状态，
  不是单条事件能表达的，留给后续月度状态账本。
"""

from __future__ import annotations

import calendar
from datetime import date

from engine.models import EnterpriseProfile, TaxEventKind

LOOKBACK_MONTHS = 36
IMMEDIATE_REFUND_CUTOFF = date(2019, 4, 1)


def shift_months(day: date, months: int) -> date:
    """把日期往前/后移动 N 个月，月末自动收敛（2/29 -> 2/28）。"""
    month_index = day.year * 12 + (day.month - 1) - months
    year, month_zero = divmod(month_index, 12)
    month = month_zero + 1
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last_day))


def in_window(event_on: date, as_of: date, months: int = LOOKBACK_MONTHS) -> bool:
    """事件是否落在 [as_of - months, as_of] 内（含边界）。"""
    return shift_months(as_of, months) <= event_on <= as_of


def events_of(profile: EnterpriseProfile, kind: TaxEventKind) -> list[date]:
    return sorted(event.occurred_on for event in profile.events if event.kind == kind)


def has_event_within(
    profile: EnterpriseProfile,
    kind: TaxEventKind,
    as_of: date,
    months: int = LOOKBACK_MONTHS,
) -> bool:
    return any(in_window(day, as_of, months) for day in events_of(profile, kind))


def count_events_within(
    profile: EnterpriseProfile,
    kind: TaxEventKind,
    as_of: date,
    months: int = LOOKBACK_MONTHS,
) -> int:
    return sum(1 for day in events_of(profile, kind) if in_window(day, as_of, months))


def has_event_since(
    profile: EnterpriseProfile,
    kind: TaxEventKind,
    start: date,
    as_of: date,
) -> bool:
    return any(start <= day <= as_of for day in events_of(profile, kind))


def application_date(profile: EnterpriseProfile, fallback: date | None = None) -> date:
    """申请日：优先取事件账本里最近一次申请，否则用传入日期/今天。"""
    applications = [day for day in events_of(profile, TaxEventKind.APPLICATION) if day <= (fallback or date.today())]
    if applications:
        return applications[-1]
    return fallback or date.today()


def establishment_date(profile: EnterpriseProfile) -> date | None:
    """成立日：事件账本里有就用最早一条，否则返回 None 由调用方回退。"""
    dates = events_of(profile, TaxEventKind.ESTABLISHMENT)
    return dates[0] if dates else None


def fraud_in_lookback(profile: EnterpriseProfile, as_of: date, months: int = LOOKBACK_MONTHS) -> bool:
    """前 N 个月是否有骗税/虚开事件；没有事件时回退旧布尔字段。"""
    if events_of(profile, TaxEventKind.FRAUD):
        return has_event_within(profile, TaxEventKind.FRAUD, as_of, months)
    return bool(profile.has_fraud_record)


def penalty_count_in_lookback(
    profile: EnterpriseProfile,
    as_of: date,
    months: int = LOOKBACK_MONTHS,
) -> int:
    """前 N 个月偷税处罚次数；没有事件时回退旧次数字段。"""
    if events_of(profile, TaxEventKind.PENALTY):
        return count_events_within(profile, TaxEventKind.PENALTY, as_of, months)
    return int(profile.tax_penalty_times)


def immediate_refund_since_cutoff(
    profile: EnterpriseProfile,
    as_of: date,
) -> bool:
    """2019-04-01 起是否享受过即征即退；没有事件时回退旧布尔字段。"""
    if events_of(profile, TaxEventKind.IMMEDIATE_REFUND):
        return has_event_since(
            profile,
            TaxEventKind.IMMEDIATE_REFUND,
            IMMEDIATE_REFUND_CUTOFF,
            as_of,
        )
    return bool(profile.enjoyed_immediate_refund)
