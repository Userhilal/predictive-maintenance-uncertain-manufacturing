"""French maintenance vocabulary for the English manuals. No model and no translation service is used.

The entries follow the most frequent terms of the manuals, not the evaluation questions. One French word may have several
English equivalents: a passage that holds any of them supports the word. A French word that is not listed is named to
the reader and counts twice against a match, so a question about something else stays refused.
"""
import re
import unicodedata

from .scania_query import normalize

# Whole expressions first, because their words mean something else one by one.
EXPRESSIONS = {
    "tour de refroidissement": "cooling tower", "tours de refroidissement": "cooling tower", "tour aerorefrigerante": "cooling tower",
    "coup de belier": "water hammer", "coups de belier": "water hammer", "purgeur de vapeur": "steam trap",
    "purgeurs de vapeur": "steam trap", "air comprime": "compressed air", "eau glacee": "chilled water", "eau chaude": "hot water",
    "eau d'alimentation": "feedwater", "variateur de vitesse": "variable speed|variable frequency|vsd|vfd",
    "variateur de frequence": "variable frequency|vsd|vfd|variable speed",
    "variateurs de vitesse": "variable speed|variable frequency|vsd|vfd", "groupe froid": "chiller", "groupes froids": "chiller",
    "centree sur la fiabilite": "reliability centered", "basee sur la fiabilite": "reliability centered",
    "perte de charge": "pressure drop", "pertes de charge": "pressure drop", "facteur de puissance": "power factor",
    "mise a la terre": "ground", "camera thermique": "infrared|thermography", "main d'oeuvre": "labor",
    "pieces de rechange": "parts|spare", "piece de rechange": "parts|spare", "arret machine": "downtime", "temps d'arret": "downtime",
    "duree de vie": "life", "consommation d'energie": "energy consumption|energy use", "pompe a vide": "vacuum pump",
    "chute de tension": "voltage drop", "roue a aubes": "impeller", "exces d'air": "excess air",
    "gaz de combustion": "flue gas|combustion", "avance du foret": "feed", "effort de coupe": "force|thrust|load",
    "arete de coupe": "cutting edge", "aretes de coupe": "cutting edge", "groupe frigorifique": "chiller", "groupes frigorifiques": "chiller",
    "groupe d'eau glacee": "chiller", "vapeur vive": "live steam|steam", "cause premiere": "root cause", "causes premieres": "root cause", "cause racine": "root cause",
    "boucle fermee": "closed loop|closed", "boucle ouverte": "open loop|open", "courant alternatif": "ac", "courant continu": "dc", "plein regime": "full load|full",
    "pleine charge": "full load|full", "charge partielle": "partial load|part load|reduced loads", "faible charge": "reduced loads|partial load|low load|part load",
    "electricite statique": "static", "charge electrostatique": "static", "lampe a incandescence": "incandescent", "tube fluorescent": "fluorescent",
    "lumiere du jour": "daylight", "lumiere naturelle": "daylight|natural light", "eau de javel": "bleach", "salle des machines": "mechanical room",
    "facteur d'utilisation": "load factor", "retour sur investissement": "payback", "temps de retour": "payback", "debit d'air": "airflow|air flow",
    "bande passante": "bandwidth", "mode d'emploi": "instructions", "hors service": "failed|out of service", "hors tension": "off|disconnect|de-energized",
    "reservoir tampon": "receiver", "heures creuses": "off peak", "eau d'appoint": "make up|makeup",
    "station de pompage": "pumping station|pump station|pumping", "poste de pompage": "pumping station|pumping", "carte de controle": "control chart",
}
WORDS = {
    # Machines and parts
    "accouplement": "coupling", "ampoule": "lamp|bulb", "arbre": "shaft", "aube": "vane|blade", "ballast": "ballast", "boulon": "bolt",
    "broche": "spindle", "bruleur": "burner", "buse": "nozzle", "capteur": "sensor", "chaudiere": "boiler", "cheminee": "stack|flue",
    "clapet": "valve|damper", "climatisation": "hvac|air conditioning", "commande": "control", "compresseur": "compressor",
    "compteur": "meter", "condenseur": "condenser", "conduit": "duct", "conduite": "pipe|piping|line", "courroie": "belt",
    "detecteur": "detector", "eclairage": "lighting", "engrenage": "gear", "enroulement": "winding", "equipement": "equipment",
    "evaporateur": "evaporator", "filtre": "filter", "flamme": "flame", "fluide": "fluid", "foret": "drill bit|drill",
    "fusible": "fuse", "garniture": "seal|packing", "installation": "facility|system|plant", "isolant": "insulation",
    "isolation": "insulation", "joint": "seal|gasket", "lampe": "lamp", "luminaire": "luminaire|fixture",
    "machine": "machine|equipment", "materiel": "equipment", "moteur": "motor", "outil": "tool", "palier": "bearing",
    "piece": "part|component|workpiece", "pompe": "pump", "poulie": "pulley|sheave", "purgeur": "steam trap|trap", "registre": "damper",
    "reservoir": "receiver|tank|storage", "roue": "wheel|impeller", "roulement": "bearing", "secheur": "dryer", "serpentin": "coil",
    "soupape": "valve", "thermostat": "thermostat", "transformateur": "transformer", "tube": "tube", "turbine": "turbine|impeller",
    "tuyau": "pipe", "tuyauterie": "piping", "vanne": "valve", "ventilateur": "fan", "volet": "damper",
    "echangeur": "heat exchanger|exchanger", "refrigerant": "refrigerant", "accessoire": "component", "composant": "component",
    # Matter and quantities
    "acier": "steel", "air": "air", "oxygene": "oxygen", "carbone": "carbon", "monoxyde": "monoxide", "acide": "acid|acidic",
    "bacterie": "bacteria|bacterial|biological", "boue": "sludge", "carburant": "fuel", "chaleur": "heat|thermal",
    "combustible": "fuel", "condensat": "condensate", "courant": "current", "couple": "torque", "debit": "flow",
    "depot": "deposit|scale", "dimension": "size", "eau": "water", "electricite": "electricity|electrical", "energie": "energy",
    "epaisseur": "thickness", "force": "force|load|thrust", "frequence": "frequency", "fumee": "smoke|flue gas", "gaz": "gas",
    "graisse": "grease|lubricant", "graissage": "lubrication", "grandeur": "parameter|measurement", "huile": "oil",
    "humidite": "moisture|humidity", "laiton": "brass", "lubrifiant": "lubricant", "lumiere": "light", "metal": "metal",
    "niveau": "level", "particule": "particle", "poids": "weight", "poussiere": "dust", "pression": "pressure", "puissance": "power",
    "rouille": "rust|corrosion", "salete": "dirt", "signature": "signature", "suie": "soot", "sooting": "soot", "tartre": "scale",
    "temperature": "temperature", "tension": "voltage", "trou": "hole", "ultrason": "ultrasonic", "vapeur": "steam|vapor",
    "vibration": "vibration", "vitesse": "speed|velocity", "volume": "volume",
    # States, faults and effects
    "accident": "accident|injury", "alignement": "alignment", "anomalie": "anomaly|abnormal|problem", "bouche": "clogged|plugged",
    "bouchage": "clogging|clogged", "bruit": "noise|sound", "bruyant": "noisy|noise", "cavitation": "cavitation", "cause": "cause",
    "casse": "broken|breakage|failure", "contamination": "contamination|contaminant", "corrosion": "corrosion",
    "danger": "danger|hazard|damage", "dangereux": "dangerous|hazard|unsafe", "defaillance": "failure", "defaut": "fault|defect",
    "degat": "damage", "deterioration": "deterioration|degradation", "desalignement": "misalignment",
    "desequilibre": "unbalance|imbalance", "effet": "effect", "emousse": "dull", "encrassement": "fouling|dirt|deposit",
    "erreur": "error", "etat": "condition", "exces": "excess|excessive", "explosion": "explosion|explosive", "fissure": "crack",
    "frottement": "friction|rubbing", "fuite": "leak|leakage", "humide": "wet|moisture", "incendie": "fire",
    "jeu": "clearance|looseness", "panne": "failure|breakdown", "perte": "loss", "probleme": "problem",
    "risque": "risk|hazard|danger|potential", "rupture": "failure|rupture", "surchauffe": "overheating", "surcharge": "overload",
    "surdimensionnee": "oversized", "surdimensionne": "oversized", "sousdimensionne": "undersized", "signe": "sign|symptom|indication",
    "symptome": "sign|symptom|indication", "usee": "worn|dull", "usure": "wear", "vieillissement": "aging|age|degradation",
    # Work and methods
    "analyse": "analysis", "calibration": "calibration", "calibrer": "calibration|calibrate",
    "chauffe": "overheating|overheat|heat|temperature", "chauffer": "overheating|overheat|heat|temperature",
    "conseil": "recommendation|practice", "consignation": "lockout", "consigner": "lockout", "controle": "control|inspection|check",
    "coupe": "cutting", "debrancher": "disconnect", "deconnecter": "disconnect", "demarrage": "start|startup", "demarrer": "start",
    "demontage": "disassembly|remove", "detecter": "detect|detection|identify", "detecte": "detect|detection",
    "diagnostic": "diagnostic|diagnosis", "entrainee": "driven", "entraine": "driven", "entrainement": "drive",
    "entretenir": "maintain|maintenance", "entretien": "maintenance", "essai": "test", "etalonnage": "calibration",
    "etalonner": "calibration|calibrate", "etape": "step", "evaluer": "evaluate|assess", "fonctionnement": "operation|operating",
    "formation": "training", "graisser": "lubricate|lubrication|grease", "inspecter": "inspect|inspection", "inspection": "inspection",
    "lubrification": "lubrication", "lubrifier": "lubricate|lubrication", "maintenance": "maintenance", "mesure": "measurement|measure",
    "mesurer": "measure|measurement|measured", "methode": "method|technique", "nettoyage": "cleaning", "nettoyer": "clean|cleaning",
    "percage": "drilling", "percer": "drill|drilling", "planifier": "schedule|planning|planned", "procedure": "procedure",
    "purge": "blowdown|drain", "purger": "blowdown|drain", "rebobinage": "rewinding", "rebobiner": "rewinding",
    "recuperation": "recovery", "recuperer": "recover|recovery", "reducteur": "gearbox|gear", "refroidissement": "cooling",
    "reglage": "adjustment|setting", "regler": "adjust|adjustment|setting", "remplacement": "replacement",
    "remplacer": "replace|replacement", "reparation": "repair", "reparer": "repair", "surchauffer": "overheating",
    "surveillance": "monitoring", "surveiller": "monitor|monitoring", "suivi": "monitoring|tracking",
    "suivre": "monitor|monitoring|measure|indicate", "test": "test", "tester": "test|testing|tested", "thermographie": "thermography",
    "traitement": "treatment", "traiter": "treatment|treat", "ventilation": "ventilation", "verification": "check|inspection|verify",
    # Management
    "achat": "purchase", "annuel": "annual|annually", "avantage": "advantage", "budget": "budget", "corrective": "reactive",
    "cout": "cost", "critique": "critical", "depense": "cost", "donnee": "data", "duree": "duration|time|period", "economie": "saving",
    "economiser": "save|saving", "efficacite": "efficiency", "exploitation": "operation", "fabricant": "manufacturer",
    "fiabilite": "reliability", "fournisseur": "vendor|supplier", "gain": "saving|benefit", "garantie": "warranty",
    "hebdomadaire": "weekly", "inconvenient": "disadvantage", "indicateur": "indicator|parameter", "intervalle": "interval",
    "investissement": "investment", "journalier": "daily", "jour": "daily|day", "semaine": "weekly|week", "mois": "monthly|month",
    "an": "annual|year", "annee": "annually|year", "logiciel": "software", "mensuel": "monthly", "operateur": "operator",
    "personnel": "personnel|staff", "planning": "schedule", "predictif": "predictive", "predictive": "predictive",
    "preventif": "preventive", "preventive": "preventive", "previsionnelle": "predictive", "priorite": "priority|most|critical",
    "production": "production|output", "programme": "program", "qualite": "quality", "quotidien": "daily", "reactive": "reactive",
    "rendement": "efficiency", "securite": "safety", "presence": "presence|occupancy", "occupation": "occupancy", "centree": "centered",
    "seuil": "threshold|limit", "stock": "inventory", "technicien": "technician|personnel", "tendance": "trend|trending",
    # Adjectives and times
    "automatique": "automatic", "chaud": "hot|warm", "electrique": "electrical|electric", "elevee": "high|excessive",
    "eleve": "high|excessive", "froid": "cold|cool", "grand": "large", "haute": "high", "infrarouge": "infrared",
    "insuffisant": "insufficient|poor|inadequate|low", "magnetique": "magnetic", "mauvais": "poor|improper", "mecanique": "mechanical",
    "petit": "small", "thermique": "thermal|heat", "vide": "vacuum", "hydraulique": "hydraulic", "chimique": "chemical",
    # Other frequent terms of the manuals, from the list of their most used words
    "acoustique": "acoustic|ultrasonic|sound", "affichage": "display", "appareil": "device|equipment|instrument", "aide": "help|assist", "aider": "help|assist", "alimentation": "supply|feed", "allumage": "ignition|lighting",
    "amelioration": "improvement", "ameliorer": "improve|improving", "amplitude": "amplitude", "arret": "stop|shutdown", "arreter": "stop|shut", "atelier": "facility|plant|shop",
    "augmentation": "increase", "augmenter": "increase|increasing|raise", "autorise": "allowed|permitted|authorized", "axial": "axial", "baisse": "decrease|reduction|drop",
    "baisser": "reduce|lower|decrease", "batiment": "building", "bobine": "coil|winding", "boucle": "loop", "branchement": "connection", "bride": "flange", "cadenas": "lock|padlock",
    "calcaire": "scale", "calcul": "calculation|estimate", "calculer": "calculate|estimated|estimate", "caoutchouc": "rubber", "casser": "broken|break", "chaine": "chain",
    "changement": "change|replacement", "changer": "change|replace", "charge": "load", "chauffage": "heating", "choc": "shock|impact", "circuit": "circuit",
    "circulation": "circulation|flow", "colmatage": "plugging|clogging|fouling", "colmater": "plugged|clogged|dirty", "comparer": "compare|comparing", "compression": "compression",
    "condition": "condition", "conduire": "operate", "consommation": "consumption|usage|use", "consommer": "consume|consumption|use", "constant": "constant",
    "convertisseur": "drive|converter", "couteux": "expensive|costly", "couter": "cost", "couvercle": "cover", "cycle": "cycle", "defaillant": "failed|faulty|malfunctioning",
    "degrader": "degrade|degradation|deteriorate", "deplacement": "displacement|movement", "deplacer": "move", "desequilibrer": "unbalance|unbalanced", "detendeur": "expansion valve|regulator",
    "diametre": "diameter", "diminuer": "decrease|reduce", "diminution": "decrease|reduction", "distribution": "distribution", "douille": "socket|bushing",
    "eclairement": "illuminance|light level", "ecart": "difference|variation|deviation", "echauffement": "overheating|heat", "echelle": "ladder|scale", "echouer": "fail|failed",
    "econome": "efficient", "efficace": "efficient|effective", "electronique": "electronic", "emission": "emission", "encrasser": "dirty|fouled|fouling", "endommager": "damage|damaged",
    "ensemble": "assembly|system", "entree": "inlet|input", "entrepot": "warehouse|storage", "enveloppe": "envelope|casing", "epuration": "treatment", "equilibrage": "balancing",
    "equilibrer": "balance|balancing", "estimation": "estimate", "estimer": "estimate|estimated", "etancheite": "seal|leak", "eteindre": "off|turn", "etude": "study|assessment|survey",
    "evacuation": "exhaust|discharge|drain", "evaporation": "evaporation|evaporative", "exposition": "exposure", "exterieur": "outside|outdoor", "ferme": "closed", "fermer": "close|closed",
    "fermeture": "closing|close", "fiable": "reliable", "fil": "wire", "filtration": "filtration|filter", "fixation": "mounting|fastening", "fixe": "fixed", "fonctionner": "operate|operating|running",
    "frein": "brake", "frequemment": "often|frequently|common", "frequent": "common|frequent", "froide": "cold|cool", "fuir": "leak|leaking", "gant": "gloves", "glissement": "slip",
    "goutte": "drip|droplet", "halogene": "halogen", "helice": "propeller", "identifier": "identify", "impact": "impact", "imprimer": "print", "indication": "indication", "injection": "injection",
    "installer": "install|installed", "interieur": "inside|indoor|interior", "interrupteur": "switch", "inventaire": "inventory", "journal": "log", "levage": "lifting|hoist",
    "liquide": "liquid|fluid", "local": "room|space", "longueur": "length", "machiniste": "operator", "masque": "mask|respirator", "mercure": "mercury", "minuterie": "timer",
    "modification": "modification|change", "modifier": "modify|change|modifying", "montage": "mounting|installation|assembly", "monter": "mount|mounted|install", "nocif": "harmful|toxic",
    "noter": "record|log|logs", "enregistrer": "record|log|recorded", "nuisible": "harmful", "objectif": "objective|goal|purpose", "observer": "observe|observed", "ouvert": "open", "ouverture": "opening",
    "ouvrir": "open|opening", "partiel": "partial", "perturbation": "disturbance|interference", "peser": "weigh|weight", "philosophie": "philosophy", "photographie": "photograph", "plafond": "ceiling",
    "plastique": "plastic", "plein": "full", "pointe": "peak", "polluant": "pollutant", "pollution": "pollution", "pompage": "pumping|pump", "pompier": "fire", "porte": "door", "poser": "install|installed",
    "poste": "station|workstation", "pourcentage": "percent|percentage", "precaution": "precaution|safety", "precision": "accuracy|accurate", "proactive": "proactive|pro-active", "proactif": "proactive|pro-active",
    "profondeur": "depth", "prolonger": "extend|extended", "protection": "protection|protective", "proteger": "protect|protection", "radiateur": "radiator", "ralentir": "slow|reduce",
    "rapport": "ratio|report", "recommandation": "recommendation", "recuit": "annealed", "reduction": "reduction", "reglementation": "regulation|code", "regulateur": "controller|governor|control",
    "regulation": "control", "releve": "reading|log", "relever": "record|reading|log", "rendre": "return", "reperer": "identify|detect|locate", "repere": "mark", "reseau": "network|system",
    "resistance": "resistance", "respiratoire": "respiratory", "retirer": "remove|removed", "retrait": "removal|remove", "retour": "return", "robinet": "valve", "rotation": "rotation|speed",
    "sale": "dirty|dirt", "saison": "season|seasonal", "secher": "dry|drying", "sensible": "sensitive", "serrage": "tightening|fastening", "serrer": "tighten|tightened|secure", "sonde": "probe|sensor",
    "sonore": "sound|noise|acoustic", "sortie": "outlet|output", "sortir": "leave|exit", "soudure": "weld|welding", "source": "source", "spectre": "spectrum", "stockage": "storage", "strategie": "strategy",
    "support": "support|mount", "surface": "surface", "surtension": "surge|overvoltage", "taille": "size", "tourner": "running|operate|rotate", "toxique": "toxic", "transfert": "transfer",
    "transmission": "transmission|drive", "usine": "plant|facility|factory", "usinage": "machining|cutting|drilling", "utilite": "purpose", "variation": "variation|change", "varier": "vary|variable|variation",
    "vetement": "clothing", "vider": "drain|empty", "visuel": "visual", "visuelle": "visual", "vis": "screw", "zone": "zone|area", "blessure": "injury", "blesser": "injury", "chute": "fall|drop",
    "electrocution": "shock|electrocution", "argent": "savings|cost|money", "nationale": "national|nation", "national": "national|nation", "optimal": "optimal|optimum", "optimiser": "optimize|optimizing",
    # Second pass on the same list, for the final acceptance
    "minimal": "minimum|minimal", "minimale": "minimum|minimal", "minimum": "minimum|minimal", "maximal": "maximum", "maximale": "maximum", "maximum": "maximum", "exigence": "requirement|required",
    "requis": "required|requirement", "indispensable": "must|essential|necessary|required", "essentiel": "essential|must", "conception": "design", "concevoir": "design|designed",
    "capacite": "capacity|capability", "dechet": "waste|debris", "debris": "debris", "gaspiller": "waste", "gaspillage": "waste", "ressource": "resource", "emplacement": "location|position", "position": "position",
    "delai": "response|time", "reponse": "response", "mouvement": "motion|movement", "lentille": "lens", "refoulement": "discharge", "aspiration": "suction|intake|inlet", "appoint": "make up|makeup",
    "bloquer": "stuck|blocked|closed", "bloque": "stuck|blocked|closed", "coincer": "stuck", "grippage": "seizing|seized|stuck", "soufflante": "blower", "crepine": "strainer|screen", "tamis": "screen|strainer",
    "flotteur": "float", "chaudronnerie": "vessel", "commutateur": "switch", "gradateur": "dimmer|dimming", "gradation": "dimming", "enregistreur": "logger|recorder", "etiquette": "tag|label",
    "etiquetage": "tagout|tag", "inscrire": "record|log|note", "inscription": "record|log", "formulaire": "form|sheet", "liste": "list|checklist", "retard": "delay", "attente": "standby", "secours": "backup|standby|emergency",
    "urgence": "emergency", "ailette": "fin", "carter": "housing|casing", "boitier": "housing|enclosure", "cage": "cage", "bague": "ring|race",
    "aimant": "magnet", "pole": "pole", "phase": "phase", "spire": "turn|winding", "charbon": "coal|brush", "balai": "brush", "champ": "field", "onde": "wave", "signal": "signal", "courbe": "curve",
    "spectral": "spectrum", "cartographie": "map|image", "echantillon": "sample", "prelevement": "sample|sampling", "analyser": "analyze|analysis", "dissous": "dissolved", "solide": "solid|solids", "algue": "algae|biological",
    "microbe": "biological|bacteria", "propre": "clean", "proprete": "cleanliness|clean", "resserrer": "tighten|tightened", "desserrer": "loose|loosened", "lache": "loose", "remettre": "reset|replace", "fente": "slot",
    "obstruer": "blocked|obstruction|clogged", "obstruction": "obstruction|blockage", "entraver": "obstruction", "etrangler": "throttle|throttling", "etranglement": "throttle|throttling", "derivation": "bypass", "contourner": "bypass",
    "nocturne": "night", "nuit": "night", "tarif": "rate", "facture": "bill|cost", "rentable": "cost effective|payback", "amortir": "payback", "investir": "investment",
    "groupe": "group", "regulierement": "regular|regularly|periodic", "simultanement": "group|simultaneously",
}
# Words that only shape a French sentence. Counting them would refuse most real questions. Words written the same in English with
# another meaning (use, joint, charge, pour, comment) are left out, or handled below, so that English questions keep their results.
SENTENCE = frozenset(
    "les des une aux dans sur sous avec sans par pas plus moins que qui quoi dont quel quelle quels quelles est sont etre "
    "cette ces son ses leur leurs nos vos mon mes notre votre elle elles ils nous vous combien pourquoi quand "
    "faut peut peuvent doit doivent faire fait sert servir dit dire disent indique indiquer manuel manuels "
    "verifier controler prevoir reduire eviter avant apres lors entre tres bien aussi afin "
    # Verbs and small words of a question. They ask, they do not name a subject.
    "agir ainsi alors apparait apparaitre apporte apporter arrive arriver assez aussitot autant autre autres base basee "
    "beaucoup besoin car celle celui cependant chaque chez choisir comme commence commencer comporte connaitre contient "
    "contre convient correctement cours defini definie definir dehors deja demander depuis dernier derniere devient different "
    "differente differents donc encore essayer eux existe explique expliquer facon falloir fois forme gros grosse habituel "
    "habituelle heure ici important importante intervenir intervention jamais jusqu lancer laquelle lequel lesquels lorsque "
    "maintenant meme memes mettre mieux moment montre montrer necessaire nombre normal normale nouveau nouvelle oblige "
    "obtenir ont ou parce partie passer pendant perdre permet permettent peu pire place plusieurs plutot possible pouvoir "
    "premier premiere prendre present presente presenter produire produit propre provoque provoquer puis quelque quelques "
    "raison rapidement recommande recommandee recommander reconnaitre rendre reste rien savoir selon sera seul seule "
    "tombe tombent tomber rencontre rencontrent rencontrer rencontree rencontrees dela lorsqu celui survient surviennent survenir subit subir "
    "seulement simple sinon soit souvent suite surtout tant tard tellement temps toucher toujours tous tout toute toutes "
    "travail travailler trop trouve trouver uniquement utile utiles utilisation utilise utiliser valeur venir vers veut "
    "viennent vient voir "
    # Numbers, quantities and links, whatever the subject
    "ete deux trois quatre cinq six sept huit neuf dix moitie part parts double environ presque quasi total totale totaux moyen moyenne moyennes certain certaine certains certaines "
    "aucun aucune chacun chacune beaucoup divers diverses nombreux nombreuses ensemble suivant suivante suivants suivantes vis actuel actuelle actuellement eventuel eventuelle "
    "principal principale principaux principales general generale generalement globale global particulier particuliere specifique specifiques type types genre sorte sortes exemple exemples "
    "bon bonne bons bonnes meilleur meilleure meilleurs grave difficile facile facilement simplement directement lent lente rapide mal vraiment parfois rarement ailleurs partout dedans dessus dessous "
    "moins davantage autour travers malgre sauf hormis tandis pourtant toutefois neanmoins cas maniere cadre point points chose choses question questions reponse fin debut milieu cote cotes face lieu "
    "personne personnes gens quiconque auquel auxquels desquels duquel droit lors puisque quant ceci cela celles ceux leur leurs mien notamment egalement".split())
# Verbs that shape a question, in any of their forms. A verb that names a work of maintenance is in WORDS instead.
ASKING = re.compile(
    r"(?:finir?|finis\w*|finit|finissent|laiss\w+|assur(?:er?|es?|ent|ait|aient|ons)|intervien\w*|intervenu\w*|serv\w+|donn(?:er?|ent|ez|ons|ait)|gard(?:er?|ent|ez)|appel\w+|concern\w+|apport\w+|"
    r"tien\w*|tenir|plac(?:er?|ent|ez)|met|mets|mettent|obtien\w*|obtenu\w*|consist\w+|cherch\w+|recherch\w+|existe\w*|sembl\w+|devien\w*|devenir|rest\w+|pass(?:er?|ent|ait)|compt\w+|permett\w+|"
    r"faut|fallait|faudrait|doive\w*|devrai\w*|devons|devez|devait|pourrai\w*|pouvait|pouvons|pouvez|peux|veux|voudrai\w*|voulez|sais|sait|saurai\w*|savez|vois|voit|voient|font|faisait|ferait|fera|"
    r"etait|etaient|serait|seraient|seront|avait|avaient|aurait|auront|avons|avez|vais|allez|allons|expliqu\w+|signifi\w+|choisi\w*|decrire|decri\w+|precis(?:er|ez|e)|propos\w+|demand\w+|"
    r"provoqu\w+|entraine(?:r|nt)|caus(?:er|ent|ait)|cree\w*|creer|ajout\w+|essay\w+|pren\w+|pris\w*|gagn\w+|depend\w*|suffi\w*|convien\w*|necessit\w+|exig\w+|oblig\w+|parl\w+|connai\w+|connu\w*|apparai\w+|reconnai\w+|surveni\w+|agi[rt]\w*|import\w+|vaut|valent|recour\w+)")
# Words that look alike and mean something else. They never become the English word by their spelling.
FALSE_FRIENDS = frozenset("actuel actuelle actuellement eventuel eventuelle eventuellement location librairie journee ancien sensible realiser assister attendre blesser chance "
                          "coin crayon figure formation grappe hasard large lecture monnaie office passage patron phrase piece prevenir regard rester route stage tissu".split())
SPELLINGS = (("isation", "ization"), ("ique", "ic"), ("iques", "ic"), ("ique", "ical"), ("ite", "ity"), ("ites", "ity"), ("ie", "y"), ("ies", "y"), ("eur", "or"), ("eurs", "or"),
             ("eur", "er"), ("aire", "ary"), ("aires", "ary"), ("if", "ive"), ("ifs", "ive"), ("eux", "ous"), ("euse", "ous"), ("elle", "al"), ("el", "al"), ("ale", "al"), ("aux", "al"),
             ("ance", "ance"), ("ence", "ence"), ("tion", "tion"), ("e", ""), ("es", ""), ("s", ""), ("", ""))
ENDINGS = ("eraient", "erait", "eront", "aient", "erent", "antes", "ante", "ants", "ees", "ait", "ant", "ent", "era", "ee", "es", "er", "ez", "e")
IGNORED = ("comment", "pour", "son")  # Ignored in a French sentence only: English words with another meaning.


def equivalents(word):
    """The entry of a word, after its regular plural and feminine forms."""
    for form in dict.fromkeys((word, word.rstrip("sx"), word.removesuffix("es"), word.removesuffix("e"), word.removesuffix("es") + "e")):
        if form in WORDS:
            return WORDS[form]
    for ending in ENDINGS:  # « économisé », « économisait » and « économisent » are the verb « économiser ».
        if word.endswith(ending) and len(word) - len(ending) >= 4 and word.removesuffix(ending) + "er" in WORDS:
            return WORDS[word.removesuffix(ending) + "er"]
    return None


def cognate(word, vocabulary):
    """The English word of the documents that is written almost the same, such as « système » and "system"."""
    if len(word) < 6 or word in FALSE_FRIENDS:
        return None
    for ending, english in SPELLINGS:
        candidate = word.removesuffix(ending) + english
        if word.endswith(ending) and len(candidate) >= 5 and candidate in vocabulary:
            return candidate
    # « centrifuge » and "centrifugal", « absolue » and "absolute": the same beginning, and an ending of a few letters.
    start = word[:max(6, len(word) - 3)]
    near = sorted((other for other in vocabulary if other.startswith(start) and abs(len(other) - len(word)) <= 3), key=lambda other: (abs(len(other) - len(word)), other))
    return "|".join(near[:3]) or None


def concepts(question, vocabulary=frozenset()):
    """What a French question asks, each as its English equivalents, or None when the question is not in French.

    `vocabulary` holds the words of the documents. A word that is also one of them does not show that a question is in French.
    """
    text = unicodedata.normalize("NFC", question.casefold())
    text = re.sub(r"\busés?\b", "usee", text)  # Without its accent, "usé" would become the English "use".
    text = normalize(text.replace("’", "'"))
    words = re.findall(r"[^\W_]+", text)
    if not any(not {word, word.removesuffix("s")} & set(vocabulary) and (word in SENTENCE or equivalents(word)) for word in words):
        return None
    found = []
    for expression, english in sorted(EXPRESSIONS.items(), key=lambda item: -len(item[0])):
        text, count = re.subn(rf"\b{re.escape(expression)}\b", " ", text)
        found += [tuple(english.split("|"))] if count else []
    belt = "courroie" in text
    for word in re.findall(r"[^\W_]+", text):
        if len(word) <= 2 or word in SENTENCE or word in IGNORED or (not equivalents(word) and ASKING.fullmatch(word)):
            continue
        # The tension of a belt is not electrical.
        found.append(("tension",) if belt and word == "tension" else tuple((equivalents(word) or cognate(word, vocabulary) or word).split("|")))
    return list(dict.fromkeys(found))


def unlisted(ideas, vocabulary):
    """Words of a French question that have no English equivalent here and that the documents do not contain either."""
    return [idea[0] for idea in ideas if len(idea) == 1 and " " not in idea[0]
            and not {idea[0], idea[0].removesuffix("s")} & set(vocabulary) and idea[0] not in _ENGLISH]


_ENGLISH = {word for entry in (*WORDS.values(), *EXPRESSIONS.values()) for word in entry.replace("|", " ").split()}
