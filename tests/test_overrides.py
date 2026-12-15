"""Unit tests for FR-05 manager override validation and audit logging."""

import numpy as np
import pandas as pd
import pytest
from canteen_planner.config import CostAssumption
from canteen_planner.overrides import append_override_audit_log, validate_and_score_override
from canteen_planner.uncertainty import ResidualCalibrator


def test_override_validation_and_audit_log(tmp_path):
    cal = ResidualCalibrator(global_residuals=np.array([-10.0, 0.0, 10.0]))
    cfg = CostAssumption(
        item_id="ITEM_MEALS",
        unit_cost=45.0,
        disposal_cost_per_unit=3.0,
        selling_price=85.0,
        shortage_penalty_per_unit=50.0,
        shelf_life_hours=3.5,
        service_duration_hours=3.0,
        max_safe_preparation=200,
        min_prep=0,
        batch_size=5,
    )
    with pytest.raises(ValueError):
        validate_and_score_override(
            overridden_qty=250,
            recommended_qty=120,
            point_forecast=115.0,
            calibrator=cal,
            cost_cfg=cfg,
            service_date="2026-10-12",
            meal_slot="Lunch",
            item_id="ITEM_MEALS",
            model_version="1.0.0",
        )

    rec, tradeoff = validate_and_score_override(
        overridden_qty=130,
        recommended_qty=120,
        point_forecast=115.0,
        calibrator=cal,
        cost_cfg=cfg,
        service_date="2026-10-12",
        meal_slot="Lunch",
        item_id="ITEM_MEALS",
        model_version="1.0.0",
        reason="Department seminar expected",
    )
    log_file = tmp_path / "overrides.csv"
    append_override_audit_log(rec, tradeoff, log_path=log_file)
    saved = pd.read_csv(log_file)
    assert len(saved) == 1
    assert saved.loc[0, "overridden_qty"] == 130
    assert saved.loc[0, "recommended_qty"] == 120
