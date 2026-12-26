import json, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import pytest
from recsys import simulate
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

def test_attributes_and_off_topic_answer(app, catalog):
    assert nlu.extract_preferences("pas trop théorique, avec des projets", catalog.questions) == {"theory": "no", "project": "yes"}
    c = user(app)
    r = c.post("/api/conversations", json={}).get_json()
    first = r["state"]["pending"]
    text = "j'aime bien la musique" if first != "music" else "j'aime bien la chimie"
    r = c.post(f"/api/conversations/{r['id']}/message", json={"text": text}).get_json()
    assert first not in [a[0] for a in r["state"]["answers"]]
    assert list(c.get("/api/meta").get_json()["strategies"]) == ["random", "uncertainty", "eig", "eri"]

def test_accounts(app):
    c = user(app)
    assert c.post("/api/register", json={"username": "ALICE", "password": "secret1"}).status_code == 400
    c.post("/api/logout", json={})
    assert c.get("/api/me").status_code == 401
    assert c.post("/api/login", json={"username": "alice", "password": "faux123"}).status_code == 401
    assert c.post("/api/login", json={"username": "alice", "password": "secret1"}).status_code == 200
    assert c.post("/api/logout", data="x").status_code == 400

def test_dialogue_and_isolation(app):
    c = user(app)
    r = c.post("/api/conversations", json={"strategy": "eig", "max_questions": 4}).get_json()
    cid = r["id"]
    r = c.post(f"/api/conversations/{cid}/message", json={"text": "j'aime la robotique, pas la finance"}).get_json()
    assert ["robotics", "yes", False] in r["state"]["answers"]
    for _ in range(10):
        if r["state"]["done"]:
            break
        r = c.post(f"/api/conversations/{cid}/message", json={"text": "oui"}).get_json()
    last = r["state"]["messages"][-1]
    assert r["state"]["done"] and len(last["courses"]) == 5
    assert sum(a[2] for a in r["state"]["answers"]) <= 4
    asked = [a[0] for a in r["state"]["answers"]]
    assert len(asked) == len(set(asked))
    r = c.post(f"/api/conversations/{cid}/message", json={"action": "more"}).get_json()
    assert r["state"]["pending"]
    assert user(app, "bob").get(f"/api/conversations/{cid}").status_code == 404
    assert len(c.get("/api/conversations").get_json()) == 1

def test_simulation_reproducible(app):
    c = user(app)
    p = c.post("/api/sim-profiles", json={"name": "Robo", "interests": ["robotics"], "preferences": {"project": "yes"}}).get_json()
    run = lambda: c.post(f"/api/sim-profiles/{p['id']}/run", json={"seed": 1}).get_json()
    strip = lambda rs: [{k: v for k, v in r.items() if k != "ms_per_question"} for r in rs]
    first = run()
    assert strip(first) == strip(run())
    assert len({r["target"] for r in first}) == 1 and [r["strategy"] for r in first] == ["random", "uncertainty", "eig", "eri"]
    ev = c.post("/api/evaluate", json={"n": 10}).get_json()
    assert set(ev["results"]) == {"random", "uncertainty", "eig", "eri"}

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
