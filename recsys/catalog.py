"""Catalogue + matrice de caractéristiques F[cours, question] (Content-Based)."""
import gzip, json, re
from pathlib import Path
import numpy as np
from .subtopics import SUBTOPICS
from .textvec import Tfidf
from .topics import TOPICS, ATTRIBUTES, ATTRIBUTE_ALIASES, topic_question

DATA = Path(__file__).resolve().parent.parent / "data" / "catalog.json.gz"

def _count(pattern, text):
    return len(pattern.findall(text))

def _topic_column(courses, keywords, depts):
    """Degré d'appartenance dans [0, 1] : titre (poids 3), département (2), description (1 par occurrence)."""
    pat = re.compile(keywords.replace(r"\bAI\b", r"\b(?-i:AI)\b"), re.I)
    col = np.zeros(len(courses))
    for i, c in enumerate(courses):
        score = 3 * min(_count(pat, c["name"]), 1) + min(_count(pat, c["description"]), 4)
        score += 2 if c["dept"] in depts else 0
        col[i] = min(score / 4, 1.0)
    return col

def _text_flag(courses, pattern, full=2):
    pat = re.compile(pattern, re.I)
    return np.array([min(_count(pat, c["name"] + ". " + c["description"]) / full, 1.0) for c in courses])

def _attribute_column(courses, key):
    get = lambda fn: np.array([float(fn(c)) for c in courses])
    if key == "level_grad": return get(lambda c: c["level"] == "G")
    if key == "intro":      return _text_flag(courses, r"introduc|fundamentals|basics|no prior|first course", 1)
    if key == "no_prereq":  return get(lambda c: not c["prereqs"])
    if key == "project":    return _text_flag(courses, r"project|hands-on|build |team")
    if key == "lab":        return np.maximum(get(lambda c: min(c["lab_units"] / 3, 1)), _text_flag(courses, r"laborator|experiments?\b"))
    if key == "theory":     return _text_flag(courses, r"theor|proof|formal|foundations|mathematical")
    if key == "design":     return _text_flag(courses, r"design|prototyp|fabricat")
    if key == "discussion": return _text_flag(courses, r"discussion|seminar|readings|debate")
    if key == "research":   return _text_flag(courses, r"research|current literature|recent papers")
    if key == "comm":       return get(lambda c: c["comm"])
    if key == "hass":       return get(lambda c: c["hass"])
    # 0.5 = information absente : la réponse de l'utilisateur ne favorise ni ne pénalise ce cours.
    if key == "light":      return get(lambda c: 0.5 if not c["hours"] else float(np.clip((12 - c["hours"]) / 4, 0, 1)))
    if key == "fall":       return get(lambda c: "FA" in c["terms"])
    if key == "spring":     return get(lambda c: "SP" in c["terms"])
    raise ValueError(key)

class Catalog:
    def __init__(self, path=DATA):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            self.courses = json.load(f)
        self.index = {c["id"]: i for i, c in enumerate(self.courses)}
        self.questions, columns = [], []
        for tid, label, keywords, depts, aliases in TOPICS:
            self.questions.append({"id": tid, "label": label, "text": topic_question(label), "kind": "topic", "aliases": aliases})
            columns.append(_topic_column(self.courses, keywords, depts))
        for parent, subs in SUBTOPICS.items():
            depts = next(t[3] for t in TOPICS if t[0] == parent)
            column = columns[[q["id"] for q in self.questions].index(parent)]
            for sid, label, keywords, aliases, _ in subs:
                self.questions.append({"id": sid, "label": label, "text": topic_question(label), "kind": "topic",
                                       "parent": parent,
                                       # le libellé court est reconnu : une suggestion cliquée est toujours comprise
                                       "aliases": aliases + [re.sub(r"^(l'|le |la |les |une |un )", "", label)]})
                # Un sous-thème n'a de sens qu'à l'intérieur de son domaine : on annule les homonymes ailleurs.
                columns.append(_topic_column(self.courses, keywords, []) * (column > 0))
        for aid, label, text in ATTRIBUTES:
            self.questions.append({"id": aid, "label": label, "text": text, "kind": "attribute",
                                   "aliases": ATTRIBUTE_ALIASES.get(aid, [])})
            columns.append(_attribute_column(self.courses, aid))
        self.F = np.column_stack(columns)
        self.qindex = {q["id"]: j for j, q in enumerate(self.questions)}
        self.vectorizer = Tfidf(min_df=2, max_df=0.4)
        self.tfidf = self.vectorizer.fit_transform([c["name"] + ". " + c["name"] + ". " + c["description"] for c in self.courses])

    def __len__(self):
        return len(self.courses)

    def text_similarity(self, text):
        """Similarité cosinus TF-IDF entre un texte libre (anglais) et chaque cours."""
        if not text.strip():
            return np.zeros(len(self))
        return self.tfidf.dot(self.vectorizer.transform(text))

    def similar_to(self, i):
        return self.tfidf.dot(self.tfidf.row(i))
