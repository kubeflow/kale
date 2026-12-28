# KEP-0855: Browse Kubeflow Pipelines and runs from JupyterLab

| | |
| --- | --- |
| **Author** | [Arnav Angarkar](https://github.com/ArnavBallinCode) |
| **Created** | 2026-12-29 |
| **Status** | Provisional |
| **Relevant issue** | [#855](https://github.com/kubeflow/kale/issues/855) |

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
  - [Client choice](#client-choice)
  - [Risks and mitigations](#risks-and-mitigations)
  - [Test plan](#test-plan)
  - [Graduation criteria](#graduation-criteria)
- [Implementation Plan](#implementation-plan)
- [Migration](#migration)
- [Implementation History](#implementation-history)
- [Drawbacks](#drawbacks)
- [Alternatives Considered](#alternatives-considered)
- [Consequences](#consequences)

## Summary

Add a read-only **History** section to the Kale panel. A notebook user can
browse recent runs and registered pipelines on the configured Kubeflow
Pipelines (KFP) server, see a run's status and open it in the KFP UI.
Fetch one page on demand. Opening a notebook adds no history requests.

## Motivation

After submitting a run, I can follow its link in the deployment panel.
If I reopen JupyterLab tomorrow, I may have neither the link nor the run ID.
The existing [`get_run` RPC](../../../kale/rpc/kfp.py) requires that ID.
The same problem arises when a colleague submits a run in our shared namespace.

### Goals

- Find a recent run after closing and reopening a notebook.
- Distinguish runs and pipelines with the same display name by ID and creation time.
- Keep compilation available when KFP is offline or the user lacks list permissions.

### Non-Goals

- Submitting, retrying or deleting runs, or changing the current deployment flow.
- Comparing experiments ([#852](https://github.com/kubeflow/kale/issues/852)),
  browsing artifacts or displaying parameter values. The existing KFP run page
  provides detailed inspection.
- Migrating the compiler or replacing Kale's authentication configuration.

## User Stories

1. I submitted a training run yesterday. I open **History → Runs**, see that
   it failed and follow its link to the task logs without submitting it again.
2. Before uploading a new version, I open **Pipelines** and copy the ID of
   the registration I recognize. Browsing leaves my notebook metadata unchanged.

## Proposal

**Runs** opens first. Each row shows the display name, a copyable ID, creation
time and a text status. A **View run** link opens the KFP UI. **Pipelines**
shows the same identifying fields without a run status. The lists are
independent. A run can come from an inline pipeline, and matching on display
name would associate unrelated resources.

Show the effective namespace above the list. **Next** fetches one more page.
**Back** reuses the previous request token. **Refresh** returns to the newest
page. Keep only the visible rows and a stack of tokens for the active list.
Changing lists starts at page one. Use keyboard-operable controls and announce
loading, empty and error states to screen readers.

### Architecture

```mermaid
sequenceDiagram
    participant User
    participant Panel as Kale panel
    participant Kernel as Kale RPC kernel
    participant KFP as KFP API
    User->>Panel: Open History or select Next
    Panel->>Kernel: List runs or pipelines with page token
    Kernel->>Kernel: Load saved client settings and resolve scope
    Kernel->>KFP: One scoped list request
    KFP-->>Kernel: Page of resource objects
    Kernel-->>Panel: Summary fields and next token
    Panel-->>User: Render page and available actions
```

Use the existing [kernel RPC transport](../../source/architecture/index.md).
Add typed calls in [RPCUtils.tsx](../../../labextension/src/lib/RPCUtils.tsx)
and [Commands.ts](../../../labextension/src/lib/Commands.ts) alongside the
handlers in [kale/rpc/kfp.py](../../../kale/rpc/kfp.py). The panel never
receives cookies, bearer tokens or a Kubernetes client configuration.

### API

| New RPC | KFP call | Additional row field |
| --- | --- | --- |
| `kfp.list_runs(page_token="")` | `client.list_runs` | `status` from `state` |
| `kfp.list_pipelines(page_token="")` | `client.list_pipelines` | None |

Both handlers accept the usual implicit Kale request object. Use a fixed
`page_size=20`, `sort_by="created_at desc"` and the effective namespace.
Forward the opaque page token unchanged. Example run response inside the
existing RPC success envelope:

```json
{
  "namespace": "team-a",
  "items": [
    {
      "id": "a2a10cb2-b3c0-4731-8430-74c31b6370a8",
      "name": "training",
      "created_at": "2026-12-15T09:30:00Z",
      "status": "RUNNING"
    }
  ],
  "next_page_token": null
}
```

Project `run_id` or `pipeline_id` to `id` and `display_name` to `name`.
Use ISO 8601 for timestamps and `null` for missing times. Show the ID when the
name is empty. Preserve unfamiliar state strings and display **Unknown** for
an absent state. Treat a missing collection as `[]` and a missing or empty
next token as `null`. Disable **Next** only when there is no next token.

## Design Details

### Client choice

[SDK #125](https://github.com/kubeflow/sdk/issues/125) has shipped.
For the first release, use Kale's existing [client factory](../../../kale/common/kfp_client_factory.py).
It already handles saved hosts, custom CAs, DEX cookies and refreshed
credentials. Kale also supports KFP 2.16, before the new client was introduced.
Keep the projection behind the two RPCs so [#851](https://github.com/kubeflow/kale/issues/851)
can adopt `PipelinesClient` once it supports equivalent connection settings,
ordering and pagination. No new dependency is needed in pipeline pods.

Resolve the user namespace in the kernel with `client.get_user_namespace()`.
Pass it explicitly to both list calls. If it is unset, allow an unscoped
request only when KFP reports single-user mode. Otherwise prompt the user to
configure a namespace. Never retry a denied request with a wider scope.

Reuse the [deployment link rules](../../../labextension/src/widgets/deploys-progress/DeployProgress.tsx)
with the effective namespace and encoded run ID. Honor `KALE_RUN_LINK` and
the configured UI host. Omit the link if there is no valid destination.
The existing upload link requires a version ID, which a pipeline list row
does not supply.

### Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| A late response replaces another namespace's rows | Invalidate rows, tokens and pending requests when settings change or the kernel restarts. Ignore responses for an older request or view. |
| A page token expires or the list changes | Offer a first-page refresh. Do not infer total counts or a stable snapshot across requests. |
| A server error looks like an empty result | Distinguish access denied, unavailable and invalid page errors. Present a retry action in History. Keep other controls usable. |
| Logs reveal request data | Redact page tokens from the [RPC argument log](../../../kale/rpc/run.py) and return sanitized errors without raw API responses. |
| Large runs make browsing slow | Project only summary fields in the kernel. Never fetch details per row or store results in the notebook. |

### Test plan

- **Python** — Mock the client factory in `kale/tests/unit_tests/`. Check both
  list calls, namespace and sort arguments, token forwarding, missing fields,
  single-user mode and refusal to broaden scope on errors.
- **Jest** — Exercise duplicate names, unknown statuses, custom links, Back,
  Next, Refresh, out-of-order responses and a namespace switch during a request.
- **JupyterLab** — With stubbed RPC responses, reopen a notebook and navigate
  two pages by keyboard. Confirm the selected ID opens the right run, no
  history request precedes opening the section, and compilation still works offline.
- **Integration** — With a configured KFP deployment, compare the first two
  pages with the API under the same identity. Repeat with an identity denied
  access and check that no rows from the previous session remain.

### Graduation criteria

A user can locate a previous run after a restart, distinguish it from a
namesake, and open it in the correct namespace. Each page uses one list call
and zero detail calls. Existing compile, upload and submit tests still pass.

## Implementation Plan

1. Add the two handlers, response types, matching panel calls and an on-demand
   first page for each list in one change. Cover the RPC contract and error paths.
2. Complete navigation, links, accessibility and JupyterLab tests before
   enabling the feature by default.

## Migration

Existing notebooks, pipeline definitions and saved server settings remain
unchanged. If the kernel lacks the new handlers, hide History and keep the
existing deployment controls available.

## Implementation History

- 2026-12-29 — Initial proposal for review.

## Drawbacks

A narrow panel has limited room for IDs and long names. The user still needs
the KFP UI for task-level troubleshooting.

## Alternatives Considered

- **Link directly to the KFP dashboard.** This costs less to maintain, but
  users still have to leave the notebook to check a run's state.
- **Show a tree of pipelines and runs.** This would require reliable
  server-side filtering by pipeline ID across supported versions and a
  separate home for inline runs. Two independent lists avoid scanning history.

## Consequences

Kale gains a small read-only API that can survive a future client migration.
It also takes responsibility for pagination, stale responses and link
compatibility. Feedback on the first release should guide whether parameter
or artifact inspection merits a separate proposal.
