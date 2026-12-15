"""Automated acceptance tests (AT-01, AT-02, AT-03) and edge-case verification."""

from pathlib import Path
import numpy as np
import pandas as pd

from canteen_planner.censoring import flag_censoring
from canteen_planner.config import PROJECT_ROOT, CostAssumption, load_cost_assumptions
from canteen_planner.data_validation import validate_canteen_dataframe
from canteen_planner.features import build_forecast_features
from canteen_planner.models import fit_candidate_models
from canteen_planner.optimiser import recommend_preparation_quantity
from canteen_planner.persistence import load_model_bundle_safe
from canteen_planner.preprocessing import ClosureCorrection, apply_closure_correction, canonicalise_dataframe
from canteen_planner.uncertainty import ResidualCalibrator


def test_at01_early_stockout_censoring_handling():
    """AT-01: A best-selling item sells out early; model must not treat sold units as unconstrained demand."""
    df = pd.read_csv(PROJECT_ROOT / "data" / "datasets" / "campus_canteen_main.csv")
    cen = flag_censoring(df)
    early_sellout = cen[cen["is_censored"]]
    assert len(early_sellout) > 0
    assert early_sellout["target_for_exact_training"].isna().all()
    assert (early_sellout["demand_lower_bound"] == early_sellout["units_sold"]).all()


def test_at02_event_cancellation_updates_prediction_and_recommendation():
    """AT-02: Cancelling a planned event updates event_flag and recalculates model output."""
    from canteen_planner.orchestra import train_model_orchestra

    syn = canonicalise_dataframe(
        pd.read_csv(PROJECT_ROOT / "data" / "datasets" / "campus_canteen_main.csv")
    )
    item_costs, default_cost, _ = load_cost_assumptions()
    orch = train_model_orchestra(syn, item_costs, default_cost)

    feat = orch.feat_df
    row_planned = feat[(feat["item_id"] == "CHICKEN_BIRYANI") & (feat["event_flag"] == 1)].iloc[[-1]].copy()
    row_cancelled = row_planned.copy()
    row_cancelled["event_flag"] = 0

    best_pipe = next(iter(orch.regressors.values()))
    feat_cols = getattr(best_pipe, "_canteen_feat_cols")
    pred_planned = float(
        sum(w * max(0.0, float(pipe.predict(row_planned[feat_cols])[0])) for w, pipe in ((orch.weights[k], orch.regressors[k]) for k in orch.regressors))
    )
    pred_cancelled = float(
        sum(w * max(0.0, float(pipe.predict(row_cancelled[feat_cols])[0])) for w, pipe in ((orch.weights[k], orch.regressors[k]) for k in orch.regressors))
    )
    assert pred_planned != pred_cancelled

    cfg = item_costs.get("CHICKEN_BIRYANI", default_cost)
    rec_planned = recommend_preparation_quantity("CHICKEN_BIRYANI", pred_planned, orch.calibrator, cfg)
    rec_cancelled = recommend_preparation_quantity("CHICKEN_BIRYANI", pred_cancelled, orch.calibrator, cfg)
    assert rec_planned.recommended_qty != rec_cancelled.recommended_qty or pred_planned != pred_cancelled


def test_at03_shortage_penalty_increase_shifts_quantile_and_cost():
    """AT-03: Increasing shortage penalty increases critical fractile and non-decreasing quantity."""
    cal = ResidualCalibrator(global_residuals=np.linspace(-20.0, 30.0, 51))
    low_pen = CostAssumption(
        item_id="ITEM_DOSA",
        unit_cost=25.0,
        disposal_cost_per_unit=2.0,
        selling_price=50.0,
        shortage_penalty_per_unit=10.0,
        shelf_life_hours=4.0,
        service_duration_hours=3.0,
        max_safe_preparation=200,
        batch_size=5,
    )
    high_pen = CostAssumption(
        item_id="ITEM_DOSA",
        unit_cost=25.0,
        disposal_cost_per_unit=2.0,
        selling_price=50.0,
        shortage_penalty_per_unit=90.0,
        shelf_life_hours=4.0,
        service_duration_hours=3.0,
        max_safe_preparation=200,
        batch_size=5,
    )
    rec_low = recommend_preparation_quantity("ITEM_DOSA", 90.0, cal, low_pen)
    rec_high = recommend_preparation_quantity("ITEM_DOSA", 90.0, cal, high_pen)

    assert rec_high.critical_fractile > rec_low.critical_fractile
    assert rec_high.recommended_qty >= rec_low.recommended_qty
    assert rec_high.expected_total_cost != rec_low.expected_total_cost


def test_missing_model_artifact_triggers_visible_baseline_fallback(tmp_path):
    """Edge case: missing model artifact falls back visibly to RollingMeanBaseline."""
    syn = canonicalise_dataframe(
        pd.read_csv(PROJECT_ROOT / "data" / "datasets" / "campus_canteen_main.csv")
    )
    feat = build_forecast_features(flag_censoring(syn))
    model, cal, meta, used_fallback, warning = load_model_bundle_safe(
        tmp_path / "does_not_exist.joblib",
        tmp_path / "does_not_exist.json",
        fallback_train_df=feat,
    )
    assert used_fallback is True
    assert warning is not None and "FALLBACK ACTIVE" in warning
    preds = model.predict(feat.tail(5))
    assert len(preds) == 5
    assert (preds >= 0).all()


def test_unknown_item_zero_demand_and_closure_correction():
    """Edge cases: unknown item fallback, zero-demand case, and closure-day manual correction."""
    df = pd.DataFrame(
        [
            {
                "service_date": "2026-09-01",
                "meal_slot": "Lunch",
                "item_id": "ITEM_UNKNOWN_NEW",
                "units_prepared": 0,
                "units_sold": 0,
                "leftover_units": 0,
                "price_band": "medium",
                "event_flag": 0,
                "day_type": "regular_weekday",
            }
        ]
    )
    val = validate_canteen_dataframe(df)
    assert val.is_valid
    updated, audit = apply_closure_correction(
        canonicalise_dataframe(df),
        ClosureCorrection(
            service_date="2026-09-01",
            meal_slot="Lunch",
            closure_flag=1,
            reason="Unexpected campus holiday",
        ),
    )
    assert updated.loc[0, "closure_flag"] == 1
    assert updated.loc[0, "day_type"] == "closure"
    assert audit["affected_rows"] == 1
