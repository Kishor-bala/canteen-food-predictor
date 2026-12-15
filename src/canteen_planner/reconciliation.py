"""FR-01 Inventory reconciliation checks and documented ledger corrections."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class ReconciliationCorrection:
    """Immutable audit record for a documented inventory reconciliation fix."""

    service_date: str
    meal_slot: str
    item_id: str
    field_corrected: str
    original_value: float
    corrected_value: float
    reason: str
    timestamp_utc: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


@dataclass
class ReconciliationSummary:
    """Summary counts from running FR-01 inventory reconciliation."""

    total_rows: int
    passed_rows: int
    failed_rows: int
    not_applicable_rows: int
    total_abs_discrepancy_units: float


def check_inventory_reconciliation(
    df: pd.DataFrame,
    tolerance: float = 1e-6,
) -> tuple[pd.DataFrame, ReconciliationSummary]:
    """Run FR-01 check: units_prepared == units_sold + leftover_units (+ other_disposal_units).

    Does not silently rewrite raw columns. Appends diagnostic columns:
    - expected_accounted_units
    - reconciliation_diff (units_prepared - accounted)
    - reconciliation_status ('PASS', 'FAIL', or 'NOT_APPLICABLE_MISSING_PREP_LOG')
    """
    out = df.copy()
    prep = pd.to_numeric(out["units_prepared"], errors="coerce")
    sold = pd.to_numeric(out["units_sold"], errors="coerce")
    leftover = pd.to_numeric(out["leftover_units"], errors="coerce")
    if "other_disposal_units" in out.columns:
        other_disp = pd.to_numeric(out["other_disposal_units"], errors="coerce").fillna(0.0)
    else:
        other_disp = pd.Series(0.0, index=out.index)

    applicable = prep.notna() & sold.notna() & leftover.notna()
    accounted = sold + leftover + other_disp
    diff = prep - accounted

    status = pd.Series("NOT_APPLICABLE_MISSING_PREP_LOG", index=out.index, dtype="object")
    pass_mask = applicable & (diff.abs() <= tolerance)
    fail_mask = applicable & (diff.abs() > tolerance)
    status.loc[pass_mask] = "PASS"
    status.loc[fail_mask] = "FAIL"

    out["expected_accounted_units"] = accounted.where(applicable, pd.NA)
    out["reconciliation_diff"] = diff.where(applicable, pd.NA)
    out["reconciliation_status"] = status

    summary = ReconciliationSummary(
        total_rows=len(out),
        passed_rows=int(pass_mask.sum()),
        failed_rows=int(fail_mask.sum()),
        not_applicable_rows=int((~applicable).sum()),
        total_abs_discrepancy_units=float(diff.loc[fail_mask].abs().sum())
        if fail_mask.any()
        else 0.0,
    )
    logger.info(
        "Reconciliation complete: pass=%d fail=%d na=%d abs_diff=%.2f",
        summary.passed_rows,
        summary.failed_rows,
        summary.not_applicable_rows,
        summary.total_abs_discrepancy_units,
    )
    return out, summary


def apply_reconciliation_correction(
    cleaned_df: pd.DataFrame,
    correction: ReconciliationCorrection,
) -> tuple[pd.DataFrame, dict]:
    """Apply a documented correction to a cleaned copy without touching raw files."""
    valid_fields = {"units_prepared", "units_sold", "leftover_units", "other_disposal_units"}
    if correction.field_corrected not in valid_fields:
        raise ValueError(f"Unsupported correction field: {correction.field_corrected}")

    updated = cleaned_df.copy()
    mask = (
        (updated["service_date"].astype(str) == str(correction.service_date))
        & (updated["meal_slot"].astype(str) == str(correction.meal_slot))
        & (updated["item_id"].astype(str) == str(correction.item_id))
    )
    if not mask.any():
        raise KeyError(
            f"Record not found for ({correction.service_date}, {correction.meal_slot}, {correction.item_id})"
        )

    updated.loc[mask, correction.field_corrected] = correction.corrected_value
    note_entry = (
        f"[RECONCILIATION FIX {correction.timestamp_utc}] "
        f"{correction.field_corrected}: {correction.original_value} -> {correction.corrected_value} "
        f"({correction.reason})"
    )
    if "manager_note" not in updated.columns:
        updated["manager_note"] = ""
    updated.loc[mask, "manager_note"] = (
        updated.loc[mask, "manager_note"].fillna("").astype(str) + " " + note_entry
    ).str.strip()

    audit_record = {
        "service_date": correction.service_date,
        "meal_slot": correction.meal_slot,
        "item_id": correction.item_id,
        "field_corrected": correction.field_corrected,
        "original_value": correction.original_value,
        "corrected_value": correction.corrected_value,
        "reason": correction.reason,
        "timestamp_utc": correction.timestamp_utc,
    }
    return updated, audit_record
