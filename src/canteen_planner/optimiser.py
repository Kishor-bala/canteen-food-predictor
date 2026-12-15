"""FR-03 & NFR-01 Cost-aware integer preparation quantity optimiser with safety constraints."""

from __future__ import annotations

from dataclasses import dataclass
import math
import numpy as np

from canteen_planner.config import CostAssumption
from canteen_planner.uncertainty import ResidualCalibrator


@dataclass
class PreparationRecommendation:
    """Transparent preparation decision with cost trade-off, constraints, and warnings."""

    item_id: str
    point_forecast: float
    critical_fractile: float
    unconstrained_target_qty: float
    recommended_qty: int
    expected_waste_units: float
    expected_shortage_units: float
    expected_waste_cost: float
    expected_shortage_cost: float
    expected_total_cost: float
    constraints_applied: list[str]
    safety_warnings: list[str]
    constraint_feasible: bool
    reasoning: str


def compute_service_cost(
    prepared_qty: float,
    demand_qty: float,
    overage_cost_per_unit: float,
    underage_cost_per_unit: float,
) -> tuple[float, float, float, float, float]:
    """Compute (waste_units, shortage_units, waste_cost, shortage_cost, total_cost)."""
    q = max(0.0, float(prepared_qty))
    d = max(0.0, float(demand_qty))
    waste_u = max(q - d, 0.0)
    short_u = max(d - q, 0.0)
    waste_c = waste_u * float(overage_cost_per_unit)
    short_c = short_u * float(underage_cost_per_unit)
    return waste_u, short_u, waste_c, short_c, waste_c + short_c


def _snap_to_constraints(
    raw_qty: float,
    min_prep: int,
    max_safe_preparation: int,
    batch_size: int,
) -> tuple[int, list[str], bool]:
    """Enforce non-negative integer, batch increment, min_prep, and max_safe_preparation."""
    applied: list[str] = []
    if max_safe_preparation < min_prep:
        return max(0, max_safe_preparation), [
            f"INFEASIBLE: max_safe_preparation ({max_safe_preparation}) < min_prep ({min_prep})."
        ], False

    batch = max(1, int(batch_size))
    q_nonneg = max(0.0, float(raw_qty))

    # Nearest valid batch multiple that never exceeds max_safe_preparation
    lower_mult = int(math.floor(q_nonneg / batch) * batch)
    upper_mult = int(math.ceil(q_nonneg / batch) * batch)

    candidates = [m for m in (lower_mult, upper_mult) if min_prep <= m <= max_safe_preparation]
    if candidates:
        snapped = min(candidates, key=lambda m: (abs(m - q_nonneg), -m))
    else:
        # Clamp within [min_prep, max_safe_preparation] respecting batch
        clamped = int(min(max(round(q_nonneg), min_prep), max_safe_preparation))
        snapped = int((clamped // batch) * batch)
        if snapped < min_prep:
            snapped = int(math.ceil(min_prep / batch) * batch)
        if snapped > max_safe_preparation:
            return int(max_safe_preparation), [
                f"No batch multiple of {batch} fits inside [{min_prep}, {max_safe_preparation}]; clamped to max_safe_preparation={max_safe_preparation}."
            ], False

    if batch > 1:
        applied.append(f"Snapped to batch_size={batch}")
    if q_nonneg > max_safe_preparation:
        applied.append(f"Capped at max_safe_preparation={max_safe_preparation}")
    if q_nonneg < min_prep:
        applied.append(f"Raised to min_prep={min_prep}")
    return int(snapped), applied, True


def recommend_preparation_quantity(
    item_id: str,
    point_forecast: float,
    calibrator: ResidualCalibrator,
    cost_cfg: CostAssumption,
    is_closed: bool = False,
) -> PreparationRecommendation:
    """Compute cost-aware preparation quantity under explicit safety and batch constraints."""
    if is_closed:
        return PreparationRecommendation(
            item_id=item_id,
            point_forecast=0.0,
            critical_fractile=0.0,
            unconstrained_target_qty=0.0,
            recommended_qty=0,
            expected_waste_units=0.0,
            expected_shortage_units=0.0,
            expected_waste_cost=0.0,
            expected_shortage_cost=0.0,
            expected_total_cost=0.0,
            constraints_applied=["Service marked as closed (closure_flag=1)"],
            safety_warnings=[],
            constraint_feasible=True,
            reasoning="Closure day selected; recommended preparation is 0 units.",
        )

    overage = cost_cfg.overage_cost_per_unit
    underage = cost_cfg.underage_cost_per_unit
    denom = overage + underage
    cf = float(underage / denom) if denom > 0 else 0.5

    unconstrained = calibrator.predict_quantile(point_forecast, cf, item_id)
    rec_qty, applied, feasible = _snap_to_constraints(
        unconstrained,
        min_prep=cost_cfg.min_prep,
        max_safe_preparation=cost_cfg.max_safe_preparation,
        batch_size=cost_cfg.batch_size,
    )

    safety_warnings: list[str] = []
    if cost_cfg.service_duration_hours > cost_cfg.shelf_life_hours:
        safety_warnings.append(
            f"SHELF-LIFE WARNING (NFR-01): service_duration ({cost_cfg.service_duration_hours:.1f}h) "
            f"exceeds shelf_life ({cost_cfg.shelf_life_hours:.1f}h). Split cooking into smaller "
            "sub-batches or shorten holding time; manager action required."
        )
    if cost_cfg.is_example_assumption:
        safety_warnings.append(
            "Using example cost/shelf-life assumptions; verify with canteen manager."
        )

    # Expected cost across empirical calibrated residual distribution
    resids, _ = calibrator._get_residuals_for_item(item_id)
    sim_demands = np.clip(point_forecast + resids, 0.0, None)
    waste_u = np.maximum(rec_qty - sim_demands, 0.0)
    short_u = np.maximum(sim_demands - rec_qty, 0.0)
    exp_waste_u = float(np.mean(waste_u))
    exp_short_u = float(np.mean(short_u))
    exp_waste_c = exp_waste_u * overage
    exp_short_c = exp_short_u * underage
    exp_total_c = exp_waste_c + exp_short_c

    reasoning = (
        f"Point forecast={point_forecast:.1f}. Overage={overage:.2f}, Underage={underage:.2f} "
        f"-> critical fractile={cf:.3f} -> unconstrained quantile={unconstrained:.1f} -> "
        f"recommended integer={rec_qty}."
    )

    return PreparationRecommendation(
        item_id=item_id,
        point_forecast=round(float(point_forecast), 2),
        critical_fractile=round(cf, 4),
        unconstrained_target_qty=round(unconstrained, 2),
        recommended_qty=rec_qty,
        expected_waste_units=round(exp_waste_u, 2),
        expected_shortage_units=round(exp_short_u, 2),
        expected_waste_cost=round(exp_waste_c, 2),
        expected_shortage_cost=round(exp_short_c, 2),
        expected_total_cost=round(exp_total_c, 2),
        constraints_applied=applied,
        safety_warnings=safety_warnings,
        constraint_feasible=feasible,
        reasoning=reasoning,
    )
