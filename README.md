# ML-05: Smart Canteen Food Waste Planner

An evidence-based demand forecasting and cost-aware preparation decision-support system for campus canteens (**Cybernaut EdTech — Project ML-05**).

## 1. Quick Start & Environment Setup

### Linux / macOS
```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
*(Or using `uv`: `uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt`)*

### Windows (PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 2. Run Tests & End-to-End Pipeline
```bash
# Run all automated unit, leakage, temporal-split, optimiser, override & acceptance tests
PYTHONPATH=src .venv/bin/pytest -v

# Re-run data ingestion (FreshRetailNet-LT + fulfilment_center_info.csv & synthetic canteen dev data)
PYTHONPATH=src .venv/bin/python -c "from canteen_planner.data_ingest import build_freshretail_mapped_dataset, generate_synthetic_canteen_dataset; generate_synthetic_canteen_dataset(); build_freshretail_mapped_dataset()"

# Re-run full training, calibration, 3-policy simulation, and artifact export
PYTHONPATH=src .venv/bin/python -m canteen_planner.pipeline

# Re-generate AT-01..AT-03 evidence, 7-slide PPTX, and 8-section PDF report
PYTHONPATH=src .venv/bin/python -m canteen_planner.reporting
```

## 3. Launch the Custom React + FastAPI Web App (Recommended)
```bash
PYTHONPATH=src .venv/bin/uvicorn app.api:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000` in your browser.
*(For React hot-reload development, also run `cd frontend && npm run dev` on port `5173`.)*

### Alternative: Legacy Streamlit Prototype
```bash
.venv/bin/streamlit run app/streamlit_app.py
```

## 4. Datasets & Provenance (`data/manifests/data_source_manifest.yaml`)
- **`fulfilment_center_info.csv`:** Attached facility metadata (`77` centers). Joined on `store_id == center_id` (`71` overlapping centers).
- **`Dingdong-Inc/FreshRetailNet-LT` (`data/processed/freshretail_mapped.csv`):** Loaded via `datasets.load_dataset("Dingdong-Inc/FreshRetailNet-LT")`; mapped across `2025-04-20` to `2025-07-20` (`2,208` rows, `23.5%` stock-out censored slots, real hourly stockouts and weather). Lacks preparation/leftover logs (`FR-01` marked `N/A`).
- **`data/synthetic/synthetic_canteen_data.csv`:** Clearly labelled 8-week synthetic campus canteen dataset (`560` rows, seed `42`, separate `synthetic_canteen_ground_truth.csv` holding `latent_demand`) for full `FR-01` reconciliation and ground-truth censoring sensitivity verification.
- **`data/observed/observed_data_template.csv`:** Template for 2+ days of real observed campus canteen spot counts (`PENDING` — never fabricated).

## 5. Minimum Input CSV Schema
Required columns: `service_date`, `meal_slot`, `item_id`, `units_prepared`, `units_sold`, `leftover_units`, `price_band`, `event_flag`, `day_type`.
Optional operational columns: `stockout_flag`, `other_disposal_units`, `closure_flag`, `data_source_type`, `manager_note`.

## 6. Key Deliverables
- **Streamlit App:** `app/streamlit_app.py` (7 tabs: Overview, Upload & Data Quality, EDA, Forecast, Preparation Planner, Scenario Simulator, Evidence & Exports)
- **7-Slide Presentation:** `deliverables/Smart_Canteen_Food_Waste_Planner_Presentation.pptx`
- **8-Section Report:** `deliverables/Smart_Canteen_Food_Waste_Planner_Report.pdf` & `.md`
- **Final Results CSV:** `deliverables/final_results.csv`
- **Acceptance Evidence:** `evidence/acceptance_tests/AT-01_evidence.md`, `AT-02_evidence.md`, `AT-03_evidence.md`

## 7. Troubleshooting
- **Python 3.13/3.15 wheel errors:** Use Python 3.11 or 3.12 (`uv venv --python 3.12 .venv`).
- **Missing model artifact:** The app safely falls back to `RollingMeanBaseline` and displays an explicit `FALLBACK ACTIVE` banner.
- **Hugging Face offline mode:** `data/processed/freshretail_mapped.csv` is already extracted locally so training, tests, and the Streamlit app run offline without internet access.
