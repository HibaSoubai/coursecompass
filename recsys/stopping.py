"""Politique d'arrêt. Une fonction pure de l'historique : la même dans l'application et les expériences.

history[n] décrit la croyance après n questions posées :
    mass        somme des 5 plus grandes probabilités (confiance DU MODÈLE, pas une précision mesurée)
    top5        indices des 5 premiers cours
    change      distance en variation totale avec la distribution précédente (0 à 1)
    informative False si la réponse était « peu importe » : elle ne prouve aucune stabilité
"""
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class StoppingConfig:
    rule: str = "fixed"       # fixed | confidence | stability | plateau | combined
    max_questions: int = 10
    min_questions: int = 3
    mass: float = 0.6         # confidence, combined
    turns: int = 2            # stability, plateau, combined : réponses informatives consécutives
    overlap: int = 5          # stability, combined : cours communs entre deux top-5 successifs
    change: float = 0.05      # plateau

    def to_dict(self):
        return asdict(self)

def _recent(history, turns):
    """Les `turns` dernières transitions informatives : liste de paires (avant, après)."""
    pairs = [(history[i - 1], history[i]) for i in range(1, len(history)) if history[i]["informative"]]
    return pairs[-turns:] if len(pairs) >= turns else []

def decide(history, config):
    """Retourne la raison de l'arrêt, ou None s'il faut continuer."""
    n = len(history) - 1
    if n >= config.max_questions:      # le budget est toujours respecté
        return "budget"
    if config.rule == "fixed" or n < config.min_questions:
        return None
    confident = history[-1]["mass"] >= config.mass
    pairs = _recent(history, config.turns)
    stable = bool(pairs) and all(len(set(a["top5"]) & set(b["top5"])) >= config.overlap for a, b in pairs)
    if config.rule == "confidence" and confident:
        return "confidence"
    if config.rule == "stability" and stable:
        return "stability"
    if config.rule == "combined" and confident and stable:
        return "combined"
    if config.rule == "plateau" and pairs and all(b["change"] < config.change for _, b in pairs):
        return "plateau"
    return None
