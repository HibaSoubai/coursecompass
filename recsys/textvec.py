"""TF-IDF en numpy pur (sans scikit-learn, bloqué sur certains postes Windows).

Reproduit TfidfVectorizer(stop_words="english", min_df=2, max_df=0.4, sublinear_tf=True) :
mêmes mots, mêmes poids (1 + ln tf) · (ln((1+n)/(1+df)) + 1), vecteurs normalisés (norme L2).
tests/test_textvec.py le vérifie contre scikit-learn quand il est installé.
"""
import re
from pathlib import Path
import numpy as np

TOKEN = re.compile(r"(?u)\b\w\w+\b")
STOP = frozenset((Path(__file__).with_name("stopwords_en.txt")).read_text().split())

def tokens(text):
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]

class Matrix:
    """Matrice creuse par lignes (CSR minimale) : seul ce dont l'application a besoin."""
    def __init__(self, indptr, indices, data, n_cols):
        self.indptr, self.indices, self.data, self.shape = indptr, indices, data, (len(indptr) - 1, n_cols)

    def dot(self, vec):
        """Produit matrice · vecteur dense (une valeur par ligne)."""
        prod = self.data * vec[self.indices]
        out = np.zeros(self.shape[0])
        nonempty = np.diff(self.indptr) > 0
        out[nonempty] = np.add.reduceat(prod, self.indptr[:-1][nonempty])
        return out

    def row(self, i):
        v = np.zeros(self.shape[1])
        a, b = self.indptr[i], self.indptr[i + 1]
        v[self.indices[a:b]] = self.data[a:b]
        return v

    def toarray(self, dtype=np.float32):
        out = np.zeros(self.shape, dtype)
        rows = np.repeat(np.arange(self.shape[0]), np.diff(self.indptr))
        out[rows, self.indices] = self.data
        return out

class Tfidf:
    def __init__(self, min_df=2, max_df=0.4):
        self.min_df, self.max_df = min_df, max_df

    def fit_transform(self, docs):
        counts = [{} for _ in docs]
        for c, d in zip(counts, docs):
            for t in tokens(d):
                c[t] = c.get(t, 0) + 1
        df = {}
        for c in counts:
            for t in c:
                df[t] = df.get(t, 0) + 1
        n = len(docs)
        keep = sorted(t for t, k in df.items() if k >= self.min_df and k <= self.max_df * n)
        self.vocab = {t: i for i, t in enumerate(keep)}
        self.idf = np.array([np.log((1 + n) / (1 + df[t])) + 1 for t in keep])
        indptr, indices, data = [0], [], []
        for c in counts:
            ids = sorted(self.vocab[t] for t in c if t in self.vocab)
            tf = {self.vocab[t]: v for t, v in c.items() if t in self.vocab}
            w = np.array([(1 + np.log(tf[i])) * self.idf[i] for i in ids])
            if len(w):
                w /= np.linalg.norm(w)
            indices += ids
            data += w.tolist()
            indptr.append(len(indices))
        return Matrix(np.array(indptr), np.array(indices, dtype=np.int64), np.array(data), len(keep))

    def transform(self, text):
        """Vecteur dense normalisé d'un texte (zéros si aucun mot connu)."""
        v = np.zeros(len(self.vocab))
        for t in tokens(text):
            if t in self.vocab:
                v[self.vocab[t]] += 1
        nz = v > 0
        v[nz] = (1 + np.log(v[nz])) * self.idf[nz]
        norm = np.linalg.norm(v)
        return v / norm if norm else v
