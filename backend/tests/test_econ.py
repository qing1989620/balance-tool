"""经济学曲线引擎测试：断言结构性质，而不是硬编码数值。"""

from __future__ import annotations

import math

from engine import econ_curves as E


def test_laffer_peak_formula():
    for eps in (0.2, 0.79, 1.5):
        r = E.laffer_curve(elasticity=eps)
        assert math.isclose(r["peak_tax_rate"], 1 / (1 + eps), abs_tol=1e-4)
        revenues = [p["revenue"] for p in r["curve"]]
        best = max(revenues)
        # 曲线上最大值应接近解析峰值（网格离散带来小误差）
        assert abs(best - r["peak_revenue"]) / r["peak_revenue"] < 0.01


def test_laffer_position_switch():
    left = E.laffer_curve(elasticity=0.79, current_tax_rate=0.13)
    right = E.laffer_curve(elasticity=0.79, current_tax_rate=0.8)
    assert "峰左" in left["position"]
    assert "峰右" in right["position"]


def test_compliance_cycle_has_benchmark_and_trajectory():
    r = E.compliance_cycle()
    assert 0 < r["benchmark_audit_share"] < 1
    assert 0 < r["benchmark_cheating_share"] < 1
    assert len(r["trajectory"]) == 240
    for p in r["trajectory"]:
        assert 0 <= p["honest_share"] <= 1
        assert 0 <= p["audit_share"] <= 1


def test_compliance_cycle_penalty_raises_compliance():
    low = E.compliance_cycle(penalty=0.5)
    high = E.compliance_cycle(penalty=3.0)
    assert high["benchmark_audit_share"] <= low["benchmark_audit_share"]


def test_adoption_monotonic_and_group_ordering():
    small = E.adoption_curve(group="small")
    large = E.adoption_curve(group="large")
    assert small["k"] < large["k"]
    assert small["t_80"] > large["t_80"]
    values = [p["adoption"] for p in small["curve"]]
    assert values == sorted(values)


def test_salience_bounds():
    assert E.salience_probability(0)["probability"] < E.salience_probability(1)["probability"]
    assert 0 <= E.salience_probability(1)["probability"] <= 1


def test_refund_present_value_loss_status_reduces_ratio():
    normal = E.refund_present_value(1_000_000, age_years=8)
    loss = E.refund_present_value(1_000_000, age_years=8, loss_status=True)
    assert loss["realization_ratio"] < normal["realization_ratio"]
    assert loss["present_value"] < loss["nominal_amount"]


def test_fiscal_drag_nonnegative_under_growth():
    r = E.fiscal_drag(300_000, growth=0.05)
    assert r["drag"] >= 0
    assert r["next_income"] > r["income"]


def test_complexity_fee_formula():
    r = E.complexity_fee(score=60, base=1_000_000, lam=0.001)
    assert math.isclose(r["fee"], 0.001 * 60 * 1_000_000)
    assert any("无中国校准" in c for c in r["caveats"])


def test_every_curve_carries_citation_and_caveats():
    results = [
        E.laffer_curve(), E.compliance_cycle(), E.adoption_curve(),
        E.salience_probability(0.5), E.refund_present_value(1000),
        E.fiscal_drag(1000), E.complexity_fee(10, 1000),
    ]
    for r in results:
        assert r.get("policy_citations"), "每条曲线必须给出文献来源"
        assert r.get("caveats"), "每条曲线必须给出适用边界"
