"""Questions ouvertes : formulation et compréhension de réponses en langage libre.

Le moteur (recsys) choisit TOUJOURS la question par calcul. Ce module ne fait que :
  * formuler la question choisie sous forme ouverte (choix entre pôles, ou thèmes à comparer) ;
  * transformer la réponse libre en preuves pondérées {id_question: (oui|non, poids)}.

Une réponse devient une preuve douce : « plutôt la robotique » pèse moins que « j'adore la robotique »,
et choisir un thème parmi trois est un indice faible (poids 0,3) contre les deux autres.
"""
import re
from . import nlu

SOFT_NO = 0.3        # thèmes proposés mais non choisis : indice faible
NONE_OF_THEM = 0.7   # « aucun de ces thèmes »
ALL_OF_THEM = 0.6    # « tout m'intéresse »

SKIP = re.compile(r"^(peu importe|je ne sais pas|sais pas|aucune idee|indifferent|ca m'est egal|egal|"
                  r"pas de preference|aucune preference|don'?t know|not sure|skip|passe[rz]?)\b")
BOTH = re.compile(r"\b(les deux|ca depend|un peu des deux|melange|indifferent|peu importe|"
                  r"n'importe|les 2|both|either)\b")
ALL = re.compile(r"^(tout|tous|toutes|les (deux|trois)|un peu de tout|tout m'interesse|je les aime tous)\b")
NONE = re.compile(r"\b(aucun|aucune|rien de (tout )?(ca|cela)|ni l'un ni l'autre|nothing|none)\b")

# id -> (question ouverte, suggestions cliquables, mots « oui », mots « non »)
# « oui » = la PREMIÈRE option de la question ; « non » = la seconde.
ATTRIBUTES = {
    "level_grad": ("Quel niveau visez-vous : un cours d'initiation de licence, ou un cours avancé de master ?",
                   ["un cours de licence", "un cours avancé de master"],
                   r"avance|master|doctorat|graduate|approfondi|pointu|expert|phd|advanced",
                   r"licence|initiation|debutant|undergraduate|introductif|introduction|premiere annee|simple|facile"),
    "intro": ("Partez-vous de zéro avec un cours d'introduction, ou avez-vous déjà des bases dans ce domaine ?",
              ["je pars de zéro", "j'ai déjà des bases"],
              r"zero|debutant|introduction|introductif|decouvrir|decouverte|from scratch|rien connu|aucune connaissance|commencer",
              r"bases?|connais deja|experience|connaissances|maitrise|niveau avance"),
    "no_prereq": ("Êtes-vous prêt à suivre un cours qui suppose des prérequis, ou cherchez-vous un cours directement accessible ?",
                  ["un cours directement accessible", "les prérequis ne me gênent pas"],
                  r"(sans|pas de|aucun|zero) prerequis|accessible|directement|ouvert a tous|sans condition",
                  r"pret|ne me genent? pas|pas de souci|pas un probleme|j'ai les prerequis|prerequis ok"),
    "project": ("Apprenez-vous mieux en réalisant un projet concret, ou avec des cours magistraux et des examens ?",
                ["un projet concret", "des cours et des examens"],
                r"projets?|concret|pratique|realiser|construire|hands-on",
                r"magistra\w*|examens?|cours classiques?|theorique|lectures?"),
    "lab": ("Voulez-vous manipuler en laboratoire ou en atelier, ou plutôt travailler sur ordinateur et sur papier ?",
            ["en laboratoire ou atelier", "sur ordinateur et sur papier"],
            r"laboratoire|labo|atelier|manipuler|experiences?|tp|travaux pratiques|materiel",
            r"ordinateur|papier|theorie|ecran|code"),
    "theory": ("Quelle approche vous attire : théorique et rigoureuse (preuves, modèles), ou plutôt appliquée et concrète ?",
               ["théorique et rigoureuse", "appliquée et concrète"],
               r"theori\w+|rigoureu\w+|preuves?|formel\w*|abstrait|maths?|mathematiques?|modeles?",
               r"applique\w*|concret\w*|pratique|terrain|reel\w*"),
    "design": ("Préférez-vous concevoir et fabriquer quelque chose (prototype, produit), ou analyser et comprendre l'existant ?",
               ["concevoir et fabriquer", "analyser et comprendre"],
               r"concevoir|fabriquer|construire|creer|prototypes?|produits?|inventer|bricoler",
               r"analyser|comprendre|etudier|observer|existant"),
    "discussion": ("Préférez-vous débattre à partir de lectures en séminaire, ou travailler sur des exercices et des calculs ?",
                   ["débattre et lire", "exercices et calculs"],
                   r"debat\w*|discussions?|lectures?|seminaires?|lire|discuter|arguments?",
                   r"exercices?|calculs?|problemes?|resoudre|equations?"),
    "research": ("Voulez-vous découvrir les recherches récentes, ou consolider des connaissances bien établies ?",
                 ["les recherches récentes", "des connaissances établies"],
                 r"recherches?|recents?|articles?|publications?|innovant\w*|nouveaute\w*|pointe",
                 r"consolider|etabli\w*|classique|fondamentaux|solides?|traditionnel\w*|acquis"),
    "comm": ("Voulez-vous un cours où l'on rédige et présente beaucoup, à l'écrit et à l'oral, ou plutôt un cours technique sans trop de rédaction ?",
             ["rédiger et présenter", "plutôt technique"],
             r"redig\w+|redaction|presenter|presentations?|oral|ecrit|expression|communication|expos\w+",
             r"technique|sans redaction|peu de redaction|calculs?|code"),
    "hass": ("Êtes-vous attiré par les sciences et l'ingénierie, ou plutôt par les humanités, les arts et les sciences sociales ?",
             ["les humanités et les arts", "les sciences et l'ingénierie"],
             r"humanites?|arts?|sciences sociales|litterature|histoire|philosophie|langues?|musique|sociale?s?",
             r"sciences?|ingenierie|ingenieur|technique|technologie|maths?|informatique|physique"),
    "light": ("Quelle charge de travail acceptez-vous : un cours léger, ou un cours exigeant qui prend beaucoup de temps ?",
              ["un cours léger", "un cours exigeant"],
              r"leger|legere|peu de travail|tranquille|souple|pas trop de travail|facile|raisonnable|moins de travail",
              r"exigeant\w*|beaucoup de travail|intense|lourd\w*|charge elevee|challenge|difficile|defi"),
}
SEASONS = {"fall": r"automne|fall|septembre", "spring": r"printemps|spring|janvier|fevrier"}
SEASON_QUESTION = "Pour quel semestre : automne ou printemps ?"
SEASON_SUGGEST = ["au semestre d'automne", "au printemps"]

def short(label):
    return re.sub(r"^(l'|le |la |les )", "", label)

def question_text(q, options, questions):
    """Texte de la question ouverte pour la question choisie q (+ thèmes comparés)."""
    if q["kind"] == "topic":
        if not options:
            return f"Et ceci, est-ce que cela vous attire : {q['label']} ? Répondez avec vos mots."
        labels = [q["label"]] + [questions[o]["label"] for o in options]
        listed = ", ".join(labels[:-1]) + " ou " + labels[-1] if len(labels) > 1 else labels[0]
        return (f"Qu'est-ce qui vous attire le plus : {listed} ? "
                "Répondez avec vos mots, ou citez autre chose si cela vous parle davantage.")
    if q["id"] in SEASONS:
        return SEASON_QUESTION
    return ATTRIBUTES[q["id"]][0]

def suggestions(q, options, questions):
    """Propositions à insérer dans la zone de texte (jamais envoyées d'office)."""
    if q["kind"] == "topic":
        return [short(q["label"])] + [short(questions[o]["label"]) for o in options]
    return SEASON_SUGGEST if q["id"] in SEASONS else ATTRIBUTES[q["id"]][1]

def why(share):
    """Pourquoi cette question : part des cours probables concernés (information du modèle, pas un score caché)."""
    pct = round(100 * share)
    return f"Cette question départage vos cours probables : environ {pct} % d'entre eux sont concernés."

def _hits(pattern, text):
    """Occurrences d'un motif ; une négation juste avant (« pas de projet ») inverse le sens."""
    n_pos = n_neg = 0
    for m in re.finditer(rf"(?<!\w)({pattern})(?!\w)", text):
        before = " ".join(text[:m.start()].split()[-3:])
        if re.search(nlu.NEGATION, before):
            n_neg += 1
        else:
            n_pos += 1
    return n_pos, n_neg

def _pole(text, yes_pat, no_pat):
    """Compte les mots de chaque pôle ; les expressions « oui » sont retirées avant de chercher les « non »."""
    yp, yn = _hits(yes_pat, text)
    rest = re.sub(rf"(?<!\w)({yes_pat})(?!\w)", " ", text)
    np_, nn = _hits(no_pat, rest)
    return yp + nn, np_ + yn

def parse_attribute(text, q):
    """-> (valeur principale yes|no|skip|None, effets {id: (valeur, poids)})."""
    t = nlu.norm(text).strip(" .!?")
    w = nlu.strength(text)
    if q["id"] in SEASONS:
        fall = _hits(SEASONS["fall"], t)[0] > 0
        spring = _hits(SEASONS["spring"], t)[0] > 0
        if fall == spring:
            return ("skip", {}) if (fall or BOTH.search(t) or SKIP.match(t)) else (None, {})
        chosen, other = ("fall", "spring") if fall else ("spring", "fall")
        effects = {chosen: ("yes", w), other: ("no", w * 0.8)}
        return effects[q["id"]][0], effects
    if SKIP.match(t):
        return "skip", {}
    _, _, yes_pat, no_pat = ATTRIBUTES[q["id"]]
    yes, no = _pole(t, yes_pat, no_pat)
    if yes and not no:
        return "yes", {q["id"]: ("yes", w)}
    if no and not yes:
        return "no", {q["id"]: ("no", w)}
    if BOTH.search(t) or (yes and no):
        return "skip", {}                      # « les deux », « ça dépend » : aucune préférence nette
    return None, {}

def parse_topics(text, q, options, questions):
    """Réponse à « qu'est-ce qui vous attire le plus : A, B ou C ? » -> (principal, effets)."""
    t = nlu.norm(text).strip(" .!?")
    offered = [q["id"]] + list(options)
    if SKIP.match(t):
        return "skip", {}
    bare = nlu.parse_answer(text) if len(t.split()) <= 3 else None
    if bare == "no" and not nlu.extract_graded(text, questions):      # « non » : aucun des thèmes proposés
        return "no", {k: ("no", NONE_OF_THEM) for k in offered}
    if bare == "yes" and len(offered) == 1:
        return "yes", {q["id"]: ("yes", 0.85)}
    mentions = nlu.extract_graded(text, questions)
    # Suggestion cliquée (libellé exact d'un choix proposé) : aucune ambiguïté possible.
    clicked = [x["id"] for x in questions if x["id"] in offered and nlu.norm(short(x["label"])) == t]
    if clicked:
        mentions = {clicked[0]: ("yes", 0.85)}
    chosen = [k for k, (v, _) in mentions.items() if v == "yes" and k in offered]
    if ALL.match(t) and not mentions:
        return "yes", {k: ("yes", ALL_OF_THEM) for k in offered}
    if NONE.search(t) and not chosen:
        effects = {k: ("no", NONE_OF_THEM) for k in offered}
        effects.update({k: v for k, v in mentions.items()})
        return "no", effects
    if not mentions:
        return None, {}
    effects = dict(mentions)
    if chosen:                                   # choisir un thème = léger indice contre les autres proposés
        for k in offered:
            effects.setdefault(k, ("no", SOFT_NO))
    main = effects.get(q["id"])
    return (main[0] if main else "skip"), effects

SAFE_VOLUNTEERED = ("light", "level_grad", "lab", "project")   # motifs assez nets pour être déduits d'une phrase hors sujet

def volunteered(text, questions, skip=()):
    """Informations données sans qu'on les demande : thèmes cités, et quelques préférences sans ambiguïté."""
    found = {k: v for k, v in nlu.extract_graded(text, questions).items() if k not in skip}
    t = nlu.norm(text)
    w = nlu.strength(text) * 0.8
    for qid in SAFE_VOLUNTEERED:
        if qid in skip or qid in found:
            continue
        yes, no = _pole(t, ATTRIBUTES[qid][2], ATTRIBUTES[qid][3])
        if yes and not no:
            found[qid] = ("yes", w)
        elif no and not yes:
            found[qid] = ("no", w)
    for qid, pat in SEASONS.items():
        if qid not in skip and qid not in found and _hits(pat, t)[0]:
            other = "spring" if qid == "fall" else "fall"
            found[qid] = ("yes", w)
            if other not in skip:
                found.setdefault(other, ("no", w * 0.8))
    return found
