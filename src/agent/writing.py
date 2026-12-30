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
EXISTS = re.compile(r"\b(?:il y a|existe\w*|presente\w*|subi\w*|souffre\w*|affecte\w*|touche\w*)\b")
SAID = re.compile(r"\b(?:predit|detect|signal|incertain|annonc|revel|identifi|present|suggere|indiqu)\w*")
WORD = re.compile(r"[a-z]{3,}")
# Words that only link the facts together. Any other word must come from a cited fact: a list of forbidden words always misses one.
# « donc », « car » and « ainsi » are left out on purpose: they add a reason that no tool gave.
LINKS = frozenset("""
absence actuel actuelle actuelles actuels alors apres aucun aucune aussi autre autres aux avec avez cas ceci cela celle celles celui cependant ces cet cette ceux
chaque comme compte conclure conclusion contre dans defaillance defaillances depuis des diagnostic difference disponible disponibles donnees dont effectivement
egalement element elements elle elles enfin ensuite entre est ete etre fait faits ici ils image information informations les leur leurs lors lorsque lui machine mais
meme memes mesure mesures modele modeles non nos notamment notre nous ont panne pannes par parmi pas photo pour pourquoi que quel quelle quelles quels qui quant
reponse resultat resultats resume reste restent sans savoir selon sera ses son sont sous sur tandis toutefois type une valeur valeurs vers voici vos votre vous
prediction predictions predit predite predites predits score scores seuil seuils""".split())
LINK_VERB = re.compile(r"(?:affich|appui|calcul|concern|constat|couvr|couvert|detect|determin|donn|enregistr|exist|fourni|indiqu|mention|montr|not|observ|obt|permet|peu|port|"
                       r"present|releve|repos|revel|signifi|sugger|trouv)(?:e|ent|er|ee|ees|es|ant|t|s|u|ue|us|ues|ient|iennent|vent)?")
RISK = re.compile(r"(?:scores?|seuils?|niveaux?) de risque")
BLAME = re.compile(r"\bdue?s? (?:a|au|aux)\b")
OPENING = re.compile(r"^(?:Cependant|Toutefois|En revanche|En résumé|Enfin|Ensuite|Mais|Également),?\s+")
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
            # « Il existe une défaillance aléatoire sans modèle » : the model says nothing of this failure, so nothing says that it exists.
            if name in other and EXISTS.search(clause) and not re.search(r"\b(?:n'|ne|pas|aucune?)(?:\b|(?<='))", clause):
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
        same = above and ABOVE.search(known) or below and BELOW.search(known)
        if (above and below) or any((score >= limit) != bool(above) for score, limit in shown) or not shown and not same:
            return "comparaison au seuil non vérifiée"
    words = NOT_A_CHANCE.sub("", said)
    if "seuil" in said:  # These relations have just been compared with the scores.
        words = BELOW.sub("", ABOVE.sub("", words))
    if "risque" in RISK.sub("", said) and "risque" not in RISK.sub("", known):
        return "score présenté comme un risque établi"
    stems = {stem(word) for word in WORD.findall(known)}
    if BLAME.search(said) and not BLAME.search(known) or any(word not in LINKS and not LINK_VERB.fullmatch(word) and stem(word) not in stems for word in WORD.findall(words)):
        return "affirmation absente des faits"
    return None


def left_out(sentences, facts):
    """The facts that the text does not carry: never cited, or cited without all their figures."""
    kept = []
    for i, fact in enumerate(facts):
        told = [row["text"] for row in sentences if i in row["facts"]]
        if not told or figures(fact) - figures(" ".join(told)):
            kept.append(fact)
    return kept


def standalone(text):
    """The sentence without a first word that answers a removed sentence."""
    text = OPENING.sub("", text)
    return text[:1].upper() + text[1:]
