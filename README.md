# CourseCompass : recommandation conversationnelle de cours MIT avec Active Learning

## 1. Lancer l'application (Python 3.10 ou plus)

```bash
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt
python run.py                      # puis ouvrir http://127.0.0.1:5000
```

Créez un compte sur la page d'accueil. Tout fonctionne **sans clé API**.

### Activer un LLM (facultatif)
Copiez `.env.example` en `.env`, puis renseignez **une** solution :

| Fournisseur | Réglage | Modèle par défaut |
|---|---|---|
| Groq | `GROQ_API_KEY=...` (console.groq.com) | `openai/gpt-oss-20b` |
| Gemini | `GEMINI_API_KEY=...` (aistudio.google.com) | `gemini-3.5-flash-lite` |
| Ollama (local) | `LLM_PROVIDER=ollama`, après `ollama pull llama3.2` | `llama3.2` |

Les noms de modèles changent souvent : `LLM_MODEL=...` permet d'en choisir un autre.
Avec Groq ou Gemini, les messages du chat sont envoyés à ce service.
Les offres gratuites ont des quotas ; au-delà, l'application repasse sur les règles.

## 2. Organisation du code

| Fichier | Rôle | Notion du module |
|---|---|---|
| `recsys/topics.py` | les 59 questions | élicitation des préférences |
| `recsys/catalog.py` | matrice cours × caractéristiques, TF-IDF | Content-Based Filtering |
| `recsys/engine.py` | probabilités, Bayes, 4 stratégies | Active Learning |
| `recsys/simulate.py` | faux utilisateurs, métriques | évaluation hors ligne |
| `webapp/server.py` | API, comptes, dialogue | système conversationnel |
| `webapp/nlu.py`, `llm.py` | compréhension et reformulation | interface en langage naturel |

Commencez la lecture par `engine.py` : c'est le plus court et le plus important.

## 3. Fonctionnement

1. **Catalogue.** Chaque cours `c` a une valeur `f(c,q)` dans [0,1] pour chaque question `q`.
   Thèmes : mots-clés (titre x3, description x1) et département (x2), score divisé par 4, plafonné à 1.
2. **Probabilités de départ.** `p(c)` vient du profil : intérêts, compétences, niveau,
   objectifs (similarité cosinus TF-IDF) et un léger bonus d'évaluation.
3. **Réponse.** `P(oui|c,q) = 0.1 + 0.8 f(c,q)`, puis `p'(c) ∝ p(c) P(réponse|c,q)`.
4. **Question suivante.**

| Stratégie | Score maximisé |
|---|---|
| Random | aucun (tirage au hasard) |
| Uncertainty | entropie de la réponse, `H(P(oui))` |
| EIG | `H(p) - Σ_r P(r) H(p sachant r)` |
| ERI | `Σ_r P(r) M(p sachant r) - M(p)`, avec `M` = somme des 5 plus grandes probabilités |

5. **Arrêt.** Nombre maximal de questions, ou `M(p)` supérieur au seuil.

Pas de filtrage collaboratif : le catalogue ne contient aucune interaction étudiant-cours.
Pas de Deep Learning : un modèle simple reste explicable et calcule une question en quelques millisecondes.

### Exemple à refaire à la main
Deux cours équiprobables, `f = (1, 0)`. `P(oui|c) = (0.9, 0.1)`, `P(oui) = 0.5`.
Après « oui » : `p = (0.9, 0.1)`. EIG = `H(0.5) - H(0.9)` = 1 - 0.469 = **0.531 bit**.

## 4. Évaluation

```bash
python scripts/evaluate.py --profiles 200
```

200 profils, graine 42, 10 questions max, seuil 0,6, bruit 5 %, « je ne sais pas » 5 % :

| Stratégie | Questions | Hit@5 | NDCG@5 | Récupération@10 |
|---|---|---|---|---|
| Random | 10,00 | 0,355 | 0,192 | 0,510 |
| Uncertainty | 9,95 | 0,670 | 0,395 | 0,755 |
| EIG | 9,95 | 0,635 | 0,373 | 0,715 |
| ERI | 9,97 | 0,630 | 0,377 | 0,730 |

**Lecture.** Les trois stratégies actives font nettement mieux que Random. Leurs écarts sont
faibles et changent avec la graine (avec la graine 7, ERI passe en tête) : on ne peut pas
déclarer un vainqueur. Avec 15 % de bruit et 15 % de « je ne sais pas », Hit@5 tombe vers 0,30.

**Limites.**
- Les réponses simulées viennent des mêmes caractéristiques `f(c,q)` que celles du système :
  les résultats sont optimistes. De vrais étudiants feraient probablement baisser les scores.
- Les thèmes sont détectés par mots-clés, avec des erreurs possibles.
- Le seuil 0,6 est rarement atteint en 10 questions : l'arrêt vient surtout du budget.
- Les descriptions de cours sont en anglais : écrivez les objectifs du profil en anglais.

**Pistes d'expérience** : seuil 0,3 ; budgets de 5, 10 et 20 questions ; plusieurs graines avec
intervalle de confiance ; `eps` différent ; nouveaux thèmes ; test avec de vrais étudiants.

## 5. Tests

```bash
python -m pytest -q
```

## 6. Données

`data/catalog.json.gz` (2 683 cours) est construit à partir des fichiers publics de
[Hydrant](https://github.com/sipb/hydrant), projet du MIT SIPB (licence GPL v3), semestres 2023 à 2026.
Sont retirés : thèses, sujets spéciaux, stages, doublons co-listés, descriptions trop courtes,
cours absents depuis 2025. Ce n'est pas un jeu de données officiel du MIT.
Pour le reconstruire : `python scripts/build_catalog.py chemin/vers/hydrant/public`.

## 7. Portée
Application conçue pour un usage local (cours, démonstration). Une mise en ligne demanderait
au minimum HTTPS, un vrai serveur WSGI et une limitation des tentatives de connexion.
