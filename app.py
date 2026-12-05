#!/usr/bin/env python3
"""Create polls and vote, with live results.

Project #35 - Manzi's 100 GitHub Projects Roadmap
"""
from __future__ import annotations

import os
import sqlite3
import uuid
from pathlib import Path

from flask import Flask, g, jsonify, render_template, request, session

DB_PATH = Path(os.environ.get("POLLS_DB", "polls.db"))
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-secret")


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exception=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS polls (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS options (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                poll_id INTEGER NOT NULL REFERENCES polls(id) ON DELETE CASCADE,
                text TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS votes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                poll_id INTEGER NOT NULL REFERENCES polls(id) ON DELETE CASCADE,
                option_id INTEGER NOT NULL REFERENCES options(id) ON DELETE CASCADE,
                voter TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE UNIQUE INDEX IF NOT EXISTS one_vote ON votes (poll_id, voter);
            """
        )


def voter_id() -> str:
    if "voter" not in session:
        session["voter"] = uuid.uuid4().hex
    return session["voter"]


def poll_payload(connection: sqlite3.Connection, poll: sqlite3.Row) -> dict:
    options = connection.execute(
        "SELECT id, text FROM options WHERE poll_id = ? ORDER BY id", (poll["id"],)
    ).fetchall()
    counts = {
        row["option_id"]: row["total"]
        for row in connection.execute(
            "SELECT option_id, COUNT(*) AS total FROM votes WHERE poll_id = ? GROUP BY option_id",
            (poll["id"],),
        ).fetchall()
    }
    total = sum(counts.values())
    voted = connection.execute(
        "SELECT option_id FROM votes WHERE poll_id = ? AND voter = ?",
        (poll["id"], voter_id()),
    ).fetchone()

    return {
        "id": poll["id"],
        "question": poll["question"],
        "total": total,
        "voted_option": voted["option_id"] if voted else None,
        "options": [
            {
                "id": option["id"],
                "text": option["text"],
                "votes": counts.get(option["id"], 0),
                "percent": round(counts.get(option["id"], 0) * 100 / total) if total else 0,
            }
            for option in options
        ],
    }


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/polls")
def list_polls():
    connection = get_db()
    polls = connection.execute("SELECT * FROM polls ORDER BY id DESC").fetchall()
    return jsonify([poll_payload(connection, poll) for poll in polls])


@app.post("/api/polls")
def create_poll():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    raw_options = data.get("options") or []

    if len(question) < 3:
        return jsonify(error="Question must be at least 3 characters"), 400

    options = []
    for value in raw_options:
        text = str(value).strip()
        if text and text.lower() not in [item.lower() for item in options]:
            options.append(text)

    if len(options) < 2:
        return jsonify(error="Provide at least two different options"), 400
    if len(options) > 6:
        return jsonify(error="Maximum six options"), 400

    connection = get_db()
    cursor = connection.execute("INSERT INTO polls (question) VALUES (?)", (question,))
    poll_id = cursor.lastrowid
    connection.executemany(
        "INSERT INTO options (poll_id, text) VALUES (?, ?)",
        [(poll_id, text) for text in options],
    )
    connection.commit()

    poll = connection.execute("SELECT * FROM polls WHERE id = ?", (poll_id,)).fetchone()
    return jsonify(poll_payload(connection, poll)), 201


@app.post("/api/polls/<int:poll_id>/vote")
def vote(poll_id: int):
    data = request.get_json(silent=True) or {}
    try:
        option_id = int(data.get("option_id"))
    except (TypeError, ValueError):
        return jsonify(error="option_id is required"), 400

    connection = get_db()
    poll = connection.execute("SELECT * FROM polls WHERE id = ?", (poll_id,)).fetchone()
    if poll is None:
        return jsonify(error="Poll not found"), 404

    option = connection.execute(
        "SELECT * FROM options WHERE id = ? AND poll_id = ?", (option_id, poll_id)
    ).fetchone()
    if option is None:
        return jsonify(error="Option does not belong to this poll"), 400

    try:
        connection.execute(
            "INSERT INTO votes (poll_id, option_id, voter) VALUES (?, ?, ?)",
            (poll_id, option_id, voter_id()),
        )
        connection.commit()
    except sqlite3.IntegrityError:
        return jsonify(error="You have already voted in this poll"), 409

    return jsonify(poll_payload(connection, poll))


init_db()

if __name__ == "__main__":
    app.run(debug=True)