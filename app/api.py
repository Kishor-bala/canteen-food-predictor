"""FastAPI backend serving ML-05 Model Orchestra, Firebase Auth + Cloud Firestore, and React UI."""

from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path
import sys
from typing import Any

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import pandas as pd
from pydantic import BaseModel

from canteen_planner.canteen_advisor import CANTEEN_PROFILES, build_starter_template_df
from canteen_planner.censoring import flag_censoring, summarize_censoring
from canteen_planner.config import PROJECT_ROOT, CostAssumption, load_cost_assumptions, load_settings
from canteen_planner.data_validation import validate_canteen_dataframe
from canteen_planner.datasets_generator import DATASET_SPECS, generate_all_five_datasets
from canteen_planner.firebase_store import (
    delete_firestore_event,
    is_firebase_configured,
    list_firestore_datasets,
    list_firestore_events,
    load_firestore_dataset_df,
    save_firestore_dataset,
    save_firestore_override,
    save_firestore_prediction,
    upsert_firebase_user,
    upsert_firestore_event,
    verify_firebase_token,
)
from canteen_planner.live_predict import adapt_uploaded_csv
from canteen_planner.orchestra import (
    VENUE_OPERATIONAL_PROFILES,
    OrchestraResult,
    build_orchestra_slot_plan,
    compute_acceptance_evidence,
    train_model_orchestra,
)
from canteen_planner.overrides import append_override_audit_log, validate_and_score_override
from canteen_planner.reconciliation import check_inventory_reconciliation
from canteen_planner.user_store import (
    authenticate_user,
    delete_user_event,
    get_user_by_token,
    init_db,
    list_user_datasets,
    list_user_events,
    load_user_dataset_df,
    register_user,
    save_prediction_run,
    save_user_dataset,
    upsert_user_event,
)

app = FastAPI(
    title="Smart Canteen Food Waste Planner API",
    version="2.1.0",
    docs_url=None if os.environ.get("VERCEL") else "/docs",
    redoc_url=None,
)

_allowed_origins_env = os.environ.get("ALLOWED_ORIGINS", "").strip()
_allowed_origins = (
    [o.strip() for o in _allowed_origins_env.split(",") if o.strip()]
    if _allowed_origins_env
    else ["http://localhost:8000", "http://localhost:5173"]
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin-allow-popups"
    if os.environ.get("VERCEL"):
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    return response

init_db()
_ORCHESTRA_CACHE: dict[str, OrchestraResult] = {}


class AuthRegisterReq(BaseModel):
    email: str
    password: str
    full_name: str
    canteen_name: str
    canteen_type: str = "College / University Campus Canteen"


class AuthLoginReq(BaseModel):
    email: str
    password: str


class FirebaseSessionReq(BaseModel):
    canteen_name: str | None = None
    canteen_type: str | None = None


class TemplateReq(BaseModel):
    canteen_type: str
    daily_footfall: int = 450
    selected_slots: list[str] = ["Breakfast", "Lunch", "Snacks", "Dinner"]
    days: int = 14


class SaveDatasetReq(BaseModel):
    dataset_name: str
    csv_text: str
    data_source_type: str = "user_saved"


class ColumnMapping(BaseModel):
    date_col: str
    item_col: str
    sold_col: str
    slot_col: str | None = None
    prepared_col: str | None = None
    leftover_col: str | None = None
    event_col: str | None = None
    day_type_col: str | None = None
    price_col: str | None = None
    stockout_col: str | None = None


class PredictReq(BaseModel):
    source_type: str
    saved_dataset_id: str | int | None = None
    csv_text: str | None = None
    column_mapping: ColumnMapping | None = None
    service_date: str | None = None
    meal_slot: str | None = None
    shortage_penalty_override: float | None = None
    event_flag_override: int | None = None
    cooking_venue_type: str | None = None
    shelf_life_hours_override: float | None = None
    batch_size_override: int | None = None
    day_type_override: str | None = None
    save_to_account_name: str | None = None


class CalendarEventReq(BaseModel):
    service_date: str
    event_name: str
    event_flag: int = 1
    day_type: str = "normal_day"
    notes: str = ""
    event_id: str | int | None = None


class OverrideReq(BaseModel):
    source_cache_key: str
    service_date: str
    meal_slot: str
    item_id: str
    recommended_qty: int
    overridden_qty: int
    point_forecast: float
    reason: str = ""
    shortage_penalty: float | None = None


def _resolve_user(authorization: str | None) -> tuple[dict[str, Any] | None, str]:
    """Resolve Bearer token via Firebase ID Token first, then local SQLite fallback.

    Returns (user_dict, backend_mode) where backend_mode is 'firebase' or 'local'.
    """
    if not authorization:
        return None, "none"
    token = authorization.replace("Bearer ", "").strip()
    if not token:
        return None, "none"

    if is_firebase_configured():
        fb_auth = verify_firebase_token(token)
        if fb_auth:
            user = upsert_firebase_user(fb_auth)
            return user, "firebase"

    local_user = get_user_by_token(token)
    if local_user:
        return local_user, "local"
    return None, "none"


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "Smart Canteen Food Waste Planner",
        "database_backend": "Cloud Firestore (first-app-b4f98)" if is_firebase_configured() else "Local SQLite",
    }


@app.post("/api/auth/firebase-session")
def api_firebase_session(
    req: FirebaseSessionReq, authorization: str | None = Header(default=None)
) -> dict[str, Any]:
    """Verify Firebase ID token (Google / Email-Password) and sync user profile in Firestore."""
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Firebase ID token.")
    token = authorization.replace("Bearer ", "").strip()
    fb_auth = verify_firebase_token(token)
    if not fb_auth:
        raise HTTPException(status_code=401, detail="Invalid or expired Firebase ID token.")
    user = upsert_firebase_user(fb_auth, canteen_name=req.canteen_name, canteen_type=req.canteen_type)
    return {"user": user, "backend": "firebase"}


@app.post("/api/auth/register")
def api_register(req: AuthRegisterReq) -> dict[str, Any]:
    try:
        user, token = register_user(
            req.email, req.password, req.full_name, req.canteen_name, req.canteen_type
        )
        return {"user": user, "token": token, "backend": "local"}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/auth/login")
def api_login(req: AuthLoginReq) -> dict[str, Any]:
    try:
        user, token = authenticate_user(req.email, req.password)
        return {"user": user, "token": token, "backend": "local"}
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.post("/api/auth/demo")
def api_demo_login() -> dict[str, Any]:
    enable_demo = os.environ.get("ENABLE_DEMO_AUTH", "0" if os.environ.get("VERCEL") else "1")
    if enable_demo != "1":
        raise HTTPException(status_code=403, detail="Demo login is disabled in production.")
    user, token = authenticate_user("demo@canteen.local", "demo1234")
    return {"user": user, "token": token, "backend": "local"}


@app.get("/api/auth/me")
def api_me(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    user, backend = _resolve_user(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {"user": user, "backend": backend}


@app.get("/api/datasets/saved")
def api_list_saved(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    user, backend = _resolve_user(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in to view saved datasets.")
    if backend == "firebase":
        return {"datasets": list_firestore_datasets(user["uid"]), "backend": "firebase"}
    return {"datasets": list_user_datasets(user["id"]), "backend": "local"}


@app.post("/api/datasets/save")
def api_save_dataset(
    req: SaveDatasetReq, authorization: str | None = Header(default=None)
) -> dict[str, Any]:
    user, backend = _resolve_user(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in to save datasets to your account.")
    if len(req.csv_text.encode("utf-8")) > 2_000_000:
        raise HTTPException(status_code=413, detail="CSV upload exceeds 2 MB size limit.")
    df = pd.read_csv(io.StringIO(req.csv_text))
    if backend == "firebase":
        ds_id = save_firestore_dataset(user["uid"], req.dataset_name, df, data_source_type=req.data_source_type)
    else:
        ds_id = save_user_dataset(user["id"], req.dataset_name, df, data_source_type=req.data_source_type)
    return {"id": ds_id, "dataset_name": req.dataset_name, "row_count": len(df), "backend": backend}


@app.get("/api/canteen/profiles")
def api_canteen_profiles() -> dict[str, Any]:
    out = {}
    for k, prof in CANTEEN_PROFILES.items():
        out[k] = {
            "canteen_type": prof.canteen_type,
            "typical_slots": prof.typical_slots,
            "logging_checklist": prof.logging_checklist,
            "waste_tips": prof.waste_tips,
            "batch_strategy": prof.batch_strategy,
            "suggested_items": [
                {"item_id": i, "meal_slot": s, "price_band": pb, "base_qty": bq, "shelf_life_h": sh}
                for i, s, pb, bq, sh in prof.suggested_items
            ],
        }
    return {"profiles": out}


@app.post("/api/canteen/template")
def api_generate_template(req: TemplateReq) -> dict[str, Any]:
    if req.canteen_type not in CANTEEN_PROFILES:
        raise HTTPException(status_code=400, detail="Unknown canteen type.")
    df = build_starter_template_df(
        req.canteen_type, req.daily_footfall, req.selected_slots, days=req.days
    )
    return {"csv_text": df.to_csv(index=False), "row_count": len(df), "preview": df.head(12).to_dict(orient="records")}


BUILTIN_DATASETS = {spec.key: spec for spec in DATASET_SPECS}


@app.get("/api/venues")
def api_get_venues() -> dict[str, Any]:
    return {"venues": VENUE_OPERATIONAL_PROFILES}


@app.get("/api/events")
def api_list_events(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    user, backend = _resolve_user(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in to view your event calendar.")
    events = (
        list_firestore_events(user["uid"])
        if backend == "firebase"
        else list_user_events(user["id"])
    )
    return {"events": events}


@app.post("/api/events")
def api_save_event(req: CalendarEventReq, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    user, backend = _resolve_user(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in to save calendar events.")
    if backend == "firebase":
        ev = upsert_firestore_event(
            user["uid"],
            req.service_date,
            req.event_name,
            event_flag=req.event_flag,
            day_type=req.day_type,
            notes=req.notes,
            event_id=str(req.event_id) if req.event_id is not None else None,
        )
    else:
        ev = upsert_user_event(
            user["id"],
            req.service_date,
            req.event_name,
            event_flag=req.event_flag,
            day_type=req.day_type,
            notes=req.notes,
            event_id=int(req.event_id) if req.event_id is not None else None,
        )
    return {"event": ev}


@app.delete("/api/events/{event_id}")
def api_delete_event(event_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    user, backend = _resolve_user(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in to remove calendar events.")
    if backend == "firebase":
        delete_firestore_event(user["uid"], event_id)
    else:
        delete_user_event(user["id"], int(event_id))
    return {"deleted": True}


@app.get("/api/datasets/builtin")
def api_list_builtin_datasets() -> dict[str, Any]:
    datasets = []
    for spec in DATASET_SPECS:
        p = PROJECT_ROOT / "data" / "datasets" / spec.filename
        if p.exists():
            datasets.append(
                {
                    "key": spec.key,
                    "display_name": spec.display_name,
                    "description": spec.description,
                    "filename": spec.filename,
                }
            )
    return {"datasets": datasets}


@app.post("/api/predict/orchestra")
def api_predict_orchestra(
    req: PredictReq, authorization: str | None = Header(default=None)
) -> dict[str, Any]:
    user, backend = _resolve_user(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in first to use the predictor.")
    dataset_label = ""

    if req.source_type in BUILTIN_DATASETS:
        spec = BUILTIN_DATASETS[req.source_type]
        ds_path = PROJECT_ROOT / "data" / "datasets" / spec.filename
        if not ds_path.exists():
            generate_all_five_datasets()
        df = pd.read_csv(ds_path)
        dataset_label = spec.display_name
    elif req.source_type == "saved":
        if not user:
            raise HTTPException(status_code=401, detail="Sign in required to load saved account datasets.")
        if req.saved_dataset_id is None:
            raise HTTPException(status_code=400, detail="saved_dataset_id is required.")
        try:
            if backend == "firebase":
                ds_name, df = load_firestore_dataset_df(user["uid"], str(req.saved_dataset_id))
                dataset_label = f"Firestore Dataset: {ds_name}"
            else:
                ds_name, df = load_user_dataset_df(user["id"], int(req.saved_dataset_id))
                dataset_label = f"Saved Account Dataset: {ds_name}"
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    elif req.source_type == "csv_text":
        if not req.csv_text:
            raise HTTPException(status_code=400, detail="csv_text is required.")
        raw_up = pd.read_csv(io.StringIO(req.csv_text))
        if req.column_mapping is not None:
            m = req.column_mapping
            df = adapt_uploaded_csv(
                raw_up,
                date_col=m.date_col,
                item_col=m.item_col,
                sold_col=m.sold_col,
                slot_col=m.slot_col,
                prepared_col=m.prepared_col,
                leftover_col=m.leftover_col,
                event_col=m.event_col,
                day_type_col=m.day_type_col,
                price_col=m.price_col,
                stockout_col=m.stockout_col,
            )
        else:
            df = raw_up
        dataset_label = "Uploaded / Custom Canteen CSV"
        if user and req.save_to_account_name:
            if backend == "firebase":
                save_firestore_dataset(user["uid"], req.save_to_account_name, df, data_source_type="user_uploaded_csv")
            else:
                save_user_dataset(user["id"], req.save_to_account_name, df, data_source_type="user_uploaded_csv")
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported source_type: {req.source_type}")

    val = validate_canteen_dataframe(df)
    if not val.is_valid:
        raise HTTPException(status_code=400, detail={"errors": val.blocking_errors})

    rec_df, rec_sum = check_inventory_reconciliation(df)
    cen_df = flag_censoring(rec_df)

    content_sig = hashlib.sha256(df.to_csv(index=False).encode("utf-8")).hexdigest()[:16]
    cache_key = f"{req.source_type}:{content_sig}"

    item_costs, default_cost, cost_meta = load_cost_assumptions()
    settings = load_settings()

    if cache_key not in _ORCHESTRA_CACHE:
        _ORCHESTRA_CACHE[cache_key] = train_model_orchestra(
            df, item_costs, default_cost, seed=int(settings["project"]["random_seed"])
        )
    orch = _ORCHESTRA_CACHE[cache_key]

    dates = sorted(orch.feat_df["service_date"].unique().tolist())
    slots = sorted(orch.feat_df["meal_slot"].unique().tolist())
    sel_date = req.service_date if req.service_date in dates else (req.service_date or dates[-1])
    sel_slot = req.meal_slot if req.meal_slot in slots else ("Lunch" if "Lunch" in slots else slots[0])

    # Apply saved Event Calendar status automatically unless explicitly overridden
    user_events = (
        list_firestore_events(user["uid"])
        if backend == "firebase"
        else list_user_events(user["id"])
    )
    active_cal_event = next((ev for ev in user_events if ev["service_date"] == sel_date), None)
    effective_event_flag = (
        req.event_flag_override
        if req.event_flag_override is not None
        else (int(active_cal_event["event_flag"]) if active_cal_event else None)
    )
    effective_day_type = (
        req.day_type_override
        if req.day_type_override
        else (active_cal_event.get("day_type") if active_cal_event else None)
    )

    plan = build_orchestra_slot_plan(
        orch,
        sel_date,
        sel_slot,
        item_costs,
        default_cost,
        shortage_penalty_override=req.shortage_penalty_override,
        event_flag_override=effective_event_flag,
        cooking_venue_type=req.cooking_venue_type,
        shelf_life_hours_override=req.shelf_life_hours_override,
        batch_size_override=req.batch_size_override,
        day_type_override=effective_day_type,
    )
    acceptance_checks = compute_acceptance_evidence(
        orch,
        sel_date,
        sel_slot,
        item_costs,
        default_cost,
        cooking_venue_type=req.cooking_venue_type,
        shelf_life_hours_override=req.shelf_life_hours_override,
    )
    venue_info = VENUE_OPERATIONAL_PROFILES.get(req.cooking_venue_type or "", {})

    if user:
        summary_obj = {
            "items_planned": len(plan),
            "total_recommended_units": sum(p["recommended_qty"] for p in plan),
        }
        if backend == "firebase":
            save_firestore_prediction(user["uid"], dataset_label, sel_date, sel_slot, summary_obj)
        else:
            save_prediction_run(user["id"], dataset_label, sel_date, sel_slot, summary_obj)

    daily_trend = (
        cen_df.groupby(["service_date", "item_id"], as_index=False)
        .agg(units_sold=("units_sold", "mean"), is_censored=("is_censored", "max"))
        .sort_values("service_date")
    ).round(2)
    all_items = (
        cen_df.groupby("item_id")["units_sold"]
        .mean()
        .sort_values(ascending=False)
        .index.tolist()
    )
    top_items = all_items[:4]

    has_prep = bool(cen_df["units_prepared"].notna().any())
    if has_prep:
        prep_vs_sold = (
            cen_df.groupby("item_id", as_index=False)[["units_prepared", "units_sold", "leftover_units"]]
            .mean()
            .round(1)
            .to_dict(orient="records")
        )
    else:
        prep_vs_sold = (
            cen_df.groupby("meal_slot", as_index=False)
            .agg(units_sold=("units_sold", "mean"), stockout_pct=("is_censored", lambda s: round(s.mean() * 100, 1)))
            .round(1)
            .to_dict(orient="records")
        )

    day_type_summary = (
        cen_df.groupby(["day_type", "event_flag"], as_index=False)["units_sold"]
        .mean()
        .round(1)
        .to_dict(orient="records")
    )

    return {
        "cache_key": cache_key,
        "dataset_label": dataset_label,
        "database_backend": "Cloud Firestore" if backend == "firebase" else "Local",
        "currency": cost_meta["currency"],
        "dates": dates,
        "slots": slots,
        "selected_date": sel_date,
        "selected_slot": sel_slot,
        "cooking_venue_type": req.cooking_venue_type or "College / University Campus Canteen",
        "venue_guidance": venue_info.get("guidance", ""),
        "active_calendar_event": active_cal_event,
        "acceptance_checks": acceptance_checks,
        "summary": {
            "total_rows": int(len(cen_df)),
            "unique_items": int(cen_df["item_id"].nunique()),
            "date_start": dates[0],
            "date_end": dates[-1],
            "censored_count": int(cen_df["is_censored"].sum()),
            "censored_pct": round(float(cen_df["is_censored"].mean() * 100), 1),
            "reconciliation_pass": rec_sum.passed_rows,
            "reconciliation_fail": rec_sum.failed_rows,
            "reconciliation_na": rec_sum.not_applicable_rows,
        },
        "orchestra": {
            "model_metrics": orch.model_metrics,
            "weights": orch.weights,
            "classifier_accuracy": orch.classifier_accuracy,
            "split_summary": orch.split_summary,
            "used_lightweight_fallback": orch.used_lightweight_fallback,
            "fallback_note": orch.fallback_note,
            "three_policy_summary": orch.three_policy_summary,
            "per_item_errors": orch.per_item_errors or [],
        },
        "plan": plan,
        "charts": {
            "top_items": top_items,
            "all_items": all_items,
            "daily_trend": daily_trend.to_dict(orient="records"),
            "has_prep_logs": has_prep,
            "prep_vs_sold": prep_vs_sold,
            "day_type_summary": day_type_summary,
            "censoring_by_item": summarize_censoring(cen_df).round(3).to_dict(orient="records"),
        },
    }


@app.post("/api/override")
def api_save_override(
    req: OverrideReq, authorization: str | None = Header(default=None)
) -> dict[str, Any]:
    user, backend = _resolve_user(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in first to save kitchen changes.")
    orch = _ORCHESTRA_CACHE.get(req.source_cache_key)
    if orch is None:
        raise HTTPException(status_code=400, detail="Session expired; please re-run prediction first.")
    item_costs, default_cost, _ = load_cost_assumptions()
    base_cfg = item_costs.get(req.item_id, default_cost)
    cfg = CostAssumption(
        item_id=req.item_id,
        unit_cost=base_cfg.unit_cost,
        disposal_cost_per_unit=base_cfg.disposal_cost_per_unit,
        selling_price=base_cfg.selling_price,
        shortage_penalty_per_unit=req.shortage_penalty if req.shortage_penalty is not None else base_cfg.shortage_penalty_per_unit,
        shelf_life_hours=base_cfg.shelf_life_hours,
        service_duration_hours=base_cfg.service_duration_hours,
        max_safe_preparation=base_cfg.max_safe_preparation,
        min_prep=base_cfg.min_prep,
        batch_size=base_cfg.batch_size,
    )
    try:
        rec, tradeoff = validate_and_score_override(
            overridden_qty=req.overridden_qty,
            recommended_qty=req.recommended_qty,
            point_forecast=req.point_forecast,
            calibrator=orch.calibrator,
            cost_cfg=cfg,
            service_date=req.service_date,
            meal_slot=req.meal_slot,
            item_id=req.item_id,
            model_version="2.1.0-orchestra",
            reason=req.reason,
        )
        append_override_audit_log(rec, tradeoff)
        if user and backend == "firebase":
            save_firestore_override(
                user["uid"],
                {
                    "service_date": req.service_date,
                    "meal_slot": req.meal_slot,
                    "item_id": req.item_id,
                    "recommended_qty": req.recommended_qty,
                    "overridden_qty": req.overridden_qty,
                    "expected_cost_delta": tradeoff["expected_cost_delta"],
                    "reason": req.reason,
                },
            )
        return {"status": "saved", "tradeoff": tradeoff}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/deliverables/{filename}")
def api_download_deliverable(filename: str):
    allowed = {
        "Smart_Canteen_Food_Waste_Planner_Report.pdf",
        "Smart_Canteen_Food_Waste_Planner_Presentation.pptx",
        "final_results.csv",
    }
    if filename not in allowed:
        raise HTTPException(status_code=404, detail="Deliverable not found")
    path = PROJECT_ROOT / "deliverables" / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not generated yet")
    return FileResponse(path, filename=filename)


_STATIC_CANDIDATES = [
    Path(__file__).resolve().parent / "static_web",
    PROJECT_ROOT / "app" / "static_web",
    PROJECT_ROOT / "frontend" / "dist",
]
FRONTEND_DIST = next((p for p in _STATIC_CANDIDATES if p.exists()), _STATIC_CANDIDATES[0])
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
