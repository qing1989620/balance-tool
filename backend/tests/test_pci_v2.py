"""PCI v2 回归测试。

锁定：
1. Bradley–Terry 在“A 反复胜 B”时给出 A 更高；
2. 0–100 映射有界且无比较时均等；
3. 特征抽取包含定义密度/引用中心性，但不冒充依存句法；
4. 任意文本不伪造 BT，只返回 prior。
"""

from __future__ import annotations

from engine import pci_v2


class TestBradleyTerry:
    def test_winner_gets_higher_score(self) -> None:
        items = ["A", "B", "C"]
        comparisons = [("A", "B")] * 10 + [("A", "C")] * 5 + [("B", "C")] * 3
        strengths = pci_v2._fit_strengths(items, comparisons)
        scores = pci_v2._to_scores(strengths)
        assert scores["A"] > scores["B"] > scores["C"]
        assert 0 <= scores["C"] <= scores["A"] <= 100

    def test_no_comparisons_is_neutral(self) -> None:
        scores = pci_v2._to_scores(pci_v2._fit_strengths(["A", "B"], []))
        assert scores == {"A": 50.0, "B": 50.0}

    def test_scores_are_bounded(self) -> None:
        comparisons = [("A", "B")] * 20 + [("B", "C")] * 5
        scores = pci_v2._to_scores(pci_v2._fit_strengths(["A", "B", "C"], comparisons))
        assert all(0 <= value <= 100 for value in scores.values())


class TestFeatures:
    TEXT = (
        "本办法所称小微企业，是指符合下列条件的企业。"
        "企业应当同时满足从业人数不超过三百人、资产总额不超过五千万元、"
        "年度应纳税所得额不超过三百万元三个条件。"
        "符合条件的企业可以享受优惠；但国家限制和禁止行业除外。"
    ) * 4

    def test_definition_density_and_prior(self) -> None:
        result = pci_v2.extract_features(self.TEXT, doc_id="demo")
        assert result["features"]["definition_density"] > 0
        assert result["features"]["clause_depth"] >= 1
        assert result["prior_score"] >= 0
        assert result["doc_id"] == "demo"

    def test_arbitrary_text_does_not_fake_bt(self) -> None:
        result = pci_v2.analyze_text(self.TEXT)
        assert result["bt_score"] is None
        assert "不能生成 BT" in result["note"]

    def test_centrality_is_bounded(self) -> None:
        mapping = pci_v2.centrality_map()
        assert mapping
        assert all(0 <= value <= 1 for value in mapping.values())


class TestBuild:
    def test_build_shape_and_ci(self) -> None:
        result = pci_v2.build(bootstrap=8, seed=7)
        assert result["schema"] == "pci-v2/v1"
        assert result["documents"] == 29
        assert result["persons"] == 5
        assert len(result["rows"]) == 29
        for row in result["rows"]:
            assert 0 <= row["bt_score"] <= 100
            assert row["ci_low"] <= row["ci_high"]
            assert "features" in row
            assert "prior_score" in row
        assert "bt_vs_old_pci" in result["correlations"]
        assert "bt_vs_condition_density" in result["correlations"]
