# Requirement Traceability Matrix — ML-05

Maps every assignment requirement from `Mini Project 1.pdf` (`FR`, `NFR`, `T1–T7`, `AT-01–AT-03`, `CP-1–CP-5`) to codebase modules, automated tests, and verification evidence.

## 1. Functional Requirements (FR)

| ID | Requirement Summary | Code / Module Path | Test Path | Evidence / Status |
|----|---------------------|-------------------|-----------|-------------------|
| **FR-01** | Check `prepared = sold + leftover` when no other disposal is documented | `src/canteen_planner/reconciliation.py` | `tests/test_reconciliation.py` | **PASS** (`557/560` synthetic pass, `3` flagged; `FreshRetail` N/A) |
| **FR-02** | Build a seasonal/rolling baseline and candidate demand model | `src/canteen_planner/baselines.py`, `src/canteen_planner/models.py` | `tests/test_temporal_split.py`, `tests/test_features_no_leakage.py` | **PASS** (`experiments/experiment_log.csv`) |
| **FR-03** | Estimate safe quantity rules and document stock-out censoring | `src/canteen_planner/censoring.py`, `src/canteen_planner/optimiser.py` | `tests/test_censoring.py`, `tests/test_optimiser.py` | **PASS** (`AT-01_evidence.md`) |
| **FR-04** | Simulate waste cost and lost-sales cost under three policies | `src/canteen_planner/simulation.py` | `tests/test_simulation.py` | **PASS** (`three_policy_simulation_*.csv`) |
| **FR-05** | Present per-item uncertainty and a manager override feature | `src/canteen_planner/uncertainty.py`, `src/canteen_planner/overrides.py`, `app/streamlit_app.py` | `tests/test_overrides.py`, `tests/test_acceptance_cases.py` | **PASS** (`83.24%` / `82.50%` coverage) |

## 2. Non-Functional Requirements (NFR)

| ID | Requirement Summary | Code / Module Path | Test Path | Evidence / Status |
|----|---------------------|-------------------|-----------|-------------------|
| **NFR-01** | Never optimise costs by ignoring food-safety or shelf-life constraints | `src/canteen_planner/optimiser.py` | `tests/test_optimiser.py` | **PASS** |
| **NFR-02** | Every savings estimate must declare costs, assumptions, and time horizon | `src/canteen_planner/simulation.py`, `config/cost_assumptions.example.yaml`, `app/streamlit_app.py` | `tests/test_simulation.py` | **PASS** |
| **NFR-03** | Allow manual correction of unusual closure days | `src/canteen_planner/preprocessing.py`, `app/streamlit_app.py` | `tests/test_acceptance_cases.py` | **PASS** |

## 3. Student Tasks (T1–T7)

| ID | Task | Deliverables / Code | Status |
|----|------|---------------------|--------|
| **T1** | Definition (one-page use case, target, user, exclusions, traceability) | `docs/use_case.md`, `docs/requirements_extracted.md`, `docs/requirements_traceability.md` | **Done** |
| **T2** | Data acquisition (permitted data, source/license, schema fixes, raw preserved) | `data/manifests/data_source_manifest.yaml`, `src/canteen_planner/data_ingest.py`, `observed_data_template.csv` | **Done** (2-day campus spot counts `PENDING`) |
| **T3** | EDA & validity (missingness, distributions, outliers, grouping, time order, leakage) | `src/canteen_planner/eda.py`, `notebooks/01_eda_and_experiments.ipynb`, `experiments/plots/` | **Done** |
| **T4** | Baseline & modelling (baseline + ML models, chronological split, experiment log) | `src/canteen_planner/pipeline.py`, `experiments/experiment_log.csv` | **Done** |
| **T5** | Verification (AT-01–AT-03, subset errors, metric justification, uncertainty) | `tests/test_acceptance_cases.py`, `evidence/acceptance_tests/` | **Done** (`22 passed`) |
| **T6** | Prototype (Streamlit UI, validation, graceful errors, saved model version) | `app/streamlit_app.py`, `src/canteen_planner/persistence.py`, `models/` | **Done** |
| **T7** | Review-ready evidence (journal, source attribution, AI disclosure, README, report, PPT) | `README.md`, `docs/AI_USAGE.md`, `deliverables/` | **Done** |

## 4. Acceptance Tests (AT)

| ID | Condition | Code / Test | Evidence Path | Status |
|----|-----------|-------------|---------------|--------|
| **AT-01** | Best-selling item sells out early; observed sales not treated as unconstrained demand | `tests/test_acceptance_cases.py::test_at01_early_stockout_censoring_handling` | `evidence/acceptance_tests/AT-01_evidence.md` | **PASSED** |
| **AT-02** | Planned event is cancelled; prep advice responds to changed event feature | `tests/test_acceptance_cases.py::test_at02_event_cancellation_updates_prediction_and_recommendation` | `evidence/acceptance_tests/AT-02_evidence.md` | **PASSED** |
| **AT-03** | Shortage penalty increases; recommended quantity & cost trade-off update | `tests/test_acceptance_cases.py::test_at03_shortage_penalty_increase_shifts_quantile_and_cost` | `evidence/acceptance_tests/AT-03_evidence.md` | **PASSED** |

## 5. Mentor Checkpoints (CP)

| ID | Checkpoint Description | Evidence Path | Status |
|----|------------------------|---------------|--------|
| **CP-1** | Verify inventory reconciliation and identify censored days | `evidence/mentor_checkpoints/CP-1.md` | `PENDING` |
| **CP-2** | Approve event calendar and prohibit fabricated observed sales | `evidence/mentor_checkpoints/CP-2.md` | `PENDING` |
| **CP-3** | Check baseline, forecast intervals, and by-item errors | `evidence/mentor_checkpoints/CP-3.md` | `PENDING` |
| **CP-4** | Students defend waste-vs-stock-out penalty choices | `evidence/mentor_checkpoints/CP-4.md` | `PENDING` |
| **CP-5** | Vary perishability or penalty during the live demonstration | `evidence/mentor_checkpoints/CP-5.md` | `PENDING` |
