import os, sqlite3, secrets, requests
from functools import wraps
from flask import Flask, request, session, redirect, render_template, jsonify, g
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
DB = os.environ.get("DB_PATH", "study.db")
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close(_):
    if "db" in g: g.db.close()

with sqlite3.connect(DB) as c:
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT UNIQUE, pw TEXT);
    CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, uid INTEGER, name TEXT, date TEXT, done INTEGER DEFAULT 0);
    """)

def login_required(f):
    @wraps(f)
    def inner(*a, **k):
        if "uid" not in session:
            return redirect("/login")
        return f(*a, **k)
    return inner

@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        pw = request.form.get("password", "")
        row = db().execute("SELECT * FROM users WHERE name=?", (name,)).fetchone()
        if request.form.get("action") == "register":
            if not name or len(pw) < 6:
                error = "Enter a username and a password of 6 or more characters."
            elif row:
                error = "That username is taken."
            else:
                cur = db().execute("INSERT INTO users(name,pw) VALUES(?,?)", (name, generate_password_hash(pw)))
                db().commit()
                session["uid"] = cur.lastrowid
                return redirect("/")
        elif row and check_password_hash(row["pw"], pw):
            session["uid"] = row["id"]
            return redirect("/")
        else:
            error = "Wrong username or password."
    return render_template("login.html", error=error)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/")
@login_required
def home():
    return render_template("index.html")

@app.route("/api/tasks", methods=["GET", "POST"])
@login_required
def tasks():
    uid = session["uid"]
    if request.method == "POST":
        d = request.get_json()
        name = d.get("name", "").strip()
        if name:
            db().execute("INSERT INTO tasks(uid,name,date) VALUES(?,?,?)", (uid, name, d.get("date", "")))
            db().commit()
    rows = db().execute("SELECT id,name,date,done FROM tasks WHERE uid=? ORDER BY id", (uid,))
    return jsonify([dict(r) for r in rows])

@app.route("/api/tasks/<int:tid>", methods=["PATCH", "DELETE"])
@login_required
def task(tid):
    if request.method == "DELETE":
        db().execute("DELETE FROM tasks WHERE id=? AND uid=?", (tid, session["uid"]))
    else:
        done = int(bool(request.get_json().get("done")))
        db().execute("UPDATE tasks SET done=? WHERE id=? AND uid=?", (done, tid, session["uid"]))
    db().commit()
    return "", 204

PROMPTS = {
    "ask": "You are a tutor for a B.Tech student. Answer in simple English with a short example. Plain text, no Markdown.",
    "sum": "Summarize these study notes into key points and likely exam questions. Plain text, no Markdown.",
    "quiz": 'Make 5 multiple choice questions on this topic. Reply with JSON only: [{"q":"","options":["","","",""],"answer":0}] where answer is the index of the correct option.',
}

@app.post("/api/ai/<kind>")
@login_required
def ai(kind):
    text = (request.get_json().get("text") or "").strip()[:12000]
    key = os.environ.get("GEMINI_API_KEY")
    if kind not in PROMPTS or not text:
        return jsonify(error="Type something first."), 400
    if not key:
        return jsonify(error="Server has no GEMINI_API_KEY set."), 500
    body = {"contents": [{"parts": [{"text": PROMPTS[kind] + "\n\n" + text}]}]}
    if kind == "quiz":
        body["generationConfig"] = {"responseMimeType": "application/json"}
    try:
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                          headers={"x-goog-api-key": key}, json=body, timeout=60)
        r.raise_for_status()
        parts = r.json()["candidates"][0]["content"]["parts"]
        return jsonify(text="".join(p.get("text", "") for p in parts))
    except (requests.RequestException, KeyError, IndexError, ValueError) as e:
        app.logger.error("AI request failed: %s", e)
        return jsonify(error="The AI service did not answer. Try again in a minute."), 502

if __name__ == "__main__":
    app.run()
