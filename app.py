"""TalentAI - Flask app: upload -> extract -> parse -> score -> log -> role-based views."""
import csv, io, json, os, sqlite3, time, uuid
from functools import wraps
from flask import (Flask, Response, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from extractor import extract_text
from parser import parse_resume
from scorer import score_resume

BASE = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get("SECRET_KEY", "dev-change-me"),
                  MAX_CONTENT_LENGTH=5 * 1024 * 1024,
                  UPLOAD_DIR=os.path.join(BASE, "uploads"),
                  DB=os.environ.get("TALENTAI_DB", os.path.join(BASE, "talentai.db")))
ALLOWED = {".pdf", ".docx", ".txt"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, pw TEXT, role TEXT);
CREATE TABLE IF NOT EXISTS candidates(id INTEGER PRIMARY KEY, owner_id INTEGER, filename TEXT,
  name TEXT, email TEXT, phone TEXT, skills TEXT, impact INT, brevity INT, style INT,
  soft_skills INT, overall INT, process_ms INT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY, user_id INTEGER, event TEXT,
  detail TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
"""


def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DB"])
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d:
        d.close()


def init_db():
    os.makedirs(app.config["UPLOAD_DIR"], exist_ok=True)
    with sqlite3.connect(app.config["DB"]) as c:
        c.executescript(SCHEMA)


def log(event, detail=""):
    db().execute("INSERT INTO activity(user_id,event,detail) VALUES(?,?,?)",
                 (session.get("uid"), event, detail))
    db().commit()


def login_required(f):
    @wraps(f)
    def w(*a, **k):
        if "uid" not in session:
            return redirect(url_for("login"))
        return f(*a, **k)
    return w


def admin_required(f):
    @wraps(f)
    def w(*a, **k):
        if session.get("role") != "admin":
            return Response("Forbidden: HR admin access only.", 403)
        return f(*a, **k)
    return w


def visible_candidates():
    """RBAC core: admins see all, users see only their own."""
    if session.get("role") == "admin":
        return db().execute("SELECT c.*, u.username FROM candidates c JOIN users u ON u.id=c.owner_id ORDER BY overall DESC").fetchall()
    return db().execute("SELECT c.*, u.username FROM candidates c JOIN users u ON u.id=c.owner_id WHERE owner_id=? ORDER BY overall DESC",
                        (session["uid"],)).fetchall()


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        u, p = request.form["username"].strip(), request.form["password"]
        if len(u) < 3 or len(p) < 6:
            flash("Username needs 3+ characters and password 6+.")
        else:
            # First account becomes the HR admin; everyone after is a standard user.
            first = db().execute("SELECT COUNT(*) n FROM users").fetchone()["n"] == 0
            try:
                db().execute("INSERT INTO users(username,pw,role) VALUES(?,?,?)",
                             (u, generate_password_hash(p), "admin" if first else "user"))
                db().commit()
                flash("Account created. Sign in below.")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That username is taken.")
    return render_template("auth.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        row = db().execute("SELECT * FROM users WHERE username=?", (request.form["username"],)).fetchone()
        if row and check_password_hash(row["pw"], request.form["password"]):
            session.update(uid=row["id"], role=row["role"], username=row["username"])
            log("login")
            return redirect(url_for("dashboard"))
        flash("Wrong username or password.")
    return render_template("auth.html", mode="login")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def dashboard():
    rows = visible_candidates()
    stats = {"count": len(rows),
             "avg": round(sum(r["overall"] for r in rows) / len(rows)) if rows else 0}
    acts = []
    if session["role"] == "admin":
        acts = db().execute("SELECT a.*, u.username FROM activity a LEFT JOIN users u ON u.id=a.user_id ORDER BY a.id DESC LIMIT 10").fetchall()
    return render_template("dashboard.html", rows=rows, stats=stats, acts=acts, json=json)


@app.route("/upload", methods=["POST"])
@login_required
def upload():
    f = request.files.get("resume")
    if not f or not f.filename:
        flash("Choose a resume file first.")
        return redirect(url_for("dashboard"))
    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in ALLOWED:
        flash("Only PDF, DOCX and TXT files are accepted.")
        return redirect(url_for("dashboard"))
    t0 = time.perf_counter()
    path = os.path.join(app.config["UPLOAD_DIR"], uuid.uuid4().hex + "_" + secure_filename(f.filename))
    f.save(path)
    log("upload", f.filename)                                   # event 1: upload
    try:
        text = extract_text(path)                               # event 2: extraction
        log("extracted", f"{len(text)} chars")
        info = parse_resume(text)                               # event 3: parsing
        sc = score_resume(text)                                 # event 4: scoring
    except Exception as e:
        log("error", str(e))
        flash("Could not read that file. Try another copy.")
        return redirect(url_for("dashboard"))
    ms = round((time.perf_counter() - t0) * 1000)
    db().execute("""INSERT INTO candidates(owner_id,filename,name,email,phone,skills,impact,brevity,style,
                    soft_skills,overall,process_ms) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                 (session["uid"], f.filename, info["name"], info["email"], info["phone"],
                  json.dumps(info["skills"]), sc["impact"], sc["brevity"], sc["style"],
                  sc["soft_skills"], sc["overall"], ms))
    db().commit()
    log("scored", f"{info['name']} = {sc['overall']}")         # event 5: result logged
    flash(f"{info['name']} scored {sc['overall']}/100 in {ms} ms.")
    return redirect(url_for("dashboard"))


@app.route("/export.csv")
@login_required
@admin_required
def export_csv():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Name", "Email", "Phone", "Skills", "Impact", "Brevity", "Style",
                "Soft skills", "Overall", "Uploaded by", "Created"])
    for r in visible_candidates():
        w.writerow([r["name"], r["email"], r["phone"], "; ".join(json.loads(r["skills"])),
                    r["impact"], r["brevity"], r["style"], r["soft_skills"], r["overall"],
                    r["username"], r["created"]])
    log("export_csv")
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=talentai_candidates.csv"})


@app.route("/delete/<int:cid>", methods=["POST"])
@login_required
def delete(cid):
    row = db().execute("SELECT owner_id FROM candidates WHERE id=?", (cid,)).fetchone()
    if not row or (row["owner_id"] != session["uid"] and session["role"] != "admin"):
        return Response("Forbidden", 403)
    db().execute("DELETE FROM candidates WHERE id=?", (cid,))
    db().commit()
    log("delete", str(cid))
    return redirect(url_for("dashboard"))


init_db()
if __name__ == "__main__":
    app.run(debug=True)
