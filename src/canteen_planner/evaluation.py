"""Evaluation metrics, subset diagnostics, and censoring lower-bound checks."""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_regression_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
) -> dict[str, float]:
    """Compute MAE, RMSE, WAPE (zero-safe), and signed Bias."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    if len(yt) == 0:
        return {"n": 0, "mae": np.nan, "rmse": np.nan, "wape": np.nan, "bias": np.nan}

    err = yp - yt
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    denom = float(np.sum(np.abs(yt)))
    wape = float(np.sum(np.abs(err)) / denom) if denom > 1e-9 else float("nan")
    bias = float(np.mean(err))
    return {
        "n": int(len(yt)),
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "wape": round(wape, 4) if not np.isnan(wape) else float("nan"),
        "bias": round(bias, 4),
    }


def evaluate_model_with_censoring_awareness(
    df: pd.DataFrame,
    y_pred: np.ndarray,
    model_name: str,
    latent_col: str | None = None,
) -> dict[str, float | str]:
    """Evaluate predictions separately on uncensored rows and censored lower-bound rows.

    On censored rows, observed units_sold is only a lower bound (D >= units_sold),
    so we report censored_below_lower_bound_rate instead of treating units_sold as exact truth.
    If ground-truth latent_col is available (synthetic benchmark only), also report latent MAE/RMSE.
    """
    work = df.copy()
    work["_pred"] = np.asarray(y_pred, dtype=float)
    non_closed = work[work.get("closure_flag", 0) == 0]

    unc = non_closed[non_closed["censoring_status"] == "uncensored"]
    cen = non_closed[non_closed["is_censored"]]

    unc_m = compute_regression_metrics(unc["units_sold"].to_numpy(), unc["_pred"].to_numpy())
    cen_lb_viol = (
        float((cen["_pred"] < cen["units_sold"]).mean()) if len(cen) > 0 else float("nan")
    )
    cen_mean_margin = (
        float((cen["_pred"] - cen["units_sold"]).mean()) if len(cen) > 0 else float("nan")
    )

    res: dict[str, float | str] = {
        "model": model_name,
        "n_uncensored": unc_m["n"],
        "uncensored_mae": unc_m["mae"],
        "uncensored_rmse": unc_m["rmse"],
        "uncensored_wape": unc_m["wape"],
        "uncensored_bias": unc_m["bias"],
        "n_censored": int(len(cen)),
        "censored_below_lb_rate": round(cen_lb_viol, 4) if not np.isnan(cen_lb_viol) else float("nan"),
        "censored_mean_margin_above_sold": (
            round(cen_mean_margin, 4) if not np.isnan(cen_mean_margin) else float("nan")
        ),
    }

    if latent_col and latent_col in non_closed.columns and non_closed[latent_col].notna().any():
        lat_m = compute_regression_metrics(
            non_closed[latent_col].to_numpy(), non_closed["_pred"].to_numpy()
        )
        res["latent_mae"] = lat_m["mae"]
        res["latent_rmse"] = lat_m["rmse"]
        res["latent_wape"] = lat_m["wape"]
        res["latent_bias"] = lat_m["bias"]

    return res


def per_item_error_breakdown(
    df: pd.DataFrame,
    y_pred: np.ndarray,
    group_col: str = "item_id",
) -> pd.DataFrame:
    """Compute per-item or per-slot MAE, RMSE, WAPE, Bias on uncensored rows."""
    work = df.copy()
    work["_pred"] = np.asarray(y_pred, dtype=float)
    unc = work[(work.get("closure_flag", 0) == 0) & (work["censoring_status"] == "uncensored")]
    rows = []
    for key, grp in unc.groupby(group_col):
        m = compute_regression_metrics(grp["units_sold"].to_numpy(), grp["_pred"].to_numpy())
        rows.append({group_col: key, **m})
    return pd.DataFrame(rows).sort_values("mae", ascending=False).reset_index(drop=True)
