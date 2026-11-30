# MCP Result Delivery Study

Reproduction code for **When Passing Tests Disagree: An Empirical Study of
MCP Result Delivery**, by Keyi Wang (East China Normal University).

The experiments trace MCP client policies, compare server-side and client-side
repairs, and check which information reaches different recipients.

## Requirements

- Linux/POSIX, Python 3 with `venv` and `pip`, and Git.
- Node.js and npm for all contrast cases (validated with Node 16.20.2).
- Internet access for the first dependency installation.

The installer creates local Python environments using pinned dependencies
(Python 3.13.17 and 3.10) and installs TypeScript locally. No model API key,
GPU, real network controller, or paid service is required.

## Run

```bash
git clone https://github.com/Keyi-Wang/mcp-delivery-study.git
cd mcp-delivery-study
python3 scripts/reproduce.py --install --all
```

For only the UniFi–Hermes experiment, its controls, and the Git producer
contrast, omit `--all`. On subsequent runs, omit `--install`.

The runner verifies fixed inputs, executes the experiments, and checks the
newly generated results. It does not load saved results from a previous run.
A successful run ends with `PASS` and exits with code 0. On failure, the
error message points to the relevant log in `outputs/logs/`.

Some historical cross-version test assertions intentionally fail: these are
measured policy differences. The runner distinguishes them from unexpected
execution failures and validates the resulting comparison matrices.

## Outputs

All generated files stay in `outputs/`, which Git ignores:

- `run.json`: executed steps and completion status.
- `connected/`: received tool results, handler outputs, controls, and validation.
- `clients/`, `history/`, `webui/`, `contrasts/`, `policies/`: contrast results.
- `tables/`: numeric LaTeX table fragments; main-only runs generate the policy table.
- `logs/`: per-step execution logs.

Each run regenerates the outputs for its selected mode. Use an empty
`outputs/` directory when switching between main-only and full runs if you
want the directory to contain only that run's files.

## Repository layout

- `scripts/`: experiment runners, assertions, and table generation.
- `sources/`: pinned upstream source snapshots and original tests.
- `fixtures/`: fixed tool inputs, task requirements, and oracle test cases.
- `requirements/`: Python and TypeScript dependency locks.
- `provenance/`: source versions, input checksums, and third-party notices.

This repository contains no saved experiment results or generated tables.
The code reproduces executable comparisons; case-selection narratives and
qualitative maintenance guidance are described in the paper.

## Scope and attribution

The main experiment uses UniFi's controller stub and the native Hermes MCP
connection. Contrast cases inspect specific adapter, request, message, or
status boundaries. These experiments do not measure LLM task accuracy or
production failure rates. Third-party source licenses and attribution are
listed in [provenance/NOTICE.txt](provenance/NOTICE.txt).
