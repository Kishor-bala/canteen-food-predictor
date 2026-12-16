# Smart Canteen Food Waste Planner

**Student:** Kishor Bala G  
**Institution:** Jansons Institute of Technology  
**Team No:** 6  
**Deployment Link:** https://canteen-food-predictor.vercel.app/  
**GitHub Link:** https://github.com/Kishor-bala/canteen-food-predictor  

---

## Table of Contents
1. Cover & Abstract
2. Problem & Objectives
3. Literature & Sources
4. Data & EDA
5. Design & Methods
6. Results & Experiments
7. Safety & Limitations
8. Conclusion & Appendix

---

## 1. Cover & Abstract
Campus canteens must determine daily item-level preparation quantities before true meal demand is observed. Overproduction creates avoidable perishable waste and ingredient loss, whereas underproduction causes stock-outs and lost sales. Furthermore, historical sales underestimate latent demand whenever popular menu items sell out early. This project presents the Smart Canteen Food Waste Planner, a transparent forecasting and decision-analytics prototype built around inventory reconciliation (FR-01), explicit stock-out censoring detection (FR-03), leakage-free lagged demand features, seasonal and rolling baselines, and regularised tabular machine-learning models evaluated on strict chronological training, validation, calibration, and test splits. Experiments run across two clearly separated sources: a real-world benchmark mapping Dingdong-Inc/FreshRetailNet-LT joined with fulfilment_center_info.csv (2,208 slot-item rows from 2025-04-20 to 2025-07-20) and an 8-week synthetic campus canteen dataset (560 rows from 2026-08-17 to 2026-10-11; 2-day observed canteen spot counts marked PENDING). Split-conformal residual intervals calibrate next-service uncertainty and feed a constrained newsvendor optimiser with manager overrides in Streamlit. All cost simulations rely on declared example assumptions rather than audited canteen savings.

## 2. Problem & Objectives
- **Problem Statement:** *How much of each menu item should a campus canteen prepare for the next service to reduce waste without causing frequent stock-outs?*
- **FR-01:** Check `prepared = sold + leftover` when no other disposal is documented.
- **FR-02:** Build a seasonal/rolling baseline and candidate demand model.
- **FR-03:** Estimate safe quantity rules and document stock-out censoring.
- **FR-04:** Simulate waste cost and lost-sales cost under three policies.
- **FR-05:** Present per-item uncertainty and a manager override feature.
- **NFR-01..03:** Never optimize costs by ignoring food-safety/shelf-life limits; declare costs/assumptions/time horizon; allow manual correction of unusual closure days.

## 3. Literature & Sources
1. Dingdong-Inc/FreshRetailNet-LT (Hugging Face, 2025)
2. `fulfilment_center_info.csv` (77 center records)
3. Arrow, Harris, & Marschak (1951), *Econometrica* 19(3)
4. Shafer & Vovk (2008), *JMLR* 9
5. Cybernaut EdTech (`Mini Project 1.pdf`, Student SRS)

## 4. Data & EDA
FreshRetailNet-LT (`2,208` rows, `23.5%` stockout slots) and Synthetic Canteen (`560` rows, `557` FR-01 pass, `3` flagged).

## 5. Design & Methods
Chronological Train/Val/Cal/Test split; `.shift(1)` lagged/rolling features; uncensored training with censoring-sensitivity check; conformal residual calibration + constrained newsvendor optimisation.

## 6. Results & Experiments
### FreshRetailNet-LT Test Comparison
| model | n_uncensored | uncensored_mae | uncensored_rmse | uncensored_wape | uncensored_bias | n_censored | censored_below_lb_rate | censored_mean_margin_above_sold | split |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| RandomForest | 179 | 35.6241 | 50.8905 | 0.1756 | -3.2984 | 37 | 0.0811 | 38.7788 | test |
| HistGradientBoosting | 179 | 37.1635 | 52.7132 | 0.1832 | -4.5016 | 37 | 0.0811 | 41.0136 | test |
| Baseline_RollingMean_7d | 179 | 38.8476 | 54.4882 | 0.1915 | -14.8907 | 37 | 0.1351 | 27.2587 | test |
| Baseline_SeasonalNaive_7d | 179 | 39.4413 | 53.2939 | 0.1945 | -4.8827 | 37 | 0.2162 | 17.5676 | test |
| Ridge_Linear | 179 | 40.9838 | 55.4426 | 0.2021 | -10.5915 | 37 | 0.1622 | 41.0987 | test |
| Poisson_GLM | 179 | 44.2183 | 60.0764 | 0.218 | 13.3648 | 37 | 0.1351 | 55.4314 | test |

### Synthetic Canteen Test Comparison
| model | n_uncensored | uncensored_mae | uncensored_rmse | uncensored_wape | uncensored_bias | n_censored | censored_below_lb_rate | censored_mean_margin_above_sold | latent_mae | latent_rmse | latent_wape | latent_bias | split |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| RandomForest | 40 | 10.8929 | 13.8939 | 0.1411 | 0.2115 | 20 | 0.9 | -18.21 | 18.9319 | 26.0363 | 0.2109 | -11.529 | test |
| HistGradientBoosting | 40 | 11.2388 | 14.1704 | 0.1455 | 1.158 | 20 | 0.9 | -19.7365 | 19.6714 | 27.5836 | 0.2192 | -11.4068 | test |
| Poisson_GLM | 40 | 12.2717 | 15.5287 | 0.1589 | -2.1634 | 20 | 0.95 | -22.2253 | 21.1895 | 28.4608 | 0.2361 | -14.4507 | test |
| Ridge_Linear | 40 | 13.4499 | 15.985 | 0.1742 | -3.4784 | 20 | 0.95 | -23.1719 | 22.2906 | 28.9396 | 0.2484 | -15.6429 | test |
| Baseline_SeasonalNaive_7d | 40 | 18.45 | 24.0863 | 0.2389 | 7.6 | 20 | 0.35 | -5.2 | 21.2 | 29.5217 | 0.2362 | -2.2667 | test |
| Baseline_RollingMean_7d | 40 | 21.6821 | 26.178 | 0.2808 | 12.1821 | 20 | 0.7 | -11.1857 | 27.45 | 33.5433 | 0.3058 | -1.2071 | test |

### Three-Policy Simulation (FreshRetailNet-LT)
| policy | total_prepared_units | total_waste_cost | total_lost_sales_cost | total_cost | stockout_rate |
| --- | --- | --- | --- | --- | --- |
| 1_Current_Simple | 24115 | 22880.0 | 451640.0 | 474520.0 | 0.8212 |
| 2_Forecast_Only | 32480 | 66624.0 | 206710.0 | 273334.0 | 0.5419 |
| 3_Cost_Aware | 33890 | 93664.0 | 186935.0 | 280599.0 | 0.4581 |

### Three-Policy Simulation (Synthetic Canteen)
| policy | total_prepared_units | total_waste_cost | total_lost_sales_cost | total_cost | stockout_rate |
| --- | --- | --- | --- | --- | --- |
| 1_Current_Simple | 3985 | 18741.0 | 0.0 | 18741.0 | 0.0 |
| 2_Forecast_Only | 3005 | 3078.5 | 10898.0 | 13976.5 | 0.625 |
| 3_Cost_Aware | 3065 | 3330.0 | 9508.0 | 12838.0 | 0.575 |

## 7. Safety & Limitations
Food safety is manager-controlled (`NFR-01`); missing model artifacts trigger visible `RollingMeanBaseline` fallback; 2-day campus observed spot counts and checkpoints `CP-1`–`CP-5` remain `PENDING`.

## 8. Conclusion & Appendix
| item_id | n | mae | rmse | wape | bias |
| --- | --- | --- | --- | --- | --- |
| FRESH_SKU_54 | 22 | 62.0346 | 76.6545 | 0.1984 | -43.5664 |
| FRESH_SKU_99 | 24 | 61.1043 | 78.9162 | 0.1998 | -2.5461 |
| FRESH_SKU_34 | 15 | 47.7102 | 65.1221 | 0.2826 | 28.0342 |
| FRESH_SKU_484 | 25 | 35.3969 | 47.4403 | 0.1952 | 10.6771 |
| FRESH_SKU_59 | 25 | 25.6114 | 32.772 | 0.1163 | -19.9597 |
| FRESH_SKU_244 | 23 | 21.0835 | 27.2315 | 0.1104 | -0.9145 |
| FRESH_SKU_458 | 22 | 20.9069 | 24.1829 | 0.1555 | 7.3962 |
| FRESH_SKU_154 | 23 | 15.6398 | 18.8771 | 0.1666 | 4.3055 |
