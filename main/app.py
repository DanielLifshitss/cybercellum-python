import sqlite3
from datetime import datetime
from typing import Optional, List
from schemas.app_schemas import UserIn, UserOut, SubIn, SubOut, SubmissionIn, SubmissionOut, NotificationOut
from fastapi import FastAPI, Depends, HTTPException, Query

DB_PATH = "../db/user.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH, isolation_level=None)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.executescript(
        """
        PRAGMA foreign_keys = ON;

        CREATE TABLE IF NOT EXISTS users (
          id INTEGER PRIMARY KEY,
          name TEXT NOT NULL,
          email TEXT
        );

        CREATE TABLE IF NOT EXISTS subscriptions (
          id INTEGER PRIMARY KEY,
          user_id INTEGER NOT NULL,
          keyword TEXT NOT NULL,
          keyword_norm TEXT NOT NULL,
          UNIQUE(user_id, keyword_norm),
          FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS submissions (
          id INTEGER PRIMARY KEY,
          text TEXT NOT NULL,
          created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS notifications (
          id INTEGER PRIMARY KEY,
          user_id INTEGER NOT NULL,
          submission_id INTEGER NOT NULL,
          keyword TEXT NOT NULL,
          message TEXT NOT NULL,
          created_at TEXT NOT NULL,
          FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
          FOREIGN KEY(submission_id) REFERENCES submissions(id) ON DELETE CASCADE
        );
        """
    )
    conn.close()

app = FastAPI(title="Keyword Alert (Simple)", version="1.0")

@app.on_event("startup")
def _startup():
    init_db()

@app.get("/health")
def health():
    return "OK"

@app.post("/users", response_model=UserOut, status_code=201)
def create_user(payload: UserIn, conn: sqlite3.Connection = Depends(get_conn)):
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users(name, email) VALUES(?, ?)",
        (payload.name.strip(), payload.email)
    )
    uid = cur.lastrowid
    row = conn.execute("SELECT id, name, email FROM users WHERE id=?", (uid,)).fetchone()
    return dict(row)

@app.get("/users", response_model=List[UserOut])
def list_users(conn: sqlite3.Connection = Depends(get_conn)):
    rows = conn.execute("SELECT id, name, email FROM users ORDER BY id").fetchall()
    return [dict(r) for r in rows]

@app.post("/subscriptions", response_model=SubOut, status_code=201)
def create_subscription(payload: SubIn, conn: sqlite3.Connection = Depends(get_conn)):
    user = conn.execute("SELECT id FROM users WHERE id=?", (payload.user_id,)).fetchone()
    if not user:
        raise HTTPException(404, "User not found")

    kw = payload.keyword.strip()
    kw_norm = kw.lower()

    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO subscriptions(user_id, keyword, keyword_norm) VALUES(?, ?, ?)",
            (payload.user_id, kw, kw_norm),
        )
        sid = cur.lastrowid
    except sqlite3.IntegrityError:
        row = conn.execute(
            "SELECT id FROM subscriptions WHERE user_id=? AND keyword_norm=?",
            (payload.user_id, kw_norm)
        ).fetchone()
        sid = row["id"]

    row = conn.execute(
        "SELECT id, user_id, keyword FROM subscriptions WHERE id=?", (sid,)
    ).fetchone()
    return dict(row)

@app.get("/subscriptions", response_model=List[SubOut])
def list_subscriptions(
    user_id: Optional[int] = Query(default=None),
    conn: sqlite3.Connection = Depends(get_conn)
):
    if user_id is None:
        rows = conn.execute("SELECT id, user_id, keyword FROM subscriptions ORDER BY id").fetchall()
    else:
        rows = conn.execute(
            "SELECT id, user_id, keyword FROM subscriptions WHERE user_id=? ORDER BY id",
            (user_id,)
        ).fetchall()
    return [dict(r) for r in rows]


@app.post("/submissions", response_model=SubmissionOut, status_code=201)
def create_submission(payload: SubmissionIn, conn: sqlite3.Connection = Depends(get_conn)):
    text = payload.text.strip()
    created = datetime.utcnow().isoformat()

    cur = conn.cursor()
    cur.execute("INSERT INTO submissions(text, created_at) VALUES(?, ?)", (text, created))
    sub_id = cur.lastrowid

    subs = conn.execute("SELECT user_id, keyword, keyword_norm FROM subscriptions").fetchall()
    text_norm = text.lower()
    matches = []
    for s in subs:
        if s["keyword_norm"] in text_norm:
            msg = f"Submission {sub_id} matched '{s['keyword']}' for user {s['user_id']}"
            cur.execute(
                "INSERT INTO notifications(user_id, submission_id, keyword, message, created_at) VALUES(?,?,?,?,?)",
                (s["user_id"], sub_id, s["keyword"], msg, datetime.utcnow().isoformat())
            )
            matches.append(msg)

    for m in matches:
        print(m)

    row = conn.execute(
        "SELECT id, text, created_at FROM submissions WHERE id=?", (sub_id,)
    ).fetchone()
    return dict(row)

@app.get("/notifications", response_model=List[NotificationOut])
def list_notifications(
    user_id: Optional[int] = Query(default=None),
    submission_id: Optional[int] = Query(default=None),
    conn: sqlite3.Connection = Depends(get_conn)
):
    base = "SELECT id, user_id, submission_id, keyword, message, created_at FROM notifications"
    where = []
    params = []
    if user_id is not None:
        where.append("user_id=?")
        params.append(user_id)
    if submission_id is not None:
        where.append("submission_id=?")
        params.append(submission_id)
    if where:
        base += " WHERE " + " AND ".join(where)
    base += " ORDER BY created_at DESC"

    rows = conn.execute(base, params).fetchall()
    return [dict(r) for r in rows]


