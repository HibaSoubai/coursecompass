"""Profils simulés et évaluation reproductible des stratégies."""
import time, zlib
import numpy as np
from . import engine

def _rng(*parts):
    return np.random.default_rng(zlib.crc32("|".join(map(str, parts)).encode()))

def choose_target(catalog, profile, seed):
    """Si aucun cours cible n'est fourni : un cours cohérent avec les préférences (graine fixée)."""
    if profile.get("target") in catalog.index:
        return catalog.index[profile["target"]]
    log_score = np.log(engine.prior(catalog, profile))
    for qid, value in profile.get("preferences", {}).items():
        if qid in catalog.qindex and value != "skip":
            like = engine.likelihood_yes(catalog.F[:, catalog.qindex[qid]])
            log_score += np.log(like if value == "yes" else 1 - like)
    best = np.argsort(-log_score, kind="stable")[:30]
    return int(_rng("target", seed, profile.get("name", "")).choice(best))

def simulated_answer(catalog, profile, target, j, seed, noise, skip):
    """Réponse du faux utilisateur. Elle ne dépend pas de la stratégie : même question, même réponse.

    1. préférence déclarée dans le profil ; sinon 2. d'après le cours cible, avec un seuil
    (différent du modèle probabiliste utilisé par le système) ; puis bruit et « je ne sais pas ».
    """
    qid = catalog.questions[j]["id"]
    rng = _rng("answer", seed, profile.get("name", ""), target, qid)
    if rng.random() < skip:
        return "skip"
    value = profile.get("preferences", {}).get(qid)
    if value is None:
        f = catalog.F[target, j]
        value = "yes" if f >= 0.5 else ("skip" if f >= 0.25 else "no")
    if value != "skip" and rng.random() < noise:
        value = "no" if value == "yes" else "yes"
    return value

def relevance(catalog, target):
    """Pertinence graduée : 1 pour la cible, similarité TF-IDF pour les cours proches (>= 0,2)."""
    sim = catalog.similar_to(target)
    rel = np.where(sim >= 0.2, sim, 0.0)
    rel[target] = 1.0
    return rel

def ndcg_at_k(rel, ranked, k=5):
    discounts = 1 / np.log2(np.arange(2, k + 2))
    ideal = float(np.sum(np.sort(rel)[::-1][:k] * discounts))
    return float(np.sum(rel[ranked[:k]] * discounts[:len(ranked[:k])])) / ideal

def rank_of(p, target):
    return int(np.sum(p > p[target])) + 1

def run(catalog, profile, strategy, seed=42, max_questions=10, threshold=0.6, noise=0.05, skip=0.05, target=None):
    target = choose_target(catalog, profile, seed) if target is None else target
    session = engine.Session(catalog, profile)
    rng = _rng("random-strategy", seed, profile.get("name", ""), target)
    rel = relevance(catalog, target)
    elapsed, transcript = 0.0, []
    curve = [int(rank_of(session.p, target) <= 5)]
    while not session.should_stop(max_questions, threshold):
        t0 = time.perf_counter()
        q = session.next_question(strategy, rng)
        elapsed += time.perf_counter() - t0
        if q is None:
            break
        value = simulated_answer(catalog, profile, target, catalog.qindex[q["id"]], seed, noise, skip)
        session.answer(q["id"], value)
        rank = rank_of(session.p, target)
        curve.append(int(rank <= 5))
        transcript.append({"question": q["text"], "answer": value, "rank": rank,
                           "entropy": round(float(engine.entropy(session.p)), 2)})
    ranked = engine.ranking(session.p, 5)
    rank = rank_of(session.p, target)
    n = session.n_questions
    return {
        "strategy": strategy, "questions": n,
        "hit5": int(rank <= 5), "recovered": int(rank <= 10), "ndcg5": ndcg_at_k(rel, ranked),
        "rank": rank, "ms_per_question": 1000 * elapsed / n if n else 0.0,
        "curve": curve + [curve[-1]] * (max_questions + 1 - len(curve)),
        "target": catalog.courses[target]["id"], "target_name": catalog.courses[target]["name"],
        "top5": [{"id": catalog.courses[i]["id"], "name": catalog.courses[i]["name"]} for i in ranked],
        "transcript": transcript,
    }

def random_profiles(catalog, n, seed):
    """Faux utilisateurs : un cours cible tiré au hasard + un niveau et un intérêt partiels."""
    rng = _rng("profiles", seed)
    n_topics = sum(q["kind"] == "topic" for q in catalog.questions)
    out = []
    for k, target in enumerate(rng.choice(len(catalog), size=n, replace=False)):
        topics = [j for j in range(n_topics) if catalog.F[target, j] >= 0.75]
        interests = [catalog.questions[int(rng.choice(topics))]["id"]] if topics else []
        out.append({"name": f"sim-{k + 1}", "interests": interests,
                    "level": catalog.courses[target]["level"], "target": catalog.courses[target]["id"]})
    return out

def evaluate(catalog, profiles, seed=42, **params):
    """Toutes les stratégies sur les mêmes profils, avec les mêmes réponses."""
    summary = {}
    targets = [choose_target(catalog, p, seed) for p in profiles]
    for s in engine.STRATEGIES:
        runs = [run(catalog, p, s, seed=seed, target=t, **params) for p, t in zip(profiles, targets)]
        mean = lambda key: float(np.mean([r[key] for r in runs]))
        summary[s] = {
            "questions": mean("questions"), "hit5": mean("hit5"), "ndcg5": mean("ndcg5"),
            "recovery": mean("recovered"), "median_rank": float(np.median([r["rank"] for r in runs])),
            "ms_per_question": mean("ms_per_question"),
            "curve": np.mean([r["curve"] for r in runs], axis=0).tolist(),
        }
    return summary
