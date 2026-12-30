"""Bilingual vocabulary for the English SCANIA documents."""
import re
import unicodedata

from .index import tokenize

VOCABULARY = {
    r"censur\w*|sans reparation": "repair no repair in_study_repair study period",
    r"repar\w*|replac\w*": "repair repaired replacement in_study_repair",
    r"dernier\w*|derniere\w*": "last final",
    r"relev\w*|mesur\w*|lecture\w*": "readout readouts observations",
    r"alea\w*|hasard": "random randomly",
    r"fenetre\w*|horizon\w*|delai\w*": "time window class time units 48 24 12 6",
    r"defaill\w*|panne\w*": "failure event",
    r"anonym\w*": "anonymized proprietary attributes",
    r"compteur\w*": "counter counters numerical",
    r"histogramme\w*|classe\w*": "histogram histograms class",
    r"variable\w*|attribut\w*": "variables attributes",
    r"partition\w*|entrain\w*|apprentissage": "training train",
    r"validation": "validation",
    r"vehicule\w*|camion\w*": "vehicle truck",
    r"fichier\w*|donnee\w*|structur\w*": "file data structure",
    r"survie|kaplan|risque": "survival time to event risk",
    r"limit\w*|irreguli\w*|sporadi\w*": "limitation uneven frequencies sporadic sampled",
}
FRENCH = re.compile(r"\b(?:quel\w*|qui|quand|le|la|du|aux|comment|pourquoi|combien|sont|est|les|des|une|dans|avec|releves|reparations)\b")
OFF_SCOPE = re.compile(
    r"\b(?:payroll|salary|salaire|bank|bancaire|iban|dirham\w*|purchase price|replacement price|"
    r"prix|cout reel|repair instructions|procedure de reparation|actual component identity|identite reelle)\b"
)


def normalize(question):
    text = unicodedata.normalize("NFKD", question.casefold())
    return " ".join(tokenize("".join(char for char in text if not unicodedata.combining(char))))


def retrieval_query(question):
    normalized = normalize(question)
    french = bool(FRENCH.search(normalized))
    if not french:
        return question, False
    expansions = [english for term, english in VOCABULARY.items()
                  if re.search(r"\b(?:" + term + r")\b", normalized)]
    return " ".join([*expansions, normalized]), True
