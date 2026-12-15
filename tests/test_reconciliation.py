"""Unit tests for FR-01 inventory reconciliation."""

import pandas as pd
from canteen_planner.reconciliation import (
    ReconciliationCorrection,
    apply_reconciliation_correction,
    check_inventory_reconciliation,
)


def test_reconciliation_detects_pass_fail_and_na():
    df = pd.DataFrame(
        [
            {
                "service_date": "2026-08-17",
                "meal_slot": "Lunch",
                "item_id": "ITEM_DOSA",
                "units_prepared": 100,
                "units_sold": 85,
                "leftover_units": 15,
                "other_disposal_units": 0,
            },
            {
                "service_date": "2026-08-18",
                "meal_slot": "Lunch",
                "item_id": "ITEM_DOSA",
                "units_prepared": 100,
                "units_sold": 85,
                "leftover_units": 12,
                "other_disposal_units": 0,
            },
            {
                "service_date": "2026-08-19",
                "meal_slot": "Lunch",
                "item_id": "FRESH_SKU_99",
                "units_prepared": pd.NA,
                "units_sold": 45,
                "leftover_units": pd.NA,
                "other_disposal_units": 0,
            },
        ]
    )
    out, summary = check_inventory_reconciliation(df)
    assert summary.passed_rows == 1
    assert summary.failed_rows == 1
    assert summary.not_applicable_rows == 1
    assert summary.total_abs_discrepancy_units == 3.0
    assert list(out["reconciliation_status"]) == [
        "PASS",
        "FAIL",
        "NOT_APPLICABLE_MISSING_PREP_LOG",
    ]


def test_reconciliation_correction_preserves_audit_trail():
    df = pd.DataFrame(
        [
            {
                "service_date": "2026-08-18",
                "meal_slot": "Lunch",
                "item_id": "ITEM_DOSA",
                "units_prepared": 100,
                "units_sold": 85,
                "leftover_units": 12,
                "other_disposal_units": 0,
            }
        ]
    )
    corr = ReconciliationCorrection(
        service_date="2026-08-18",
        meal_slot="Lunch",
        item_id="ITEM_DOSA",
        field_corrected="leftover_units",
        original_value=12,
        corrected_value=15,
        reason="Staff recounted 3 trays in warm cabinet",
    )
    cleaned, audit = apply_reconciliation_correction(df, corr)
    _, summary = check_inventory_reconciliation(cleaned)
    assert summary.passed_rows == 1
    assert summary.failed_rows == 0
    assert audit["corrected_value"] == 15
    assert "RECONCILIATION FIX" in cleaned.loc[0, "manager_note"]
