#!/usr/bin/env python3
"""
Lightweight SQLite3 Daily Top-10 Leaderboard API for Stickman Archery.
Zero external dependencies (uses Python stdlib http.server + sqlite3).

Endpoints:
  GET  /api/scores        -> Returns today's Top 10 scores (UTC date).
  POST /api/start         -> Body: {"username": "Alice"}
                             Records the player session with server time and
                             returns {"session_id": "<token>", "username": "Alice", "started_at": "..."}.
  POST /api/scores        -> Body: {"session_id": "<token>", "username": "Alice", "score": 450}
                             Validates the one-time-use session token and, if the
                             score qualifies for today's Top 10, records username,
                             score, and the server-recorded start time.
"""
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import re
import secrets
import sqlite3
import time

HOST = os.environ.get("SCORES_HOST", "127.0.0.1")
PORT = int(os.environ.get("SCORES_PORT", "5000"))
DB_PATH = os.environ.get("SCORES_DB", "/var/lib/stickman-archery/scores.db")
MAX_SCORE = 100000
MIN_SECONDS_PER_1000_PTS = 5.0


def today_str() -> str:
    """Return current UTC date string (YYYY-MM-DD)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def now_iso() -> str:
    """Return current server timestamp in UTC ISO format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def sanitize_username(raw: str) -> str:
    """Strip unsafe characters and cap username length at 16 characters."""
    cleaned = re.sub(r"[^A-Za-z0-9 _-]", "", str(raw or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:16] or "Player"


def init_db() -> None:
    """Ensure the database directory, tables, and indexes exist."""
    db_dir = os.path.dirname(os.path.abspath(DB_PATH))
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS player_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token TEXT UNIQUE,
                play_date TEXT NOT NULL,
                username TEXT NOT NULL,
                started_at TEXT NOT NULL,
                started_at_ts REAL DEFAULT 0,
                used INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        # Upgrade existing player_sessions tables created before security columns were added
        sess_cols = [r[1] for r in conn.execute("PRAGMA table_info(player_sessions)").fetchall()]
        if "token" not in sess_cols:
            conn.execute("ALTER TABLE player_sessions ADD COLUMN token TEXT")
        if "started_at_ts" not in sess_cols:
            conn.execute("ALTER TABLE player_sessions ADD COLUMN started_at_ts REAL DEFAULT 0")
        if "used" not in sess_cols:
            conn.execute("ALTER TABLE player_sessions ADD COLUMN used INTEGER NOT NULL DEFAULT 0")
        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_player_sessions_token
            ON player_sessions (token)
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                play_date TEXT NOT NULL,
                username TEXT NOT NULL,
                score INTEGER NOT NULL,
                started_at TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        # Upgrade existing scores tables created before started_at was added
        cols = [r[1] for r in conn.execute("PRAGMA table_info(scores)").fetchall()]
        if "started_at" not in cols:
            conn.execute("ALTER TABLE scores ADD COLUMN started_at TEXT")
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_scores_date_score
            ON scores (play_date, score DESC, created_at ASC)
            """
        )
        conn.commit()


def create_session(play_date: str, username: str) -> dict:
    """Record a player's username, server start time, and random session token."""
    started_at = now_iso()
    started_at_ts = time.time()
    token = secrets.token_urlsafe(16)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO player_sessions (token, play_date, username, started_at, started_at_ts, used)
            VALUES (?, ?, ?, ?, ?, 0)
            """,
            (token, play_date, username, started_at, started_at_ts),
        )
        conn.commit()
    return {"session_id": token, "username": username, "started_at": started_at}


def consume_session(token):
    """
    Atomically look up an unused session by token and mark it as used.
    Returns the session dict if valid and unused, otherwise None.
    """
    if not token or not isinstance(token, str) or len(token) > 64:
        return None
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            """
            SELECT id, token, play_date, username, started_at, started_at_ts, used
            FROM player_sessions
            WHERE token = ? AND used = 0
            """,
            (token,),
        ).fetchone()
        if not row:
            conn.rollback()
            return None
        conn.execute("UPDATE player_sessions SET used = 1 WHERE id = ?", (row["id"],))
        conn.commit()
        return dict(row)


def fetch_top10(play_date: str):
    """Fetch the Top 10 scores for the given date."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT username, score, COALESCE(started_at, created_at) AS started_at
            FROM scores
            WHERE play_date = ?
            ORDER BY score DESC, created_at ASC
            LIMIT 10
            """,
            (play_date,),
        ).fetchall()
    return [
        {"username": r["username"], "score": r["score"], "started_at": r["started_at"]}
        for r in rows
    ]


def qualifies_for_top10(play_date: str, score: int) -> bool:
    """Return True if score makes it into today's Top 10."""
    if score <= 0:
        return False
    current = fetch_top10(play_date)
    if len(current) < 10:
        return True
    return score > current[-1]["score"]


def record_score(play_date: str, username: str, score: int, started_at: str) -> bool:
    """Insert a score row only if it qualifies for today's Top 10."""
    if not qualifies_for_top10(play_date, score):
        return False
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO scores (play_date, username, score, started_at) VALUES (?, ?, ?, ?)",
            (play_date, username, score, started_at),
        )
        conn.commit()
    return True


class LeaderboardHandler(BaseHTTPRequestHandler):
    """Minimal JSON HTTP handler for /api/start and /api/scores."""

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path.rstrip("/") == "/api/scores":
            date_key = today_str()
            self._send_json(200, {"date": date_key, "scores": fetch_top10(date_key)})
        else:
            self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        path = self.path.rstrip("/")
        if path not in ("/api/scores", "/api/start"):
            self._send_json(404, {"error": "Not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 4096:
                raise ValueError("Invalid content length")
            data = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            self._send_json(400, {"error": "Invalid JSON body"})
            return

        raw_name = str(data.get("username", "") or "").strip()
        if path == "/api/start":
            if not raw_name:
                self._send_json(400, {"error": "Username is required"})
                return
            username = sanitize_username(raw_name)
            date_key = today_str()
            session = create_session(date_key, username)
            self._send_json(201, session)
            return

        try:
            score = int(data.get("score", 0))
        except (TypeError, ValueError):
            self._send_json(400, {"error": "Score must be an integer"})
            return

        if score < 0 or score > MAX_SCORE:
            self._send_json(400, {"error": "Score out of range"})
            return

        session = consume_session(data.get("session_id"))
        if not session:
            self._send_json(403, {"error": "Invalid or already used session token"})
            return

        # Basic elapsed-time sanity check against instant forged submissions
        elapsed = time.time() - float(session.get("started_at_ts") or 0)
        if score >= 1000 and elapsed < (score / 1000.0) * MIN_SECONDS_PER_1000_PTS:
            self._send_json(400, {"error": "Score submitted too quickly"})
            return

        date_key = session["play_date"]
        username = session["username"]
        started_at = session["started_at"]

        recorded = record_score(date_key, username, score, started_at)
        self._send_json(
            200,
            {"date": date_key, "recorded": recorded, "scores": fetch_top10(date_key)},
        )


def main() -> None:
    init_db()
    server = HTTPServer((HOST, PORT), LeaderboardHandler)
    print(f"Stickman Archery Leaderboard API listening on http://{HOST}:{PORT} (DB: {DB_PATH})", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()