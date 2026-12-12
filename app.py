"""Support Ticket Tracker: a small Flask + SQLite app with a web UI and a JSON API."""
import sqlite3
from datetime import datetime

from flask import Flask, abort, g, jsonify, redirect, render_template, request, url_for

STATUSES = ["Open", "In progress", "Resolved"]
PRIORITIES = ["Low", "Medium", "High"]

app = Flask(__name__)
app.config["DATABASE"] = "tickets.db"


# ---------- Database helpers ----------
def get_db():
    """Open one SQLite connection per request and reuse it."""
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.execute(
        """CREATE TABLE IF NOT EXISTS tickets (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               title TEXT NOT NULL,
               description TEXT NOT NULL DEFAULT '',
               priority TEXT NOT NULL DEFAULT 'Medium',
               status TEXT NOT NULL DEFAULT 'Open',
               created_at TEXT NOT NULL,
               updated_at TEXT NOT NULL)"""
    )
    db.commit()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def get_ticket_or_404(ticket_id):
    ticket = get_db().execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    if ticket is None:
        abort(404)
    return ticket


def save_new(values):
    db = get_db()
    cursor = db.execute(
        "INSERT INTO tickets (title, description, priority, status, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (values["title"], values["description"], values["priority"], values["status"], now(), now()),
    )
    db.commit()
    return cursor.lastrowid


def update_ticket(ticket_id, values):
    if not values:
        return
    # Column names come only from clean(), never from user input, so this is safe.
    assignments = ", ".join(f"{column} = ?" for column in values)
    db = get_db()
    db.execute(
        f"UPDATE tickets SET {assignments}, updated_at = ? WHERE id = ?",
        (*values.values(), now(), ticket_id),
    )
    db.commit()


# ---------- Validation ----------
def clean(data, partial=False):
    """Check ticket fields. Returns (values, errors). partial=True checks only the fields sent."""
    values, errors = {}, []
    if "title" in data or not partial:
        title = str(data.get("title") or "").strip()
        if not title:
            errors.append("Title is required.")
        elif len(title) > 120:
            errors.append("Title must be 120 characters or fewer.")
        else:
            values["title"] = title
    if "description" in data or not partial:
        values["description"] = str(data.get("description") or "").strip()
    for field, allowed, default in (("priority", PRIORITIES, "Medium"), ("status", STATUSES, "Open")):
        if field in data or not partial:
            value = data.get(field) or default
            if value not in allowed:
                errors.append(f"{field.capitalize()} must be one of: {', '.join(allowed)}.")
            else:
                values[field] = value
    return values, errors


@app.context_processor
def inject_choices():
    return {"statuses": STATUSES, "priorities": PRIORITIES}


# ---------- Web pages ----------
@app.route("/")
def index():
    status = request.args.get("status", "")
    search = request.args.get("q", "").strip()
    query, params = "SELECT * FROM tickets WHERE 1 = 1", []
    if status in STATUSES:
        query += " AND status = ?"
        params.append(status)
    if search:
        query += " AND (title LIKE ? OR description LIKE ?)"
        params += [f"%{search}%", f"%{search}%"]
    tickets = get_db().execute(query + " ORDER BY id DESC", params).fetchall()
    rows = get_db().execute("SELECT status, COUNT(*) AS n FROM tickets GROUP BY status").fetchall()
    counts = {row["status"]: row["n"] for row in rows}
    return render_template("index.html", tickets=tickets, current_status=status, search=search, counts=counts)


@app.route("/tickets/new", methods=["GET", "POST"])
def create_ticket():
    if request.method == "POST":
        values, errors = clean(request.form)
        if not errors:
            save_new(values)
            return redirect(url_for("index"))
        return render_template("ticket_form.html", ticket=request.form, errors=errors, heading="New ticket"), 400
    return render_template("ticket_form.html", ticket={}, errors=[], heading="New ticket")


@app.route("/tickets/<int:ticket_id>/edit", methods=["GET", "POST"])
def edit_ticket(ticket_id):
    ticket = get_ticket_or_404(ticket_id)
    heading = f"Edit ticket #{ticket_id}"
    if request.method == "POST":
        values, errors = clean(request.form)
        if not errors:
            update_ticket(ticket_id, values)
            return redirect(url_for("index"))
        return render_template("ticket_form.html", ticket=request.form, errors=errors, heading=heading), 400
    return render_template("ticket_form.html", ticket=ticket, errors=[], heading=heading)


@app.route("/tickets/<int:ticket_id>/advance", methods=["POST"])
def advance_ticket(ticket_id):
    """Move a ticket to its next status: Open -> In progress -> Resolved."""
    ticket = get_ticket_or_404(ticket_id)
    position = STATUSES.index(ticket["status"])
    if position < len(STATUSES) - 1:
        update_ticket(ticket_id, {"status": STATUSES[position + 1]})
    return redirect(request.referrer or url_for("index"))


@app.route("/tickets/<int:ticket_id>/delete", methods=["POST"])
def delete_ticket(ticket_id):
    get_ticket_or_404(ticket_id)
    db = get_db()
    db.execute("DELETE FROM tickets WHERE id = ?", (ticket_id,))
    db.commit()
    return redirect(url_for("index"))


# ---------- JSON API (test it with Postman) ----------
@app.route("/api/tickets", methods=["GET"])
def api_list():
    status = request.args.get("status")
    if status and status not in STATUSES:
        return jsonify(errors=[f"Status must be one of: {', '.join(STATUSES)}."]), 400
    if status:
        rows = get_db().execute("SELECT * FROM tickets WHERE status = ? ORDER BY id DESC", (status,))
    else:
        rows = get_db().execute("SELECT * FROM tickets ORDER BY id DESC")
    return jsonify([dict(row) for row in rows.fetchall()])


@app.route("/api/tickets", methods=["POST"])
def api_create():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(errors=["Send a JSON object."]), 400
    values, errors = clean(data)
    if errors:
        return jsonify(errors=errors), 400
    return jsonify(dict(get_ticket_or_404(save_new(values)))), 201


@app.route("/api/tickets/<int:ticket_id>", methods=["GET"])
def api_get(ticket_id):
    return jsonify(dict(get_ticket_or_404(ticket_id)))


@app.route("/api/tickets/<int:ticket_id>", methods=["PATCH"])
def api_update(ticket_id):
    get_ticket_or_404(ticket_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(errors=["Send a JSON object."]), 400
    values, errors = clean(data, partial=True)
    if errors:
        return jsonify(errors=errors), 400
    update_ticket(ticket_id, values)
    return jsonify(dict(get_ticket_or_404(ticket_id)))


@app.errorhandler(404)
def not_found(error):
    if request.path.startswith("/api/"):
        return jsonify(error="Ticket not found."), 404
    return "Ticket not found.", 404


with app.app_context():
    init_db()

if __name__ == "__main__":
    app.run(debug=True)
