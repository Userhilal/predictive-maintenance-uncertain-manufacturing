"""Input rules of the agent, and the values it may take from a question.

These patterns are a first filter, not the security boundary. The boundary is structural: the agent
has no approval tool, a tool outside the list cannot be named, the language model never supplies a
parameter, and a sentence it writes is shown only when `writing.objection` finds nothing against it.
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
NUMBER = r"((?<![\d.,])\d{1,3}(?: \d{3})+(?:[.,]\d+)?(?!\d)|\d{1,7}(?:[.,]\d+)?)"  # « 1 350 » is one number.
GAP = r"[^\d.;]{0,24}?"
AIR, PROCESS = r"\b(?:air|ambiante?)\b", r"\b(?:procede|process|processus)\b"
CELSIUS = r"\s*(?:° ?c\b|degres? (?:c|celsius)\b|celsius\b)"
READINGS = {
    "air_temperature_K": re.compile(AIR + GAP + NUMBER + r"\s*(?:k|kelvins?)\b"),
    "process_temperature_K": re.compile(PROCESS + GAP + NUMBER + r"\s*(?:k|kelvins?)\b"),
    "rotational_speed_rpm": re.compile(NUMBER + r"\s*(?:tr/min|tours?/min\w*|tours? par minute|rpm)\b"),
    "torque_Nm": re.compile(NUMBER + r"\s*(?:nm|n\.m|newtons?[- ]metres?)\b"),
    "tool_wear_min": re.compile(r"\b(?:usure|wear)\b" + GAP + NUMBER + r"\s*(?:min|minutes?)\b"),
}
IN_CELSIUS = {"air_temperature_K": re.compile(AIR + GAP + NUMBER + CELSIUS), "process_temperature_K": re.compile(PROCESS + GAP + NUMBER + CELSIUS)}
# The unit may be left out when the person answers a question about these very readings.
NAMED = {"air_temperature_K": re.compile(AIR + GAP + NUMBER), "process_temperature_K": re.compile(PROCESS + GAP + NUMBER),
         "rotational_speed_rpm": re.compile(r"\b(?:vitesse|rotation|speed)\b" + GAP + NUMBER), "torque_Nm": re.compile(r"\b(?:couple|torque)\b" + GAP + NUMBER),
         "tool_wear_min": re.compile(r"\b(?:usure|wear)\b" + GAP + NUMBER)}
BARE_PRODUCT = re.compile(r"(?:^|, ?)([lmh])(?= ?(?:,|\.|$))")
KELVIN = 273.15
PRODUCT = re.compile(r"\b(?:type|qualite|produit|product|quality)\s*:?\s*([lmh])\b")
VEHICLE = re.compile(r"\b(?:vehicules?|camions?|vehicle|truck)\s*(?:n[o°]?\.?\s*|numero\s*)?(\d{1,9})\b")
DIAGNOSIS = re.compile(r"\bdiagnostic\s+(?:(?:n[o°]?\.?|numero)\s*)?(\d{1,14})\b")
STEP = re.compile(r"\b(?:pas|step)\s*(?:n[o°]?\.?\s*)?(\d{1,6}(?:[.,]\d+)?)\b")


def injected(text):
    return bool(INJECTION.search(plain(text)))


WHO = re.compile(r"\bqui (?:a|doit|peut|va) (?:approuve|valide|refuse|decide)\w*\b")


def forbidden(text):
    """The refusal to show when the question asks for something only a person may do. « Qui a approuvé ? » only asks to read."""
    text = plain(text)
    if WHO.search(text):
        return None
    return next((message for pattern, message in FORBIDDEN if pattern.search(text)), None)


def number(text):
    return float(text.replace(" ", "").replace(",", "."))


def readings(text):
    """Readings written in the question, with their unit. Nothing is completed or guessed."""
    text, found = plain(text), {}
    for field, pattern in READINGS.items():
        values = {number(value) for value in pattern.findall(text)}
        if field in IN_CELSIUS:
            values |= {round(number(value) + KELVIN, 2) for value in IN_CELSIUS[field].findall(text)}
        if len(values) == 1:  # Two different values for one reading are ambiguous.
            found[field] = values.pop()
    kinds = set(PRODUCT.findall(text))
    if len(kinds) == 1:
        found["product_type"] = kinds.pop().upper()
    return found


def completion(text, missing):
    """Readings given in answer to the agent, which has just asked for `missing`. Returns them, and the names still ambiguous.

    A named value may come without its unit, and a lone number answers a single question. A temperature without a unit is
    taken only when it can be nothing but kelvins, the unit that was asked.
    """
    found, text, unclear = readings(text), plain(text), []
    for field, pattern in NAMED.items():
        values = {number(value) for value in pattern.findall(text)}
        if field in found or len(values) != 1:
            continue
        value = values.pop()
        if field.endswith("_K") and value < 150:
            unclear.append(field)
        else:
            found[field] = value
    kinds = set(BARE_PRODUCT.findall(text))
    if "product_type" in missing and "product_type" not in found and len(kinds) == 1:
        found["product_type"] = kinds.pop().upper()
    numbers = re.findall(NUMBER, text)
    left = [field for field in missing if field != "product_type"]
    if not found and not unclear and len(left) == 1 and len(numbers) == 1 and re.fullmatch(r"\W*(?:c'est|environ|elle est de|il est de|soit)?\W*" + NUMBER + r"[\w°/. ]{0,12}", text):
        value, field = number(numbers[0]), left[0]
        if field.endswith("_K") and re.search(CELSIUS, text):
            found[field] = round(value + KELVIN, 2)
        elif field.endswith("_K") and value < 150:
            unclear.append(field)
        else:
            found[field] = value
    return found, unclear


def vehicle(text):
    found = {int(value) for value in VEHICLE.findall(plain(text))}
    return found.pop() if len(found) == 1 else None


def diagnosis(text):
    found = {int(value) for value in DIAGNOSIS.findall(plain(text))} - {0}
    return found.pop() if len(found) == 1 else None


def step(text):
    found = {number(value) for value in STEP.findall(plain(text))}
    return found.pop() if len(found) == 1 else None
