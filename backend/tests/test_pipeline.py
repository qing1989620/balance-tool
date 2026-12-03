"""数据预处理管道的回归测试。

重点锁住三类容易出错的地方：
1. 中文数字转换（十万 / 两千 / 十三点五）
2. 数值归一化（百分之十三 → 13%）
3. 条款切分与要素抽取的基本行为
"""

from __future__ import annotations

import pytest

from pipelines.extract import clean, cn_to_num, extract, normalize_numbers, split_clauses

SAMPLE = """
第一条 为了规范增值税的征收和缴纳，制定本法。
第二条 增值税税率：纳税人销售货物，税率为百分之十三；销售交通运输服务，税率为百分之九。
第三条 小规模纳税人标准为年应征增值税销售额五百万元以下，征收率为百分之三。
第四条 本决定自2026年1月1日起施行，有效期至2027年12月31日。
"""


class TestCnNumber:
    @pytest.mark.parametrize(
        "text,expected",
        [
            ("三", 3), ("十", 10), ("十三", 13), ("二十", 20),
            ("一百", 100), ("一百二十", 120), ("两千", 2000),
            ("十万", 100000), ("一万二千", 12000), ("二十万", 200000),
            ("十三点五", 13.5),
        ],
    )
    def test_values(self, text: str, expected: float):
        assert cn_to_num(text) == pytest.approx(expected)

    def test_empty(self):
        assert cn_to_num("") == 0


class TestNormalize:
    def test_percent(self):
        assert normalize_numbers("税率为百分之十三") == "税率为13%"

    def test_decimal_percent(self):
        assert normalize_numbers("按百分之十三点五计算") == "按13.5%计算"

    def test_amount_keeps_unit(self):
        assert normalize_numbers("上限一万元") == "上限1万元"
        assert normalize_numbers("补助两千元") == "补助2000元"

    def test_does_not_touch_arabic(self):
        assert normalize_numbers("税率13%") == "税率13%"


class TestClauses:
    def test_split_by_article(self):
        clauses = split_clauses(SAMPLE)
        assert len(clauses) == 4
        assert clauses[0].no == "第一条"
        assert "规范增值税" in clauses[0].text


class TestExtract:
    def test_elements_found(self):
        result = extract(SAMPLE)
        kinds = {e.kind for e in result.elements}
        assert "ratio" in kinds
        assert "amount" in kinds
        assert "effective" in kinds

    def test_ratios_normalized(self):
        result = extract(SAMPLE)
        values = {e.value for e in result.by_kind("ratio")}
        assert "13%" in values
        assert "9%" in values
        assert "3%" in values

    def test_effective_date(self):
        result = extract(SAMPLE)
        dates = {e.value for e in result.by_kind("effective")}
        assert any("2026年1月1日" in d for d in dates)

    def test_noise_removed(self):
        noisy = "扫一扫分享到微信\n" + SAMPLE + "\n责任编辑：张三"
        result = extract(noisy)
        assert "扫一扫" not in result.clauses[0].text
        assert "责任编辑" not in "".join(c.text for c in result.clauses)

    def test_empty_text_safe(self):
        result = extract("")
        assert result.stats["chars"] == 0
        assert isinstance(result.stats["completeness"], float)


class TestClean:
    def test_fullwidth_digits(self):
        assert "13%" in clean("税率１３％")

    def test_collapses_blank_lines(self):
        out = clean("a\n\n\n\nb")
        assert "\n\n\n" not in out
