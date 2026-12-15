# AT-02 Evidence — Event Cancellation Response

**Status:** PASSED (`tests/test_acceptance_cases.py::test_at02_event_cancellation_updates_prediction_and_recommendation`)

## Synthetic Canteen (`ITEM_BIRYANI`, `2026-10-01`, `Lunch`)
| State | event_flag | Point Forecast | Recommended Prep Qty | Exp. Total Cost (INR) |
| --- | --- | --- | --- | --- |
| Before (Event Planned) | 1 | 99.62 | 100 | 751.55 |
| After (Event Cancelled) | 0 | 93.76 | 95 | 754.91 |

## FreshRetailNet-LT (`FRESH_SKU_54`, `2025-07-20`, `Lunch`)
| State | event_flag | Point Forecast | Recommended Prep Qty | Exp. Total Cost (INR) |
| --- | --- | --- | --- | --- |
| Before (Activity Flag = 1) | 1 | 271.94 | 250 | 3527.24 |
| After (Activity Flag = 0) | 0 | 271.68 | 250 | 3518.03 |
