"""One-command credential-free reproduction. Default: connected experiment; --all: all contrasts.

python3 scripts/reproduce.py --install --all
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'outputs/connected'
OUT.mkdir(parents=True, exist_ok=True)
SOURCES = ROOT / 'sources/connected'

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--all', action='store_true', help='Also run all contrast cases and generate numeric tables')
    args = parser.parse_args()
    logs = ROOT / 'outputs/logs'
    logs.mkdir(parents=True, exist_ok=True)
    commands = []
    started = time.monotonic()
    subprocess.run([sys.executable, str(ROOT/'scripts/verify_inputs.py')], check=True)
    def run(label, command, cwd=ROOT, env=None):
        print(label, flush=True)
        with (logs / f'{label}.log').open('w') as f:
            result = subprocess.run([str(x) for x in command], cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT)
        commands.append({'step':label,'exit_code':result.returncode})
        if result.returncode:
            raise RuntimeError(f'{label} failed; inspect {logs / (label + ".log")}')
    def py(env):
        return ROOT / env / 'bin/python'
    environments = [
        ('.venv-mcp-review-producer','3.13.17',ROOT/'requirements/producer.txt'),
        ('.venv-mcp-review-consumer','3.13.17',ROOT/'requirements/consumer.txt'),
        ('.venv-mcp-review-git','3.13.17',ROOT/'requirements/git.txt'),
        ('.venv-mcp-visibility','3.10',ROOT/'requirements/handlers.txt')]
    if args.all:
        environments += [
            ('.venv-mcp-wire','3.10',ROOT/'requirements/webui.txt'),
            ('.venv-mcp-langchain','3.10',ROOT/'requirements/langchain.txt')]
    if args.install:
        uv = ROOT / '.venv-mcp-bootstrap/bin/uv'
        if not uv.exists():
            run('bootstrap-venv',[sys.executable,'-m','venv',ROOT/'.venv-mcp-bootstrap'])
            run('bootstrap-uv',[py('.venv-mcp-bootstrap'),'-m','pip','install','uv==0.13.5'])
        for env, version, requirements in environments:
            if not py(env).exists():
                run('create-'+env,[uv,'venv','--python',version,ROOT/env])
            run('install-'+env,[uv,'pip','sync','--python',py(env),requirements])
        if args.all:
            if not shutil.which('npm') or not shutil.which('node'):
                raise RuntimeError('--all requires Node/npm; validated on Node 16.20.2. No system packages are modified.')
            ts = ROOT / '.mcp-ts-runtime'
            ts.mkdir(exist_ok=True)
            for name in ['package.json', 'package-lock.json']:
                shutil.copyfile(ROOT/'requirements/typescript'/name, ts/name)
            run('install-typescript',['npm','ci','--prefix',ts,'--ignore-scripts','--no-audit','--no-fund'])
    for env,_,_ in environments:
        if not py(env).exists():
            raise RuntimeError(f'{env} missing; rerun with --install')
    producer_root = SOURCES / 'unifi'
    producer_env = dict(os.environ,PYTHONPATH=str(producer_root/'src'))
    run('unifi-native-tests',[py('.venv-mcp-review-producer'),'-m','pytest','tests/test_adaptive_responses.py',
         'tests/network/test_wlans.py','-q','--override-ini','addopts=',f'--junitxml={OUT / "unifi-native-tests.xml"}'],producer_root,producer_env)
    hermes_env = dict(os.environ,PYTHONPATH=str(SOURCES / 'hermes'))
    original = ROOT/'sources/policies/september/tests/tools/test_mcp_structured_content.py'
    run('hermes-native-tests',[py('.venv-mcp-review-consumer'),'-m','pytest',str(original)+'::TestStructuredContentPreservation',
         str(original)+'::TestContentStructuredArbitration','-q','--override-ini','addopts=',f'--junitxml={OUT / "hermes-native-tests.xml"}'],env=hermes_env)
    run('count-control-live-calls',[py('.venv-mcp-review-consumer'),ROOT/'scripts/mcp_review_continuous.py','--count-controls'])
    for env,script in [('.venv-mcp-review-consumer','mcp_review_continuous.py'),
                       ('.venv-mcp-review-consumer','mcp_review_analysis.py'),
                       ('.venv-mcp-visibility','mcp_review_replay_agreement.py'),
                       ('.venv-mcp-review-consumer','mcp_review_confirmation.py')]:
        run(script,[py(env),ROOT/'scripts'/script])
    if args.all:
        jobs = [('.venv-mcp-visibility','mcp_upstream_oracle_audit.py',[]),
                ('.venv-mcp-visibility','mcp_agno_http_capture.py',['--mcp-stdio']),
                ('.venv-mcp-visibility','mcp_repair_chain_probe.py',[]),
                ('.venv-mcp-wire','mcp_webui_media_probe.py',[]),
                ('.venv-mcp-wire','mcp_superset_wire_probe.py',[]),
                ('.venv-mcp-visibility','mcp_patch_attribution.py',[]),
                ('.venv-mcp-visibility','mcp_guidance_matrix.py',[]),
                ('.venv-mcp-langchain','mcp_langchain_contrast.py',[]),
                ('node','mcp_adcp_reconstruction.cjs',[]),
                ('.venv-mcp-wire','mcp_native_producer_probe.py',[]),
                ('.venv-mcp-visibility','mcp_obligation_probe.py',[])]
        for env,script,argv in jobs:
            run(script,[('node' if env=='node' else py(env)),ROOT/'scripts'/script,*argv],
                env=dict(os.environ,MCP_TYPESCRIPT_PATH=str(ROOT/'.mcp-ts-runtime/node_modules/typescript')))
    run('validate-main', [sys.executable, ROOT/'scripts/validate_main.py'])
    if args.all:
        run('build-tables', [sys.executable, ROOT/'scripts/build_tables.py'])
    run('verify-inputs-unchanged', [sys.executable, ROOT/'scripts/verify_inputs.py'])
    report = {'mode': 'all' if args.all else 'main', 'success': True,
              'steps': commands, 'elapsed_seconds': round(time.monotonic()-started, 3)}
    report_path = ROOT/'outputs/run.json'
    report_path.write_text(json.dumps(report, indent=2)+'\n')
    print(f"PASS: {len(commands)} steps; report: {report_path}")

if __name__ == '__main__':
    main()
