r"""Save your Groq key on this Windows account, after checking it against Groq.

    .\agent_env\.venv\Scripts\python.exe -m scripts.configure_groq
    ... --status    what is saved, without the key
    ... --remove    delete the saved key

The key is typed in a hidden field. It is checked by listing the models of the account: no text is generated.
"""
import argparse
from datetime import datetime, timezone
from getpass import getpass

from src import groq_settings
from src.rag.groq import GroqClient, GroqError

TEXT = ("openai/gpt-oss-20b", "openai/gpt-oss-120b")  # In order of preference. Both answer with a strict JSON schema.
VISION = ("qwen/qwen3.8-27b",)


def choose(available):
    return tuple(next((name for name in wanted if name in available), None) for wanted in (TEXT, VISION))


def clean(typed):
    """Some consoles add an invisible character when a key is pasted."""
    key = "".join(char for char in typed if char.isprintable()).strip()
    if not key.startswith("gsk_") or not key.isascii() or len(key) < 40 or any(char.isspace() for char in key):
        raise ValueError("Ce texte ne ressemble pas à une clé Groq. Recopiez-la, puis collez-la avec un clic droit.")
    return key


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--status", action="store_true")
    action.add_argument("--remove", action="store_true")
    args = parser.parse_args(argv)
    if args.status:
        saved = groq_settings.describe()
        print("Aucune clé Groq enregistrée." if saved is None else
              f"Clé enregistrée. Texte : {saved['text_model'] or 'aucun'}. Images : {saved['vision_model'] or 'aucun'}. "
              f"Plan gratuit confirmé le {saved['free_plan_confirmed_utc'][:10]}.")
        return
    if args.remove:
        groq_settings.FILE.unlink(missing_ok=True)
        print("Clé supprimée de cet ordinateur. Pour la désactiver partout, supprimez-la aussi sur console.groq.com/keys.")
        return
    print("1. Ouvrez https://console.groq.com/settings/billing : le plan doit être Free, sans moyen de paiement.")
    print("2. Ouvrez https://console.groq.com/keys et créez une clé réservée à ce projet.")
    if input("Votre compte est-il sur le plan Free ? Tapez OUI : ").strip().upper() != "OUI":
        raise ValueError("Rien n'a été envoyé ni enregistré. Le projet n'utilise que le plan gratuit.")
    key = clean(getpass("Collez la clé (rien ne s'affiche), puis Entrée : "))
    available = GroqClient(key).models()
    text, vision = choose(available)
    print(f"Clé acceptée. {len(available)} modèles sur ce compte : {', '.join(sorted(available))}")
    if text is None and vision is None:
        raise ValueError("Aucun des modèles prévus n'est disponible sur ce compte. Rien n'a été enregistré.")
    groq_settings.save(key, text, vision, datetime.now(timezone.utc).isoformat(timespec="seconds"))
    print(f"Texte : {text or 'non disponible'}. Images : {vision or 'non disponible'}.")
    print("Clé chiffrée et enregistrée pour votre compte Windows. Relancez la plateforme.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, GroqError, OSError, EOFError, KeyboardInterrupt) as exc:
        raise SystemExit(str(exc) or "Configuration annulée.") from None
