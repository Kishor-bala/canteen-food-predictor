"""Data ingestion for FreshRetailNet-LT + fulfilment_center_info.csv and synthetic canteen dev data."""

from __future__ import annotations

from pathlib import Path
import logging
import numpy as np
import pandas as pd

from canteen_planner.config import PROJECT_ROOT

logger = logging.getLogger(__name__)

TOP_FRESH_PRODUCTS = [99, 59, 484, 154, 458, 34, 244, 54]
FRESH_START_DATE = "2025-04-20"
FRESH_END_DATE = "2025-07-20"


def build_freshretail_mapped_dataset(
    center_info_path: Path | None = None,
    output_path: Path | None = None,
    start_date: str = FRESH_START_DATE,
    end_date: str = FRESH_END_DATE,
    product_ids: list[int] | None = None,
) -> pd.DataFrame:
    """Load Dingdong-Inc/FreshRetailNet-LT + fulfilment_center_info.csv and map to ML-05 schema.

    Raw source files are never mutated. Because FreshRetailNet-LT does not publish
    units_prepared or leftover_units, those fields are kept as NA and
    data_source_type is explicitly set to 'public_fresh_retail_lt'.
    """
    from datasets import load_dataset

    center_path = center_info_path or (PROJECT_ROOT / "fulfilment_center_info.csv")
    out_path = output_path or (PROJECT_ROOT / "data" / "processed" / "freshretail_mapped.csv")
    prods = product_ids or TOP_FRESH_PRODUCTS

    centers = pd.read_csv(center_path)
    center_ids = set(centers["center_id"].astype(int).tolist())

    ds = load_dataset("Dingdong-Inc/FreshRetailNet-LT")
    cols = [
        "city_id",
        "store_id",
        "product_id",
        "dt",
        "sale_amount",
        "hours_sale",
        "stock_hour6_22_cnt",
        "hours_stock_status",
        "activity_flag",
        "discount",
        "holiday_flag",
        "precpt",
        "avg_temperature",
        "avg_humidity",
        "avg_wind_level",
    ]
    tr = ds["train"].select_columns(cols).to_pandas()
    ev = ds["eval"].select_columns(cols).to_pandas()

    tr = tr[(tr["dt"] >= start_date) & (tr["dt"] <= end_date)]
    ev = ev[(ev["dt"] >= start_date) & (ev["dt"] <= end_date)]
    raw_df = pd.concat([tr, ev], ignore_index=True)

    raw_df = raw_df[
        raw_df["store_id"].isin(center_ids) & raw_df["product_id"].isin(prods)
    ].copy()
    merged = raw_df.merge(centers, left_on="store_id", right_on="center_id", how="inner")

    hs = np.vstack(merged["hours_sale"].to_numpy())
    st = np.vstack(merged["hours_stock_status"].to_numpy())

    slot_defs = {
        "Breakfast": slice(6, 11),
        "Lunch": slice(11, 16),
        "Dinner": slice(16, 22),
    }

    slot_frames = []
    for slot_name, sl in slot_defs.items():
        tmp = pd.DataFrame(
            {
                "service_date": merged["dt"].astype(str),
                "meal_slot": slot_name,
                "item_id": "FRESH_SKU_" + merged["product_id"].astype(str),
                "slot_sale_raw": hs[:, sl].sum(axis=1),
                "slot_stockout_hours": st[:, sl].sum(axis=1),
                "slot_any_stockout": (st[:, sl].sum(axis=1) > 0).astype(int),
                "activity_flag": merged["activity_flag"].astype(int),
                "discount": merged["discount"].astype(float),
                "holiday_flag": merged["holiday_flag"].astype(int),
                "precpt": merged["precpt"].astype(float),
                "avg_temperature": merged["avg_temperature"].astype(float),
                "avg_humidity": merged["avg_humidity"].astype(float),
                "op_area": merged["op_area"].astype(float),
                "center_type": merged["center_type"].astype(str),
                "store_id": merged["store_id"].astype(int),
            }
        )
        slot_frames.append(tmp)

    long_df = pd.concat(slot_frames, ignore_index=True)

    agg = (
        long_df.groupby(["service_date", "meal_slot", "item_id"], as_index=False)
        .agg(
            raw_sale_sum=("slot_sale_raw", "sum"),
            n_active_centers=("store_id", "nunique"),
            avg_op_area=("op_area", "mean"),
            dominant_center_type=("center_type", lambda s: s.mode().iloc[0]),
            stockout_hours=("slot_stockout_hours", "sum"),
            stockout_center_share=("slot_any_stockout", "mean"),
            event_flag=("activity_flag", "max"),
            avg_discount=("discount", "mean"),
            holiday_flag=("holiday_flag", "max"),
            weather_precpt=("precpt", "mean"),
            weather_temp=("avg_temperature", "mean"),
        )
    )

    # Convert 0.1-granularity fresh pack units to integer serving units (10 units per 1.0 raw unit)
    agg["units_sold"] = np.round(agg["raw_sale_sum"] * 10.0).astype(int)
    agg["units_prepared"] = pd.NA
    agg["leftover_units"] = pd.NA
    agg["other_disposal_units"] = 0

    # Censoring flag: majority of active centers (>= 50%) experienced a stockout in the slot
    agg["stockout_flag"] = (agg["stockout_center_share"] >= 0.50).astype(int)

    # Map discount level to price_band
    agg["price_band"] = np.where(
        agg["avg_discount"] < 0.85,
        "low",
        np.where(agg["avg_discount"] <= 0.96, "medium", "high"),
    )

    # Day type from real calendar + holiday_flag
    dt_idx = pd.to_datetime(agg["service_date"])
    is_weekend = dt_idx.dt.day_of_week >= 5
    agg["day_type"] = np.where(
        agg["holiday_flag"] == 1,
        "holiday",
        np.where(is_weekend, "weekend", "regular_weekday"),
    )

    agg["closure_flag"] = 0
    agg["data_source_type"] = "public_fresh_retail_lt"
    agg["manager_note"] = (
        "Mapped from Dingdong-Inc/FreshRetailNet-LT joined with fulfilment_center_info.csv "
        "(units_prepared/leftover_units unavailable in source)."
    )

    ordered_cols = [
        "service_date",
        "meal_slot",
        "item_id",
        "units_prepared",
        "units_sold",
        "leftover_units",
        "price_band",
        "event_flag",
        "day_type",
        "stockout_flag",
        "stockout_hours",
        "stockout_center_share",
        "other_disposal_units",
        "closure_flag",
        "data_source_type",
        "n_active_centers",
        "avg_op_area",
        "dominant_center_type",
        "avg_discount",
        "weather_precpt",
        "weather_temp",
        "manager_note",
    ]
    out = agg[ordered_cols].sort_values(["service_date", "meal_slot", "item_id"]).reset_index(drop=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, index=False)
    logger.info("Saved mapped FreshRetailNet-LT dataset to %s (%d rows)", out_path, len(out))
    return out


def generate_synthetic_canteen_dataset(
    seed: int = 42,
    n_days: int = 56,
    start_date: str = "2026-08-17",
    output_path: Path | None = None,
    ground_truth_path: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate a transparent, clearly labelled 8-week synthetic campus canteen dataset.

    Includes:
    - 6 menu items across Breakfast, Lunch, Snacks, Dinner (10 item-slot series).
    - Weekday, weekend, exam_week, and event_flag effects.
    - ~15% stock-out / censoring days where units_sold == units_prepared < latent_demand.
    - 3 documented inventory reconciliation anomalies (FR-01 test cases).
    - 1 unusual closure day (NFR-03) and 1 genuinely surprising demand spike day.
    - Separate ground-truth file preserving latent_demand (never exposed as feature).
    """
    rng = np.random.default_rng(seed)
    out_path = output_path or (PROJECT_ROOT / "data" / "synthetic" / "synthetic_canteen_data.csv")
    gt_path = ground_truth_path or (
        PROJECT_ROOT / "data" / "synthetic" / "synthetic_canteen_ground_truth.csv"
    )

    dates = pd.date_range(start=start_date, periods=n_days, freq="D")

    menu_specs = [
        ("Breakfast", "ITEM_IDLI", "low", 95.0),
        ("Breakfast", "ITEM_DOSA", "medium", 85.0),
        ("Breakfast", "ITEM_COFFEE", "low", 110.0),
        ("Lunch", "ITEM_MEALS", "medium", 130.0),
        ("Lunch", "ITEM_BIRYANI", "high", 105.0),
        ("Lunch", "ITEM_DOSA", "medium", 80.0),
        ("Snacks", "ITEM_SAMOSA", "low", 120.0),
        ("Snacks", "ITEM_COFFEE", "low", 135.0),
        ("Dinner", "ITEM_MEALS", "medium", 90.0),
        ("Dinner", "ITEM_DOSA", "medium", 75.0),
    ]

    # Predefined calendar features
    event_dates = {
        dates[10].strftime("%Y-%m-%d"),  # Tech symposium
        dates[24].strftime("%Y-%m-%d"),  # Cultural fest day 1
        dates[25].strftime("%Y-%m-%d"),  # Cultural fest day 2
        dates[45].strftime("%Y-%m-%d"),  # Sports meet
    }
    exam_dates = {
        dates[d].strftime("%Y-%m-%d") for d in range(32, 38)
    }
    closure_date = dates[20].strftime("%Y-%m-%d")      # Unexpected campus power/water maintenance closure
    surprise_date = dates[41].strftime("%Y-%m-%d")     # Unannounced inter-college workshop visit spike

    rows = []
    gt_rows = []

    for day_idx, dt in enumerate(dates):
        dt_str = dt.strftime("%Y-%m-%d")
        dow = dt.dayofweek  # 0=Mon..6=Sun
        is_weekend = dow >= 5
        event_flag = 1 if dt_str in event_dates else 0

        if dt_str == closure_date:
            day_type = "closure"
        elif dt_str in exam_dates:
            day_type = "exam_week"
        elif is_weekend:
            day_type = "weekend"
        else:
            day_type = "regular_weekday"

        # Weekday seasonality multiplier
        dow_mult = [1.05, 1.02, 1.08, 1.00, 0.96, 0.58, 0.48][dow]

        for slot, item_id, price_band, base_mean in menu_specs:
            if dt_str == closure_date:
                latent = 0
                prepared = 0
                sold = 0
                leftover = 0
                stockout = 0
                note = "Synthetic closure day: kitchen closed for scheduled maintenance."
            else:
                mu = base_mean * dow_mult
                if day_type == "exam_week":
                    # Students eat quick snacks/coffee more, heavy lunch slightly less
                    mu *= 1.18 if item_id in ("ITEM_COFFEE", "ITEM_SAMOSA") else 0.90
                if event_flag == 1:
                    mu *= 1.32
                if dt_str == surprise_date:
                    # Documented surprising demand day (unannounced visiting delegation)
                    mu *= 1.48

                # Slight positive weekly trend over semester ramp-up
                mu *= 1.0 + 0.0015 * day_idx

                # Overdispersed count demand via Gamma-Poisson
                shape = 18.0
                lam = rng.gamma(shape=shape, scale=mu / shape)
                latent = int(rng.poisson(lam))

                # Manager heuristic preparation (typically ~15% buffer above baseline, with occasional tight caps)
                planned = (
                    round((base_mean * dow_mult * (1.28 if event_flag else 1.15)) / 5.0) * 5
                )
                # Deliberately under-prep popular items on ~14% of busy services to induce stockouts
                if rng.random() < 0.14 and item_id in ("ITEM_BIRYANI", "ITEM_DOSA", "ITEM_SAMOSA", "ITEM_MEALS"):
                    planned = max(10, int(round((mu * 0.85) / 5.0) * 5))
                prepared = int(max(0, planned))

                sold = int(min(prepared, latent))
                leftover = int(prepared - sold)
                stockout = int(latent > prepared)
                note = (
                    "Surprising unannounced workshop demand spike."
                    if dt_str == surprise_date
                    else ""
                )

            rows.append(
                {
                    "service_date": dt_str,
                    "meal_slot": slot,
                    "item_id": item_id,
                    "units_prepared": prepared,
                    "units_sold": sold,
                    "leftover_units": leftover,
                    "price_band": price_band,
                    "event_flag": event_flag,
                    "day_type": day_type,
                    "stockout_flag": stockout,
                    "other_disposal_units": 0,
                    "closure_flag": 1 if dt_str == closure_date else 0,
                    "data_source_type": "synthetic_canteen",
                    "manager_note": note,
                }
            )
            gt_rows.append(
                {
                    "service_date": dt_str,
                    "meal_slot": slot,
                    "item_id": item_id,
                    "latent_demand": latent,
                    "stockout_flag": stockout,
                    "data_source_type": "synthetic_canteen_ground_truth",
                }
            )

    df = pd.DataFrame(rows)
    gt_df = pd.DataFrame(gt_rows)

    # Inject 3 deliberate FR-01 reconciliation mismatches (raw errors for detection)
    mismatch_indices = [12, 87, 214]
    for idx in mismatch_indices:
        if df.loc[idx, "leftover_units"] >= 3:
            df.loc[idx, "leftover_units"] -= 3
            df.loc[idx, "manager_note"] = (
                "SYNTHETIC RECONCILIATION ANOMALY: unlogged 3-unit discrepancy for FR-01 test."
            )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    gt_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
    gt_df.to_csv(gt_path, index=False)
    logger.info(
        "Generated synthetic canteen dataset (%d rows) and ground truth (%d rows).",
        len(df),
        len(gt_df),
    )
    return df, gt_df
