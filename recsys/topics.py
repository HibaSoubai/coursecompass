"""Questions que le système peut poser.

Deux familles :
  * TOPICS     : thèmes, reconnus par mots-clés dans le titre/la description et par département ;
  * ATTRIBUTES : propriétés tirées des champs du catalogue (niveau, semestre, heures...).

Format d'un thème : (id, libellé, mots-clés anglais (regex), départements MIT, alias français/anglais).
"""

TOPICS = [
    ("ai", "l'intelligence artificielle", r"artificial intelligence|\bAI\b|intelligent (system|agent)", [], ["i.a", "intelligence artificielle", "ia", "ai"]),
    ("ml", "l'apprentissage automatique", r"machine learning|deep learning|neural network|statistical learning|reinforcement learning", [], ["ml", "apprentissage", "machine learning", "apprentissage automatique", "deep learning", "réseaux de neurones"]),
    ("data", "l'analyse de données", r"data (analysis|science|mining|analytics)|big data|visualization|\bdatasets?\b", [], ["data science", "données", "analyse de données", "data"]),
    ("stats", "les probabilités et les statistiques", r"probabilit|statistic|stochastic|inference|bayesian", [], ["statistiques", "statistique", "probabilités", "statistics"]),
    ("programming", "la programmation", r"programming|software|python|\bjava\b|\bC\+\+|coding", [], ["programmation", "programmer", "coder", "python", "programming"]),
    ("algorithms", "les algorithmes", r"algorithm|data structure|computational complexity", [], ["algorithme", "algorithmes", "algorithmique", "algorithms"]),
    ("systems", "les systèmes informatiques et les réseaux", r"operating system|distributed system|computer (network|architecture|system)|compiler|database", [], ["réseaux informatiques", "systèmes d'exploitation", "base de données", "bases de données", "architecture des ordinateurs"]),
    ("security", "la cybersécurité", r"security|cryptograph|cyber|privacy", [], ["cybersécurité", "sécurité", "cryptographie", "security"]),
    ("web", "le web et les interfaces utilisateur", r"\bweb\b|user interface|human-computer|interaction design|mobile app", [], ["web", "interface", "interfaces", "application mobile", "site"]),
    ("robotics", "la robotique", r"robot|autonomous (system|vehicle)|control system|feedback control", [], ["robotique", "robot", "robots", "robotics", "automatique"]),
    ("vision_nlp", "le traitement d'images ou du langage", r"computer vision|image processing|natural language processing|speech recognition|computational linguistics", [], ["vision", "vision par ordinateur", "traitement d'images", "nlp", "langage naturel", "computer vision"]),
    ("math", "les mathématiques pures", r"theorem|algebra|topology|geometry|number theory|real analysis|combinatorics", ["18"], ["mathématiques", "maths", "math", "algèbre", "géométrie"]),
    ("optimization", "l'optimisation et la recherche opérationnelle", r"optimi[sz]ation|operations research|linear programming|integer programming|decision (analysis|model)", [], ["optimisation", "recherche opérationnelle", "optimization"]),
    ("modeling", "la modélisation et la simulation numérique", r"numerical|simulation|computational (model|method|science)|finite element|mathematical model", [], ["simulation", "modélisation", "calcul numérique", "numérique"]),
    ("electronics", "l'électronique et les circuits", r"circuit|electronic|semiconductor|microfabrication|signal processing|embedded", [], ["électronique", "circuits", "signal", "embarqué"]),
    ("physics", "la physique", r"physics|quantum|relativity|electromagnetism|thermodynamic|statistical mechanics", ["8"], ["physique", "quantique", "physics"]),
    ("space", "l'aéronautique et l'espace", r"aircraft|aerospace|spacecraft|astronom|astrophysic|satellite|flight|planetary", ["16"], ["aéronautique", "espace", "spatial", "avion", "astronomie"]),
    ("mechanics", "la mécanique", r"mechanics|mechanical|fluid|dynamics of|structures|heat transfer", ["2"], ["mécanique", "fluides"]),
    ("materials", "les matériaux", r"materials|polymer|metallurg|nanotechnolog|crystal", ["3"], ["matériaux", "nanotechnologie", "materials"]),
    ("chemistry", "la chimie", r"chemi(stry|cal)|molecul|catalysis|reaction", ["5", "10"], ["chimie", "chemistry"]),
    ("biology", "la biologie", r"biolog|genetic|genom|\bcell(s|ular)?\b|protein|molecular", ["7", "20"], ["biologie", "génétique", "biology"]),
    ("health", "la santé et la médecine", r"health|medic(al|ine)|clinical|disease|biomedical|pharma|drug", ["HST"], ["santé", "médecine", "médical", "health"]),
    ("brain", "le cerveau et la cognition", r"brain|cognit|neuro|psycholog|perception", ["9"], ["cerveau", "neurosciences", "psychologie", "cognition"]),
    ("environment", "l'environnement et le climat", r"environment|climate|sustainab|ecolog|pollution|water resources|ocean|atmospher", ["12", "1"], ["environnement", "climat", "écologie", "durable"]),
    ("energy", "l'énergie", r"\benergy\b|nuclear|solar|fusion|electric power|battery", ["22"], ["énergie", "nucléaire", "energy"]),
    ("civil", "la ville, l'urbanisme et les transports", r"urban|\bcity\b|cities|transportation|housing|regional planning|infrastructure", ["11"], ["urbanisme", "ville", "transport", "transports"]),
    ("architecture", "l'architecture et le bâtiment", r"architectur(e|al) (design|history|studio)|building|architects?\b", ["4"], ["architecture", "bâtiment"]),
    ("management", "le management et les organisations", r"management|organization|leadership|strateg(y|ic)|managers?\b", ["15"], ["management", "gestion", "leadership", "organisation"]),
    ("entrepreneur", "l'entrepreneuriat et l'innovation", r"entrepreneur|start-?up|venture|innovation|commerciali[sz]", [], ["entrepreneuriat", "startup", "entreprendre", "innovation"]),
    ("finance", "la finance", r"financ|accounting|investment|asset pricing|banking", [], ["finance", "comptabilité", "investissement", "banque"]),
    ("marketing", "le marketing", r"marketing|consumer|advertis|pricing strateg", [], ["marketing", "publicité", "vente"]),
    ("supply", "la logistique et les chaînes d'approvisionnement", r"supply chain|logistics|manufacturing|inventory|production system", ["SCM"], ["logistique", "supply chain", "production", "industrie"]),
    ("economics", "l'économie", r"econom(y|ic|ics|etric)|market", ["14"], ["économie", "economics"]),
    ("politics", "la politique et les relations internationales", r"politic|policy|government|international relations|diplomacy", ["17"], ["politique", "relations internationales", "géopolitique"]),
    ("law", "le droit et l'éthique", r"\blaw\b|legal|ethic|justice|regulation", [], ["droit", "éthique", "juridique"]),
    ("history", "l'histoire", r"histor(y|ical)|ancient|medieval|century", ["21H"], ["histoire", "history"]),
    ("society", "la société et l'anthropologie", r"anthropolog|sociolog|culture|society|gender|race", ["21A", "STS", "WGS"], ["société", "sociologie", "anthropologie", "culture"]),
    ("philosophy", "la philosophie et la logique", r"philosoph|logic\b|epistemolog|metaphysic|moral", ["24"], ["philosophie", "logique"]),
    ("linguistics", "la linguistique", r"linguistic|syntax|phonolog|semantics", [], ["linguistique"]),
    ("literature", "la littérature", r"literature|novel|poetry|fiction|drama", ["21L"], ["littérature", "roman", "poésie"]),
    ("writing", "l'écriture et la communication", r"writing|rhetoric|oral communication|journalism", ["21W"], ["écriture", "rédaction", "communication"]),
    ("languages", "les langues étrangères", r"(french|spanish|german|chinese|japanese|korean|portuguese|arabic|russian|italian) (language|I|II|III|IV)|conversation and composition", ["21G"], ["langues", "langue étrangère", "anglais", "espagnol", "chinois"]),
    ("music", "la musique et le théâtre", r"music|theat(er|re)|composition for|dance|perform(ance|ing) arts?", ["21M", "21T"], ["musique", "théâtre", "danse"]),
    ("visual_arts", "les arts visuels et les médias", r"visual art|photograph|film|video|media studies|art history|game design|animation", ["CMS"], ["art", "arts", "cinéma", "photo", "médias", "jeux vidéo"]),
    ("education", "l'éducation et la pédagogie", r"education|teach(ing|ers)|learners|pedagog|curriculum", [], ["éducation", "enseignement", "pédagogie"]),
]

# (id, libellé, question)
ATTRIBUTES = [
    ("level_grad", "Niveau avancé (graduate)", "Cherchez-vous un cours avancé, de niveau master ou doctorat ?"),
    ("intro", "Cours d'introduction", "Préférez-vous un cours d'introduction, sans connaissances préalables du sujet ?"),
    ("no_prereq", "Sans prérequis", "Voulez-vous un cours sans aucun prérequis ?"),
    ("project", "Basé sur des projets", "Aimez-vous les cours construits autour d'un projet concret ?"),
    ("lab", "Travaux pratiques", "Voulez-vous des travaux pratiques ou du laboratoire ?"),
    ("theory", "Orientation théorique", "Préférez-vous une approche théorique et formelle ?"),
    ("design", "Conception", "Souhaitez-vous concevoir et fabriquer des choses (design, prototypage) ?"),
    ("discussion", "Discussion et lectures", "Aimez-vous les séminaires avec lectures et discussions ?"),
    ("research", "Initiation à la recherche", "Voulez-vous un cours tourné vers la recherche (articles récents) ?"),
    ("comm", "Communication (CI/CI-M)", "Voulez-vous travailler votre expression écrite ou orale ?"),
    ("hass", "Humanités et sciences sociales", "Cherchez-vous un cours d'humanités, d'arts ou de sciences sociales ?"),
    ("light", "Charge de travail légère", "Préférez-vous une charge de travail légère (moins de 10 h par semaine) ?"),
    ("fall", "Offert en automne", "Souhaitez-vous suivre le cours au semestre d'automne ?"),
    ("spring", "Offert au printemps", "Souhaitez-vous suivre le cours au semestre de printemps ?"),
]

# Mots qui permettent de reconnaître ces propriétés dans un message libre.
ATTRIBUTE_ALIASES = {
    "level_grad": ["master", "doctorat", "avancé", "graduate"],
    "intro": ["introduction", "débutant", "débutante", "les bases"],
    "no_prereq": ["sans prérequis"],
    "project": ["projet", "projets", "pratique"],
    "lab": ["laboratoire", "travaux pratiques", "tp"],
    "theory": ["théorie", "théorique"],
    "discussion": ["séminaire", "discussions"],
    "research": ["recherche scientifique", "articles de recherche"],
    "light": ["charge légère", "pas trop de travail", "peu de travail"],
    "fall": ["automne"],
    "spring": ["printemps"],
}

def topic_question(label):
    return f"Vous intéressez-vous à {label} ?".replace("à le ", "au ").replace("à les ", "aux ")
