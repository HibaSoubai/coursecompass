"""Mots du catalogue MIT : compris, signalés s'ils sont inconnus, expliqués sur demande."""
import pytest
from recsys.catalog import Catalog
from webapp.server import create_app

@pytest.fixture(scope="module")
def catalog():
    return Catalog()

@pytest.fixture
def chat(catalog, tmp_path, monkeypatch):
    monkeypatch.setenv("CRS_NLU", "rules")
    c = create_app(tmp_path, catalog).test_client()
    c.post("/api/register", json={"username": "hiba", "password": "secret1"})
    cid = c.post("/api/conversations", json={}).get_json()["id"]
    say = lambda t: c.post(f"/api/conversations/{cid}/message", json={"text": t}).get_json()["state"]
    say("ia")
    info = lambda: c.get(f"/api/research/conversations/{cid}").get_json()
    return say, info

def test_catalog_word_is_used(chat):
    say, info = chat
    state = say("parsing")
    assert any("« parsing » apparaît dans" in m["text"] for m in state["messages"])
    assert info()["questions"] == 0

def test_unknown_word_is_named_and_asked_again(chat):
    say, info = chat
    state = say("zorglub")
    assert "Je ne connais pas « zorglub »" in state["messages"][-1]["text"]
    assert info()["questions"] == 0

@pytest.mark.parametrize("text", ["c'est quoi la linguistique ?", "je ne comprends pas", "qu'est-ce que le parsing ?"])
def test_help_shows_real_courses_without_counting(chat, text):
    say, info = chat
    before = say("hmm")["pending"]
    state = say(text)
    assert "catalogue du MIT propose" in state["messages"][-1]["text"]
    assert state["pending"] == before and info()["questions"] == 0
