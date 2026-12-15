"""Unit tests for FR-03 & NFR-01 cost-aware quantity optimiser and safety constraints."""

import numpy as np
from canteen_planner.config import CostAssumption
from canteen_planner.optimiser import compute_service_cost, recommend_preparation_quantity
from canteen_planner.uncertainty import ResidualCalibrator


def _make_cfg(**overrides) -> CostAssumption:
    base = dict(
        item_id="ITEM_DOSA",
        unit_cost=22.0,
        disposal_cost_per_unit=1.5,
        selling_price=45.0,
        shortage_penalty_per_unit=30.0,
        shelf_life_hours=3.5,
        service_duration_hours=3.0,
        max_safe_preparation=150,
        min_prep=0,
        batch_size=5,
        is_example_assumption=True,
    )
    base.update(overrides)
    return CostAssumption(**base)


def test_cost_function_overage_and_underage():
    wu, su, wc, sc, tc = compute_service_cost(100, 80, overage_cost_per_unit=20.0, underage_cost_per_unit=35.0)
    assert (wu, su, wc, sc, tc) == (20.0, 0.0, 400.0, 0.0, 400.0)

    wu2, su2, wc2, sc2, tc2 = compute_service_cost(70, 90, overage_cost_per_unit=20.0, underage_cost_per_unit=35.0)
    assert (wu2, su2, wc2, sc2, tc2) == (0.0, 20.0, 0.0, 700.0, 700.0)


def test_optimiser_enforces_max_safe_cap_and_batch_size():
    cal = ResidualCalibrator(global_residuals=np.linspace(-15, 25, 41))
    cfg = _make_cfg(max_safe_preparation=100, batch_size=5)
    rec = recommend_preparation_quantity("ITEM_DOSA", point_forecast=130.0, calibrator=cal, cost_cfg=cfg)
    assert rec.recommended_qty <= 100
    assert rec.recommended_qty % 5 == 0
    assert isinstance(rec.recommended_qty, int)


def test_optimiser_emits_shelf_life_warning_when_service_exceeds_shelf_life():
    cal = ResidualCalibrator(global_residuals=np.array([-5.0, 0.0, 5.0]))
    cfg = _make_cfg(shelf_life_hours=2.0, service_duration_hours=4.0)
    rec = recommend_preparation_quantity("ITEM_DOSA", point_forecast=60.0, calibrator=cal, cost_cfg=cfg)
    assert any("SHELF-LIFE WARNING" in w for w in rec.safety_warnings)


def test_closure_day_recommends_zero():
    cal = ResidualCalibrator(global_residuals=np.array([-5.0, 0.0, 5.0]))
    cfg = _make_cfg()
    rec = recommend_preparation_quantity("ITEM_DOSA", point_forecast=80.0, calibrator=cal, cost_cfg=cfg, is_closed=True)
    assert rec.recommended_qty == 0
