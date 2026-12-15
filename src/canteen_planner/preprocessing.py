"""Preprocessing, chronological sorting, and manual closure-day correction (NFR-03)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class ClosureCorrection:
    """Audit record for manually marking or unmarking an unusual closure day."""

    service_date: str
    meal_slot: str | None  # None applies to all meal slots on that date
    closure_flag: int
    reason: str
    timestamp_utc: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


def canonicalise_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Standardise types, sort chronologically, and add provenance defaults."""
    out = df.copy()
    out["service_date"] = pd.to_datetime(out["service_date"]).dt.strftime("%Y-%m-%d")
    out["meal_slot"] = out["meal_slot"].astype(str).str.strip()
    out["item_id"] = out["item_id"].astype(str).str.strip()
    out["price_band"] = out["price_band"].astype(str).str.strip().str.lower()
    out["event_flag"] = pd.to_numeric(out["event_flag"], errors="coerce").fillna(0).astype(int)
    out["day_type"] = out["day_type"].astype(str).str.strip()

    for col in ("units_prepared", "units_sold", "leftover_units", "other_disposal_units"):
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")

    if "other_disposal_units" not in out.columns:
        out["other_disposal_units"] = 0.0
    else:
        out["other_disposal_units"] = out["other_disposal_units"].fillna(0.0)

    if "closure_flag" not in out.columns:
        out["closure_flag"] = (out["day_type"].str.lower() == "closure").astype(int)
    else:
        out["closure_flag"] = pd.to_numeric(out["closure_flag"], errors="coerce").fillna(0).astype(int)

    if "data_source_type" not in out.columns:
        out["data_source_type"] = "unspecified"

    if "manager_note" not in out.columns:
        out["manager_note"] = ""

    out = out.sort_values(["service_date", "meal_slot", "item_id"]).reset_index(drop=True)
    return out


def apply_closure_correction(
    df: pd.DataFrame,
    correction: ClosureCorrection,
) -> tuple[pd.DataFrame, dict]:
    """Manually mark/unmark an unusual closure day with an audit log (NFR-03)."""
    out = df.copy()
    mask = out["service_date"].astype(str) == str(correction.service_date)
    if correction.meal_slot is not None:
        mask = mask & (out["meal_slot"].astype(str) == str(correction.meal_slot))

    if not mask.any():
        raise KeyError(
            f"No rows matched closure correction for date={correction.service_date}, slot={correction.meal_slot}"
        )

    out.loc[mask, "closure_flag"] = int(correction.closure_flag)
    if int(correction.closure_flag) == 1:
        out.loc[mask, "day_type"] = "closure"

    audit = {
        "service_date": correction.service_date,
        "meal_slot": correction.meal_slot or "ALL",
        "closure_flag": int(correction.closure_flag),
        "reason": correction.reason,
        "affected_rows": int(mask.sum()),
        "timestamp_utc": correction.timestamp_utc,
    }
    note = f"[CLOSURE CORRECTION {correction.timestamp_utc}] flag={correction.closure_flag} ({correction.reason})"
    out.loc[mask, "manager_note"] = (
        out.loc[mask, "manager_note"].fillna("").astype(str) + " " + note
    ).str.strip()
    logger.info("Applied closure correction: %s", audit)
    return out, audit
