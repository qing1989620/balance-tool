"""M3 贝叶斯分层漏斗回归测试。

锁定：
1. Beta 先验由区间拟合，均值/集中度合理；
2. 分层 Monte Carlo 输出 P10 <= P50 <= P90，且种子可复现；
3. 先验敏感性输出三档且可判断稳定性；
4. 未知场景抛 KeyError，API 能转 404。
"""

from __future__ import annotations

import pytest

from engine import policy_funnel_bayes as bayes
from engine.policy_funnel import SCENARIOS


class TestBetaPrior:
    def test_interval_midpoint_and_positive_kappa(self) -> None:
        prior = bayes.beta_prior(0.2, 0.4)
        assert prior.mean == pytest.approx(0.3)
        assert prior.kappa > 0
        assert prior.alpha > 0 and prior.beta > 0
        assert prior.to_dict()["mean"] == 0.3

    def test_reversed_interval_is_normalised(self) -> None:
        prior = bayes.beta_prior(0.8, 0.2)
        assert prior.low <= prior.high
        assert 0 < prior.mean < 1


class TestSimulate:
    def test_estimate_ordering_and_layers(self) -> None:
        result = bayes.simulate(SCENARIOS["refund"], samples=5000, seed=7)
        assert result["model"] == "hierarchical-beta"
        assert result["layers"] and len(result["layers"]) == 4
        assert result["estimate"]["p10"] <= result["estimate"]["p50"] <= result["estimate"]["p90"]
        assert 0 < result["coverage_p50"] < 100
        assert result["interval_width"] >= 0

    def test_seed_is_deterministic(self) -> None:
        a = bayes.simulate(SCENARIOS["refund"], samples=3000, seed=11)
        b = bayes.simulate(SCENARIOS["refund"], samples=3000, seed=11)
        assert a["estimate"] == b["estimate"]
        assert a["interval_width"] == b["interval_width"]

    def test_prior_predictive_coverage_is_plausible(self) -> None:
        result = bayes.simulate(SCENARIOS["refund"], samples=5000, seed=7)
        for layer in result["layers"]:
            assert 0.7 <= layer["posterior"]["prior_predictive_coverage"] <= 1.0

    def test_notes_are_explicit_about_no_observed_counts(self) -> None:
        result = bayes.simulate(SCENARIOS["refund"], samples=3000, seed=7)
        assert any("不是从真实分层计数" in note for note in result["notes"])


class TestSensitivity:
    def test_three_spreads(self) -> None:
        result = bayes.prior_sensitivity(SCENARIOS["refund"], samples=3000, seed=7)
        assert len(result["rows"]) == 3
        assert result["p50_range"][0] <= result["p50_range"][1]
        assert isinstance(result["stable"], bool)

    def test_analyze_includes_sensitivity(self) -> None:
        result = bayes.analyze("refund", samples=3000, seed=7, sensitivity=True)
        assert "sensitivity" in result
        assert result["sensitivity"]["scenario"] == "refund"

    def test_unknown_scenario_raises(self) -> None:
        with pytest.raises(KeyError):
            bayes.analyze("not-a-scenario", samples=1000)
