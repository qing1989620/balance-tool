"""Offline-only field-order candidate. Never trains on messages or edits live rules.

Learn which missing fields to ask first, compare with the static order on later
drafts. Hit@3 here counts the number of missing fields among three prompts.
This proxy does not measure satisfaction or policy correctness.
"""

from __future__ import annotations

import json
from collections import Counter
from hashlib import sha256
from math import sqrt
from statistics import mean, stdev

from agents.fiscal.facts import required
from agents.fiscal.plan import VERSION

from pipelines.evaluate_fiscal import evaluate


def candidate(rows, route):
    keys = required(route, {"industry": "其他", "months": "1"})
    drafts = [
        set(x.gaps.split(","))
        for x in rows
        if x.version == VERSION and x.route == route and x.state == "pending" and x.gaps
    ]
    clean = all(s <= set(keys) for s in drafts)
    split = int(0.7 * len(drafts))
    train, test = drafts[:split], drafts[split:]
    counts = Counter(k for row in train for k in row)
    order = sorted(keys, key=lambda k: -counts[k])

    def score(ranking, row):
        return len(set(ranking[:3]) & row)

    diff = [score(order, row) - score(keys, row) for row in test]
    gain = mean(diff) if diff else None
    lower = gain - 1.96 * stdev(diff) / sqrt(len(diff)) if len(diff) > 1 else None
    gates = {
        "schema": clean,
        "train_size": len(train) >= 100,
        "later_holdout": len(test) >= 50,
        "train_diversity": len(set(map(frozenset, train))) >= 10,
        "holdout_diversity": len(set(map(frozenset, test))) >= 5,
        "same_fields": sorted(order) == sorted(keys),
        "positive_gain": gain is not None and gain > 0,
        "lower_bound": lower is not None and lower > 0,
        "no_loss_on_critical": all(
            k in order[:3] for k in keys[:3] if k in ("day", "grade")
        ),
        "regression": False,
        "independent_review": False,
        "external_holdout": False,
    }
    return {
        "route": route,
        "train": len(train),
        "holdout": len(test),
        "order": order,
        "gain": gain,
        "lower": lower,
        "fingerprint": sha256(json.dumps([VERSION, order]).encode()).hexdigest(),
        "gates": gates,
    }


def report(rows):
    result = evaluate()
    out = [candidate(rows, k) for k in ("credit", "repair", "refund", "paths")]
    for c in out:
        c["gates"]["regression"] = (
            not result["failures"] and not result["routing_errors"]
        )
    return {
        "version": VERSION,
        "scope": "offline-only",
        "production_updates": 0,
        "candidates": out,
    }


if __name__ == "__main__":
    from app.core.db import SessionLocal
    from app.models.qa import QaSignal
    from sqlalchemy import select

    with SessionLocal() as session:
        data = session.scalars(
            select(QaSignal).order_by(QaSignal.created_at.desc()).limit(10000)
        ).all()
        print(json.dumps(report(data[::-1]), ensure_ascii=False, indent=2))
