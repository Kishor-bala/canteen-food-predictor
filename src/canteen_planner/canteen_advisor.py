"""Guided canteen setup advisor and custom dataset builder for non-technical users."""

from __future__ import annotations

from dataclasses import dataclass
import pandas as pd


@dataclass(frozen=True)
class CanteenProfileAdvice:
    """Tailored operational and data-collection guidance for a canteen type."""

    canteen_type: str
    typical_slots: list[str]
    suggested_items: list[tuple[str, str, str, int, float]]  # (item_id, meal_slot, price_band, base_qty, shelf_life_h)
    logging_checklist: list[str]
    waste_tips: list[str]
    batch_strategy: str


CANTEEN_PROFILES: dict[str, CanteenProfileAdvice] = {
    "College / University Campus Canteen": CanteenProfileAdvice(
        canteen_type="College / University Campus Canteen",
        typical_slots=["Breakfast", "Lunch", "Snacks", "Dinner"],
        suggested_items=[
            ("ITEM_IDLI", "Breakfast", "low", 90, 4.0),
            ("ITEM_DOSA", "Breakfast", "medium", 80, 3.5),
            ("ITEM_MEALS", "Lunch", "medium", 130, 3.5),
            ("ITEM_BIRYANI", "Lunch", "high", 100, 3.5),
            ("ITEM_SAMOSA", "Snacks", "low", 120, 5.0),
            ("ITEM_COFFEE", "Snacks", "low", 135, 2.5),
        ],
        logging_checklist=[
            "Record 3 numbers per item after each meal slot: Prepared, Sold, and Leftover.",
            "Mark event_flag = 1 on cultural fests, hackathons, workshops, or sports days.",
            "Set day_type to exam_week during internal/semester exams (snack demand often rises while heavy lunch dips).",
            "Tick stockout_flag = 1 whenever a popular item finishes before the meal slot ends.",
        ],
        waste_tips=[
            "Cook high-cost perishables (Biryani, Meals) in staggered trays (2-3 batches) so late batches adjust to actual queue speed.",
            "Use made-to-order counters (Dosa) for the final 30 minutes of service instead of pre-cooking.",
        ],
        batch_strategy="Prep 75% of the recommended quantity before opening, and release the remaining 25% only if midday queue velocity stays above average.",
    ),
    "Hostel Mess / Residential Dining": CanteenProfileAdvice(
        canteen_type="Hostel Mess / Residential Dining",
        typical_slots=["Breakfast", "Lunch", "Snacks", "Dinner"],
        suggested_items=[
            ("ITEM_POHA_UPMA", "Breakfast", "low", 140, 3.5),
            ("ITEM_CHAPATI_DAL", "Lunch", "medium", 180, 4.0),
            ("ITEM_RICE_CURRY", "Lunch", "medium", 170, 3.5),
            ("ITEM_TEA_SNACK", "Snacks", "low", 150, 3.0),
            ("ITEM_DINNER_THALI", "Dinner", "medium", 175, 3.5),
        ],
        logging_checklist=[
            "Track headcount / plate count per slot alongside leftover tray weight converted to portion units.",
            "Tag weekend_home_exodus days as weekend or holiday when resident attendance drops.",
            "Keep closure_flag = 1 on mess maintenance or semester break days so averages are not dragged down.",
        ],
        waste_tips=[
            "Separate weekend attendance baseline from Mon-Fri class days; Friday evening and Saturday lunch typically drop 25-40%.",
            "Track special-dinner nights separately with event_flag = 1.",
        ],
        batch_strategy="Use weekly day-of-week baselines plus previous-day attendance to avoid cooking weekday volumes on Saturday/Sunday.",
    ),
    "Corporate / IT Park Cafeteria": CanteenProfileAdvice(
        canteen_type="Corporate / IT Park Cafeteria",
        typical_slots=["Breakfast", "Lunch", "Snacks"],
        suggested_items=[
            ("ITEM_BREAKFAST_COMBO", "Breakfast", "medium", 70, 3.5),
            ("ITEM_EXEC_THALI", "Lunch", "high", 120, 3.0),
            ("ITEM_SALAD_BOWL", "Lunch", "high", 65, 4.0),
            ("ITEM_FILTER_COFFEE", "Snacks", "low", 140, 2.5),
        ],
        logging_checklist=[
            "Hybrid-work patterns matter most: Tue-Thu office occupancy is usually much higher than Mon/Fri.",
            "Mark town-hall or client-visit days with event_flag = 1.",
            "Record stock-outs when high-margin items (Salads, Special Bowls) sell out before 1:30 PM.",
        ],
        waste_tips=[
            "Scale Monday and Friday prep down by 20-35% compared to Tuesday-Thursday peak hybrid days.",
            "Shorten holding time on premium bowls and switch to smaller batch increments of 5.",
        ],
        batch_strategy="Anchor forecasts on same-weekday history (7-day lag) rather than yesterday's volume so Tuesday does not under-predict after a quiet Monday.",
    ),
    "Hospital / School Canteen": CanteenProfileAdvice(
        canteen_type="Hospital / School Canteen",
        typical_slots=["Breakfast", "Lunch", "Snacks", "Dinner"],
        suggested_items=[
            ("ITEM_IDLI_STEAM", "Breakfast", "low", 100, 3.5),
            ("ITEM_KHICHDI_MEAL", "Lunch", "medium", 110, 3.0),
            ("ITEM_SANDWICH", "Snacks", "medium", 85, 4.0),
            ("ITEM_SOUP_DINNER", "Dinner", "medium", 80, 3.0),
        ],
        logging_checklist=[
            "Keep strict shelf-life hours in the planner (never exceed 3-4 hours holding window for warm items).",
            "Log any discarded expired batches under other_disposal_units so FR-01 reconciliation still balances.",
            "Mark school exam/PTM or OPD peak days with event_flag = 1.",
        ],
        waste_tips=[
            "Prioritise food-safety caps (`max_safe_preparation` and `shelf_life_hours`) ahead of cost reduction.",
            "Use smaller serving increments (`batch_size = 5`) for short-shelf-life items.",
        ],
        batch_strategy="Strict time-boxed sub-batches every 90-120 minutes; never hold warm items past manager-configured shelf_life_hours.",
    ),
}


def build_starter_template_df(
    canteen_type: str,
    daily_footfall: int,
    selected_slots: list[str],
    days: int = 14,
    start_date: str = "2026-10-01",
) -> pd.DataFrame:
    """Create a tailored starter dataset template scaled to the user's canteen & footfall."""
    profile = CANTEEN_PROFILES[canteen_type]
    scale = max(0.2, daily_footfall / 450.0)
    dates = pd.date_range(start=start_date, periods=days, freq="D")

    items = [it for it in profile.suggested_items if it[1] in selected_slots]
    if not items:
        items = profile.suggested_items

    rows = []
    for i, dt in enumerate(dates):
        dow = dt.day_of_week
        day_type = "weekend" if dow >= 5 else "regular_weekday"
        wk_mult = 0.60 if dow >= 5 else 1.0
        for item_id, slot, price_band, base_qty, _ in items:
            prep = max(5, int(round((base_qty * scale * wk_mult) / 5.0) * 5))
            # Provide first 7 days filled as editable realistic examples and leave remaining blank/template if desired,
            # or fill 14 days cleanly so user can immediately test predictions & edit values.
            sold = max(0, min(prep, int(round(prep * (0.86 if i % 5 != 0 else 1.0)))))
            leftover = prep - sold
            stockout = 1 if sold == prep and prep > 0 else 0
            rows.append(
                {
                    "service_date": dt.strftime("%Y-%m-%d"),
                    "meal_slot": slot,
                    "item_id": item_id,
                    "units_prepared": prep,
                    "units_sold": sold,
                    "leftover_units": leftover,
                    "price_band": price_band,
                    "event_flag": 0,
                    "day_type": day_type,
                    "stockout_flag": stockout,
                    "other_disposal_units": 0,
                    "closure_flag": 0,
                    "data_source_type": "user_custom_template",
                    "manager_note": "Editable starter template row — replace with your canteen's actual counts",
                }
            )
    return pd.DataFrame(rows)
