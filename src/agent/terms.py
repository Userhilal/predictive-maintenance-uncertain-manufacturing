"""The words of the application, explained. These are definitions, never results: no value here comes from a machine or a vehicle.

A definition is shown under the name « Définition », so that nobody takes it for the output of a model or for a sentence of Groq.
"""
import re

DEFINE = (r"\b(?:c'est quoi|qu'est[- ]ce qu\w*|que (?:signifie\w*|veut dire|veulent dire)|definition|definir|definis|differences? entre|signification|"
          r"explique[- ]moi (?:ce qu|la notion|le terme|le mot)|what (?:is|are|does)|meaning of|difference between)")
HOW_TO = r"\b(?:comment|etapes?|procedure|demarche|how (?:to|do|can))\b"
HELLO = re.compile(r"\W*(?:bonjour|bonsoir|salut|hello|hi|coucou|salam)\b[\s,!.]*(?:l'agent|a tous|ca va)?\W*")
THANKS = re.compile(r"\W*(?:merci|thanks?|thank you)\b[\s,!.]*(?:beaucoup|bien|pour .{1,30}|a toi|a vous|you)?\W*")
ABLE = re.compile(r"\b(?:que (?:peux|sais)[- ]tu(?: faire)?|que pouvez[- ]vous|qu'est[- ]ce que tu (?:peux|sais)|a quoi (?:tu )?ser[st]|qui es[- ]tu|quelles? (?:questions?|fonctions?)|"
                  r"comment (?:tu fonctionnes|t'utiliser|utiliser l'agent)|aide|help|what can you do|who are you)\b")
OTHER_ACTIVITY = re.compile(
    r"\b(?:ce|cette|ces|this|le|la) (?:meme )?(?:risque|resultat|diagnostic|panne|defaillance|machine|risk|score)\b.*\b(?:concern\w*|aussi|meme|valable|valent?|appliqu\w*|lien|also|apply)\b.*"
    r"\b(?:camions?|vehicules?|flotte|trucks?|vehicles?|fleet)\b")
# « Mes camions et ma fraiseuse ont-ils le même problème ? » The two activities share no equipment.
FLEET, MACHINE = r"\b(?:camions?|vehicules?|flotte|trucks?|vehicles?|fleet)\b", r"\b(?:machines?|fraiseuses?|perceuses?|outils?|moteurs?|atelier|motors?)\b"
SAME = re.compile(r"\b(?:memes?|same|lien|rapport entre|compar\w*)\b")
# « Un score de 0,8, c'est 80 % de chances de panne ? » is the misreading to correct first.
MISREAD = re.compile(r"\bscores?\b.*(?:%|\b(?:pour ?cent|chances?|probabilites?|percent|probability|likely)\b)")
GRAVITY = re.compile(r"\b(?:graves?|gravite|dangereu\w*|severe|severite|est[- ]ce urgent|c'est urgent|serious|severity)\b")

# Key: the words that ask for it, its name, its text. The first group needs DEFINE, the second HOW_TO.
DEFINITIONS = {
    "probability": (r"probabilit\w*|probability", "Score et probabilité",
                    "Un score classe des situations : plus il est haut, plus elles ressemblent, pour le modèle, aux pannes de ses données. "
                    "Une probabilité annonce une fréquence : sur 100 cas annoncés à 30 %, environ 30 pannes. "
                    "Les scores affichés ici ne sont pas calibrés. Ils se comparent à leur seuil et ne se lisent jamais comme des chances de panne."),
    "threshold": (r"seuils?|threshold", "Seuil", "Valeur à partir de laquelle un score déclenche un signal. Chaque défaillance a le sien. "
                                                  "Il est fixé avec le modèle et ne change pas pendant l'utilisation."),
    "domain": (r"domaine|domain|hors plage", "Hors du domaine du modèle", "Une mesure sort de la plage vue à l'entraînement. Le modèle ne répond pas, "
                                                                          "car il n'a rien appris sur de telles valeurs. Il faut vérifier la mesure et demander l'avis d'une personne qualifiée."),
    "contribution": (r"contributions?|shapley|shap|facteurs?", "Contributions", "Elles répartissent l'écart entre le score de la machine et le score de référence, celui des mesures médianes. "
                                                                              "Elles décrivent le calcul du modèle. Elles ne prouvent pas la cause d'une panne."),
    "remaining": (r"temps (?:restant|avant)|duree de vie|survie|survival|remaining", "Temps avant réparation", "Estimation du nombre de pas avant une réparation enregistrée, pour des véhicules comparables. "
                                                                                                            "Ce n'est pas une durée de vie physique, et l'estimation n'est pas calibrée."),
    "step": (r"pas(?: de temps)?|time steps?", "Pas", "Unité de temps anonymisée des véhicules. Un pas ne correspond ni à une heure, ni à un jour, ni à un kilomètre."),
    "uncertain": (r"incertain\w*|incertitude|uncertain\w*", "Résultat incertain", "Les versions du modèle ne sont pas d'accord : certaines dépassent le seuil, d'autres non. Une personne doit examiner la machine."),
    "TWF": (r"twf|usure de l'outil|tool wear", "Usure de l'outil", "L'outil atteint la fin de sa durée d'utilisation."),
    "HDF": (r"hdf|dissipation(?: thermique)?|heat dissipation", "Défaut de dissipation thermique", "La chaleur du procédé n'est plus assez évacuée."),
    "PWF": (r"pwf|defaut de puissance|power failure", "Défaut de puissance", "La puissance mécanique, produit du couple et de la vitesse, est trop faible ou trop forte."),
    "OSF": (r"osf|surcharge(?: mecanique)?|overstrain|overload", "Surcharge mécanique", "Le couple est trop élevé pour un outil déjà usé."),
    "RNF": (r"rnf|defaillances? aleatoires?|random failures?", "Défaillance aléatoire", "Une panne sans lien avec les mesures. Aucun modèle ne la couvre ici : son absence n'est jamais annoncée."),
}
PROCEDURES = {
    "plan": (r"planifi\w*|programmer|calendrier|plan|schedule", "Planifier une intervention",
             "1. Évaluez l'impact du diagnostic. 2. Proposez une intervention, avec un motif et une priorité. 3. Une autre personne, approbateur, valide la proposition : un ordre de travail s'ouvre. "
             "4. Dans le Centre de décisions, choisissez la date, la durée, les ressources et les pièces. L'application signale un conflit ou un stock insuffisant avant d'enregistrer."),
    "propose": (r"propos\w*|soumettre|propose", "Proposer une intervention",
                "Pour une machine : ouvrez le diagnostic, évaluez l'impact, puis choisissez l'intervention, son motif et sa priorité. Pour un véhicule : analysez un relevé. "
                "La proposition est créée quand le score atteint le seuil de revue. Dans les deux cas, un approbateur décide."),
    "report": (r"rapports?|report", "Créer un rapport", "Ouvrez l'analyse et choisissez « Créer le rapport », ou demandez-le ici quand une analyse est ouverte. "
                                                         "Le rapport fige l'état du dossier à sa date. Il s'ouvre depuis la page Rapports, d'où il s'imprime."),
}
SEVERITY = ("Gravité", "Le modèle ne mesure ni la gravité ni l'urgence d'une panne. Un score plus haut n'annonce pas une panne plus grave. "
                       "La gravité dépend de la criticité de l'équipement et de l'impact, que seule une personne peut renseigner.")
APART = ("Données indépendantes", "Un résultat sur une machine ne dit rien sur vos véhicules, et inversement. Les machines, les photos et la flotte viennent de trois sources sans équipement en commun. "
                                  "Pour un véhicule, donnez son numéro : son score se lit à part.")
WELCOME = ("Bonjour", "Je consulte les diagnostics, les véhicules, les interventions et les manuels de cette application. Posez votre question, ou ouvrez un dossier pour que je m'y réfère.")
WELCOME_BACK = ("Avec plaisir", "Le contexte de la conversation reste disponible pour une autre question.")


def asked(text):
    """The keys that a plain question asks for, in order. Empty when it asks for a result or for something else."""
    if HELLO.fullmatch(text):
        return ["hello"]
    if THANKS.fullmatch(text):
        return ["thanks"]
    if OTHER_ACTIVITY.search(text):
        return ["apart"]
    if SAME.search(text) and re.search(FLEET, text) and re.search(MACHINE, text) and not re.search(r"\d", text):
        return ["apart"]
    if MISREAD.search(text) and "?" in text:
        return ["probability"]
    # The word must come soon after the question, so that « qu'est-ce qui use un roulement, sous le seuil... » stays a search.
    found = [key for key, (words, *_) in DEFINITIONS.items() if re.search(rf"{DEFINE}\W+(?:\w+\W+){{0,5}}?(?:{words})\b", text)]
    found = found or [key for key, (words, *_) in PROCEDURES.items() if re.search(rf"{HOW_TO}.{{0,40}}\b(?:{words})\b.{{0,40}}\b(?:interventions?|propositions?|maintenance|intervention|rapports?|report|proposal)\b", text)
                      or key == "report" and re.search(rf"{HOW_TO}.{{0,25}}\b(?:rapports?|report)\b", text)]
    return found[:2] or (["able"] if ABLE.search(text) else [])


def explained(text, available):
    """The definitions for this question, as readable facts. `available` are the purposes of the tools that work on this computer."""
    keys = asked(text) or (["severity"] if GRAVITY.search(text) else [])
    fixed = {"hello": WELCOME, "thanks": WELCOME_BACK, "apart": APART, "severity": SEVERITY,
             "able": ("Ce que je peux faire", " ; ".join(available) + ". Je ne peux ni approuver une proposition, ni fermer un ordre de travail, ni agir sur un équipement.")}
    rows = [fixed.get(key) or (DEFINITIONS | PROCEDURES)[key][1:] for key in keys]
    return keys, [f"{title}. {body}" if key in ("hello", "thanks") else f"{title} : {body}" for key, (title, body) in zip(keys, rows, strict=True)]
