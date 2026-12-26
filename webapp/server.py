"""API Flask. Le moteur est sans état : la croyance est recalculée à partir des réponses enregistrées."""
import functools, os, secrets
from pathlib import Path
import numpy as np
from flask import Flask, abort, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from recsys import engine, simulate
from recsys.catalog import Catalog
from . import llm, nlu
from .db import DB, dumps, loads

ROOT = Path(__file__).resolve().parent.parent
STRATEGY_NAMES = {"random": "Random", "uncertainty": "Uncertainty Sampling",
                  "eig": "Expected Information Gain", "eri": "Expected Recommendation Improvement"}

def secret_key(instance):
    path = instance / "secret.key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
    return path.read_text()

def clean_profile(data, catalog):
    ids = lambda key: [t for t in dict.fromkeys(data.get(key) or []) if t in catalog.qindex]
    return {"interests": ids("interests"), "skills": ids("skills"),
            "level": data.get("level") if data.get("level") in ("U", "G") else "",
            "goals": str(data.get("goals") or "")[:500]}

def number(data, key, default, low, high):
    try:
        return min(max(type(default)(data.get(key, default)), low), high)
    except (TypeError, ValueError):
        abort(400, f"Valeur invalide : {key}")

def create_app(instance=None, catalog=None):
    instance = Path(instance or os.getenv("CRS_INSTANCE") or ROOT / "instance")
    instance.mkdir(parents=True, exist_ok=True)
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    app.config.update(SECRET_KEY=secret_key(instance), SESSION_COOKIE_SAMESITE="Lax", MAX_CONTENT_LENGTH=200_000)
    app.json.sort_keys = False
    catalog = catalog or Catalog()
    db = DB(instance / "app.db")

    @app.errorhandler(400)
    @app.errorhandler(401)
    @app.errorhandler(404)
    def as_json(e):
        return jsonify(error=e.description), e.code

    @app.before_request
    def require_json():
        # Bloque les formulaires envoyés depuis un autre site (CSRF).
        if request.method in ("POST", "PUT", "DELETE") and not request.is_json:
            abort(400, "JSON attendu")

    def body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            abort(400, "JSON invalide")
        return data

    def logged(view):
        @functools.wraps(view)
        def wrapper(*args, **kwargs):
            rows = db.run("SELECT * FROM users WHERE id=?", session.get("uid"))
            if not rows:
                abort(401, "Connectez-vous")
            return view(rows[0], *args, **kwargs)
        return wrapper

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/api/meta")
    def meta():
        return jsonify(questions=[{k: q[k] for k in ("id", "label", "text", "kind")} for q in catalog.questions],
                       strategies=STRATEGY_NAMES, courses=len(catalog), llm=llm.status())

    @app.get("/api/courses")
    @logged
    def courses(user):
        term = request.args.get("q", "").strip().lower()
        hits = [c for c in catalog.courses if term and (c["id"].lower().startswith(term) or term in c["name"].lower())]
        return jsonify([{"id": c["id"], "name": c["name"]} for c in hits[:20]])

    # ---------- comptes ----------
    def public(user):
        return {"username": user["username"], "profile": loads(user["profile"])}

    @app.post("/api/register")
    def register():
        d = body()
        name, password = str(d.get("username", "")).strip(), str(d.get("password", ""))
        if not 3 <= len(name) <= 30 or len(password) < 6:
            abort(400, "Nom : 3 à 30 caractères ; mot de passe : 6 minimum")
        if db.run("SELECT 1 FROM users WHERE username=?", name):
            abort(400, "Ce nom est déjà pris")
        session["uid"] = db.run("INSERT INTO users(username, password) VALUES(?,?)", name, generate_password_hash(password))
        return jsonify(username=name, profile={})

    @app.post("/api/login")
    def login():
        d = body()
        rows = db.run("SELECT * FROM users WHERE username=?", str(d.get("username", "")).strip())
        if not rows or not check_password_hash(rows[0]["password"], str(d.get("password", ""))):
            abort(401, "Nom ou mot de passe incorrect")
        session.clear()
        session["uid"] = rows[0]["id"]
        return jsonify(public(rows[0]))

    @app.post("/api/logout")
    def logout():
        session.clear()
        return jsonify(ok=True)

    @app.get("/api/me")
    @logged
    def me(user):
        return jsonify(public(user))

    @app.put("/api/profile")
    @logged
    def profile(user):
        p = clean_profile(body(), catalog)
        db.run("UPDATE users SET profile=? WHERE id=?", dumps(p), user["id"])
        return jsonify(p)

    @app.delete("/api/account")
    @logged
    def delete_account(user):
        db.run("DELETE FROM users WHERE id=?", user["id"])
        session.clear()
        return jsonify(ok=True)

    # ---------- conversation ----------
    def belief(state):
        s = engine.Session(catalog, state["profile"])
        for qid, value, counted in state["answers"]:
            s.answer(qid, value, counted)
        return s

    def say(state, text, role="assistant", **extra):
        state["messages"].append({"role": role, "text": text, **extra})

    def cards(s, state):
        answers = [(a[0], a[1]) for a in state["answers"]]
        out = []
        for i, p in s.recommend(5):
            c = catalog.courses[i]
            out.append({**{k: c[k] for k in ("id", "name", "description", "level", "terms", "prereqs", "hours", "rating")},
                        "probability": p, **engine.explain(catalog, i, answers)})
        return out

    def recommend(s, state):
        state["pending"], state["done"] = None, True
        say(state, f"Voici mes 5 recommandations après {s.n_questions} question(s).", courses=cards(s, state))

    def advance(s, state):
        """Choisit la prochaine question avec la stratégie, ou recommande."""
        if s.should_stop(state["max_questions"], state["threshold"]):
            return recommend(s, state)
        rng = np.random.default_rng([state["seed"], len(state["answers"])])
        q = s.next_question(state["strategy"], rng)
        if q is None:
            return recommend(s, state)
        state["pending"] = q["id"]
        say(state, llm.rephrase(q["text"]) or q["text"], question=q["id"])

    def inspect(state):
        """Coulisses : incertitude, masse du top-5 et meilleures questions candidates."""
        s = belief(state)
        remaining = [j for j in range(len(catalog.questions)) if j not in s.asked]
        candidates = []
        if remaining and state["strategy"] != "random":
            scores = engine.question_scores(s.p, catalog.F[:, remaining], state["strategy"])
            for k in np.argsort(-scores)[:5]:
                j = remaining[k]
                p_yes = float(s.p @ engine.likelihood_yes(catalog.F[:, j]))
                candidates.append({"label": catalog.questions[j]["label"], "score": float(scores[k]), "p_yes": p_yes})
        return {"entropy": float(engine.entropy(s.p)), "top5_mass": float(engine.top_mass(s.p)),
                "questions": s.n_questions, "candidates": candidates,
                "top": [{"name": catalog.courses[i]["name"], "id": catalog.courses[i]["id"], "p": p} for i, p in s.recommend(5)]}

    def load(user, cid):
        rows = db.run("SELECT state FROM conversations WHERE id=? AND user_id=?", cid, user["id"])
        if not rows:
            abort(404, "Conversation introuvable")
        return loads(rows[0]["state"])

    def reply(cid, state):
        return jsonify(id=cid, state=state, inspect=inspect(state))

    def save(cid, state):
        db.run("UPDATE conversations SET state=? WHERE id=?", dumps(state), cid)
        return reply(cid, state)

    @app.post("/api/conversations")
    @logged
    def start(user):
        d = body()
        strategy = d.get("strategy", "eig")
        if strategy not in engine.STRATEGIES:
            abort(400, "Stratégie inconnue")
        state = {"strategy": strategy, "profile": loads(user["profile"]), "answers": [], "messages": [],
                 "pending": None, "done": False, "seed": secrets.randbelow(10**6),
                 "max_questions": number(d, "max_questions", 10, 1, 30), "threshold": number(d, "threshold", 0.6, 0.05, 1.01)}
        say(state, f"Bonjour {user['username']} ! Décrivez en quelques mots le cours que vous cherchez, "
                   "ou répondez simplement à mes questions.")
        advance(belief(state), state)
        cid = db.run("INSERT INTO conversations(user_id, state) VALUES(?,?)", user["id"], dumps(state))
        return reply(cid, state)

    @app.get("/api/conversations")
    @logged
    def history(user):
        out = []
        for r in db.run("SELECT * FROM conversations WHERE user_id=? ORDER BY id DESC", user["id"]):
            st = loads(r["state"])
            first = next((m["text"] for m in st["messages"] if m["role"] == "user"), "Nouvelle conversation")
            out.append({"id": r["id"], "created": r["created"], "title": first[:60],
                        "strategy": STRATEGY_NAMES[st["strategy"]], "questions": sum(a[2] for a in st["answers"]),
                        "done": st["done"]})
        return jsonify(out)

    @app.get("/api/conversations/<int:cid>")
    @logged
    def show(user, cid):
        return reply(cid, load(user, cid))

    @app.delete("/api/conversations/<int:cid>")
    @logged
    def remove(user, cid):
        db.run("DELETE FROM conversations WHERE id=? AND user_id=?", cid, user["id"])
        return jsonify(ok=True)

    @app.post("/api/conversations/<int:cid>/message")
    @logged
    def message(user, cid):
        state, d = load(user, cid), body()
        action, text = d.get("action"), str(d.get("text", "")).strip()[:500]
        pending = state["pending"]

        if action == "recommend":
            say(state, "Montrez-moi les recommandations.", "user")
            recommend(belief(state), state)
            return save(cid, state)
        if action == "more":
            say(state, "Posez-moi d'autres questions.", "user")
            state.update(done=False, max_questions=sum(a[2] for a in state["answers"]) + 3, threshold=1.01)
            advance(belief(state), state)
            return save(cid, state)

        if not text:
            abort(400, "Message vide")
        say(state, text, "user")
        value = nlu.parse_answer(text) if pending else None
        prefs = nlu.extract_preferences(text, catalog.questions)
        # « J'aime bien la robotique » parle de la robotique, pas de la question en cours.
        if prefs and pending not in prefs and not nlu.starts_with_yes_no(text):
            value = None
        if value is None:
            found = llm.understand(text, catalog.questions[catalog.qindex[pending]]["text"] if pending else None,
                                   catalog.questions)
            if found:
                value, prefs = found["answer"], {**prefs, **found["preferences"]}

        known = {a[0] for a in state["answers"]}
        if pending and pending in prefs:
            value = value or prefs[pending]
        if pending and value:
            state["answers"].append([pending, value, True])
            known.add(pending)
        # Informations données spontanément : prises en compte, sans compter comme questions posées.
        extra = {k: v for k, v in prefs.items() if k not in known}
        state["answers"] += [[k, v, False] for k, v in extra.items()]

        if not value and not extra:
            if pending:
                say(state, "Je n'ai pas compris. Répondez par oui, non ou « peu importe ».", question=pending)
            else:
                say(state, "Utilisez « D'autres questions » ou commencez une nouvelle conversation.")
            return save(cid, state)
        if extra:
            names = ", ".join(f"{catalog.questions[catalog.qindex[k]]['label']} ({'oui' if v == 'yes' else 'non'})"
                              for k, v in extra.items())
            say(state, f"C'est noté : {names}.")
        state["done"] = False
        advance(belief(state), state)
        return save(cid, state)

    # ---------- profils simulés ----------
    def clean_sim(d):
        prefs = d.get("preferences") or {}
        if not isinstance(prefs, dict):
            abort(400, "Préférences invalides")
        return {"name": str(d.get("name") or "").strip()[:40] or "Profil", **clean_profile(d, catalog),
                "preferences": {k: v for k, v in prefs.items() if k in catalog.qindex and v in engine.ANSWERS},
                "target": d.get("target") if d.get("target") in catalog.index else ""}

    def sims(user):
        return [{"id": r["id"], **loads(r["data"])} for r in
                db.run("SELECT * FROM sim_profiles WHERE user_id=? ORDER BY id", user["id"])]

    def sim_params(d):
        return dict(seed=number(d, "seed", 42, 0, 10**9), max_questions=number(d, "max_questions", 10, 1, 30),
                    threshold=number(d, "threshold", 0.6, 0.05, 1.01), noise=number(d, "noise", 0.05, 0.0, 0.5),
                    skip=number(d, "skip", 0.05, 0.0, 0.5))

    @app.get("/api/sim-profiles")
    @logged
    def sim_list(user):
        return jsonify(sims(user))

    @app.post("/api/sim-profiles")
    @logged
    def sim_create(user):
        p = clean_sim(body())
        pid = db.run("INSERT INTO sim_profiles(user_id, data) VALUES(?,?)", user["id"], dumps(p))
        return jsonify(id=pid, **p)

    @app.delete("/api/sim-profiles/<int:pid>")
    @logged
    def sim_delete(user, pid):
        db.run("DELETE FROM sim_profiles WHERE id=? AND user_id=?", pid, user["id"])
        return jsonify(ok=True)

    @app.post("/api/sim-profiles/<int:pid>/run")
    @logged
    def sim_run(user, pid):
        p = next((p for p in sims(user) if p["id"] == pid), None) or abort(404, "Profil introuvable")
        params = sim_params(body())
        target = simulate.choose_target(catalog, p, params["seed"])
        return jsonify([simulate.run(catalog, p, s, target=target, **params) for s in engine.STRATEGIES])

    @app.post("/api/evaluate")
    @logged
    def evaluate(user):
        d = body()
        params = sim_params(d)
        if d.get("source") == "mine":
            profiles = sims(user) or abort(400, "Créez d'abord des profils simulés")
        else:
            profiles = simulate.random_profiles(catalog, number(d, "n", 100, 5, 500), params["seed"])
        return jsonify(n=len(profiles), params=params, results=simulate.evaluate(catalog, profiles, **params))

    return app
