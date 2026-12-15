# 3–5 Minute Live Demonstration Script — ML-05

## 1. Setup Before Demo (30 sec)
```bash
source .venv/bin/activate
pytest -q
streamlit run app/streamlit_app.py
```

## 2. Walkthrough Flow (3.5–4.5 min)
1. **Overview & Provenance (45 sec):**
   - Show Tab 1 (`1. Overview`) on `FreshRetailNet-LT + Fulfilment Centers (Real Proxy)` (2,208 mapped rows across 92 days, real hourly stockouts) and switch briefly to `Synthetic Campus Canteen` (560 rows, 8 weeks, full `units_prepared / sold / leftover`).
   - Point out that `2-Day Campus Observed Spot Counts` are explicitly marked `PENDING` (`data/observed/observed_data_template.csv`) — no fabricated data.
2. **Inventory Reconciliation & Censoring (60 sec):**
   - Open Tab 2 (`2. Upload & Data Quality`) on the Synthetic dataset: show the 3 flagged FR-01 reconciliation mismatches (`units_prepared != units_sold + leftover_units`) and demonstrate applying a documented correction with audit trail.
   - Show the per-item censoring table (`censored_confirmed` vs `possible_censored`) and manual closure-day correction (`NFR-03`).
3. **EDA & Forecast Uncertainty (60 sec):**
   - Open Tab 3 (`3. EDA`) to walk through the 3 required charts (demand trend with red stock-out censoring markers, prepared-vs-sold-vs-leftover, and day-type/event breakdown).
   - Open Tab 4 (`4. Forecast`) to show next-service point forecast, 80% prediction interval, low-confidence/censoring notice, and strictly shifted lag features (zero leakage).
4. **Preparation Planner, Overrides & Live Sensitivity (90 sec — covers AT-02, AT-03, CP-5):**
   - Open Tab 5 (`5. Preparation Planner`): explain critical fractile, integer batch rounding, `max_safe_preparation`, shelf-life warning (`NFR-01`), and submit a live manager override.
   - Open Tab 6 (`6. Scenario Simulator`): toggle `event_flag` (`AT-02`), increase `shortage_penalty` (`AT-03`), adjust `shelf_life_hours` (`CP-5`), and show the 3-policy cost comparison table.
5. **Evidence & Exports (15 sec):**
   - Open Tab 7 (`7. Evidence & Exports`) to show `experiment_log.csv`, override audit log, and downloadable `final_results.csv`.
