"""Unit tests for FR-04 three-policy simulation."""

import numpy as np
import pandas as pd
from canteen_planner.config import CostAssumption
from canteen_planner.simulation import simulate_three_policies
from canteen_planner.uncertainty import ResidualCalibrator


def test_three_policies_evaluated_on_same_uncensored_window():
    test_df = pd.DataFrame(
        [
            {
                "service_date": "2026-10-01",
                "meal_slot": "Lunch",
                "item_id": "ITEM_DOSA",
                "units_prepared": 120,
                "units_sold": 80,
                "leftover_units": 40,
                "censoring_status": "uncensored",
                "closure_flag": 0,
            },
            {
                "service_date": "2026-10-02",
                "meal_slot": "Lunch",
                "item_id": "ITEM_DOSA",
                "units_prepared": 120,
                "units_sold": 85,
                "leftover_units": 35,
                "censoring_status": "uncensored",
                "closure_flag": 0,
            },
            {
                "service_date": "2026-10-03",
                "meal_slot": "Lunch",
                "item_id": "ITEM_DOSA",
                "units_prepared": 60,
                "units_sold": 60,
                "leftover_units": 0,
                "censoring_status": "censored_confirmed",
                "closure_flag": 0,
            },
        ]
    )
    preds = np.array([82.0, 84.0, 90.0])
    cal = ResidualCalibrator(global_residuals=np.array([-8.0, -2.0, 0.0, 4.0, 10.0]))
    default_cfg = CostAssumption(
        item_id="DEFAULT",
        unit_cost=25.0,
        disposal_cost_per_unit=2.0,
        selling_price=50.0,
        shortage_penalty_per_unit=35.0,
        shelf_life_hours=4.0,
        service_duration_hours=3.0,
        max_safe_preparation=200,
        batch_size=5,
    )
    summary, detail = simulate_three_policies(
        test_df, preds, cal, {}, default_cfg, exclude_censored=True
    )
    assert len(summary) == 3
    assert set(summary["policy"]) == {"1_Current_Simple", "2_Forecast_Only", "3_Cost_Aware"}
    # Censored row must be excluded from exact units_sold scoring
    assert (summary["services_evaluated"] == 2).all()
    assert detail["total_cost"].notna().all()
