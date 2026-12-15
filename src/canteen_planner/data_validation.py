"""Input schema and value validation for ML-05 Smart Canteen Food Waste Planner."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable
import logging
import pandas as pd

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS: tuple[str, ...] = (
    "service_date",
    "meal_slot",
    "item_id",
    "units_prepared",
    "units_sold",
    "leftover_units",
    "price_band",
    "event_flag",
    "day_type",
)

OPTIONAL_COLUMNS: tuple[str, ...] = (
    "stockout_flag",
    "stockout_time",
    "service_end_time",
    "other_disposal_units",
    "unit_cost",
    "shortage_penalty_per_unit",
    "shelf_life_hours",
    "max_safe_preparation",
    "data_source_type",
    "closure_flag",
    "manager_note",
    "stockout_hours",
    "weather_precpt",
    "weather_temp",
)

VALID_PRICE_BANDS: set[str] = {"low", "medium", "high"}
VALID_MEAL_SLOTS: set[str] = {"Breakfast", "Lunch", "Snacks", "Dinner"}


@dataclass
class ValidationReport:
    """Structured validation result separating blocking errors from warnings."""

    is_valid: bool
    row_count: int
    blocking_errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    missing_counts: dict[str, int] = field(default_factory=dict)
    duplicate_business_keys: int = 0
    duplicate_exact_rows: int = 0


def validate_canteen_dataframe(
    df: pd.DataFrame,
    allow_missing_prep_for_external_proxy: bool = True,
) -> ValidationReport:
    """Validate an input DataFrame against the ML-05 minimum schema and operational rules.

    Distinguishes blocking errors (missing required columns, empty data, invalid dates,
    negative unit counts, or sold > prepared without documented exception) from
    warnings (duplicate business keys, missing optional metadata, external proxy
    missing prep/leftover logs).
    """
    blocking_errors: list[str] = []
    warnings: list[str] = []

    if df is None or df.empty:
        return ValidationReport(
            is_valid=False,
            row_count=0,
            blocking_errors=["Dataset is empty; at least one record is required."],
        )

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        blocking_errors.append(
            f"Missing required schema column(s): {', '.join(missing_cols)}"
        )
        return ValidationReport(
            is_valid=False,
            row_count=len(df),
            blocking_errors=blocking_errors,
        )

    work = df.copy()
    missing_counts = {col: int(work[col].isna().sum()) for col in work.columns}

    # Date validation
    parsed_dates = pd.to_datetime(work["service_date"], errors="coerce")
    bad_dates = int(parsed_dates.isna().sum())
    if bad_dates > 0:
        blocking_errors.append(f"Found {bad_dates} row(s) with invalid or unparseable service_date.")

    # Item & slot presence
    if work["item_id"].isna().any() or (work["item_id"].astype(str).str.strip() == "").any():
        blocking_errors.append("Found blank or missing item_id values.")
    if work["meal_slot"].isna().any() or (work["meal_slot"].astype(str).str.strip() == "").any():
        blocking_errors.append("Found blank or missing meal_slot values.")
    else:
        unknown_slots = set(work["meal_slot"].dropna().astype(str)) - VALID_MEAL_SLOTS
        if unknown_slots:
            warnings.append(
                f"Non-standard meal_slot values detected: {sorted(unknown_slots)}"
            )

    # Price band check
    if work["price_band"].notna().any():
        bad_bands = set(work["price_band"].dropna().astype(str).str.lower()) - VALID_PRICE_BANDS
        if bad_bands:
            warnings.append(
                f"Non-standard price_band values detected: {sorted(bad_bands)}"
            )

    # Numeric non-negativity checks
    for num_col in ("units_sold", "units_prepared", "leftover_units"):
        vals = pd.to_numeric(work[num_col], errors="coerce")
        if num_col == "units_sold":
            if vals.isna().any():
                blocking_errors.append("units_sold contains missing or non-numeric values.")
            elif (vals < 0).any():
                blocking_errors.append("units_sold cannot be negative.")
        else:
            non_null = vals.dropna()
            if (non_null < 0).any():
                blocking_errors.append(f"{num_col} cannot be negative.")
            n_missing = int(vals.isna().sum())
            if n_missing > 0:
                is_external_proxy = (
                    allow_missing_prep_for_external_proxy
                    and "data_source_type" in work.columns
                    and work.loc[vals.isna(), "data_source_type"]
                    .astype(str)
                    .isin(["public_fresh_retail_lt", "external_proxy"])
                    .all()
                )
                if is_external_proxy:
                    warnings.append(
                        f"{num_col} is unavailable for {n_missing} external proxy row(s) "
                        "(e.g., FreshRetailNet-LT); FR-01 reconciliation marked N/A for those rows."
                    )
                else:
                    blocking_errors.append(
                        f"{num_col} has {n_missing} missing/non-numeric value(s) in canteen records."
                    )

    if "other_disposal_units" in work.columns:
        disp = pd.to_numeric(work["other_disposal_units"], errors="coerce").fillna(0)
        if (disp < 0).any():
            blocking_errors.append("other_disposal_units cannot be negative.")

    # Sold > prepared check (where prepared is present)
    sold_num = pd.to_numeric(work["units_sold"], errors="coerce")
    prep_num = pd.to_numeric(work["units_prepared"], errors="coerce")
    has_both = sold_num.notna() & prep_num.notna()
    sold_gt_prep = has_both & (sold_num > prep_num)
    if sold_gt_prep.any():
        if "manager_note" in work.columns:
            unexplained = sold_gt_prep & work["manager_note"].isna()
        else:
            unexplained = sold_gt_prep
        if unexplained.any():
            blocking_errors.append(
                f"Found {int(unexplained.sum())} row(s) where units_sold > units_prepared "
                "without a documented exception in manager_note."
            )
        else:
            warnings.append(
                f"Found {int(sold_gt_prep.sum())} row(s) with units_sold > units_prepared "
                "(documented via manager_note)."
            )

    # Event flag validation
    ev_num = pd.to_numeric(work["event_flag"], errors="coerce")
    if ev_num.isna().any() or (~ev_num.isin([0, 1])).any():
        blocking_errors.append("event_flag must be binary (0 or 1).")

    # Duplicate exact rows and business keys
    dup_exact = int(work.duplicated().sum())
    if dup_exact > 0:
        warnings.append(f"Detected {dup_exact} exact duplicate row(s).")

    key_cols = ["service_date", "meal_slot", "item_id"]
    dup_keys = int(work.duplicated(subset=key_cols).sum())
    if dup_keys > 0:
        warnings.append(
            f"Detected {dup_keys} duplicate business-key row(s) on (service_date, meal_slot, item_id)."
        )

    is_valid = len(blocking_errors) == 0
    logger.info(
        "Validation finished: valid=%s rows=%d errors=%d warnings=%d",
        is_valid,
        len(work),
        len(blocking_errors),
        len(warnings),
    )
    return ValidationReport(
        is_valid=is_valid,
        row_count=len(work),
        blocking_errors=blocking_errors,
        warnings=warnings,
        missing_counts=missing_counts,
        duplicate_business_keys=dup_keys,
        duplicate_exact_rows=dup_exact,
    )
