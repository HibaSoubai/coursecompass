"""Transforme une réponse libre en preuves pondérées. Ne choisit jamais de question ni de cours.

Modes : rules (règles seules), llm (LLM d'abord, règles en secours), hybrid (par défaut : les règles
d'abord, le LLM seulement si elles ne comprennent rien, pour économiser le quota).
Résultat : {'main': yes|no|skip|None, 'effects': {id: (yes|no, poids)}, 'source': rules|llm}
"""
from . import llm, nlu, openq

def _rules(message, q, options, questions, legacy):
    t = nlu.norm(message).strip(" .!?")
    if legacy:                                   # anciennes conversations : question oui/non
        bare = nlu.parse_answer(message)
        if bare in ("yes", "no", "skip"):
            return bare, {q["id"]: (bare, 1.0)} if bare != "skip" else {}
    if q["kind"] == "attribute":
        return openq.parse_attribute(message, q)
    return openq.parse_topics(message, q, options, questions)

def _from_llm(message, q, options, questions, history):
    if q["kind"] == "topic":
        label = {x["id"]: x["label"] for x in questions}
        keys = {k: label[k] for k in [q["id"]] + list(options)}
        found = llm.understand_choice(message, keys, questions, history)
        if not found:
            return None
        choice, w, prefs = found["choice"], found["strength"], found["preferences"]
        offered = list(keys)
        if choice in offered:
            effects = {k: ("yes" if k == choice else "no", w if k == choice else openq.SOFT_NO) for k in offered}
        elif choice == "neither":
            effects = {k: ("no", openq.NONE_OF_THEM) for k in offered}
        elif choice == "both":
            return "skip", {}
        else:
            effects = {}
        effects.update({k: (v, 0.85) for k, v in prefs.items() if k not in effects})
        if not effects:
            return None
        main = effects.get(q["id"])
        return (main[0] if main else "skip"), effects
    spec = openq.SEASON_QUESTION if q["id"] in openq.SEASONS else openq.ATTRIBUTES[q["id"]][0]
    first, second = (("l'automne", "le printemps") if q["id"] in openq.SEASONS else openq.ATTRIBUTES[q["id"]][1])
    found = llm.understand_choice(message, {"first": first, "second": second}, questions, history, spec)
    if not found:
        return None
    choice, w = found["choice"], found["strength"]
    if choice == "first":
        return "yes", {q["id"]: ("yes", w)}
    if choice == "second":
        return "no", {q["id"]: ("no", w)}
    if choice in ("both", "neither"):
        return "skip", {}
    return None

def interpret(message, q, options, questions, history=(), mode="hybrid", legacy=False):
    """q : question en cours (dict du catalogue) ; options : autres thèmes proposés dans la même question."""
    order = ("llm", "rules") if mode == "llm" else ("rules",) if mode == "rules" else ("rules", "llm")
    for source in order:
        if source == "rules":
            main, effects = _rules(message, q, options, questions, legacy)
            if not legacy:     # une réponse à côté de la question apporte quand même des informations
                effects = {**openq.volunteered(message, questions, skip=set(effects)), **effects}
        else:
            out = _from_llm(message, q, options, questions, history)
            main, effects = out if out else (None, {})
        if main is not None or effects:
            return {"main": main, "effects": effects, "source": source}
    return {"main": None, "effects": {}, "source": "rules"}
