# AT-03 Evidence — Shortage Penalty Sensitivity

**Status:** PASSED (`tests/test_acceptance_cases.py::test_at03_shortage_penalty_increase_shifts_quantile_and_cost`)

## Before / After Output (`ITEM_DOSA`, Point Forecast = 90.0, Overage Cost = 27.0 INR)
| shortage_penalty_per_unit | critical_fractile | unconstrained_quantile | recommended_qty | expected_waste_cost | expected_shortage_cost | expected_total_cost |
| --- | --- | --- | --- | --- | --- | --- |
| 10.0 | 0.2703 | 75.23 | 75.0 | 43.92 | 145.73 | 189.65 |
| 35.0 | 0.5645 | 92.43 | 90.0 | 198.29 | 185.17 | 383.47 |
| 90.0 | 0.7692 | 100.34 | 100.0 | 379.08 | 178.78 | 557.86 |
