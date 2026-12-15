"""Centralised configuration loader and typed dataclasses for ML-05."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class CostAssumption:
    """Explicit unit cost, penalty, and food-safety constraint configuration.

    All defaults are clearly flagged as example assumptions unless supplied
    or overridden by the canteen manager.
    """

    item_id: str
    unit_cost: float
    disposal_cost_per_unit: float
    selling_price: float
    shortage_penalty_per_unit: float
    shelf_life_hours: float
    service_duration_hours: float
    max_safe_preparation: int
    min_prep: int = 0
    batch_size: int = 1
    is_example_assumption: bool = True

    @property
    def overage_cost_per_unit(self) -> float:
        """Total overage cost per leftover unit (ingredient cost + disposal)."""
        return float(self.unit_cost + self.disposal_cost_per_unit)

    @property
    def underage_cost_per_unit(self) -> float:
        """Total underage penalty per unmet demand unit."""
        return float(self.shortage_penalty_per_unit)


def load_yaml(path: Path) -> dict[str, Any]:
    """Load a YAML file safely."""
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return data or {}


def load_settings(settings_path: Path | None = None) -> dict[str, Any]:
    """Load project-wide settings from config/settings.yaml."""
    path = settings_path or (PROJECT_ROOT / "config" / "settings.yaml")
    return load_yaml(path)


def load_cost_assumptions(
    cost_path: Path | None = None,
) -> tuple[dict[str, CostAssumption], CostAssumption, dict[str, str]]:
    """Load default and per-item cost/safety assumptions.

    Returns:
        (item_map, default_assumption, metadata_dict)
    """
    path = cost_path or (PROJECT_ROOT / "config" / "cost_assumptions.example.yaml")
    raw = load_yaml(path)
    defaults_raw = raw.get("defaults", {})
    default_cfg = CostAssumption(
        item_id="DEFAULT",
        unit_cost=float(defaults_raw.get("unit_cost", 30.0)),
        disposal_cost_per_unit=float(defaults_raw.get("disposal_cost_per_unit", 2.0)),
        selling_price=float(defaults_raw.get("selling_price", 55.0)),
        shortage_penalty_per_unit=float(defaults_raw.get("shortage_penalty_per_unit", 35.0)),
        shelf_life_hours=float(defaults_raw.get("shelf_life_hours", 4.0)),
        service_duration_hours=float(defaults_raw.get("service_duration_hours", 3.0)),
        max_safe_preparation=int(defaults_raw.get("max_safe_preparation", 250)),
        min_prep=int(defaults_raw.get("min_prep", 0)),
        batch_size=int(defaults_raw.get("batch_size", 5)),
        is_example_assumption=True,
    )
    item_map: dict[str, CostAssumption] = {}
    for item_id, ov in (raw.get("item_overrides") or {}).items():
        merged = {**defaults_raw, **ov}
        item_map[str(item_id)] = CostAssumption(
            item_id=str(item_id),
            unit_cost=float(merged.get("unit_cost", default_cfg.unit_cost)),
            disposal_cost_per_unit=float(
                merged.get("disposal_cost_per_unit", default_cfg.disposal_cost_per_unit)
            ),
            selling_price=float(merged.get("selling_price", default_cfg.selling_price)),
            shortage_penalty_per_unit=float(
                merged.get("shortage_penalty_per_unit", default_cfg.shortage_penalty_per_unit)
            ),
            shelf_life_hours=float(merged.get("shelf_life_hours", default_cfg.shelf_life_hours)),
            service_duration_hours=float(
                merged.get("service_duration_hours", default_cfg.service_duration_hours)
            ),
            max_safe_preparation=int(
                merged.get("max_safe_preparation", default_cfg.max_safe_preparation)
            ),
            min_prep=int(merged.get("min_prep", default_cfg.min_prep)),
            batch_size=int(merged.get("batch_size", default_cfg.batch_size)),
            is_example_assumption=True,
        )
    meta = {
        "currency": str(raw.get("currency", "INR")),
        "time_horizon": str(raw.get("time_horizon", "Per service")),
        "note": str(raw.get("note", "Example assumptions")),
    }
    return item_map, default_cfg, meta
