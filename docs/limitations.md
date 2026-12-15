# Limitations, Safety & Failure Modes — ML-05

## 1. Data & Provenance Limitations
- **Real Campus Canteen Observed Counts Pending:** While `Dingdong-Inc/FreshRetailNet-LT` + `fulfilment_center_info.csv` provides genuine real-world fresh-food demand and hourly stock-out censoring across 92 days, it is a fresh-retail proxy rather than a campus canteen POS log and lacks `units_prepared`/`leftover_units`. The 8-week campus canteen dataset is clearly labelled synthetic (`synthetic_canteen`), and the assignment's 2-day observed canteen spot count (`observed_data_template.csv`) remains `PENDING` until supplied by the student/canteen.
- **Short Horizon & Sample Size:** Small chronological holdout windows (6–9 days on 56–92 day series) yield wider metric variance, particularly at the per-item level.

## 2. Stock-Out Censoring & Selection Bias
- Training solely on uncensored days can under-represent high-demand days when popular items sell out early. Conversely, treating censored `units_sold` as exact demand biases predictions downward. We surface both effects via censoring-sensitivity runs and lower-bound violation tracking (`D >= units_sold`).

## 3. Food Safety & Operational Boundaries (`NFR-01`)
- The system **never** makes automated food-safety judgments. `max_safe_preparation` and `shelf_life_hours` are manager-entered constraints; when service duration exceeds shelf life, the planner emits an explicit warning requiring human action.

## 4. Cost Assumption & Exchangeability Caveats
- Default unit costs, disposal costs, and shortage penalties are labelled example assumptions (`config/cost_assumptions.example.yaml`) and do not represent audited canteen financials unless updated by the manager.
- Conformal/empirical residual intervals assume approximate stationarity between the calibration and test windows; sudden unannounced events (e.g., visiting delegations) can fall outside nominal 80% intervals.

## 5. Failure Modes & Safe Fallbacks
- Missing/corrupt model artifact → visible fallback to `RollingMeanBaseline` with explicit UI/CLI warning.
- Cold-start / unknown item → fallback to meal-slot or global mean with `low_confidence_warning=True`.
- Invalid CSV schema / negative units / unexplained `sold > prepared` → blocking validation error with exact row/column diagnostics.
