"""FR-04 Three-policy simulation on the same chronological holdout window."""

from __future__ import annotations

import numpy as np
import pandas as pd

from canteen_planner.config import CostAssumption
from canteen_planner.optimiser import (
    _snap_to_constraints,
    compute_service_cost,
    recommend_preparation_quantity,
)
from canteen_planner.uncertainty import ResidualCalibrator


def simulate_three_policies(
    test_df: pd.DataFrame,
    y_pred_test: np.ndarray,
    calibrator: ResidualCalibrator,
    item_costs: dict[str, CostAssumption],
    default_cost: CostAssumption,
    train_item_slot_medians: dict[tuple[str, str], float] | None = None,
    demand_col: str = "units_sold",
    exclude_censored: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare Current/Simple, Forecast-Only, and Cost-Aware policies on the exact same test window.

    When exclude_censored=True and demand_col=='units_sold', censored days are excluded
    from exact-demand scoring so observed stock-out sales are never treated as true demand.
    When demand_col=='latent_demand' (synthetic ground truth only), all non-closed test
    days can be evaluated directly.
    """
    work = test_df.copy().reset_index(drop=True)
    work["_pred"] = np.asarray(y_pred_test, dtype=float)
    work = work[work.get("closure_flag", 0) == 0].copy()

    if exclude_censored and demand_col == "units_sold" and "censoring_status" in work.columns:
        work = work[work["censoring_status"] == "uncensored"].copy()

    if len(work) == 0:
        return pd.DataFrame(), pd.DataFrame()

    medians = train_item_slot_medians or {}
    detail_rows = []

    for _, row in work.iterrows():
        item_id = str(row["item_id"])
        slot = str(row["meal_slot"])
        cfg = item_costs.get(item_id, default_cost)
        demand = float(row[demand_col])
        pred = float(max(0.0, row["_pred"]))

        # Policy 1: Current / Simple (historical prepared if observed & valid, else training median)
        if pd.notna(row.get("units_prepared")) and float(row["units_prepared"]) >= 0:
            q_current_raw = float(row["units_prepared"])
        else:
            q_current_raw = float(medians.get((item_id, slot), pred))
        q_current, _, _ = _snap_to_constraints(
            q_current_raw, cfg.min_prep, cfg.max_safe_preparation, cfg.batch_size
        )

        # Policy 2: Forecast-Only (point forecast snapped to constraints)
        q_forecast, _, _ = _snap_to_constraints(
            pred, cfg.min_prep, cfg.max_safe_preparation, cfg.batch_size
        )

        # Policy 3: Cost-Aware (calibrated critical fractile + constraints)
        rec = recommend_preparation_quantity(item_id, pred, calibrator, cfg, is_closed=False)
        q_cost_aware = rec.recommended_qty

        for policy_name, q in [
            ("1_Current_Simple", q_current),
            ("2_Forecast_Only", q_forecast),
            ("3_Cost_Aware", q_cost_aware),
        ]:
            wu, su, wc, sc, tc = compute_service_cost(
                q, demand, cfg.overage_cost_per_unit, cfg.underage_cost_per_unit
            )
            detail_rows.append(
                {
                    "service_date": str(row["service_date"]),
                    "meal_slot": slot,
                    "item_id": item_id,
                    "policy": policy_name,
                    "prepared_qty": int(q),
                    "simulated_demand": round(demand, 2),
                    "waste_units": round(wu, 2),
                    "shortage_units": round(su, 2),
                    "waste_cost": round(wc, 2),
                    "lost_sales_cost": round(sc, 2),
                    "total_cost": round(tc, 2),
                    "stockout_occurred": int(su > 0),
                    "leftover_occurred": int(wu > 0),
                }
            )

    detail_df = pd.DataFrame(detail_rows)
    summary_df = (
        detail_df.groupby("policy", as_index=False)
        .agg(
            services_evaluated=("prepared_qty", "count"),
            total_prepared_units=("prepared_qty", "sum"),
            total_simulated_demand=("simulated_demand", "sum"),
            total_waste_units=("waste_units", "sum"),
            total_shortage_units=("shortage_units", "sum"),
            total_waste_cost=("waste_cost", "sum"),
            total_lost_sales_cost=("lost_sales_cost", "sum"),
            total_cost=("total_cost", "sum"),
            stockout_rate=("stockout_occurred", "mean"),
            leftover_rate=("leftover_occurred", "mean"),
        )
        .sort_values("policy")
        .reset_index(drop=True)
    )
    summary_df["stockout_rate"] = summary_df["stockout_rate"].round(4)
    summary_df["leftover_rate"] = summary_df["leftover_rate"].round(4)
    summary_df["time_horizon"] = (
        f"{work['service_date'].min()} to {work['service_date'].max()}"
    )
    summary_df["evaluation_basis"] = (
        f"SIMULATION ({demand_col}, exclude_censored={exclude_censored}) — NOT ACTUAL SAVINGS"
    )
    return summary_df, detail_df
