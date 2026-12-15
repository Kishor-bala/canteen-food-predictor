# Extracted Requirements — ML-05: Smart Canteen Food Waste Planner

**Primary Source:** `Mini Project 1.pdf` (Cybernaut EdTech, Project Requirements / ML-05, Student Project SRS, Oct 2026, 4 pages)  
**Secondary Build Specification:** `Smart_Canteen_Antigravity_Master_Prompt.md`

---

## 1. Project Metadata (Page 1)
- **Project Code:** `ML-05`
- **Title:** Smart Canteen Food Waste Planner
- **Focus:** Demand Forecast + Decision Analytics
- **Level:** Advanced beginner
- **Duration:** 4 weeks
- **Submission:** Working prototype + evidence-based report
- **Problem Statement:** *"How much of each menu item should a campus canteen prepare to reduce waste without causing frequent stock-outs?"*
- **Project Description:** Demand changes across exam schedules, weather, events and menu popularity. A canteen manager can tolerate limited stock-outs but cannot overproduce expensive perishable items.
- **Scope & Exclusions:** Forecast next-service item demand and recommend prep quantities under unit cost, shelf-life and shortage penalty assumptions. No automated food-safety judgments.
- **Student Assignment Register:** `TEAM / STUDENT ID` and `MENTOR ASSIGNED DATA / VARIANT` (to be filled by student/mentor).

---

## 2. Dataset & Data Sources (Page 2, Section 05)
- **Minimum schema / fields:**
  1. `service_date`
  2. `meal_slot`
  3. `item_id`
  4. `units_prepared`
  5. `units_sold`
  6. `leftover_units`
  7. `price_band`
  8. `event_flag`
  9. `day_type`
- **Censoring requirement:** Track censoring when stock-outs hide true demand.
- **Allowed dataset source:** Canteen-approved manual daily log over 4+ weeks, OR transparent synthetic demand plus at least 2 days of observed spot counts.
- **Workspace / User-Provided Datasets (to document in `data/manifests/data_source_manifest.yaml`):**
  1. `fulfilment_center_info.csv` (attached in project root — static center metadata: `center_id`, `city_code`, `region_code`, `center_type`, `op_area`).
  2. `Dingdong-Inc/FreshRetailNet-LT` (Hugging Face Datasets — real-world fresh retail demand dataset with explicit hourly stock-out/censoring indicators, mapped transparently to the ML-05 schema with provenance).
  3. Synthetic canteen development dataset + `observed_data_template.csv` (clearly marked `PENDING` for real canteen 2-day spot counts until entered by the student/canteen).

---

## 3. Functional Requirements (Page 1 & Page 2, Section 03 & 06)
| ID | Required System Behaviour |
|----|---------------------------|
| **FR-01** | Check `prepared = sold + leftover` when no other disposal is documented. |
| **FR-02** | Build a seasonal/rolling baseline and candidate demand model. |
| **FR-03** | Estimate safe quantity rules and document stock-out censoring. |
| **FR-04** | Simulate waste cost and lost-sales cost under three policies. |
| **FR-05** | Present per-item uncertainty and a manager override feature. |

---

## 4. Non-Functional Requirements (Page 2, Section 07)
| ID | Quality / Safety Requirement |
|----|------------------------------|
| **NFR-01** | Never optimize costs by ignoring food-safety or shelf-life (stock-life) constraints. |
| **NFR-02** | Every savings estimate must declare costs, assumptions and time horizon. |
| **NFR-03** | Allow manual correction of unusual closure days. |

---

## 5. Unique Team Constraint (Page 2, Section 08)
- Different item sets and distinct cost matrices for each student/team; observe and document one genuinely surprising demand day.
- Mentor defines a team-specific input variation and holdout sample; final evaluation includes data or scenarios not supplied in an online tutorial.

---

## 6. Required Student Tasks (Page 3, Section 09)
| Task | Work to Complete |
|------|------------------|
| **T1 / Definition** | Write a one-page use-case, target/output definition, decision user, exclusions and a requirement traceability table. |
| **T2 / Data acquisition** | Gather permitted data, record exact source/licensing, fix schema inconsistencies, and keep unchanged raw records. |
| **T3 / EDA and validity** | Document missing values, distributions, outliers, grouping, time ordering and target/feature leakage risks. |
| **T4 / Baseline and modelling** | Implement a simple baseline plus suitable ML alternatives, with a reproducible split and logged experiment settings. |
| **T5 / Verification** | Run the listed acceptance tests, inspect errors by data subset, and justify the metric and any prediction uncertainty. |
| **T6 / Prototype** | Build a small, reliable user interface or CLI with valid inputs/outputs, graceful error handling and saved model version. |
| **T7 / Review-ready evidence** | Maintain an experiment journal, repo history, source attribution, AI-usage disclosure, setup README and final report. |

---

## 7. Acceptance Test Cases (Page 3, Section 10)
| Case | Instructor / Input Condition | Expected Evidence |
|------|------------------------------|-------------------|
| **AT-01** | A best-selling item sells out early | Model cannot assume observed sales equal unconstrained demand. |
| **AT-02** | One planned event is cancelled | New prep advice responds to the changed event feature. |
| **AT-03** | Mentor changes shortage penalty | Show impact on quantity and expected cost trade-off. |

---

## 8. Mentor Checkpoints (Page 4, Section 11)
| Review | Checkpoint / Evidence to Present | Status |
|--------|----------------------------------|--------|
| **CP-1** | Verify inventory reconciliation and identify censored days. | `PENDING` (awaiting mentor sign-off) |
| **CP-2** | Approve event calendar and prohibit fabricated observed sales. | `PENDING` (awaiting mentor sign-off) |
| **CP-3** | Check baseline, forecast intervals and by-item errors. | `PENDING` (awaiting mentor sign-off) |
| **CP-4** | Have students defend waste-vs-stock-out penalty choices. | `PENDING` (awaiting mentor sign-off) |
| **CP-5** | Vary perishability or penalty during the live demonstration. | `PENDING` (awaiting mentor sign-off) |

---

## 9. Mandatory Final Report Format (Page 4, Section 12)
1. Cover & abstract (Project code/title, student/team IDs, mentor, 150–200 word abstract)
2. Problem & objectives (Local problem context, measurable outcomes, scope, exclusions, stakeholders)
3. Literature & sources (Minimum 3 relevant references plus dataset license/permission statement)
4. Data & EDA (Schema, cleaning log, missingness, statistics, 3 labelled visualizations)
5. Design & methods (System architecture, train/test strategy, baseline and model rationale)
6. Results & experiments (Metrics, baseline comparison, model table, 3 error examples, test logs)
7. Safety & limitations (Privacy, data suitability, failures, confidence and known constraints)
8. Conclusion & appendix (Practical findings, future improvements, source files, screenshots, repo link)

---

## 10. Required Submission Artifacts (Page 4, Section 13)
- Reconciled item ledger, baseline plots, holdout errors, scenario simulator, cost assumption sheet, manager-facing dashboard.
- Mandatory files: `SRS.pdf`, `final_report.pdf` (plus `Smart_Canteen_Food_Waste_Planner_Report.pdf/.md`), `Smart_Canteen_Food_Waste_Planner_Presentation.pptx` (exactly 7 slides), `README.md`, `requirements.txt`, source code, data/source manifest, results table, acceptance-test evidence, and a 3–5 minute demonstration script.
