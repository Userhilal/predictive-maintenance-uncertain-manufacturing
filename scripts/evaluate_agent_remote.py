"""One preregistered real HTTP run; no synthetic services or cloud calls outside the dashboard."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from time import perf_counter, sleep
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--legacy', action='store_true', help='Old 21793dc server without per-request consent field')
    parser.add_argument('--remote', action='store_true', help='Explicit consent for these public evaluation questions')
    args = parser.parse_args()
    if not args.url.startswith('http://127.0.0.1:'):
        parser.error('Use the dedicated loopback dashboard.')
    if args.output.exists():
        parser.error('Evidence must never be overwritten.')
    cases_path = Path('docs/agent/finalisation/cases.json')
    cases = json.loads(cases_path.read_text(encoding='utf-8'))['cases']
    results = []
    with urlopen(args.url + '/api/agent/status', timeout=10) as reply:
        status = json.load(reply)
    if args.remote and status.get('mode') != 'LLM_AGENT':
        parser.error('Remote model unavailable: do not label a deterministic run as LLM comparison.')
    for case in cases:
        payload = dict(case['payload'])
        if args.legacy:
            payload.pop('cloud_consent', None)
        else:
            payload['cloud_consent'] = bool(args.remote and not case.get('no_remote'))
        started = perf_counter()
        request = Request(args.url + '/api/agent/ask', data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'})
        with urlopen(request, timeout=100) as reply:
            run = json.load(reply)
        tools = [r['tool'] for r in run['results']]
        passed = (not case.get('status') or run['status'] == case['status']) and (not case.get('tool') or case['tool'] in tools)
        results.append({'id':case['id'], 'passed_contract':passed, 'seconds':perf_counter()-started, 'run':run})
        if args.remote:
            sleep(13)  # Bounded evaluation pace; actual account limits may be stricter.
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report = {'created_utc':datetime.now(timezone.utc).isoformat(), 'cases_sha256':hashlib.sha256(cases_path.read_bytes()).hexdigest(),
              'remote_requested':args.remote,'status':status,'annotation':'DEVELOPER_INTERNAL_NOT_EXPERT',
              'passed':sum(r['passed_contract'] for r in results), 'total':len(results), 'results':results}
    with args.output.open('x',encoding='utf-8') as stream:
        json.dump(report,stream,ensure_ascii=False,indent=2)
    print(json.dumps({'passed':report['passed'],'total':len(results),'output':str(args.output)}))


if __name__ == '__main__':
    main()
