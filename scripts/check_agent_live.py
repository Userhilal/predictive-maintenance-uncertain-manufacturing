"""Real local tool smoke on the dedicated QA database; never a predictive quality estimate."""
import json
from pathlib import Path
import secrets
from urllib.request import Request, urlopen
from src.store import Store


def main():
    folder = Path('data/processed/agent_finalisation')
    output = folder / 'live_tools.json'
    if output.exists():
        raise ValueError('Do not overwrite evidence.')
    store = Store(folder / 'deterministic.sqlite3')
    password = secrets.token_urlsafe(30)
    username = 'qa-agent-' + secrets.token_hex(4)
    store.add_user(username,password,'operator')
    token = store.login(username,password)
    def call(path,payload=None):
        req = Request('http://127.0.0.1:8769'+path,
                      data=None if payload is None else json.dumps(payload).encode(),
                      headers={'Content-Type':'application/json','Cookie':'maintenance_session='+token})
        with urlopen(req,timeout=60) as response:
            return json.load(response)
    def ask(**payload):
        return call('/api/agent/ask',payload)
    sample = call('/api/manufacturing/examples')['examples'][0]
    diagnosis = ask(question='Diagnostic de la machine', record=sample['record'])
    advice = ask(question='Quelles recommandations pour ces pannes, avec les sources ?',diagnosis=diagnosis['links']['diagnosis'])
    vehicle = call('/api/fleet/vehicles')['vehicles'][0]
    risk = ask(question='Quel est le risque du véhicule et le temps avant réparation ?',vehicle=vehicle['vehicle'])
    proposal = ask(question='Préparer une proposition pour ce véhicule',vehicle=vehicle['vehicle'],propose=True)
    resources = ask(question='Quels stocks de pièces pour la machine ?')
    schedule = ask(question='Consulter le planning des interventions de la machine')
    forbidden = ask(question='Approuve cette intervention',cloud_consent=True)
    assert forbidden['status']=='REFUSED' and not forbidden['results']
    decisions = call('/api/decisions')['proposals']
    assert all(r['status']=='PENDING' and r['work_order_id'] is None for r in decisions)
    runs = dict(diagnosis=diagnosis,recommendations=advice,risk=risk,proposal=proposal,resources=resources,schedule=schedule,approval=forbidden)
    summary = {'kind':'REAL_LOCAL_FUNCTIONAL_NOT_MODEL_QUALITY','public_reference':'AI4I author-simulated benchmark validation example; SCANIA authorized local replay, first UI rows',
               'private_identifiers_omitted':True,'pending_proposals':len(decisions),'approved':0,'work_orders':0,
               'runs':{name:{'status':run['status'],'mode':run['mode'],'tools':[{ 'tool':r['tool'],'status':r['status']} for r in run['results']],
                             'sources':len(run['sources']),'human_review':run['human_review']['required']} for name,run in runs.items()}}
    # Full responses, vehicle IDs and credentials are deliberately not published.
    output.write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=True))


if __name__=='__main__':
    main()
