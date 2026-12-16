"""Firebase Admin (Auth verification + Cloud Firestore persistence) for ML-05."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import io
import json
import logging
import os
from pathlib import Path
from typing import Any
import pandas as pd

from canteen_planner.config import PROJECT_ROOT

logger = logging.getLogger(__name__)

_FIREBASE_APP = None
_FIRESTORE_CLIENT = None

COL_USERS = "canteen_users"
COL_DATASETS = "canteen_datasets"
COL_PREDICTIONS = "canteen_predictions"
COL_OVERRIDES = "canteen_overrides"
COL_EVENTS = "canteen_events"


def _normalize_sa_dict(data: dict[str, Any]) -> dict[str, Any]:
    """Normalize private_key newlines when loaded from single-line env vars."""
    pk = data.get("private_key")
    if isinstance(pk, str) and "\\n" in pk:
        data = {**data, "private_key": pk.replace("\\n", "\n")}
    return data


def _parse_json_sa(raw: str) -> dict[str, Any]:
    cleaned = raw.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ("'", '"'):
        cleaned = cleaned[1:-1].strip()
    return _normalize_sa_dict(json.loads(cleaned, strict=False))


def _resolve_credentials_source() -> tuple[str, Any] | None:
    raw_json = os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    if raw_json:
        return ("dict", _parse_json_sa(raw_json))
    b64_json = os.environ.get("FIREBASE_SERVICE_ACCOUNT_BASE64", "").strip()
    if b64_json:
        decoded = base64.b64decode(b64_json).decode("utf-8")
        return ("dict", _parse_json_sa(decoded))
    project_id = os.environ.get("FIREBASE_PROJECT_ID", "").strip()
    client_email = os.environ.get("FIREBASE_CLIENT_EMAIL", "").strip()
    private_key = os.environ.get("FIREBASE_PRIVATE_KEY", "").strip()
    if project_id and client_email and private_key:
        return (
            "dict",
            _normalize_sa_dict(
                {
                    "type": "service_account",
                    "project_id": project_id,
                    "client_email": client_email,
                    "private_key": private_key,
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            ),
        )
    env_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    if env_path and Path(env_path).exists():
        return ("path", Path(env_path))
    if not os.environ.get("VERCEL"):
        local_secret = PROJECT_ROOT / ".secrets" / "firebase-service-account.json"
        if local_secret.exists():
            return ("path", local_secret)
    return None


def get_firebase_project_id() -> str:
    """Return configured Firebase project ID without hardcoding secrets."""
    if _FIREBASE_APP is not None and getattr(_FIREBASE_APP, "project_id", None):
        return str(_FIREBASE_APP.project_id)
    try:
        src = _resolve_credentials_source()
        if src and src[0] == "dict":
            return str(src[1].get("project_id", "configured"))
    except Exception:
        pass
    return os.environ.get("FIREBASE_PROJECT_ID", "configured")


def is_firebase_configured() -> bool:
    """Return True if Firebase service account credentials are available."""
    try:
        return _resolve_credentials_source() is not None
    except Exception:
        return False


def get_firestore_client():
    """Lazily initialize Firebase Admin SDK and return Firestore client."""
    global _FIREBASE_APP, _FIRESTORE_CLIENT
    if _FIRESTORE_CLIENT is not None:
        return _FIRESTORE_CLIENT

    cred_source = _resolve_credentials_source()
    if cred_source is None:
        raise RuntimeError(
            "Firebase credentials not found. Set FIREBASE_SERVICE_ACCOUNT_JSON, "
            "GOOGLE_APPLICATION_CREDENTIALS, or place .secrets/firebase-service-account.json."
        )

    import firebase_admin
    from firebase_admin import credentials, firestore

    if not firebase_admin._apps:
        kind, val = cred_source
        cred = credentials.Certificate(val if kind == "dict" else str(val))
        _FIREBASE_APP = firebase_admin.initialize_app(cred)
    else:
        _FIREBASE_APP = firebase_admin.get_app()

    _FIRESTORE_CLIENT = firestore.client()
    logger.info("Connected to Cloud Firestore (project=%s)", _FIREBASE_APP.project_id)
    return _FIRESTORE_CLIENT


def verify_firebase_token(id_token: str) -> dict[str, Any] | None:
    """Verify a Firebase Auth ID token (Google Sign-In / Email-Password) via Admin SDK."""
    if not id_token or not is_firebase_configured():
        return None
    try:
        get_firestore_client()
        from firebase_admin import auth

        decoded = auth.verify_id_token(id_token, clock_skew_seconds=30)
        return {
            "uid": decoded["uid"],
            "email": decoded.get("email", ""),
            "full_name": decoded.get("name") or decoded.get("email", "Canteen Manager").split("@")[0],
            "photo_url": decoded.get("picture", ""),
            "provider": decoded.get("firebase", {}).get("sign_in_provider", "firebase"),
        }
    except Exception as exc:
        logger.warning("Firebase ID token verification failed: %s", exc)
        return None


def upsert_firebase_user(
    auth_info: dict[str, Any],
    canteen_name: str | None = None,
    canteen_type: str | None = None,
) -> dict[str, Any]:
    """Create or update user profile in Cloud Firestore `canteen_users` collection."""
    db = get_firestore_client()
    uid = auth_info["uid"]
    doc_ref = db.collection(COL_USERS).document(uid)
    snap = doc_ref.get()
    now = datetime.now(timezone.utc).isoformat()

    if snap.exists:
        existing = snap.to_dict() or {}
        updates = {
            "email": auth_info.get("email") or existing.get("email", ""),
            "full_name": auth_info.get("full_name") or existing.get("full_name", "Canteen Manager"),
            "photo_url": auth_info.get("photo_url") or existing.get("photo_url", ""),
            "provider": auth_info.get("provider", existing.get("provider", "firebase")),
            "updated_at": now,
        }
        if canteen_name:
            updates["canteen_name"] = canteen_name
        if canteen_type:
            updates["canteen_type"] = canteen_type
        doc_ref.set(updates, merge=True)
        merged = {**existing, **updates, "id": uid, "uid": uid}
    else:
        merged = {
            "uid": uid,
            "email": auth_info.get("email", ""),
            "full_name": auth_info.get("full_name", "Canteen Manager"),
            "photo_url": auth_info.get("photo_url", ""),
            "canteen_name": canteen_name or "My Campus Canteen",
            "canteen_type": canteen_type or "College / University Campus Canteen",
            "provider": auth_info.get("provider", "firebase"),
            "created_at": now,
            "updated_at": now,
        }
        doc_ref.set(merged)
        merged["id"] = uid

        # Seed the starter campus canteen dataset on first login so the user has saved data ready
        syn_path = PROJECT_ROOT / "data" / "datasets" / "campus_canteen_main.csv"
        if syn_path.exists():
            try:
                syn_df = pd.read_csv(syn_path)
                save_firestore_dataset(
                    uid,
                    "Starter College Campus Canteen (2,520 records)",
                    syn_df,
                    data_source_type="builtin_campus_canteen",
                )
            except Exception as exc:
                logger.warning("Could not seed starter dataset for %s: %s", uid, exc)

    return merged


def save_firestore_dataset(
    uid: str,
    dataset_name: str,
    df: pd.DataFrame,
    data_source_type: str = "user_saved",
) -> str:
    """Save a DataFrame as CSV into Cloud Firestore `canteen_datasets`."""
    db = get_firestore_client()
    csv_text = df.to_csv(index=False)
    if len(csv_text.encode("utf-8")) > 900_000:
        raise ValueError("Dataset exceeds Firestore 900 KB document limit. Please upload a smaller CSV.")

    now = datetime.now(timezone.utc).isoformat()
    doc_ref = db.collection(COL_DATASETS).document()
    doc_ref.set(
        {
            "user_id": uid,
            "dataset_name": dataset_name.strip(),
            "data_source_type": data_source_type,
            "row_count": int(len(df)),
            "csv_content": csv_text,
            "created_at": now,
        }
    )
    return doc_ref.id


def list_firestore_datasets(uid: str) -> list[dict[str, Any]]:
    """List saved datasets owned by uid from Cloud Firestore."""
    from google.cloud.firestore_v1.base_query import FieldFilter

    db = get_firestore_client()
    docs = db.collection(COL_DATASETS).where(filter=FieldFilter("user_id", "==", uid)).stream()
    items = []
    for d in docs:
        data = d.to_dict() or {}
        items.append(
            {
                "id": d.id,
                "dataset_name": data.get("dataset_name", "Untitled Dataset"),
                "data_source_type": data.get("data_source_type", "user_saved"),
                "row_count": int(data.get("row_count", 0)),
                "created_at": data.get("created_at", ""),
            }
        )
    items.sort(key=lambda x: x["created_at"], reverse=True)
    return items


def load_firestore_dataset_df(uid: str, dataset_id: str) -> tuple[str, pd.DataFrame]:
    """Load a saved CSV dataset from Cloud Firestore after verifying ownership."""
    db = get_firestore_client()
    snap = db.collection(COL_DATASETS).document(str(dataset_id)).get()
    if not snap.exists:
        raise KeyError("Saved dataset not found in Firestore.")
    data = snap.to_dict() or {}
    if data.get("user_id") != uid:
        raise KeyError("Access denied for this dataset.")
    df = pd.read_csv(io.StringIO(data["csv_content"]))
    return str(data.get("dataset_name", "Saved Dataset")), df


def save_firestore_prediction(
    uid: str,
    dataset_name: str,
    service_date: str,
    meal_slot: str,
    summary: dict[str, Any],
) -> str:
    """Record a prediction run summary in Cloud Firestore `canteen_predictions`."""
    db = get_firestore_client()
    now = datetime.now(timezone.utc).isoformat()
    doc_ref = db.collection(COL_PREDICTIONS).document()
    doc_ref.set(
        {
            "user_id": uid,
            "dataset_name": dataset_name,
            "service_date": service_date,
            "meal_slot": meal_slot,
            "summary": summary,
            "created_at": now,
        }
    )
    return doc_ref.id


def save_firestore_override(uid: str, payload: dict[str, Any]) -> str:
    """Record a manager override entry in Cloud Firestore `canteen_overrides`."""
    db = get_firestore_client()
    now = datetime.now(timezone.utc).isoformat()
    doc_ref = db.collection(COL_OVERRIDES).document()
    doc_ref.set({"user_id": uid, **payload, "created_at": now})
    return doc_ref.id


def list_firestore_events(uid: str) -> list[dict[str, Any]]:
    """List scheduled or cancelled calendar events for uid from Cloud Firestore."""
    from google.cloud.firestore_v1.base_query import FieldFilter

    db = get_firestore_client()
    docs = db.collection(COL_EVENTS).where(filter=FieldFilter("user_id", "==", uid)).stream()
    out = []
    for d in docs:
        data = d.to_dict() or {}
        out.append(
            {
                "id": d.id,
                "service_date": str(data.get("service_date", "")),
                "event_name": str(data.get("event_name", "Scheduled Event")),
                "event_flag": int(data.get("event_flag", 1)),
                "day_type": str(data.get("day_type", "normal_day")),
                "notes": str(data.get("notes", "")),
                "created_at": str(data.get("created_at", "")),
            }
        )
    out.sort(key=lambda x: x["service_date"])
    return out


def upsert_firestore_event(
    uid: str,
    service_date: str,
    event_name: str,
    event_flag: int = 1,
    day_type: str = "normal_day",
    notes: str = "",
    event_id: str | None = None,
) -> dict[str, Any]:
    """Create or update a calendar event in Cloud Firestore without altering historical sales."""
    db = get_firestore_client()
    now = datetime.now(timezone.utc).isoformat()
    doc_id = str(event_id) if event_id else f"{uid}_{service_date}"
    doc_ref = db.collection(COL_EVENTS).document(doc_id)
    record = {
        "user_id": uid,
        "service_date": service_date,
        "event_name": event_name.strip(),
        "event_flag": int(event_flag),
        "day_type": day_type,
        "notes": notes.strip(),
        "created_at": now,
    }
    doc_ref.set(record, merge=True)
    return {"id": doc_id, **record}


def delete_firestore_event(uid: str, event_id: str) -> None:
    """Delete a calendar event in Cloud Firestore after verifying ownership."""
    db = get_firestore_client()
    doc_ref = db.collection(COL_EVENTS).document(str(event_id))
    snap = doc_ref.get()
    if snap.exists and (snap.to_dict() or {}).get("user_id") == uid:
        doc_ref.delete()
