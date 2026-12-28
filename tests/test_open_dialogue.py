"""Dialogue en langage libre : réponses graduées, questions ouvertes, déduction des préférences."""
import json
import numpy as np
import pytest
from recsys import engine, policy
from recsys.catalog import Catalog
from webapp import nlu, openq, interpreter
from webapp.server import create_app

@pytest.fixture(scope="module")
def catalog():
    return Catalog()

@pytest.fixture
def app(tmp_path, catalog, monkeypatch):
    for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "LLM_PROVIDER", "LLM_MODEL"):
        monkeypatch.delenv(k, raising=False)
    return create_app(tmp_path, catalog)

def user(app, name="alice", **extra):
    c = app.test_client()
    assert c.post("/api/register", json={"username": name, "password": "secret1", **extra}).status_code == 200
    return c

def chat(c, text="Je suis en master, j'aime l'IA"):
    cid = c.post("/api/conversations", json={}).get_json()["id"]
    return cid, say(c, cid, text)

def say(c, cid, text):
    r = c.post(f"/api/conversations/{cid}/message", json={"text": text})
    assert r.status_code == 200, r.get_json()
    return r.get_json()

def pending(catalog, r):
    return catalog.questions[catalog.qindex[r["state"]["pending"]]]

# ---------- moteur ----------
def test_weighted_update_is_between_no_update_and_full_update(catalog):
    p = engine.prior(catalog)
    col = catalog.F[:, catalog.qindex["robotics"]]
    full, half = engine.update(p, col, "yes"), engine.update(p, col, "yes", weight=0.5)
    zero = engine.update(p, col, "yes", weight=0)
    assert np.allclose(zero, p) and np.allclose(engine.update(p, col, "yes", weight=1.0), full)
    mass = lambda q: q[col >= 0.5].sum()
    assert mass(p) < mass(half) < mass(full)

def test_rank_questions_agrees_with_select_question(catalog):
    p = engine.prior(catalog)
    for strategy in ("uncertainty", "eig", "eri"):
        assert policy.rank_questions(p, catalog.F, set(), strategy)[0] == policy.select_question(p, catalog.F, set(), strategy)
    order = policy.rank_questions(p, catalog.F, {0, 1}, "random", np.random.default_rng(0))
    assert sorted(order) == list(range(2, catalog.F.shape[1]))

# ---------- compréhension ----------
def test_strength_changes_with_words(catalog):
    a = nlu.extract_graded("j'adore la robotique", catalog.questions)["robotics"]
    b = nlu.extract_graded("un peu la robotique", catalog.questions)["robotics"]
    assert a == ("yes", 1.0) and b == ("yes", 0.6)

def test_typo_negation_and_j_ai(catalog):
    g = nlu.extract_graded("la robtique oui, mais pas de finance et de marketing", catalog.questions)
    assert g["robotics"][0] == "yes" and g["finance"][0] == g["marketing"][0] == "no"
    assert nlu.extract_graded("j'ai déjà des bases", catalog.questions) == {}
    assert "ai" in nlu.extract_graded("j'aime l'IA", catalog.questions)

def test_attribute_poles(catalog):
    q = lambda i: catalog.questions[catalog.qindex[i]]
    assert openq.parse_attribute("plutôt un projet concret", q("project"))[0] == "yes"
    assert openq.parse_attribute("des examens classiques", q("project"))[0] == "no"
    assert openq.parse_attribute("pas de projet, des examens", q("project"))[0] == "no"
    assert openq.parse_attribute("ça dépend", q("project"))[0] == "skip"
    assert openq.parse_attribute("hmm", q("project"))[0] is None
    main, eff = openq.parse_attribute("le printemps", q("fall"))
    assert main == "no" and eff["spring"][0] == "yes" and eff["fall"][0] == "no"

def test_topic_choice_is_weighted(catalog):
    q = lambda i: catalog.questions[catalog.qindex[i]]
    main, eff = openq.parse_topics("surtout la robotique", q("ai"), ["robotics", "health"], catalog.questions)
    assert eff["robotics"] == ("yes", 1.0) and eff["ai"] == ("no", openq.SOFT_NO) and eff["health"] == ("no", openq.SOFT_NO)
    main, eff = openq.parse_topics("aucun de ces thèmes", q("ai"), ["robotics", "health"], catalog.questions)
    assert main == "no" and all(v[0] == "no" for v in eff.values())
    assert openq.parse_topics("peu importe", q("ai"), ["robotics"], catalog.questions) == ("skip", {})
    assert openq.parse_topics("hmm", q("ai"), ["robotics"], catalog.questions)[0] is None

def test_off_topic_reply_still_gives_information(catalog):
    q = catalog.questions[catalog.qindex["project"]]
    out = interpreter.interpret("plutôt la santé, et un cours exigeant", q, [], catalog.questions, mode="rules")
    assert out["main"] is None
    assert out["effects"]["health"][0] == "yes" and out["effects"]["light"][0] == "no"

# ---------- application ----------
def test_no_yes_no_buttons_and_questions_are_open(app, catalog):
    c = user(app)
    js = c.get("/static/app.js").text
    assert '"Oui"' not in js and '"Non"' not in js and "text: \"oui\"" not in js
    cid, r = chat(c)
    q = pending(catalog, r)
    text = [m for m in r["state"]["messages"] if m.get("question")][-1]["text"]
    assert " ou " in text and not text.rstrip().endswith("Répondez « oui » ou « non » ?")
    assert r["state"]["suggestions"]

def test_each_answer_changes_the_next_question_and_is_understood(app, catalog):
    c = user(app)
    cid, r = chat(c, "Je m'intéresse à la robotique")
    seen = {r["state"]["pending"]}
    for reply in ["j'adore l'informatique musicale", "plutôt un projet concret", "automne", "la santé surtout"]:
        if r["state"]["done"]:
            break
        r = say(c, cid, reply)
        seen.add(r["state"]["pending"])
    assert len(seen) >= 3                                   # la politique ne répète pas la même question
    ids = [u["text"] for u in r["state"]["understood"]]
    assert any("robotique" in t.lower() for t in ids)
    assert any(m["text"].startswith("C'est compris") for m in r["state"]["messages"])

def test_different_replies_lead_to_different_recommendations(app):
    out = []
    for i, reply in enumerate(["la finance et le marketing", "la biologie et la chimie"]):
        c = user(app, f"user{i}")
        cid, r = chat(c, "Je veux découvrir " + reply)
        for _ in range(12):
            if r["state"]["done"]:
                break
            r = say(c, cid, "peu importe")
        cards = [m for m in r["state"]["messages"] if "courses" in m][-1]["courses"]
        out.append({x["id"] for x in cards})
    assert out[0] != out[1]

def test_off_topic_reply_is_used_and_not_counted(app, catalog, monkeypatch):
    # « à côté » n'a de sens que pour une question de caractéristique : on en impose une.
    monkeypatch.setattr(policy, "adaptive_order", lambda p, F, qs, asked, *a, **k:
                        [j for j in (catalog.qindex["project"], catalog.qindex["theory"]) if j not in asked])
    c = user(app)
    cid, r = chat(c, "Je suis en master")
    first = r["state"]["pending"]
    r = say(c, cid, "en fait j'aimerais surtout de la biologie")
    assert any(u["text"].lower().endswith("biologie") for u in r["state"]["understood"])
    assert c.get(f"/api/research/conversations/{cid}").get_json()["questions"] == 0
    assert r["state"]["pending"] != first

def test_register_with_profile_and_distinct_login_errors(app):
    c = app.test_client()
    me = c.post("/api/register", json={"username": "zoe", "password": "secret1", "level": "G", "interests": ["ai", "bogus"]}).get_json()
    assert me["profile"]["level"] == "G" and me["profile"]["interests"] == ["ai"]
    c.post("/api/logout", json={})
    unknown = c.post("/api/login", json={"username": "nobody", "password": "x"})
    wrong = c.post("/api/login", json={"username": "zoe", "password": "bad"})
    assert unknown.status_code == wrong.status_code == 401
    assert "créez un compte" in unknown.get_json()["error"].lower() and "Mot de passe" in wrong.get_json()["error"]

def test_login_and_register_screens_differ():
    from pathlib import Path
    js = Path("webapp/static/app.js").read_text(encoding="utf-8")
    for must in ("Se connecter", "Créer un compte", "Confirmer le mot de passe", "Bon retour", "Créer votre compte"):
        assert must in js

def test_numpy_tfidf_matches_sklearn(catalog):
    sk = pytest.importorskip("sklearn.feature_extraction.text")
    docs = [c["name"] + ". " + c["name"] + ". " + c["description"] for c in catalog.courses]
    v = sk.TfidfVectorizer(stop_words="english", min_df=2, max_df=0.4, sublinear_tf=True)
    M = v.fit_transform(docs)
    assert set(v.vocabulary_) == set(catalog.vectorizer.vocab)
    q = "machine learning for healthcare"
    assert np.allclose((M @ v.transform([q]).T).toarray().ravel(), catalog.text_similarity(q), atol=1e-9)
