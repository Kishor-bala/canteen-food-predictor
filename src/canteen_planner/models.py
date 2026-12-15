"""FR-02 Candidate ML models, censoring-aware training wrapper, and safe model bundle."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import logging
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import PoissonRegressor, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from canteen_planner.features import (
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    OPTIONAL_CONTEXT_FEATURES,
)

logger = logging.getLogger(__name__)


def select_available_features(df: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Return active categorical and numeric feature lists supported by df."""
    cat_cols = [c for c in CATEGORICAL_FEATURES if c in df.columns]
    num_cols = [c for c in NUMERIC_FEATURES if c in df.columns]
    for opt in OPTIONAL_CONTEXT_FEATURES:
        if opt in df.columns and df[opt].notna().any():
            num_cols.append(opt)
    return cat_cols, num_cols


def make_preprocessor(cat_cols: list[str], num_cols: list[str], scale_numeric: bool) -> ColumnTransformer:
    """Build fit-on-train-only preprocessing pipeline."""
    num_steps: list[tuple[str, Any]] = [("imputer", SimpleImputer(strategy="median"))]
    if scale_numeric:
        num_steps.append(("scaler", StandardScaler()))
    num_pipe = Pipeline(num_steps)

    cat_pipe = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", num_pipe, num_cols),
            ("cat", cat_pipe, cat_cols),
        ],
        remainder="drop",
    )


@dataclass
class CandidateModelWrapper:
    """Wrapper holding a fitted sklearn pipeline and its active feature schema."""

    name: str
    pipeline: Pipeline
    feature_columns: list[str]
    cat_columns: list[str]
    num_columns: list[str]
    hyperparameters: dict[str, Any] = field(default_factory=dict)
    training_mode: str = "uncensored_only"

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        """Predict non-negative demand point estimates."""
        X = df[self.feature_columns].copy()
        raw = self.pipeline.predict(X)
        return np.clip(np.asarray(raw, dtype=float), 0.0, None)


def build_candidate_specs(random_seed: int = 42) -> list[tuple[str, Any, bool, dict[str, Any]]]:
    """Return justified candidate model specifications for tabular demand forecasting."""
    return [
        (
            "Ridge_Linear",
            Ridge(alpha=5.0, random_state=random_seed),
            True,
            {"alpha": 5.0},
        ),
        (
            "Poisson_GLM",
            PoissonRegressor(alpha=1.0, max_iter=500),
            True,
            {"alpha": 1.0, "max_iter": 500},
        ),
        (
            "RandomForest",
            RandomForestRegressor(
                n_estimators=180,
                max_depth=10,
                min_samples_leaf=3,
                random_state=random_seed,
                n_jobs=-1,
            ),
            False,
            {"n_estimators": 180, "max_depth": 10, "min_samples_leaf": 3},
        ),
        (
            "HistGradientBoosting",
            HistGradientBoostingRegressor(
                max_iter=200,
                learning_rate=0.06,
                max_depth=6,
                min_samples_leaf=10,
                l2_regularization=1.0,
                random_state=random_seed,
            ),
            False,
            {
                "max_iter": 200,
                "learning_rate": 0.06,
                "max_depth": 6,
                "min_samples_leaf": 10,
                "l2_regularization": 1.0,
            },
        ),
    ]


def fit_candidate_models(
    train_df: pd.DataFrame,
    target_col: str = "units_sold",
    uncensored_only: bool = True,
    random_seed: int = 42,
    censoring_uplift_factor: float | None = None,
) -> dict[str, CandidateModelWrapper]:
    """Fit all candidate models cleanly on the training window.

    When uncensored_only=True, excludes closed and stockout-censored rows from
    exact-demand target training. Optionally applies a documented lower-bound
    uplift sensitivity adjustment when censoring_uplift_factor is set.
    """
    work = train_df.copy()
    if "closure_flag" in work.columns:
        work = work[work["closure_flag"] == 0]

    mode = "uncensored_only"
    if uncensored_only and "censoring_status" in work.columns:
        unc = work[work["censoring_status"] == "uncensored"].copy()
        if len(unc) >= 15:
            work = unc
        else:
            mode = "all_non_closed_fallback_insufficient_uncensored"
            logger.warning("Fewer than 15 uncensored rows (%d); falling back.", len(unc))
    elif censoring_uplift_factor is not None and "is_censored" in work.columns:
        mode = f"censored_uplift_x{censoring_uplift_factor:.2f}"
        work[target_col] = pd.to_numeric(work[target_col], errors="coerce").astype(float)
        mask = work["is_censored"].astype(bool)
        work.loc[mask, target_col] = work.loc[mask, target_col] * float(censoring_uplift_factor)
    else:
        mode = "naive_all_observed_sales"

    work = work[work[target_col].notna()].copy()
    cat_cols, num_cols = select_available_features(work)
    feat_cols = num_cols + cat_cols
    X_train = work[feat_cols]
    y_train = pd.to_numeric(work[target_col], errors="coerce").clip(lower=0.0).to_numpy()

    fitted: dict[str, CandidateModelWrapper] = {}
    for name, est, scale_num, params in build_candidate_specs(random_seed=random_seed):
        pre = make_preprocessor(cat_cols, num_cols, scale_numeric=scale_num)
        pipe = Pipeline([("pre", pre), ("model", est)])
        pipe.fit(X_train, y_train)
        fitted[name] = CandidateModelWrapper(
            name=name,
            pipeline=pipe,
            feature_columns=feat_cols,
            cat_columns=cat_cols,
            num_columns=num_cols,
            hyperparameters=params,
            training_mode=mode,
        )
    return fitted
