"""Validate contrast results and generate numeric tables from this run."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / 'outputs/clients'
PAPER = ROOT / 'outputs/tables'


def read(path):
    return json.loads((ROOT / path).read_text())


def write_csv(name, rows):
    with (ART / name).open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    PAPER.mkdir(exist_ok=True)
    # Verify the adapter and historical module hashes before interpreting runs.
    for x in read('provenance/agno/source-manifest.json'):
        assert hashlib.sha256((ROOT / x['path']).read_bytes()).hexdigest() == x['sha256']
    for x in read('provenance/history/source-manifest.json'):
        assert hashlib.sha256((ROOT / x['local']).read_bytes()).hexdigest() == x['sha256']

    tests = read('outputs/clients/upstream-test-execution.json')
    capture = read('outputs/clients/agno-stdio-http-capture.json')
    hermes = read('outputs/history/hermes-repair-chain.json')
    webui = read('outputs/webui/webui-media-probe.json')
    superset = read('outputs/history/superset-wire-probe.json')
    attribution = read('outputs/clients/patch-attribution.json')
    guidance = read('outputs/clients/guidance-matrix.json')
    langchain = read('outputs/contrasts/langchain-contrast.json')
    adcp = read('outputs/contrasts/adcp-reconstruction.json')
    obligations = read('outputs/policies/obligation-results.json')
    producer = read('outputs/policies/native-producer-results.json')
    for item in read('provenance/policies/source-manifest.json'):
        data = (ROOT / item['path']).read_bytes()
        assert hashlib.sha256(data).hexdigest() == item['sha256']
        assert hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest() == item['git_blob']
    assert len(producer['unit_tests']) == 21 and len(producer['rows']) == 8
    assert all(r['producer_client_retains_full_payload'] for r in producer['rows'])
    assert len(obligations['producer_consumer_cells']) == 24
    rows = []
    for source, title in [('combined', 'Combined-policy tests'), ('september', 'Later arbitration tests')]:
        cells = [next(r for r in obligations['groups'] if r['implementation'] == v and r['test_source'] == source)
                 for v in ['combined', 'september', 'branch-removal']]
        rows.append(title + ' & ' + ' & '.join(f"{r['passed']}/{r['total']}" for r in cells) + r' \\')
    for force_full, title in [(False, 'Producer: compact text'), (True, 'Producer: forced full text')]:
        counts = [sum(r['required_information_present'] for r in obligations['producer_consumer_cells']
                      if r['implementation'] == v and r['force_full_text'] == force_full)
                  for v in ['combined', 'september', 'branch-removal']]
        rows.append(title + ' & ' + ' & '.join(f'{x}/4' for x in counts) + r' \\')
    (PAPER / 'obligation-rows.tex').write_text('\n'.join(rows) + '\n')
    for item in read('provenance/contrasts/source-manifest.json'):
        assert hashlib.sha256((ROOT / item['path']).read_bytes()).hexdigest() == item['sha256']
    assert len(tests['rows']) == 61 and not any(g['runtime_errors'] for g in tests['groups'])
    assert capture['runs'] == 16 and capture['http_requests'] == 32 and not capture['errors']
    assert capture['mcp_transport'] == 'actual_stdio'
    assert all(len(x['mcp_received_results']) == 1 for x in capture['rows'])
    assert webui['checks_passed'] and len(webui['cells']) == 16
    assert len(superset['rows']) == 6
    assert attribution['runs'] == 16 and attribution['http_requests'] == 32
    assert all(r['patch_only_matches_after_entire_request'] and r['reverted_matches_before_entire_request']
               for r in attribution['comparisons'])
    assert len(guidance['rows']) == 60 and len(guidance['oracle_selfchecks']) == 10
    diagnostic = {(r['implementation'], r['fixture']): r for r in guidance['rows']}
    versions = ['before', 'after', 'hermes-before', 'hermes-structured-first', 'hermes-combined']
    assert all(not diagnostic[v, 'structured_error']['required_information_present'] for v in versions)
    assert all(diagnostic[v, 'application_private_meta']['required_information_present'] and
               diagnostic[v, 'application_private_meta']['application_private_values_excluded'] for v in versions)
    assert all(diagnostic[v, 'application_private_meta']['application_metadata']['meta']['application_only'] == 'PRIVATE_APP_88'
               for v in ['before', 'after'])
    for fixture, combined_bytes in [('equivalent_dual', 151), ('reordered_equivalent', 160)]:
        combined = diagnostic['hermes-combined', fixture]
        priority = diagnostic['hermes-structured-first', fixture]
        assert combined['utf8_bytes'] == combined_bytes and priority['utf8_bytes'] == 65
        assert combined['ready_answer_occurrences'] == 2 and priority['ready_answer_occurrences'] == 1

    groups = {(g['test_source'], g['implementation']): g for g in tests['groups']}
    rows = [r'Agno tests & Metadata & Fallback & --- \\']
    for source, title in [('agno-before-tests', 'Metadata tests'),
                          ('agno-after-tests', 'Fallback tests')]:
        cells = [groups[source, v] for v in ['before', 'after']]
        rows.append(title + ' & ' + ' & '.join(
            f"{g['passed']}/{g['total']}" for g in cells) + r' & --- \\')
    rows.append(r'\midrule Hermes tests & Apr. both & Sep. text & No suppress. \\')
    for source, title, expected in [
        ('combined', 'April tests', [(5, 5), (3, 5), (5, 5)]),
        ('september', 'September tests', [(5, 7), (7, 7), (5, 7)])]:
        cells = [next(g for g in obligations['groups'] if g['test_source'] == source
                      and g['implementation'] == v)
                 for v in ['combined', 'september', 'branch-removal']]
        assert [(g['passed'], g['total']) for g in cells] == expected
        rows.append(title + ' & ' + ' & '.join(
            f"{g['passed']}/{g['total']}" for g in cells) + r' \\')
    rows.append(r'\midrule LangChain tests & Earlier & Repaired & --- \\')
    for source, title in [('before', 'earlier converter'), ('after', 'later converter')]:
        cells = [next(g for g in langchain['test_groups'] if g['test_version'] == source and
                      g['implementation'] == version) for version in ['before', 'after']]
        rows.append(title.capitalize() + ' & ' + ' & '.join(
            f"{g['passed']}/{g['total']}" for g in cells) + r' & --- \\')
    (PAPER / 'test-rows.tex').write_text('\n'.join(rows) + '\n')
    write_csv('test-version-matrix.csv', tests['groups'])

    names = {'structured_only': 'Structured only', 'summary_plus_data': 'Summary + structured',
             'file_plus_metadata': 'File text + metadata', 'equivalent_dual': 'Equivalent dual'}
    pairs = {(p['adapter'], p['fixture']): p for p in capture['pairs']}
    rows = []
    for fixture, name in names.items():
        cells = []
        for v in ['before', 'after']:
            cells.extend(['same' if pairs[v, fixture]['full_followup_request_collision'] else 'diff.',
                          'yes' if pairs[v, fixture]['both_required_answers_present'] else 'no'])
        rows.append(name + ' & ' + ' & '.join(cells) + r' \\')
    (PAPER / 'request-rows.tex').write_text('\n'.join(rows) + '\n')
    write_csv('request-collision-matrix.csv', capture['pairs'])

    rows = []
    names = dict(text_only='Text only', structured_only='Structured only', summary_plus_data='Summary + structured',
                 file_plus_metadata='File text + metadata', equivalent_dual='Equivalent dual', text_error='Text error')
    for fixture, name in names.items():
        cells = []
        for v in ['hermes-before', 'hermes-structured-first', 'hermes-combined']:
            r = next(r for r in hermes['rows'] if r['version'] == v and r['case'] == fixture)
            cells.append('yes' if r['all_required_atoms_preserved'] else 'no')
        rows.append(name + ' & ' + ' & '.join(cells) + r' \\')
    (PAPER / 'hermes-rows.tex').write_text('\n'.join(rows) + '\n')

    labels = {'whitespace_plus_data': 'Whitespace + data', 'empty_object': 'Explicit empty object',
              'typed_nested_values': 'Typed nested data', 'split_complementary_text': 'Split file text + metadata',
              'conflicting_channels': 'Both conflicting values', 'structured_error': 'Structured error cause'}
    rows = []
    for fixture, name in labels.items():
        cells = []
        for version in ['after', 'hermes-structured-first', 'hermes-combined']:
            row = next(r for r in guidance['rows'] if r['fixture'] == fixture and r['implementation'] == version)
            cells.append('yes' if row['required_information_present'] else 'no')
        rows.append(name + ' & ' + ' & '.join(cells) + r' \\')
    (PAPER / 'guidance-rows.tex').write_text('\n'.join(rows) + '\n')

    print('Generated numeric tables from this run in outputs/tables/')


if __name__ == '__main__':
    main()
