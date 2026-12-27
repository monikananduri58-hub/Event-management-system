import sqlite3
from datetime import date

from flask import Flask, abort, redirect, render_template, request, url_for

app = Flask(__name__)
DB = "events.db"


def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def init_db():
    db = connect()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, title TEXT, event_date TEXT,
            venue TEXT, capacity INTEGER);
        CREATE TABLE IF NOT EXISTS attendees (id INTEGER PRIMARY KEY,
            event_id INTEGER REFERENCES events(id) ON DELETE CASCADE,
            name TEXT, email TEXT, UNIQUE (event_id, email));
    """)
    db.close()


@app.route("/", methods=["GET", "POST"])
def home():
    db = connect()
    try:
        error = None
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            venue = request.form.get("venue", "").strip()
            day = request.form.get("date", "")
            capacity = request.form.get("capacity", type=int)
            try:
                future = date.fromisoformat(day) >= date.today()
            except ValueError:
                future = False
            if not title or not venue or not future or capacity is None or not 1 <= capacity <= 100000:
                error = "Fill in every field, with a future date and a capacity of at least 1."
            else:
                with db:
                    db.execute("INSERT INTO events (title, event_date, venue, capacity) VALUES (?,?,?,?)",
                               (title, day, venue, capacity))
                return redirect(url_for("home"))
        events = db.execute("""SELECT e.*, COUNT(a.id) AS registered FROM events e
                               LEFT JOIN attendees a ON a.event_id = e.id
                               GROUP BY e.id ORDER BY e.event_date""").fetchall()
        return render_template("index.html", events=events, error=error, today=date.today().isoformat())
    finally:
        db.close()


@app.route("/event/<int:event_id>", methods=["GET", "POST"])
def event(event_id):
    db = connect()
    try:
        item = db.execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()
        if not item:
            abort(404)
        error = None
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            if not name or "@" not in email:
                error = "Enter a name and a valid email."
            else:
                try:
                    with db:
                        db.execute("BEGIN IMMEDIATE")  # stops overbooking
                        count = db.execute("SELECT COUNT(*) FROM attendees WHERE event_id=?",
                                           (event_id,)).fetchone()[0]
                        if item["event_date"] < date.today().isoformat():
                            error = "This event is over."
                        elif count >= item["capacity"]:
                            error = "This event is full."
                        else:
                            db.execute("INSERT INTO attendees (event_id, name, email) VALUES (?,?,?)",
                                       (event_id, name, email))
                except sqlite3.IntegrityError:
                    error = "That email is already registered."
                if not error:
                    return redirect(url_for("event", event_id=event_id))
        attendees = db.execute("SELECT * FROM attendees WHERE event_id=? ORDER BY id",
                               (event_id,)).fetchall()
        return render_template("event.html", e=item, attendees=attendees, error=error)
    finally:
        db.close()


@app.route("/event/<int:event_id>/delete", methods=["POST"])
def delete(event_id):
    db = connect()
    with db:
        db.execute("DELETE FROM events WHERE id=?", (event_id,))
    db.close()
    return redirect(url_for("home"))


init_db()

if __name__ == "__main__":
    app.run(debug=True)
