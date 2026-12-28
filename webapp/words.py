"""Comprendre les mots de l'utilisateur à partir du catalogue MIT (sans LLM).

  * un mot présent dans des descriptions de cours devient un indice (mise à jour bayésienne) ;
  * un mot absent est signalé à l'utilisateur, à qui l'on demande de reformuler ;
  * « c'est quoi X ? » : on répond avec de vrais cours du catalogue, sans inventer de définition.
"""
import re
import numpy as np
from . import nlu

HELP = re.compile(r"(c'?est quoi|qu'?est[- ]ce qu[e'] ?(c'?est )?|que veut dire|ca veut dire quoi|"
                  r"je ne comprends? pas|je comprends pas|j'ai pas compris|je n'ai pas compris|explique[rz]?( moi)?)")

# Mots courants des réponses (français et anglais) : jamais traités comme un sujet.
COMMON = set("""
a alors aussi autre aucun aucune avec avoir bases beaucoup bien bon car cas ces cette chose comme comment
concret cours dans de des deja depend deux dire domaine donc elle encore est et etre examens faire fais fait faut
franchement genre gens interesse interessant il je j'ai jamais la le les leur mais me meme moi moins mon ne ni non
nous on ou oui par parce pas peu peut plait plus plutot pour pourquoi pref prefere preference quand que quel
quelle qui quoi rien sais sait sans sera ses si soit son sont sur surtout ta te tout tous tres trop tu un une veux
voila vois voudrais vraiment vous y zero niveau semestre projet projets theorie pratique travail recherche charge
leger avance introduction master licence apprendre etudier aimerais voulais suis mes ca cela
hmm hmmm euh heu bof hein okay merci bonjour salut trucs machin
the and for with about want like course courses class learn study some more than not yes no maybe
""".split())

def tokens(text):
    """Mots porteurs de sens d'un message (accents retirés)."""
    found = re.findall(r"[a-z][a-z0-9+\-]{2,}", nlu.norm(text))
    return list(dict.fromkeys(w for w in found if w not in COMMON))

class Lexicon:
    def __init__(self, catalog):
        self.catalog = catalog
        self.names = [c["name"].lower() for c in catalog.courses]
        self.texts = [c["name"].lower() + ". " + c["description"].lower() for c in catalog.courses]
        self.cache = {}

    def column(self, word):
        """f(c, mot) dans [0, 1] : présence dans le titre (poids 3) et la description."""
        if word not in self.cache:
            pat = re.compile(rf"(?<![a-z0-9]){re.escape(word)}s?(?![a-z0-9])")
            self.cache[word] = np.array([min((3 * bool(pat.search(n)) + min(len(pat.findall(t)), 4)) / 4, 1.0)
                                         for n, t in zip(self.names, self.texts)])
        return self.cache[word]

    def lookup(self, text):
        """(mots utilisables comme indice, mots absents du catalogue)."""
        known, unknown = [], []
        for word in tokens(text)[:6]:
            n = int((self.column(word) > 0).sum())
            if n == 0:
                unknown.append(word)
            elif n <= 0.15 * len(self.names):          # un mot présent partout ne distingue rien
                known.append((word, n))
        return known, unknown

    def examples(self, col, k=3):
        rating = np.array([c["rating"] or 5.0 for c in self.catalog.courses])
        order = np.argsort(-(col * 10 + rating), kind="stable")
        return [f"{self.catalog.courses[i]['id']} « {self.catalog.courses[i]['name']} »" for i in order[:k] if col[i] > 0]
