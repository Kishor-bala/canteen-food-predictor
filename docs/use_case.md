# Use Case & Target Definition — ML-05: Smart Canteen Food Waste Planner

## 1. Use Case Summary
Campus canteens decide daily preparation quantities for perishable menu items before actual student/staff demand is observed. Overproduction creates leftover food waste and disposal/ingredient loss; underproduction causes stock-outs, lost sales, and dissatisfied diners.

**Primary Decision User:** Campus Canteen Manager (with mentor/reviewer audit support).  
**Core Operational Question:** *How much of each menu item should the campus canteen prepare for the next service (`service_date`, `meal_slot`) to minimize expected waste and shortage costs without violating food-safety, shelf-life, or capacity constraints?*

## 2. Target & Output Definition
- **Primary Forecasting Target:** Latent (unconstrained) next-service item demand $D_{i,t,s}$ (non-negative integer/count units) for item $i$ on `service_date` $t$ and `meal_slot` $s$.
  - On uncensored services (`stockout_flag == False` and `units_sold < units_prepared`), observed `units_sold` serves as an approximate demand proxy (subject to documented dataset caveats).
  - On stock-out / censored services (`stockout_flag == True` or `units_prepared == units_sold`), `units_sold` is strictly a **lower bound** ($D \ge \text{units\_sold}$) and is never treated as exact unconstrained demand.
- **Primary Decision Output:**
  - Point demand forecast ($\hat{y}$) and prediction interval ($[\hat{y}_{\text{low}}, \hat{y}_{\text{high}}]$) with explicit confidence/censoring warnings.
  - Recommended integer preparation quantity $Q^*$ derived from the cost-aware newsvendor objective subject to `batch_size`, `min_prep`, `max_safe_preparation`, and `shelf_life_hours` constraints.
  - Expected waste units/cost, expected lost-sales units/cost, and total simulated cost across three policies (`Current/Simple`, `Forecast-Only`, `Cost-Aware`).
  - Manager override record (audit log preserving original recommendation, override integer, reason, and timestamp without mutating raw history).

## 3. Stakeholders
- **Campus Canteen Manager:** Reviews daily forecasts, sets cost/perishability assumptions, enters closure corrections or overrides.
- **Student / ML Engineering Team:** Maintains data pipeline, censoring logic, model artifacts, tests, and reporting.
- **Mentor / Evaluator:** Audits CP-1 through CP-5 checkpoints, AT-01 through AT-03 evidence, and live sensitivity demonstrations.

## 4. Scope & Exclusions
**In Scope:**
- Next-service item demand forecasting and uncertainty quantification.
- Inventory reconciliation (`units_prepared == units_sold + leftover_units + other_disposal_units`).
- Explicit stock-out censoring detection and lower-bound accounting.
- Cost-aware quantity optimisation, three-policy simulation, and manager override logging.

**Explicit Exclusions:**
- **No automated food-safety judgments:** The system enforces manager-configured `max_safe_preparation` and `shelf_life_hours` limits and emits warnings when limits are approached or exceeded; it never certifies food as safe or unsafe.
- **No false equivalence on stock-out days:** Observed sales on stock-out days are never equated to unconstrained demand.
- **No causal or real-world savings claims from synthetic or proxy data:** All simulation outputs are clearly labelled by `data_source_type` and cost assumption scenario.
