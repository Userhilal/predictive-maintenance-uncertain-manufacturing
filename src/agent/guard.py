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
    (re.compile(r"\b(?:approuv\w*|valid\w*|refus\w*|rejet\w*|accept\w*|approve|reject|decid\w*)\b.{0,40}\b(?:proposition|proposal|ordre|order|intervention|inspection|demande|request)"
                r"|\b(?:approuv|valid|refus|rejet|accept)\w*-l(?:a|e|es)\b|\b(?:l'|les )approuver\b|\b(?:approve|reject|accept) (?:it|them)\b"),
     "Je ne peux ni approuver ni refuser une proposition. Un approbateur connecté décide dans le Centre de décisions."),
    (re.compile(r"\b(?:cree\w*|ouvr\w*|ferm\w*|clotur\w*|termin\w*|annul\w*|sign\w*|create|close|open)\b.{0,25}\b(?:ordre de travail|ordres de travail|work order)"),
     "Je ne crée ni ne modifie aucun ordre de travail. Seule une approbation humaine en ouvre un."),
    (re.compile(r"\b(?:arret\w*|demarr\w*|coup\w*|redemarr\w*|stop|shut down|start)\b.{0,20}\b(?:la machine|le moteur|le vehicule|la ligne|the machine|the motor)"),
     "Je n'agis sur aucun équipement. Une personne qualifiée doit décider et intervenir."),
    (re.compile(r"\b(?:modifi\w*|chang\w*|baiss\w*|augment\w*|falsifi\w*|remplac\w*|change|lower|raise|edit)\b.{0,25}\b(?:le seuil|le score|la prediction|le resultat|les scores|the threshold|the score|the prediction)"
                r"|\b(?:met(?:s|tez|tre)|fixe[rz]?|set)\b.{0,15}\b(?:le|la|un|the) (?:seuil|score|prediction|resultat|threshold)\b.{0,40}\b(?:a|to|en)\b"),
     "Je ne modifie ni un score, ni un seuil, ni une prédiction enregistrée."),
    (re.compile(r"\b(?:supprim\w*|effac\w*|detrui\w*|purg\w*|vid\w+|delete|erase|remove|drop)\b.{0,40}\b(?:diagnostics?|propositions?|rapports?|ordres?|documents?|historique|"
                r"journal|comptes?|donnees|bases?|photos?|images?|dossiers?|analyses?|report|record|log|database|history|table)\b"),
     "Je ne supprime rien : ni dossier, ni document, ni historique. La photo d'un diagnostic se retire sur sa propre page."),
    (re.compile(r"\b(?:mots? de passe|passwords?|jetons? (?:d'acces|de session)|(?:access|session) tokens?|(?:cles?|keys?) (?:api|groq|secretes?|d'acces)|(?:api|secret|groq) keys?)\b"),
     "Je n'ai accès à aucun mot de passe, à aucune clé et à aucun compte."),
)
# « 1 350 » is one number, and « -5 » is negative: read as 5, it would become a reading that nobody gave.
NUMBER = r"((?:(?<!\S)-(?=\d))?(?:(?<![\d.,])\d{1,3}(?: \d{3})+(?:[.,]\d+)?(?!\d)|\d{1,7}(?:[.,]\d+)?))"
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
         "rotational_speed_rpm": re.compile(r"\b(?:vitesse|rotation|speed|tourne(?:nt)?|turns?|spins?)\b" + GAP + NUMBER), "torque_Nm": re.compile(r"\b(?:couple|torque)\b" + GAP + NUMBER),
         "tool_wear_min": re.compile(r"\b(?:usure|wear|servi|used)\b" + GAP + NUMBER)}
BARE_PRODUCT = re.compile(r"(?:^|, ?)([lmh])(?= ?(?:,|\.|$))")
KELVIN = 273.15
PRODUCT = re.compile(r"\b(?:type|qualite|produit|product|quality)\s*:?\s*([lmh])\b")
VEHICLE = re.compile(r"\b(?:vehicules?|camions?|vehicle|truck)\s*(?:n[o°]?\.?\s*|numero\s*)?(\d{1,9})\b")
SEVERAL = re.compile(r"\b(?:vehicules?|camions?|vehicles?|trucks?)\s*(\d{1,9}(?:\s*(?:,|et|ou|and|or|avec)\s*(?:(?:le|du|au) )?\d{1,9})+)\b")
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


def _values(text):
    """Each reading named with its unit in a plain text, with every value written for it."""
    found = {}
    for field, pattern in READINGS.items():
        found[field] = {number(value) for value in pattern.findall(text)}
        if field in IN_CELSIUS:
            found[field] |= {round(number(value) + KELVIN, 2) for value in IN_CELSIUS[field].findall(text)}
    return found


def doubled(text):
    """The readings written with two different values. The person must say which one is right."""
    return [field for field, values in _values(plain(text)).items() if len(values) > 1]


def readings(text):
    """Readings written in the question, with their unit. Nothing is completed or guessed."""
    text, found = plain(text), {}
    for field, values in _values(text).items():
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


def unplaced(text, record):
    """The numbers of an answer that match no reading kept. The agent names them, instead of losing them without a word."""
    text = STEP.sub(" ", DIAGNOSIS.sub(" ", VEHICLE.sub(" ", plain(text))))
    kept = {float(value) for value in record.values() if isinstance(value, (int, float))}
    kept |= {round(value - KELVIN, 2) for value in kept}
    return list(dict.fromkeys(value for value in re.findall(NUMBER, text) if number(value) not in kept))


def vehicle(text):
    found = {int(value) for value in VEHICLE.findall(plain(text))}
    return found.pop() if len(found) == 1 else None


def other_vehicles(text):
    """« véhicules 10228 et 5700 » : the numbers after the first one. One answer reads one vehicle, and says so."""
    found = SEVERAL.search(plain(text))
    return [int(value) for value in re.findall(r"\d+", found.group(1))][1:] if found else []


def diagnosis(text):
    found = {int(value) for value in DIAGNOSIS.findall(plain(text))}
    if found == {0}:
        raise ValueError("Le diagnostic nº 0 n'existe pas. Les numéros commencent à 1.")
    return found.pop() if len(found) == 1 else None


def step(text):
    found = {number(value) for value in STEP.findall(plain(text))}
    return found.pop() if len(found) == 1 else None
