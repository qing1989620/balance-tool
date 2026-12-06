"""规则编译器与版本时间轴的回归测试。

锁住三件事：
1. 表达式只走白名单 AST，不能变成任意代码执行；
2. 四份 rules/*.json 都能编译，且带版本/生效区间/校验和；
3. 规则 diff 能按路径指出改了什么。
"""

from __future__ import annotations

from datetime import date

import pytest

from engine.rules import (
    RULE_SET_NAMES,
    RuleError,
    RuleSetNotEffective,
    UnsafeExpressionError,
    compile_expression,
    diff_rule_sets,
    load_all,
    load_rule_set,
    rule_versions,
)


class TestExpression:
    def test_boolean_and_comparison(self) -> None:
        expr = compile_expression("a >= 3 and b == 'x'")
        assert expr.evaluate({"a": 3, "b": "x"}) is True
        assert expr.evaluate({"a": 2, "b": "x"}) is False

    def test_chinese_list_membership(self) -> None:
        expr = compile_expression("grade in ['A', 'B'] and industry == '制造业'")
        assert expr.evaluate({"grade": "A", "industry": "制造业"}) is True
        assert expr.evaluate({"grade": "C", "industry": "制造业"}) is False

    def test_not_and_arithmetic(self) -> None:
        expr = compile_expression("not blocked and amount * ratio >= 100")
        assert expr.evaluate({"blocked": False, "amount": 200, "ratio": 0.6}) is True

    def test_missing_variable_is_reported(self) -> None:
        expr = compile_expression("missing >= 1")
        with pytest.raises(RuleError, match="缺少变量"):
            expr.evaluate({})

    def test_function_call_is_rejected(self) -> None:
        with pytest.raises(UnsafeExpressionError):
            compile_expression("__import__('os').system('echo hacked')")

    def test_attribute_and_subscript_are_rejected(self) -> None:
        with pytest.raises(UnsafeExpressionError):
            compile_expression("profile.name")
        with pytest.raises(UnsafeExpressionError):
            compile_expression("items[0]")


class TestRuleSets:
    def test_all_rule_sets_load_and_have_checksums(self) -> None:
        sets = load_all()
        assert tuple(sets) == RULE_SET_NAMES
        for name, rule_set in sets.items():
            assert rule_set.name == name
            assert rule_set.version
            assert len(rule_set.checksum) == 64
            assert rule_set.effective_from <= date.today()
            assert rule_set.effective_to is None or rule_set.effective_from <= rule_set.effective_to

    def test_refund_expressions_are_compiled(self) -> None:
        rule_set = load_rule_set("refund")
        e1 = rule_set.expression("eligibility.E1")
        assert e1.evaluate({"credit_grade": "A"}) is True
        assert e1.evaluate({"credit_grade": "C"}) is False

        e2 = rule_set.expression("eligibility.E2")
        assert e2.evaluate({"has_fraud_record": False}) is True
        assert e2.evaluate({"has_fraud_record": True}) is False

        e5 = rule_set.expression("eligibility.E5")
        assert e5.evaluate({"new_excess_credit": 500_000, "threshold": 500_000}) is True
        assert e5.evaluate({"new_excess_credit": 499_999, "threshold": 500_000}) is False

    def test_credit_no_a_expressions_are_compiled(self) -> None:
        rule_set = load_rule_set("credit")
        na1 = rule_set.expression("no_a_conditions.NA1")
        assert na1.evaluate({"established_years": 2}) is True
        assert na1.evaluate({"established_years": 3}) is False

        na2 = rule_set.expression("no_a_conditions.NA2")
        assert na2.evaluate({"prior_grade": "D"}) is True
        assert na2.evaluate({"prior_grade": None}) is False

        na3 = rule_set.expression("no_a_conditions.NA3")
        assert na3.evaluate(
            {"zero_declaration_reason": "非正常", "zero_declaration_months": 3}
        ) is True
        assert na3.evaluate(
            {"zero_declaration_reason": "留抵", "zero_declaration_months": 6}
        ) is False

    def test_inactive_rule_set_is_rejected(self) -> None:
        with pytest.raises(RuleSetNotEffective):
            load_rule_set("credit", as_of=date(2020, 1, 1))

    def test_rule_versions_lists_all_sets(self) -> None:
        rows = rule_versions()
        assert {row["name"] for row in rows} == set(RULE_SET_NAMES)
        assert all(row["checksum"] for row in rows)
        # 只有 credit/refund 目前有可执行条件；其余规则集先接入加载与版本，
        # 不强行造表达式。
        assert {row["name"] for row in rows if row["expressions"]} == {"credit", "refund"}


class TestRuleDiff:
    def test_scalar_change_is_reported_with_path(self) -> None:
        changes = diff_rule_sets({"a": {"b": 1}}, {"a": {"b": 2}})
        assert changes == [
            {"path": "a.b", "kind": "changed", "before": 1, "after": 2}
        ]

    def test_list_items_are_matched_by_id(self) -> None:
        before = {"eligibility": [{"id": "E5", "threshold": 500_000}]}
        after = {"eligibility": [{"id": "E5", "threshold": 600_000}]}
        changes = diff_rule_sets(before, after)
        assert changes[0]["path"] == "eligibility[E5].threshold"
        assert changes[0]["before"] == 500_000
        assert changes[0]["after"] == 600_000

    def test_added_and_removed_items(self) -> None:
        before = {"rules": [{"id": "R1", "ratio": 1.0}]}
        after = {"rules": [{"id": "R2", "ratio": 0.8}]}
        changes = diff_rule_sets(before, after)
        kinds = {item["kind"] for item in changes}
        assert kinds == {"added", "removed"}
