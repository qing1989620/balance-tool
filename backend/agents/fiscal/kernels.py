"""Reciprocal rank fusion for independent routes on a common skill snapshot."""

from collections import defaultdict
from collections.abc import Iterable
from itertools import combinations
from math import isfinite


def fuse_routes(
    routes: Iterable[Iterable[str]], *, limit: int = 10, offset: float = 10
) -> list[str]:
    """Sum reciprocal ranks, resolving ties by earliest appearance.

    Pass version-specific, gate-approved identifiers only. Each route can
    contribute at most one vote per identifier.
    """
    if limit < 0 or offset < 0 or not isfinite(offset):
        raise ValueError("Invalid fusion limit or offset")
    scores = defaultdict(float)
    for route in routes:
        if isinstance(route, (str, bytes)):
            raise TypeError("Expected ranked identifiers")
        for rank, key in enumerate(dict.fromkeys(route), start=1):
            if not isinstance(key, str) or not key.strip():
                raise ValueError("Missing skill identity")
            scores[key] += 1 / (offset + rank)
    return sorted(scores, key=scores.get, reverse=True)[:limit]


# PT complete_coverage, pan-bie-qi fd136219
def complete_coverage(
    supported: list[set[str]], ranked: list[int], limit: int
) -> list[int]:
    """Replace a greedy shortlist only when another set covers more requirements."""
    current = ranked[:limit]
    covered = set().union(*(supported[index] for index in current))
    possible = set().union(*supported)
    if len(covered) == len(possible) or len(current) == len(ranked):
        return current

    def coverage(indices):
        return len(set().union(*(supported[index] for index in indices)))

    # Enumerate in ranking order for a stable tie break. The catalog sends at most 10 Skills.
    winner = max(
        combinations(ranked, len(current)), key=coverage, default=tuple(current)
    )
    return list(winner) if coverage(winner) > len(covered) else current


# SkillNet 0af2de6a: reject dependency cycles instead of appending unresolved nodes.
def _toposort(nodes: set[str], edges: set[tuple[str, str]]) -> list[str]:
    indeg = {n: 0 for n in nodes}
    adj: dict[str, list[str]] = {n: [] for n in nodes}
    for a, b in edges:
        if a in nodes and b in nodes:
            adj[a].append(b)
            indeg[b] += 1
    ready = sorted([n for n, d in indeg.items() if d == 0])
    out: list[str] = []
    while ready:
        n = ready.pop(0)
        out.append(n)
        for m in sorted(adj[n]):
            indeg[m] -= 1
            if indeg[m] == 0:
                ready.append(m)
        ready.sort()
    if len(out) != len(nodes):
        raise ValueError("技能依赖成环")
    return out
