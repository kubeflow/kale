# KEP-0782: Give Each Step Only the Imports and Packages It Needs

|                     |                                                    |
| ------------------- | -------------------------------------------------- |
| **Authors**         | [Bhavd33p](https://github.com/Bhavd33p)            |
| **Created**         | 2026-12-15                                         |
| **Relevant Issues** | https://github.com/kubeflow/kale/issues/782        |

## Table of Contents

- [Summary](#summary)
- [Motivation](#motivation)
  - [Goals](#goals)
  - [Non-Goals](#non-goals)
- [User Stories](#user-stories)
- [Proposal](#proposal)
  - [Architecture](#architecture)
  - [API](#api)
- [Design Details](#design-details)
  - [How `auto` decides](#how-auto-decides)
  - [What `none` does](#what-none-does)
  - [Prototype results](#prototype-results)
  - [Open Questions](#open-questions)
  - [Risks and Mitigations](#risks-and-mitigations)
  - [Test Plan](#test-plan)
- [Implementation Plan](#implementation-plan)
- [Migration](#migration)
- [Implementation History](#implementation-history)
- [Drawbacks](#drawbacks)
- [Alternatives Considered](#alternatives-considered)
- [Consequences](#consequences)

## Summary

Kale copies every `imports` and `functions` cell into every step, and installs
every package those cells import in every step. This KEP adds a setting,
`step_imports`, with three values: `all` (today's behavior and the default),
`auto` (Kale works out what each step needs), and `none` (the step gets no
shared cells). It can be set for the notebook and overridden per step with a
cell tag. `auto` is deliberately conservative, and `none` covers the cases
static analysis cannot decide.

## Motivation

Take the notebook from the issue: one heavy step, then one that prints a result.

| Cell tag | Code |
|----------|------|
| `imports` | `import torch` |
| `step:heavy` | `acc = float(...)` |
| `step:light`, `prev:heavy` | `print(acc)` |

Both components compile to
`packages_to_install=['kfp>=2.0.0', 'kubeflow-kale==...', 'torch']`, and
`light` also runs `import torch`. On `python:3.12`, Linux x86_64, the packages
to download for `light` are:

| Packages for `light` | Distributions | Download |
|----------------------|---------------|----------|
| With `torch` (today) | 148 | about 3,070 MB |
| Without `torch` | 123 | about 70 MB |

Moving the import into the step that needs it is not a workaround. Kale reads
packages only from the `imports` and `functions` cells
(`Compiler._get_package_list_from_imports`), so a package imported only inside
a step is never installed.

### Goals

1. Let a user stop a step from receiving the shared imports and their packages.
2. Offer an automatic mode that never removes something it cannot show to be unused.
3. Install packages that a step imports itself, when `auto` or `none` is in use.
4. Keep the compiled DSL of existing notebooks unchanged.

### Non-Goals

- Pinning versions or resolving dependencies.
- Building or choosing images. A step whose base image already has the packages
  gains little from this KEP.
- Changing how data is marshalled between steps.

---

## User Stories

### Story 1: A light step after a heavy one

As a data scientist, I want my reporting step to start without installing
`torch`, so that it starts quickly and needs little disk. I tag the cell
`step:light`, `prev:heavy`, `step-imports:none`.

### Story 2: A notebook with many libraries

As a notebook author, I want Kale to leave out what each step does not need
without tagging every cell. I set `step_imports` to `auto` for the notebook.

### Story 3: A library used in one step

As a notebook author, I want to write `import xgboost` in the one step that
uses it, and have Kale install it there only.

---

## Proposal

### Architecture

```text
NotebookProcessor                              Compiler
-----------------                              --------
parse cells and tags
detect ins / outs (unchanged, uses all shared cells)
resolve step_imports per step
        |
        v
select shared statements for each step  --->   packages for that step
(new module kale/common/stepimports.py)        = selected statements
        |                                      + the step's own imports (auto, none)
        v                                      + packages needed to load its inputs
step.source = selected + step code             + kubeflow-kale, kfp
```

Selection runs after dependency detection, so `ins` and `outs` do not change.

### API

| Where | Setting | Values | Default |
|-------|---------|--------|---------|
| Notebook metadata (`PipelineConfig`) | `step_imports` | `all`, `auto` | `all` |
| Step cell tag | `step-imports:<value>` | `all`, `auto`, `none` | the notebook value |

`none` is not offered for a whole notebook, because shared cells would then
have no effect. Any other value is a compile error. In the Kale panel this is
one select in the pipeline settings and one in the step's Configure dialog.

---

## Design Details

### How `auto` decides

The unit is a top-level statement in the shared cells.

| # | Rule | Reason |
|---|------|--------|
| 1 | Keep an import if the step uses a name it binds. | Direct use. |
| 2 | Keep a shared function or class if the step uses it, then apply rule 1 to its body, repeatedly. | Helpers have their own imports. |
| 3 | Keep every other shared statement, and what it uses. | `np.random.seed(0)` or `try: import x` may have side effects. |
| 4 | Keep star imports, and imports whose name is used nowhere in the notebook. | They may exist for a side effect, or as an optional engine such as `pyarrow`. |
| 5 | For each input, add the packages of the step that produced it. | See below. |
| 6 | Skip rule 5 if every assignment to the variable in the producer is a literal, an f-string, or a call to a builtin such as `float` or `len`. | Such values load without third-party packages. |
| 7 | If the shared cells or the step cannot be parsed, or the step uses `eval`, `exec`, `globals` or `importlib`, use `all` for that step and log it. | Names cannot be trusted. |

**Rule 5 is the important one.** It answers the
[question on the issue](https://github.com/kubeflow/kale/issues/782) about
whether name resolution is enough. It is not. A step can need a library that
its code never names:

```python
# step:train has `df` (a pandas DataFrame) as an input
print(df.shape)
```

Nothing here mentions `pandas`, but `_kale_marshal.load` does need it. With
`pandas` not installed, loading fails with:

```text
During data passing, Kale could not load the following file:
  - name: 'df_artifact'
The error was:
No module named 'pandas'
```

A float saved by the same producer loads correctly. Kale does not know an
object's type at compile time, so rule 5 assumes the worst. Packages added by
rule 5 are installed, but their import statements are not added to the source.

### What `none` does

The step gets no shared cells, and only `kubeflow-kale`, `kfp` and the packages
it imports itself. Two checks run at compile time:

- If the step uses a name that only a shared cell defines, compilation fails and
  lists the names, instead of a `NameError` in the pod.
- If an input does not pass rule 6, Kale warns that loading it may need a
  package and names the producer. The user can add the import to the step.

### Prototype results

A prototype of rules 1 to 6 ran on the notebooks in this repository. They
compile to 77 steps.

| Strategy | Third-party packages installed, summed over steps | Change |
|----------|------|--------|
| `all` (today) | 206 | |
| Names only (rules 1 to 4), not safe | 136 | -34% |
| `auto` (rules 1 to 6) | 174 | -16% |

The gap between the last two rows is made of packages that names alone would
drop and that may be needed to load an input. For example, names alone drop
`xgboost` from `evaluate_model` in `examples/iris/xgboost/iris.ipynb`, although
that step loads a `DMatrix` and a `Booster`.

These numbers count packages, not megabytes, so the benefit varies. In that same
notebook `load_transform_data` no longer needs `xgboost`, and its download goes
from about 396 MB to 132 MB. In the dog breed example `auto` changes almost
nothing. This is why the KEP proposes `none` as well as `auto`, and proposes
`none` first.

### Open Questions

1. Should the first release contain only `none`? It solves the case in the
   issue, is explicit, and is much smaller than `auto`.
2. Is a 16% reduction from a safe `auto` worth its complexity?
3. Should rule 4 keep unused imports? It protects side-effect imports, but also
   keeps plain leftovers, such as `scikit-learn` in the Titanic example.
4. Should packages imported inside a step also be installed under `all`? It
   looks like a bug fix, but it changes the DSL of existing notebooks.
5. Are `step_imports` and `step-imports:` the right names, given the existing
   `imports` tag?

### Risks and Mitigations

| Risk | Mitigation |
|------|------------|
| `auto` drops a package that is needed | Rules 3 to 7 keep anything uncertain; `all` stays the default; `step-imports:all` restores one step |
| A library loads another by name at run time | Rule 4 keeps it if the user imported it; otherwise it is missing today too |
| Users cannot tell why a package is installed | Log one line per step with the packages and the rule that kept each |
| Steps of one pipeline resolve to different versions | Same exposure as today, since each step already resolves on its own; documented |

### Test Plan

- **Unit tests**: one test per rule, both checks for `none`, tag and metadata
  validation, and composed notebooks (KEP-0812), where a variable that crosses a
  notebook boundary always follows rule 5.
- **Golden files**: all existing golden DSL files stay unchanged; new ones cover
  `auto` and `none`.
- **Marshalling**: load a DataFrame and a float in an environment without
  `pandas`, to keep rules 5 and 6 honest.
- **E2E**: run the notebook from the Motivation section on KFP with `light`
  tagged `step-imports:none`.

---

## Implementation Plan

Each phase is a separate PR.

| Phase | Feature | Description |
|-------|---------|-------------|
| 1 | `step-imports:none` | Tag parsing, per-step package list, the two compile-time checks, docs |
| 2 | Panel | Select in the Configure dialog |
| 3 | `auto` | Selection module, notebook setting, per-step log line; only if question 2 is answered yes |

---

## Migration

None. The default is `all`, and existing notebooks compile to the same DSL.

---

## Implementation History

- 2026-12-15: Initial KEP creation

---

## Drawbacks

- One more setting to explain.
- `auto` can surprise users: adding a line to one step can change the packages of
  a later one.

---

## Alternatives Considered

### Alternative 1: Names only

Keep the imports whose names the step uses, and nothing else.

**Rejected because**:
- It breaks steps that only load an object, as shown above.

### Alternative 2: Install missing packages when loading fails

Compile with the smallest set, and `pip install` at run time when a load raises
`ModuleNotFoundError`.

**Rejected because**:
- It hides what a step needs from the compiled pipeline.
- It can fail late, after the step has started, in clusters with restricted network access.

### Alternative 3: List packages by hand for each step

A tag such as `packages:pandas,numpy`.

**Rejected because**:
- It repeats what the import statements already say, and the two can drift apart.

### Alternative 4: Use a custom base image per step

Already possible with the `image:` tag.

**Rejected because**:
- It requires building and hosting images, and the shared imports still run in every step.

---

## Consequences

### Positive

- Light steps start faster and use less disk and network.
- A library can be imported in the one step that uses it.

### Negative

- The compiler has to track packages per step instead of once per notebook.

### Neutral

- Steps in one pipeline can have different package lists.
