# Methodology — ML-05: Smart Canteen Food Waste Planner

## 1. Pipeline Architecture
`Raw CSV / HuggingFace Dataset → Schema Validation → Inventory Reconciliation (FR-01) → Stock-Out Censoring Flags (FR-03) → Leakage-Free Feature Engineering → Chronological Split (Train / Val / Cal / Test) → Baseline & Candidate Models (FR-02) → Conformal/Residual Calibration (FR-05) → Cost-Aware Newsvendor Optimiser + Hard Constraints (FR-03, NFR-01) → Three-Policy Simulation (FR-04) → Streamlit Decision UI + Manager Overrides`

## 2. Inventory Reconciliation & Censoring (FR-01, FR-03)
- For canteen logs with preparation records, `units_prepared == units_sold + leftover_units + other_disposal_units` is verified row-by-row without altering raw data. Discrepancies are surfaced in a ledger and can be corrected via an audited `ReconciliationCorrection`.
- External proxy data (`Dingdong-Inc/FreshRetailNet-LT` joined with `fulfilment_center_info.csv`) lacks `units_prepared` and `leftover_units`, so FR-01 is explicitly marked `NOT_APPLICABLE_MISSING_PREP_LOG` rather than fabricated.
- Stock-out censoring classifies rows into `uncensored`, `censored_confirmed` (`stockout_flag == 1`), `possible_censored` (`units_prepared == units_sold > 0`), and `closed_service`. Primary supervised models are trained on `uncensored` rows and benchmarked against naive all-observed-sales and censoring-uplift sensitivity runs to quantify selection bias.

## 3. Chronological Validation & Leakage Controls
- Data is partitioned strictly by `service_date` into Training (65%), Validation (15%), Calibration (10%), and untouched Test (10%).
- All lag (`lag_1_sold`, `lag_7_sold`) and rolling (`roll_mean_7`, `roll_median_7`, `roll_std_7`, `roll_mean_14`, `expanding_mean_sold`, `censoring_rate_lag7`) features are grouped by `(item_id, meal_slot)` and computed on `.shift(1)` so target-day outcomes never enter prediction-time inputs.

## 4. Baselines, Candidate Models & Selection
- **Baselines:** `SeasonalNaiveBaseline` (same weekday `lag_7_sold` with hierarchical fallback) and `RollingMeanBaseline` (shifted 7-day rolling mean with item-slot/weekend fallback).
- **Candidates:** `Ridge_Linear` (L2-regularised linear benchmark), `Poisson_GLM` (count-demand GLM), `RandomForest` (non-linear ensemble), and `HistGradientBoosting` (gradient-boosted trees).
- Model selection uses chronological validation MAE rather than training accuracy, with an automatic visible fallback to `RollingMeanBaseline` if any saved artifact is missing or corrupt.

## 5. Uncertainty & Cost-Aware Preparation Optimiser
- Split-conformal / empirical residual calibration on the held-out calibration window produces 80% next-service prediction intervals (`[pi_lower, pi_upper]`) and empirical quantile extraction.
- Under the newsvendor cost objective $\text{Cost}(Q, D) = c_{\text{over}}\max(Q - D, 0) + c_{\text{under}}\max(D - Q, 0)$, the critical fractile $cf = c_{\text{under}} / (c_{\text{over}} + c_{\text{under}})$ selects the calibrated demand quantile, which is then snapped to integer `batch_size` multiples inside `[min_prep, max_safe_preparation]`. Shelf-life violations trigger mandatory manager warnings (`NFR-01`).
