"""Optional Groq planning and ordering over a closed vocabulary of maintenance metadata."""
import json
import os
from threading import Lock

from src.rag.groq import GroqClient, GroqError

from . import planner
from .tools import CATALOG

MODEL = "openai/gpt-oss-20b"
CONTEXTS = ("MANUFACTURING", "SCANIA", "UNCLEAR")
OFFERED = planner.REMOTE_TOOLS
OUTPUT_TOKENS = 512


def _ordered_names(allowed):
    return {"type": "array", "items": {"type": "string", "enum": list(allowed)}}


class LanguageModel:
    provider = "Groq"
    model = MODEL

    def __init__(self, client, state="MODEL_AVAILABLE"):
        self.client, self.state = client, state
        self._lock = Lock()

    def status(self):
        return {"provider": self.provider, "model": self.model, "local": False,
                "available": self.client is not None, "state": self.state,
                "quota": self.client.quota.copy() if self.client else {}}

    def _reply(self, system, content, properties):
        if self.client is None:
            raise GroqError("Modèle ou compte indisponible.")
        schema = {"type": "object", "additionalProperties": False, "required": list(properties), "properties": properties}
        messages = [{"role": "system", "content": system}, {"role": "user", "content": json.dumps(content, ensure_ascii=False)}]
        if not self._lock.acquire(blocking=False):
            raise GroqError("Une requête distante est déjà en cours.")
        try:
            text = self.client.complete(self.model, messages, OUTPUT_TOKENS, schema=schema)
        finally:
            self._lock.release()
        reply = json.loads(text)
        if not isinstance(reply, dict) or set(reply) != set(properties):
            raise ValueError("Structure distante inattendue.")
        return reply

    def plan(self, labels):
        """The provider sees only labels from the public taxonomy, never the source question."""
        if not labels or any(label not in planner.PUBLIC_INTENTS for label in labels):
            raise ValueError("Catégorie de routage non autorisée.")
        purposes = "\n".join(f"- {name} [{'/'.join(CATALOG[name][0])}] : {CATALOG[name][3]}" for name in OFFERED)
        system = (
            "Déduis l'activité et les outils de lecture utiles à partir des catégories fournies. "
            "MANUFACTURING concerne l'équipement industriel. SCANIA concerne la flotte. "
            "Si l'activité demeure ambiguë, renvoie UNCLEAR et aucun outil. Choisis au plus quatre outils.\n" + purposes
        )
        reply = self._reply(system, {"categories": labels}, {
            "context": {"type": "string", "enum": list(CONTEXTS)}, "tools": _ordered_names(OFFERED)})
        context, names = reply["context"], reply["tools"]
        if (context not in CONTEXTS or not isinstance(names, list) or len(names) > 4
                or any(name not in OFFERED for name in names) or len(set(names)) != len(names)
                or (context == "UNCLEAR" and names)):
            raise ValueError("Plan distant inattendu.")
        return context, names

    def organize(self, labels, names):
        """Return a permutation of registered tools. Their results are kept and assembled locally."""
        if any(label not in planner.PUBLIC_INTENTS for label in labels) or any(name not in CATALOG for name in names):
            raise ValueError("Catégories de synthèse non autorisées.")
        system = ("Ordonne les sorties d'un agent de maintenance pour traiter en premier l'intention exprimée. "
                  "Renvoie chaque identifiant une seule fois. La réponse complète sera assemblée en local.\n" +
                  "\n".join(f"- {name} : {CATALOG[name][3]}" for name in names))
        order = self._reply(system, {"categories": labels, "outils": names}, {"order": _ordered_names(names)})["order"]
        if not isinstance(order, list) or len(order) != len(names) or any(name not in names for name in order) or len(set(order)) != len(order):
            raise ValueError("Ordre distant inattendu.")
        return order


def from_environment():
    if os.getenv("GROQ_ALLOW_AGENT") != "1":
        return None
    if os.getenv("GROQ_AGENT_FREE_PLAN") != "1":
        return LanguageModel(None, "FREE_PLAN_NOT_CONFIRMED")
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        return LanguageModel(None, "CREDENTIALS_MISSING")
    try:
        client = GroqClient(key, float(os.getenv("GROQ_TIMEOUT_SECONDS", "20")))
        if MODEL in client.models():
            return LanguageModel(client)
    except (GroqError, ValueError):
        return LanguageModel(None, "PROVIDER_UNAVAILABLE")
    return LanguageModel(None, "MODEL_NOT_AVAILABLE_TO_ACCOUNT")
