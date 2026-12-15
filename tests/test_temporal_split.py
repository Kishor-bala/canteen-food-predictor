"""Tests verifying strict chronological splitting without date overlap."""

import pandas as pd
from canteen_planner.features import chronological_split


def test_chronological_split_has_strict_date_ordering_and_no_date_mixing():
    rows = []
    for i in range(20):
        dt = f"2026-09-{1 + i:02d}"
        for item in ["ITEM_A", "ITEM_B"]:
            rows.append(
                {
                    "service_date": dt,
                    "meal_slot": "Lunch",
                    "item_id": item,
                    "units_prepared": 100,
                    "units_sold": 70 + i,
                    "leftover_units": 30 - i,
                    "price_band": "medium",
                    "event_flag": 0,
                    "day_type": "regular_weekday",
                }
            )
    df = pd.DataFrame(rows)
    train_df, val_df, cal_df, test_df, bounds = chronological_split(df)

    assert bounds.train_end < bounds.val_start
    assert bounds.val_end < bounds.cal_start
    assert bounds.cal_end < bounds.test_start

    # Ensure no date appears in more than one split
    date_sets = [
        set(train_df["service_date"]),
        set(val_df["service_date"]),
        set(cal_df["service_date"]),
        set(test_df["service_date"]),
    ]
    for i in range(len(date_sets)):
        for j in range(i + 1, len(date_sets)):
            assert date_sets[i].isdisjoint(date_sets[j])

    assert len(train_df) + len(val_df) + len(cal_df) + len(test_df) == len(df)
