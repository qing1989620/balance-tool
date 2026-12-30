"""Reproducible offline checks. No external model, user data or production writes."""

import itertools
import json
from collections import Counter
from decimal import ROUND_HALF_UP
from decimal import Decimal as D

from agents.fiscal.execute import run_case
from agents.fiscal.plan import VERSION, intent, plan
from engine.models import Industry

PROMPTS = {
    "refund": [
        "我能退多少留抵税",
        "我厂上月留抵退税能否申请",
        "期末留抵30万可退多少",
        "帮我测算留抵退税",
        "我们公司信用B级能不能退税",
        "按当前申请日计算退税",
        "留抵余额能退几成",
        "估算一下增值税留抵返还额",
    ],
    "paths": [
        "比较补缴前后的留抵退税",
        "信用修复后申请还是现在申请",
        "算一下三条路径净现金流",
        "信用修复的时点怎么选",
        "退税哪个时点合算",
        "留抵80万，比较三种方案",
        "补缴还是等下个月再申请退税",
        "留抵退税哪条路径更好",
    ],
    "repair": [
        "帮我模拟信用修复",
        "补缴后我司能评几级",
        "信用修复可以恢复多少分",
        "修复后能否评A级",
        "逾期申报纠正后能加几分",
        "补办后模拟评级",
        "测算信用修复后分数",
        "纠正扣分以后评级怎么变",
    ],
    "credit": [
        "帮我算信用得分",
        "纳税信用能评几级",
        "模拟信用扣分",
        "我们公司评级如何",
        "给我们算一算纳税评分",
        "测算纳税缴费信用",
        "算一下申报扣分",
        "经营5年能否评A级",
    ],
    "policy": [
        "退税的依据是什么",
        "信用修复需要什么材料",
        "只解释留抵退税",
        "个税能退多少",
        "离境退税能退多少",
        "请给我找一下政策原文",
        "退税不需要算金额，只讲规则",
        "纳税缴费信用有哪些等级",
    ],
}
CHANGES = [
    {},
    {"penalties": "1"},
    {"grade": "B"},
    {"grade": "C"},
    {"penalties": "2"},
    {"day": None},
    {"ratio": None},
    {"day": "2024-08-15"},
    {"confirm": False},
    {"fraud": "是"},
]


def scenarios():
    for ind, delta, pct, i in itertools.product(
        Industry, ("499999.99", "500000", "150000000"), ("25", "60", "100"), range(10)
    ):
        general = ind not in (Industry.OTHER, Industry.REAL_ESTATE)
        x = D(delta)
        v = {
            "day": "2026-03-01",
            "industry": ind.value,
            "grade": "A",
            "general": "是",
            "fraud": "否",
            "penalties": "0",
            "prefer": "否",
            "ratio": pct,
            "balance": str(x + 100000),
            "base": "100000",
            "window": "是",
        }
        v.update(CHANGES[i])
        confirmed = v.pop("confirm", True)
        if i in (5, 6, 8):
            status = "pending"
        elif i == 7:
            status = "blocked"
        elif i in (3, 4, 9) or (not general and x < 500000):
            status = "ineligible"
        else:
            status = "verified"
        # Independent oracle: amount before applying the rate, incl. marginal excess offset.
        pre = x + 100000 if general else x * D("0.6")
        if ind == Industry.OTHER and x > 100000000:
            pre = x * D("0.3") + 30000000
        expected = (pre * D(pct) / 100).quantize(D("0.01"), rounding=ROUND_HALF_UP)
        yield {k: v for k, v in v.items() if v is not None}, confirmed, status, expected


def evaluate():
    statuses = Counter()
    failures = []
    for idx, (data, confirmed, expected, value) in enumerate(scenarios()):
        r = run_case("估算留抵退税", "refund", data, confirmed)
        state = r["workflow"]["status"]
        statuses[state] += 1
        if (
            state != expected
            or (expected == "verified" and f"{value:,.2f} 元" not in r["conclusion"])
            or (expected != "verified" and "模拟可退" in r["conclusion"])
        ):
            failures.append([idx, state, expected])
    questions = [(q, k) for k, qs in PROMPTS.items() for q in qs]
    errors = [
        {"q": q, "label": k, "predicted": intent(q)}
        for q, k in questions
        if intent(q) != k
    ]
    # Compare ranking only with known route, before dependency expansion.
    ranking = {
        key: sum(not plan(q, k, selector=enabled)["uncovered"] for q, k in questions)
        for key, enabled in [("lexical", False), ("fused_coverage", True)]
    }
    return {
        "version": VERSION,
        "total": sum(statuses.values()),
        "observed": dict(statuses),
        "failures": failures,
        "prompts": len(questions),
        "routing_errors": errors,
        "ranking_coverage_at_known_route": ranking,
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
