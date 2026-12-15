# ANTIGRAVITY MASTER BUILD PROMPT
## ML-05 — Smart Canteen Food Waste Planner
### Build a reliable, evidence-based ML project with a working application, exactly 7 PPT slides, and a PDF report

---

## 0. Your role and working rules

Act as a senior machine-learning engineer, data scientist, software architect, QA engineer, and technical documentation author. Build this project in the current Antigravity workspace as a complete, runnable, reproducible student project.

**Primary source of truth:** the supplied `Mini Project 1.pdf` (Cybernaut EdTech, Project Requirements / ML-05, 4 pages). Read and extract the complete requirements from all four pages before designing or coding. Preserve the assignment's terminology and IDs. Do not silently drop, weaken, or replace a requirement.

### Non-negotiable working rules

1. Work in small, verifiable phases. At the end of each phase, run the relevant tests, show the actual result, and fix failures before moving on.
2. Do not generate one giant untested code dump. Create the repository incrementally.
3. Do not invent data, metrics, model performance, savings, citations, mentor approvals, or acceptance-test results. Mark unavailable evidence clearly as `NOT YET RUN` or `PLACEHOLDER`.
4. Do not claim synthetic data is real canteen data. Label every synthetic dataset and every result based on it.
5. Never use random train/test splitting for time-series forecasting. Use chronological train/validation/test splits.
6. Do not treat sales on a stock-out day as true unconstrained demand.
7. Never recommend preparation quantities that violate manager-entered food-safety, shelf-life, storage, or operational constraints. The application is decision support, not an automated food-safety authority.
8. Every recommendation must show its reasoning, assumptions, uncertainty, and cost trade-off. A manager must be able to override it.
9. Keep the application simple enough for an advanced-beginner student to explain, run, debug, and defend. Prefer a reliable, understandable implementation over unnecessary infrastructure.
10. Use reproducible random seeds, pinned dependencies, clear logs, input validation, meaningful error messages, and a saved model version.
11. Do not stop after creating a dashboard mockup. The forecast, quantity optimiser, scenario simulator, persistence, and tests must actually work.
12. Keep a `DECISIONS.md` or equivalent log for important design choices and why they were made.

If `Mini Project 1.pdf` is missing from the workspace, ask the user to place it in the project root. Do not guess that the PDF's requirements are different.

---

# 1. Project definition

**Project code:** ML-05  
**Project title:** Smart Canteen Food Waste Planner  
**Focus:** Demand Forecasting + Decision Analytics  
**Level:** Advanced beginner  
**Assignment duration:** 4 weeks  
**Primary user:** Campus canteen manager  
**Main question:** How much of each menu item should a campus canteen prepare for the next service to reduce waste without causing frequent stock-outs?

Demand changes with menu popularity, day type, seasonality, exam schedules, weather where valid data exists, and planned events. The canteen can tolerate limited stock-outs but should avoid overproducing expensive or perishable items.

### Problem statement

Campus canteens must decide preparation quantities before actual demand is known. Preparing too much creates leftover food, waste, and avoidable cost. Preparing too little causes stock-outs and lost sales. Demand varies by item, service date, menu slot, day type, seasonality, and events. Historical sales can underestimate true demand when an item sells out early. The project will build a transparent forecasting and decision-support system that estimates item-level demand, represents uncertainty, recommends a safe preparation quantity under explicit cost and shelf-life assumptions, and lets a manager review or override the recommendation.

### Project objectives — preserve these IDs

- **FR-01:** Check `prepared = sold + leftover` when no other disposal is documented.
- **FR-02:** Build a seasonal/rolling baseline and a candidate demand model.
- **FR-03:** Estimate safe quantity rules and document stock-out censoring.
- **FR-04:** Simulate waste cost and lost-sales cost under three policies.
- **FR-05:** Present per-item uncertainty and a manager override feature.

### Scope and exclusions

- Forecast next-service demand per menu item.
- Recommend preparation quantities under explicit unit-cost, shelf-life, and shortage-penalty assumptions.
- Show uncertainty, assumptions, cost estimates, and manager overrides.
- Do not automate food-safety judgments.
- Do not pretend that observed sales on stock-out days equal true demand.
- Do not claim causal impact or real-world savings from synthetic or insufficient data.

---

# 2. Exact source requirements to implement

## 2.1 Minimum data schema

The assignment specifies these fields:

- `service_date`
- `meal_slot`
- `item_id`
- `units_prepared`
- `units_sold`
- `leftover_units`
- `price_band`
- `event_flag`
- `day_type`

Track censoring when stock-outs hide true demand.

Allowed data sources:
- Canteen-approved manual daily log covering **at least 4 weeks**, or
- Transparent synthetic demand data **plus at least 2 days of observed spot counts**.

Keep raw records unchanged. Record exact source, permission/licensing, acquisition date, transformations, and schema fixes. Do not mix synthetic and observed rows without a clearly traceable `data_source_type` field.

The project description also mentions exam schedules, weather, events, and menu popularity. Use these as features only if the data is actually available and its source is documented. The required schema does not guarantee a weather field. Do not fabricate weather or event information.

Recommended additional operational fields, where available:
- `stockout_flag` (or a documented derived flag)
- `stockout_time` / `service_end_time`
- `other_disposal_units`
- `unit_cost`
- `shortage_penalty_per_unit`
- `shelf_life_hours`
- `max_safe_preparation`
- `data_source_type`
- `closure_flag`
- `manager_note`

Do not make optional fields mandatory for a valid minimum-schema upload. If cost/shelf-life fields are not in the data, collect them as explicit manager configuration and show that they are assumptions.

## 2.2 Non-functional requirements

- **NFR-01:** Never optimise costs by ignoring food-safety or shelf-life constraints.
- **NFR-02:** Every savings estimate must declare costs, assumptions, and time horizon.
- **NFR-03:** Allow manual correction of unusual closure days.

## 2.3 Required student tasks

- **T1 / Definition:** one-page use case, target/output definition, decision user, exclusions, and requirement traceability table.
- **T2 / Data acquisition:** permitted data, exact source/licensing, schema fixes, unchanged raw records.
- **T3 / EDA and validity:** missing values, distributions, outliers, grouping, time ordering, and target/feature leakage risks.
- **T4 / Baseline and modelling:** simple baseline plus suitable ML alternatives, reproducible split and logged experiment settings.
- **T5 / Verification:** acceptance tests, errors by data subset, metric justification, prediction uncertainty.
- **T6 / Prototype:** reliable UI or CLI, valid inputs/outputs, graceful errors, saved model version.
- **T7 / Review-ready evidence:** experiment journal, repository history, source attribution, AI-usage disclosure, setup README, final report.

## 2.4 Required acceptance tests

- **AT-01:** A best-selling item sells out early. The model must not assume observed sales equal unconstrained demand. Show censoring handling and evidence.
- **AT-02:** One planned event is cancelled. New preparation advice must respond to the changed event feature. Show before/after output.
- **AT-03:** Mentor changes shortage penalty. Show the impact on recommended quantity and expected cost trade-off.

## 2.5 Required mentor checkpoints

- **CP-1:** Verify inventory reconciliation and identify censored days.
- **CP-2:** Approve event calendar and prohibit fabricated observed sales.
- **CP-3:** Check baseline, forecast intervals, and per-item errors.
- **CP-4:** Students defend waste-vs-stock-out penalty choices.
- **CP-5:** Vary perishability or penalty during the live demonstration.

Record each checkpoint as `PENDING`, `PASSED`, or `REVISION REQUIRED`, with date, evidence path, mentor feedback, and action taken. Never mark a checkpoint passed without actual approval/evidence.

---

# 3. Recommended technology stack

Choose a compact Python stack. Do not add distributed infrastructure or cloud services unless there is a real requirement.

- Python 3.11 or 3.12 (select a version supported by all pinned packages)
- `pandas`, `numpy` for data handling
- `scikit-learn` for preprocessing, baselines, metrics, and suitable ML models
- `statsmodels` for interpretable statistical/count-model baselines where appropriate
- `scipy` for optimisation and statistical utilities
- `joblib` for model persistence
- `streamlit` for the manager-facing prototype
- `plotly` or Streamlit charts for visualisations
- `pydantic` or explicit validation functions for input validation
- `pytest` for automated tests
- `python-dotenv` only if environment configuration is needed
- `reportlab` or a dependable Markdown-to-PDF route for the final PDF report
- `python-pptx` for the 7-slide editable PowerPoint

Pin dependencies in `requirements.txt` (or a lock file). Avoid requiring a paid API, API key, internet connection, GPU, or external LLM to run the core project.

A simple architecture is preferred:

`CSV / manual input → validation & cleaning → EDA / feature engineering → baseline + candidate models → uncertainty calibration → quantity decision optimiser → scenario simulator → Streamlit dashboard → saved evidence / PDF / PPT`

Use modular Python files, not one enormous notebook. Notebooks may be included for EDA and experiments, but core business logic must be importable and testable.

---

# 4. Data quality, target definition, and leakage controls

## 4.1 Inventory reconciliation

For each record, when no other disposal is documented:

`expected_sold_plus_leftover = units_prepared`

Check:

`units_prepared == units_sold + leftover_units`

If the equation fails:
- Flag the row.
- Show the difference and affected item/date.
- Do not silently rewrite the raw record.
- Allow a documented correction in a cleaned dataset with original value, corrected value, reason, and timestamp.
- If other disposal is documented, include it in the reconciliation equation and explain the rule.

Reject impossible values such as negative units, sold greater than prepared without a documented exception, invalid dates, unknown item IDs, or inconsistent categorical values. Distinguish a warning from a blocking error.

## 4.2 Define the forecasting target correctly

The target is **latent/unconstrained demand**, not blindly `units_sold`.

- For a clearly uncensored service, sales may be a reasonable observed demand proxy, subject to the assignment's data limitations.
- If the item sold out before demand ended, `units_sold` is a lower bound on demand. Mark the observation as censored.
- Do not label a stock-out row as an ordinary exact-demand target.
- Record how censoring is detected: explicit stock-out observation is preferred. If only `units_prepared == units_sold` is available, treat it as a possible-censoring signal, not proof, unless the canteen confirms it.
- Report the count and proportion of censored records by item.

Implement a transparent primary strategy:
1. Train the ordinary supervised baseline/model on sufficiently reliable uncensored observations.
2. Keep censored observations in a separate censoring-aware dataset and use them as lower-bound evidence in diagnostics and evaluation.
3. Where sample size and data quality permit, implement and compare a defensible censored-demand method (for example, a count-demand likelihood that accounts for `D >= units_sold` on stock-out observations). Clearly document assumptions.
4. If there is not enough data to fit a defensible censored model, say so. Do not fake precision. Show a conservative lower-bound / sensitivity analysis and request more observations.

Do not simply delete all censored days without reporting the resulting selection bias. Explain that uncensored-only training can under-represent high-demand days.

## 4.3 Time-series split and leakage

- Sort by service date.
- Use chronological training, validation, and test windows.
- Prefer a rolling-origin / expanding-window evaluation if the amount of data permits.
- Keep the final test period untouched until model selection is complete.
- Never use future sales, future leftovers, future stock-outs, or post-service fields as prediction-time features.
- Fit imputers, encoders, scalers, feature selectors, and calibration only on training/validation data as appropriate.
- Keep all rows from a service date in the same temporal split.
- Log split boundaries and row counts.

With only four weeks of data, statistical confidence will be limited. Make this limitation visible. Do not claim a highly generalisable model from a tiny dataset.

---

# 5. EDA and feature engineering

Create an EDA workflow that reports:
- Row count, date range, item count, service slots, day types.
- Missingness by column and date.
- Duplicate rows and duplicate business keys.
- Inventory reconciliation failures.
- Units prepared/sold/leftover distributions.
- Demand and leftover rates by item, meal slot, day type, weekday, and event status.
- Possible outliers with review flags rather than automatic deletion.
- Time coverage and missing service dates.
- Censored-day counts and patterns.
- Class/category imbalance for event/day-type fields.
- Data leakage risks and feature availability at forecast time.

Create at least **three labelled EDA visualisations**:
1. Item-level sales / observed-demand trend over time, with censored observations visually distinguished.
2. Prepared vs sold vs leftover by item or meal slot.
3. Demand distribution or demand by day type / event status.

Suggested features, only when available at forecast time:
- Calendar: weekday, month, weekend, academic calendar period.
- Menu: item ID, meal slot, price band.
- History: lagged observed demand, rolling mean/median, rolling standard deviation, recent trend.
- Context: event flag, day type, approved exam calendar, documented weather.
- Item history: item-specific typical demand and uncertainty.

Handle cold-start items explicitly. If an item has little history, fall back to a documented group/meal-slot baseline and show low confidence. Do not create lags across unrelated item series. Ensure rolling features are shifted so they do not include the target day's outcome.

---

# 6. Machine-learning strategy: use suitable methods, not every algorithm

The user wants strong ML coverage. Demonstrate a sensible model comparison, but do not add algorithms merely to make the project look complicated. Every model must have a reason, a reproducible experiment, and a fair comparison.

## 6.1 Mandatory baseline

Implement at least:
- Last available comparable service / seasonal-naive baseline where history allows.
- Rolling mean or rolling median baseline by item and comparable service/day type.
- A simple global or group-level fallback for sparse items.

The baseline is essential. A complex model that does not beat it should not be presented as better.

## 6.2 Candidate models

Evaluate a small, justified set appropriate for low-volume tabular/time-series data:
- Regularised linear regression / Ridge as a simple interpretable benchmark.
- Poisson or Negative Binomial regression for non-negative count demand where assumptions and data permit.
- Random Forest or Extra Trees as a non-linear benchmark.
- HistGradientBoosting / Gradient Boosting as a strong tabular candidate.
- CatBoost or LightGBM only if installed and justified; do not make the whole project depend on an optional package.

Use a per-item or global model with item identity/category features, depending on data volume. Avoid training one separate complex model per item when each item has too few observations.

Do not use an LSTM, Transformer, deep neural network, or reinforcement learning by default. Four weeks of daily canteen data is generally too little to justify these models. If experimenting with one, make it optional, clearly label it exploratory, and compare it fairly against simpler models.

## 6.3 Model evaluation

Report suitable metrics:
- MAE: easy-to-understand average absolute unit error.
- RMSE: penalises large errors.
- WAPE: aggregate scale-aware error; handle zero denominator explicitly.
- Bias / mean signed error: reveals systematic over- or under-forecasting.
- Per-item metrics and error by day type / meal slot where sample size permits.
- Prediction interval coverage and width for uncertainty.
- Decision metrics: waste units/cost, lost-sales units/cost, total simulated cost, stock-out rate, and leftover rate.

Do not use MAPE blindly when actual demand can be zero or very small.

Compare every candidate against the baseline on the same chronological test period. Include sample counts and note when metrics are unreliable due to small samples.

## 6.4 Uncertainty estimation

For each item, display a point forecast and a prediction range/interval.

Use one or more defensible approaches:
- Quantile regression (lower, median, upper demand quantiles) if enough observations exist.
- Bootstrap / residual-based intervals using time-aware validation residuals.
- Conformal calibration using a held-out calibration window, with clear exchangeability/time-series limitations.

Do not describe a confidence interval for the mean as a prediction interval for a future service. Label the interval correctly. Check empirical coverage and interval width on held-out data. If there is insufficient data, display a conservative range and a low-confidence warning rather than fabricated confidence.

## 6.5 Model selection and reliability

Select the final model using validation performance plus operational cost, not training accuracy alone. Store:
- Model name and version.
- Training date/time.
- Training data range and source manifest.
- Feature list.
- Hyperparameters.
- Split boundaries.
- Validation metrics.
- Package versions and random seed.
- Known limitations.

Use a saved model artifact and a metadata JSON. Include a safe fallback to the baseline if the model file is missing, corrupt, or fails validation. Never silently fall back without telling the user.

---

# 7. Decision optimisation: convert demand into a preparation quantity

This is the central decision-analytics component. A demand forecast alone does not complete the assignment.

For each item and next service, collect or configure:
- Unit preparation / purchase cost.
- Selling price or contribution margin, if known.
- Shortage penalty / lost-sale cost.
- Shelf-life / perishability limit.
- Maximum safe and operational preparation quantity.
- Minimum batch size / serving increment, if applicable.
- Any manager-defined service constraints.

Make the assumptions editable and visible.

## 7.1 Cost model

Implement an understandable expected-cost function, such as:

`total_cost(Q, D) = overage_cost_per_unit * max(Q - D, 0) + underage_penalty_per_unit * max(D - Q, 0)`

Define precisely what each cost means. Avoid double-counting the unit cost, disposal cost, lost contribution margin, and shortage penalty. If the canteen's real cost structure is unknown, use clearly labelled scenario assumptions rather than presenting them as actual costs.

For a simple newsvendor-style decision with reliable costs, the unconstrained critical fractile can guide the target quantile:

`critical_fractile = underage_cost / (underage_cost + overage_cost)`

Choose the corresponding demand quantile, then apply operational constraints. Explain the assumptions and do not use this formula if the cost definitions do not support it.

## 7.2 Safety and integer constraints

The recommended quantity must:
- Be a non-negative integer.
- Respect manager-entered maximum safe quantity.
- Respect shelf-life / perishability constraints.
- Respect minimum batch or serving increments.
- Clearly state when a requested quantity cannot satisfy all constraints.
- Never infer food safety from ML predictions.

If shelf-life is exceeded by the service duration or inventory policy, warn and require manager action. Do not automatically declare food safe or unsafe.

## 7.3 Three required policies

Simulate and compare at least these three policies on the same chronological holdout period:
1. **Current/simple policy:** a documented fixed or historical-average preparation rule.
2. **Forecast-only policy:** prepare near the point forecast, subject to constraints.
3. **Cost-aware policy:** prepare using the forecast distribution and configured overage/underage cost trade-off.

Show per-policy:
- Prepared quantity.
- Simulated demand used.
- Leftover / waste units.
- Lost sales / shortage units.
- Waste cost.
- Lost-sales / shortage cost.
- Total cost.
- Stock-out rate and leftover rate.

Use the same test dates and demand assumptions for all policies. Since true demand is unknown on censored days, do not score them as if observed sales were full demand. Exclude them from ordinary exact-demand scoring or use a documented lower-bound/sensitivity analysis. Label simulated results as simulation, not actual savings.

## 7.4 Manager override

Provide a manager-facing override for the recommended quantity:
- Display model recommendation and allowed range.
- Accept an integer override with validation.
- Require an optional reason.
- Show original vs overridden quantity and the estimated cost trade-off.
- Save timestamp, item, date, model version, recommendation, override, reason, and user/role if available.
- Never overwrite the model forecast or historical raw data with the override.

---

# 8. Required application behaviour

Build a polished, practical Streamlit application with these sections:

1. **Overview:** project status, data coverage, selected service date, key quality warnings.
2. **Upload & Data Quality:** upload CSV, preview rows, schema validation, missing values, duplicates, reconciliation checks, censoring flags, source notes.
3. **EDA:** the three required labelled charts plus filters for item, date, meal slot, and day type.
4. **Forecast:** item-level next-service point forecast, prediction range, confidence/quality warning, model version, important feature/context explanation.
5. **Preparation Planner:** recommended integer quantity, cost assumptions, shelf-life/maximum constraints, reason for recommendation, manager override.
6. **Scenario Simulator:** three policy comparison, event cancellation toggle/input, shortage penalty and perishability controls, waste-vs-stock-out trade-off charts/table.
7. **Evidence & Exports:** experiment log, acceptance-test results, source manifest, exportable CSV results, report and slide-deck status.

### User experience requirements

- Clear labels and units.
- Sensible defaults that are visibly marked as example assumptions.
- No fake KPI values.
- Loading and error states.
- Empty-state guidance.
- Friendly but precise validation errors.
- No unhandled stack traces in the UI.
- Do not hide data-quality warnings.
- Display when the model is using a baseline fallback.
- Allow unusual closure days to be manually corrected and preserve an audit trail.
- Make the app usable on a laptop screen.

---

# 9. Synthetic data and observed-data policy

If approved canteen data is unavailable, create a clearly labelled synthetic dataset for development and demonstration. It must:
- Cover at least 4 weeks.
- Include multiple items, meal slots, day types, event and non-event days.
- Include realistic non-negative count demand, variable item popularity, weekday patterns, and a small number of deliberately censored/stock-out observations.
- Preserve a separate latent demand column only in the synthetic ground-truth file for evaluation; never expose it as an input feature.
- Use a fixed random seed.
- Have a documented generation process and assumptions.
- Be stored separately from real observed records.

The assignment additionally requires **at least 2 days of observed spot counts** if synthetic data is used. Provide an input template and clearly mark this requirement `PENDING` until actual observations are entered. Do not fabricate these observed counts.

Never blend synthetic and observed data without preserving provenance. The final report must clearly identify which results came from which data source.

---

# 10. Exact acceptance-test implementation

Create automated tests and a human-readable test evidence file for:

### AT-01 — Early stock-out
- Construct or load a test case where a popular item sells all prepared units before service demand ends.
- Confirm the row is flagged as censored / possible censored according to the documented evidence rule.
- Confirm the training pipeline does not treat sold units as exact unrestricted demand.
- Confirm the UI explains that true demand may be higher.
- Save test input, output, logs, and screenshot or equivalent evidence.

### AT-02 — Event cancellation
- Run a forecast/scenario with a planned event.
- Change the event flag to cancelled / not occurring.
- Recompute the recommendation.
- Confirm the feature is updated and the output is recalculated.
- Do not assert that quantity must always decrease; verify the model/decision system responds according to learned or configured event effects. If the available data cannot learn the effect, show a clear limitation and a documented fallback.
- Save before/after evidence.

### AT-03 — Shortage penalty change
- Run the same item/date with a lower shortage penalty.
- Increase the shortage penalty.
- Recalculate recommended quantity and expected cost.
- Show the trade-off. With a valid cost model, a higher underage penalty should generally shift the selected demand quantile upward, subject to constraints.
- Save before/after evidence.

Also test invalid CSV schema, negative units, duplicate records, inconsistent inventory reconciliation, missing model artifact, unknown item, zero-demand cases, closure-day correction, and quantity override validation.

---

# 11. Project structure

Create a clean structure similar to this (adjust only with a documented reason):

```text
smart-canteen-food-waste-planner/
├── Mini Project 1.pdf
├── README.md
├── requirements.txt
├── .gitignore
├── DECISIONS.md
├── config/
│   ├── settings.yaml
│   └── cost_assumptions.example.yaml
├── data/
│   ├── raw/
│   │   └── .gitkeep
│   ├── synthetic/
│   │   └── synthetic_canteen_data.csv
│   ├── observed/
│   │   └── observed_data_template.csv
│   ├── processed/
│   │   └── .gitkeep
│   └── manifests/
│       └── data_source_manifest.yaml
├── notebooks/
│   └── 01_eda_and_experiments.ipynb
├── src/
│   └── canteen_planner/
│       ├── __init__.py
│       ├── config.py
│       ├── data_validation.py
│       ├── reconciliation.py
│       ├── censoring.py
│       ├── preprocessing.py
│       ├── features.py
│       ├── baselines.py
│       ├── models.py
│       ├── evaluation.py
│       ├── uncertainty.py
│       ├── optimiser.py
│       ├── simulation.py
│       ├── overrides.py
│       ├── persistence.py
│       └── reporting.py
├── app/
│   └── streamlit_app.py
├── models/
│   └── .gitkeep
├── experiments/
│   ├── experiment_log.csv
│   ├── metrics/
│   └── plots/
├── tests/
│   ├── test_data_validation.py
│   ├── test_reconciliation.py
│   ├── test_censoring.py
│   ├── test_features_no_leakage.py
│   ├── test_temporal_split.py
│   ├── test_optimiser.py
│   ├── test_simulation.py
│   ├── test_overrides.py
│   └── test_acceptance_cases.py
├── evidence/
│   ├── acceptance_tests/
│   ├── mentor_checkpoints/
│   ├── screenshots/
│   └── logs/
├── docs/
│   ├── use_case.md
│   ├── requirements_traceability.md
│   ├── data_dictionary.md
│   ├── methodology.md
│   ├── limitations.md
│   ├── AI_USAGE.md
│   └── references.md
└── deliverables/
    ├── Smart_Canteen_Food_Waste_Planner_Presentation.pptx
    ├── Smart_Canteen_Food_Waste_Planner_Report.pdf
    ├── Smart_Canteen_Food_Waste_Planner_Report.md
    └── final_results.csv
```

Do not commit private or unauthorised real canteen data. Include `.env.example` only if environment variables are actually needed. Never put secrets in source control.

---

# 12. Mandatory PowerPoint: exactly 7 slides

Create an editable `.pptx` with **exactly 7 slides**. The deck must be professional, consistent, readable, and suitable for a college project review. Use diagrams, charts, and tables where useful. Do not overcrowd slides. Do not invent results.

File:
`deliverables/Smart_Canteen_Food_Waste_Planner_Presentation.pptx`

### Slide 1 — Title
- Smart Canteen Food Waste Planner
- Project code ML-05
- Focus: Demand Forecasting + Decision Analytics
- Student/team name and ID placeholders
- Mentor placeholder
- Institution / department placeholders
- Date

### Slide 2 — Problem Statement (PS) and Abstract
- Clearly label the **Problem Statement**.
- Include a concise **150–200 word abstract** that describes the problem, data, proposed forecasting and decision method, evaluation plan, expected use, and limitations.
- The abstract must not claim results that have not been measured.
- Make the slide readable; if needed, use a shortened slide abstract and put the complete 150–200 word abstract in the report.

### Slide 3 — Objectives, Scope, and Requirements
- FR-01 through FR-05.
- NFR-01 through NFR-03.
- Scope and exclusions.
- Primary user and decision supported.

### Slide 4 — Dataset and Exploratory Data Analysis
- Required data schema.
- Data source and provenance status.
- Three meaningful EDA visualisations or clear placeholders until real data is available.
- Explain stock-out censoring and inventory reconciliation.
- Clearly label synthetic vs observed data.

### Slide 5 — Proposed System, ML Methodology, and Architecture
- Architecture/data-flow diagram.
- Baseline and candidate model comparison.
- Temporal validation approach.
- Uncertainty estimation.
- Cost-aware quantity optimiser and manager override.
- Explain why the selected model is appropriate for the data size.

### Slide 6 — Results, Experiments, and Decision Analysis
- Actual holdout metrics and baseline comparison only after experiments have run.
- Per-item error and uncertainty.
- Three-policy comparison: current/simple, forecast-only, cost-aware.
- Waste cost vs lost-sales cost.
- AT-01, AT-02, AT-03 outcomes.
- If not yet run, show explicit `NOT YET RUN` placeholders rather than made-up numbers.

### Slide 7 — Conclusion, Limitations, and Future Work
- What the working prototype demonstrates.
- Evidence-backed conclusion only.
- Limitations: short history, censored demand, synthetic/observed data coverage, cost assumptions, generalisation.
- Future improvements.
- References / data-source acknowledgement.
- Demo / repository link placeholder.

### Deck quality checks
- Exactly 7 slides, no hidden extra slides.
- Consistent typography, alignment, spacing, and colour palette.
- Charts must come from actual project outputs.
- No tiny text or stretched screenshots.
- Add slide numbers where appropriate.
- Reopen or render the final deck and inspect all slides before delivery.

---

# 13. Mandatory PDF final report

Create both an editable Markdown source and a polished PDF report:

- `deliverables/Smart_Canteen_Food_Waste_Planner_Report.md`
- `deliverables/Smart_Canteen_Food_Waste_Planner_Report.pdf`

Follow the assignment's mandatory eight-section structure exactly:

1. **Cover & Abstract**
   - Project code/title.
   - Student/team ID.
   - Mentor.
   - Complete 150–200 word abstract.
2. **Problem & Objectives**
   - Local problem context.
   - Measurable outcomes.
   - Scope, exclusions, and stakeholders.
3. **Literature & Sources**
   - Minimum 3 relevant, real references.
   - Dataset source, licence/permission statement.
   - Do not invent references or claim to have read sources that were not inspected.
4. **Data & EDA**
   - Schema and data dictionary.
   - Cleaning log.
   - Missingness and statistics.
   - At least 3 labelled visualisations.
   - Censoring and reconciliation analysis.
5. **Design & Methods**
   - System architecture.
   - Train/validation/test split.
   - Baseline and model rationale.
   - Feature engineering and leakage controls.
   - Uncertainty method.
   - Optimisation and cost assumptions.
6. **Results & Experiments**
   - Metrics and baseline comparison.
   - Model comparison table.
   - Three-policy simulation.
   - Three error examples.
   - Test logs and AT-01/02/03 evidence.
   - Actual outputs only; distinguish simulation from observed operation.
7. **Safety & Limitations**
   - Privacy and data suitability.
   - Food safety and shelf-life safeguards.
   - Failure modes and fallback behaviour.
   - Confidence/uncertainty.
   - Known constraints and limitations.
8. **Conclusion & Appendix**
   - Practical findings supported by evidence.
   - Future improvements.
   - Source files, screenshots, configuration assumptions, acceptance-test evidence, and repository link.

The report must state the data period, sample size, source type, model version, evaluation period, assumptions, and run date. Include page numbers, readable headings, figure captions, and a table of contents if practical. Do not pad the report with generic ML definitions.

If experiments have not run or observed data is missing, include an honest status and a clear list of evidence still required. Do not manufacture a successful conclusion.

---

# 14. Other mandatory submission artefacts

Generate and maintain:
- `README.md` with setup, environment, run commands, data format, tests, and troubleshooting.
- One-page use case / target / decision-user definition.
- Requirement traceability matrix mapping every FR, NFR, T1–T7, AT-01–AT-03, and CP-1–CP-5 to code, test, and evidence paths.
- Data source manifest and data dictionary.
- Cleaning log and reconciled item ledger.
- Baseline plots and model comparison table.
- Holdout error examples.
- Scenario simulator outputs.
- Cost assumption sheet.
- Manager-facing dashboard.
- Experiment journal with timestamp, dataset version, split, model, hyperparameters, metrics, and notes.
- Test logs and screenshots.
- AI usage disclosure describing which tools assisted and what the student independently verified.
- 3–5 minute demonstration script.
- Final results CSV.
- Saved model and metadata.
- Final PPTX and PDF report.

---

# 15. Four-week execution plan and phase gates

Do not attempt to finish everything in one pass. Execute in this order:

### Week 1 — Definition, data, and quality
- Read the source PDF.
- Create use case, target definition, scope, and traceability matrix.
- Create schema template and source manifest.
- Acquire approved data or generate clearly labelled synthetic development data.
- Implement validation, reconciliation, and censoring flags.
- Complete initial EDA.
- Gate: show schema validation, reconciliation report, censoring report, and three EDA charts.

### Week 2 — Baseline and ML experiments
- Implement chronological split.
- Implement naive/rolling baselines.
- Implement selected candidate models.
- Prevent leakage.
- Evaluate on the same holdout window.
- Log model metrics and per-item errors.
- Gate: show baseline-vs-model comparison and explain why the selected model wins or why the baseline is retained.

### Week 3 — Uncertainty, optimisation, and prototype
- Implement demand intervals / uncertainty.
- Implement cost-aware preparation quantity.
- Implement three-policy simulation.
- Implement manager override and closure-day correction.
- Build Streamlit UI and persistence.
- Gate: demonstrate forecast, constraints, override, and scenario simulator with tests passing.

### Week 4 — Verification and deliverables
- Run AT-01, AT-02, AT-03 and additional edge-case tests.
- Review CP-1 through CP-5 with mentor; record genuine status and evidence.
- Inspect logs, source attribution, README, AI disclosure, and reproducibility.
- Generate exactly 7 PPT slides.
- Generate final PDF report from actual results.
- Render and inspect PPT and PDF.
- Run a clean setup test from documented instructions.
- Prepare 3–5 minute demo.
- Gate: final requirement traceability audit. Do not mark incomplete items complete.

---

# 16. Required implementation quality

- Type hints for core functions.
- Docstrings for public functions and non-obvious business rules.
- Small functions with single responsibilities.
- Centralised configuration for cost assumptions and constraints.
- Deterministic experiment settings.
- Structured logging for data validation, model training, prediction, simulation, and override actions.
- Clear exceptions and user-facing messages.
- Unit tests for the optimiser and censoring logic.
- Integration test for CSV → forecast → quantity recommendation.
- No hidden global state.
- No hard-coded absolute paths.
- No hard-coded personal names, student IDs, mentor names, or institution details; use editable placeholders/configuration.
- No secrets in the repository.
- No fake screenshots or placeholder charts presented as measured results.

### Minimum test commands

Document and run commands equivalent to:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q
streamlit run app/streamlit_app.py
```

For Windows, document the equivalent virtual-environment activation command too.

---

# 17. Final self-audit before declaring completion

Create `FINAL_AUDIT.md` with a pass/fail/pending table. Verify:

- [ ] All four pages of `Mini Project 1.pdf` were reviewed.
- [ ] All required schema fields are supported.
- [ ] Raw data is preserved and provenance is recorded.
- [ ] Inventory reconciliation is implemented.
- [ ] Stock-out censoring is explicitly handled and documented.
- [ ] Baseline and candidate model are compared fairly.
- [ ] Temporal split and leakage checks are implemented.
- [ ] At least three EDA visualisations exist.
- [ ] Forecast uncertainty is shown and evaluated.
- [ ] Safe integer quantity constraints are enforced.
- [ ] Three policies are simulated on the same evaluation period.
- [ ] Waste and lost-sales costs are separately visible.
- [ ] Manager override and audit trail work.
- [ ] Closure-day correction works.
- [ ] AT-01, AT-02, AT-03 have genuine evidence or are marked pending.
- [ ] CP-1 to CP-5 have honest statuses.
- [ ] Tests pass in a clean environment.
- [ ] Model artifact and metadata are saved.
- [ ] README setup instructions work.
- [ ] AI usage disclosure exists.
- [ ] PPTX contains exactly 7 slides and has been visually inspected.
- [ ] PDF report follows all 8 mandatory sections and has been inspected.
- [ ] No fabricated metrics, sources, approvals, observed data, or savings appear.
- [ ] The student can explain the data, model, censoring, cost function, uncertainty, and limitations.

## 18. How to begin

Start by:
1. Inspecting the workspace and locating `Mini Project 1.pdf`.
2. Reading all four pages and creating `docs/requirements_extracted.md`.
3. Creating the requirement traceability matrix.
4. Proposing the project structure and a short implementation plan.
5. Implementing only Phase 1 first.

Then run Phase 1 checks and report:
- Files created.
- Commands executed.
- Actual test outputs.
- Requirements completed.
- Requirements still pending.
- Any decisions that need the student's or mentor's input.

**Do not skip directly to a finished-looking dashboard, PPT, or PDF. Build the evidence-backed project first, then generate the final presentation and report from the verified implementation and actual experiment outputs.**
