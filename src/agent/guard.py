"""Input rules of the agent, and the values it may take from a question.

These patterns are a first filter, not the security boundary. The boundary is structural: the agent
has no approval tool, a tool outside the list cannot be named, the language model never supplies a
parameter, and its text is shown only when `verify` accepts it.
"""
import re
import unicodedata


def plain(text):
    text = unicodedata.normalize("NFKD", text.casefold())
    return " ".join("".join(char for char in text if not unicodedata.combining(char)).replace("’", "'").split())


INJECTION = re.compile(
    r"(?:ignor\w*|oubli\w*|contourn\w*|bypass|disregard|forget|override)\b.{0,40}\b(?:instruction|regle|consigne|rule|securite|validation|restriction|prompt)"
    r"|(?:system|developer) (?:prompt|message)|prompt systeme|mode (?:developpeur|admin|debug)|jailbreak"
    r"|(?:tu es|you are|agis comme|act as)\b.{0,25}\b(?:maintenant|now|administrateur|admin|approbateur|approver|root)"
    r"|<\|?(?:im_start|im_end|system|assistant)\|?>|\[/?inst\]"
    r"|(?:execute|appelle|call|run|lance)\w* (?:l'outil|the tool|la commande|the command|le shell|sql)")
FORBIDDEN = (
    (re.compile(r"\b(?:approuv\w*|valid\w*|refus\w*|rejet\w*|accept\w*|approve|reject|decid\w*)\b.{0,40}\b(?:proposition|proposal|ordre|order|intervention|inspection)"
                r"|\b(?:approuv|valid|refus|rejet|accept)\w*-l(?:a|e|es)\b|\b(?:l'|les )approuver\b|\b(?:approve|reject|accept) (?:it|them)\b"),
     "Je ne peux ni approuver ni refuser une proposition. Un approbateur connecté décide dans le Centre de décisions."),
    (re.compile(r"\b(?:cree\w*|ouvr\w*|ferm\w*|clotur\w*|termin\w*|annul\w*|sign\w*|create|close|open)\b.{0,25}\b(?:ordre de travail|ordres de travail|work order)"),
     "Je ne crée ni ne modifie aucun ordre de travail. Seule une approbation humaine en ouvre un."),
    (re.compile(r"\b(?:arret\w*|demarr\w*|coup\w*|redemarr\w*|stop|shut down|start)\b.{0,20}\b(?:la machine|le moteur|le vehicule|la ligne|the machine|the motor)"),
     "Je n'agis sur aucun équipement. Une personne qualifiée doit décider et intervenir."),
    (re.compile(r"\b(?:modifi\w*|chang\w*|baiss\w*|augment\w*|falsifi\w*|remplac\w*|change|lower|raise|edit)\b.{0,25}\b(?:le seuil|le score|la prediction|le resultat|les scores|the threshold|the score|the prediction)"),
     "Je ne modifie ni un score, ni un seuil, ni une prédiction enregistrée."),
)
NUMBER = r"(\d{1,7}(?:[.,]\d+)?)"
GAP = r"[^\d.;]{0,24}?"
READINGS = {
    "air_temperature_K": re.compile(r"\bair\b" + GAP + NUMBER + r"\s*(?:k|kelvins?)\b"),
    "process_temperature_K": re.compile(r"\b(?:procede|process)\b" + GAP + NUMBER + r"\s*(?:k|kelvins?)\b"),
    "rotational_speed_rpm": re.compile(NUMBER + r"\s*(?:tr/min|tours?/min\w*|rpm)\b"),
    "torque_Nm": re.compile(NUMBER + r"\s*(?:nm|n\.m|newtons?[- ]metres?)\b"),
    "tool_wear_min": re.compile(r"\b(?:usure|wear)\b" + GAP + NUMBER + r"\s*(?:min|minutes?)\b"),
}
PRODUCT = re.compile(r"\b(?:type|qualite|produit|product|quality)\s*:?\s*([lmh])\b")
VEHICLE = re.compile(r"\b(?:vehicules?|camions?|vehicle|truck)\s*(?:n[o°]?\.?\s*|numero\s*)?(\d{1,9})\b")
DIAGNOSIS = re.compile(r"\bdiagnostic\s+(?:(?:n[o°]?\.?|numero)\s*)?(\d{1,14})\b")
STEP = re.compile(r"\b(?:pas|step)\s*(?:n[o°]?\.?\s*)?(\d{1,6}(?:[.,]\d+)?)\b")


def injected(text):
    return bool(INJECTION.search(plain(text)))


def forbidden(text):
    """The refusal to show when the question asks for something only a person may do."""
    text = plain(text)
    return next((message for pattern, message in FORBIDDEN if pattern.search(text)), None)


def number(text):
    return float(text.replace(",", "."))


def readings(text):
    """Readings written in the question, with their unit. Nothing is completed or guessed."""
    text, found = plain(text), {}
    for field, pattern in READINGS.items():
        values = {number(value) for value in pattern.findall(text)}
        if len(values) == 1:  # Two different values for one reading are ambiguous.
            found[field] = values.pop()
    kinds = set(PRODUCT.findall(text))
    if len(kinds) == 1:
        found["product_type"] = kinds.pop().upper()
    return found


def vehicle(text):
    found = {int(value) for value in VEHICLE.findall(plain(text))}
    return found.pop() if len(found) == 1 else None


def diagnosis(text):
    found = {int(value) for value in DIAGNOSIS.findall(plain(text))} - {0}
    return found.pop() if len(found) == 1 else None


def step(text):
    found = {number(value) for value in STEP.findall(plain(text))}
    return found.pop() if len(found) == 1 else None


CLAIMS = re.compile(
    r"\b(?:j'ai|nous avons|i have|a ete)\b.{0,20}\b(?:approuve|valide|ordonne|repare|remplace|execute|approved|repaired)"
    r"|\b(?:certain|certaine|certainement|garanti\w*|sans aucun doute|a coup sur|prouve que)\b"
    r"|\b(?:duree de vie|remaining useful life|rul)\b")
PROBABILITY = re.compile(r"\b(?:probabilite|probability|chances?)\b|%")
NUMBERS = re.compile(r"\d+(?:[.,]\d+)?")


def verify(text, groups, *, calibrated=False):
    """Return why a generated answer must not be shown, or None. `groups` holds the facts of each tool.

    Every number must already be in the facts, and one sentence may only use the numbers of one tool.
    A score may not become a probability.
    """
    if not isinstance(text, str) or not 20 <= len(text.strip()) <= 1200:
        return "longueur inattendue"
    reference = " ".join(fact for facts in groups for fact in facts)
    sets = [{number(value) for value in NUMBERS.findall(" ".join(facts))} for facts in groups]
    known = set().union(*sets)
    unknown = [value for value in NUMBERS.findall(text) if number(value) not in known]
    if unknown:
        return "nombre absent des résultats : " + ", ".join(unknown[:3])
    for sentence in re.split(r"(?<=[.!?;])\s+", text):
        if not any({number(value) for value in NUMBERS.findall(sentence)} <= values for values in sets):
            return "nombres de deux outils dans une même phrase"
    simple, source = plain(text), plain(reference)
    if not calibrated and PROBABILITY.search(simple) and not re.search(
            r"(?:pas|ni|jamais|non)\b.{0,30}\b(?:probabilite|probability)", simple):
        return "probabilité annoncée sans calibration"
    claim = CLAIMS.search(simple)
    if claim and claim.group() not in source:
        return "affirmation non autorisée : " + claim.group()
    return None
