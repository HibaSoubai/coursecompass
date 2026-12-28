"""Sous-thèmes : les questions d'approfondissement propres à chaque domaine.

Ils ne sont posés que si le thème parent concerne l'utilisateur (voir policy.eligible).

Format : parent -> [(id, libellé, mots-clés anglais (regex), alias français/anglais,
                     phrase du simulateur indépendant, volontairement différente des mots-clés)]
"""

# Domaines voisins : après « IA », on peut proposer le machine learning, pas seulement les sous-thèmes de l'IA.
RELATED = {
    "ai": ["ml", "vision_nlp", "robotics"], "ml": ["ai", "data", "vision_nlp"], "data": ["ml", "stats"],
    "stats": ["data", "ml", "math"], "programming": ["algorithms", "systems", "web"],
    "algorithms": ["programming", "math", "optimization"], "systems": ["programming", "security", "electronics"],
    "security": ["systems", "algorithms", "law"], "web": ["programming", "visual_arts"],
    "robotics": ["ai", "mechanics", "electronics"], "vision_nlp": ["ml", "ai", "linguistics"],
    "math": ["stats", "optimization", "physics"], "optimization": ["math", "algorithms", "supply"],
    "modeling": ["math", "physics", "mechanics"], "electronics": ["systems", "robotics", "physics"],
    "physics": ["math", "space", "materials"], "space": ["physics", "mechanics"],
    "mechanics": ["robotics", "materials", "energy"], "materials": ["chemistry", "physics", "mechanics"],
    "chemistry": ["materials", "biology"], "biology": ["health", "chemistry", "brain"],
    "health": ["biology", "brain"], "brain": ["biology", "ai", "health"],
    "environment": ["energy", "civil", "politics"], "energy": ["environment", "electronics", "mechanics"],
    "civil": ["architecture", "environment"], "architecture": ["civil", "visual_arts"],
    "management": ["entrepreneur", "finance", "marketing"], "entrepreneur": ["management", "marketing", "finance"],
    "finance": ["economics", "management", "stats"], "marketing": ["management", "entrepreneur", "data"],
    "supply": ["optimization", "management"], "economics": ["finance", "politics", "stats"],
    "politics": ["economics", "history", "law"], "law": ["politics", "philosophy"],
    "history": ["society", "politics", "literature"], "society": ["history", "politics", "philosophy"],
    "philosophy": ["law", "linguistics", "brain"], "linguistics": ["languages", "philosophy", "vision_nlp"],
    "literature": ["writing", "history", "languages"], "writing": ["literature", "visual_arts"],
    "languages": ["linguistics", "literature"], "music": ["visual_arts"], "visual_arts": ["music", "writing"],
    "education": ["brain", "society"],
}

SUBTOPICS = {
    "ai": [
        ("ai_reasoning", "le raisonnement et la planification", r"\bplanning\b|reasoning|knowledge representation|search algorithm", ["raisonnement", "planification"], "agents that decide which actions reach a goal using logic"),
        ("ai_human", "les liens entre IA et société", r"(artificial intelligence|\bAI\b|algorithm).{0,80}(society|ethic|policy|human)|human-ai", ["ia et société", "impact de l'ia"], "consequences of automated decisions for people and institutions"),
    ],
    "ml": [
        ("ml_deep", "les réseaux de neurones profonds", r"deep learning|neural net|transformer|generative model", ["dl", "réseaux profonds", "deep learning", "ia générative", "réseaux de neurones profonds"], "layered networks trained by gradient descent that generate content"),
        ("ml_theory", "la théorie de l'apprentissage", r"statistical learning|learning theory|generalization|statistical inference", ["théorie de l'apprentissage"], "mathematical guarantees on how well predictors generalize from samples"),
        ("ml_rl", "l'apprentissage par renforcement", r"reinforcement learning|markov decision|dynamic programming|sequential decision", ["rl", "renforcement", "apprentissage par renforcement"], "an agent improving its policy from rewards over time"),
    ],
    "data": [
        ("data_viz", "la visualisation de données", r"visuali[sz]", ["visualisation", "visualisation de données", "dataviz"], "graphic encodings and charts that communicate patterns"),
        ("data_big", "le traitement de grandes masses de données", r"big data|large[- ]scale data|database|data management", ["big data", "grandes masses de données"], "storing and querying huge volumes of records on clusters"),
    ],
    "stats": [
        ("stats_proba", "les probabilités et les processus aléatoires", r"stochastic|random process|markov|probability theory", ["processus aléatoires", "processus stochastiques"], "chains of random events evolving through time"),
        ("stats_infer", "l'inférence statistique et les expériences", r"statistical inference|hypothesis test|regression|experimental design|estimation", ["inférence", "statistique appliquée", "plans d'expériences"], "drawing conclusions from samples with confidence intervals"),
    ],
    "programming": [
        ("prog_software", "le génie logiciel", r"software (engineering|design|construction|development)", ["génie logiciel", "développement logiciel"], "building large maintainable applications in teams with testing"),
        ("prog_lang", "les langages et la compilation", r"programming languages?|compiler|semantics of program|type system", ["compilation", "langages de programmation"], "how code is translated and what its constructs mean"),
    ],
    "algorithms": [
        ("algo_theory", "l'informatique théorique", r"complexity|computability|automata|theory of computation", ["informatique théorique", "complexité"], "what machines can and cannot compute efficiently"),
        ("algo_graph", "les algorithmes sur les graphes et les structures de données", r"data structure|graph algorithm|network flow|randomized algorithm", ["structures de données", "graphes"], "organizing information to search paths and connections quickly"),
    ],
    "systems": [
        ("sys_dist", "les systèmes distribués et les réseaux", r"distributed|computer network|internet protocol|cloud", ["systèmes distribués", "réseaux informatiques", "cloud"], "many machines communicating reliably despite failures"),
        ("sys_arch", "l'architecture matérielle des ordinateurs", r"computer architecture|processor|digital (system|design)|hardware", ["architecture matérielle", "processeurs", "matériel informatique"], "designing chips that execute instructions fast"),
    ],
    "security": [
        ("sec_crypto", "la cryptographie", r"cryptograph|encryption|zero[- ]knowledge", ["cryptographie", "chiffrement"], "secret codes built on hard mathematical problems"),
        ("sec_policy", "les politiques de cybersécurité et la vie privée", r"privacy|cyber ?(policy|security policy)|surveillance", ["vie privée", "politique de sécurité"], "laws and risks around personal information online"),
    ],
    "web": [
        ("web_hci", "l'ergonomie et l'expérience utilisateur", r"human-computer|user interface|usability|user experience", ["ergonomie", "expérience utilisateur", "ux"], "observing people to make screens easier to use"),
        ("web_apps", "le développement d'applications web et mobiles", r"web (app|programming|development)|mobile (app|computing)", ["développement web", "applications web", "applications mobiles"], "shipping a working site or phone app with front end and back end"),
    ],
    "robotics": [
        ("rob_control", "la commande et l'automatique", r"control system|feedback control|control theory|dynamics and control", ["commande", "contrôle", "automatique", "asservissement"], "stabilizing a machine by measuring and correcting its behaviour"),
        ("rob_auto", "les robots autonomes et la perception", r"autonom|perception|motion planning|navigation|manipulation", ["robots autonomes", "véhicules autonomes"], "a vehicle sensing its surroundings and choosing a path"),
        ("rob_build", "la conception mécatronique de robots", r"mechatronic|actuator|sensor|electromechanical", ["mécatronique", "capteurs", "actionneurs"], "assembling motors electronics and parts into a physical machine"),
    ],
    "vision_nlp": [
        ("vn_vision", "la vision par ordinateur", r"computer vision|image processing|computational imaging", ["vision par ordinateur", "images", "traitement d'images"], "extracting shapes and objects from camera pixels"),
        ("vn_nlp", "le traitement du langage et de la parole", r"natural language|speech|computational linguistics", ["traitement du langage", "parole", "nlp", "texte"], "machines translating and understanding sentences and voice"),
    ],
    "math": [
        ("math_algebra", "l'algèbre et la théorie des nombres", r"algebra(?!ic topology)|number theory|group theory|galois", ["algèbre", "théorie des nombres"], "primes groups rings and fields"),
        ("math_analysis", "l'analyse et les équations différentielles", r"real analysis|differential equations|functional analysis|measure", ["analyse réelle", "équations différentielles", "analyse mathématique"], "limits continuity integrals and rates of change"),
        ("math_geo", "la géométrie et la topologie", r"geometry|topology|manifold", ["géométrie", "topologie"], "shapes surfaces and spaces under deformation"),
        ("math_discrete", "les mathématiques discrètes", r"combinatoric|discrete math|graph theory", ["mathématiques discrètes", "combinatoire"], "counting arrangements and finite structures"),
    ],
    "optimization": [
        ("opt_math", "la programmation mathématique", r"linear programming|convex|integer programming|nonlinear optimi", ["programmation linéaire", "optimisation convexe"], "algorithms solving constrained objective functions"),
        ("opt_ops", "la recherche opérationnelle appliquée aux décisions", r"operations research|operations management|decision (analysis|model)|queu", ["recherche opérationnelle", "aide à la décision"], "scheduling fleets and staff in real organizations"),
    ],
    "modeling": [
        ("mod_numeric", "les méthodes numériques", r"numerical (method|analysis)|finite element|discretization", ["méthodes numériques", "éléments finis"], "approximating equations on computers"),
        ("mod_systems", "la modélisation de systèmes complexes", r"system dynamics|complex systems|agent-based|computational (model|science)", ["systèmes complexes", "dynamique des systèmes"], "simulating interacting parts to anticipate behaviour"),
    ],
    "electronics": [
        ("elec_analog", "les circuits analogiques et l'électronique de puissance", r"analog|amplifier|power electronics|circuit", ["analogique", "électronique de puissance"], "transistors and voltages wired on a breadboard"),
        ("elec_signal", "le traitement du signal et les communications", r"signal processing|communication system|wireless|information theory", ["traitement du signal", "télécommunications"], "filtering and transmitting waveforms"),
        ("elec_micro", "les semi-conducteurs et la microfabrication", r"semiconductor|microfabrication|integrated circuit|photonic", ["semi-conducteurs", "microfabrication", "puces"], "manufacturing tiny devices in a clean room"),
    ],
    "physics": [
        ("phys_quantum", "la physique quantique", r"quantum", ["quantique", "physique quantique"], "wave functions superposition and atoms"),
        ("phys_particle", "les particules et l'astrophysique", r"particle|nuclear physics|astrophysic|cosmolog|relativity", ["particules", "astrophysique", "cosmologie", "relativité"], "the universe black holes and elementary constituents"),
        ("phys_condensed", "la matière condensée et l'optique", r"condensed matter|solid state|optics|statistical (mechanics|physics)", ["matière condensée", "optique"], "collective behaviour of electrons and light in solids"),
    ],
    "space": [
        ("space_aero", "l'aéronautique et les avions", r"aircraft|aerodynamic|flight|aviation|air transport", ["avions", "aviation", "aérodynamique"], "wings lift and airline fleets"),
        ("space_craft", "les satellites et les missions spatiales", r"spacecraft|satellite|orbit|space (system|mission|propulsion)", ["satellites", "missions spatiales", "fusées"], "launching vehicles beyond the atmosphere"),
        ("space_astro", "l'astronomie et les planètes", r"astronom|planetary|astrophysic|exoplanet", ["astronomie", "planètes"], "observing stars and worlds with telescopes"),
    ],
    "mechanics": [
        ("mech_fluid", "les fluides et la thermique", r"fluid|thermodynamic|heat transfer|hydrodynamic", ["fluides", "thermique", "thermodynamique"], "liquids gases and temperature flows"),
        ("mech_solid", "les solides et les structures", r"solid mechanics|structur(al|es) (analysis|mechanics)|elasticity|fracture|strength of materials", ["résistance des matériaux", "mécanique des solides"], "beams bending and failing under load"),
        ("mech_design", "la conception mécanique", r"mechanical design|machine design|precision|manufactur", ["conception mécanique", "cao"], "drawing and machining parts that fit together"),
    ],
    "materials": [
        ("mat_nano", "les nanomatériaux et les matériaux électroniques", r"nano|electronic materials|optical materials|semiconductor", ["nanomatériaux", "matériaux électroniques"], "engineering matter at the atomic scale for devices"),
        ("mat_soft", "les polymères et les biomatériaux", r"polymer|biomaterial|soft matter", ["polymères", "biomatériaux"], "plastics gels and implants"),
        ("mat_struct", "les métaux, les céramiques et leur fabrication", r"metal|ceramic|alloy|processing of materials", ["métaux", "céramiques", "métallurgie"], "forging and solidifying strong solids"),
    ],
    "chemistry": [
        ("chem_organic", "la chimie organique et la synthèse", r"organic (chemistry|synthesis)|synthesis|catalysis", ["chimie organique", "synthèse"], "building carbon molecules step by step"),
        ("chem_process", "le génie chimique et les procédés", r"chemical engineering|reactor|separation process|transport phenomena", ["génie chimique", "procédés"], "scaling reactions up to industrial plants"),
        ("chem_physical", "la chimie physique", r"physical chemistry|spectroscopy|kinetics|quantum chemistry", ["chimie physique", "spectroscopie"], "energy and rates of molecular transformations"),
    ],
    "biology": [
        ("bio_genetics", "la génétique et la génomique", r"genetic|genom|\bDNA\b|\bgene\b", ["génétique", "génomique", "adn"], "heredity sequences and mutations"),
        ("bio_cell", "la biologie cellulaire et moléculaire", r"cell biology|molecular biology|biochemi|protein", ["biologie cellulaire", "biologie moléculaire", "biochimie", "protéines"], "the machinery inside living cells"),
        ("bio_eng", "la bio-ingénierie et la biologie computationnelle", r"biological engineering|bioengineering|synthetic biology|computational biology|systems biology", ["bio-ingénierie", "bioinformatique", "biologie computationnelle"], "engineering and computing with living systems"),
        ("bio_immuno", "l'immunologie et les maladies infectieuses", r"immun|microb|virus|infectious|pathogen", ["immunologie", "microbiologie", "virus"], "how bodies fight germs"),
    ],
    "health": [
        ("health_clinical", "la médecine clinique", r"clinical|patient|patholog|physiology|human anatomy", ["médecine clinique", "clinique", "physiologie"], "doctors examining and treating people in hospitals"),
        ("health_device", "les technologies et dispositifs biomédicaux", r"biomedical|medical (device|imaging|technology)|prosthe", ["dispositifs médicaux", "biomédical", "imagerie médicale"], "instruments scanners and implants for care"),
        ("health_public", "la santé publique et les systèmes de soins", r"public health|global health|health ?care (system|polic|deliver)|epidemiolog", ["santé publique", "épidémiologie", "systèmes de santé"], "preventing illness across whole populations"),
        ("health_drug", "le développement de médicaments", r"drug|pharma|therapeutic", ["médicaments", "pharmacie", "pharmacologie"], "discovering and testing new treatments compounds"),
    ],
    "brain": [
        ("brain_neuro", "les neurosciences", r"neuro|neural (circuit|system)|brain", ["neurosciences"], "cells and circuits of the nervous system"),
        ("brain_psy", "la psychologie et le comportement", r"psycholog|behavio(u)?r|social cognition|emotion", ["psychologie"], "why people think feel and act as they do"),
        ("brain_comp", "la modélisation de l'intelligence et de la cognition", r"computational (cognitive|neuroscience)|cognitive science|models of (cognition|the brain)", ["sciences cognitives", "cognition computationnelle"], "explaining the mind with programs and equations"),
    ],
    "environment": [
        ("env_climate", "le climat, l'atmosphère et les océans", r"climate|atmospher|ocean", ["climat", "atmosphère", "océans"], "global warming weather and seas"),
        ("env_water", "l'eau, la pollution et les écosystèmes", r"water|pollution|ecolog|ecosystem|biogeochem", ["eau", "pollution", "écologie", "écosystèmes"], "rivers contamination and living habitats"),
        ("env_policy", "les politiques environnementales et la durabilité", r"sustainab|environmental (policy|planning|justice|law)", ["durabilité", "développement durable", "politique environnementale"], "governments and firms deciding how to protect nature"),
    ],
    "energy": [
        ("en_renew", "les énergies renouvelables et le stockage", r"renewable|solar|wind|battery|electrochemi|storage", ["renouvelables", "solaire", "éolien", "batteries"], "clean electricity from sun and wind"),
        ("en_nuclear", "le nucléaire", r"nuclear|fission|fusion|reactor|radiation|plasma", ["nucléaire", "fusion"], "splitting or joining atomic nuclei for power"),
        ("en_systems", "les réseaux électriques et les politiques de l'énergie", r"power (system|grid)|electric power|energy (polic|econom|system|market)", ["réseau électrique", "politique énergétique"], "planning supply demand and prices of electricity"),
    ],
    "civil": [
        ("civ_urban", "l'urbanisme et le logement", r"urban (planning|design|development)|housing|neighbo|land use", ["urbanisme", "logement", "aménagement"], "shaping districts where residents live"),
        ("civ_transport", "les transports et la mobilité", r"transportation|transit|mobility|traffic", ["transports", "mobilité"], "moving people and goods across a region"),
        ("civ_infra", "le génie civil et les infrastructures", r"civil engineering|infrastructure|construction|structural", ["génie civil", "infrastructures"], "bridges dams and tunnels"),
    ],
    "architecture": [
        ("arch_design", "le projet et l'atelier d'architecture", r"architect(ure|ural) (design|studio)|design studio", ["atelier d'architecture", "conception architecturale"], "sketching and modeling a building proposal"),
        ("arch_history", "l'histoire et la théorie de l'architecture", r"(history|theory) of (architecture|art)|architectural (history|theory)", ["histoire de l'architecture"], "monuments and movements studied through the ages"),
        ("arch_tech", "les techniques du bâtiment", r"building (technology|physics|energy|structure|system)|construction|daylight", ["techniques du bâtiment", "construction"], "how walls heating and light perform"),
    ],
    "management": [
        ("mgmt_lead", "le leadership et les équipes", r"leadership|\bteams?\b|negotiat|organizational behavior", ["leadership", "équipes", "négociation"], "motivating colleagues and resolving conflicts"),
        ("mgmt_strategy", "la stratégie d'entreprise", r"strateg(y|ic) (management|decision)|corporate strategy|competitive|business strategy", ["stratégie", "stratégie d'entreprise"], "how companies position themselves against rivals"),
        ("mgmt_ops", "la gestion des opérations et des projets", r"operations management|project management|process improvement", ["gestion de projet", "opérations"], "running processes on time and on budget"),
        ("mgmt_tech", "le management des systèmes d'information", r"information (technology|systems)|digital (business|transformation)", ["systèmes d'information", "transformation numérique"], "using software platforms to run firms"),
    ],
    "entrepreneur": [
        ("ent_startup", "la création de startup", r"start-?up|venture|founder|new enterprise", ["créer une startup", "startup", "création d'entreprise"], "founders pitching investors"),
        ("ent_innov", "la conception et le lancement de produits innovants", r"product (design|development)|innovation|prototyp|commerciali", ["nouveaux produits", "innovation produit"], "turning an idea into something customers buy"),
    ],
    "finance": [
        ("fin_markets", "les marchés financiers et l'investissement", r"investment|financial market|asset pricing|portfolio|securit(y|ies) (market|pricing)|option", ["marchés financiers", "investissement", "bourse", "trading"], "buying stocks and bonds and pricing risk"),
        ("fin_corp", "la finance d'entreprise", r"corporate (finance|financial)|valuation|merger|capital structure", ["finance d'entreprise", "valorisation"], "how firms raise money and choose projects"),
        ("fin_account", "la comptabilité", r"accounting|financial (statement|reporting)", ["comptabilité", "audit"], "balance sheets and income records"),
        ("fin_quant", "la finance quantitative et les fintechs", r"mathematics of finance|quantitative finance|financial (engineering|technology)|fintech|stochastic", ["finance quantitative", "fintech"], "mathematical models and code for derivatives"),
    ],
    "marketing": [
        ("mkt_consumer", "le comportement des consommateurs", r"consumer|customer behavio|customer insight", ["consommateurs", "comportement des consommateurs"], "why shoppers choose one brand"),
        ("mkt_analytics", "le marketing analytique et la tarification", r"marketing (analytics|science|model)|pricing|data", ["marketing digital", "tarification", "prix"], "measuring campaigns and setting prices with numbers"),
    ],
    "supply": [
        ("sup_logistics", "la logistique et les stocks", r"logistics|inventory|transportation|supply chain (planning|design|analytics)", ["logistique", "stocks"], "warehouses trucks and deliveries"),
        ("sup_manuf", "les procédés de fabrication industrielle", r"manufacturing|production (system|process)|lean", ["fabrication industrielle", "usine"], "factory lines making goods at quality"),
    ],
    "economics": [
        ("eco_micro", "la microéconomie et la théorie des jeux", r"microeconom|game theory|market design|industrial organization", ["microéconomie", "théorie des jeux"], "strategic choices of households and firms"),
        ("eco_macro", "la macroéconomie et le commerce international", r"macroeconom|monetary|economic growth|international trade", ["macroéconomie", "commerce international"], "inflation unemployment and national output"),
        ("eco_metrics", "l'économétrie", r"econometric|causal", ["économétrie"], "estimating cause and effect from economic data"),
        ("eco_dev", "l'économie du développement et les politiques publiques", r"development economics|economic development|poverty|public (finance|economics)|labor", ["économie du développement", "pauvreté"], "improving livelihoods in poor countries"),
    ],
    "politics": [
        ("pol_ir", "les relations internationales et la sécurité", r"international (relations|security|politics)|foreign policy|\bwar\b|diplomacy", ["relations internationales", "géopolitique"], "conflict alliances and armies between nations"),
        ("pol_domestic", "les institutions et la démocratie", r"democra|election|political (institution|science|economy)|congress|comparative politics", ["démocratie", "élections", "institutions"], "parties voters and parliaments"),
        ("pol_tech", "les politiques des sciences et des technologies", r"(technology|science) (and )?polic|policy analysis|regulation", ["politique technologique"], "how governments steer research and innovation"),
    ],
    "law": [
        ("law_legal", "le droit et la régulation", r"\blaw\b|legal|regulation|patent|contract", ["droit", "juridique", "brevets"], "courts statutes and intellectual property"),
        ("law_ethics", "l'éthique et la justice", r"ethic|justice|moral", ["éthique", "justice", "morale"], "what is right and fair to do"),
    ],
    "history": [
        ("hist_ancient", "l'histoire ancienne et médiévale", r"ancient|medieval|antiquity|roman|renaissance", ["antiquité", "moyen âge", "histoire ancienne"], "empires and kingdoms of long ago"),
        ("hist_modern", "l'histoire moderne et contemporaine", r"modern (history|world|america|europe)|twentieth century|nineteenth century|revolution|world war", ["histoire moderne", "histoire contemporaine"], "recent centuries wars and upheavals"),
        ("hist_science", "l'histoire des sciences et des techniques", r"history of (science|technology|computing|medicine)", ["histoire des sciences", "histoire des techniques"], "how discoveries and inventions unfolded"),
    ],
    "society": [
        ("soc_anthro", "l'anthropologie et les cultures", r"anthropolog|ethnograph|culture", ["anthropologie", "cultures"], "fieldwork on rituals and ways of life"),
        ("soc_gender", "le genre, les races et les inégalités", r"gender|\brace\b|racial|inequalit|feminis|sexuality", ["études de genre", "inégalités", "féminisme"], "discrimination identity and power"),
        ("soc_tech", "les sciences, les technologies et la société", r"(technology|science) (and|in) society|social (studies|aspects) of (science|technology)", ["technologie et société"], "how machines and laboratories change daily life"),
    ],
    "philosophy": [
        ("phil_logic", "la logique", r"\blogic\b|formal reasoning|set theory|g[oö]del", ["logique"], "valid inference and formal proofs of statements"),
        ("phil_mind", "la philosophie de l'esprit et de la connaissance", r"philosophy of (mind|science|language)|epistemolog|metaphysic|consciousness", ["philosophie de l'esprit", "épistémologie", "métaphysique"], "what we can know and what consciousness is"),
        ("phil_moral", "la philosophie morale et politique", r"moral|ethic|political philosophy|justice", ["philosophie morale", "philosophie politique"], "duties virtue and the good society"),
    ],
    "linguistics": [
        ("ling_formal", "la syntaxe et la sémantique", r"syntax|semantics|grammar", ["syntaxe", "sémantique", "grammaire"], "rules that build sentences and meaning"),
        ("ling_sound", "les sons et l'acquisition du langage", r"phonolog|phonetic|language acquisition|psycholinguist", ["phonologie", "phonétique", "acquisition du langage"], "pronunciation and how children learn to talk"),
    ],
    "literature": [
        ("lit_fiction", "le roman et le récit", r"novel|fiction|narrative|short stor", ["roman", "romans", "récit"], "stories characters and plots"),
        ("lit_poetry", "la poésie et le théâtre classique", r"poetry|poem|shakespeare|drama", ["poésie", "shakespeare"], "verse rhythm and plays"),
        ("lit_world", "les littératures du monde", r"world literature|(latin american|african|asian|european) (literature|fiction)|translation", ["littérature mondiale", "littératures du monde"], "books from many countries and continents"),
    ],
    "writing": [
        ("wr_creative", "l'écriture créative", r"creative writing|fiction workshop|poetry workshop|essay writing", ["écriture créative", "atelier d'écriture"], "inventing personal stories in a workshop"),
        ("wr_science", "la communication scientifique et le journalisme", r"science writing|technical communication|journalism|scientific communication", ["journalisme", "communication scientifique"], "explaining research to the public"),
        ("wr_oral", "l'expression orale", r"oral communication|public speaking|presentation|rhetoric", ["expression orale", "prise de parole", "rhétorique"], "speaking persuasively to an audience"),
    ],
    "languages": [
        ("lang_europe", "une langue européenne (français, espagnol, allemand...)", r"\b(french|spanish|german|italian|portuguese|russian)\b", ["français", "espagnol", "allemand", "italien", "portugais", "russe", "langue européenne"], "conversation in a tongue of Europe or Latin America"),
        ("lang_asia", "une langue asiatique (chinois, japonais, coréen)", r"\b(chinese|japanese|korean|mandarin)\b", ["chinois", "japonais", "coréen", "langue asiatique"], "characters and speech of East Asia"),
    ],
    "music": [
        ("mus_compose", "la composition et la théorie musicale", r"composition|harmony|counterpoint|music theory|musical analysis", ["composition musicale", "théorie musicale", "solfège"], "writing scores and analyzing chords"),
        ("mus_perform", "la pratique instrumentale et la scène", r"ensemble|performance|orchestra|chorus|jazz|acting|dance", ["jouer d'un instrument", "orchestre", "chant", "scène"], "rehearsing and appearing before an audience"),
        ("mus_tech", "la technologie musicale", r"music technology|computer music|audio|sound design", ["technologie musicale", "audio"], "synthesizing and recording sound with computers"),
    ],
    "visual_arts": [
        ("va_film", "le cinéma et la vidéo", r"\bfilm\b|cinema|video(?! game)|documentary", ["cinéma", "films", "vidéo"], "shooting and analyzing moving pictures"),
        ("va_games", "le jeu vidéo et les médias numériques", r"video ?games?|game design|digital media|animation", ["jeux vidéo", "médias numériques", "animation"], "playable worlds and interactive entertainment"),
        ("va_art", "les arts plastiques et la photographie", r"visual art|photograph|art history|sculpture|artistic", ["photographie", "arts plastiques", "histoire de l'art"], "making and viewing works in galleries"),
    ],
    "education": [
        ("edu_tech", "les technologies éducatives", r"(educational|learning) (technology|software|games)|online learning", ["technologies éducatives", "apprentissage en ligne"], "apps and games that help pupils"),
        ("edu_teach", "l'enseignement en classe", r"teach(ing|er)|classroom|curriculum|pedagog", ["enseigner", "salle de classe"], "preparing lessons for students in schools"),
    ],
}
