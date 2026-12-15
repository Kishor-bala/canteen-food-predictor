"""On-the-fly column mapping, aggregation, and safe live model fitting for user datasets."""

from __future__ import annotations

import logging
import numpy as np
import pandas as pd

from canteen_planner.baselines import RollingMeanBaseline
from canteen_planner.censoring import flag_censoring
from canteen_planner.features import build_forecast_features, chronological_split
from canteen_planner.models import fit_candidate_models
from canteen_planner.preprocessing import canonicalise_dataframe
from canteen_planner.uncertainty import ResidualCalibrator

logger = logging.getLogger(__name__)


def adapt_uploaded_csv(
    raw_df: pd.DataFrame,
    date_col: str,
    item_col: str,
    sold_col: str,
    slot_col: str | None = None,
    prepared_col: str | None = None,
    leftover_col: str | None = None,
    event_col: str | None = None,
    day_type_col: str | None = None,
    price_col: str | None = None,
    stockout_col: str | None = None,
) -> pd.DataFrame:
    """Normalise and aggregate any uploaded POS or canteen log into the ML-05 schema."""
    work = raw_df.copy()
    parsed_dt = pd.to_datetime(work[date_col], dayfirst=True, errors="coerce")
    if parsed_dt.isna().mean() > 0.5:
        parsed_dt = pd.to_datetime(work[date_col], errors="coerce")

    mapped = pd.DataFrame(
        {
            "service_date": parsed_dt.dt.strftime("%Y-%m-%d"),
            "meal_slot": (
                work[slot_col].astype(str).str.strip()
                if slot_col and slot_col != "(Auto: Lunch)"
                else "Lunch"
            ),
            "item_id": work[item_col].astype(str).str.strip(),
            "units_sold": pd.to_numeric(work[sold_col], errors="coerce").fillna(0.0),
        }
    )

    if prepared_col and prepared_col != "(Not recorded)":
        mapped["units_prepared"] = pd.to_numeric(work[prepared_col], errors="coerce")
    else:
        mapped["units_prepared"] = pd.NA

    if leftover_col and leftover_col != "(Not recorded)":
        mapped["leftover_units"] = pd.to_numeric(work[leftover_col], errors="coerce")
    else:
        mapped["leftover_units"] = pd.NA

    if event_col and event_col != "(None / 0)":
        mapped["event_flag"] = pd.to_numeric(work[event_col], errors="coerce").fillna(0).astype(int).clip(0, 1)
    else:
        mapped["event_flag"] = 0

    if day_type_col and day_type_col != "(Auto from date)":
        mapped["day_type"] = work[day_type_col].astype(str).str.strip()
    else:
        mapped["day_type"] = np.where(parsed_dt.dt.day_of_week >= 5, "weekend", "regular_weekday")

    if price_col and price_col != "(Default: medium)":
        pvals = pd.to_numeric(work[price_col], errors="coerce")
        if pvals.notna().all() and pvals.nunique() > 3:
            q1, q2 = pvals.quantile(0.33), pvals.quantile(0.66)
            mapped["price_band"] = np.where(pvals <= q1, "low", np.where(pvals <= q2, "medium", "high"))
        else:
            mapped["price_band"] = work[price_col].astype(str).str.lower()
    else:
        mapped["price_band"] = "medium"

    if stockout_col and stockout_col != "(Not recorded)":
        mapped["stockout_flag"] = pd.to_numeric(work[stockout_col], errors="coerce").fillna(0).astype(int).clip(0, 1)
    else:
        mapped["stockout_flag"] = 0

    mapped = mapped.dropna(subset=["service_date"]).copy()

    # If transaction-level POS rows exist (multiple rows per date+slot+item), aggregate cleanly
    dup_count = mapped.duplicated(subset=["service_date", "meal_slot", "item_id"]).sum()
    if dup_count > 0:
        agg_dict: dict = {
            "units_sold": "sum",
            "event_flag": "max",
            "day_type": "first",
            "price_band": "first",
            "stockout_flag": "max",
        }
        if mapped["units_prepared"].notna().any():
            agg_dict["units_prepared"] = "sum"
        else:
            agg_dict["units_prepared"] = "first"
        if mapped["leftover_units"].notna().any():
            agg_dict["leftover_units"] = "sum"
        else:
            agg_dict["leftover_units"] = "first"

        mapped = (
            mapped.groupby(["service_date", "meal_slot", "item_id"], as_index=False)
            .agg(agg_dict)
        )

    mapped["other_disposal_units"] = 0
    mapped["closure_flag"] = 0
    mapped["data_source_type"] = (
        "external_proxy" if mapped["units_prepared"].isna().all() else "user_uploaded_csv"
    )
    mapped["manager_note"] = "Uploaded by user via guided web app"
    return mapped.sort_values(["service_date", "meal_slot", "item_id"]).reset_index(drop=True)


def fit_live_model_on_dataframe(
    feat_df: pd.DataFrame,
    seed: int = 42,
) -> tuple[object, ResidualCalibrator, str, bool]:
    """Fit an ML model + calibrator safely on user-supplied data, or fall back to baseline."""
    n_dates = feat_df["service_date"].nunique()
    if len(feat_df) < 20 or n_dates < 8:
        base = RollingMeanBaseline().fit(feat_df)
        preds = base.predict(feat_df)
        resids = feat_df["units_sold"].to_numpy(dtype=float) - preds
        if len(resids) < 3:
            resids = np.array([-5.0, 0.0, 5.0])
        cal = ResidualCalibrator(global_residuals=resids, confidence_level=0.80)
        return base, cal, f"{base.name} (lightweight mode: {n_dates} dates)", True

    train_df, val_df, cal_df, _, _ = chronological_split(feat_df)
    candidates = fit_candidate_models(train_df, uncensored_only=True, random_seed=seed)
    base = RollingMeanBaseline().fit(train_df)

    # Pick lowest validation MAE
    best_name = base.name
    best_model: object = base
    val_unc = val_df[val_df["censoring_status"] == "uncensored"]
    eval_df = val_unc if len(val_unc) >= 3 else val_df
    best_mae = float(np.mean(np.abs(eval_df["units_sold"].to_numpy() - base.predict(eval_df))))

    for name, mdl in candidates.items():
        mae = float(np.mean(np.abs(eval_df["units_sold"].to_numpy() - mdl.predict(eval_df))))
        if mae < best_mae:
            best_mae = mae
            best_name = name
            best_model = mdl

    cal_pred = best_model.predict(cal_df)
    calibrator = ResidualCalibrator.fit(cal_df, cal_pred, confidence_level=0.80)
    return best_model, calibrator, f"{best_name} (trained live on your data)", False
