"""FR-05 Time-aware conformal/residual prediction intervals and quantile estimation."""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class ResidualCalibrator:
    """Empirical / split-conformal residual calibrator fitted on held-out calibration window.

    Produces next-service prediction intervals (not confidence intervals for the mean)
    and supports arbitrary quantile extraction for cost-aware newsvendor decisions.
    """

    global_residuals: np.ndarray
    item_residuals: dict[str, np.ndarray] = field(default_factory=dict)
    confidence_level: float = 0.80
    low_history_threshold: int = 7
    min_item_cal_samples: int = 10

    @classmethod
    def fit(
        cls,
        cal_df: pd.DataFrame,
        y_pred_cal: np.ndarray,
        confidence_level: float = 0.80,
        low_history_threshold: int = 7,
    ) -> "ResidualCalibrator":
        """Fit on uncensored, non-closed calibration rows only."""
        work = cal_df.copy()
        work["_pred"] = np.asarray(y_pred_cal, dtype=float)
        mask = (work.get("closure_flag", 0) == 0) & (
            work.get("censoring_status", "uncensored") == "uncensored"
        )
        valid = work[mask & work["units_sold"].notna()]
        if len(valid) == 0:
            logger.warning("No uncensored calibration rows; using conservative zero-centered fallback.")
            return cls(
                global_residuals=np.array([-5.0, 0.0, 5.0]),
                confidence_level=confidence_level,
                low_history_threshold=low_history_threshold,
            )

        resids = (valid["units_sold"].to_numpy(dtype=float) - valid["_pred"].to_numpy(dtype=float))
        item_res: dict[str, np.ndarray] = {}
        for item_id, grp in valid.groupby("item_id"):
            r = grp["units_sold"].to_numpy(dtype=float) - grp["_pred"].to_numpy(dtype=float)
            if len(r) >= 5:
                item_res[str(item_id)] = r

        return cls(
            global_residuals=resids,
            item_residuals=item_res,
            confidence_level=confidence_level,
            low_history_threshold=low_history_threshold,
        )

    def _get_residuals_for_item(self, item_id: str) -> tuple[np.ndarray, bool]:
        r = self.item_residuals.get(str(item_id))
        if r is not None and len(r) >= self.min_item_cal_samples:
            return r, False
        return self.global_residuals, True

    def predict_quantile(
        self,
        point_pred: float,
        quantile: float,
        item_id: str,
    ) -> float:
        """Return calibrated demand quantile at probability level `quantile` in (0, 1)."""
        q = float(np.clip(quantile, 0.01, 0.99))
        resids, _ = self._get_residuals_for_item(item_id)
        # Finite-sample conformal-style adjustment for upper quantiles
        n = len(resids)
        adj_q = float(np.clip(q * (n + 1) / n if q >= 0.5 else q, 0.01, 0.99))
        offset = float(np.quantile(resids, adj_q))
        return float(max(0.0, point_pred + offset))

    def predict_interval(
        self,
        point_pred: float,
        item_id: str,
        history_count: int | None = None,
        is_censored_history: bool = False,
    ) -> dict[str, float | bool | str]:
        """Compute next-service prediction interval and explicit confidence note."""
        alpha = 1.0 - self.confidence_level
        resids, used_global = self._get_residuals_for_item(item_id)
        n = len(resids)
        abs_q_level = min(0.99, float(np.ceil((n + 1) * (1.0 - alpha)) / n))
        half_width = float(np.quantile(np.abs(resids), abs_q_level))

        low = float(max(0.0, point_pred - half_width))
        high = float(max(low, point_pred + half_width))

        low_conf = used_global or (
            history_count is not None and history_count < self.low_history_threshold
        )
        notes = []
        if used_global:
            notes.append("Using global calibration residuals (limited item calibration samples).")
        if history_count is not None and history_count < self.low_history_threshold:
            notes.append(f"Cold-start / sparse item history ({history_count} prior services).")
        if is_censored_history:
            notes.append("Item has stock-out censoring; upper tail demand may exceed observed sales.")

        return {
            "point_forecast": round(float(max(0.0, point_pred)), 2),
            "pi_lower": round(low, 2),
            "pi_upper": round(high, 2),
            "pi_width": round(high - low, 2),
            "confidence_level": self.confidence_level,
            "low_confidence_warning": low_conf,
            "uncertainty_note": " ".join(notes) if notes else "Calibrated on held-out uncensored residuals.",
        }

    def evaluate_coverage(self, test_df: pd.DataFrame, y_pred_test: np.ndarray) -> dict[str, float]:
        """Measure empirical prediction interval coverage and mean width on uncensored test rows."""
        work = test_df.copy()
        work["_pred"] = np.asarray(y_pred_test, dtype=float)
        unc = work[(work.get("closure_flag", 0) == 0) & (work["censoring_status"] == "uncensored")]
        if len(unc) == 0:
            return {"n_uncensored": 0, "empirical_coverage": float("nan"), "mean_pi_width": float("nan")}

        covered = []
        widths = []
        for _, row in unc.iterrows():
            iv = self.predict_interval(float(row["_pred"]), str(row["item_id"]))
            y_true = float(row["units_sold"])
            covered.append(iv["pi_lower"] <= y_true <= iv["pi_upper"])
            widths.append(float(iv["pi_width"]))

        return {
            "n_uncensored": int(len(unc)),
            "nominal_coverage": float(self.confidence_level),
            "empirical_coverage": round(float(np.mean(covered)), 4),
            "mean_pi_width": round(float(np.mean(widths)), 2),
        }
