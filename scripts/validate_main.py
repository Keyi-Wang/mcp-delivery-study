"""Validate this run against source identity, task requirements and control assertions."""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'outputs/connected'
OUT.mkdir(parents=True, exist_ok=True)
SOURCES = ROOT / 'sources/connected'
PROVENANCE = ROOT / 'provenance/connected'
PAPER = ROOT / 'outputs/tables'

def read(path):
    return json.loads(path.read_text())

def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')

def main():
    PAPER.mkdir(parents=True, exist_ok=True)
    records = []
    for label in ['hermes', 'unifi']:
        tree = read(PROVENANCE / f'{label}-upstream-tree.json')
        expected = {x['path']:x['sha'] for x in tree['files']}
        for path in sorted((SOURCES / label).rglob('*')):
            if not path.is_file() or any(x in path.parts for x in ['__pycache__','.pytest_cache']):
                continue
            relative = str(path.relative_to(SOURCES / label))
            data = path.read_bytes()
            blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
            assert blob == expected[relative], str(path)
            records.append({'path':str(path.relative_to(ROOT)), 'repo':tree['repo'], 'ref':tree['ref'],
                            'upstream':relative, 'git_blob':blob, 'git_blob_verified':True,
                            'sha256':hashlib.sha256(data).hexdigest()})
    live = read(OUT / 'continuous-results.json')
    assert len(live['cells']) == 8 and all(r['native_render_equal'] for r in live['cells'])
    protocol_hash = hashlib.sha256((ROOT / 'fixtures/tasks.json').read_bytes()).hexdigest()
    assert live['protocol_sha256'] == protocol_hash
    replay = read(OUT / 'replay-agreement.json')
    assert replay['matches'] == replay['total'] == 8
    confirmation = read(OUT / 'confirmation-results.json')
    assert confirmation['protocol_sha256'] == protocol_hash
    assert confirmation['required_message_retained'] and not confirmation['structured_channel_present']
    tests = {}
    for name, expected in [('unifi',50),('hermes',7)]:
        cases = list(ET.parse(OUT / f'{name}-native-tests.xml').iter('testcase'))
        failed = sum(c.find('failure') is not None or c.find('error') is not None for c in cases)
        assert len(cases) == expected and failed == 0
        tests[name] = {'passed':len(cases)-failed,'total':len(cases)}
    data = read(OUT / 'task-contract-results.json')
    assert data['contracts_sha256'] == protocol_hash
    assert len(data['count_sensitivity_controls']) == 8 and all(x['count_retained'] for x in data['count_sensitivity_controls'])
    assert len(data['count_oracle_checks']) == 14 and all(x['check_passed'] for x in data['count_oracle_checks'])
    assert 'authored_append_json' in {x['strategy'] for x in data['authored_diagnostics']}
    assert 'native_full_text' not in {x['strategy'] for x in data['authored_diagnostics']}
    table, summary = [], {}
    for strategy,label in [('text_priority','Text priority'),('structured_priority','Structure (control)'),
                           ('combination','Combine (control)'),('native_full_text','Native full text')]:
        rows = [r for r in data['rows'] if r['strategy'] == strategy]
        count = [r for r in data['summary_sufficient_controls'] if r['strategy'] == strategy]
        assert len(rows) == 4 and len(count) == 2
        facts = sum(r['required_facts_retained'] for r in rows)
        assert facts == (0 if strategy == 'text_priority' else 4)
        assert all(not r['forbidden_secrets_retained'] for r in rows)
        summary[strategy] = {'required_facts':facts,'full_objects':sum(r['full_object_retained'] for r in rows),
                             'count_only':sum(r['count_retained'] for r in count),
                             'total_utf8_bytes':sum(r['utf8_bytes'] for r in rows)}
        s = summary[strategy]
        table.append(label + f" & {s['required_facts']}/4 & {s['full_objects']}/4 & {s['count_only']}/2 & {s['total_utf8_bytes']}" + r' \\')
    (PAPER / 'review-policy-rows.tex').write_text('\n'.join(table) + '\n')
    save(OUT / 'validation.json', {'native_tests': tests, 'continuous_calls': 8,
        'replay_matches': 8, 'policies': summary, 'independent_producer_contrast': True,
        'count_sensitivity_policy_checks': 8, 'count_oracle_selfchecks': 14})
    print(json.dumps({'native_tests': tests, 'policies': summary}))


if __name__ == '__main__':
    main()
