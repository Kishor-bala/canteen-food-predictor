"""Local SQLite authentication and saved dataset storage for canteen users."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
from typing import Any
import pandas as pd

from canteen_planner.config import PROJECT_ROOT

DEFAULT_DB_PATH = (
    Path("/tmp/app_users.db")
    if os.environ.get("VERCEL")
    else (PROJECT_ROOT / "data" / "app_users.db")
)


def _hash_password(password: str, salt_hex: str | None = None) -> tuple[str, str]:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return digest.hex(), salt.hex()


def init_db(db_path: Path = DEFAULT_DB_PATH) -> None:
    """Create local SQLite tables and seed one demo manager account if absent."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                canteen_name TEXT NOT NULL,
                canteen_type TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS saved_datasets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                dataset_name TEXT NOT NULL,
                data_source_type TEXT NOT NULL,
                row_count INTEGER NOT NULL,
                csv_content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS prediction_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                dataset_name TEXT NOT NULL,
                service_date TEXT NOT NULL,
                meal_slot TEXT NOT NULL,
                summary_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );
            CREATE TABLE IF NOT EXISTS calendar_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                service_date TEXT NOT NULL,
                event_name TEXT NOT NULL,
                event_flag INTEGER NOT NULL DEFAULT 1,
                day_type TEXT NOT NULL DEFAULT 'normal_day',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );
            """
        )
        # Seed demo account if missing
        cur = conn.execute("SELECT id FROM users WHERE email = ?", ("demo@canteen.local",))
        if cur.fetchone() is None:
            pw_hash, salt = _hash_password("demo1234")
            now = datetime.now(timezone.utc).isoformat()
            cur = conn.execute(
                "INSERT INTO users (email, full_name, canteen_name, canteen_type, password_hash, salt, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    "demo@canteen.local",
                    "Kishor Bala G",
                    "Jansons Campus Canteen",
                    "College / University Campus Canteen",
                    pw_hash,
                    salt,
                    now,
                ),
            )
            demo_uid = cur.lastrowid
            syn_path = PROJECT_ROOT / "data" / "datasets" / "campus_canteen_main.csv"
            if syn_path.exists():
                csv_text = syn_path.read_text(encoding="utf-8")
                n_rows = max(0, len(csv_text.splitlines()) - 1)
                conn.execute(
                    "INSERT INTO saved_datasets (user_id, dataset_name, data_source_type, row_count, csv_content, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (demo_uid, "Starter College Campus Canteen (2,520 records)", "builtin_campus_canteen", n_rows, csv_text, now),
                )
        conn.commit()


def register_user(
    email: str,
    password: str,
    full_name: str,
    canteen_name: str,
    canteen_type: str = "College / University Campus Canteen",
    db_path: Path = DEFAULT_DB_PATH,
) -> tuple[dict[str, Any], str]:
    """Register a new canteen manager and return (user_dict, session_token)."""
    init_db(db_path)
    clean_email = email.strip().lower()
    if not clean_email or "@" not in clean_email:
        raise ValueError("Please enter a valid email address.")
    if len(password) < 4:
        raise ValueError("Password must be at least 4 characters.")

    pw_hash, salt = _hash_password(password)
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(db_path) as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users (email, full_name, canteen_name, canteen_type, password_hash, salt, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (clean_email, full_name.strip(), canteen_name.strip(), canteen_type, pw_hash, salt, now),
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError("An account with that email already exists.") from exc
        uid = cur.lastrowid
        token = secrets.token_urlsafe(32)
        conn.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)", (token, uid, now))
        conn.commit()

    return {
        "id": uid,
        "email": clean_email,
        "full_name": full_name.strip(),
        "canteen_name": canteen_name.strip(),
        "canteen_type": canteen_type,
    }, token


def authenticate_user(
    email: str,
    password: str,
    db_path: Path = DEFAULT_DB_PATH,
) -> tuple[dict[str, Any], str]:
    """Verify email/password and return (user_dict, session_token)."""
    init_db(db_path)
    clean_email = email.strip().lower()
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM users WHERE email = ?", (clean_email,)).fetchone()
        if row is None:
            raise ValueError("Invalid email or password.")
        candidate_hash, _ = _hash_password(password, row["salt"])
        if not hmac.compare_digest(candidate_hash, row["password_hash"]):
            raise ValueError("Invalid email or password.")
        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc).isoformat()
        conn.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)", (token, row["id"], now))
        conn.commit()
        return {
            "id": row["id"],
            "email": row["email"],
            "full_name": row["full_name"],
            "canteen_name": row["canteen_name"],
            "canteen_type": row["canteen_type"],
        }, token


def get_user_by_token(token: str, db_path: Path = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    """Resolve an active session token to user details."""
    if not token:
        return None
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT u.id, u.email, u.full_name, u.canteen_name, u.canteen_type "
            "FROM sessions s JOIN users u ON s.user_id = u.id WHERE s.token = ?",
            (token,),
        ).fetchone()
        return dict(row) if row else None


def save_user_dataset(
    user_id: int,
    dataset_name: str,
    df: pd.DataFrame,
    data_source_type: str = "user_saved",
    db_path: Path = DEFAULT_DB_PATH,
) -> int:
    """Persist a user's DataFrame to their account for future one-click predictions."""
    init_db(db_path)
    csv_text = df.to_csv(index=False)
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO saved_datasets (user_id, dataset_name, data_source_type, row_count, csv_content, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, dataset_name.strip(), data_source_type, len(df), csv_text, now),
        )
        conn.commit()
        return int(cur.lastrowid)


def list_user_datasets(user_id: int, db_path: Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """Return metadata for datasets saved under user_id."""
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, dataset_name, data_source_type, row_count, created_at "
            "FROM saved_datasets WHERE user_id = ? ORDER BY id DESC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def load_user_dataset_df(user_id: int, dataset_id: int, db_path: Path = DEFAULT_DB_PATH) -> tuple[str, pd.DataFrame]:
    """Load a saved CSV dataset belonging to user_id as a pandas DataFrame."""
    import io

    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT dataset_name, csv_content FROM saved_datasets WHERE id = ? AND user_id = ?",
            (dataset_id, user_id),
        ).fetchone()
        if row is None:
            raise KeyError("Saved dataset not found for this account.")
        df = pd.read_csv(io.StringIO(row["csv_content"]))
        return str(row["dataset_name"]), df


def save_prediction_run(
    user_id: int,
    dataset_name: str,
    service_date: str,
    meal_slot: str,
    summary: dict[str, Any],
    db_path: Path = DEFAULT_DB_PATH,
) -> None:
    """Save prediction run summary to user's history."""
    init_db(db_path)
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "INSERT INTO prediction_history (user_id, dataset_name, service_date, meal_slot, summary_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, dataset_name, service_date, meal_slot, json.dumps(summary), now),
        )
        conn.commit()


def list_user_events(user_id: int, db_path: Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """List scheduled or cancelled calendar events for a user."""
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, service_date, event_name, event_flag, day_type, notes, created_at "
            "FROM calendar_events WHERE user_id = ? ORDER BY service_date ASC, id DESC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def upsert_user_event(
    user_id: int,
    service_date: str,
    event_name: str,
    event_flag: int = 1,
    day_type: str = "normal_day",
    notes: str = "",
    event_id: int | None = None,
    db_path: Path = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Create or update a calendar event without altering historical sales."""
    init_db(db_path)
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        if event_id is not None:
            conn.execute(
                "UPDATE calendar_events SET service_date=?, event_name=?, event_flag=?, day_type=?, notes=? "
                "WHERE id=? AND user_id=?",
                (service_date, event_name.strip(), int(event_flag), day_type, notes.strip(), int(event_id), user_id),
            )
            eid = int(event_id)
        else:
            existing = conn.execute(
                "SELECT id FROM calendar_events WHERE user_id = ? AND service_date = ?",
                (user_id, service_date),
            ).fetchone()
            if existing is not None:
                eid = int(existing["id"])
                conn.execute(
                    "UPDATE calendar_events SET event_name=?, event_flag=?, day_type=?, notes=? WHERE id=?",
                    (event_name.strip(), int(event_flag), day_type, notes.strip(), eid),
                )
            else:
                cur = conn.execute(
                    "INSERT INTO calendar_events (user_id, service_date, event_name, event_flag, day_type, notes, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (user_id, service_date, event_name.strip(), int(event_flag), day_type, notes.strip(), now),
                )
                eid = int(cur.lastrowid)
        conn.commit()
        row = conn.execute(
            "SELECT id, service_date, event_name, event_flag, day_type, notes, created_at "
            "FROM calendar_events WHERE id = ?",
            (eid,),
        ).fetchone()
        return dict(row)


def delete_user_event(user_id: int, event_id: int, db_path: Path = DEFAULT_DB_PATH) -> None:
    """Delete a calendar event belonging to user_id."""
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.execute("DELETE FROM calendar_events WHERE id = ? AND user_id = ?", (int(event_id), user_id))
        conn.commit()
