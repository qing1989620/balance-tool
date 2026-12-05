"""内容类模块（材料清单 / 知识图谱 / 原文变更）的口径测试。

这些模块不产生金额，但会产生"缺什么材料""政策有没有变"的结论，
错了会让用户白跑一趟，所以关键判断固定成用例。
"""

from __future__ import annotations

from engine import credit, knowledge_graph, materials, policy_watch, refund
from engine.models import DeductionInput, EnterpriseProfile, Industry


def make_profile(**kwargs) -> EnterpriseProfile:
    base = dict(
        name="测试制造企业",
        industry=Industry.MANUFACTURING,
        established_years=8,
        start_score_tier="S1",
        deductions=[],
        new_excess_credit=10_000_000,
        input_ratio=1.0,
    )
    base.update(kwargs)
    return EnterpriseProfile(**base)


class TestMaterials:
    def test_sets_cover_four_rule_sets(self):
        data = materials.sets()
        assert set(data["sets"]) == {"credit", "refund", "individual", "employer"}
        assert data["meta"]["review_status"] == "待核验"

    def test_gap_points_to_credit_material_when_grade_blocks(self):
        profile = make_profile(deductions=[DeductionInput(item_id="D03", months=7)])
        cr = credit.evaluate(profile)
        rf = refund.evaluate(profile, cr.grade)
        result = materials.check(profile, cr, rf)
        assert result["gap_count"] >= 1
        gap = next(g for g in result["gaps"] if g["condition_id"] == "E1")
        assert [m["id"] for m in gap["need_materials"]] == ["RF-M3"]
        assert "先完成信用修复" in gap["advice"]

    def test_no_gap_when_profile_qualified(self):
        profile = make_profile()
        cr = credit.evaluate(profile)
        rf = refund.evaluate(profile, cr.grade)
        result = materials.check(profile, cr, rf)
        assert result["gap_count"] == 0

    def test_refund_set_only_when_there_is_excess_credit(self):
        profile = make_profile(new_excess_credit=0)
        cr = credit.evaluate(profile)
        rf = refund.evaluate(profile, cr.grade)
        keys = {s["key"] for s in materials.check(profile, cr, rf)["applicable"]}
        assert "refund" not in keys


class TestKnowledgeGraph:
    def test_graph_has_three_layers(self):
        data = knowledge_graph.build()
        types = {n["type"] for n in data["nodes"]}
        assert {"policy", "rule", "right"} <= types
        assert data["stats"]["modelled"] == 8
        assert data["stats"]["rule_like_unmodelled"] == 11

    def test_every_rule_node_links_to_a_right(self):
        data = knowledge_graph.build()
        rule_ids = {n["id"] for n in data["nodes"] if n["type"] == "rule"}
        linked = {e["source"] for e in data["edges"] if e["kind"] == "supports"}
        assert rule_ids == linked

    def test_edges_endpoints_exist(self):
        data = knowledge_graph.build()
        ids = {n["id"] for n in data["nodes"]}
        for edge in data["edges"]:
            assert edge["source"] in ids and edge["target"] in ids


class TestPolicyWatch:
    def test_no_change_against_same_baseline(self):
        index = policy_watch.load_index()
        baseline = policy_watch.build_baseline(index)
        result = policy_watch.diff(index, baseline)
        assert result["total_changes"] == 0
        assert "一致" in result["verdict"]

    def test_changed_hash_is_detected(self):
        index = policy_watch.load_index()
        baseline = policy_watch.build_baseline(index)
        tampered = [dict(item) for item in index]
        tampered[0]["sha256_16"] = "deadbeefdeadbeef"
        result = policy_watch.diff(tampered, baseline)
        assert len(result["changed"]) == 1
        assert result["changed"][0]["id"] == tampered[0]["id"]

    def test_added_and_removed_are_reported(self):
        index = policy_watch.load_index()
        baseline = policy_watch.build_baseline(index[:2])
        result = policy_watch.diff(index, baseline)
        assert len(result["added"]) == len(index) - 2
        assert result["removed"] == []
