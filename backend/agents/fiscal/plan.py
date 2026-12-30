"""Bounded PT selection over host-owned, versioned fiscal capabilities."""

import re

from .kernels import _toposort, complete_coverage, fuse_routes

# key, label, retrieval terms, capabilities, dependencies
CATALOG = {
    "policy": ("条款检索", "政策 条款 如何 规定 依据", "lookup", ""),
    "version": ("规则版本与适用日", "生效 申请日 时点", "version", "policy"),
    "facts": ("资料确认", "档案 补充", "input", "version"),
    "credit": ("信用评分", "信用 评分 等级 扣分", "score", "facts"),
    "repair": ("修复情景", "修复 补缴 纠正", "repair score", "credit"),
    "grade": ("申请时信用级别", "级别 信用 申请", "grade", "facts"),
    "window": ("资格与时间窗", "资格 记录 条件", "eligibility grade", "grade"),
    "tier": ("行业与基期", "行业 新增 增量", "tier", "facts"),
    "amount": (
        "分档退税测算",
        "留抵 退税 多少 金额",
        "refund tier eligibility grade",
        "tier window",
    ),
    "paths": (
        "三条路径净现金流",
        "比较 哪个 时点 现金流 等待",
        "choice refund repair score",
        "amount repair",
    ),
    "audit": ("独立核对", "核对 复算", "audit", ""),
}
ROUTES = {
    "credit": {"score"},
    "repair": {"repair", "score"},
    "refund": {"refund", "grade", "eligibility", "tier"},
    "paths": {"choice", "repair", "score", "refund", "grade", "eligibility", "tier"},
    "policy": {"lookup"},
}
VERSION = "fiscal-1.0"


def intent(text, previous=None):
    q = re.sub(r"\s+", "", text)
    if re.search(
        "只(看|查|解释|讲|问)|不(要|用|需)?(算|计算|测算|推演)|依据是什么|政策原文|有什么要求",
        q,
    ):
        return "policy"
    if re.search("换一?家|另一家|重新开始|清空", q):
        previous = None
    refund = re.search("留抵|退税|能退|可退|退多少", q)
    credit = re.search("信用|评级|评分|扣分|评几级|评[ABMCD]级", q)
    repair = re.search("修复|补缴|纠正|补办", q)
    calc = re.search(
        r"算|模拟|推演|评估|怎么变|能退|可退|能否|多少|能不能|[0-9]+[万亿]|我[们司]|本公司|几分|几级",
        q,
    )
    if (
        re.search("个税|个人所得税|出口退税|离境退税|退税率|专项附加", q)
        and "留抵" not in q
    ):
        return "policy"
    if (refund or credit or repair or "现金流" in q) and re.search(
        "比较|对比|哪条|哪种|时点|还是|划算|等.*再|现金流|路径", q
    ):
        return "paths"
    if (
        previous
        and previous != "policy"
        and re.search(
            r"^(那|改为|改成|补充|更正|重新|如果|继续|确认|按|进项|制造业|申请日|新增|期末|[0-9])|[0-9]%|级$|换成|调整为",
            q,
        )
    ):
        return previous
    if (
        previous
        and previous != "policy"
        and re.search(
            "一般纳税人|房地产开发经营业|制造业|软件和信息|处罚次数|进项比例|基期留抵",
            q,
        )
    ):
        return previous
    if (
        refund
        and (calc or "可退金额" in q)
        and not re.search("个税|个人所得税|出口退税|退税率|专项附加", q)
    ):
        return "refund"
    if (credit or repair) and calc:
        return "repair" if repair else "credit"
    if previous and previous != "policy" and re.search("再算|重算|重新测算|改一下", q):
        return previous
    return "policy"


def plan(q, route, *, selector=True):
    need = ROUTES[route]
    candidates = [
        k for k, (_, _, covers, _) in CATALOG.items() if set(covers.split()) <= need
    ]
    support = [need & set(CATALOG[k][2].split()) for k in candidates]
    lexical = sorted(
        candidates, key=lambda k: -sum(w in q for w in CATALOG[k][1].split())
    )
    functional = sorted(candidates, key=lambda k: -len(support[candidates.index(k)]))
    fused = fuse_routes([lexical, functional]) if selector else lexical
    ranking = [candidates.index(k) for k in fused]
    budget = 2 if route == "paths" else 1
    chosen = (
        complete_coverage(support, ranking, budget) if selector else ranking[:budget]
    )
    roots = {candidates[i] for i in chosen}
    nodes = roots.copy()
    edges = set()

    def include(key):
        for dependency in CATALOG[key][3].split():
            edges.add((dependency, key))
            if dependency not in nodes:
                nodes.add(dependency)
                include(dependency)

    for key in roots:
        include(key)
    nodes.add("audit")
    edges.update((key, "audit") for key in roots)
    order = _toposort(nodes, edges)
    return {
        "route": route,
        "version": VERSION,
        "selected": sorted(roots),
        "ranking": fused,
        "uncovered": sorted(need - set().union(*(support[i] for i in chosen))),
        "steps": [
            {
                "id": k,
                "name": CATALOG[k][0],
                "after": sorted(a for a, b in edges if b == k),
                "state": "waiting",
            }
            for k in order
        ],
    }
