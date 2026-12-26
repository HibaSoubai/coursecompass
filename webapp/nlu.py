"""Compréhension des réponses SANS LLM (règles et mots-clés). C'est aussi le mode de secours."""
import re, unicodedata

def norm(s):
    s = unicodedata.normalize("NFD", s.lower().replace("’", "'"))
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")

SKIP = r"peu importe|je ne sais pas|sais pas|aucune idee|ca depend|bof|passe[rz]?|indifferent|egal|don'?t know|not sure|skip|maybe|peut[- ]etre"
NO = r"non|no|nan|nope|pas vraiment|pas du tout|pas trop|jamais|je ne (veux|prefere|souhaite) pas|j'aime pas|je n'aime pas"
YES = r"oui|ouais|yes|yeah|yep|si|bien sur|absolument|tout a fait|exactement|volontiers|carrement|d'accord|ok|beaucoup|j'adore|j'aime bien|plutot oui|why not|pourquoi pas"

def parse_answer(text):
    """'yes' | 'no' | 'skip' | None pour une réponse courte à une question oui/non."""
    t = norm(text).strip(" .!?")
    if len(t.split()) > 6:
        return None
    for value, pattern in (("skip", SKIP), ("no", NO), ("yes", YES)):
        if re.match(rf"^({pattern})\b", t):
            return value
    return None

def starts_with_yes_no(text):
    return bool(re.match(r"\W*(oui|non|yes|no)\b", norm(text)))

NEGATION = r"\b(pas|sans|sauf|aucun|aucune|ni|jamais|deteste|eviter|not|no|without|except)\b"

def extract_preferences(text, questions):
    """Repère les thèmes cités dans un message libre : {id_question: 'yes' | 'no'}."""
    found = {}
    for clause in re.split(r"[,.;!?]|\bmais\b|\bbut\b", norm(text)):
        for q in questions:
            for alias in q["aliases"]:
                m = re.search(rf"(?<!\w){re.escape(norm(alias))}(?!\w)", clause)
                if m:
                    found[q["id"]] = "no" if re.search(NEGATION, clause[:m.start()]) else "yes"
                    break
    return found
