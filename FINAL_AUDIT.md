# Final Self-Audit (`FINAL_AUDIT.md`) — ML-05

| Audit Item | Status | Verification Evidence |
| --- | --- | --- |
| All 4 pages of `Mini Project 1.pdf` reviewed | **PASS** | `Mini Project 1.pdf` (copied to workspace root) & `docs/requirements_extracted.md` |
| All required schema fields supported | **PASS** | `src/canteen_planner/data_validation.py`, `docs/data_dictionary.md`, `tests/test_data_validation.py` |
| Raw data preserved & provenance recorded | **PASS** | `fulfilment_center_info.csv` untouched; `data/manifests/data_source_manifest.yaml` |
| Inventory reconciliation implemented (`FR-01`) | **PASS** | `src/canteen_planner/reconciliation.py`, `tests/test_reconciliation.py` |
| Stock-out censoring explicitly handled (`FR-03`) | **PASS** | `src/canteen_planner/censoring.py`, `tests/test_censoring.py`, `AT-01_evidence.md` |
| Baseline & candidate models compared fairly (`FR-02`) | **PASS** | `src/canteen_planner/baselines.py`, `models.py`, `experiments/metrics/model_comparison_*.csv` |
| Temporal split & leakage checks implemented | **PASS** | `tests/test_temporal_split.py`, `tests/test_features_no_leakage.py` |
| At least 3 EDA visualisations exist | **PASS** | `experiments/plots/freshretail_eda_*.png`, `canteen_synthetic_eda_*.png` |
| Forecast uncertainty shown & evaluated (`FR-05`) | **PASS** | `src/canteen_planner/uncertainty.py` (83.24% & 82.50% empirical coverage at 80% PI) |
| Safe integer quantity constraints enforced (`NFR-01`) | **PASS** | `src/canteen_planner/optimiser.py`, `tests/test_optimiser.py` |
| Three policies simulated on same window (`FR-04`) | **PASS** | `src/canteen_planner/simulation.py`, `tests/test_simulation.py`, `three_policy_simulation_*.csv` |
| Waste & lost-sales costs separately visible (`NFR-02`) | **PASS** | `simulation.py`, `app/streamlit_app.py`, `Smart_Canteen_Food_Waste_Planner_Report.pdf` |
| Manager override & audit trail work (`FR-05`) | **PASS** | `src/canteen_planner/overrides.py`, `tests/test_overrides.py` |
| Closure-day correction works (`NFR-03`) | **PASS** | `src/canteen_planner/preprocessing.py`, `tests/test_acceptance_cases.py` |
| `AT-01`, `AT-02`, `AT-03` genuine evidence | **PASS** | `evidence/acceptance_tests/AT-01_evidence.md`, `AT-02_evidence.md`, `AT-03_evidence.md` |
| `CP-1` to `CP-5` honest statuses | **PASS** | `evidence/mentor_checkpoints/CP-1.md`..`CP-5.md` honestly marked `PENDING` |
| 2-day campus observed spot counts | **PENDING** | `data/observed/observed_data_template.csv` awaiting real canteen entry (never fabricated) |
| Tests pass in clean environment | **PASS** | `pytest -v` -> `22 passed`, Streamlit `AppTest` passed (7 tabs) |
| Model artifact & metadata saved | **PASS** | `models/freshretail_*` & `models/canteen_synthetic_*` |
| README setup instructions & AI disclosure exist | **PASS** | `README.md`, `docs/AI_USAGE.md` |
| PPTX contains exactly 7 slides & visually inspected | **PASS** | `deliverables/Smart_Canteen_Food_Waste_Planner_Presentation.pptx` (7 slides inspected) |
| PDF report follows all 8 mandatory sections & inspected | **PASS** | `deliverables/Smart_Canteen_Food_Waste_Planner_Report.pdf` (4 pages inspected) |
| No fabricated metrics, sources, approvals, or savings | **PASS** | All results read from verified `experiments/` outputs |
