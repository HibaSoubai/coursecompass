"""Modèle probabiliste (croyance sur les cours) et stratégies d'Active Learning.

Notations :  p(c)      probabilité que le cours c soit celui recherché
             f(c, q)   caractéristique du cours c pour la question q, dans [0, 1]
             P(oui | c, q) = eps + (1 - 2 eps) f(c, q)      (eps = bruit de réponse)

Après une réponse r :  p'(c) ∝ p(c) · P(r | c, q)           (règle de Bayes)
"""
import numpy as np

STRATEGIES = ["random", "uncertainty", "eig", "eri"]
ANSWERS = ("yes", "no", "skip")
EPS = 0.1
TOP_K = 5

def entropy(p, axis=0):
    """Entropie de Shannon en bits."""
    return -np.sum(p * np.log2(np.where(p > 0, p, 1.0)), axis=axis)

def likelihood_yes(F, eps=EPS):
    return eps + (1 - 2 * eps) * F

def prior(catalog, profile=None):
    """Distribution de départ à partir du profil (uniforme si le profil est vide)."""
    profile = profile or {}
    score = np.zeros(len(catalog))
    for tid in profile.get("interests", []):
        if tid in catalog.qindex:
            score += 1.5 * catalog.F[:, catalog.qindex[tid]]
    for tid in profile.get("skills", []):
        if tid in catalog.qindex:
            score += 0.5 * catalog.F[:, catalog.qindex[tid]]
    level = profile.get("level")
    if level in ("U", "G"):
        score += np.array([1.0 if c["level"] == level else 0.0 for c in catalog.courses])
    score += 6.0 * catalog.text_similarity(profile.get("goals", ""))
    rating = np.array([c["rating"] or 5.5 for c in catalog.courses])
    score += 0.1 * (rating - 5.5)          # léger départage par les évaluations des étudiants
    p = np.exp(score - score.max())
    return p / p.sum()

def update(p, f_col, answer, eps=EPS):
    """Mise à jour bayésienne après une réponse. 'skip' n'apporte aucune information."""
    if answer == "skip":
        return p.copy()
    like = likelihood_yes(f_col, eps)
    post = p * (like if answer == "yes" else 1 - like)
    return post / post.sum()

def top_mass(P, k=TOP_K):
    """Somme des k plus grandes probabilités (par colonne) = Hit@k attendu selon le modèle."""
    return np.partition(P, -k, axis=0)[-k:].sum(axis=0)

def question_scores(p, F, strategy, eps=EPS):
    """Score de chaque question (plus grand = meilleur). F est de taille (cours, questions)."""
    L = likelihood_yes(F, eps)                       # P(oui | c, q)
    p_yes = p @ L                                    # P(oui | q) = Σ_c p(c) P(oui | c, q)
    if strategy == "uncertainty":
        # Incertitude sur la RÉPONSE : maximale quand P(oui) = 0,5.
        return entropy(np.stack([p_yes, 1 - p_yes]))
    post_yes = p[:, None] * L / p_yes                # p(c | oui)
    post_no = p[:, None] * (1 - L) / (1 - p_yes)     # p(c | non)
    if strategy == "eig":
        # H(p) - E_r[ H(p | r) ]
        return entropy(p) - (p_yes * entropy(post_yes) + (1 - p_yes) * entropy(post_no))
    if strategy == "eri":
        # E_r[ qualité du top-5 après la réponse ] - qualité actuelle
        return p_yes * top_mass(post_yes) + (1 - p_yes) * top_mass(post_no) - top_mass(p)
    raise ValueError(f"Stratégie inconnue : {strategy}")

def select_question(p, F, asked, strategy, rng=None, eps=EPS):
    """Indice de la prochaine question (jamais deux fois la même), ou None."""
    remaining = [j for j in range(F.shape[1]) if j not in asked]
    if not remaining:
        return None
    if strategy == "random":
        rng = rng or np.random.default_rng()
        return int(rng.choice(remaining))
    scores = question_scores(p, F[:, remaining], strategy, eps)
    return remaining[int(np.argmax(scores))]

def ranking(p, k=TOP_K):
    return np.argsort(-p, kind="stable")[:k]

class Session:
    """État d'un dialogue : reconstruit à partir du profil et de la liste des réponses."""
    def __init__(self, catalog, profile=None, eps=EPS):
        self.catalog, self.eps = catalog, eps
        self.p = prior(catalog, profile)
        # Les intérêts déjà déclarés dans le profil ne sont pas redemandés.
        self.asked = {catalog.qindex[t] for t in (profile or {}).get("interests", []) if t in catalog.qindex}
        self.n_questions = 0

    def answer(self, qid, value, counted=True):
        if value not in ANSWERS:
            raise ValueError(value)
        j = self.catalog.qindex[qid]
        self.p = update(self.p, self.catalog.F[:, j], value, self.eps)
        self.asked.add(j)
        self.n_questions += int(counted)

    def next_question(self, strategy, rng=None):
        j = select_question(self.p, self.catalog.F, self.asked, strategy, rng, self.eps)
        return None if j is None else self.catalog.questions[j]

    def should_stop(self, max_questions, threshold):
        return self.n_questions >= max_questions or float(top_mass(self.p)) >= threshold

    def recommend(self, k=TOP_K):
        return [(int(i), float(self.p[i])) for i in ranking(self.p, k)]

def explain(catalog, i, answers):
    """Explique une recommandation à partir des réponses (aucun LLM)."""
    matches, conflicts = [], []
    for qid, value in answers:
        if value == "skip":
            continue
        j = catalog.qindex[qid]
        f, label = catalog.F[i, j], catalog.questions[j]["label"]
        if value == "yes":
            (matches if f >= 0.5 else conflicts).append(label)
        elif f >= 0.5:
            conflicts.append(f"{label} (vous avez répondu non)")
        elif f == 0:
            matches.append(f"sans {label}" if catalog.questions[j]["kind"] == "topic" else f"non : {label.lower()}")
    return {"matches": matches[:6], "conflicts": conflicts[:4]}
