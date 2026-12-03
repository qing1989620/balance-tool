"""M1 / M3 的回归测试。"""

from __future__ import annotations

import pytest

from engine import pci, policy_funnel

SAMPLE_COMPLEX = """
第一条 纳税人销售货物，应当按照下列规定确定销售额：一、销售额为纳税人发生应税销售行为
收取的全部价款和价外费用，但是不包括收取的销项税额。二、纳税人采取折扣方式销售货物，
如果销售额和折扣额在同一张发票上分别注明的，可按折扣后的销售额征收增值税；如果将折扣额
另开发票的，不论其在财务上如何处理，均不得从销售额中减除。三、纳税人销售货物或者应税劳务
的价格明显偏低并无正当理由的，由主管税务机关核定其销售额。除本条例另有规定外，纳税人
兼营不同税率的货物或者应税劳务，应当分别核算不同税率货物或者应税劳务的销售额；未分别
核算销售额的，从高适用税率。纳税人年应税销售额超过 500 万元 的，应当登记为一般纳税人；
小规模纳税人适用 3% 征收率，一般纳税人适用 13%、9%、6% 三档税率。前款所称价外费用，包括价外向购买方收取的手续费、补贴、
基金、集资费、返还利润、奖励费、违约金、滞纳金、延期付款利息、赔偿金、代收款项、代垫款项。
"""

SAMPLE_SIMPLE = """
本通知自 2026 年 1 月 1 日起施行。各单位要做好宣传工作，确保政策落实到位。
请广大纳税人及时关注税务部门发布的信息。
"""


class TestPCI:
    def test_complex_higher_than_simple(self):
        complex_result = pci.analyze(SAMPLE_COMPLEX)
        simple_result = pci.analyze(SAMPLE_SIMPLE)
        assert complex_result.score > simple_result.score
        assert complex_result.score - simple_result.score > 10

    def test_score_in_range(self):
        result = pci.analyze(SAMPLE_COMPLEX)
        assert 0 <= result.score <= 100
        assert result.level in ("易读", "中等", "复杂", "极复杂")

    def test_metrics_positive(self):
        result = pci.analyze(SAMPLE_COMPLEX)
        assert result.metrics["cond_per_k"] > 0
        assert result.metrics["num_per_k"] > 0
        for key in ("chars", "sentences", "doc_refs", "cross_refs", "numbers", "terms"):
            assert key in result.stats

    def test_empty_text_safe(self):
        result = pci.analyze("")
        assert result.score >= 0
        assert isinstance(result.to_dict()["stats"]["chars"], int)


class TestFunnel:
    def test_all_scenarios_run(self):
        for key, scenario in policy_funnel.SCENARIOS.items():
            result = policy_funnel.simulate(scenario, samples=5000)
            assert result["estimate"]["p10"] <= result["estimate"]["p50"] <= result["estimate"]["p90"]
            assert 0 < result["coverage_p50"] < 100

    def test_monotonic_funnel(self):
        scenario = policy_funnel.SCENARIOS["refund"]
        result = policy_funnel.simulate(scenario, samples=5000)
        remains = [f["remain"] for f in result["funnel"]]
        assert remains == sorted(remains, reverse=True), "漏斗逐层递减"

    def test_seed_is_deterministic(self):
        scenario = policy_funnel.SCENARIOS["refund"]
        a = policy_funnel.simulate(scenario, samples=5000, seed=7)
        b = policy_funnel.simulate(scenario, samples=5000, seed=7)
        assert a["estimate"] == b["estimate"]

    def test_refund_coverage_under_ten_percent(self):
        """留抵退税的覆盖率应当是个位数百分比——这是鸿沟的核心证据。"""
        result = policy_funnel.simulate(policy_funnel.SCENARIOS["refund"], samples=20000)
        assert result["coverage_p50"] < 10


class TestHalstead:
    def test_returns_positive_metrics(self):
        result = pci.halstead(SAMPLE_COMPLEX)
        assert result["volume"] > 0
        assert result["difficulty"] > 0
        assert result["vocabulary"] > 0

    def test_short_text_safe(self):
        result = pci.halstead("无")
        assert result["volume"] == 0.0

    def test_spearman_perfect_positive(self):
        assert pci.spearman([1, 2, 3, 4, 5], [10, 20, 30, 40, 50]) == pytest.approx(1.0)

    def test_spearman_perfect_negative(self):
        assert pci.spearman([1, 2, 3, 4, 5], [50, 40, 30, 20, 10]) == pytest.approx(-1.0)


class TestFunnelCorrelation:
    def test_correlation_widens_interval(self):
        scenario = policy_funnel.SCENARIOS["refund"]
        independent = policy_funnel.simulate(scenario, samples=20000, correlation=0.0)
        correlated = policy_funnel.simulate(scenario, samples=20000, correlation=0.6)
        assert correlated["interval_width"] > independent["interval_width"]

    def test_median_stable_under_correlation(self):
        scenario = policy_funnel.SCENARIOS["refund"]
        a = policy_funnel.simulate(scenario, samples=20000, correlation=0.0)
        b = policy_funnel.simulate(scenario, samples=20000, correlation=0.6)
        rel = abs(a["estimate"]["p50"] - b["estimate"]["p50"]) / a["estimate"]["p50"]
        assert rel < 0.1, "正相关不应显著改变中位数"
