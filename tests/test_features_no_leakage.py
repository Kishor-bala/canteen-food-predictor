"""Tests verifying zero target/future leakage in feature engineering."""

import pandas as pd
from canteen_planner.features import build_forecast_features


def test_lag_and_rolling_features_never_use_current_or_future_target():
    df = pd.DataFrame(
        [
            {
                "service_date": f"2026-08-{10 + i:02d}",
                "meal_slot": "Lunch",
                "item_id": "ITEM_DOSA",
                "units_prepared": 100,
                "units_sold": 10 * (i + 1),
                "leftover_units": 100 - 10 * (i + 1),
                "price_band": "medium",
                "event_flag": 0,
                "day_type": "regular_weekday",
            }
            for i in range(6)
        ]
    )
    # Perturb the final day's units_sold massively and check earlier rows & final row's lag features
    df_pert = df.copy()
    df_pert.loc[5, "units_sold"] = 9999

    f_orig = build_forecast_features(df)
    f_pert = build_forecast_features(df_pert)

    # Row 5's own lag_1_sold, roll_mean_7, expanding_mean_sold MUST NOT change when row 5 units_sold changes!
    for col in ["lag_1_sold", "roll_mean_7", "roll_median_7", "roll_std_7", "expanding_mean_sold"]:
        assert f_orig.loc[5, col] == f_pert.loc[5, col], f"Leakage detected in {col}"

    # Row 0 has no prior history
    assert pd.isna(f_orig.loc[0, "lag_1_sold"])
    assert pd.isna(f_orig.loc[0, "roll_mean_7"])
    # Row 1's lag_1_sold equals Row 0's units_sold (10)
    assert f_orig.loc[1, "lag_1_sold"] == 10


def test_lags_do_not_cross_item_boundaries():
    df = pd.DataFrame(
        [
            {
                "service_date": "2026-08-10",
                "meal_slot": "Lunch",
                "item_id": "ITEM_A",
                "units_prepared": 100,
                "units_sold": 80,
                "leftover_units": 20,
                "price_band": "low",
                "event_flag": 0,
                "day_type": "regular_weekday",
            },
            {
                "service_date": "2026-08-11",
                "meal_slot": "Lunch",
                "item_id": "ITEM_B",
                "units_prepared": 100,
                "units_sold": 50,
                "leftover_units": 50,
                "price_band": "low",
                "event_flag": 0,
                "day_type": "regular_weekday",
            },
        ]
    )
    feat = build_forecast_features(df)
    row_b = feat[feat["item_id"] == "ITEM_B"].iloc[0]
    assert pd.isna(row_b["lag_1_sold"])
    assert row_b["history_count"] == 0
