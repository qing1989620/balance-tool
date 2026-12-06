"""规则编译器：把 rules/*.json 变成带生效区间、校验和与可执行表达式的规则集。

为什么需要这一层：
- 引擎直接 json.load 只能“读到当前文件”，无法回答“这条规则从哪天起生效、
  当时依据的是哪一版、这次改了什么”；
- 条件散落在 Python 的 if 里，规则库改了口径引擎不会自动跟着变；
- 监管/答辩要的是可复核：同一份输入 + 同一版规则 = 同一个结果，且能指出差异。

设计边界（刻意的取舍）：
- 不引入 Catala / Akoma Ntoso / DMN 全套：它们的价值在“法律文本级形式化”，
  我们现阶段是 JSON 参数 + 少量条件表达式，轻量编译器足够，避免过度工程；
- 表达式只允许布尔/比较/算术/列表成员运算，禁止函数调用、属性访问、
  下标、推导式和 lambda，避免规则 JSON 变成任意代码执行入口；
- 编译器只做“读取 + 校验 + 编译 + 版本信息”，不碰业务计算；
  具体算多少仍然由 engine/ 的纯函数负责。
"""

from __future__ import annotations

import ast
import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

RULE_SET_NAMES = ("credit", "refund", "individual", "employer")

# compiler.py 位于 backend/engine/rules/，rules/ 在 backend/rules/
_RULES_DIR = Path(__file__).resolve().parents[2] / "rules"


class RuleError(ValueError):
    """规则集结构或表达式错误。"""


class UnsafeExpressionError(RuleError):
    """表达式包含不允许的语法。"""


class RuleSetNotEffective(RuleError):
    """在指定日期上，该规则集尚未生效或已失效。"""


# ---------------------------------------------------------------------------
# 表达式编译：白名单 AST，不使用 eval
# ---------------------------------------------------------------------------

_ALLOWED_BOOL_OPS = (ast.And, ast.Or)
_ALLOWED_UNARY_OPS = (ast.Not, ast.USub, ast.UAdd)
_ALLOWED_BIN_OPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod)
_ALLOWED_COMPARE_OPS = (
    ast.Eq,
    ast.NotEq,
    ast.Lt,
    ast.LtE,
    ast.Gt,
    ast.GtE,
    ast.In,
    ast.NotIn,
)


def _validate_node(node: ast.AST) -> None:
    """递归检查 AST，只放行显式白名单里的节点。"""
    if isinstance(node, ast.Expression):
        _validate_node(node.body)
        return
    if isinstance(node, ast.Constant):
        if not isinstance(node.value, (str, int, float, bool, type(None))):
            raise UnsafeExpressionError(f"不支持的常量类型：{type(node.value).__name__}")
        return
    if isinstance(node, ast.Name):
        if not isinstance(node.ctx, ast.Load):
            raise UnsafeExpressionError("表达式只能读取变量，不能赋值")
        return
    if isinstance(node, ast.BoolOp):
        if not isinstance(node.op, _ALLOWED_BOOL_OPS):
            raise UnsafeExpressionError(f"不支持的布尔运算：{type(node.op).__name__}")
        for value in node.values:
            _validate_node(value)
        return
    if isinstance(node, ast.UnaryOp):
        if not isinstance(node.op, _ALLOWED_UNARY_OPS):
            raise UnsafeExpressionError(f"不支持的一元运算：{type(node.op).__name__}")
        _validate_node(node.operand)
        return
    if isinstance(node, ast.BinOp):
        if not isinstance(node.op, _ALLOWED_BIN_OPS):
            raise UnsafeExpressionError(f"不支持的二元运算：{type(node.op).__name__}")
        _validate_node(node.left)
        _validate_node(node.right)
        return
    if isinstance(node, ast.Compare):
        for op in node.ops:
            if not isinstance(op, _ALLOWED_COMPARE_OPS):
                raise UnsafeExpressionError(f"不支持的比较运算：{type(op).__name__}")
        _validate_node(node.left)
        for comparator in node.comparators:
            _validate_node(comparator)
        return
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        for element in node.elts:
            _validate_node(element)
        return
    if isinstance(node, ast.IfExp):
        _validate_node(node.test)
        _validate_node(node.body)
        _validate_node(node.orelse)
        return

    raise UnsafeExpressionError(f"不支持的语法：{type(node).__name__}")


def _compare(op: ast.cmpop, left: Any, right: Any) -> bool:
    if isinstance(op, ast.Eq):
        return left == right
    if isinstance(op, ast.NotEq):
        return left != right
    if isinstance(op, ast.Lt):
        return left < right
    if isinstance(op, ast.LtE):
        return left <= right
    if isinstance(op, ast.Gt):
        return left > right
    if isinstance(op, ast.GtE):
        return left >= right
    if isinstance(op, ast.In):
        return left in right
    if isinstance(op, ast.NotIn):
        return left not in right
    raise UnsafeExpressionError(f"不支持的比较运算：{type(op).__name__}")


def _eval_node(node: ast.AST, context: Mapping[str, Any]) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, context)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in context:
            raise KeyError(node.id)
        return context[node.id]
    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            result: Any = True
            for value in node.values:
                result = _eval_node(value, context)
                if not result:
                    return result
            return result
        result = False
        for value in node.values:
            result = _eval_node(value, context)
            if result:
                return result
        return result
    if isinstance(node, ast.UnaryOp):
        value = _eval_node(node.operand, context)
        if isinstance(node.op, ast.Not):
            return not value
        if isinstance(node.op, ast.USub):
            return -value
        if isinstance(node.op, ast.UAdd):
            return +value
        raise UnsafeExpressionError(f"不支持的一元运算：{type(node.op).__name__}")
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, context)
        right = _eval_node(node.right, context)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right
        if isinstance(node.op, ast.FloorDiv):
            return left // right
        if isinstance(node.op, ast.Mod):
            return left % right
        raise UnsafeExpressionError(f"不支持的二元运算：{type(node.op).__name__}")
    if isinstance(node, ast.Compare):
        left = _eval_node(node.left, context)
        for op, comparator in zip(node.ops, node.comparators):
            right = _eval_node(comparator, context)
            if not _compare(op, left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.List):
        return [_eval_node(element, context) for element in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(_eval_node(element, context) for element in node.elts)
    if isinstance(node, ast.Set):
        return {_eval_node(element, context) for element in node.elts}
    if isinstance(node, ast.IfExp):
        return (
            _eval_node(node.body, context)
            if _eval_node(node.test, context)
            else _eval_node(node.orelse, context)
        )
    raise UnsafeExpressionError(f"不支持的语法：{type(node).__name__}")


@dataclass(frozen=True)
class CompiledExpression:
    """一条已编译的规则表达式。"""

    source: str
    fn: Callable[[Mapping[str, Any]], Any] = field(repr=False, compare=False)

    def evaluate(self, context: Mapping[str, Any]) -> Any:
        try:
            return self.fn(context)
        except KeyError as exc:
            raise RuleError(f"表达式缺少变量：{exc.args[0]}（expr={self.source}）") from exc


def compile_expression(source: str) -> CompiledExpression:
    """把规则里的表达式编译成可调用对象。

    只接受白名单语法；任何函数调用/属性访问/下标/推导式都会在编译期失败，
    不会等到运行时才变成任意代码执行。
    """
    if not isinstance(source, str) or not source.strip():
        raise RuleError("expr 必须是非空字符串")
    try:
        tree = ast.parse(source, mode="eval")
    except SyntaxError as exc:
        raise RuleError(f"表达式语法错误：{source}") from exc
    _validate_node(tree)
    return CompiledExpression(source=source.strip(), fn=lambda context: _eval_node(tree, context))


# ---------------------------------------------------------------------------
# 规则集
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RuleSet:
    """一个带生效区间和校验和的规则集。"""

    name: str
    version: str
    effective_from: date
    effective_to: date | None
    checksum: str
    raw: dict[str, Any]
    expressions: dict[str, CompiledExpression] = field(default_factory=dict)

    def active_on(self, day: date) -> bool:
        if day < self.effective_from:
            return False
        return self.effective_to is None or day <= self.effective_to

    def expression(self, key: str) -> CompiledExpression:
        try:
            return self.expressions[key]
        except KeyError as exc:
            available = ", ".join(sorted(self.expressions)) or "（无）"
            raise RuleError(f"规则 {self.name} 中没有表达式 {key}；可用：{available}") from exc


def canonical_json(raw: Mapping[str, Any]) -> str:
    """稳定序列化：同一份规则无论键顺序如何，校验和一致。"""
    return json.dumps(raw, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def checksum_of(raw: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_json(raw).encode("utf-8")).hexdigest()


def _compile_expressions(raw: Mapping[str, Any]) -> dict[str, CompiledExpression]:
    """收集规则 JSON 里所有带 expr 的条目，按“路径.ID”命名。

    例：no_a_conditions 里的 NA3 -> "no_a_conditions.NA3"
        eligibility 里的 E5     -> "eligibility.E5"
    """
    compiled: dict[str, CompiledExpression] = {}

    def walk(node: Any, path: str) -> None:
        if isinstance(node, dict):
            item_id = node.get("id")
            expr = node.get("expr")
            if expr is not None:
                if not item_id:
                    raise RuleError(f"{path or '根节点'} 的 expr 缺少 id")
                key = f"{path}.{item_id}" if path else str(item_id)
                compiled[key] = compile_expression(str(expr))
            for key_name, value in node.items():
                if key_name == "expr":
                    continue
                child_path = f"{path}.{key_name}" if path else str(key_name)
                walk(value, child_path)
        elif isinstance(node, list):
            for item in node:
                # 规则里绝大多数 list 是“带 id 的条目”；沿用父路径，
                # 让 key 保持 no_a_conditions.NA1 这种可读形式。
                walk(item, path)

    walk(raw, "")
    return compiled


def _validate_meta(name: str, raw: Mapping[str, Any]) -> tuple[str, date, date | None]:
    meta = raw.get("meta")
    if not isinstance(meta, dict):
        raise RuleError(f"{name}: 缺少 meta")
    declared_name = meta.get("rule_set")
    if declared_name != name:
        raise RuleError(f"{name}: meta.rule_set 为 {declared_name!r}，与文件名不一致")
    version = meta.get("version")
    if not isinstance(version, str) or not version.strip():
        raise RuleError(f"{name}: meta.version 必须是非空字符串")
    try:
        effective_from = date.fromisoformat(str(meta["effective_from"]))
    except (KeyError, ValueError) as exc:
        raise RuleError(f"{name}: meta.effective_from 必须是 YYYY-MM-DD") from exc
    effective_to_raw = meta.get("effective_to")
    effective_to = None
    if effective_to_raw:
        try:
            effective_to = date.fromisoformat(str(effective_to_raw))
        except ValueError as exc:
            raise RuleError(f"{name}: meta.effective_to 必须是 YYYY-MM-DD 或 null") from exc
    if effective_to is not None and effective_to < effective_from:
        raise RuleError(f"{name}: effective_to 早于 effective_from")
    return version, effective_from, effective_to


def load_rule_set(name: str, as_of: date | None = None) -> RuleSet:
    """读取并编译一份规则集。

    as_of 不为空时，同时检查该规则集在指定日期是否生效；
    未生效直接抛 RuleSetNotEffective，避免“拿未来规则算今天的账”。
    """
    if name not in RULE_SET_NAMES:
        raise RuleError(f"未知规则集 {name!r}；可用：{', '.join(RULE_SET_NAMES)}")
    path = _RULES_DIR / f"{name}_rules.json"
    if not path.exists():
        raise RuleError(f"规则文件不存在：{path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    version, effective_from, effective_to = _validate_meta(name, raw)
    rule_set = RuleSet(
        name=name,
        version=version,
        effective_from=effective_from,
        effective_to=effective_to,
        checksum=checksum_of(raw),
        raw=raw,
        expressions=_compile_expressions(raw),
    )
    if as_of is not None and not rule_set.active_on(as_of):
        raise RuleSetNotEffective(
            f"{name} {version} 的生效区间是 {effective_from} ~ {effective_to or '长期'}，"
            f"在 {as_of} 不生效"
        )
    return rule_set


def load_all(as_of: date | None = None) -> dict[str, RuleSet]:
    return {name: load_rule_set(name, as_of=as_of) for name in RULE_SET_NAMES}


def rule_versions() -> list[dict[str, Any]]:
    """给前端/审计用的规则版本清单，不触发表达式求值。"""
    rows = []
    for name in RULE_SET_NAMES:
        rule_set = load_rule_set(name)
        rows.append(
            {
                "name": name,
                "version": rule_set.version,
                "effective_from": rule_set.effective_from.isoformat(),
                "effective_to": rule_set.effective_to.isoformat() if rule_set.effective_to else None,
                "checksum": rule_set.checksum,
                "expressions": sorted(rule_set.expressions),
            }
        )
    return rows


# ---------------------------------------------------------------------------
# 规则 diff：按路径输出 before/after，供变更评审与回归报告使用
# ---------------------------------------------------------------------------


def _diff(before: Any, after: Any, path: str = "") -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = []
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(set(before) | set(after)):
            child = f"{path}.{key}" if path else str(key)
            if key not in before:
                changes.append({"path": child, "kind": "added", "before": None, "after": after[key]})
            elif key not in after:
                changes.append({"path": child, "kind": "removed", "before": before[key], "after": None})
            else:
                changes.extend(_diff(before[key], after[key], child))
        return changes

    if isinstance(before, list) and isinstance(after, list):
        before_ids = [item.get("id") for item in before if isinstance(item, dict)]
        after_ids = [item.get("id") for item in after if isinstance(item, dict)]
        if before_ids and after_ids and all(before_ids) and all(after_ids):
            before_map = {item["id"]: item for item in before if isinstance(item, dict)}
            after_map = {item["id"]: item for item in after if isinstance(item, dict)}
            for item_id in sorted(set(before_map) | set(after_map)):
                child = f"{path}[{item_id}]"
                if item_id not in before_map:
                    changes.append({"path": child, "kind": "added", "before": None, "after": after_map[item_id]})
                elif item_id not in after_map:
                    changes.append({"path": child, "kind": "removed", "before": before_map[item_id], "after": None})
                else:
                    changes.extend(_diff(before_map[item_id], after_map[item_id], child))
            return changes

        for index in range(max(len(before), len(after))):
            child = f"{path}[{index}]"
            if index >= len(before):
                changes.append({"path": child, "kind": "added", "before": None, "after": after[index]})
            elif index >= len(after):
                changes.append({"path": child, "kind": "removed", "before": before[index], "after": None})
            else:
                changes.extend(_diff(before[index], after[index], child))
        return changes

    if before != after:
        changes.append({"path": path or "$", "kind": "changed", "before": before, "after": after})
    return changes


def diff_rule_sets(before: Mapping[str, Any], after: Mapping[str, Any]) -> list[dict[str, Any]]:
    """比较两份规则 JSON，返回按路径的 added/removed/changed 列表。"""
    return _diff(before, after)
