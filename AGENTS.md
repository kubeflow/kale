# AGENTS.md

Instructions for AI coding agents working in this repository, and for the people driving them. `CLAUDE.md` is a symlink to this file. The same rules apply to human contributors; [CONTRIBUTING.md](CONTRIBUTING.md) is the long form.

## What Kale Is

Kale turns a Jupyter notebook whose cells carry tags (`step:train`, `prev:load`, `pipeline-parameters`) into a Kubeflow Pipelines v2 pipeline. There is no server, operator or CRD. One wheel, `kubeflow-kale`, ships two packages: `kale` (the conversion) and `jupyterlab_kubeflow_kale` (the JupyterLab panel built from `labextension/`, which calls `kale` through a hidden kernel).

## Agent Behavior

- Make the smallest change that solves the task. Touch only files the task needs.
- Work on a branch, never on `main`. Sign off every commit (`git commit -s`).
- Run the checks in [Commands](#commands) before proposing a change. Never skip or disable pre-commit hooks or tests.
- Do not change `.github/workflows/`, `release.yml`, `Makefile` release targets or version numbers unless the task asks for it.
- A new dependency goes in `pyproject.toml` (or `labextension/package.json`) together with the updated lockfile. Say why it is needed.
- Do not open, comment on, approve or merge a pull request without the person you work for telling you to.
- If a rule here conflicts with the task, stop and ask.

Before writing code, read the neighbouring code and its tests, and match their imports, logging and error handling.

## Repository Map

```
kale/                          # Backend: notebook to pipeline
├── cli.py                       # The `kale` command
├── processors/nbprocessor.py    # Notebook to Pipeline: tags, dependency detection
├── pipeline.py, step.py         # Data model (a networkx graph of steps)
├── compiler.py                  # Pipeline to KFP DSL, written to .kale/<name>.kale.py
├── templates/*.jinja2           # The generated DSL and step functions
├── common/kfputils.py           # Compile to YAML, upload, run
├── common/jputils.py            # run_code: executes user code inside a step pod
├── marshal/                     # Passing variables between steps
├── rpc/                         # Functions the JupyterLab panel calls
├── config/                      # Pipeline and step configuration, validators
└── tests/
    ├── unit_tests/                # No cluster, no network
    ├── e2e/                       # Golden DSL comparison (also no cluster)
    └── assets/kfp_dsl/            # The four golden files
jupyterlab_kubeflow_kale/      # Jupyter server extension
labextension/                  # JupyterLab panel (TypeScript, React)
├── src/lib/RPCUtils.tsx         # Caller side of kale/rpc
├── src/widgets/                 # LeftPanel and the deploy flow
└── ui-tests/                    # Playwright (Galata)
docs/source/                   # Sphinx site
docs/proposals/                # Design proposals, NNNN-name/README.md
examples/                      # Example notebooks (one is a golden-test input)
scripts/                       # Local KFP cluster and wheel server
```

## Commands

`Makefile` is the source of truth (`make help` lists every target). Use `uv run` for Python tools so they run in `.venv`.

```bash
# Setup
make dev                                         # Full setup, needs Node 22
SKIP_JUPYTER_BUILDER=1 uv sync --all-extras      # Backend only, no Node

# Backend
make test-backend-unit                           # Unit tests
make test-backend                                # Unit tests + golden DSL comparison
uv run pytest kale/tests/unit_tests/test_parser.py -k "pattern"   # One file or test
make lint-backend                                # ruff check + ruff format --check
make format-backend                              # ruff --fix + ruff format

# Labextension
make test-labextension                           # Jest
make lint-labextension                           # stylelint, prettier, eslint
make format-labextension

# Everything CI checks locally
make verify                                      # lint + test + check-versions

# Real run on a local k3d cluster (needs Docker)
make kfp-dev NB=examples/iris/sklearn/iris.ipynb
```

Python is 3.12 in CI. Ruff uses line length 100; the rule set is in `pyproject.toml`.

## Kale Invariants

These are the rules a general-purpose agent cannot infer from the code in front of it. Most review findings in this repo come from one of them.

**Generated code is a public contract.** Any change to `compiler.py`, `templates/` or the data they render changes the DSL users get. `make test-backend` compares the output byte for byte with the four files in `kale/tests/assets/kfp_dsl/`. When the output changes on purpose, update those files, read the diff line by line, and explain it in the PR. Never edit a golden file just to make the test pass.

**Templates emit code that runs in a pod.** Values from the notebook (parameter values, annotations, labels, step names, image names) are rendered into Python source. Anything that reaches a template must be escaped for the place it lands. A string with a quote, a colon or a newline is the test case to write.

**A step pod installs Kale from an index.** Every generated component runs `pip install kubeflow-kale==<version>`. The version on `main` is not on PyPI, so a real run from a checkout needs the local wheel server (`make kfp-serve`, or `kfp-run` and `kfp-dev`, which set it up). Every runtime dependency in `pyproject.toml` is also installed in every step pod, so adding one has a cost for all users.

**Security context defaults are tested against a restricted namespace.** The cluster test in `.github/workflows/e2e-test.yml` runs in a namespace labelled Pod Security Standards `restricted`. Do not loosen the defaults in `kale/templates/_step_config.jinja2` or `kale/pipeline.py`.

**`kale/rpc` is the panel's API.** A change to an RPC function's name, arguments or return shape needs the matching change in `labextension/src/lib/RPCUtils.tsx` and its callers, in the same PR.

**Two version strings must agree.** `kale/__init__.py` (PEP 440) and `labextension/package.json` (semver). `make check-versions` compares them and `make release VERSION=X.Y.Z` sets both. Do not edit them by hand.

**The Yarn pin must match jlpm.** `packageManager` in `labextension/package.json` has to equal the Yarn that `jlpm` ships (`make check-yarn-version`), or immutable installs fail in CI.

**Some modules predate KFP v2.** `common/katibutils.py`, `rpc/katib.py`, `kfserving/` and `common/workflowutils.py`. Do not build new features on them without asking a maintainer first.

## Testing

- Every bug fix and feature needs a unit test in `kale/tests/unit_tests/` (or a Jest spec for the panel). A bug fix starts with a test that fails without the fix.
- Unit tests do not call a cluster or the network.
- Do not delete or weaken a failing test. If a test is wrong, say so in the PR.
- The only test that runs a pipeline on a cluster is the CI workflow `e2e-test.yml`. Say in the PR what you ran and what you did not.

## Commits and Pull Requests

- PR title: `type(scope): subject`. Types: `build`, `chore`, `docs`, `fix`, `feat`, `revert`. Optional scopes: `frontend`, `backend`, `ci`, `docs`, `deps`, `examples`, `release`, `test`. CI checks the title. PRs are squash-merged, so the title becomes the commit and the changelog entry.
- Commits carry a DCO sign-off from the human author.
- The PR description says what changed, why, how it was tested, and what is not covered.
- Disclose AI assistance in the PR description. See [CONTRIBUTING.md](CONTRIBUTING.md#working-with-ai-agents).
- A design change (new tag, new config surface, change to generated code structure) starts as a proposal in `docs/proposals/NNNN-name/`, numbered by its issue. The template is `docs/proposals/NNNN-template/`.
- Approvers are listed in `OWNERS`.

## Read When

| Task | Read |
|---|---|
| Setup, dependency changes, running against a KFP cluster | [CONTRIBUTING.md](CONTRIBUTING.md) |
| How the pieces fit together | [docs/source/architecture/index.md](docs/source/architecture/index.md) |
| Cutting or preparing a release | [RELEASE.md](RELEASE.md) |
| Proposing a design change | [docs/proposals/NNNN-template/](docs/proposals/NNNN-template/) |
| Reviewing a pull request | `.claude/skills/review-pr/SKILL.md` |
| Triaging Dependabot pull requests | `.claude/skills/dependabot-sweep/SKILL.md` |
