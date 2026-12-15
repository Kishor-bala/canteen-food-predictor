"""Tests for canteen setup advisor, custom CSV adapter, and live forecasting."""

import pandas as pd

from canteen_planner.canteen_advisor import CANTEEN_PROFILES, build_starter_template_df
from canteen_planner.censoring import flag_censoring
from canteen_planner.data_validation import validate_canteen_dataframe
from canteen_planner.features import build_forecast_features
from canteen_planner.live_predict import adapt_uploaded_csv, fit_live_model_on_dataframe
from canteen_planner.preprocessing import canonicalise_dataframe


def test_starter_template_builder_and_live_prediction():
    df = build_starter_template_df(
        canteen_type="College / University Campus Canteen",
        daily_footfall=500,
        selected_slots=["Breakfast", "Lunch", "Snacks"],
        days=14,
    )
    assert len(df) > 0
    val = validate_canteen_dataframe(df)
    assert val.is_valid

    feat = build_forecast_features(flag_censoring(canonicalise_dataframe(df)))
    mdl, cal, label, used_fb = fit_live_model_on_dataframe(feat)
    preds = mdl.predict(feat.tail(5))
    assert len(preds) == 5
    assert (preds >= 0).all()
    assert len(label) > 0


def test_adapt_uploaded_pos_csv_aggregates_and_predicts():
    raw_pos = pd.DataFrame(
        [
            {"Date": "15-09-2025", "Meal_Time": "Lunch", "Item": "Bisibele Bath", "Quantity": 1, "Price": 25},
            {"Date": "15-09-2025", "Meal_Time": "Lunch", "Item": "Bisibele Bath", "Quantity": 2, "Price": 25},
            {"Date": "16-09-2025", "Meal_Time": "Lunch", "Item": "Bisibele Bath", "Quantity": 4, "Price": 25},
        ]
    )
    adapted = adapt_uploaded_csv(
        raw_pos,
        date_col="Date",
        item_col="Item",
        sold_col="Quantity",
        slot_col="Meal_Time",
        price_col="Price",
    )
    assert len(adapted) == 2
    assert adapted.loc[0, "units_sold"] == 3
    val = validate_canteen_dataframe(adapted)
    assert val.is_valid
    assert len(CANTEEN_PROFILES) == 4
