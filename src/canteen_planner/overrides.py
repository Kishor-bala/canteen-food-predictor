"""FR-05 Manager override validation, cost trade-off calculation, and audit persistence."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import logging
import os
import numpy as np
import pandas as pd

from canteen_planner.config import CostAssumption, PROJECT_ROOT
from canteen_planner.uncertainty import ResidualCalibrator

logger = logging.getLogger(__name__)


@dataclass
class OverrideRecord:
    """Validated manager override entry."""

    service_date: str
    meal_slot: str
    item_id: str
    model_version: str
    recommended_qty: int
    overridden_qty: int
    reason: str
    user_role: str = "canteen_manager"
    timestamp_utc: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


def validate_and_score_override(
    overridden_qty: int | float,
    recommended_qty: int,
    point_forecast: float,
    calibrator: ResidualCalibrator,
    cost_cfg: CostAssumption,
    service_date: str,
    meal_slot: str,
    item_id: str,
    model_version: str,
    reason: str = "",
    user_role: str = "canteen_manager",
) -> tuple[OverrideRecord, dict[str, float]]:
    """Validate an integer manager override and compute original vs overridden cost trade-off."""
    if isinstance(overridden_qty, float) and not overridden_qty.is_integer():
        raise ValueError(f"Override quantity must be an integer; received {overridden_qty}.")
    qty_int = int(overridden_qty)
    if qty_int < cost_cfg.min_prep or qty_int > cost_cfg.max_safe_preparation:
        raise ValueError(
            f"Override quantity {qty_int} is outside allowed safe range "
            f"[{cost_cfg.min_prep}, {cost_cfg.max_safe_preparation}]."
        )

    resids, _ = calibrator._get_residuals_for_item(item_id)
    sim_d = np.clip(point_forecast + resids, 0.0, None)
    overage = cost_cfg.overage_cost_per_unit
    underage = cost_cfg.underage_cost_per_unit

    def _exp_cost(q: int) -> tuple[float, float, float]:
        wc = float(np.mean(np.maximum(q - sim_d, 0.0))) * overage
        sc = float(np.mean(np.maximum(sim_d - q, 0.0))) * underage
        return round(wc, 2), round(sc, 2), round(wc + sc, 2)

    rec_wc, rec_sc, rec_tc = _exp_cost(recommended_qty)
    ov_wc, ov_sc, ov_tc = _exp_cost(qty_int)

    record = OverrideRecord(
        service_date=service_date,
        meal_slot=meal_slot,
        item_id=item_id,
        model_version=model_version,
        recommended_qty=recommended_qty,
        overridden_qty=qty_int,
        reason=reason.strip() or "No reason entered",
        user_role=user_role,
    )
    tradeoff = {
        "recommended_qty": recommended_qty,
        "overridden_qty": qty_int,
        "recommended_waste_cost": rec_wc,
        "recommended_shortage_cost": rec_sc,
        "recommended_total_cost": rec_tc,
        "overridden_waste_cost": ov_wc,
        "overridden_shortage_cost": ov_sc,
        "overridden_total_cost": ov_tc,
        "expected_cost_delta": round(ov_tc - rec_tc, 2),
    }
    return record, tradeoff


def append_override_audit_log(
    record: OverrideRecord,
    tradeoff: dict[str, float],
    log_path: Path | None = None,
) -> Path:
    """Append override record to persistent audit CSV without altering raw data or forecasts."""
    default_log = (
        Path("/tmp/manager_overrides.csv")
        if os.environ.get("VERCEL")
        else (PROJECT_ROOT / "evidence" / "logs" / "manager_overrides.csv")
    )
    path = log_path or default_log
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "timestamp_utc": record.timestamp_utc,
        "service_date": record.service_date,
        "meal_slot": record.meal_slot,
        "item_id": record.item_id,
        "model_version": record.model_version,
        "recommended_qty": record.recommended_qty,
        "overridden_qty": record.overridden_qty,
        "reason": record.reason,
        "user_role": record.user_role,
        "recommended_total_cost": tradeoff["recommended_total_cost"],
        "overridden_total_cost": tradeoff["overridden_total_cost"],
        "expected_cost_delta": tradeoff["expected_cost_delta"],
    }
    new_df = pd.DataFrame([row])
    if path.exists():
        new_df.to_csv(path, mode="a", header=False, index=False)
    else:
        new_df.to_csv(path, index=False)
    logger.info("Logged manager override to %s: %s", path, row)
    return path
