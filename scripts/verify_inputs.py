"""Verify fixed inputs without reading or modifying experiment outputs."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    records = json.loads((ROOT/'provenance/inputs.json').read_text())['files']
    failures = []
    for row in records:
        path = ROOT/row['path']
        if not path.is_file():
            failures.append(row['path'] + ': missing')
        elif hashlib.sha256(path.read_bytes()).hexdigest() != row['sha256']:
            failures.append(row['path'] + ': changed')
    if failures:
        raise SystemExit('\n'.join(failures))
    print(f'PASS: {len(records)} fixed input files verified')


if __name__ == '__main__':
    main()
