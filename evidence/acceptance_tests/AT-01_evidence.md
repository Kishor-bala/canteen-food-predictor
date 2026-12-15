# AT-01 Evidence — Early Stock-Out Censoring Handling

**Status:** PASSED (`tests/test_acceptance_cases.py::test_at01_early_stockout_censoring_handling`)

## Observed Behavior
- Rows with stock-outs are flagged `censored_confirmed` (or `possible_censored` when `units_prepared == units_sold > 0`).
- `target_for_exact_training` is set to `<NA>` so observed sales on stock-out days are never treated as unconstrained demand during primary supervised training.
- `demand_lower_bound` preserves `units_sold` ($D \ge \text{units\_sold}$).

## FreshRetailNet-LT Sample Censored Rows
| service_date | meal_slot | item_id | units_sold | stockout_flag | censoring_status | demand_lower_bound | target_for_exact_training |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2025-04-20 | Dinner | FRESH_SKU_154 | 88 | 1 | censored_confirmed | 88 | nan |
| 2025-04-20 | Dinner | FRESH_SKU_244 | 53 | 1 | censored_confirmed | 53 | nan |
| 2025-04-20 | Dinner | FRESH_SKU_484 | 40 | 1 | censored_confirmed | 40 | nan |

## Synthetic Canteen Sample Censored Rows
| service_date | meal_slot | item_id | units_prepared | units_sold | leftover_units | censoring_status | target_for_exact_training |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-08-17 | Breakfast | ITEM_COFFEE | 135 | 135 | 0 | censored_confirmed | nan |
| 2026-08-17 | Breakfast | ITEM_IDLI | 115 | 115 | 0 | censored_confirmed | nan |
| 2026-08-17 | Dinner | ITEM_DOSA | 65 | 65 | 0 | censored_confirmed | nan |
