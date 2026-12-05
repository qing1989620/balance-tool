"""OCR 文字 → 字段建议 的解析口径测试。

票据上的数字错一位，整套测算就失真，所以解析必须固定成用例：
金额单位换算、标签/数值分行、比例归一、不串行取值。
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from engine import ocr_parse


def test_amount_with_thousand_separator() -> None:
    text = "期末留抵税额 1,260,000.00"
    r = ocr_parse.parse(text)
    f = r["fields"][0]
    assert f["field"] == "excess_input_credit"
    assert f["value"] == 1_260_000.0


def test_amount_in_wan_is_scaled() -> None:
    r = ocr_parse.parse("新增留抵税额 126万元")
    f = r["fields"][0]
    assert f["field"] == "new_excess_credit"
    assert f["value"] == 1_260_000.0


def test_new_excess_has_priority_over_generic() -> None:
    """同一行同时出现"新增留抵税额"与"留抵税额"时，不能被截成后者。"""
    r = ocr_parse.parse("新增留抵税额 500,000.00 元（上期留抵税额 800,000.00 元）")
    fields = {f["field"]: f["value"] for f in r["fields"]}
    assert fields["new_excess_credit"] == 500_000.0
    assert fields["excess_input_credit"] == 800_000.0


def test_label_and_value_on_next_line() -> None:
    r = ocr_parse.parse("社保费欠缴金额\n42,000.00")
    f = r["fields"][0]
    assert f["field"] == "social_insurance_arrears"
    assert f["value"] == 42_000.0
    assert f["confidence"] == "medium"


def test_ratio_normalized() -> None:
    r = ocr_parse.parse("进项构成比例 92.5%")
    f = r["fields"][0]
    assert f["field"] == "input_ratio"
    assert abs(float(f["value"]) - 0.925) < 1e-9


def test_established_years_from_date() -> None:
    r = ocr_parse.parse("成立日期：2018-05-20", today=date(2026, 12, 6))
    f = r["fields"][0]
    assert f["field"] == "established_years"
    assert f["value"] == 8


def test_industry_hint() -> None:
    r = ocr_parse.parse("某某精密制造有限公司 增值税纳税申报表")
    assert r["industry_hint"]["value"] == "制造业"


def test_no_number_means_no_suggestion() -> None:
    """只有标签没有数值时必须返回空，不能自己补一个"常见值"。"""
    r = ocr_parse.parse("期末留抵税额：待填报")
    assert r["suggest_count"] == 0


def test_sample_ticket_end_to_end() -> None:
    """整张示例票据的端到端解析。

    示例文本放在 tests/fixtures 下，只作为测试夹具存在 —— 生产代码里
    没有任何"假票据"常量，避免上线后被当成真实识别结果。
    """
    sample = (Path(__file__).parent / "fixtures" / "ocr_sample_ticket.txt").read_text("utf-8")

    r = ocr_parse.parse(sample, today=date(2026, 12, 6))
    fields = {f["field"]: f["value"] for f in r["fields"]}
    assert fields["excess_input_credit"] == 1_260_000.0
    assert fields["social_insurance_arrears"] == 42_000.0
    assert fields["name"].startswith("某某制造")


def test_mock_driver_retired() -> None:
    """旧配置里的 OCR_PROVIDER=mock 必须按"未开通"处理，不能返回任何虚构文本。"""
    from app.core import ocr
    from app.core.config import settings

    original = settings.ocr_provider
    try:
        settings.ocr_provider = "mock"
        assert ocr.provider() == "none"
        assert ocr.enabled() is False
        assert not hasattr(ocr, "MOCK_TEXT")
    finally:
        settings.ocr_provider = original
