"""Moteur bayésien : croyance sur les cours. La sélection des questions est dans policy.py, l'arrêt dans stopping.py.

Notations :  p(c)      probabilité que le cours c soit celui recherché
             f(c, q)   caractéristique du cours c pour la question q, dans [0, 1]
             P(oui | c, q) = eps + (1 - 2 eps) f(c, q)      (eps = bruit de réponse)

Après une réponse r :  p'(c) ∝ p(c) · P(r | c, q)           (règle de Bayes)
"""
import numpy as np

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

def update(p, f_col, answer, eps=EPS, weight=1.0):
    """Mise à jour bayésienne après une réponse. 'skip' n'apporte aucune information.

    weight in ]0, 1] : force de la réponse. « plutôt oui » ou un choix implicite pèse moins qu'un « oui
    catégorique » : la vraisemblance est élevée à la puissance `weight` (1 = règle de Bayes exacte).
    """
    if answer == "skip" or weight <= 0:
        return p.copy()
    like = likelihood_yes(f_col, eps)
    post = p * (like if answer == "yes" else 1 - like) ** weight
    return post / post.sum()

def top_mass(P, k=TOP_K):
    """Somme des k plus grandes probabilités (par colonne) = Hit@k attendu selon le modèle."""
    return np.partition(P, -k, axis=0)[-k:].sum(axis=0)

def ranking(p, k=TOP_K):
    return np.argsort(-p, kind="stable")[:k]

class Session:
    """Croyance d'un dialogue, reconstruite à partir du profil et de la liste des réponses."""
    def __init__(self, catalog, profile=None, eps=EPS):
        self.catalog, self.eps = catalog, eps
        self.p = prior(catalog, profile)
        # Les intérêts déjà déclarés dans le profil ne sont pas redemandés.
        self.asked = {catalog.qindex[t] for t in (profile or {}).get("interests", []) if t in catalog.qindex}
        self.history = [snapshot(self.p, self.p, False)]

    @property
    def n_questions(self):
        return len(self.history) - 1

    def answer(self, qid, value, counted=True, weight=1.0):
        """counted=False : information donnée spontanément (elle n'est pas une question posée)."""
        if value not in ANSWERS:
            raise ValueError(value)
        j = self.catalog.qindex[qid]
        before, self.p = self.p, update(self.p, self.catalog.F[:, j], value, self.eps, weight)
        self.asked.add(j)
        if counted:
            self.history.append(snapshot(self.p, before, value != "skip"))
        elif self.n_questions == 0:
            self.history = [snapshot(self.p, self.p, False)]

    def recommend(self, k=TOP_K):
        return [(int(i), float(self.p[i])) for i in ranking(self.p, k)]

def snapshot(p, before, informative):
    """Résumé d'un tour, utilisé par la politique d'arrêt."""
    return {"mass": float(top_mass(p)), "top5": [int(i) for i in ranking(p)],
            "change": float(0.5 * np.abs(p - before).sum()), "informative": informative}

def explain(catalog, i, answers, profile=None):
    """Explique une recommandation à partir du profil et des réponses (aucun LLM)."""
    matches, conflicts = [], []
    profile = profile or {}
    for tid in profile.get("interests", []):
        if tid in catalog.qindex and catalog.F[i, catalog.qindex[tid]] >= 0.5:
            matches.append(f"votre intérêt pour {catalog.questions[catalog.qindex[tid]]['label']}")
    if profile.get("level") == catalog.courses[i]["level"]:
        matches.append("correspond à votre niveau")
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
    return {"matches": list(dict.fromkeys(matches))[:6], "conflicts": conflicts[:4]}
