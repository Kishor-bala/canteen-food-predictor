"""Leakage-free feature engineering and chronological splitting for ML-05."""

from __future__ import annotations

from dataclasses import dataclass
import logging
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

CATEGORICAL_FEATURES = ["item_id", "meal_slot", "price_band", "day_type"]
NUMERIC_FEATURES = [
    "event_flag",
    "weekday",
    "is_weekend",
    "day_of_month",
    "dow_sin",
    "dow_cos",
    "lag_1_sold",
    "lag_7_sold",
    "roll_mean_7",
    "roll_median_7",
    "roll_std_7",
    "roll_mean_14",
    "expanding_mean_sold",
    "censoring_rate_lag7",
    "history_count",
]
OPTIONAL_CONTEXT_FEATURES = [
    "avg_op_area",
    "avg_discount",
    "weather_precpt",
    "weather_temp",
]


@dataclass(frozen=True)
class TemporalSplitBoundaries:
    """Chronological split dates and row counts."""

    train_start: str
    train_end: str
    val_start: str
    val_end: str
    cal_start: str
    cal_end: str
    test_start: str
    test_end: str
    n_train: int
    n_val: int
    n_cal: int
    n_test: int


def build_forecast_features(
    df: pd.DataFrame,
    low_history_threshold: int = 7,
) -> pd.DataFrame:
    """Construct strictly forecast-time features with zero target leakage.

    All lagged and rolling features are grouped by (item_id, meal_slot), sorted
    chronologically by service_date, and shifted by >= 1 step so the target row's
    units_sold, leftover_units, or stockout_flag never enter its own features.
    """
    work = df.copy()
    work["service_date"] = pd.to_datetime(work["service_date"]).dt.strftime("%Y-%m-%d")
    work = work.sort_values(["item_id", "meal_slot", "service_date"]).reset_index(drop=True)

    dt = pd.to_datetime(work["service_date"])
    work["weekday"] = dt.dt.day_of_week.astype(int)
    work["is_weekend"] = (work["weekday"] >= 5).astype(int)
    work["day_of_month"] = dt.dt.day.astype(int)
    work["dow_sin"] = np.sin(2.0 * np.pi * work["weekday"] / 7.0)
    work["dow_cos"] = np.cos(2.0 * np.pi * work["weekday"] / 7.0)

    # Shifted demand history within each (item_id, meal_slot) series
    grp = work.groupby(["item_id", "meal_slot"], sort=False)

    # Use uncensored/observed sales proxy only from strictly past dates (shift >= 1)
    work["_past_sold"] = grp["units_sold"].shift(1)
    work["lag_1_sold"] = work["_past_sold"]
    work["lag_7_sold"] = grp["units_sold"].shift(7)

    work["roll_mean_7"] = grp["units_sold"].transform(
        lambda s: s.shift(1).rolling(window=7, min_periods=1).mean()
    )
    work["roll_median_7"] = grp["units_sold"].transform(
        lambda s: s.shift(1).rolling(window=7, min_periods=1).median()
    )
    work["roll_std_7"] = (
        grp["units_sold"]
        .transform(lambda s: s.shift(1).rolling(window=7, min_periods=2).std())
        .fillna(0.0)
    )
    work["roll_mean_14"] = grp["units_sold"].transform(
        lambda s: s.shift(1).rolling(window=14, min_periods=1).mean()
    )
    work["expanding_mean_sold"] = grp["units_sold"].transform(
        lambda s: s.shift(1).expanding(min_periods=1).mean()
    )

    if "is_censored" in work.columns:
        cen_num = work["is_censored"].astype(float)
    elif "stockout_flag" in work.columns:
        cen_num = pd.to_numeric(work["stockout_flag"], errors="coerce").fillna(0.0)
    else:
        cen_num = pd.Series(0.0, index=work.index)
    work["_cen_num"] = cen_num
    work["censoring_rate_lag7"] = (
        work.groupby(["item_id", "meal_slot"], sort=False)["_cen_num"]
        .transform(lambda s: s.shift(1).rolling(window=7, min_periods=1).mean())
        .fillna(0.0)
    )

    work["history_count"] = grp.cumcount()
    work["is_cold_start"] = (work["history_count"] < low_history_threshold).astype(int)

    # Ensure optional context features exist cleanly when present or absent
    for col in OPTIONAL_CONTEXT_FEATURES:
        if col not in work.columns:
            work[col] = np.nan

    work = work.drop(columns=["_past_sold", "_cen_num"])
    work = work.sort_values(["service_date", "meal_slot", "item_id"]).reset_index(drop=True)
    return work


def chronological_split(
    df: pd.DataFrame,
    train_frac: float = 0.65,
    val_frac: float = 0.15,
    cal_frac: float = 0.10,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, TemporalSplitBoundaries]:
    """Split DataFrame strictly chronologically by unique service_date.

    All rows sharing the same service_date are placed into the exact same split.
    """
    unique_dates = sorted(df["service_date"].astype(str).unique().tolist())
    n_dates = len(unique_dates)
    if n_dates < 8:
        raise ValueError(
            f"Need at least 8 unique service dates for train/val/cal/test split; got {n_dates}."
        )

    i_train = max(1, int(round(n_dates * train_frac)))
    i_val = max(i_train + 1, int(round(n_dates * (train_frac + val_frac))))
    i_cal = max(i_val + 1, int(round(n_dates * (train_frac + val_frac + cal_frac))))
    if i_cal >= n_dates:
        i_cal = n_dates - 1
        i_val = min(i_val, i_cal - 1)
        i_train = min(i_train, i_val - 1)

    train_dates = set(unique_dates[:i_train])
    val_dates = set(unique_dates[i_train:i_val])
    cal_dates = set(unique_dates[i_val:i_cal])
    test_dates = set(unique_dates[i_cal:])

    s_dates = df["service_date"].astype(str)
    train_df = df[s_dates.isin(train_dates)].copy()
    val_df = df[s_dates.isin(val_dates)].copy()
    cal_df = df[s_dates.isin(cal_dates)].copy()
    test_df = df[s_dates.isin(test_dates)].copy()

    bounds = TemporalSplitBoundaries(
        train_start=min(train_dates),
        train_end=max(train_dates),
        val_start=min(val_dates),
        val_end=max(val_dates),
        cal_start=min(cal_dates),
        cal_end=max(cal_dates),
        test_start=min(test_dates),
        test_end=max(test_dates),
        n_train=len(train_df),
        n_val=len(val_df),
        n_cal=len(cal_df),
        n_test=len(test_df),
    )
    logger.info(
        "Chronological split: train=%s..%s (%d), val=%s..%s (%d), cal=%s..%s (%d), test=%s..%s (%d)",
        bounds.train_start,
        bounds.train_end,
        bounds.n_train,
        bounds.val_start,
        bounds.val_end,
        bounds.n_val,
        bounds.cal_start,
        bounds.cal_end,
        bounds.n_cal,
        bounds.test_start,
        bounds.test_end,
        bounds.n_test,
    )
    return train_df, val_df, cal_df, test_df, bounds
