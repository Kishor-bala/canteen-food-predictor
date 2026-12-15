"""FR-03 & AT-01 Stock-out censoring detection, reporting, and training separation."""

from __future__ import annotations

import logging
import pandas as pd

logger = logging.getLogger(__name__)


def flag_censoring(
    df: pd.DataFrame,
    treat_equal_prepared_sold_as_possible_censored: bool = True,
) -> pd.DataFrame:
    """Label each service row's demand-censoring status transparently.

    Rules:
    - 'closed_service': closure_flag == 1 or day_type == 'closure'
    - 'censored_confirmed': explicit stockout_flag == 1 (or stockout_hours > 0).
      Observed units_sold is strictly a lower bound (D >= units_sold).
    - 'possible_censored': no explicit stockout_flag, but units_prepared > 0 and
      units_sold == units_prepared (leftover_units == 0).
    - 'uncensored': service ran and no stock-out signal was observed.
    """
    out = df.copy()
    if "closure_flag" in out.columns:
        closure_col = pd.to_numeric(out["closure_flag"], errors="coerce").fillna(0) == 1
    else:
        closure_col = pd.Series(False, index=out.index)
    closure = closure_col | (out["day_type"].astype(str).str.lower() == "closure")

    explicit_stockout = pd.Series(False, index=out.index)
    if "stockout_flag" in out.columns:
        explicit_stockout = explicit_stockout | (
            pd.to_numeric(out["stockout_flag"], errors="coerce").fillna(0) == 1
        )
    elif "stockout_hours" in out.columns:
        explicit_stockout = explicit_stockout | (
            pd.to_numeric(out["stockout_hours"], errors="coerce").fillna(0) > 0
        )

    prep = pd.to_numeric(out["units_prepared"], errors="coerce")
    sold = pd.to_numeric(out["units_sold"], errors="coerce")
    equal_prep_sold = (
        treat_equal_prepared_sold_as_possible_censored
        & prep.notna()
        & (prep > 0)
        & ((prep - sold).abs() <= 1e-6)
    )

    status = pd.Series("uncensored", index=out.index, dtype="object")
    status.loc[equal_prep_sold & (~explicit_stockout)] = "possible_censored"
    status.loc[explicit_stockout] = "censored_confirmed"
    status.loc[closure] = "closed_service"

    out["censoring_status"] = status
    out["is_censored"] = status.isin(["censored_confirmed", "possible_censored"])
    out["demand_lower_bound"] = sold
    out["target_for_exact_training"] = sold.where(status == "uncensored", pd.NA)

    logger.info(
        "Censoring flagged: uncensored=%d confirmed=%d possible=%d closed=%d",
        int((status == "uncensored").sum()),
        int((status == "censored_confirmed").sum()),
        int((status == "possible_censored").sum()),
        int((status == "closed_service").sum()),
    )
    return out


def summarize_censoring(df: pd.DataFrame) -> pd.DataFrame:
    """Return per-item censoring counts, proportions, and selection-bias note."""
    if "censoring_status" not in df.columns:
        df = flag_censoring(df)

    grouped = (
        df.groupby("item_id", dropna=False)
        .agg(
            total_services=("censoring_status", "count"),
            uncensored_count=("censoring_status", lambda s: int((s == "uncensored").sum())),
            censored_confirmed_count=(
                "censoring_status",
                lambda s: int((s == "censored_confirmed").sum()),
            ),
            possible_censored_count=(
                "censoring_status",
                lambda s: int((s == "possible_censored").sum()),
            ),
            closed_count=("censoring_status", lambda s: int((s == "closed_service").sum())),
            mean_observed_sold=("units_sold", "mean"),
        )
        .reset_index()
    )
    grouped["censored_total"] = (
        grouped["censored_confirmed_count"] + grouped["possible_censored_count"]
    )
    grouped["censored_rate"] = (
        grouped["censored_total"] / grouped["total_services"].clip(lower=1)
    ).round(4)
    return grouped


def split_uncensored_and_censored(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Separate reliable uncensored training observations from censored lower-bound rows."""
    if "censoring_status" not in df.columns:
        df = flag_censoring(df)
    uncensored = df[df["censoring_status"] == "uncensored"].copy()
    censored = df[df["is_censored"]].copy()
    return uncensored, censored
