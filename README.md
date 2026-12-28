# CourseCompass : recommandation conversationnelle de cours MIT avec Active Learning

## 1. Lancer l'application (Python 3.10 ou plus)

```bash
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements.txt
python run.py                      # puis ouvrir http://127.0.0.1:5000
```

Sur la page d'accueil, l'onglet **Créer un compte** (nom, mot de passe, confirmation, niveau et intérêts facultatifs) est distinct de l'onglet **Se connecter**. Tout fonctionne **sans clé API**.

scikit-learn et scipy ne sont plus nécessaires pour l'application (TF-IDF en numpy, `recsys/textvec.py`). Ils ne servent qu'aux scripts d'expériences : `pip install -r requirements-research.txt`.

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

## 2. Deux espaces

| Adresse | Pour qui | Contenu |
|---|---|---|
| `/` | étudiant | profil, conversation, 5 recommandations, historique. Aucun réglage technique |
| `/research` | chercheur | résultats, expérience rapide, profils simulés, coulisses, explications |

`/research` demande d'être connecté. `CRS_RESEARCH=0` dans `.env` le désactive.

## 3. Organisation du code

| Fichier | Rôle |
|---|---|
| `recsys/catalog.py`, `topics.py` | cours, questions (thèmes, sous-thèmes de `subtopics.py`, caractéristiques) et f(c,q) |
| `recsys/engine.py` | **moteur bayésien** : probabilités de départ, mise à jour, explications |
| `recsys/policy.py` | **politique de questions** : Random, Uncertainty, EIG, ERI |
| `recsys/stopping.py` | **politique d'arrêt** |
| `webapp/interpreter.py`, `openq.py`, `llm.py`, `nlu.py` | **couche conversationnelle** : questions ouvertes, réponses libres en preuves pondérées |
| `recsys/textvec.py` | TF-IDF en numpy (identique à scikit-learn, vérifié par un test) |
| `webapp/server.py` | API, comptes, orchestration |
| `recsys/simulate.py`, `semantic_seeds.py` | simulateurs et métriques |
| `scripts/experiment.py`, `compare_nlu.py` | expériences reproductibles |
| `config/dialogue.json` | politique et règle d'arrêt de l'application (générées) |

Le LLM ne reçoit jamais la liste des cours et ne choisit ni question ni cours.

## 4. Dialogue (langage libre)

Plus de boutons oui / non : l'étudiant répond avec ses mots, et chaque réponse sert à choisir la question suivante.

1. L'étudiant se décrit librement (intérêts, compétences, niveau, objectifs).
2. La **politique** (Random, Uncertainty, EIG ou ERI, par calcul) classe toutes les questions. Le texte de la meilleure est formulé de façon **ouverte** :
   * thème : « Qu'est-ce qui vous attire le plus : A, B ou C ? » (A = choix de la politique, B et C = les deux thèmes suivants) ;
   * caractéristique : une question à deux pôles (« projet concret, ou cours et examens ? », « automne ou printemps ? »).
3. La réponse libre est convertie en **preuves pondérées** (règles, puis LLM si les règles ne comprennent rien) :
   * « j'adore la robotique » pèse plus que « un peu la robotique » (poids 1,0 / 0,85 / 0,6) ;
   * choisir un thème parmi trois est un indice faible (poids 0,3) contre les deux autres ;
   * une réponse « à côté » (« plutôt la santé » à une question sur le semestre) est exploitée sans compter comme question ;
   * fautes de frappe tolérées (« robtique »), négations comprises (« pas de finance et de marketing »).
   La mise à jour est la règle de Bayes avec la vraisemblance élevée à la puissance `poids` (`engine.update`).
4. L'assistant reformule ce qu'il a compris (« C'est compris : … »), l'encadré « Ce que j'ai compris » le montre, et la question affiche sa raison (part des cours probables concernés).
5. Réponse incompréhensible : **une** demande de précision, puis « peu importe ».
6. Arrêt : classement identique après 2 réponses informatives de suite (au moins 3 questions), ou budget de 10 questions, jamais dépassé.

Limite à annoncer : les expériences de `/research` et `scripts/experiment.py` évaluent le modèle **binaire** (oui / non). Les poids et les questions ouvertes de la conversation n'ont pas été évalués par simulation, et le simulateur n'écrit pas en langage libre.

`CRS_NLU` dans `.env` : `hybrid` (défaut), `llm` ou `rules`.

### Sélection adaptée aux réponses
L'application garde le critère d'Active Learning (ERI), mais la réponse précédente détermine les questions
candidates (`policy.adaptive_order`) : sous-thèmes et domaines voisins (`RELATED`, `subtopics.py`) du dernier
thème cité ; 2 questions sur les goûts avant les caractéristiques.

**Arrêt** : après 3 questions, le système s'arrête si la meilleure question restante changerait en moyenne
moins de 1,5 cours du top-5 (`policy.expected_change`), et au plus tard à 8 questions. « Affiner » reste
disponible. Réglages : `config/dialogue.json`, clé `"domain"` (voir `DOMAIN_DEFAULTS`) ; baisser `stop_gain`
pose plus de questions. Comparaison avec l'ancienne sélection : `python scripts/evaluate_domain.py`.
Les expériences de `/research` évaluent toujours les quatre stratégies sur le banc principal.

### Mots du catalogue (`webapp/words.py`)
Un mot hors des thèmes prévus mais présent dans des descriptions de cours (« parsing », « blockchain ») sert
d'indice. Un mot absent est nommé à l'étudiant, à qui l'on demande de reformuler (une fois). « C'est quoi X ? »
montre de vrais cours en exemple. Aucun de ces échanges ne compte comme question. Non évalué par simulation.
`CRS_REPHRASE=0` dans `.env` supprime l'appel au LLM qui reformule chaque question.

## 5. Protocole expérimental

```bash
python scripts/experiment.py           # quelques minutes
python scripts/compare_nlu.py          # règles
python scripts/compare_nlu.py --llm    # avec la clé de .env (quota utilisé : environ 40 appels)
```

- **Choix** (politique, règle et seuils d'arrêt) sur les graines 100 à 104 ; **résultats** sur les graines 0 à 9.
- 100 profils par graine, mêmes profils et mêmes réponses pour les quatre stratégies ;
  budgets 5, 10, 15 ; 5 % de réponses inversées, 5 % de « je ne sais pas ».
- Simulateur **aligned** : répond avec les caractéristiques du système (optimiste).
  Simulateur **semantic** : répond d'après une représentation LSA séparée ; vrai = 10 % des cours
  les plus proches d'une phrase de référence, hésitation = les 10 % suivants.
- Règle d'arrêt retenue : la plus courte qui ne perd pas plus de 2 points de Hit@5 sur les graines
  de développement, sur chacun des deux simulateurs.
- Tests de Wilcoxon appariés sur les moyennes par graine, correction de Holm.
- Tables complètes : `results/report.md` (généré, ne pas modifier à la main).

### Résultats principaux (test, budget 10, budget fixe, Hit@5)

| Stratégie | aligned | semantic |
|---|---|---|
| Random | 0,288 | 0,083 |
| Uncertainty | 0,674 | 0,175 |
| EIG | 0,670 | 0,182 |
| ERI | 0,701 | 0,202 |

- Les stratégies actives dépassent Random (p ajustée 0,012 dans tous les cas testés).
  Elles atteignent le Hit@5 de Random à 10 questions en 2 ou 3 questions.
- Entre stratégies actives : aucune différence significative à 10 et 15 questions. ERI domine à
  5 questions avec le simulateur aligned, mais pas avec semantic.
- Arrêt adaptatif (ERI) : 9,2 à 9,3 questions au lieu de 10 (-7 à -8 %) ; à 15, environ 12 (-20 %),
  avec 1 à 2 points de Hit@5 en moins. Différences d'arrêt non soumises à un test statistique.
- **La masse du top-5 n'est pas une précision** : pour 0,6 à 0,8, le Hit@5 observé est de 0,96 (aligned)
  mais de 0,43 (semantic).
- La stabilité non plus : avec Random elle arrête tôt et la qualité chute.

### Interprétation du texte libre (règles)

Exactitude 0,35 sur 40 phrases de test : les règles demandent souvent une précision (16,4 tours pour
9,3 questions). **Le LLM n'a pas été mesuré.**

### Limites

- Utilisateurs et réponses synthétiques ; aucun test avec de vrais étudiants.
- Le simulateur semantic partage les faits du catalogue et les mêmes descriptions : il n'est que
  partiellement indépendant. Ses scores faibles montrent que les résultats dépendent fortement de
  l'accord entre l'utilisateur et la représentation des cours.
- Les phrases d'évaluation et les règles ont le même auteur.
- Comparaison LLM : chaque phrase est interprétée une fois, avec une question fixe, puis réutilisée
  dans les dialogues. Elle ne mesure ni la reformulation ni l'expérience ressentie.
- Les tours mesurés n'incluent pas la description libre du début.

## 6. Tests

```bash
python -m pytest -q
```

## 7. Données

`data/catalog.json.gz` (2 683 cours) est construit à partir des fichiers publics de
[Hydrant](https://github.com/sipb/hydrant), projet du MIT SIPB (licence GPL v3), semestres 2023 à 2026.
Sont retirés : thèses, sujets spéciaux, stages, doublons co-listés, descriptions trop courtes,
cours absents depuis 2025. Ce n'est pas un jeu de données officiel du MIT.
Pour le reconstruire : `python scripts/build_catalog.py chemin/vers/hydrant/public`.

## 8. Portée
Application conçue pour un usage local (cours, démonstration). Une mise en ligne demanderait
au minimum HTTPS, un vrai serveur WSGI et une limitation des tentatives de connexion.
