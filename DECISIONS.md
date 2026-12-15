# Design Decisions Log (`DECISIONS.md`)

This log records important architectural, data, modelling, and operational choices for **ML-05: Smart Canteen Food Waste Planner**.

---

## D-01: Python Runtime & Dependency Pinning
- **Decision:** Use Python 3.12 (`.venv`) with pinned dependencies in `requirements.txt`.
- **Why:** The system default Python is 3.15.2, where several scientific/ML binary wheels (`pyarrow`, `statsmodels`, `scikit-learn`) are not yet uniformly pre-built, whereas Python 3.12.16 is supported by all required packages (`pandas`, `numpy`, `scikit-learn`, `statsmodels`, `scipy`, `joblib`, `streamlit`, `plotly`, `pydantic`, `pytest`, `datasets`, `reportlab`, `python-pptx`).

## D-02: Handling Provided Datasets (`fulfilment_center_info.csv` & `Dingdong-Inc/FreshRetailNet-LT`)
- **Decision:** Inspect and integrate both user-specified sources transparently with strict provenance (`data_source_type`), while also maintaining the assignment's canteen schema, a clearly labelled synthetic canteen dataset (for local canteen unit testing / demo when observed canteen spot counts are pending), and `observed_data_template.csv` (2-day spot count requirement marked `PENDING`).
- **Why:**
  - `fulfilment_center_info.csv` contains 77 static facility metadata rows (`center_id`, `city_code`, `region_code`, `center_type`, `op_area`) with no time-series demand records; it provides facility/center context attributes (e.g., center type / operational area) when joined or mapped to multi-center/store operations.
  - `Dingdong-Inc/FreshRetailNet-LT` is a real-world perishable fresh-retail dataset containing 50,000+ daily SKU-store series with explicit hourly stock-out censoring (`stock_hour6_22_cnt`, `hours_stock_status`) and contextual features (weather/precipitation/temperature, discount, holiday_flag, activity_flag). It directly supports **FR-03 / AT-01** (stock-out censoring) without fabricating real-world demand!
  - Because `FreshRetailNet-LT` is a fresh-retail dataset (not a campus canteen log), we map a clean, reproducible subset of perishable food SKUs/stores into the ML-05 schema with `data_source_type = "public_fresh_retail_proxy"`, document the mapping in `data/manifests/data_source_manifest.yaml`, and keep raw records unchanged.

## D-03: Target Definition & Stock-Out Censoring Strategy
- **Decision:** Never treat stock-out `units_sold` as unconstrained demand. Flag `censoring_status` explicitly:
  - `uncensored`: explicit stockout indicator is false and `units_sold < units_prepared` (or `stock_hour6_22_cnt == 0`).
  - `censored_confirmed`: explicit stockout flag / stockout hours > 0 (demand `D >= units_sold`).
  - `possible_censored`: no explicit stockout observation, but `units_prepared == units_sold` (and `units_prepared > 0`).
- **Training Strategy:** Train primary supervised models on reliable uncensored observations while reporting selection bias; additionally implement a censoring-aware right-censored/Tobit-style or lower-bound sensitivity adjustment and verify on `FreshRetailNet-LT` (which provides `stock_hour6_22_cnt`) and synthetic ground truth (`latent_demand`).

## D-04: Chronological Splitting & Leakage Prevention
- **Decision:** Split strictly by `service_date` (all items on a given `service_date` stay in the same split: Train -> Validation -> Calibration -> Test). All rolling/lagged demand features use `.shift(1)` within `(item_id, meal_slot)` (or `(store_id, product_id)`), never crossing item boundaries or peeking at target-day `units_sold` / `leftover_units`.

## D-05: Cost-Aware Quantity Optimisation (Newsvendor + Hard Constraints)
- **Decision:** Compute `total_cost(Q, D) = overage_cost * max(Q - D, 0) + underage_cost * max(D - Q, 0)`. Use the critical fractile `cf = underage_cost / (underage_cost + overage_cost)` to select the corresponding demand quantile from the calibrated forecast distribution (empirical residual / conformal quantiles), then enforce integer rounding, `batch_size`, `min_prep`, `max_safe_preparation`, and shelf-life warnings (`NFR-01`). Food safety is never inferred by ML.
