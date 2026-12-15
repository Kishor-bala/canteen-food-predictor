"""Unit tests for FR-03 & AT-01 stock-out censoring detection."""

import pandas as pd
from canteen_planner.censoring import (
    flag_censoring,
    split_uncensored_and_censored,
    summarize_censoring,
)


def test_censoring_flags_confirmed_possible_uncensored_and_closed():
    df = pd.DataFrame(
        [
            {
                "service_date": "2026-08-17",
                "meal_slot": "Lunch",
                "item_id": "ITEM_BIRYANI",
                "units_prepared": 100,
                "units_sold": 100,
                "leftover_units": 0,
                "stockout_flag": 1,
                "day_type": "regular_weekday",
                "closure_flag": 0,
            },
            {
                "service_date": "2026-08-18",
                "meal_slot": "Lunch",
                "item_id": "ITEM_BIRYANI",
                "units_prepared": 100,
                "units_sold": 100,
                "leftover_units": 0,
                "stockout_flag": 0,
                "day_type": "regular_weekday",
                "closure_flag": 0,
            },
            {
                "service_date": "2026-08-19",
                "meal_slot": "Lunch",
                "item_id": "ITEM_BIRYANI",
                "units_prepared": 100,
                "units_sold": 82,
                "leftover_units": 18,
                "stockout_flag": 0,
                "day_type": "regular_weekday",
                "closure_flag": 0,
            },
            {
                "service_date": "2026-08-20",
                "meal_slot": "Lunch",
                "item_id": "ITEM_BIRYANI",
                "units_prepared": 0,
                "units_sold": 0,
                "leftover_units": 0,
                "stockout_flag": 0,
                "day_type": "closure",
                "closure_flag": 1,
            },
        ]
    )
    out = flag_censoring(df)
    assert list(out["censoring_status"]) == [
        "censored_confirmed",
        "possible_censored",
        "uncensored",
        "closed_service",
    ]
    assert pd.isna(out.loc[0, "target_for_exact_training"])
    assert pd.isna(out.loc[1, "target_for_exact_training"])
    assert out.loc[2, "target_for_exact_training"] == 82

    unc, cen = split_uncensored_and_censored(out)
    assert len(unc) == 1
    assert len(cen) == 2

    summary = summarize_censoring(out)
    assert summary.loc[0, "censored_total"] == 2
