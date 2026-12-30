"""Read-only key/model preflight. Never calls chat/completions or prints credentials."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from src.rag.groq import GroqClient, GroqError


def check(model):
    if os.getenv('GROQ_FREE_ACCOUNT_VERIFIED') != '1':
        raise ValueError('Confirmation du forfait gratuit manquante.')
    if os.getenv('GROQ_PROJECT_VERIFIED') != '1':
        raise ValueError('Vérification du projet manquante.')
    client = GroqClient(os.getenv('GROQ_API_KEY', '').strip())
    if model not in client.models():
        raise ValueError('Modèle absent de l’inventaire accessible à cette clé.')
    return {'observed_utc':datetime.now(timezone.utc).isoformat(), 'model':model,
            'inventory_access':'VERIFIED_BY_API', 'generation_executed':False,
            'free_plan':'CONFIRMED_BY_OWNER_NOT_API',
            'project_permissions_and_limits':'CONSOLE_CHECK_ATTESTED_BY_OWNER',
            'generation_permission':'NOT_YET_TESTED',
            'observed_numeric_headers':client.observed_limits,
            'note':'Model listing is not proof of generation permissions or remaining project quota.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model',choices=['openai/gpt-oss-20b'],default='openai/gpt-oss-20b')
    args = parser.parse_args()
    try:
        report = check(args.model)
    except (GroqError,ValueError):
        # Never interpolate provider bodies, exception details or key values.
        raise SystemExit('Précontrôle impossible : vérifiez la clé, le modèle, les permissions et la connexion. Aucune génération effectuée.') from None
    folder = Path('data/processed/agent_finalisation')
    folder.mkdir(parents=True,exist_ok=True)
    output = folder / ('groq_access_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ') + '.json')
    with output.open('x',encoding='utf-8') as stream:
        json.dump(report,stream,ensure_ascii=False,indent=2)
    print('Inventaire Groq accessible, modèle présent. Génération non testée. Preuve locale sans clé : '+str(output))


if __name__ == '__main__':
    main()
