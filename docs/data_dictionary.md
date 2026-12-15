# Data Dictionary — ML-05 Smart Canteen Food Waste Planner

## 1. Minimum Required Schema Fields (from `Mini Project 1.pdf`)

| Column | Type | Required | Description & Constraints |
|--------|------|----------|---------------------------|
| `service_date` | Date (`YYYY-MM-DD`) | Yes | Calendar date of canteen service. Used for strict chronological splitting. |
| `meal_slot` | String | Yes | Service window: `Breakfast`, `Lunch`, `Snacks`, or `Dinner`. |
| `item_id` | String | Yes | Unique menu item identifier (e.g. `ITEM_DOSA`, `FRESH_SKU_99`). |
| `units_prepared` | Numeric / NA | Yes (NA allowed only for external proxy lacking prep logs) | Total units prepared for the service. Must be `>= 0`. |
| `units_sold` | Numeric | Yes | Observed units sold. Must be `>= 0`. On censored days, represents lower bound ($D \ge \text{units\_sold}$). |
| `leftover_units` | Numeric / NA | Yes (NA allowed only for external proxy lacking prep logs) | Unsold units remaining at end of service. Checked via `units_prepared == units_sold + leftover_units + other_disposal_units`. |
| `price_band` | Categorical | Yes | `low`, `medium`, or `high`. |
| `event_flag` | Binary (`0`/`1`) | Yes | `1` if a campus event / promotion activity occurred or is planned; `0` otherwise. |
| `day_type` | Categorical | Yes | `regular_weekday`, `weekend`, `exam_week`, `holiday`, or `closure`. |

## 2. Optional Operational & Censoring Fields

| Column | Type | Description |
|--------|------|-------------|
| `stockout_flag` | Binary (`0`/`1`) | `1` if stock-out occurred before service ended (`hours_stock_status` / staff observation). |
| `stockout_hours` | Integer | Total stock-out store-hours observed in the meal slot (from `FreshRetailNet-LT`). |
| `stockout_center_share` | Float `[0, 1]` | Fraction of overlapping centers experiencing a stock-out during that meal slot. |
| `other_disposal_units` | Numeric | Documented non-sale disposal (spoilage, quality discard) included in FR-01 reconciliation. |
| `closure_flag` | Binary (`0`/`1`) | `1` when service was closed (manual closure-day correction `NFR-03`). |
| `data_source_type` | String | Provenance tag: `public_fresh_retail_lt`, `synthetic_canteen`, or `observed_spot_count`. |
| `n_active_centers` | Integer | Number of active stores from `FreshRetailNet-LT` matched to `fulfilment_center_info.csv`. |
| `avg_op_area` | Float | Mean operational area from `fulfilment_center_info.csv`. |
| `dominant_center_type` | String | Modal `center_type` (`TYPE_A`, `TYPE_B`, `TYPE_C`) from `fulfilment_center_info.csv`. |
| `avg_discount` | Float | Mean discount factor from `FreshRetailNet-LT` (`1.0` = full price). |
| `weather_precpt` | Float | Mean precipitation from `FreshRetailNet-LT` (never fabricated). |
| `weather_temp` | Float | Mean ambient temperature from `FreshRetailNet-LT` (never fabricated). |
| `manager_note` | String | Audit notes for exceptions, reconciliation fixes, or closure corrections. |
