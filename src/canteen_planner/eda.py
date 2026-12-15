"""T3 Exploratory Data Analysis summary & labelled visualisations."""

from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from canteen_planner.censoring import flag_censoring, summarize_censoring
from canteen_planner.reconciliation import check_inventory_reconciliation


def compute_eda_summary(df: pd.DataFrame) -> dict:
    """Compute structured EDA diagnostics for reporting and dashboard display."""
    work = flag_censoring(check_inventory_reconciliation(df)[0])
    dates = pd.to_datetime(work["service_date"]).sort_values()
    full_range = pd.date_range(dates.min(), dates.max(), freq="D")
    missing_dates = sorted(
        list(set(full_range.strftime("%Y-%m-%d")) - set(work["service_date"].astype(str)))
    )

    # IQR outlier flagging per item (review flag only, never auto-deleted)
    q1 = work.groupby("item_id")["units_sold"].transform(lambda s: s.quantile(0.25))
    q3 = work.groupby("item_id")["units_sold"].transform(lambda s: s.quantile(0.75))
    iqr = (q3 - q1).clip(lower=1.0)
    outlier_mask = (work["units_sold"] < q1 - 1.5 * iqr) | (work["units_sold"] > q3 + 1.5 * iqr)

    return {
        "row_count": int(len(work)),
        "date_start": str(work["service_date"].min()),
        "date_end": str(work["service_date"].max()),
        "n_unique_dates": int(work["service_date"].nunique()),
        "missing_calendar_dates": missing_dates,
        "n_items": int(work["item_id"].nunique()),
        "meal_slots": sorted(work["meal_slot"].unique().tolist()),
        "day_type_counts": work["day_type"].value_counts().to_dict(),
        "event_flag_counts": work["event_flag"].value_counts().to_dict(),
        "outlier_review_count": int(outlier_mask.sum()),
        "censoring_table": summarize_censoring(work),
    }


def generate_eda_plots(
    df: pd.DataFrame,
    output_dir: Path,
    prefix: str = "canteen",
    source_label: str = "Synthetic Canteen Data",
) -> list[Path]:
    """Generate the three mandatory labelled EDA visualisations and return file paths."""
    output_dir.mkdir(parents=True, exist_ok=True)
    work = flag_censoring(df.copy())
    work["service_date_dt"] = pd.to_datetime(work["service_date"])

    plt.rcParams.update({"figure.dpi": 140, "axes.grid": True, "grid.alpha": 0.25})
    saved: list[Path] = []

    # 1. Item-level observed demand over time with censored days highlighted
    top_items = work.groupby("item_id")["units_sold"].mean().nlargest(3).index.tolist()
    sub = work[work["item_id"].isin(top_items)].copy()
    fig, ax = plt.subplots(figsize=(10, 4.6))
    colors = ["#1f77b4", "#2ca02c", "#9467bd"]
    for color, item in zip(colors, top_items):
        daily = (
            sub[sub["item_id"] == item]
            .groupby("service_date_dt", as_index=False)
            .agg(units_sold=("units_sold", "mean"), is_censored=("is_censored", "max"))
            .sort_values("service_date_dt")
        )
        ax.plot(daily["service_date_dt"], daily["units_sold"], label=f"{item} (mean sold)", color=color, linewidth=1.7)
        cen = daily[daily["is_censored"]]
        if len(cen):
            ax.scatter(
                cen["service_date_dt"],
                cen["units_sold"],
                color="#d62728",
                marker="x",
                s=45,
                zorder=5,
                label=f"{item} censored (D >= sold)" if item == top_items[0] else None,
            )
    ax.set_title(f"EDA 1: Observed Demand Trend & Stock-Out Censoring ({source_label})")
    ax.set_xlabel("Service Date")
    ax.set_ylabel("Mean Units Sold per Service (Lower Bound on Censored Days)")
    ax.legend(loc="upper left", fontsize=8, ncol=2)
    fig.tight_layout()
    p1 = output_dir / f"{prefix}_eda_1_demand_trend_censoring.png"
    fig.savefig(p1)
    plt.close(fig)
    saved.append(p1)

    # 2. Prepared vs Sold vs Leftover by item (or Sold + Stock-Out Share if prep log absent)
    fig, ax = plt.subplots(figsize=(9.5, 4.6))
    has_prep = work["units_prepared"].notna().any()
    if has_prep:
        agg = (
            work.groupby("item_id", as_index=False)[["units_prepared", "units_sold", "leftover_units"]]
            .mean()
            .sort_values("units_sold", ascending=False)
        )
        x = np.arange(len(agg))
        w = 0.26
        ax.bar(x - w, agg["units_prepared"], width=w, label="Mean Prepared", color="#4c78a8")
        ax.bar(x, agg["units_sold"], width=w, label="Mean Sold", color="#54a24b")
        ax.bar(x + w, agg["leftover_units"], width=w, label="Mean Leftover", color="#e45756")
        ax.set_xticks(x)
        ax.set_xticklabels(agg["item_id"], rotation=20, ha="right")
        ax.set_ylabel("Mean Units per Service")
        ax.set_title(f"EDA 2: Mean Prepared vs Sold vs Leftover by Item ({source_label})")
        ax.legend()
    else:
        agg = (
            work.groupby("meal_slot", as_index=False)
            .agg(mean_sold=("units_sold", "mean"), stockout_rate=("is_censored", "mean"))
        )
        x = np.arange(len(agg))
        ax2 = ax.twinx()
        ax.bar(x - 0.15, agg["mean_sold"], width=0.30, color="#4c78a8", label="Mean Units Sold")
        ax2.bar(x + 0.15, agg["stockout_rate"] * 100.0, width=0.30, color="#e45756", label="Censored Rate (%)")
        ax.set_xticks(x)
        ax.set_xticklabels(agg["meal_slot"])
        ax.set_ylabel("Mean Units Sold (100g serving equiv.)")
        ax2.set_ylabel("Stock-Out Censored Rate (%)")
        ax.set_title(f"EDA 2: Meal-Slot Sales vs Stock-Out Rate ({source_label})")
        lines1, labels1 = ax.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax.legend(lines1 + lines2, labels1 + labels2, loc="upper right")
    fig.tight_layout()
    p2 = output_dir / f"{prefix}_eda_2_prepared_sold_leftover.png"
    fig.savefig(p2)
    plt.close(fig)
    saved.append(p2)

    # 3. Demand distribution by day_type and event_flag
    fig, ax = plt.subplots(figsize=(9.5, 4.6))
    grp_dt = (
        work.groupby(["day_type", "event_flag"], as_index=False)["units_sold"]
        .mean()
        .sort_values("units_sold", ascending=False)
    )
    labels = [f"{r['day_type']} | event={int(r['event_flag'])}" for _, r in grp_dt.iterrows()]
    bar_colors = ["#f58518" if int(e) == 1 else "#4c78a8" for e in grp_dt["event_flag"]]
    ax.barh(labels, grp_dt["units_sold"], color=bar_colors)
    ax.set_xlabel("Mean Observed Units Sold")
    ax.set_title(f"EDA 3: Mean Observed Demand by Day Type & Event Status ({source_label})")
    fig.tight_layout()
    p3 = output_dir / f"{prefix}_eda_3_demand_by_day_type_event.png"
    fig.savefig(p3)
    plt.close(fig)
    saved.append(p3)

    return saved
