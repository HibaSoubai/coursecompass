import json, re, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import pytest
from recsys import policy, simulate
from recsys.catalog import Catalog
from webapp import llm, nlu
from webapp.server import create_app

@pytest.fixture(scope="module")
def catalog():
    return Catalog()

@pytest.fixture
def app(tmp_path, catalog, monkeypatch):
    for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "LLM_PROVIDER", "LLM_MODEL"):
        monkeypatch.delenv(k, raising=False)
    return create_app(tmp_path, catalog)

def user(app, name="alice"):
    c = app.test_client()
    assert c.post("/api/register", json={"username": name, "password": "secret1"}).status_code == 200
    return c

def test_nlu(catalog):
    assert [nlu.parse_answer(t) for t in ("Oui !", "non merci", "pas vraiment", "peu importe", "si")] == ["yes", "no", "no", "skip", "yes"]
    prefs = nlu.extract_preferences("Je veux du machine learning, mais pas de finance", catalog.questions)
    assert prefs == {"ml": "yes", "finance": "no"}

def test_description_separates_skills_and_interests(catalog):
    out = nlu.extract_profile("Je suis en licence, je sais programmer et je m'intéresse à la santé et aux données", catalog.questions)
    assert out["skills"] == ["programming"] and set(out["interests"]) == {"health", "data"} and out["level"] == "U"

def test_old_conversation_still_opens(app, tmp_path):
    from webapp.db import DB, dumps
    c = user(app)
    old = {"strategy": "eig", "profile": {}, "answers": [], "messages": [], "pending": "ai", "done": False,
           "seed": 1, "max_questions": 4, "threshold": 0.6}
    cid = DB(tmp_path / "app.db").run("INSERT INTO conversations(user_id, state) VALUES(1,?)", dumps(old))
    assert c.post(f"/api/conversations/{cid}/message", json={"text": "oui"}).status_code == 200

def test_accounts(app):
    c = user(app)
    assert c.post("/api/register", json={"username": "ALICE", "password": "secret1"}).status_code == 400
    c.post("/api/logout", json={})
    assert c.get("/api/me").status_code == 401
    assert c.post("/api/login", json={"username": "alice", "password": "faux123"}).status_code == 401
    assert c.post("/api/login", json={"username": "alice", "password": "secret1"}).status_code == 200
    assert c.post("/api/logout", data="x").status_code == 400

def start(c, text="Je m'intéresse à la robotique, je sais programmer, je suis en licence"):
    cid = c.post("/api/conversations", json={}).get_json()["id"]
    return cid, send(c, cid, text=text)

def send(c, cid, **payload):
    res = c.post(f"/api/conversations/{cid}/message", json=payload)
    assert res.status_code == 200, res.get_json()
    return res.get_json()

def test_no_technical_setting_reaches_the_user(app):
    c = user(app)
    # même si un client l'envoie, la stratégie demandée est ignorée
    r = c.post("/api/conversations", json={"strategy": "random", "max_questions": 30}).get_json()
    r2 = send(c, r["id"], text="robotique")
    pages = c.get("/").text + c.get("/static/app.js").text
    seen = json.dumps([r, r2, c.get("/api/meta").get_json(), c.get("/api/conversations").get_json()]) + pages
    for word in ("Uncertainty", "Information Gain", "eig", "Random", "strategy", "policy", "threshold"):
        assert not re.search(rf"\b{word}\b", seen), word

def test_description_then_budget_never_exceeded(app):
    c = user(app)
    cid, r = start(c)
    budget = policy.dialogue_config()["stopping"]["max_questions"]
    for _ in range(40):
        if r["state"]["pending"]:
            r = send(c, cid, text="oui")
        elif r["state"]["can_refine"]:
            r = send(c, cid, action="refine")
        else:
            break
    info = c.get(f"/api/research/conversations/{cid}").get_json()
    assert info["questions"] <= budget and not r["state"]["can_refine"]
    assert c.post(f"/api/conversations/{cid}/message", json={"action": "refine"}).status_code == 400
    cards = [m for m in r["state"]["messages"] if "courses" in m][-1]["courses"]
    assert len(cards) == 5 and "probability" not in cards[0]
    assert user(app, "bob").get(f"/api/conversations/{cid}").status_code == 404

def test_description_is_not_counted_as_questions(app):
    c = user(app)
    cid, r = start(c)
    info = c.get(f"/api/research/conversations/{cid}").get_json()
    assert info["questions"] == 0 and r["state"]["pending"] not in (None, "robotics")

def test_ambiguous_answer_asks_once_then_moves_on(app):
    c = user(app)
    cid, r = start(c)
    first = r["state"]["pending"]
    r = send(c, cid, text="hmm")
    assert r["state"]["pending"] == first and "comprendre" in r["state"]["messages"][-1]["text"]
    r = send(c, cid, text="hmm")
    assert r["state"]["pending"] != first
    assert c.get(f"/api/research/conversations/{cid}").get_json()["questions"] == 1

def test_llm_cannot_choose_the_question(app, monkeypatch):
    from webapp import llm
    c = user(app)
    cid, r = start(c)
    first = r["state"]["pending"]
    # même si le LLM prétend choisir une autre question (« music »), seule la réponse est utilisée
    monkeypatch.setattr(llm, "understand_choice", lambda message, options, *a, **k: {"choice": next(iter(options)), "strength": 0.9, "preferences": {}, "question": "music"})
    monkeypatch.setattr(llm, "rephrase", lambda *a, **k: None)
    monkeypatch.setenv("CRS_NLU", "llm")
    r = send(c, cid, text="franchement pourquoi pas, ça me plairait sans doute beaucoup")
    s = c.get(f"/api/research/conversations/{cid}").get_json()
    assert s["interpretations"][-1]["source"] == "llm" and s["interpretations"][-1]["answer"] == "yes"
    assert s["interpretations"][-1]["question"] == first
    assert r["state"]["pending"] != first

def test_research_can_be_disabled(tmp_path, catalog, monkeypatch):
    monkeypatch.setenv("CRS_RESEARCH", "0")
    c = user(create_app(tmp_path, catalog))
    assert c.get("/research").status_code == 404 and c.get("/api/research/meta").status_code == 404
    assert c.get("/api/sim-profiles").status_code == 404

def test_simulation_reproducible(app):
    c = user(app)
    p = c.post("/api/sim-profiles", json={"name": "Robo", "interests": ["robotics"], "preferences": {"project": "yes"}}).get_json()
    run = lambda: c.post(f"/api/sim-profiles/{p['id']}/run", json={"seed": 1}).get_json()
    strip = lambda rs: [{k: v for k, v in r.items() if not k.startswith("ms_")} for r in rs]
    first = run()
    assert strip(first) == strip(run())
    assert len({r["target"] for r in first}) == 1 and [r["strategy"] for r in first] == ["random", "uncertainty", "eig", "eri"]
    ev = c.post("/api/evaluate", json={"n": 10, "adaptive": True}).get_json()
    assert set(ev["results"]) == {"random", "uncertainty", "eig", "eri"}

def test_independent_simulator_differs_and_truncation_matches(catalog):
    from recsys.stopping import StoppingConfig
    A, B = simulate.truth(catalog, "aligned"), simulate.truth(catalog, "semantic")
    assert (A != B).mean() > 0.05
    p = simulate.random_profiles(catalog, 1, 3, "semantic")[0]
    target = catalog.index[p["target"]]
    cfg = StoppingConfig("stability", max_questions=8, turns=2, overlap=4)
    full = simulate.trajectory(catalog, p, "eig", target, max_questions=8, simulator="semantic")
    live = simulate.trajectory(catalog, p, "eig", target, max_questions=8, simulator="semantic", config=cfg)
    a, b = simulate.outcome(full, cfg), simulate.outcome(live, cfg)
    assert (a["questions"], a["rank"]) == (b["questions"], b["rank"])

def test_metrics():
    import numpy as np
    rel = np.array([0, 1, 0, 0, 0, 0.0])
    assert simulate.ndcg_at_k(rel, np.array([1, 0, 2, 3, 4])) == 1
    assert simulate.ndcg_at_k(rel, np.array([0, 1, 2, 3, 4])) == pytest.approx(1 / np.log2(3))

@pytest.mark.parametrize("provider", ["groq", "ollama"])
def test_llm_against_fake_server(monkeypatch, provider):
    class Fake(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            msg = {"content": "Aimeriez-vous la robotique ?"}
            out = {"choices": [{"message": msg}]} if provider == "groq" else {"message": msg}
            self.send_response(200); self.end_headers(); self.wfile.write(json.dumps(out).encode())
        def log_message(self, *a): pass
    server = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setenv("LLM_PROVIDER", provider); monkeypatch.setenv("GROQ_API_KEY", "x")
    monkeypatch.setenv("GROQ_URL", url); monkeypatch.setenv("OLLAMA_URL", url)
    assert llm.rephrase("Q ?") == "Aimeriez-vous la robotique ?"
    server.shutdown(); server.server_close()
    assert llm.rephrase("Q ?") is None   # service coupé : repli sur les règles
