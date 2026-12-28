"""API Flask. Le moteur est sans état : la croyance est recalculée à partir des réponses enregistrées."""
import functools, os, secrets
from dataclasses import replace
from pathlib import Path
import numpy as np
from flask import Flask, abort, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from recsys import engine, policy, simulate, stopping
from recsys.catalog import Catalog
from . import interpreter, llm, nlu, openq, words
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
    lexicon = words.Lexicon(catalog)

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

    research = os.getenv("CRS_RESEARCH", "1") != "0"

    def researcher(view):
        """Tableau de recherche (stratégies, réglages). CRS_RESEARCH=0 le désactive."""
        @functools.wraps(view)
        def wrapper(*args, **kwargs):
            if not research:
                abort(404, "Tableau de recherche désactivé")
            return view(*args, **kwargs)
        return logged(wrapper)

    @app.get("/research")
    def research_page():
        if not research:
            abort(404, "Tableau de recherche désactivé")
        return app.send_static_file("research.html")

    @app.get("/api/meta")
    def meta():
        return jsonify(questions=[{k: q[k] for k in ("id", "label", "text", "kind")} for q in catalog.questions
                                  if not q.get("parent")],    # les sous-thèmes ne sont pas proposés à l'inscription
                       courses=len(catalog), llm=llm.status()["enabled"])

    @app.get("/api/research/meta")
    @researcher
    def research_meta(user):
        return jsonify(strategies=STRATEGY_NAMES, llm=llm.status(), config=policy.dialogue_config(),
                       nlu_mode=nlu_mode())

    @app.get("/api/research/results")
    @researcher
    def research_results(user):
        """Résultats pré-calculés par les scripts (jamais saisis à la main)."""
        out = {}
        for name in ("experiment", "nlu_rules", "nlu_llm"):
            path = ROOT / "results" / f"{name}.json"
            out[name] = loads(path.read_text(encoding="utf-8")) if path.exists() else None
        return jsonify(out)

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
        profile = clean_profile(d, catalog)       # intérêts et niveau choisis à l'inscription (facultatifs)
        session.clear()
        session["uid"] = db.run("INSERT INTO users(username, password, profile) VALUES(?,?,?)", name,
                                generate_password_hash(password), dumps(profile))
        return jsonify(username=name, profile=profile)

    @app.post("/api/login")
    def login():
        d = body()
        rows = db.run("SELECT * FROM users WHERE username=?", str(d.get("username", "")).strip())
        if not rows:
            abort(401, "Aucun compte à ce nom. Vérifiez l'orthographe, ou créez un compte.")
        if not check_password_hash(rows[0]["password"], str(d.get("password", ""))):
            abort(401, "Mot de passe incorrect.")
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
    def nlu_mode():
        mode = os.getenv("CRS_NLU", "hybrid")
        return mode if mode in ("rules", "llm", "hybrid") else "hybrid"

    def settings(state):
        """Politique et arrêt figés au début de la conversation (compatible avec les anciennes)."""
        cfg = policy.dialogue_config()
        name = state.get("policy") or state.get("strategy") or cfg["policy"]
        stop = state.get("stop") or {**cfg["stopping"], "max_questions": state.get("max_questions", cfg["stopping"]["max_questions"])}
        return name, stopping.StoppingConfig(**stop)

    def belief(state):
        s = engine.Session(catalog, state["profile"])
        for qid, value, counted, *rest in state["answers"]:
            s.answer(qid, value, counted, rest[0] if rest else 1.0)
        for word in state.get("words", []):          # mots du catalogue cités librement
            s.p = engine.update(s.p, lexicon.column(word), "yes")
        return s

    def acknowledgement(effects):
        """Reformule ce qui a été compris, pour que l'utilisateur voie comment sa réponse est lue."""
        groups = {("topic", "yes"): [], ("topic", "no"): [], ("attribute", "yes"): [], ("attribute", "no"): []}
        for qid, (value, w) in effects.items():
            if w < 0.5:
                continue
            q = catalog.questions[catalog.qindex[qid]]
            label = q["label"] if q["kind"] == "topic" else q["label"].lower()
            groups[(q["kind"], value)].append(label + (" (plutôt)" if w < 0.7 and value == "yes" else ""))
        parts = []
        if groups["topic", "yes"]: parts.append("vous êtes attiré par " + ", ".join(groups["topic", "yes"]))
        if groups["topic", "no"]: parts.append("vous écartez " + ", ".join(groups["topic", "no"]))
        if groups["attribute", "yes"]: parts.append("vous recherchez : " + ", ".join(groups["attribute", "yes"]))
        if groups["attribute", "no"]: parts.append("vous ne recherchez pas : " + ", ".join(groups["attribute", "no"]))
        return "C'est compris : " + " ; ".join(parts) + "." if parts else ""

    def say(state, text, role="assistant", **extra):
        state["messages"].append({"role": role, "text": text, **extra})

    def cards(s, state):
        answers = [(a[0], a[1]) for a in state["answers"]]
        out = []
        for i, _ in s.recommend(5):
            c = catalog.courses[i]
            out.append({**{k: c[k] for k in ("id", "name", "description", "level", "terms", "prereqs", "hours", "rating")},
                        **engine.explain(catalog, i, answers, state["profile"])})
        return out

    def recommend(s, state, reason):
        state.update(pending=None, done=True, stop_reason=reason)
        intro = {"budget": "J'ai posé toutes les questions prévues.", "user": "Très bien.",
                 "exhausted": "Je n'ai plus de question utile."}.get(reason, "Je pense en savoir assez.")
        say(state, f"{intro} Voici les 5 cours que je vous recommande.", courses=cards(s, state))

    def domain_config():
        return {**policy.DOMAIN_DEFAULTS, **policy.dialogue_config().get("domain", {})}

    def tastes(state):
        """Thèmes approuvés (du plus ancien au plus récent) et refusés, d'après le profil et les réponses."""
        liked, rejected = list(state["profile"].get("interests", [])), set()
        for qid, value, _, *rest in state["answers"]:
            if (rest[0] if rest else 1.0) < 0.5 or catalog.questions[catalog.qindex[qid]]["kind"] != "topic":
                continue
            if value == "yes":
                liked = [t for t in liked if t != qid] + [qid]
                rejected.discard(qid)
            elif value == "no":
                rejected.add(qid)
        return [t for t in liked if t not in rejected], rejected

    def next_questions(s, state, name):
        """Classement des questions pour cet utilisateur : dépend de son profil et de chacune de ses réponses."""
        cfg = domain_config()
        liked, rejected = tastes(state)
        # Un thème déjà proposé et non choisi n'est pas reproposé (même après « peu importe »).
        seen = s.asked | {catalog.qindex[t] for t in state.get("shown", []) if t not in liked}
        return policy.adaptive_order(
            s.p, catalog.F, catalog.questions, seen, name,
            posed={m["question"] for m in state["messages"] if m.get("question")}, liked=liked, rejected=rejected,
            level=state["profile"].get("level", ""), rng=np.random.default_rng([state["seed"], len(state["answers"])]),
            domain_questions=cfg["domain_questions"], max_attributes=cfg["max_attributes"])

    def reason_for(s, state, j):
        """Montre le lien entre la question et ce que l'utilisateur vient de dire."""
        q = catalog.questions[j]
        for topic in reversed(tastes(state)[0]):
            if j in policy.candidates_for(topic, catalog.questions):
                return f"Vous avez indiqué {catalog.questions[catalog.qindex[topic]]['label']} : cette question précise ce qui vous y attire."
        share = float(s.p @ catalog.F[:, j])
        return openq.why(share) if share >= 0.05 else "Cette question affine le classement de vos cours."

    def ask(s, state):
        """La politique d'Active Learning choisit ; ce module ne fait que la formuler de façon ouverte."""
        name, _ = settings(state)
        order = next_questions(s, state, name)
        if not order:
            return recommend(s, state, "exhausted")
        j = order[0]
        q = catalog.questions[j]
        # Pour un thème, on propose aussi les deux meilleurs thèmes suivants : la réponse libre départage les trois.
        # Les thèmes comparés viennent en priorité du même domaine (ex. trois branches de la finance).
        others = [catalog.questions[k] for k in order[1:] if catalog.questions[k]["kind"] == "topic"]
        others.sort(key=lambda o: o.get("parent") != q.get("parent"))   # tri stable : le classement reste
        options = [o["id"] for o in others][:2] if q["kind"] == "topic" else []
        state["pending"], state["options"] = q["id"], options
        state["shown"] = state.get("shown", []) + [q["id"]] + options
        text = openq.question_text(q, [catalog.qindex[o] for o in options], catalog.questions)
        last = next((m["text"] for m in reversed(state["messages"]) if m["role"] == "user"), "")
        keep = [nlu.norm(openq.short(catalog.questions[k]["label"])).split()[-1] for k in [j] + [catalog.qindex[o] for o in options]] \
            if q["kind"] == "topic" else []
        say(state, (llm.rephrase(text, last, keep) if os.getenv("CRS_REPHRASE", "1") != "0" else None) or text, question=q["id"],
            why=reason_for(s, state, j),
            suggestions=openq.suggestions(q, [catalog.qindex[o] for o in options], catalog.questions))

    def explain_word(state, text, question, options):
        """« C'est quoi X ? » : de vrais cours du catalogue en exemple, puis la même question (non comptée)."""
        rest = words.HELP.sub(" ", nlu.norm(text))
        topics = list(nlu.extract_graded(rest, catalog.questions))
        found = [(catalog.questions[catalog.qindex[t]]["label"], catalog.F[:, catalog.qindex[t]]) for t in topics[:2]]
        if not found:
            found = [(w, lexicon.column(w)) for w, _ in lexicon.lookup(rest)[0][:2]]
        if not found and question["kind"] == "topic":      # « je ne comprends pas » : un exemple par choix
            found = [(catalog.questions[catalog.qindex[t]]["label"], catalog.F[:, catalog.qindex[t]])
                     for t in [question["id"]] + options]
        lines = [f"Pour « {label} », le catalogue du MIT propose par exemple : " + " ; ".join(lexicon.examples(col, 2)) + "."
                 for label, col in found if lexicon.examples(col, 2)]
        if not lines:
            unknown = lexicon.lookup(rest)[1]
            lines = [f"Je ne trouve pas « {unknown[0]} » dans le catalogue." if unknown else
                     "Je reformule, avec vos choix possibles en suggestions."]
        idx = [catalog.qindex[o] for o in options]
        say(state, " ".join(lines) + " " + openq.question_text(question, idx, catalog.questions),
            question=question["id"], suggestions=openq.suggestions(question, idx, catalog.questions))

    def advance(s, state):
        """Arrêt : budget atteint, ou la meilleure question restante ne changerait presque plus le top-5."""
        cfg, (name, stop) = domain_config(), settings(state)
        stop = replace(stop, rule="fixed", max_questions=min(stop.max_questions, cfg["max_questions"]))
        reason = stopping.decide(s.history, stop)
        if not reason and s.n_questions >= cfg["min_questions"] and name != "random":
            order = next_questions(s, state, name)
            if order and policy.expected_change(s.p, catalog.F[:, order[0]]) < cfg["stop_gain"]:
                reason = "low_value"
        return recommend(s, state, reason) if reason else ask(s, state)

    def can_refine(state):
        """« Affiner » n'est proposé que s'il reste du budget."""
        if not state.get("done"):
            return False
        belief_now = belief(state)
        return belief_now.n_questions < settings(state)[1].max_questions and \
            bool(next_questions(belief_now, state, settings(state)[0]))

    def understood(state):
        """Ce que le système a retenu de l'utilisateur (visible : il peut voir comment ses réponses sont lues)."""
        p, out = state["profile"], []
        for tid in p.get("interests", []):
            out.append({"text": short_label(tid), "value": "yes", "weight": 1.0})
        for tid in p.get("skills", []):
            out.append({"text": "Compétence : " + short_label(tid), "value": "yes", "weight": 1.0})
        if p.get("level"):
            out.append({"text": "Niveau " + ("master / doctorat" if p["level"] == "G" else "licence"), "value": "yes", "weight": 1.0})
        seen = {tid for tid in p.get("interests", []) + p.get("skills", [])}
        for qid, value, _, *rest in state["answers"]:
            w = rest[0] if rest else 1.0
            floor = 0.25 if catalog.questions[catalog.qindex[qid]]["kind"] == "attribute" else 0.5
            if value in ("yes", "no") and w >= floor and qid not in seen and not (qid == "level_grad" and p.get("level")):
                seen.add(qid)
                out.append({"text": short_label(qid), "value": value, "weight": w})
        return out

    def short_label(qid):
        label = catalog.questions[catalog.qindex[qid]]["label"]
        return label[:1].upper() + label[1:]

    def public_state(state):
        last = next((m for m in reversed(state["messages"]) if m.get("suggestions")), None)
        return {"messages": state["messages"], "pending": state["pending"], "done": state["done"],
                "describing": state.get("stage") == "describe", "can_refine": can_refine(state),
                "suggestions": last["suggestions"] if last and state["pending"] else [],
                "understood": understood(state)}

    def load(user, cid):
        rows = db.run("SELECT state FROM conversations WHERE id=? AND user_id=?", cid, user["id"])
        if not rows:
            abort(404, "Conversation introuvable")
        return loads(rows[0]["state"])

    def reply(cid, state):
        return jsonify(id=cid, state=public_state(state))

    def save(cid, state):
        db.run("UPDATE conversations SET state=? WHERE id=?", dumps(state), cid)
        return reply(cid, state)

    @app.post("/api/conversations")
    @logged
    def start(user):
        body()
        cfg = policy.dialogue_config()
        state = {"policy": cfg["policy"], "stop": cfg["stopping"], "profile": loads(user["profile"]), "answers": [],
                 "messages": [], "pending": None, "done": False, "stage": "describe", "clarified": [], "nlu": [],
                 "seed": secrets.randbelow(10**6)}
        say(state, f"Bonjour {user['username']} ! Parlez-moi librement de ce que vous cherchez : vos intérêts, "
                   "vos compétences, votre niveau, vos objectifs. Je m'appuierai sur chacune de vos réponses pour "
                   "choisir la question suivante.")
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
                        "questions": sum(a[2] for a in st["answers"]), "done": st["done"]})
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

    def describe(state, text):
        """Premier message libre : alimente le profil de cette conversation (aucune question comptée)."""
        found = nlu.extract_profile(text, catalog.questions)
        if nlu_mode() != "rules":
            out = llm.understand(text, None, catalog.questions)
            if out:
                for qid, value in out["preferences"].items():
                    q = catalog.questions[catalog.qindex[qid]]
                    if qid in found["skills"]:
                        continue
                    if q["kind"] == "topic" and value == "yes":
                        found["interests"].append(qid)
                    else:
                        found["preferences"][qid] = value
        p = dict(state["profile"])
        p["interests"] = list(dict.fromkeys(p.get("interests", []) + found["interests"]))
        p["skills"] = list(dict.fromkeys(p.get("skills", []) + found["skills"]))
        p["level"] = found["level"] or p.get("level", "")
        p["goals"] = (p.get("goals", "") + " " + text).strip()[:500]
        state["profile"] = p
        state["answers"] += [[k, v, False] for k, v in found["preferences"].items()]
        state["stage"] = "questions"

    @app.post("/api/conversations/<int:cid>/message")
    @logged
    def message(user, cid):
        state, d = load(user, cid), body()
        action, text = d.get("action"), str(d.get("text", "")).strip()[:500]
        pending = state["pending"]

        if action == "recommend":
            say(state, "Montrez-moi les recommandations.", "user")
            state["stage"] = "questions"
            recommend(belief(state), state, "user")
            return save(cid, state)
        if action == "refine":
            if not can_refine(state):
                abort(400, "Le nombre maximal de questions est atteint")
            say(state, "Affinons encore.", "user")
            state["done"] = False
            ask(belief(state), state)
            return save(cid, state)
        if action == "skip_description" and state.get("stage") == "describe":
            state["stage"] = "questions"
            advance(belief(state), state)
            return save(cid, state)

        if not text:
            abort(400, "Message vide")
        say(state, text, "user")
        if state.get("stage") == "describe":
            describe(state, text)
            advance(belief(state), state)
            return save(cid, state)
        if not pending:
            say(state, "Vous pouvez affiner la recherche ou commencer une nouvelle conversation.")
            return save(cid, state)

        question = catalog.questions[catalog.qindex[pending]]
        legacy = "options" not in state                       # conversation commencée avec l'ancienne version
        options = state.get("options", [])
        if words.HELP.search(nlu.norm(text)):
            explain_word(state, text, question, options)
            return save(cid, state)
        out = interpreter.interpret(text, question, options, catalog.questions, state["messages"][:-1], nlu_mode(), legacy)
        main, effects = out["main"], out["effects"]
        state.setdefault("nlu", []).append({"text": text, "question": pending, "answer": main, "source": out["source"],
                                            "effects": {k: list(v) for k, v in effects.items()}})
        known = {a[0] for a in state["answers"]}

        if main is None and not effects:
            known_words, unknown = lexicon.lookup(text)
            fresh = [(w, n) for w, n in known_words if w not in state.get("words", [])]
            if fresh:                                   # hors des thèmes prévus, mais présent dans le catalogue
                state["words"] = state.get("words", []) + [w for w, _ in fresh]
                say(state, "C'est noté : " + " ".join(
                    f"« {w} » apparaît dans {n} cours du MIT, par exemple {lexicon.examples(lexicon.column(w), 1)[0]}."
                    for w, n in fresh[:2]))
                advance(belief(state), state)
                return save(cid, state)
            if unknown and pending not in state.setdefault("clarified", []):
                state["clarified"].append(pending)
                idx = [catalog.qindex[o] for o in options]
                say(state, f"Je ne connais pas « {unknown[0]} » : ce mot n'apparaît dans aucun cours du catalogue. "
                           "Pouvez-vous le dire autrement (le terme anglais aide, les cours sont décrits en anglais) ? "
                           + openq.question_text(question, idx, catalog.questions),
                    question=pending, suggestions=openq.suggestions(question, idx, catalog.questions))
                return save(cid, state)
            if pending not in state.setdefault("clarified", []):      # une seule demande de précision
                state["clarified"].append(pending)
                idx = [catalog.qindex[o] for o in options]
                say(state, "Je veux être sûr de comprendre. " + openq.question_text(question, idx, catalog.questions) +
                           " Dites-le avec vos propres mots, ou « peu importe » si vous n'avez pas de préférence.",
                    question=pending, suggestions=openq.suggestions(question, idx, catalog.questions))
                return save(cid, state)
            main = "skip"                                             # on n'insiste pas
        # La question posée compte pour une question ; tout le reste (thèmes comparés, infos spontanées) est gratuit.
        # Si l'utilisateur a répondu « à côté » en donnant d'autres informations, la question n'est pas comptée :
        # on exploite ce qu'il a dit, et la politique redécidera de la suite.
        counted = main is not None
        main = main or "skip"
        def factor(qid, value):
            if catalog.questions[catalog.qindex[qid]]["kind"] == "attribute":
                return domain_config()["attribute_weight"]
            return domain_config()["taste_weight"] if value == "yes" else 1.0
        weight = effects.get(pending, (main, 1.0))[1] * factor(pending, main)
        state["answers"].append([pending, main, counted, weight])
        state["answers"] += [[k, v, False, w * factor(k, v)] for k, (v, w) in effects.items() if k != pending and k not in known]
        if acknowledgement(effects):
            say(state, acknowledgement(effects))
        advance(belief(state), state)
        return save(cid, state)

    @app.get("/api/research/conversations/<int:cid>")
    @researcher
    def inspect(user, cid):
        """Coulisses d'une conversation : réservé au tableau de recherche."""
        state = load(user, cid)
        s, (name, stop) = belief(state), settings(state)
        remaining = [j for j in range(len(catalog.questions)) if j not in s.asked]
        candidates = []
        if remaining and name != "random":
            order = next_questions(s, state, name)[:5]
            scores = policy.question_scores(s.p, catalog.F[:, order], name) if order else []
            for k, j in enumerate(order):
                candidates.append({"label": catalog.questions[j]["label"], "score": float(scores[k]),
                                   "p_yes": float(s.p @ engine.likelihood_yes(catalog.F[:, j]))})
        return jsonify(policy=STRATEGY_NAMES[name], stopping=stop.to_dict(), stop_reason=state.get("stop_reason"),
                       questions=s.n_questions, entropy=float(engine.entropy(s.p)), candidates=candidates,
                       history=[{"mass": h["mass"], "change": h["change"]} for h in s.history],
                       interpretations=state.get("nlu", []),
                       top=[{"id": catalog.courses[i]["id"], "name": catalog.courses[i]["name"], "p": p} for i, p in s.recommend(5)])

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
        """Paramètres d'une expérience : (graine, règle d'arrêt, bruit, simulateur)."""
        budget = number(d, "max_questions", 10, 1, 30)
        rule = policy.dialogue_config()["stopping"] if d.get("adaptive") else {}
        simulator = d.get("simulator", "semantic")
        if simulator not in simulate.SIMULATORS:
            abort(400, "Simulateur inconnu")
        return dict(seed=number(d, "seed", 42, 0, 10**9), config=stopping.StoppingConfig(**{**rule, "max_questions": budget}),
                    noise=number(d, "noise", 0.05, 0.0, 0.5), skip=number(d, "skip", 0.05, 0.0, 0.5), simulator=simulator)

    @app.get("/api/sim-profiles")
    @researcher
    def sim_list(user):
        return jsonify(sims(user))

    @app.post("/api/sim-profiles")
    @researcher
    def sim_create(user):
        p = clean_sim(body())
        pid = db.run("INSERT INTO sim_profiles(user_id, data) VALUES(?,?)", user["id"], dumps(p))
        return jsonify(id=pid, **p)

    @app.delete("/api/sim-profiles/<int:pid>")
    @researcher
    def sim_delete(user, pid):
        db.run("DELETE FROM sim_profiles WHERE id=? AND user_id=?", pid, user["id"])
        return jsonify(ok=True)

    @app.post("/api/sim-profiles/<int:pid>/run")
    @researcher
    def sim_run(user, pid):
        p = next((p for p in sims(user) if p["id"] == pid), None) or abort(404, "Profil introuvable")
        params = sim_params(body())
        target = simulate.choose_target(catalog, p, params["seed"])
        return jsonify([simulate.run(catalog, p, s, target=target, **params) for s in policy.STRATEGIES])

    @app.post("/api/evaluate")
    @researcher
    def evaluate(user):
        d = body()
        params = sim_params(d)
        if d.get("source") == "mine":
            profiles = sims(user) or abort(400, "Créez d'abord des profils simulés")
        else:
            profiles = simulate.random_profiles(catalog, number(d, "n", 100, 5, 500), params["seed"], params["simulator"])
        return jsonify(n=len(profiles), seed=params["seed"], results=simulate.evaluate(catalog, profiles, **params))

    return app
