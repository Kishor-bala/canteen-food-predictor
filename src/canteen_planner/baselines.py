"""FR-02 Mandatory seasonal-naive and rolling-mean baselines with cold-start fallback."""

from __future__ import annotations

import numpy as np
import pandas as pd


class SeasonalNaiveBaseline:
    """Predict demand using same-weekday lag (lag_7_sold), falling back to recent/slot mean."""

    name = "Baseline_SeasonalNaive_7d"

    def __init__(self) -> None:
        self.item_slot_means_: dict[tuple[str, str], float] = {}
        self.slot_means_: dict[str, float] = {}
        self.global_mean_: float = 0.0

    def fit(self, train_df: pd.DataFrame, target_col: str = "units_sold") -> "SeasonalNaiveBaseline":
        valid = train_df[train_df[target_col].notna()]
        self.global_mean_ = float(valid[target_col].mean()) if len(valid) else 0.0
        self.slot_means_ = valid.groupby("meal_slot")[target_col].mean().to_dict()
        self.item_slot_means_ = (
            valid.groupby(["item_id", "meal_slot"])[target_col].mean().to_dict()
        )
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        preds = []
        for _, row in df.iterrows():
            if pd.notna(row.get("lag_7_sold")):
                val = float(row["lag_7_sold"])
            elif pd.notna(row.get("roll_mean_7")):
                val = float(row["roll_mean_7"])
            else:
                key = (str(row["item_id"]), str(row["meal_slot"]))
                val = self.item_slot_means_.get(
                    key, self.slot_means_.get(str(row["meal_slot"]), self.global_mean_)
                )
            preds.append(max(0.0, val))
        return np.asarray(preds, dtype=float)


class RollingMeanBaseline:
    """Predict demand using shifted 7-service rolling mean with item-slot and slot fallbacks."""

    name = "Baseline_RollingMean_7d"

    def __init__(self) -> None:
        self.item_slot_weekday_means_: dict[tuple[str, str, int], float] = {}
        self.item_slot_means_: dict[tuple[str, str], float] = {}
        self.slot_means_: dict[str, float] = {}
        self.global_mean_: float = 0.0

    def fit(self, train_df: pd.DataFrame, target_col: str = "units_sold") -> "RollingMeanBaseline":
        valid = train_df[train_df[target_col].notna()]
        self.global_mean_ = float(valid[target_col].mean()) if len(valid) else 0.0
        self.slot_means_ = valid.groupby("meal_slot")[target_col].mean().to_dict()
        self.item_slot_means_ = (
            valid.groupby(["item_id", "meal_slot"])[target_col].mean().to_dict()
        )
        if "is_weekend" in valid.columns:
            self.item_slot_weekday_means_ = (
                valid.groupby(["item_id", "meal_slot", "is_weekend"])[target_col]
                .mean()
                .to_dict()
            )
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        preds = []
        for _, row in df.iterrows():
            key_wk = (str(row["item_id"]), str(row["meal_slot"]), int(row.get("is_weekend", 0)))
            key = (str(row["item_id"]), str(row["meal_slot"]))
            if pd.notna(row.get("roll_mean_7")) and int(row.get("history_count", 0)) >= 3:
                val = float(row["roll_mean_7"])
            elif key_wk in self.item_slot_weekday_means_:
                val = float(self.item_slot_weekday_means_[key_wk])
            elif key in self.item_slot_means_:
                val = float(self.item_slot_means_[key])
            else:
                val = float(self.slot_means_.get(str(row["meal_slot"]), self.global_mean_))
            preds.append(max(0.0, val))
        return np.asarray(preds, dtype=float)
