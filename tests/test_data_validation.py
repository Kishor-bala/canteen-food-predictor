"""Unit tests for input schema and data validation."""

import pandas as pd
from canteen_planner.data_validation import validate_canteen_dataframe


def _sample_valid_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "service_date": "2026-08-17",
                "meal_slot": "Lunch",
                "item_id": "ITEM_DOSA",
                "units_prepared": 100,
                "units_sold": 90,
                "leftover_units": 10,
                "price_band": "medium",
                "event_flag": 0,
                "day_type": "regular_weekday",
                "data_source_type": "synthetic_canteen",
            }
        ]
    )


def test_valid_minimum_schema_passes():
    report = validate_canteen_dataframe(_sample_valid_df())
    assert report.is_valid
    assert report.blocking_errors == []


def test_missing_required_column_fails():
    df = _sample_valid_df().drop(columns=["item_id"])
    report = validate_canteen_dataframe(df)
    assert not report.is_valid
    assert any("item_id" in e for e in report.blocking_errors)


def test_negative_units_rejected():
    df = _sample_valid_df()
    df.loc[0, "units_sold"] = -5
    report = validate_canteen_dataframe(df)
    assert not report.is_valid
    assert any("negative" in e.lower() for e in report.blocking_errors)


def test_sold_greater_than_prepared_without_note_rejected():
    df = _sample_valid_df()
    df.loc[0, "units_sold"] = 120
    report = validate_canteen_dataframe(df)
    assert not report.is_valid
    assert any("units_sold > units_prepared" in e for e in report.blocking_errors)


def test_duplicate_business_keys_flagged_as_warning():
    df = pd.concat([_sample_valid_df(), _sample_valid_df()], ignore_index=True)
    report = validate_canteen_dataframe(df)
    assert report.is_valid
    assert report.duplicate_business_keys == 1
    assert report.duplicate_exact_rows == 1
