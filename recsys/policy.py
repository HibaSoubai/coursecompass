"""Politique de sélection des questions (Active Learning). Aucune interaction avec le LLM."""
import json
from pathlib import Path
import numpy as np
from .engine import EPS, entropy, likelihood_yes, ranking, top_mass
from .subtopics import RELATED

STRATEGIES = ["random", "uncertainty", "eig", "eri"]
CONFIG = Path(__file__).resolve().parent.parent / "config" / "dialogue.json"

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
        # E_r[ masse du top-5 après la réponse ] - masse actuelle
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

def rank_questions(p, F, asked, strategy, rng=None, eps=EPS):
    """Toutes les questions restantes, de la meilleure à la moins bonne (la première = select_question)."""
    remaining = [j for j in range(F.shape[1]) if j not in asked]
    if strategy == "random":
        rng = rng or np.random.default_rng()
        return [remaining[i] for i in rng.permutation(len(remaining))]
    scores = question_scores(p, F[:, remaining], strategy, eps)
    return [remaining[i] for i in np.argsort(-scores, kind="stable")]

# ---------- politique adaptative de l'application ----------
# Questions « pratiques » : utiles, mais identiques quel que soit le domaine, donc plafonnées.
PRACTICAL = ("level_grad", "intro", "no_prereq", "light", "fall", "spring")
DOMAIN_DEFAULTS = {"domain_questions": 2,   # questions sur les goûts avant toute question de caractéristique
                   "max_attributes": 5,     # nombre maximal de questions de caractéristique (projet, semestre...)
                   "min_questions": 3,      # pas d'arrêt automatique avant ce nombre de questions
                   "max_questions": 8,      # plafond d'un dialogue (« Affiner » permet d'aller plus loin)
                   "stop_gain": 1.5,        # arrêt si la prochaine question changerait moins de cours du top-5
                   "attribute_weight": 0.5, # une caractéristique pèse moins qu'un goût
                   "taste_weight": 1.0}     # poids d'un thème choisi ou cité (plus de 1 : insiste davantage)
PRACTICAL_DOMAIN_SHARE = 0.05               # aucun goût connu : thème présent dans les cours probables

def candidates_for(topic, questions):
    """Questions qui approfondissent un thème : ses sous-thèmes et les domaines voisins."""
    near = set(RELATED.get(topic, ()))
    return [j for j, q in enumerate(questions) if q.get("parent") == topic or q["id"] in near]

def adaptive_order(p, F, questions, asked, strategy, posed=(), liked=(), rejected=(), level="",
                   rng=None, eps=EPS, domain_questions=2, max_attributes=5):
    """Questions candidates pour CET utilisateur, de la meilleure à la moins bonne.

    La réponse précédente détermine les candidates, le critère d'Active Learning (strategy) les classe :
      1. on approfondit d'abord le DERNIER thème que l'utilisateur a approuvé ou cité ;
      2. puis ses autres goûts ; les caractéristiques (projet, semestre...) viennent après et sont plafonnées.

    liked : thèmes approuvés, du plus ancien au plus récent ; posed : identifiants des questions déjà posées.
    """
    if strategy == "random":
        return rank_questions(p, F, asked, strategy, rng, eps)
    index = {q["id"]: j for j, q in enumerate(questions)}
    liked = [t for t in liked if t not in rejected]
    posed = set(posed)

    def ok_topic(j):
        q = questions[j]
        return j not in asked and q["id"] not in rejected and q.get("parent") not in rejected

    def ok_attribute(j):
        qid = questions[j]["id"]
        if j in asked or questions[j]["kind"] == "topic" or (qid == "level_grad" and level):
            return False
        if qid == "hass" and liked:                    # sciences ou humanités : les goûts le disent déjà
            return False
        if (qid == "intro" and "level_grad" in posed) or (qid == "level_grad" and "intro" in posed):
            return False                               # deux formulations de la question du niveau
        return not ((qid == "fall" and "spring" in posed) or (qid == "spring" and "fall" in posed))

    focus, everything = [], []
    for topic in reversed(liked):                      # le plus récent d'abord
        found = [j for j in candidates_for(topic, questions) if ok_topic(j) and questions[j]["id"] not in liked]
        focus = focus or found
        everything += [j for j in found if j not in everything]
    if not liked:                                      # aucun goût connu : thèmes présents dans les cours probables
        share = p @ (F >= 0.5)
        everything = [j for j, q in enumerate(questions) if q["kind"] == "topic" and not q.get("parent")
                      and ok_topic(j) and share[j] >= PRACTICAL_DOMAIN_SHARE]
        focus = everything
    n_topics = sum(questions[index[q]]["kind"] == "topic" for q in posed)
    n_attributes = len(posed) - n_topics
    if n_topics < domain_questions and focus:
        pool = focus
    else:
        pool = everything + ([j for j in range(len(questions)) if ok_attribute(j)]
                             if n_attributes < max_attributes else [])
    if not pool:
        return []
    scores = question_scores(p, F[:, pool], strategy, eps)
    return [pool[i] for i in np.argsort(-scores, kind="stable")]

def expected_change(p, f_col, eps=EPS, k=5):
    """Valeur d'une question : nombre moyen de cours du top-k que sa réponse remplacerait (0 à k)."""
    like = likelihood_yes(f_col, eps)
    p_yes = float(p @ like)
    now = set(ranking(p, k).tolist())
    new = lambda post: len(set(ranking(post, k).tolist()) - now)
    return p_yes * new(p * like) + (1 - p_yes) * new(p * (1 - like))

def dialogue_config():
    """Réglages de l'application, écrits par scripts/experiment.py (graines de développement)."""
    return json.loads(CONFIG.read_text(encoding="utf-8"))
