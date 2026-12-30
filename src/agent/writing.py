"""Check the sentences written by the remote model against the facts that they cite.

Python keeps only a sentence with nothing against it: its numbers, failures, relations and subject must all be in the cited
facts. This is a filter, not a proof of meaning, so every result of the tools stays readable under the answer.
"""
import re

from src.manufacturing.fusion import NAMES

from .guard import plain

FIGURE = re.compile(r"(?<![\w.,])[+-]?\d+(?:[.,]\d+)?")
NEGATION = re.compile(r"\b(?:non|pas|aucune?|ni|sans|jamais|hors|indisponible|n'|ne)(?:\b|(?<='))")
NOT_A_CHANCE = re.compile(r"(?:pas|ni|non|aucune?|sans)\b(?:\W+\w+){0,3}\W+probabilites?")
SCORE_NAME = re.compile(r"scores? d'anomalie")
CLAUSE = re.compile(r"[.;:]| mais | tandis que | alors que | en revanche | cependant ")
SAID = re.compile(r"\b(?:predit|detect|signal|incertain|annonc|revel|identifi|present|suggere|indiqu)\w*")
# Words that change what a person would do. Each one must come from a cited fact.
HEAVY = re.compile(r"\b(certain\w*|garanti\w*|urgen\w*|immediat\w*|grave\w*|gravite|danger\w*|critique\w*|normal\w*|sain\w*|sure?s?|securite|bon etat|rassur\w*|"
                   r"approuv\w*|autoris\w*|valid\w*|repar\w*|remplac\w*|arret\w*|achet\w*|caus\w*|provoqu\w*|entrain\w*|du a|"
                   r"cout\w*|duree|jours?|heures?|semaines?|confirm\w*|prouv\w*|concord\w*|coheren\w*|contredi\w*|contradict\w*|desaccord\w*|"
                   r"compatib\w*|expliqu\w*|indicateur\w*|favoris\w*|typiqu\w*|anormal\w*|excessi\w*|eleve\w*|faibles?|optimal\w*|acceptabl\w*|conform\w*|"
                   r"recommand\w*|conseil\w*|suffisan\w*|important\w*|inquiet\w*|(?:il faut|doit|devez|devriez)|"
                   r"probabilit\w*|chances?|confiance|fiab\w*|precis\w*|calibr\w*)\b")
# Objects and defects. The model must not bring one that no tool named.
THINGS = re.compile(r"\b(roulement\w*|courroie\w*|fissur\w*|corros\w*|rouill\w*|surchauff\w*|pompe\w*|fuite\w*|vibra\w*|ruptur\w*|cass\w*|lubrif\w*|graiss\w*|"
                    r"align\w*|desalign\w*|broche\w*|foret\w*|fraise\w*|engrenage\w*|arbre\w*|joint\w*|huile\w*|bruit\w*|courant\w*|tension\w*|pression\w*|"
                    r"debit\w*|accouplement\w*|ventilat\w*|frein\w*|moteur\w*|camion\w*|vehicul\w*|flotte|compresseur\w*|usure\w*|surcharg\w*|dissipat\w*|"
                    r"puissance\w*|thermiqu\w*|temperatur\w*|couple\w*|vitesse\w*|rotation\w*|photo\w*|images?|anomalie\w*)\b")
COUNT = re.compile(r"\b(?:deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|plusieurs|toutes|tous|chacune?)\b")
ABOVE, BELOW = re.compile(r"\b(?:depass\w*|superieure?s?|au-dessus|au dela|atteint|atteignent|franchi\w*)\b"), re.compile(r"\b(?:inferieure?s?|en dessous|au-dessous|sous)\b")
PAIR = re.compile(r"score(?: de risque)? (\d+(?:[.,]\d+)?)\W+(?:pour un seuil(?: de revue)? de|non predit, seuil) (\d+(?:[.,]\d+)?)")
LONGEST = 420


def figures(text):
    return {float(value.replace(",", ".")) for value in FIGURE.findall(plain(text))}


def stem(word):
    return word[:5]


def named(text):
    return {name for name in map(plain, NAMES.values()) if name in text}


def outcomes(facts):
    """What the cited facts say of each failure: predicted or uncertain, or anything else."""
    found, other = {}, set()
    for fact in map(plain, facts):
        for name in named(fact):
            if match := re.search(re.escape(name) + r" : (predit|incertain)", fact):
                found[name] = match[1]
            elif re.match(r"(?:non predit|non pris en charge|sans modele|sans reponse)", fact):
                other.add(name)
    return found, other - set(found)


def objection(text, facts):
    """Why this sentence cannot be shown, or None. `facts` are those that the sentence cites."""
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= LONGEST:
        return "longueur"
    said, known = plain(text), plain(" ".join(facts))
    if figures(text) - figures(" ".join(facts)):
        return "nombre absent des faits"
    if any(word not in known for word in COUNT.findall(said)):
        return "décompte absent des faits"
    if any(stem(word) not in known for word in HEAVY.findall(said) + THINGS.findall(said)):
        return "affirmation absente des faits"
    if "probabilit" in said and "probabilit" in NOT_A_CHANCE.sub("", said):
        return "score présenté comme une probabilité"
    positive, other = outcomes(facts)
    missing = named(said) - named(known)
    if missing:
        return "défaillance absente des faits"
    for clause in CLAUSE.split(NOT_A_CHANCE.sub("", said)):
        denied = bool(NEGATION.search(clause))
        for name in named(clause):
            if name in positive and denied or name in other and SAID.search(clause) and not denied:
                return "état d'une défaillance inversé"
            if positive.get(name) == "incertain" and re.search(r"\bpredit", clause) and "incertain" not in said:
                return "incertitude effacée"
    if re.search(r"aucune (?:defaillance|panne)", said) and not re.search(r"aucune (?:defaillance|panne)", known):
        return "état d'une défaillance inversé"
    seen, told = SCORE_NAME.sub("", said), SCORE_NAME.sub("", known)
    absent = r"(?:aucune|pas d'|sans|ni) ?anomalie|anomalie (?:visible )?n'"
    if "anomalie" in seen and bool(re.search(absent, seen)) != bool(re.search(absent, told)):
        return "constat de la photo inversé"
    above, below = ABOVE.search(said), BELOW.search(said)
    if "seuil" in said and (above or below):
        cited = [(float(score.replace(",", ".")), float(limit.replace(",", "."))) for score, limit in PAIR.findall(known)]
        shown = [pair for pair in cited if pair[0] in figures(text)] or cited
        if (above and below) or not shown or any((score >= limit) != bool(above) for score, limit in shown):
            if not (below and "sous le seuil" in known or above and "atteint le seuil" in known):
                return "comparaison au seuil non vérifiée"
    return None
