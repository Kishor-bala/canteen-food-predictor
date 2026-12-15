"""End-to-end reproducible ML training, evaluation, simulation, and artifact pipeline."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from canteen_planner.baselines import RollingMeanBaseline, SeasonalNaiveBaseline
from canteen_planner.censoring import flag_censoring, summarize_censoring
from canteen_planner.config import PROJECT_ROOT, load_cost_assumptions, load_settings
from canteen_planner.data_validation import validate_canteen_dataframe
from canteen_planner.eda import compute_eda_summary, generate_eda_plots
from canteen_planner.evaluation import (
    compute_regression_metrics,
    evaluate_model_with_censoring_awareness,
    per_item_error_breakdown,
)
from canteen_planner.features import build_forecast_features, chronological_split
from canteen_planner.models import fit_candidate_models
from canteen_planner.persistence import save_model_bundle
from canteen_planner.preprocessing import canonicalise_dataframe
from canteen_planner.reconciliation import check_inventory_reconciliation
from canteen_planner.simulation import simulate_three_policies
from canteen_planner.uncertainty import ResidualCalibrator

logger = logging.getLogger(__name__)


def _run_single_dataset_experiment(
    df_raw: pd.DataFrame,
    dataset_key: str,
    source_label: str,
    settings: dict[str, Any],
    ground_truth_df: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Run validation, EDA, chronological split, baseline+ML benchmark, calibration, and 3-policy simulation."""
    seed = int(settings["project"]["random_seed"])
    model_version = str(settings["project"]["model_version"])
    split_cfg = settings["split"]
    unc_cfg = settings["uncertainty"]

    val_rep = validate_canteen_dataframe(df_raw)
    if not val_rep.is_valid:
        raise ValueError(f"Validation failed for {dataset_key}: {val_rep.blocking_errors}")

    df_clean = canonicalise_dataframe(df_raw)
    df_rec, rec_sum = check_inventory_reconciliation(df_clean)
    df_cen = flag_censoring(
        df_rec,
        treat_equal_prepared_sold_as_possible_censored=bool(
            settings["censoring"]["treat_equal_prepared_sold_as_possible_censored"]
        ),
    )

    # Merge ground truth latent_demand ONLY for post-hoc evaluation (never as a feature)
    if ground_truth_df is not None:
        gt_sub = ground_truth_df[["service_date", "meal_slot", "item_id", "latent_demand"]].copy()
        gt_sub["service_date"] = pd.to_datetime(gt_sub["service_date"]).dt.strftime("%Y-%m-%d")
        df_cen = df_cen.merge(gt_sub, on=["service_date", "meal_slot", "item_id"], how="left")

    eda_sum = compute_eda_summary(df_cen)
    plots_dir = PROJECT_ROOT / "experiments" / "plots"
    eda_plots = generate_eda_plots(df_cen, plots_dir, prefix=dataset_key, source_label=source_label)

    # Build strictly shifted forecast-time features
    df_feat = build_forecast_features(
        df_cen, low_history_threshold=int(unc_cfg["low_history_threshold"])
    )
    train_df, val_df, cal_df, test_df, bounds = chronological_split(
        df_feat,
        train_frac=float(split_cfg["train_fraction"]),
        val_frac=float(split_cfg["val_fraction"]),
        cal_frac=float(split_cfg["cal_fraction"]),
    )

    # Fit baselines (on uncensored non-closed training rows)
    train_unc = train_df[
        (train_df["closure_flag"] == 0) & (train_df["censoring_status"] == "uncensored")
    ].copy()
    b_seasonal = SeasonalNaiveBaseline().fit(train_unc)
    b_rolling = RollingMeanBaseline().fit(train_unc)

    # Fit candidate ML models (uncensored_only primary strategy)
    candidates = fit_candidate_models(
        train_df, uncensored_only=True, random_seed=seed
    )

    all_models: dict[str, Any] = {
        b_seasonal.name: b_seasonal,
        b_rolling.name: b_rolling,
        **candidates,
    }

    # Evaluate all models on validation and chronological test window
    val_rows = []
    test_rows = []
    latent_col = "latent_demand" if "latent_demand" in test_df.columns else None

    for name, mdl in all_models.items():
        val_pred = mdl.predict(val_df)
        val_m = evaluate_model_with_censoring_awareness(
            val_df, val_pred, model_name=name, latent_col=latent_col
        )
        val_m["split"] = "validation"
        val_rows.append(val_m)

        test_pred = mdl.predict(test_df)
        test_m = evaluate_model_with_censoring_awareness(
            test_df, test_pred, model_name=name, latent_col=latent_col
        )
        test_m["split"] = "test"
        test_rows.append(test_m)

    val_comp_df = pd.DataFrame(val_rows).sort_values("uncensored_mae").reset_index(drop=True)
    test_comp_df = pd.DataFrame(test_rows).sort_values("uncensored_mae").reset_index(drop=True)

    # Select best model strictly from validation uncensored MAE (preferring ML over baseline if better, else retaining baseline)
    best_model_name = str(val_comp_df.iloc[0]["model"])
    best_model = all_models[best_model_name]

    # Calibrate prediction intervals on held-out calibration window
    cal_pred = best_model.predict(cal_df)
    calibrator = ResidualCalibrator.fit(
        cal_df,
        cal_pred,
        confidence_level=float(unc_cfg["default_confidence_level"]),
        low_history_threshold=int(unc_cfg["low_history_threshold"]),
    )

    test_pred_best = best_model.predict(test_df)
    coverage_stats = calibrator.evaluate_coverage(test_df, test_pred_best)
    per_item_df = per_item_error_breakdown(test_df, test_pred_best, group_col="item_id")
    per_slot_df = per_item_error_breakdown(test_df, test_pred_best, group_col="meal_slot")

    # Censoring-sensitivity comparison (uncensored_only vs naive_all_observed vs uplift_x1.15)
    sens_rows = []
    for label, unc_flag, uplift in [
        ("Uncensored_Only_Primary", True, None),
        ("Naive_All_Observed_Sales", False, None),
        ("Censored_Uplift_1.15x", False, 1.15),
    ]:
        m_dict = fit_candidate_models(
            train_df, uncensored_only=unc_flag, random_seed=seed, censoring_uplift_factor=uplift
        )
        # Evaluate the same architecture as best_model if it is ML, else HistGradientBoosting
        arch = best_model_name if best_model_name in m_dict else "HistGradientBoosting"
        mdl_s = m_dict[arch]
        pred_s = mdl_s.predict(test_df)
        ev_s = evaluate_model_with_censoring_awareness(
            test_df, pred_s, model_name=f"{arch} ({label})", latent_col=latent_col
        )
        ev_s["strategy"] = label
        sens_rows.append(ev_s)
    sens_df = pd.DataFrame(sens_rows)

    # Three-policy simulation (FR-04) on chronological test window
    item_costs, default_cost, cost_meta = load_cost_assumptions()
    train_medians = (
        train_unc.groupby(["item_id", "meal_slot"])["units_sold"].median().to_dict()
    )
    sim_summary, sim_detail = simulate_three_policies(
        test_df,
        test_pred_best,
        calibrator,
        item_costs,
        default_cost,
        train_item_slot_medians=train_medians,
        demand_col="units_sold",
        exclude_censored=True,
    )

    sim_latent_summary = pd.DataFrame()
    if latent_col:
        sim_latent_summary, _ = simulate_three_policies(
            test_df,
            test_pred_best,
            calibrator,
            item_costs,
            default_cost,
            train_item_slot_medians=train_medians,
            demand_col="latent_demand",
            exclude_censored=False,
        )

    # Extract 3 concrete holdout error examples (largest absolute error on uncensored test rows)
    err_df = test_df[(test_df["closure_flag"] == 0) & (test_df["censoring_status"] == "uncensored")].copy()
    err_df["predicted_units"] = np.round(best_model.predict(err_df), 2)
    err_df["abs_error"] = (err_df["predicted_units"] - err_df["units_sold"]).abs().round(2)
    err_df["signed_error"] = (err_df["predicted_units"] - err_df["units_sold"]).round(2)
    err_df["dataset"] = dataset_key
    top3_errors = err_df.sort_values("abs_error", ascending=False).head(3)[
        [
            "dataset",
            "service_date",
            "meal_slot",
            "item_id",
            "day_type",
            "event_flag",
            "units_sold",
            "predicted_units",
            "signed_error",
            "abs_error",
        ]
    ]

    # Save metrics tables
    metrics_dir = PROJECT_ROOT / "experiments" / "metrics"
    metrics_dir.mkdir(parents=True, exist_ok=True)
    test_comp_df.to_csv(metrics_dir / f"model_comparison_{dataset_key}.csv", index=False)
    val_comp_df.to_csv(metrics_dir / f"validation_comparison_{dataset_key}.csv", index=False)
    sens_df.to_csv(metrics_dir / f"censoring_sensitivity_{dataset_key}.csv", index=False)
    per_item_df.to_csv(metrics_dir / f"per_item_errors_{dataset_key}.csv", index=False)
    per_slot_df.to_csv(metrics_dir / f"per_slot_errors_{dataset_key}.csv", index=False)
    sim_summary.to_csv(metrics_dir / f"three_policy_simulation_{dataset_key}.csv", index=False)
    if not sim_latent_summary.empty:
        sim_latent_summary.to_csv(
            metrics_dir / f"three_policy_simulation_{dataset_key}_latent.csv", index=False
        )

    # Generate Model Comparison & Policy Simulation plots
    plt.rcParams.update({"figure.dpi": 140, "axes.grid": True, "grid.alpha": 0.25})
    fig, ax = plt.subplots(figsize=(9, 4.4))
    plot_df = test_comp_df.sort_values("uncensored_mae")
    colors = ["#2ca02c" if m == best_model_name else "#4c78a8" for m in plot_df["model"]]
    ax.barh(plot_df["model"], plot_df["uncensored_mae"], color=colors)
    ax.set_xlabel("Chronological Test MAE (Uncensored Services)")
    ax.set_title(f"Model Comparison on Test Holdout ({source_label})")
    fig.tight_layout()
    fig.savefig(plots_dir / f"{dataset_key}_model_comparison.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.8, 4.4))
    x = np.arange(len(sim_summary))
    w = 0.26
    ax.bar(x - w, sim_summary["total_waste_cost"], width=w, label="Waste Cost", color="#e45756")
    ax.bar(x, sim_summary["total_lost_sales_cost"], width=w, label="Lost-Sales Cost", color="#f58518")
    ax.bar(x + w, sim_summary["total_cost"], width=w, label="Total Simulated Cost", color="#4c78a8")
    ax.set_xticks(x)
    ax.set_xticklabels(sim_summary["policy"])
    ax.set_ylabel(f"Simulated Cost ({cost_meta['currency']})")
    ax.set_title(f"Three-Policy Cost Simulation ({source_label} | SIMULATION)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(plots_dir / f"{dataset_key}_three_policy_cost.png")
    plt.close(fig)

    # Save model bundle & metadata JSON
    metadata = {
        "dataset_key": dataset_key,
        "data_source_type": source_label,
        "model_name": best_model_name,
        "model_version": model_version,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_range": f"{df_cen['service_date'].min()} to {df_cen['service_date'].max()}",
        "row_count": int(len(df_cen)),
        "feature_list": getattr(best_model, "feature_columns", []),
        "hyperparameters": getattr(best_model, "hyperparameters", {}),
        "training_mode": getattr(best_model, "training_mode", "baseline"),
        "split_boundaries": bounds.__dict__,
        "validation_metrics": val_comp_df.to_dict(orient="records"),
        "test_metrics": test_comp_df.to_dict(orient="records"),
        "interval_coverage": coverage_stats,
        "reconciliation_summary": rec_sum.__dict__,
        "random_seed": seed,
        "known_limitations": [
            "Chronological holdout covers short evaluation window; statistical confidence is bounded by sample count.",
            "Stock-out days represent lower-bound demand (D >= units_sold) and are excluded from exact-target training.",
            "Cost simulations use example assumptions unless verified by the canteen manager.",
        ],
    }
    models_dir = PROJECT_ROOT / "models"
    save_model_bundle(
        best_model,
        calibrator,
        metadata,
        models_dir / f"{dataset_key}_demand_model.joblib",
        models_dir / f"{dataset_key}_model_metadata.json",
    )

    return {
        "dataset_key": dataset_key,
        "source_label": source_label,
        "best_model": best_model_name,
        "bounds": bounds,
        "rec_summary": rec_sum,
        "eda_summary": eda_sum,
        "eda_plots": eda_plots,
        "val_comp": val_comp_df,
        "test_comp": test_comp_df,
        "censoring_sensitivity": sens_df,
        "coverage": coverage_stats,
        "per_item": per_item_df,
        "sim_summary": sim_summary,
        "sim_latent_summary": sim_latent_summary,
        "top3_errors": top3_errors,
    }


def run_all_experiments() -> dict[str, Any]:
    """Run the full pipeline across both FreshRetailNet-LT+Centers and Synthetic Canteen datasets."""
    settings = load_settings()

    fr_path = PROJECT_ROOT / "data" / "processed" / "freshretail_mapped.csv"
    syn_path = PROJECT_ROOT / "data" / "synthetic" / "synthetic_canteen_data.csv"
    syn_gt_path = PROJECT_ROOT / "data" / "synthetic" / "synthetic_canteen_ground_truth.csv"

    fr_df = pd.read_csv(fr_path)
    syn_df = pd.read_csv(syn_path)
    syn_gt = pd.read_csv(syn_gt_path)

    res_fr = _run_single_dataset_experiment(
        fr_df,
        dataset_key="freshretail",
        source_label="public_fresh_retail_lt + fulfilment_center_info.csv",
        settings=settings,
    )
    res_syn = _run_single_dataset_experiment(
        syn_df,
        dataset_key="canteen_synthetic",
        source_label="synthetic_canteen",
        settings=settings,
        ground_truth_df=syn_gt,
    )

    # Default model alias points to freshretail (real-world dataset) or canteen_synthetic; keep both and alias canteen_synthetic as default app bundle
    # Also save combined experiment_log.csv and deliverables/final_results.csv
    run_ts = datetime.now(timezone.utc).isoformat()
    exp_rows = []
    for res in (res_fr, res_syn):
        for _, r in res["test_comp"].iterrows():
            exp_rows.append(
                {
                    "timestamp_utc": run_ts,
                    "dataset": res["dataset_key"],
                    "data_source_type": res["source_label"],
                    "train_window": f"{res['bounds'].train_start}..{res['bounds'].train_end}",
                    "test_window": f"{res['bounds'].test_start}..{res['bounds'].test_end}",
                    "model": r["model"],
                    "is_selected": bool(r["model"] == res["best_model"]),
                    "n_uncensored_test": r["n_uncensored"],
                    "uncensored_mae": r["uncensored_mae"],
                    "uncensored_rmse": r["uncensored_rmse"],
                    "uncensored_wape": r["uncensored_wape"],
                    "uncensored_bias": r["uncensored_bias"],
                    "n_censored_test": r["n_censored"],
                    "censored_below_lb_rate": r["censored_below_lb_rate"],
                    "latent_mae": r.get("latent_mae", np.nan),
                }
            )
    exp_df = pd.DataFrame(exp_rows)
    exp_path = PROJECT_ROOT / "experiments" / "experiment_log.csv"
    exp_df.to_csv(exp_path, index=False)

    final_res_path = PROJECT_ROOT / "deliverables" / "final_results.csv"
    final_res_path.parent.mkdir(parents=True, exist_ok=True)
    exp_df.to_csv(final_res_path, index=False)

    err_all = pd.concat([res_fr["top3_errors"], res_syn["top3_errors"]], ignore_index=True)
    err_all.to_csv(PROJECT_ROOT / "experiments" / "metrics" / "holdout_error_examples.csv", index=False)

    logger.info("Pipeline finished cleanly for both datasets.")
    return {"freshretail": res_fr, "canteen_synthetic": res_syn}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    out = run_all_experiments()
    for k, v in out.items():
        print(f"\n================ {k.upper()} ================")
        print("Selected best model (by val MAE):", v["best_model"])
        print("Coverage:", v["coverage"])
        print("Test Model Comparison:\n", v["test_comp"].to_string(index=False))
        print("Three-Policy Simulation:\n", v["sim_summary"].to_string(index=False))
        if not v["sim_latent_summary"].empty:
            print("Three-Policy Simulation (Latent Ground Truth):\n", v["sim_latent_summary"].to_string(index=False))
