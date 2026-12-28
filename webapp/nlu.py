"""Compréhension des réponses SANS LLM (règles et mots-clés). C'est aussi le mode de secours."""
import re, unicodedata

def norm(s):
    s = unicodedata.normalize("NFD", s.lower().replace("’", "'"))
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")

UNCLEAR = r"ca depend|oui et non|peut[- ]etre|maybe|oui mais pas|hmm+|c'est quoi"
SKIP = r"peu importe|je ne sais pas|sais pas|aucune idee|passe[rz]?|indifferent|egal|ca m'est egal|don'?t know|not sure|skip"
NO = r"non|no|nan|nope|pas vraiment|pas du tout|pas trop|jamais|surtout pas|plutot non|ca ne m'interesse pas|je prefere eviter|je ne (veux|prefere|souhaite) pas|j'aime pas|je n'aime pas"
YES = r"oui|ouais|yes|yeah|yep|si|bien sur|absolument|tout a fait|exactement|volontiers|carrement|d'accord|ok|beaucoup|j'adore|j'adorerais|j'aime bien|plutot oui|avec plaisir|je suis partant|ca m'interesse|why not|pourquoi pas"

def parse_answer(text):
    """'yes' | 'no' | 'skip' | 'unclear' | None pour une réponse courte à une question oui/non."""
    t = norm(text).strip(" .!?")
    if len(t.split()) > 6:
        return None
    for value, pattern in (("unclear", UNCLEAR), ("skip", SKIP), ("no", NO), ("yes", YES)):
        if re.match(rf"^({pattern})\b", t):
            return value
    return None

def starts_with_yes_no(text):
    return bool(re.match(r"\W*(oui|non|yes|no)\b", norm(text)))

NEGATION = r"\b(pas|sans|sauf|aucun|aucune|ni|jamais|deteste|eviter|not|no|without|except)\b"

def find_alias(alias, clause):
    """Position d'un alias dans une proposition normalisée. « ai » ne doit pas être lu dans « j'ai »."""
    for m in re.finditer(rf"(?<!\w){re.escape(norm(alias))}(?!\w)", clause):
        if norm(alias) == "ai" and clause[max(m.start() - 1, 0):m.start()] == "'":
            continue
        return m
    return None

def extract_preferences(text, questions):
    """Repère les thèmes cités dans un message libre : {id_question: 'yes' | 'no'}."""
    found = {}
    for clause in re.split(r"[,.;!?]|\bmais\b|\bbut\b", norm(text)):
        for q in questions:
            for alias in q["aliases"]:
                m = find_alias(alias, clause)
                if m:
                    found[q["id"]] = "no" if re.search(NEGATION, clause[:m.start()]) else "yes"
                    break
    return found

SKILL = r"\b(je sais|je maitrise|je connais|competences? en|experience en|deja fait|i know)\b"

def extract_profile(text, questions):
    """Description libre du début : thèmes d'intérêt, compétences, niveau, autres préférences."""
    interests, skills, prefs, level = [], [], {}, ""
    # « je sais programmer et je m'intéresse à la santé » : une proposition par « je ».
    for clause in re.split(r"[,.;!?]|\bmais\b|\bbut\b|\b(?=je |j['’])", text, flags=re.I):
        found = extract_preferences(clause, questions)
        for q in questions:
            value = found.get(q["id"])
            if value is None:
                continue
            if q["kind"] == "topic" and re.search(SKILL, norm(clause)):
                skills.append(q["id"])
            elif q["kind"] == "topic" and value == "yes":
                interests.append(q["id"])
            else:
                prefs[q["id"]] = value
    t = norm(text)
    if re.search(r"\b(master|doctorat|phd|graduate)\b", t):
        level = "G"
    elif re.search(r"\b(licence|bachelor|undergraduate|debutante?|premiere annee)\b", t):
        level = "U"
    return {"interests": interests, "skills": skills, "preferences": prefs, "level": level}

# ---------- réponses graduées en langage libre ----------
HEDGE = r"un peu|plutot|assez|sans doute|peut-etre|probablement|legerement|a peu pres|moyennement|pas mal|i guess|kind of|somewhat"
STRONG = r"tres|vraiment|absolument|surtout|beaucoup|adore|passionn\w*|imperativement|clairement|a fond|principalement|definitely|really|love"

def strength(clause):
    """Force de l'opinion exprimée dans une proposition : 1,0 catégorique · 0,85 neutre · 0,6 nuancé."""
    t = norm(clause)
    if re.search(rf"\b({STRONG})\b", t):
        return 1.0
    return 0.6 if re.search(rf"\b({HEDGE})\b", t) else 0.85

def _typo_match(clause, alias_index):
    """Tolère une faute de frappe (« robtique » → robotique) pour les mots d'au moins 6 lettres."""
    import difflib
    for word in re.findall(r"[a-z]{6,}", clause):
        hit = difflib.get_close_matches(word, alias_index, n=1, cutoff=0.86)
        if hit:
            return alias_index[hit[0]], clause.find(word)
    return None

def extract_graded(text, questions):
    """Comme extract_preferences, mais avec la force : {id: ('yes'|'no', poids)}."""
    aliases = {}
    for q in questions:
        for a in q["aliases"]:
            if re.fullmatch(r"[a-z]+", norm(a)):
                aliases.setdefault(norm(a), q["id"])
    found, carry = {}, False
    for clause in re.split(r"[,.;!?]|\bmais\b|\bbut\b|\bet\b|\band\b", norm(text)):
        # « pas de finance et de marketing » : la négation continue après « et de / et d' ».
        negated_before = carry and bool(re.match(r"\s*(de |d'|du |des )", clause))
        hits = {}
        for q in questions:
            for alias in q["aliases"]:
                m = find_alias(alias, clause)
                if m:
                    hits[q["id"]] = m.start()
                    break
        if not hits:
            typo = _typo_match(clause, aliases)
            if typo:
                hits[typo[0]] = max(typo[1], 0)
        for qid, pos in hits.items():
            value = "no" if negated_before or re.search(NEGATION, clause[:pos]) else "yes"
            found[qid] = (value, strength(clause))
        carry = bool(re.search(NEGATION, clause))
    return found
