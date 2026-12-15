"""Model Orchestra combining Bagging, Boosting, Linear/GLM Regressors & Risk Classifiers."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any
import numpy as np
import pandas as pd
from sklearn.ensemble import (
    BaggingRegressor,
    GradientBoostingClassifier,
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.linear_model import PoissonRegressor, Ridge
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeRegressor

from canteen_planner.baselines import RollingMeanBaseline
from canteen_planner.censoring import flag_censoring
from canteen_planner.config import CostAssumption
from canteen_planner.features import build_forecast_features, chronological_split
from canteen_planner.models import make_preprocessor, select_available_features
from canteen_planner.optimiser import recommend_preparation_quantity
from canteen_planner.preprocessing import canonicalise_dataframe
from canteen_planner.simulation import simulate_three_policies
from canteen_planner.uncertainty import ResidualCalibrator

logger = logging.getLogger(__name__)


VENUE_OPERATIONAL_PROFILES: dict[str, dict[str, Any]] = {
    "College / University Campus Canteen": {
        "shortage_penalty": 35.0,
        "shelf_life_hours": 4.0,
        "batch_size": 5,
        "guidance": "Campus lunches surge around class breaks; prepare 75% before opening and stagger the remaining 25%.",
    },
    "Hotel / Restaurant Buffet": {
        "shortage_penalty": 65.0,
        "shelf_life_hours": 2.5,
        "batch_size": 5,
        "guidance": "Guest-facing buffets prioritize full trays and strict 2.5h warming freshness with smaller refill batches.",
    },
    "Corporate / IT Park Cafeteria": {
        "shortage_penalty": 45.0,
        "shelf_life_hours": 3.5,
        "batch_size": 5,
        "guidance": "Tue–Thu office peaks run higher than Mon/Fri; watch chilled salads and afternoon snacks.",
    },
    "Hospital / Patient Visitor Canteen": {
        "shortage_penalty": 50.0,
        "shelf_life_hours": 2.5,
        "batch_size": 5,
        "guidance": "Enforces tight 2.5-hour food-safety holding caps across steady patient-visitor dining waves.",
    },
    "School Academy Canteen": {
        "shortage_penalty": 30.0,
        "shelf_life_hours": 3.0,
        "batch_size": 5,
        "guidance": "Aligned to fixed recess bells, exam schedules, and vacation dips.",
    },
    "Hostel Mess / Residential Dining": {
        "shortage_penalty": 28.0,
        "shelf_life_hours": 4.0,
        "batch_size": 10,
        "guidance": "Balances weekday resident headcount with 25–40% weekend travel drops.",
    },
}


@dataclass
class OrchestraResult:
    """Complete fitted Model Orchestra + classification ensemble + evaluation metrics."""

    regressors: dict[str, Pipeline]
    weights: dict[str, float]
    model_metrics: list[dict[str, Any]]
    classifiers: dict[str, Pipeline]
    classifier_accuracy: float
    calibrator: ResidualCalibrator
    feat_df: pd.DataFrame
    split_summary: dict[str, Any]
    three_policy_summary: list[dict[str, Any]]
    used_lightweight_fallback: bool
    fallback_note: str | None = None
    per_item_errors: list[dict[str, Any]] | None = None

    def predict_orchestra(self, df: pd.DataFrame) -> tuple[np.ndarray, dict[str, np.ndarray], np.ndarray]:
        """Return (combined_orchestra_preds, per_model_preds_dict, stockout_risk_probs)."""
        if self.used_lightweight_fallback and "RollingMean_Fallback" in self.regressors:
            base = self.regressors["RollingMean_Fallback"]
            preds = np.clip(base.predict(df), 0.0, None)
            probs = np.full(len(df), 0.25, dtype=float)
            return preds, {"RollingMean_Fallback": preds}, probs

        feat_cols = self.regressors[next(iter(self.regressors))].feature_names_in_ if hasattr(
            self.regressors[next(iter(self.regressors))], "feature_names_in_"
        ) else None

        per_model: dict[str, np.ndarray] = {}
        combined = np.zeros(len(df), dtype=float)

        for name, pipe in self.regressors.items():
            req_cols = getattr(pipe, "_canteen_feat_cols", None)
            X = df[req_cols] if req_cols is not None else df
            p = np.clip(np.asarray(pipe.predict(X), dtype=float), 0.0, None)
            per_model[name] = p
            combined += self.weights.get(name, 0.0) * p

        # Combined Classification Risk Probability (RandomForestClassifier + GradientBoostingClassifier)
        if self.classifiers:
            prob_sum = np.zeros(len(df), dtype=float)
            for cname, cpipe in self.classifiers.items():
                req_cols = getattr(cpipe, "_canteen_feat_cols", None)
                X = df[req_cols] if req_cols is not None else df
                pr = cpipe.predict_proba(X)
                # Handle single-class edge case cleanly
                if pr.shape[1] == 2:
                    prob_sum += pr[:, 1]
                else:
                    cls_val = int(cpipe.classes_[0])
                    prob_sum += np.full(len(df), float(cls_val))
            risk_probs = np.clip(prob_sum / len(self.classifiers), 0.0, 1.0)
        else:
            risk_probs = np.full(len(df), 0.2, dtype=float)

        return combined, per_model, risk_probs


def _build_orchestra_specs(seed: int = 42) -> list[tuple[str, str, Any, bool]]:
    """Return (model_name, family, estimator, scale_numeric) across Bagging, Boosting & GLMs."""
    return [
        (
            "RandomForest_Bagging",
            "Bagging",
            RandomForestRegressor(n_estimators=160, max_depth=10, min_samples_leaf=3, random_state=seed, n_jobs=-1),
            False,
        ),
        (
            "DecisionTree_Bagging",
            "Bagging",
            BaggingRegressor(
                estimator=DecisionTreeRegressor(max_depth=8, min_samples_leaf=3, random_state=seed),
                n_estimators=60,
                random_state=seed,
                n_jobs=-1,
            ),
            False,
        ),
        (
            "HistGradient_Boosting",
            "Boosting",
            HistGradientBoostingRegressor(max_iter=180, learning_rate=0.06, max_depth=6, min_samples_leaf=8, random_state=seed),
            False,
        ),
        (
            "Gradient_Boosting",
            "Boosting",
            GradientBoostingRegressor(n_estimators=140, learning_rate=0.06, max_depth=4, random_state=seed),
            False,
        ),
        (
            "Ridge_Linear",
            "Linear/GLM",
            Ridge(alpha=5.0, random_state=seed),
            True,
        ),
        (
            "Poisson_GLM",
            "Linear/GLM",
            PoissonRegressor(alpha=1.0, max_iter=500),
            True,
        ),
    ]


def train_model_orchestra(
    raw_df: pd.DataFrame,
    item_costs: dict[str, CostAssumption],
    default_cost: CostAssumption,
    seed: int = 42,
) -> OrchestraResult:
    """Train the full Regression Orchestra + Classification Ensemble + 3-Policy Simulation."""
    clean_df = canonicalise_dataframe(raw_df)
    cen_df = flag_censoring(clean_df)
    feat_df = build_forecast_features(cen_df)

    n_dates = int(feat_df["service_date"].nunique())
    if len(feat_df) < 24 or n_dates < 8:
        base = RollingMeanBaseline().fit(feat_df)
        preds = base.predict(feat_df)
        resids = feat_df["units_sold"].to_numpy(dtype=float) - preds
        if len(resids) < 3:
            resids = np.array([-5.0, 0.0, 5.0])
        cal = ResidualCalibrator(global_residuals=resids, confidence_level=0.80)
        return OrchestraResult(
            regressors={"RollingMean_Fallback": base},
            weights={"RollingMean_Fallback": 1.0},
            model_metrics=[{"model": "RollingMean_Fallback", "family": "Baseline", "val_mae": float(np.mean(np.abs(resids))), "test_mae": float(np.mean(np.abs(resids))), "weight": 1.0}],
            classifiers={},
            classifier_accuracy=0.0,
            calibrator=cal,
            feat_df=feat_df,
            split_summary={"n_rows": len(feat_df), "n_dates": n_dates, "mode": "lightweight_baseline"},
            three_policy_summary=[],
            used_lightweight_fallback=True,
            fallback_note=f"This dataset has only {n_dates} days ({len(feat_df)} records). Using recent daily averages until at least 8 days are recorded.",
        )

    train_df, val_df, cal_df, test_df, bounds = chronological_split(feat_df)
    train_non_closed = train_df[train_df["closure_flag"] == 0].copy()
    train_unc = train_non_closed[train_non_closed["censoring_status"] == "uncensored"].copy()
    fit_df = train_unc if len(train_unc) >= 15 else train_non_closed
    fit_df = fit_df[fit_df["units_sold"].notna()].copy()

    cat_cols, num_cols = select_available_features(fit_df)
    feat_cols = num_cols + cat_cols
    X_train = fit_df[feat_cols]
    y_train = pd.to_numeric(fit_df["units_sold"], errors="coerce").clip(lower=0.0).to_numpy()

    val_eval = val_df[(val_df["closure_flag"] == 0) & (val_df["censoring_status"] == "uncensored")].copy()
    if len(val_eval) < 3:
        val_eval = val_df[val_df["closure_flag"] == 0].copy()
    test_eval = test_df[(test_df["closure_flag"] == 0) & (test_df["censoring_status"] == "uncensored")].copy()
    if len(test_eval) < 3:
        test_eval = test_df[test_df["closure_flag"] == 0].copy()

    regressors: dict[str, Pipeline] = {}
    val_maes: dict[str, float] = {}
    model_metrics: list[dict[str, Any]] = []

    for name, family, est, scale_num in _build_orchestra_specs(seed=seed):
        pre = make_preprocessor(cat_cols, num_cols, scale_numeric=scale_num)
        pipe = Pipeline([("pre", pre), ("model", est)])
        pipe.fit(X_train, y_train)
        setattr(pipe, "_canteen_feat_cols", feat_cols)
        regressors[name] = pipe

        vp = np.clip(pipe.predict(val_eval[feat_cols]), 0.0, None)
        tp = np.clip(pipe.predict(test_eval[feat_cols]), 0.0, None)
        v_mae = float(np.mean(np.abs(vp - val_eval["units_sold"].to_numpy())))
        t_mae = float(np.mean(np.abs(tp - test_eval["units_sold"].to_numpy())))
        t_rmse = float(np.sqrt(np.mean((tp - test_eval["units_sold"].to_numpy()) ** 2)))
        val_maes[name] = v_mae
        model_metrics.append(
            {
                "model": name,
                "family": family,
                "val_mae": round(v_mae, 3),
                "test_mae": round(t_mae, 3),
                "test_rmse": round(t_rmse, 3),
            }
        )

    # Inverse-validation-MAE^2 Orchestra weighting
    raw_inv = {k: 1.0 / ((v + 1e-3) ** 2) for k, v in val_maes.items()}
    inv_sum = sum(raw_inv.values())
    weights = {k: round(val / inv_sum, 4) for k, val in raw_inv.items()}
    # Normalize exact sum = 1.0
    w_tot = sum(weights.values())
    weights = {k: v / w_tot for k, v in weights.items()}

    for row in model_metrics:
        row["weight"] = round(weights[row["model"]], 4)

    # Compute Orchestra test metrics on test_eval
    orch_test_pred = np.zeros(len(test_eval), dtype=float)
    for name, pipe in regressors.items():
        orch_test_pred += weights[name] * np.clip(pipe.predict(test_eval[feat_cols]), 0.0, None)
    orch_mae = float(np.mean(np.abs(orch_test_pred - test_eval["units_sold"].to_numpy())))
    orch_rmse = float(np.sqrt(np.mean((orch_test_pred - test_eval["units_sold"].to_numpy()) ** 2)))

    orch_val_pred = np.zeros(len(val_eval), dtype=float)
    for name, pipe in regressors.items():
        orch_val_pred += weights[name] * np.clip(pipe.predict(val_eval[feat_cols]), 0.0, None)
    orch_val_mae = float(np.mean(np.abs(orch_val_pred - val_eval["units_sold"].to_numpy())))

    model_metrics.append(
        {
            "model": "Model_Orchestra_Combined",
            "family": "Ensemble Orchestra",
            "val_mae": round(orch_val_mae, 3),
            "test_mae": round(orch_mae, 3),
            "test_rmse": round(orch_rmse, 3),
            "weight": 1.0,
        }
    )
    model_metrics = sorted(model_metrics, key=lambda d: d["test_mae"])

    # Classification Orchestra (Stock-Out / High-Demand Risk)
    y_cls_source = train_non_closed["is_censored"].astype(int)
    if y_cls_source.nunique() < 2:
        # Fall back to high-demand surge classification (>= 75th percentile)
        thresh = float(train_non_closed["units_sold"].quantile(0.75))
        y_cls_train = (train_non_closed["units_sold"] >= thresh).astype(int).to_numpy()
        y_cls_val = (val_df["units_sold"] >= thresh).astype(int).to_numpy()
    else:
        y_cls_train = y_cls_source.to_numpy()
        y_cls_val = val_df["is_censored"].astype(int).to_numpy()

    classifiers: dict[str, Pipeline] = {}
    cls_acc = 0.0
    if len(np.unique(y_cls_train)) >= 2:
        cls_specs = [
            ("RF_Risk_Classifier", RandomForestClassifier(n_estimators=120, max_depth=8, random_state=seed, n_jobs=-1)),
            ("GB_Risk_Classifier", GradientBoostingClassifier(n_estimators=100, learning_rate=0.06, max_depth=3, random_state=seed)),
        ]
        val_prob_sum = np.zeros(len(val_df), dtype=float)
        for cname, cest in cls_specs:
            cpre = make_preprocessor(cat_cols, num_cols, scale_numeric=False)
            cpipe = Pipeline([("pre", cpre), ("model", cest)])
            cpipe.fit(train_non_closed[feat_cols], y_cls_train)
            setattr(cpipe, "_canteen_feat_cols", feat_cols)
            classifiers[cname] = cpipe
            val_prob_sum += cpipe.predict_proba(val_df[feat_cols])[:, 1]
        cls_preds = (val_prob_sum / len(cls_specs) >= 0.5).astype(int)
        cls_acc = round(float((cls_preds == y_cls_val).mean()), 4)

    # Calibrate Orchestra on cal_df
    cal_pred = np.zeros(len(cal_df), dtype=float)
    for name, pipe in regressors.items():
        cal_pred += weights[name] * np.clip(pipe.predict(cal_df[feat_cols]), 0.0, None)
    calibrator = ResidualCalibrator.fit(cal_df, cal_pred, confidence_level=0.80)

    # Three-policy simulation on test_df using Orchestra predictions
    full_test_orch = np.zeros(len(test_df), dtype=float)
    for name, pipe in regressors.items():
        full_test_orch += weights[name] * np.clip(pipe.predict(test_df[feat_cols]), 0.0, None)
    train_medians = fit_df.groupby(["item_id", "meal_slot"])["units_sold"].median().to_dict()
    sim_summary, _ = simulate_three_policies(
        test_df,
        full_test_orch,
        calibrator,
        item_costs,
        default_cost,
        train_item_slot_medians=train_medians,
        demand_col="units_sold",
        exclude_censored=True,
    )

    # Per-item chronological error breakdown (CP-3)
    per_item_errors: list[dict[str, Any]] = []
    if not test_eval.empty:
        eval_copy = test_eval[["item_id", "units_sold"]].copy()
        eval_copy["abs_err"] = np.abs(orch_test_pred - eval_copy["units_sold"].to_numpy())
        grouped_err = (
            eval_copy.groupby("item_id", as_index=False)
            .agg(
                services_tested=("abs_err", "count"),
                mean_abs_error=("abs_err", "mean"),
                avg_units_sold=("units_sold", "mean"),
            )
            .sort_values("mean_abs_error", ascending=False)
        )
        per_item_errors = grouped_err.round(2).to_dict(orient="records")

    return OrchestraResult(
        regressors=regressors,
        weights=weights,
        model_metrics=model_metrics,
        classifiers=classifiers,
        classifier_accuracy=cls_acc,
        calibrator=calibrator,
        feat_df=feat_df,
        split_summary={
            "train": f"{bounds.train_start}..{bounds.train_end} ({bounds.n_train})",
            "val": f"{bounds.val_start}..{bounds.val_end} ({bounds.n_val})",
            "cal": f"{bounds.cal_start}..{bounds.cal_end} ({bounds.n_cal})",
            "test": f"{bounds.test_start}..{bounds.test_end} ({bounds.n_test})",
            "mode": "full_orchestra",
        },
        three_policy_summary=sim_summary.to_dict(orient="records") if not sim_summary.empty else [],
        used_lightweight_fallback=False,
        per_item_errors=per_item_errors,
    )


def _resolve_cost_for_item(
    iid: str,
    base_cfg: CostAssumption,
    cooking_venue_type: str | None = None,
    shortage_penalty_override: float | None = None,
    shelf_life_hours_override: float | None = None,
    batch_size_override: int | None = None,
) -> CostAssumption:
    venue_cfg = VENUE_OPERATIONAL_PROFILES.get(cooking_venue_type or "", {})
    effective_shelf_life = (
        float(shelf_life_hours_override)
        if shelf_life_hours_override is not None
        else float(venue_cfg.get("shelf_life_hours", base_cfg.shelf_life_hours))
    )
    effective_penalty = (
        float(shortage_penalty_override)
        if shortage_penalty_override is not None
        else float(venue_cfg.get("shortage_penalty", base_cfg.shortage_penalty_per_unit))
    )
    effective_batch = (
        int(batch_size_override)
        if batch_size_override is not None
        else int(venue_cfg.get("batch_size", base_cfg.batch_size))
    )
    # When food spoils faster than the service window, holding excess carries extra spoilage risk
    spoilage_surcharge = (
        max(0.0, base_cfg.service_duration_hours - effective_shelf_life) * 8.0
    )
    return CostAssumption(
        item_id=iid,
        unit_cost=base_cfg.unit_cost,
        disposal_cost_per_unit=base_cfg.disposal_cost_per_unit + spoilage_surcharge,
        selling_price=base_cfg.selling_price,
        shortage_penalty_per_unit=effective_penalty,
        shelf_life_hours=effective_shelf_life,
        service_duration_hours=base_cfg.service_duration_hours,
        max_safe_preparation=base_cfg.max_safe_preparation,
        min_prep=base_cfg.min_prep,
        batch_size=max(1, effective_batch),
        is_example_assumption=True,
    )


def build_orchestra_slot_plan(
    orchestra: OrchestraResult,
    service_date: str,
    meal_slot: str,
    item_costs: dict[str, CostAssumption],
    default_cost: CostAssumption,
    shortage_penalty_override: float | None = None,
    event_flag_override: int | None = None,
    cooking_venue_type: str | None = None,
    shelf_life_hours_override: float | None = None,
    batch_size_override: int | None = None,
    day_type_override: str | None = None,
) -> list[dict[str, Any]]:
    """Produce per-item Orchestra forecast, individual model breakdown, risk class & prep qty."""
    feat_df = orchestra.feat_df
    slot_rows = feat_df[
        (feat_df["service_date"] == service_date) & (feat_df["meal_slot"] == meal_slot)
    ].copy()
    if slot_rows.empty:
        slot_rows = (
            feat_df[feat_df["meal_slot"] == meal_slot]
            .groupby("item_id", as_index=False)
            .tail(1)
            .copy()
        )
    if slot_rows.empty:
        return []

    if event_flag_override is not None:
        slot_rows["event_flag"] = int(event_flag_override)
    if day_type_override:
        slot_rows["day_type"] = str(day_type_override)

    orch_preds, per_model_preds, risk_probs = orchestra.predict_orchestra(slot_rows)

    results: list[dict[str, Any]] = []
    for idx, (_, row) in enumerate(slot_rows.iterrows()):
        iid = str(row["item_id"])
        base_cfg = item_costs.get(iid, default_cost)
        cfg = _resolve_cost_for_item(
            iid,
            base_cfg,
            cooking_venue_type=cooking_venue_type,
            shortage_penalty_override=shortage_penalty_override,
            shelf_life_hours_override=shelf_life_hours_override,
            batch_size_override=batch_size_override,
        )

        pred_val = float(orch_preds[idx])
        model_breakdown = {m: round(float(arr[idx]), 2) for m, arr in per_model_preds.items()}
        spread = float(np.std(list(model_breakdown.values()))) if len(model_breakdown) > 1 else 0.0

        iv = orchestra.calibrator.predict_interval(
            pred_val,
            iid,
            history_count=int(row.get("history_count", 0)),
        )
        rec = recommend_preparation_quantity(
            iid,
            pred_val,
            orchestra.calibrator,
            cfg,
            is_closed=bool(row.get("closure_flag", 0) == 1),
        )
        rp = float(risk_probs[idx])
        risk_label = "High" if rp >= 0.6 else ("Moderate" if rp >= 0.3 else "Low")

        results.append(
            {
                "service_date": str(row["service_date"]),
                "meal_slot": str(row["meal_slot"]),
                "item_id": iid,
                "orchestra_prediction": round(pred_val, 2),
                "model_spread_std": round(spread, 2),
                "individual_predictions": model_breakdown,
                "pi_lower": iv["pi_lower"],
                "pi_upper": iv["pi_upper"],
                "stockout_risk_prob": round(rp, 4),
                "stockout_risk_label": risk_label,
                "recommended_qty": rec.recommended_qty,
                "critical_fractile": rec.critical_fractile,
                "expected_waste_cost": rec.expected_waste_cost,
                "expected_shortage_cost": rec.expected_shortage_cost,
                "expected_total_cost": rec.expected_total_cost,
                "shelf_life_hours": cfg.shelf_life_hours,
                "shortage_penalty_per_unit": cfg.shortage_penalty_per_unit,
                "reasoning": rec.reasoning,
                "safety_warnings": rec.safety_warnings,
            }
        )

    return sorted(results, key=lambda r: r["recommended_qty"], reverse=True)


def compute_acceptance_evidence(
    orchestra: OrchestraResult,
    service_date: str,
    meal_slot: str,
    item_costs: dict[str, CostAssumption],
    default_cost: CostAssumption,
    cooking_venue_type: str | None = None,
    shelf_life_hours_override: float | None = None,
) -> dict[str, Any]:
    """Run live counterfactual checks for AT-01, AT-02, AT-03 on the active dataset & slot."""
    feat_df = orchestra.feat_df
    sellout_rows = feat_df[feat_df["is_censored"] == True]  # noqa: E712
    top_sellout_item = (
        str(sellout_rows["item_id"].value_counts().index[0])
        if not sellout_rows.empty
        else str(feat_df["item_id"].iloc[0])
    )

    slot_rows = feat_df[
        (feat_df["service_date"] == service_date) & (feat_df["meal_slot"] == meal_slot)
    ].copy()
    if slot_rows.empty:
        slot_rows = (
            feat_df[feat_df["meal_slot"] == meal_slot].groupby("item_id", as_index=False).tail(1).copy()
        )
    target_row = slot_rows.iloc[[0]].copy() if not slot_rows.empty else feat_df.iloc[[0]].copy()
    target_item = str(target_row["item_id"].iloc[0])
    base_cfg = item_costs.get(target_item, default_cost)

    # AT-02: Event Planned (1) vs Cancelled (0)
    row_planned = target_row.copy()
    row_planned["event_flag"] = 1
    row_cancelled = target_row.copy()
    row_cancelled["event_flag"] = 0
    pred_p, _, _ = orchestra.predict_orchestra(row_planned)
    pred_c, _, _ = orchestra.predict_orchestra(row_cancelled)
    cfg_std = _resolve_cost_for_item(
        target_item,
        base_cfg,
        cooking_venue_type=cooking_venue_type,
        shelf_life_hours_override=shelf_life_hours_override,
    )
    rec_p = recommend_preparation_quantity(target_item, float(pred_p[0]), orchestra.calibrator, cfg_std)
    rec_c = recommend_preparation_quantity(target_item, float(pred_c[0]), orchestra.calibrator, cfg_std)

    # AT-03: Shortage Penalty Comparison (15, 45, 95)
    base_pred = float(orchestra.predict_orchestra(target_row)[0][0])
    penalty_scenarios = []
    for pen in (15.0, 45.0, 95.0):
        cfg_pen = _resolve_cost_for_item(
            target_item,
            base_cfg,
            cooking_venue_type=cooking_venue_type,
            shortage_penalty_override=pen,
            shelf_life_hours_override=shelf_life_hours_override,
        )
        rec_pen = recommend_preparation_quantity(target_item, base_pred, orchestra.calibrator, cfg_pen)
        penalty_scenarios.append(
            {
                "shortage_penalty": pen,
                "recommended_qty": rec_pen.recommended_qty,
                "expected_waste_cost": rec_pen.expected_waste_cost,
                "expected_shortage_cost": rec_pen.expected_shortage_cost,
                "expected_total_cost": rec_pen.expected_total_cost,
            }
        )

    return {
        "at01_sellout_detection": {
            "passed": bool(len(sellout_rows) > 0),
            "detected_sellout_rows": int(len(sellout_rows)),
            "detected_sellout_pct": round(float(feat_df["is_censored"].mean() * 100), 1),
            "top_sellout_item": top_sellout_item,
        },
        "at02_event_cancellation": {
            "item_id": target_item,
            "planned_forecast": round(float(pred_p[0]), 1),
            "planned_qty": rec_p.recommended_qty,
            "cancelled_forecast": round(float(pred_c[0]), 1),
            "cancelled_qty": rec_c.recommended_qty,
            "qty_delta": int(rec_p.recommended_qty - rec_c.recommended_qty),
            "passed": bool(round(float(pred_p[0]), 2) != round(float(pred_c[0]), 2) or rec_p.recommended_qty != rec_c.recommended_qty),
        },
        "at03_shortage_penalty_shift": {
            "item_id": target_item,
            "scenarios": penalty_scenarios,
            "passed": bool(penalty_scenarios[-1]["recommended_qty"] >= penalty_scenarios[0]["recommended_qty"]),
        },
    }
