# Engineering portfolio model

A machine-readable model of this repository's GitHub issue backlog. It records hierarchy, typed dependencies, classification, derived execution readiness and validation.
**Nothing in this directory writes to GitHub.**

```
fetch_snapshot.sh      read-only GitHub capture  -> snapshot/   (observed data)
model/                 judgments and decisions   (inputs; edit by hand)
  classification.json  agent inference: difficulty, impact, type, domain, risk, confidence
  relationships.json   curated typed edges (R..) + assessments of native edges
  evidence.json        repository observations (O..) and per-issue verification evidence
  decisions.json       human decisions; the ONLY place approvals live
  sync_actions.json    structural GitHub actions, each gated by a decision
  created_issues.json  issue numbers created by sync (written by sync_github.py)
build_portfolio.py     deterministic, offline      -> out/   (derived artifacts + sync_plan.json)
sync_github.py         applies approved, additive actions to GitHub; dry-run by default
sync_log/              JSONL log of every sync run
schema/portfolio.schema.json
```

Regenerate:

```bash
portfolio/fetch_snapshot.sh          # optional: refresh observed data
python3 portfolio/build_portfolio.py # exit 1 if any 'error' validation fails
```

The build is idempotent: the same inputs produce byte-identical `out/`.

Synchronize, which only adds and is idempotent:

```bash
python3 portfolio/sync_github.py            # live preflight + plan, no writes
python3 portfolio/sync_github.py --apply    # write, then verify; safe to re-run after partial failure
```

The sync refuses to run if `validation_report.json` has errors. It re-reads live GitHub state, skips work already done, and aborts before the first write on missing endpoints, a parent conflict or a dependency cycle.

**Do not run `issues.py create --apply`** (repository root, untracked). It rewrites every issue body from stale data (DEC-10).

## Layers of truth

| Layer | Where | Who may change it |
|---|---|---|
| Observed repository data | `snapshot/`, `evidence.json#repository_observations` | `fetch_snapshot.sh`; agents append observations with method |
| Explicit declarations | parsed from issue bodies into `issue_inventory.json#declared` | issue authors |
| Agent inferences | `classification.json`, `relationships.json` (`explicit:false`) | agents (as proposals) |
| Human decisions | `decisions.json` | humans only |
| Derived state | `execution_readiness.json`, `portfolio_matrix.json` | `build_portfolio.py` only |

## Conventions

- `A blocks B` is stored once (source = predecessor); `blocked_by` is its derived inverse. `parent_of` is ownership, never execution order.
- Edge ids: `H-p-c` native sub-issue, `B-a-b` native dependency, `R..` curated. Check ids: `V..`. Observation ids: `O..`. Decision ids: `DEC-..`/`EDGE-R..`.
- A predecessor satisfies a dependency only when its **derived** state is `completed`, meaning evidence exists on the default branch. A closed issue alone does not count. The GitHub-only view is kept alongside it for comparison.
- Native sync is eligible only for `blocks`/`parent_of` edges that are high-evidence and explicit, with an approving `EDGE-R..` decision and no conflicts.

## Agent roles

Each agent reads `out/*.json`, cites ids for every claim, and writes **proposals**. Only humans change scope.

| Agent | Reads | Produces | Trigger |
|---|---|---|---|
| Portfolio | `portfolio_matrix`, `cross_relationship_manifest` | epic progress, critical path, risk digest | daily / on rebuild |
| Issue diagnostic | `execution_readiness`, `dependency_graph` | "why is #N blocked": chain of `blocked_by_evidence_view` + reasons + missing evidence | on request |
| Readiness | `execution_readiness` | list of `ready` issues; transitions since last run | on rebuild |
| Delivery | snapshot PRs, `evidence.json` | proposed evidence entries linking PRs/commits/CI to issues; flags closed-without-integration | `pull_request` merged/closed, `issues` closed |
| Consistency | `validation_report`, `issue_inventory` | new findings (drift, missing `Bloqueada por`, orphan, cycle, checklist drift) | on rebuild |
| Monitoring | GitHub events | refreshes snapshot, rebuilds, diffs derived state, notifies on transitions | `issues`, `sub_issues`, `pull_request`, `push` to default branch; plus a periodic fallback |

Event-driven loop: GitHub event → `fetch_snapshot.sh` → `build_portfolio.py` → diff `out/` against the previous run → post transitions and new `fail` checks.
Agents never apply `sync_plan.json` themselves. Only `sync_github.py --apply`, run against approved decisions, writes to GitHub.
