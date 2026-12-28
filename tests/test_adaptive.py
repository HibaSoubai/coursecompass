"""La question suivante dépend du domaine de l'utilisateur et de ses réponses."""
import numpy as np
import pytest
from recsys import engine, policy
from recsys.catalog import Catalog
from webapp import openq
from webapp.server import create_app

@pytest.fixture(scope="module")
def catalog():
    return Catalog()

def order(catalog, liked=(), rejected=(), posed=(), level=""):
    s = engine.Session(catalog, {"interests": list(liked), "level": level})
    out = policy.adaptive_order(s.p, catalog.F, catalog.questions, s.asked, "eri", posed=posed, liked=liked,
                                rejected=rejected, level=level)
    return [catalog.questions[j] for j in out]

def near(catalog, topic):
    return {catalog.questions[j]["id"] for j in policy.candidates_for(topic, catalog.questions)}

@pytest.mark.parametrize("domain", ["ai", "health", "finance", "robotics", "literature"])
def test_next_question_follows_the_users_answer(catalog, domain):
    assert {q["id"] for q in order(catalog, [domain])} <= near(catalog, domain)

def test_latest_answer_has_priority(catalog):
    assert {q["id"] for q in order(catalog, ["ai", "ml"])} <= near(catalog, "ml")

def test_rejected_domain_is_not_explored(catalog):
    assert all(q.get("parent") != "biology" and q["id"] != "biology"
               for q in order(catalog, ["health"], rejected=["biology"]))

def test_attributes_come_after_tastes_and_are_capped(catalog):
    kinds = lambda **kw: {q["kind"] for q in order(catalog, ["finance"], **kw)}
    assert kinds() == {"topic"}
    three = ["fin_corp", "economics", "stats"]
    assert "attribute" in kinds(posed=three)
    assert kinds(posed=three + list(policy.PRACTICAL[1:4]) + ["project", "theory"]) == {"topic"}

def test_level_and_semester_are_not_asked_twice(catalog):
    ids = {q["id"] for q in order(catalog, ["finance"], level="G", posed=["fin_corp", "economics", "stats", "fall"])}
    assert not ids & {"level_grad", "spring"}

def test_ml_abbreviation_is_followed_by_an_ml_question(catalog, tmp_path, monkeypatch):
    monkeypatch.setenv("CRS_NLU", "rules")
    c = create_app(tmp_path, catalog).test_client()
    c.post("/api/register", json={"username": "hiba", "password": "secret1", "level": "G"})
    cid = c.post("/api/conversations", json={}).get_json()["id"]
    say = lambda t: c.post(f"/api/conversations/{cid}/message", json={"text": t}).get_json()["state"]
    say("ia")
    state = say("ml")
    assert not any("comprendre" in m["text"] for m in state["messages"])
    assert catalog.questions[catalog.qindex[state["pending"]]]["parent"] == "ml"

def test_every_clickable_suggestion_is_understood(catalog):
    for q in catalog.questions:
        if q["kind"] == "topic":
            text = openq.suggestions(q, [], catalog.questions)[0]
            main, effects = openq.parse_topics(text, q, [], catalog.questions)
            assert main == "yes", (q["id"], text, effects)
        elif q["id"] in openq.ATTRIBUTES:
            for text in openq.ATTRIBUTES[q["id"]][1]:
                assert openq.parse_attribute(text, q)[0] in ("yes", "no"), (q["id"], text)

def test_bare_yes_no_to_a_topic_question(catalog):
    q = catalog.questions[catalog.qindex["en_nuclear"]]
    assert openq.parse_topics("oui", q, [], catalog.questions)[0] == "yes"
    assert openq.parse_topics("non", q, [], catalog.questions)[0] == "no"
    main, effects = openq.parse_topics("non merci", q, ["en_renew"], catalog.questions)
    assert main == "no" and effects["en_renew"][0] == "no"

def test_no_redundant_attribute_question(catalog):
    done = ["fin_corp", "economics", "intro"]
    ids = {q["id"] for q in order(catalog, ["finance"], posed=done)}
    assert not ids & {"level_grad", "hass"}

def test_dialogue_is_short(catalog, tmp_path, monkeypatch):
    monkeypatch.setenv("CRS_NLU", "rules")
    c = create_app(tmp_path, catalog).test_client()
    c.post("/api/register", json={"username": "hiba", "password": "secret1"})
    cid = c.post("/api/conversations", json={}).get_json()["id"]
    state = c.post(f"/api/conversations/{cid}/message", json={"text": "ia"}).get_json()["state"]
    for _ in range(20):
        if state["done"]:
            break
        state = c.post(f"/api/conversations/{cid}/message", json={"text": "peu importe"}).get_json()["state"]
    assert state["done"]
    assert c.get(f"/api/research/conversations/{cid}").get_json()["questions"] <= policy.DOMAIN_DEFAULTS["max_questions"]
