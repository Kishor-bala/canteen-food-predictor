"""Generator for 5 domain-specific multi-canteen datasets (>= 2,000 rows each).

Each generated CSV uses strictly the 9 required columns:
    service_date, meal_slot, item_id, units_prepared, units_sold,
    leftover_units, price_band, event_flag, day_type
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pandas as pd

from canteen_planner.config import PROJECT_ROOT

EXACT_REQUIRED_COLUMNS: list[str] = [
    "service_date",
    "meal_slot",
    "item_id",
    "units_prepared",
    "units_sold",
    "leftover_units",
    "price_band",
    "event_flag",
    "day_type",
]


@dataclass(frozen=True)
class DatasetSpec:
    """Configuration for generating one realistic multi-month canteen dataset."""

    key: str
    filename: str
    display_name: str
    description: str
    start_date: str
    n_days: int
    seed: int
    menu: list[tuple[str, str, str, float]]  # (meal_slot, item_id, price_band, base_demand)
    weekend_mult: float
    special_day_label: str
    special_day_mult: float
    event_mult: float
    holiday_mult: float
    prep_buffer_mean: float


DATASET_SPECS: list[DatasetSpec] = [
    DatasetSpec(
        key="builtin_campus_canteen",
        filename="campus_canteen_main.csv",
        display_name="College Campus Canteen",
        description="210 days across Breakfast, Lunch, Snacks & Dinner (2,520 records)",
        start_date="2026-01-05",
        n_days=210,
        seed=101,
        menu=[
            ("Breakfast", "IDLI_SAMBAR", "low", 105.0),
            ("Breakfast", "MASALA_DOSA", "medium", 92.0),
            ("Breakfast", "FILTER_COFFEE", "low", 130.0),
            ("Lunch", "SOUTH_INDIAN_MEALS", "medium", 145.0),
            ("Lunch", "CHICKEN_BIRYANI", "high", 118.0),
            ("Lunch", "VEG_FRIED_RICE", "medium", 88.0),
            ("Lunch", "CURD_RICE", "low", 72.0),
            ("Snacks", "PUNJABI_SAMOSA", "low", 140.0),
            ("Snacks", "MASALA_TEA", "low", 155.0),
            ("Snacks", "VEG_PUFF", "low", 95.0),
            ("Dinner", "CHAPATI_KURMA", "medium", 98.0),
            ("Dinner", "EGG_DOSA", "medium", 84.0),
        ],
        weekend_mult=0.45,
        special_day_label="exam_day",
        special_day_mult=0.84,
        event_mult=1.32,
        holiday_mult=0.22,
        prep_buffer_mean=1.08,
    ),
    DatasetSpec(
        key="builtin_office_cafeteria",
        filename="corporate_techpark_cafeteria.csv",
        display_name="Corporate Tech Park Cafeteria",
        description="200 days of corporate breakfast, lunch, snacks & dinner logs (2,400 records)",
        start_date="2026-01-10",
        n_days=200,
        seed=202,
        menu=[
            ("Breakfast", "POHA_BOWL", "low", 85.0),
            ("Breakfast", "OMELETTE_TOAST", "medium", 78.0),
            ("Breakfast", "ESPRESSO_LATTE", "high", 125.0),
            ("Lunch", "EXEC_NORTH_THALI", "high", 150.0),
            ("Lunch", "GRILLED_CHICKEN_BOWL", "high", 112.0),
            ("Lunch", "PANEER_TIKKA_WRAP", "medium", 96.0),
            ("Lunch", "MILLET_KHICHDI", "medium", 68.0),
            ("Snacks", "FRESH_FRUIT_CUP", "medium", 90.0),
            ("Snacks", "COLD_COFFEE", "high", 132.0),
            ("Snacks", "MULTIGRAIN_SANDWICH", "medium", 82.0),
            ("Dinner", "ROTI_DAL_COMBO", "medium", 64.0),
            ("Dinner", "PANEER_NOODLES", "high", 58.0),
        ],
        weekend_mult=0.20,
        special_day_label="hybrid_low_day",
        special_day_mult=0.68,
        event_mult=1.38,
        holiday_mult=0.15,
        prep_buffer_mean=1.09,
    ),
    DatasetSpec(
        key="builtin_hospital_canteen",
        filename="hospital_visitor_canteen.csv",
        display_name="Hospital & Visitor Canteen",
        description="220 days of continuous 24/7 patient-visitor dining logs (2,640 records)",
        start_date="2026-01-01",
        n_days=220,
        seed=303,
        menu=[
            ("Breakfast", "SOFT_IDLI_PLATE", "low", 128.0),
            ("Breakfast", "UPMA_CHUTNEY", "low", 96.0),
            ("Breakfast", "GINGER_TEA", "low", 160.0),
            ("Lunch", "BALANCED_VEG_MEAL", "medium", 158.0),
            ("Lunch", "KHICHDI_BOWL", "low", 115.0),
            ("Lunch", "HERBED_RICE_CURRY", "medium", 104.0),
            ("Lunch", "BUTTERMILK_CUP", "low", 138.0),
            ("Snacks", "SOUP_CROUSTONS", "medium", 86.0),
            ("Snacks", "FILTER_TEA_BISCUIT", "low", 148.0),
            ("Snacks", "BANANA_MILKSHAKE", "medium", 78.0),
            ("Dinner", "PHULKA_SUBZI", "medium", 122.0),
            ("Dinner", "PLAIN_DOSA", "low", 108.0),
        ],
        weekend_mult=0.78,
        special_day_label="opd_peak_day",
        special_day_mult=1.18,
        event_mult=1.24,
        holiday_mult=0.68,
        prep_buffer_mean=1.07,
    ),
    DatasetSpec(
        key="builtin_school_canteen",
        filename="school_academy_canteen.csv",
        display_name="School Academy Canteen",
        description="240 days of school breakfast, lunch & snack schedules (2,400 records)",
        start_date="2026-01-05",
        n_days=240,
        seed=404,
        menu=[
            ("Breakfast", "PONGAL_VADA", "low", 94.0),
            ("Breakfast", "BREAD_JAM_MILK", "low", 112.0),
            ("Lunch", "MINI_MEAL_THALI", "medium", 148.0),
            ("Lunch", "VEG_PULAO_RAITA", "medium", 136.0),
            ("Lunch", "TOMATO_PASTA_CUP", "medium", 110.0),
            ("Lunch", "LEMON_RICE_CHIPS", "low", 102.0),
            ("Snacks", "VEG_CUTLET", "low", 126.0),
            ("Snacks", "MANGO_JUICE_BOX", "low", 144.0),
            ("Snacks", "CHOCO_MUFFIN", "medium", 98.0),
            ("Dinner", "HOSTEL_CHAPATI_BOX", "medium", 76.0),
        ],
        weekend_mult=0.25,
        special_day_label="exam_day",
        special_day_mult=0.80,
        event_mult=1.42,
        holiday_mult=0.18,
        prep_buffer_mean=1.08,
    ),
    DatasetSpec(
        key="builtin_hostel_mess",
        filename="hostel_residential_mess.csv",
        display_name="Residential Hostel Mess",
        description="190 days across resident dining Breakfast, Lunch, Snacks & Dinner (2,280 records)",
        start_date="2026-01-12",
        n_days=190,
        seed=505,
        menu=[
            ("Breakfast", "ALOO_PARATHA_CURD", "low", 138.0),
            ("Breakfast", "POORI_MASALA", "low", 145.0),
            ("Breakfast", "HOT_MILK_TEA", "low", 165.0),
            ("Lunch", "DAL_RICE_PAPAD", "low", 162.0),
            ("Lunch", "RAJMA_CHAWAL", "medium", 148.0),
            ("Lunch", "EGG_CURRY_RICE", "high", 118.0),
            ("Snacks", "BREAD_PAKORA", "low", 132.0),
            ("Snacks", "MASALA_CHAI", "low", 156.0),
            ("Snacks", "MAGGI_BOWL", "low", 115.0),
            ("Dinner", "ROTI_PANEER_GRAVY", "high", 152.0),
            ("Dinner", "JEERA_RICE_DAL", "medium", 134.0),
            ("Dinner", "HOT_GULAB_JAMUN", "high", 120.0),
        ],
        weekend_mult=0.72,
        special_day_label="exam_day",
        special_day_mult=1.09,
        event_mult=1.28,
        holiday_mult=0.45,
        prep_buffer_mean=1.07,
    ),
]


def generate_single_dataset(spec: DatasetSpec, out_dir: Path | None = None) -> pd.DataFrame:
    """Generate a single realistic dataset with strictly the 9 required columns."""
    rng = np.random.default_rng(spec.seed)
    dates = pd.date_range(start=spec.start_date, periods=spec.n_days, freq="D")

    rows: list[dict[str, object]] = []
    # Track trailing observed sales per (meal_slot, item_id) so kitchen prep follows realistic momentum
    prev_demand: dict[tuple[str, str], float] = {
        (slot, item): base for slot, item, _, base in spec.menu
    }

    for day_idx, dt in enumerate(dates):
        dow = dt.day_of_week  # 0=Mon .. 6=Sun
        is_weekend = dow >= 5

        # Assign calendar day_type
        if is_weekend:
            day_type = "weekend"
        elif (day_idx % 30) in (18, 19, 20, 21, 22):
            day_type = spec.special_day_label
        elif (day_idx % 45) == 14:
            day_type = "holiday"
        elif dow in (1, 2, 3):
            day_type = "normal_day"
        else:
            day_type = "normal_day"

        # Realistic scheduled event rate (~8-10% of non-holiday days)
        event_flag = 1 if (day_type != "holiday" and rng.random() < 0.09) else 0

        # Smooth seasonal wave across weeks + slight weekday peak on Tue/Wed/Thu
        seasonal = 1.0 + 0.07 * np.sin(2.0 * np.pi * day_idx / 42.0)
        weekday_shape = {0: 0.98, 1: 1.05, 2: 1.08, 3: 1.04, 4: 0.94, 5: 1.0, 6: 0.92}[dow]

        day_mult = seasonal * weekday_shape
        if day_type == "weekend":
            day_mult *= spec.weekend_mult
        elif day_type == spec.special_day_label:
            day_mult *= spec.special_day_mult
        elif day_type == "holiday":
            day_mult *= spec.holiday_mult
        if event_flag == 1:
            day_mult *= spec.event_mult

        dt_str = dt.strftime("%Y-%m-%d")

        for slot, item_id, price_band, base_demand in spec.menu:
            item_wave = 1.0 + 0.05 * np.cos(2.0 * np.pi * (day_idx + hash(item_id) % 13) / 28.0)
            # Student/visitor affinity per meal slot
            slot_noise = rng.normal(1.0, 0.085)
            latent_demand = max(
                4.0,
                base_demand * day_mult * item_wave * slot_noise,
            )

            # Kitchen manager prepares around expected level (blending base*day_mult and trailing demand)
            # with imperfect judgment so ~15% of services sell out and ~85% retain realistic leftovers.
            anchor = 0.72 * (base_demand * day_mult * item_wave) + 0.28 * prev_demand[(slot, item_id)]
            prep_mult = rng.normal(spec.prep_buffer_mean + 0.03, 0.095)
            raw_prep = max(5.0, min(240.0, anchor * prep_mult))
            units_prepared = int(round(raw_prep))

            true_demand_int = int(max(0, round(latent_demand)))
            units_sold = min(units_prepared, true_demand_int)
            leftover_units = units_prepared - units_sold

            prev_demand[(slot, item_id)] = 0.7 * prev_demand[(slot, item_id)] + 0.3 * float(true_demand_int)

            rows.append(
                {
                    "service_date": dt_str,
                    "meal_slot": slot,
                    "item_id": item_id,
                    "units_prepared": units_prepared,
                    "units_sold": units_sold,
                    "leftover_units": leftover_units,
                    "price_band": price_band,
                    "event_flag": int(event_flag),
                    "day_type": day_type,
                }
            )

    df = pd.DataFrame(rows, columns=EXACT_REQUIRED_COLUMNS)
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / spec.filename
        df.to_csv(out_path, index=False)
    return df


def generate_all_five_datasets(out_dir: Path | None = None) -> dict[str, pd.DataFrame]:
    """Generate all 5 required canteen datasets (>= 2,000 rows each)."""
    target_dir = out_dir or (PROJECT_ROOT / "data" / "datasets")
    generated: dict[str, pd.DataFrame] = {}
    for spec in DATASET_SPECS:
        df = generate_single_dataset(spec, out_dir=target_dir)
        assert len(df) >= 2000, f"{spec.filename} has fewer than 2000 rows: {len(df)}"
        generated[spec.key] = df
    return generated


if __name__ == "__main__":
    results = generate_all_five_datasets()
    for k, d in results.items():
        sellouts = int((d["leftover_units"] == 0).sum())
        print(f"{k}: {len(d)} rows, {d['service_date'].nunique()} days, {sellouts} sellouts ({sellouts / len(d) * 100:.1f}%)")
