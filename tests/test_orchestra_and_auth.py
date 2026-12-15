"""Tests for the multi-model Orchestra (Bagging + Boosting + GLM + Classifiers) and User Store."""

import pandas as pd
from canteen_planner.config import PROJECT_ROOT, load_cost_assumptions
from canteen_planner.data_validation import validate_canteen_dataframe
from canteen_planner.datasets_generator import DATASET_SPECS, EXACT_REQUIRED_COLUMNS
from canteen_planner.orchestra import build_orchestra_slot_plan, train_model_orchestra
from canteen_planner.user_store import (
    authenticate_user,
    get_user_by_token,
    init_db,
    list_user_datasets,
    load_user_dataset_df,
    register_user,
    save_user_dataset,
)


def test_five_generated_datasets_exist_with_min_2000_rows_and_exact_columns():
    assert len(DATASET_SPECS) >= 5
    for spec in DATASET_SPECS:
        p = PROJECT_ROOT / "data" / "datasets" / spec.filename
        assert p.exists(), f"Missing generated dataset: {p}"
        df = pd.read_csv(p)
        assert list(df.columns) == EXACT_REQUIRED_COLUMNS
        assert len(df) >= 2000
        report = validate_canteen_dataframe(df)
        assert report.is_valid, f"{spec.filename} validation failed: {report.blocking_errors}"
        assert (df["units_prepared"] == df["units_sold"] + df["leftover_units"]).all()


def test_orchestra_trains_all_families_and_combines_predictions():
    df = pd.read_csv(PROJECT_ROOT / "data" / "datasets" / "campus_canteen_main.csv")
    item_costs, default_cost, _ = load_cost_assumptions()
    orch = train_model_orchestra(df, item_costs, default_cost)

    assert not orch.used_lightweight_fallback
    assert set(orch.regressors.keys()) == {
        "RandomForest_Bagging",
        "DecisionTree_Bagging",
        "HistGradient_Boosting",
        "Gradient_Boosting",
        "Ridge_Linear",
        "Poisson_GLM",
    }
    assert abs(sum(orch.weights.values()) - 1.0) < 1e-4
    assert len(orch.classifiers) == 2

    last_date = str(df["service_date"].max())
    plan = build_orchestra_slot_plan(orch, last_date, "Lunch", item_costs, default_cost)
    assert len(plan) > 0
    first = plan[0]
    assert "orchestra_prediction" in first
    assert len(first["individual_predictions"]) == 6
    assert 0.0 <= first["stockout_risk_prob"] <= 1.0
    assert first["recommended_qty"] >= 0


def test_user_auth_and_saved_datasets_lifecycle(tmp_path):
    db_file = tmp_path / "test_users.db"
    init_db(db_file)

    # Demo user should be seeded automatically
    demo_user, demo_token = authenticate_user("demo@canteen.local", "demo1234", db_path=db_file)
    assert demo_user["email"] == "demo@canteen.local"
    assert get_user_by_token(demo_token, db_path=db_file)["id"] == demo_user["id"]

    # Register new user & save custom dataset
    new_user, new_token = register_user(
        "manager@jit.edu",
        "secure99",
        "Kishor Bala G",
        "JIT Main Canteen",
        db_path=db_file,
    )
    sample_df = pd.DataFrame(
        [
            {
                "service_date": "2026-10-01",
                "meal_slot": "Lunch",
                "item_id": "ITEM_DOSA",
                "units_prepared": 100,
                "units_sold": 92,
                "leftover_units": 8,
                "price_band": "medium",
                "event_flag": 0,
                "day_type": "regular_weekday",
            }
        ]
    )
    ds_id = save_user_dataset(new_user["id"], "JIT October Log", sample_df, db_path=db_file)
    listed = list_user_datasets(new_user["id"], db_path=db_file)
    assert len(listed) == 1
    assert listed[0]["dataset_name"] == "JIT October Log"

    name, loaded_df = load_user_dataset_df(new_user["id"], ds_id, db_path=db_file)
    assert name == "JIT October Log"
    assert len(loaded_df) == 1


def test_event_calendar_perishability_and_acceptance_checks_api():
    import sys
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))
    from fastapi.testclient import TestClient
    from app.api import app

    c = TestClient(app)
    tok = c.post("/api/auth/demo").json()["token"]
    headers = {"Authorization": f"Bearer {tok}"}

    # Schedule a planned event on 2026-08-02
    ev_resp = c.post(
        "/api/events",
        json={
            "service_date": "2026-08-02",
            "event_name": "JIT Tech Symposium",
            "event_flag": 1,
            "day_type": "normal_day",
            "notes": "250 extra visitors",
        },
        headers=headers,
    )
    assert ev_resp.status_code == 200
    ev_id = ev_resp.json()["event"]["id"]

    # Run prediction under Hotel Buffet with tightened perishability (1.5h)
    r1 = c.post(
        "/api/predict/orchestra",
        json={
            "source_type": "builtin_campus_canteen",
            "service_date": "2026-08-02",
            "meal_slot": "Lunch",
            "cooking_venue_type": "Hotel / Restaurant Buffet",
            "shelf_life_hours_override": 1.5,
            "shortage_penalty_override": 85.0,
        },
        headers=headers,
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["active_calendar_event"]["event_name"] == "JIT Tech Symposium"
    assert d1["acceptance_checks"]["at01_sellout_detection"]["passed"] is True
    assert d1["acceptance_checks"]["at02_event_cancellation"]["passed"] is True
    assert d1["acceptance_checks"]["at03_shortage_penalty_shift"]["passed"] is True
    assert len(d1["orchestra"]["per_item_errors"]) > 0
    assert any("SHELF-LIFE WARNING" in w for w in d1["plan"][0]["safety_warnings"])

    # Clean up test calendar event
    del_resp = c.delete(f"/api/events/{ev_id}", headers=headers)
    assert del_resp.status_code == 200
