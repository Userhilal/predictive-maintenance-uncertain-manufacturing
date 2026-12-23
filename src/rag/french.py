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
    "coup de belier": "water hammer", "coups de belier": "water hammer", "purgeur de vapeur": "steam trap", "purgeurs de vapeur": "steam
    trap",
    "air comprime": "compressed air", "eau glacee": "chilled water", "eau chaude": "hot water", "eau d'alimentation": "feedwater",
    "variateur de vitesse": "variable speed|variable frequency|vsd|vfd", "variateur de frequence": "variable frequency|vsd|vfd|variable
    speed",
    "variateurs de vitesse": "variable speed|variable frequency|vsd|vfd", "groupe froid": "chiller", "groupes froids": "chiller",
    "centree sur la fiabilite": "reliability centered", "basee sur la fiabilite": "reliability centered", "perte de charge": "pressure
    drop",
    "pertes de charge": "pressure drop", "facteur de puissance": "power factor", "mise a la terre": "ground", "camera thermique":
    "infrared|thermography",
    "main d'oeuvre": "labor", "pieces de rechange": "parts|spare", "piece de rechange": "parts|spare", "arret machine": "downtime",
    "temps d'arret": "downtime", "duree de vie": "life", "consommation d'energie": "energy consumption|energy use", "pompe a vide":
    "vacuum pump",
    "chute de tension": "voltage drop", "roue a aubes": "impeller", "exces d'air": "excess air", "gaz de combustion": "flue gas|combustion",
    "avance du foret": "feed", "effort de coupe": "force|thrust|load", "arete de coupe": "cutting edge", "aretes de coupe": "cutting edge",
}
WORDS = {
    # Machines and parts
    "accouplement": "coupling", "ampoule": "lamp|bulb", "arbre": "shaft", "aube": "vane|blade", "ballast": "ballast", "boulon": "bolt",
    "broche": "spindle", "bruleur": "burner", "buse": "nozzle", "capteur": "sensor", "chaudiere": "boiler", "cheminee": "stack|flue",
    "clapet": "valve|damper", "climatisation": "hvac|air conditioning", "commande": "control", "compresseur": "compressor", "compteur":
    "meter",
    "condenseur": "condenser", "conduit": "duct", "conduite": "pipe|piping|line", "courroie": "belt", "detecteur": "detector",
    "eclairage": "lighting",
    "engrenage": "gear", "enroulement": "winding", "equipement": "equipment", "evaporateur": "evaporator", "filtre": "filter", "flamme":
    "flame",
    "fluide": "fluid", "foret": "drill bit|drill", "fusible": "fuse", "garniture": "seal|packing", "installation": "facility|system|plant",
    "isolant": "insulation", "isolation": "insulation", "joint": "seal|gasket", "lampe": "lamp", "luminaire": "luminaire|fixture",
    "machine": "machine|equipment",
    "materiel": "equipment", "moteur": "motor", "outil": "tool", "palier": "bearing", "piece": "part|component|workpiece", "pompe": "pump",
    "poulie": "pulley|sheave", "purgeur": "steam trap|trap", "registre": "damper", "reservoir": "receiver|tank|storage", "roue":
    "wheel|impeller",
    "roulement": "bearing", "secheur": "dryer", "serpentin": "coil", "soupape": "valve", "thermostat": "thermostat", "transformateur":
    "transformer",
    "tube": "tube", "turbine": "turbine|impeller", "tuyau": "pipe", "tuyauterie": "piping", "vanne": "valve", "ventilateur": "fan",
    "volet": "damper", "echangeur": "heat exchanger|exchanger", "refrigerant": "refrigerant", "accessoire": "component", "composant":
    "component",
    # Matter and quantities
    "acier": "steel", "air": "air", "oxygene": "oxygen", "carbone": "carbon", "monoxyde": "monoxide", "acide": "acid|acidic",
    "bacterie": "bacteria|bacterial|biological", "boue": "sludge", "carburant": "fuel", "chaleur": "heat|thermal",
    "combustible": "fuel", "condensat": "condensate", "courant": "current", "couple": "torque", "debit": "flow", "depot":
    "deposit|scale", "dimension": "size",
    "eau": "water", "electricite": "electricity|electrical", "energie": "energy", "epaisseur": "thickness", "force":
    "force|load|thrust", "frequence": "frequency",
    "fumee": "smoke|flue gas", "gaz": "gas", "graisse": "grease|lubricant", "graissage": "lubrication", "grandeur":
    "parameter|measurement", "huile": "oil",
    "humidite": "moisture|humidity", "laiton": "brass", "lubrifiant": "lubricant", "lumiere": "light", "metal": "metal", "niveau": "level",
    "particule": "particle", "poids": "weight", "poussiere": "dust", "pression": "pressure", "puissance": "power", "rouille":
    "rust|corrosion",
    "salete": "dirt", "signature": "signature", "suie": "soot", "sooting": "soot", "tartre": "scale", "temperature": "temperature",
    "tension": "voltage",
    "trou": "hole", "ultrason": "ultrasonic", "vapeur": "steam|vapor", "vibration": "vibration", "vitesse": "speed|velocity", "volume":
    "volume",
    # States, faults and effects
    "accident": "accident|injury", "alignement": "alignment", "anomalie": "anomaly|abnormal|problem", "bouche": "clogged|plugged",
    "bouchage": "clogging|clogged",
    "bruit": "noise|sound", "bruyant": "noisy|noise", "cavitation": "cavitation", "cause": "cause", "casse": "broken|breakage|failure",
    "contamination": "contamination|contaminant",
    "corrosion": "corrosion", "danger": "danger|hazard|damage", "dangereux": "dangerous|hazard|unsafe", "defaillance": "failure",
    "defaut": "fault|defect", "degat": "damage",
    "deterioration": "deterioration|degradation", "desalignement": "misalignment", "desequilibre": "unbalance|imbalance", "effet":
    "effect", "emousse": "dull",
    "encrassement": "fouling|dirt|deposit", "erreur": "error", "etat": "condition", "exces": "excess|excessive", "explosion":
    "explosion|explosive", "fissure": "crack",
    "frottement": "friction|rubbing", "fuite": "leak|leakage", "humide": "wet|moisture", "incendie": "fire", "jeu":
    "clearance|looseness", "panne": "failure|breakdown",
    "perte": "loss", "probleme": "problem", "risque": "risk|hazard|danger|potential", "rupture": "failure|rupture", "surchauffe":
    "overheating", "surcharge": "overload", "surdimensionnee": "oversized", "surdimensionne": "oversized", "sousdimensionne":
    "undersized",
    "signe": "sign|symptom|indication", "symptome": "sign|symptom|indication", "usee": "worn|dull", "usure": "wear", "vieillissement":
    "aging|age|degradation",
    # Work and methods
    "analyse": "analysis", "calibration": "calibration", "calibrer": "calibration|calibrate", "chauffe":
    "overheating|overheat|heat|temperature",
    "chauffer": "overheating|overheat|heat|temperature", "conseil": "recommendation|practice", "consignation": "lockout", "consigner":
    "lockout", "controle": "control|inspection|check", "coupe": "cutting",
    "debrancher": "disconnect", "deconnecter": "disconnect", "demarrage": "start|startup", "demarrer": "start", "demontage":
    "disassembly|remove", "detecter": "detect|detection|identify",
    "detecte": "detect|detection", "diagnostic": "diagnostic|diagnosis", "entrainee": "driven", "entraine": "driven", "entrainement":
    "drive", "entretenir": "maintain|maintenance",
    "entretien": "maintenance", "essai": "test", "etalonnage": "calibration", "etalonner": "calibration|calibrate", "etape": "step",
    "evaluer": "evaluate|assess",
    "fonctionnement": "operation|operating", "formation": "training", "graisser": "lubricate|lubrication|grease", "inspecter":
    "inspect|inspection", "inspection": "inspection",
    "lubrification": "lubrication", "lubrifier": "lubricate|lubrication", "maintenance": "maintenance", "mesure": "measurement|measure",
    "mesurer": "measure|measurement|measured",
    "methode": "method|technique", "nettoyage": "cleaning", "nettoyer": "clean|cleaning", "percage": "drilling", "percer":
    "drill|drilling", "planifier": "schedule|planning|planned",
    "procedure": "procedure", "purge": "blowdown|drain", "purger": "blowdown|drain", "rebobinage": "rewinding", "rebobiner":
    "rewinding", "recuperation": "recovery",
    "recuperer": "recover|recovery", "reducteur": "gearbox|gear", "refroidissement": "cooling", "reglage": "adjustment|setting",
    "regler": "adjust|adjustment|setting", "remplacement": "replacement",
    "remplacer": "replace|replacement", "reparation": "repair", "reparer": "repair", "surchauffer": "overheating", "surveillance":
    "monitoring", "surveiller": "monitor|monitoring",
    "suivi": "monitoring|tracking", "suivre": "monitor|monitoring|measure|indicate", "test": "test", "tester": "test|testing|tested",
    "thermographie": "thermography", "traitement": "treatment",
    "traiter": "treatment|treat", "ventilation": "ventilation", "verification": "check|inspection|verify",
    # Management
    "achat": "purchase", "annuel": "annual|annually", "avantage": "advantage", "budget": "budget", "corrective": "reactive", "cout":
    "cost", "critique": "critical",
    "depense": "cost", "donnee": "data", "duree": "duration|time|period", "economie": "saving", "economiser": "save|saving",
    "efficacite": "efficiency", "exploitation": "operation",
    "fabricant": "manufacturer", "fiabilite": "reliability", "fournisseur": "vendor|supplier", "gain": "saving|benefit", "garantie":
    "warranty", "hebdomadaire": "weekly",
    "inconvenient": "disadvantage", "indicateur": "indicator|parameter", "intervalle": "interval", "investissement": "investment",
    "journalier": "daily", "jour": "daily|day", "semaine": "weekly|week", "mois": "monthly|month", "an": "annual|year", "annee":
    "annually|year", "logiciel": "software",
    "mensuel": "monthly", "operateur": "operator", "personnel": "personnel|staff", "planning": "schedule", "predictif": "predictive",
    "predictive": "predictive",
    "preventif": "preventive", "preventive": "preventive", "previsionnelle": "predictive", "priorite": "priority|most|critical",
    "production": "production|output", "programme": "program",
    "qualite": "quality", "quotidien": "daily", "reactive": "reactive", "rendement": "efficiency", "securite": "safety", "presence":
    "presence|occupancy", "occupation": "occupancy", "centree": "centered", "seuil": "threshold|limit", "stock": "inventory",
    "technicien": "technician|personnel", "tendance": "trend|trending",
    # Adjectives and times
    "automatique": "automatic", "chaud": "hot|warm", "electrique": "electrical|electric", "elevee": "high|excessive", "eleve":
    "high|excessive", "froid": "cold|cool", "grand": "large",
    "haute": "high", "infrarouge": "infrared", "insuffisant": "insufficient|poor|inadequate|low", "magnetique": "magnetic", "mauvais":
    "poor|improper", "mecanique": "mechanical", "petit": "small",
    "thermique": "thermal|heat", "vide": "vacuum", "hydraulique": "hydraulic", "chimique": "chemical", "groupe": "group",
    "regulierement": "regular|regularly|periodic", "simultanement": "group|simultaneously",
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
    "seulement simple sinon soit souvent suite surtout tant tard tellement temps toucher toujours tous tout toute toutes "
    "travail travailler trop trouve trouver uniquement utile utiles utilisation utilise utiliser valeur venir vers veut "
    "viennent vient voir zone".split())
IGNORED = ("comment", "pour", "son")  # Ignored in a French sentence only: English words with another meaning.


def equivalents(word):
    """The entry of a word, after its regular plural and feminine forms."""
    for form in dict.fromkeys((word, word.rstrip("sx"), word.removesuffix("es"), word.removesuffix("e"), word.removesuffix("es") + "e")):
        if form in WORDS:
            return WORDS[form]
    return None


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
        if len(word) <= 2 or word in SENTENCE or word in IGNORED:
            continue
        # The tension of a belt is not electrical.
        found.append(("tension",) if belt and word == "tension" else tuple((equivalents(word) or word).split("|")))
    return list(dict.fromkeys(found))


def unlisted(ideas, vocabulary):
    """Words of a French question that have no English equivalent here and that the documents do not contain either."""
    return [idea[0] for idea in ideas if len(idea) == 1 and " " not in idea[0]
            and not {idea[0], idea[0].removesuffix("s")} & set(vocabulary) and idea[0] not in _ENGLISH]


_ENGLISH = {word for entry in (*WORDS.values(), *EXPRESSIONS.values()) for word in entry.replace("|", " ").split()}
