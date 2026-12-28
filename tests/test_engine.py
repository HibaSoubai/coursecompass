"""Vérification des calculs des stratégies contre des boucles écrites directement depuis les formules."""
import math
import numpy as np
import pytest
from recsys import engine, policy, stopping

def naive_H(p):
    return -sum(x * math.log2(x) for x in p if x > 0)

def naive(p, F, j, eps=0.1):
    like = [eps + (1 - 2 * eps) * F[c][j] for c in range(len(p))]
    p_yes = sum(p[c] * like[c] for c in range(len(p)))
    yes = [p[c] * like[c] / p_yes for c in range(len(p))]
    no = [p[c] * (1 - like[c]) / (1 - p_yes) for c in range(len(p))]
    mass = lambda d: sum(sorted(d, reverse=True)[:5])
    return {"uncertainty": naive_H([p_yes, 1 - p_yes]),
            "eig": naive_H(p) - p_yes * naive_H(yes) - (1 - p_yes) * naive_H(no),
            "eri": p_yes * mass(yes) + (1 - p_yes) * mass(no) - mass(p)}

@pytest.fixture
def data():
    rng = np.random.default_rng(0)
    p = rng.random(30)
    return p / p.sum(), rng.random((30, 8))

@pytest.mark.parametrize("strategy", ["uncertainty", "eig", "eri"])
def test_scores_match_formulas(data, strategy):
    p, F = data
    got = policy.question_scores(p, F, strategy)
    for j in range(F.shape[1]):
        assert got[j] == pytest.approx(naive(p, F, j)[strategy], abs=1e-10)

def test_bayes_by_hand():
    # 2 cours équiprobables, f = (1, 0) : après « oui », 0,9 contre 0,1.
    post = engine.update(np.array([0.5, 0.5]), np.array([1.0, 0.0]), "yes")
    assert post == pytest.approx([0.9, 0.1])
    assert engine.update(post, np.array([1.0, 0.0]), "no") == pytest.approx([0.5, 0.5])
    assert engine.update(post, np.array([1.0, 0.0]), "skip") == pytest.approx(post)

def test_gains_are_never_negative(data):
    p, F = data
    for s in ("eig", "eri"):
        assert (policy.question_scores(p, F, s) >= -1e-12).all()

def test_no_question_asked_twice(data):
    p, F = data
    asked = set()
    for _ in range(F.shape[1]):
        j = policy.select_question(p, F, asked, "eig")
        assert j not in asked
        asked.add(j)
    assert policy.select_question(p, F, asked, "eig") is None

def snap(mass, top5=(1, 2, 3, 4, 5), change=0.0, informative=True):
    return {"mass": mass, "top5": list(top5), "change": change, "informative": informative}

@pytest.mark.parametrize("rule", ["fixed", "confidence", "stability", "plateau", "combined"])
def test_budget_is_always_respected(rule):
    cfg = stopping.StoppingConfig(rule, max_questions=4, mass=2.0, overlap=6, change=-1)
    history = [snap(0.1)] * 4
    assert stopping.decide(history, cfg) is None
    assert stopping.decide(history + [snap(0.1)], cfg) == "budget"

def test_stopping_rules():
    cfg = stopping.StoppingConfig("stability", min_questions=2, turns=2, overlap=5)
    assert stopping.decide([snap(0.1)] * 3, cfg) == "stability"
    # « peu importe » ne prouve pas que le classement est stable
    assert stopping.decide([snap(0.1)] + [snap(0.1, informative=False)] * 3, cfg) is None
    moving = [snap(0.1), snap(0.1, (1, 2, 3, 4, 5)), snap(0.1, (6, 7, 8, 9, 10))]
    assert stopping.decide(moving, cfg) is None
    conf = stopping.StoppingConfig("confidence", min_questions=3, mass=0.5)
    assert stopping.decide([snap(0.9)] * 3, conf) is None          # pas avant le minimum
    assert stopping.decide([snap(0.9)] * 4, conf) == "confidence"
