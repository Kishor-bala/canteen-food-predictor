"""Model persistence, metadata JSON, and safe baseline fallback loader."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import platform
from typing import Any
import joblib
import numpy as np
import pandas as pd
import sklearn

from canteen_planner.baselines import RollingMeanBaseline
from canteen_planner.models import CandidateModelWrapper
from canteen_planner.uncertainty import ResidualCalibrator

logger = logging.getLogger(__name__)


def save_model_bundle(
    model: CandidateModelWrapper | Any,
    calibrator: ResidualCalibrator,
    metadata: dict[str, Any],
    model_path: Path,
    metadata_path: Path,
) -> None:
    """Persist fitted model + calibrator via joblib and provenance metadata JSON."""
    model_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.parent.mkdir(parents=True, exist_ok=True)

    bundle = {
        "model": model,
        "calibrator": calibrator,
        "model_version": metadata.get("model_version", "1.0.0"),
    }
    joblib.dump(bundle, model_path)

    enriched_meta = {
        **metadata,
        "saved_at_utc": datetime.now(timezone.utc).isoformat(),
        "package_versions": {
            "python": platform.python_version(),
            "scikit_learn": sklearn.__version__,
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "joblib": joblib.__version__,
        },
    }
    with metadata_path.open("w", encoding="utf-8") as fh:
        json.dump(enriched_meta, fh, indent=2, default=str)
    logger.info("Saved model bundle to %s and metadata to %s", model_path, metadata_path)


def load_model_bundle_safe(
    model_path: Path,
    metadata_path: Path,
    fallback_train_df: pd.DataFrame | None = None,
) -> tuple[Any, ResidualCalibrator, dict[str, Any], bool, str | None]:
    """Load saved model bundle; fall back visibly to RollingMeanBaseline on error.

    Never fails silently: returns (model, calibrator, metadata, used_fallback, warning_msg).
    """
    try:
        if not model_path.exists():
            raise FileNotFoundError(f"Model artifact missing: {model_path}")
        bundle = joblib.load(model_path)
        if not isinstance(bundle, dict) or "model" not in bundle or "calibrator" not in bundle:
            raise ValueError("Corrupt model bundle: missing required keys ('model', 'calibrator').")
        meta = {}
        if metadata_path.exists():
            with metadata_path.open("r", encoding="utf-8") as fh:
                meta = json.load(fh)
        return bundle["model"], bundle["calibrator"], meta, False, None
    except Exception as exc:
        warning = (
            f"FALLBACK ACTIVE: Could not load saved model ({exc}). "
            "Using RollingMeanBaseline with conservative residual fallback."
        )
        logger.warning(warning)
        baseline = RollingMeanBaseline()
        if fallback_train_df is not None and len(fallback_train_df) > 0:
            baseline.fit(fallback_train_df)
        cal = ResidualCalibrator(global_residuals=np.array([-10.0, 0.0, 10.0]))
        meta = {
            "model_name": baseline.name,
            "model_version": "fallback-baseline",
            "used_fallback": True,
            "fallback_reason": str(exc),
        }
        return baseline, cal, meta, True, warning
