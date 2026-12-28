"""Profils simulés et métriques. Deux simulateurs d'utilisateurs :

aligned  : répond d'après les caractéristiques f(c, q) du système lui-même (optimiste).
semantic : répond d'après une représentation SÉPARÉE (LSA sur les descriptions, comparée à des
           phrases rédigées avec un autre vocabulaire que les mots-clés). Les faits du catalogue
           (niveau, prérequis, semestre, heures...) sont communs aux deux.
"""
import time, zlib
import numpy as np
from . import engine, policy, stopping
from .semantic_seeds import SEEDS

SIMULATORS = ("aligned", "semantic")

def _rng(*parts):
    return np.random.default_rng(zlib.crc32("|".join(map(str, parts)).encode()))

def _unit(x):
    n = np.linalg.norm(x, axis=-1, keepdims=True)
    return x / np.where(n == 0, 1, n)

def _lsa(catalog, k=200):
    """Représentation LSA des cours : (vecteurs unitaires des cours, fonction texte -> vecteur unitaire).

    Utilise scikit-learn s'il est installé (résultats de results/ produits ainsi) ; sinon une SVD numpy
    équivalente (même sous-espace, calculée par la matrice de Gram), sans dépendance bloquée sous Windows.
    """
    try:
        from scipy.sparse import csr_matrix
        from sklearn.decomposition import TruncatedSVD
        X = csr_matrix((catalog.tfidf.data, catalog.tfidf.indices, catalog.tfidf.indptr), shape=catalog.tfidf.shape)
        svd = TruncatedSVD(n_components=k, random_state=0)
        docs = _unit(svd.fit_transform(X))
        return docs, lambda text: _unit(svd.transform(csr_matrix(catalog.vectorizer.transform(text)[None, :])))[0]
    except ImportError:
        X = catalog.tfidf.toarray(np.float64)
        w, U = np.linalg.eigh(X @ X.T)
        top = np.argsort(-w)[:k]
        sing = np.sqrt(np.maximum(w[top], 1e-12))
        V = X.T @ U[:, top] / sing                     # axes de projection (mots -> concepts)
        return _unit(U[:, top] * sing), lambda text: _unit(catalog.vectorizer.transform(text) @ V)

def truth(catalog, simulator="aligned"):
    """Matrice (cours, questions) des réponses « vraies » : 1 = oui, 0.5 = ne sait pas, 0 = non."""
    cache = catalog.__dict__.setdefault("_truth", {})
    if simulator not in cache:
        F = catalog.F
        T = np.where(F >= 0.5, 1.0, np.where(F >= 0.25, 0.5, 0.0))
        if simulator == "semantic":
            docs, project = _lsa(catalog)
            for qid, text in SEEDS.items():
                sim = docs @ project(text)
                high, mid = np.quantile(sim, [0.90, 0.80])   # 10 % de « oui », 10 % d'hésitation
                T[:, catalog.qindex[qid]] = np.where(sim >= high, 1.0, np.where(sim >= mid, 0.5, 0.0))
        elif simulator != "aligned":
            raise ValueError(simulator)
        cache[simulator] = T
    return cache[simulator]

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

def simulated_answer(catalog, profile, target, j, seed, noise, skip, simulator="aligned"):
    """Réponse du faux utilisateur. Elle ne dépend pas de la stratégie : même question, même réponse.

    1. préférence déclarée dans le profil, sinon vérité du simulateur pour le cours cible ;
    2. « je ne sais pas » avec probabilité `skip` ; 3. réponse inversée avec probabilité `noise`.
    """
    qid = catalog.questions[j]["id"]
    rng = _rng("answer", seed, profile.get("name", ""), target, qid)
    if rng.random() < skip:
        return "skip"
    value = profile.get("preferences", {}).get(qid)
    if value is None:
        value = {1.0: "yes", 0.5: "skip", 0.0: "no"}[float(truth(catalog, simulator)[target, j])]
    if value != "skip" and rng.random() < noise:
        value = "no" if value == "yes" else "yes"
    return value

def relevance(catalog, target):
    """Pertinence graduée : 1 pour la cible, similarité TF-IDF pour les cours proches (>= 0,2)."""
    cache = catalog.__dict__.setdefault("_relevance", {})
    if target not in cache:
        sim = catalog.similar_to(target)
        rel = np.where(sim >= 0.2, sim, 0.0)
        rel[target] = 1.0
        cache[target] = (rel, np.sort(rel)[::-1][:5])
    return cache[target][0]

def ndcg_at_k(rel, ranked, k=5):
    discounts = 1 / np.log2(np.arange(2, k + 2))
    ideal = float(np.sum(np.sort(rel)[::-1][:k] * discounts))
    return float(np.sum(rel[ranked[:k]] * discounts[:len(ranked[:k])])) / ideal

def rank_of(p, target):
    return int(np.sum(p > p[target])) + 1

def trajectory(catalog, profile, strategy, target, seed=42, max_questions=10, noise=0.05, skip=0.05,
               simulator="aligned", config=None, channel=None):
    """Dialogue simulé. Sans `config` d'arrêt il va jusqu'au budget : toute règle d'arrêt peut ensuite
    être appliquée en tronquant (le choix des questions ne dépend pas de la règle).

    channel(valeur_voulue, question, tour) -> (valeur_comprise, tours_en_plus) simule le texte libre.
    """
    session = engine.Session(catalog, profile)
    rng = _rng("random-strategy", seed, profile.get("name", ""), target)
    rel = relevance(catalog, target)

    def measure():
        return {"rank": rank_of(session.p, target), "ndcg5": ndcg_at_k(rel, engine.ranking(session.p, 5))}

    # Banc d'essai des quatre stratégies : questions principales uniquement (résultats comparables).
    session.asked |= {j for j, q in enumerate(catalog.questions) if q.get("parent")}
    steps, turns = [measure()], 0
    steps[0].update(turns=0, ms=0.0, question=None, answer=None, entropy=float(engine.entropy(session.p)))
    while session.n_questions < max_questions:
        if config and stopping.decide(session.history, config):
            break
        t0 = time.perf_counter()
        j = policy.select_question(session.p, catalog.F, session.asked, strategy, rng)
        ms = 1000 * (time.perf_counter() - t0)
        if j is None:
            break
        q = catalog.questions[j]
        value = simulated_answer(catalog, profile, target, j, seed, noise, skip, simulator)
        extra = 0
        if channel:
            value, extra = channel(value, q, len(steps))
        turns += 1 + extra
        session.answer(q["id"], value)
        steps.append({**measure(), "turns": turns, "ms": ms, "question": q["text"], "answer": value,
                      "entropy": float(engine.entropy(session.p))})
    return {"steps": steps, "history": session.history, "p": session.p, "target": target}

def outcome(traj, config):
    """Métriques d'un dialogue arrêté selon `config`."""
    history, steps = traj["history"], traj["steps"]
    n, reason = len(history) - 1, "exhausted"
    for k in range(len(history)):
        why = stopping.decide(history[:k + 1], config)
        if why:
            n, reason = k, why
            break
    s = steps[n]
    return {"questions": n, "turns": s["turns"], "hit5": int(s["rank"] <= 5), "recall10": int(s["rank"] <= 10),
            "ndcg5": s["ndcg5"], "rank": s["rank"], "stopped_early": int(reason not in ("budget", "exhausted")),
            "reason": reason, "ms_dialogue": sum(x["ms"] for x in steps[1:n + 1])}

def run(catalog, profile, strategy, seed=42, noise=0.05, skip=0.05, target=None, simulator="aligned",
        config=None):
    """Un dialogue complet avec sa transcription (page de recherche)."""
    config = config or stopping.StoppingConfig()
    target = choose_target(catalog, profile, seed) if target is None else target
    traj = trajectory(catalog, profile, strategy, target, seed, config.max_questions, noise, skip, simulator, config)
    out = outcome(traj, config)
    ranked = [engine.ranking(traj["p"], 5)][0]
    out.update(
        strategy=strategy, ms_per_question=out["ms_dialogue"] / out["questions"] if out["questions"] else 0.0,
        curve=[int(s["rank"] <= 5) for s in traj["steps"]],
        target=catalog.courses[target]["id"], target_name=catalog.courses[target]["name"],
        top5=[{"id": catalog.courses[i]["id"], "name": catalog.courses[i]["name"]} for i in ranked],
        transcript=[{"question": s["question"], "answer": s["answer"], "rank": s["rank"],
                     "entropy": round(s["entropy"], 2)} for s in traj["steps"][1:]])
    out["curve"] += out["curve"][-1:] * (config.max_questions + 1 - len(out["curve"]))
    return out

def random_profiles(catalog, n, seed, simulator="aligned"):
    """Faux utilisateurs : un cours cible tiré au hasard + son niveau et au plus un intérêt."""
    rng = _rng("profiles", seed)
    T = truth(catalog, simulator)
    n_topics = sum(q["kind"] == "topic" and not q.get("parent") for q in catalog.questions)
    out = []
    for k, target in enumerate(rng.choice(len(catalog), size=n, replace=False)):
        topics = [j for j in range(n_topics) if T[target, j] == 1.0]
        interests = [catalog.questions[int(rng.choice(topics))]["id"]] if topics else []
        out.append({"name": f"sim-{seed}-{k + 1}", "interests": interests,
                    "level": catalog.courses[target]["level"], "target": catalog.courses[target]["id"]})
    return out

def evaluate(catalog, profiles, seed=42, config=None, noise=0.05, skip=0.05, simulator="aligned"):
    """Les quatre stratégies sur les mêmes profils, avec les mêmes réponses."""
    config = config or stopping.StoppingConfig()
    targets = [choose_target(catalog, p, seed) for p in profiles]
    summary = {}
    for s in policy.STRATEGIES:
        runs = [run(catalog, p, s, seed, noise, skip, t, simulator, config) for p, t in zip(profiles, targets)]
        mean = lambda key: float(np.mean([r[key] for r in runs]))
        summary[s] = {k: mean(k) for k in ("questions", "hit5", "ndcg5", "recall10", "stopped_early", "ms_per_question")}
        summary[s].update(median_rank=float(np.median([r["rank"] for r in runs])),
                          curve=np.mean([r["curve"] for r in runs], axis=0).tolist())
    return summary
