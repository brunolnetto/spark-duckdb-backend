#!/usr/bin/env python3
"""Build the engineering-portfolio audit package from a read-only snapshot.

Inputs (never modified):
  snapshot/   observed GitHub data (fetch_snapshot.sh)
  model/      agent judgments (classification, relationships, evidence) and human decisions

Outputs (regenerated deterministically into out/):
  issue_inventory.json, classification_manifest.json, ownership_hierarchy.json,
  dependency_graph.json, cross_relationship_manifest.json, execution_readiness.json,
  portfolio_matrix.json, validation_report.json, sync_plan.json, audit_report.md

This script never calls GitHub. Exit code 1 if a validation check has severity 'error'.
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCHEMA_VERSION = "1.0.0"
SIZE_DAYS = {"size:XS": 0.25, "size:S": 1.0, "size:M": 2.5, "size:L": 3.0, "size:XL": 0.0}
STATES = ["blocked", "ready", "in_progress", "in_review", "validation_pending", "completed", "not_planned", "needs_clarification"]

UMBRELLA_RE = re.compile(r"^\*\*Umbrella:\*\*\s*#(\d+)\s*$", re.M)
BLOCKED_RE = re.compile(r"^\*\*Bloqueada por:\*\*\s*(.*?)\s*$", re.M)
RELATED_RE = re.compile(r"^\*\*Relacionadas:\*\*\s*(.*?)\s*$", re.M)
SUBLIST_RE = re.compile(r"\*\*Sub-issues\*\*\s*(.*?)(?=\n\s*\*\*|\Z)", re.S)
SUBLINE_RE = re.compile(r"^\s*-\s*\[([ xX])\]\s*#(\d+)\s*(?:\([A-Z]+\))?\s*(.*)$", re.M)
CHECK_RE = re.compile(r"^\s*-\s*\[([ xX])\]", re.M)
REF_RE = re.compile(r"(?<![\w/])#(\d+)\b")


def load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def dump(name: str, payload) -> None:
    (ROOT / "out" / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=False) + "\n", encoding="utf-8")


def envelope(kind: str, meta: dict, **body):
    return {"schema_version": SCHEMA_VERSION, "artifact": kind, "repo": meta["repo"],
            "snapshot_captured_at": meta["captured_at"], "default_branch_head": meta["default_branch_head"], **body}


def main() -> int:
    meta = load("snapshot/meta.json")
    raw = {i["number"]: i for i in load("snapshot/issues.json")}
    prs = {p["number"]: p for p in load("snapshot/pull_requests.json")}
    cls = load("model/classification.json")
    rel = load("model/relationships.json")
    evd = load("model/evidence.json")
    dec = load("model/decisions.json")
    approved = {d["id"] for d in dec["decisions"] if d.get("status") == "approved"}
    N = sorted(raw)
    checks: list[dict] = []

    def check(cid, severity, ok, title, details=None):
        checks.append({"id": cid, "severity": severity, "status": "pass" if ok else "fail", "title": title,
                       "details": details or []})

    # ---------------------------------------------------------------- inventory
    pr_mentions = defaultdict(set)
    for p in prs.values():
        for m in REF_RE.findall(p.get("body") or ""):
            pr_mentions[int(m)].add(p["number"])
        for c in p["closingIssuesReferences"]["nodes"]:
            pr_mentions[c["number"]].add(p["number"])

    inventory = []
    for n in N:
        i = raw[n]
        body = i.get("body") or ""
        comments = i["comments"]["nodes"]
        labels = sorted(l["name"] for l in i["labels"]["nodes"])
        umb = UMBRELLA_RE.findall(body)
        blk = BLOCKED_RE.findall(body)
        blk_decl = None if not blk else ([] if blk[0].strip().lower() in ("nada", "nenhuma", "nenhum") else [int(x) for x in REF_RE.findall(blk[0])])
        relm = RELATED_RE.findall(body)
        subs_decl = []
        sm = SUBLIST_RE.search(body)
        if sm:
            subs_decl = [{"number": int(num), "checked": mark.lower() == "x", "label": txt.strip()} for mark, num, txt in SUBLINE_RE.findall(sm.group(1))]
        checks_all = CHECK_RE.findall(body)
        mentions = sorted({int(x) for x in REF_RE.findall(body + "\n".join(c["body"] for c in comments))} - {n})
        inventory.append({
            "id": f"{meta['repo']}#{n}", "number": n, "title": i["title"], "url": i["url"],
            "github_state": i["state"], "state_reason": i.get("stateReason"),
            "created_at": i["createdAt"], "closed_at": i.get("closedAt"), "updated_at": i["updatedAt"],
            "labels": labels, "size": next((l for l in labels if l.startswith("size:")), None),
            "is_umbrella": "umbrella" in labels, "milestone": (i.get("milestone") or {}).get("title"),
            "assignees": [a["login"] for a in i["assignees"]["nodes"]],
            "observed": {
                "native_parent": (i.get("parent") or {}).get("number"),
                "native_sub_issues": sorted(s["number"] for s in i["subIssues"]["nodes"]),
                "native_blocked_by": sorted(b["number"] for b in i["blockedBy"]["nodes"]),
                "native_blocking": sorted(b["number"] for b in i["blocking"]["nodes"]),
                "closed_by_prs": [{"number": p["number"], "merged": p["merged"]} for p in i["closedByPullRequestsReferences"]["nodes"]],
                "referencing_prs": sorted(pr_mentions.get(n, [])),
                "comment_count": len(comments),
            },
            "declared": {
                "umbrella": [int(x) for x in umb],
                "blocked_by": blk_decl,
                "related": [int(x) for x in REF_RE.findall(relm[0])] if relm else [],
                "sub_issues": subs_decl,
                "acceptance_checkboxes": {"checked": sum(1 for c in checks_all if c.lower() == "x"), "unchecked": sum(1 for c in checks_all if c == " ")},
                "mentions": mentions,
            },
        })
    inv = {e["number"]: e for e in inventory}
    dump("issue_inventory.json", envelope("issue_inventory", meta, provenance="observed_repository_data", issues=inventory,
                                          pull_requests=[{"number": p["number"], "title": p["title"], "state": p["state"], "is_draft": p["isDraft"],
                                                          "merged_at": p.get("mergedAt"), "head": p["headRefName"],
                                                          "closing_issues": [c["number"] for c in p["closingIssuesReferences"]["nodes"]],
                                                          "ci_rollup": ((p["commits"]["nodes"] or [{}])[0].get("commit") or {}).get("statusCheckRollup")}
                                                         for _, p in sorted(prs.items())],
                                          labels=load("snapshot/labels.json"), milestones=load("snapshot/milestones.json"),
                                          repository_observations=evd["repository_observations"]))

    # ---------------------------------------------------------- classification
    C = {int(k): v for k, v in cls["issues"].items()}
    check("V01", "error", set(C) == set(N), "Every issue has a classification entry", [f"#{n} missing" for n in N if n not in C] + [f"#{n} unknown" for n in C if n not in raw])
    check("V02", "warning", all((C[n]["node"] == "umbrella") == inv[n]["is_umbrella"] for n in N if n in C),
          "Classification node type matches 'umbrella' label", [f"#{n}" for n in N if n in C and (C[n]["node"] == "umbrella") != inv[n]["is_umbrella"]])
    manifest = [{"number": n, "title": raw[n]["title"], **C[n], "provenance": cls["provenance"], "approved_by_human": cls["approved_by_human"]} for n in N if n in C]
    dump("classification_manifest.json", envelope("classification_manifest", meta, scales=cls["scales"], notes=cls["notes"], issues=manifest))

    # --------------------------------------------------------------- hierarchy
    parent = {n: inv[n]["observed"]["native_parent"] for n in N}
    umbrellas = [n for n in N if inv[n]["is_umbrella"]]
    hier_findings = []
    for n in N:
        d = inv[n]["declared"]["umbrella"]
        p = parent[n]
        if len(d) > 1:
            hier_findings.append({"issue": n, "kind": "multiple_declared_parents", "declared": d})
        if d and p != d[0]:
            hier_findings.append({"issue": n, "kind": "declared_vs_native_parent_mismatch", "declared": d[0], "native": p})
        if not inv[n]["is_umbrella"] and p is None:
            hier_findings.append({"issue": n, "kind": "orphan_atomic_issue"})
    for u in umbrellas:
        native = set(inv[u]["observed"]["native_sub_issues"])
        listed = {s["number"]: s for s in inv[u]["declared"]["sub_issues"]}
        for x in sorted(native ^ set(listed)):
            hier_findings.append({"issue": u, "kind": "umbrella_checklist_vs_native_mismatch", "child": x})
        for x, s in sorted(listed.items()):
            if x in raw and s["checked"] != (raw[x]["state"] == "CLOSED"):
                hier_findings.append({"issue": u, "kind": "checklist_checkbox_drift", "child": x, "checked": s["checked"], "child_state": raw[x]["state"]})
            if x in raw:
                short = re.sub(r"^\[[^\]]+\]\s*", "", raw[x]["title"]).strip()
                if s["label"] and s["label"].split(":")[0].strip() != short.split(":")[0].strip() and not short.startswith(s["label"][:20]):
                    hier_findings.append({"issue": u, "kind": "checklist_title_drift", "child": x, "listed_as": s["label"], "actual_title": short})
    # ownership cycles
    own_cycles = []
    for n in N:
        seen, cur = set(), n
        while parent.get(cur) is not None:
            if cur in seen:
                own_cycles.append(n)
                break
            seen.add(cur)
            cur = parent[cur]
    gaps = [
        {"umbrella": 2, "kind": "uncovered_scope", "evidence": "long-term-prompt.md section 9 phase 1 deliverable 'job Spark puro'", "detail": "No U2 child delivers a pure-Spark job; #29 (U4) compares with/without DuckDB and is blocked by offload work.", "confidence": "medium"},
        {"umbrella": 6, "kind": "uncovered_scope", "evidence": "long-term-prompt.md section 13 ADR list", "detail": "ADR 'SQL versus Substrait' has no owning issue (#37 'consolidar ADRs' may absorb it).", "confidence": "medium"},
        {"umbrella": 1, "kind": "uncovered_scope", "evidence": "#11 criterion 'Formatação e lint configurados'; spec section 12 'formatação, lint'", "detail": "Only sbt-scalafmt is configured; no lint tool exists or is owned.", "confidence": "high"},
        {"umbrella": None, "kind": "uncovered_scope", "evidence": "#10 arm64 criterion; docs/progress.md (#12) arm64 note", "detail": "Multi-architecture validation has no owning issue.", "confidence": "high"},
        {"umbrella": None, "kind": "weak_aggregate_acceptance", "evidence": "umbrella bodies #1-#5", "detail": "Completion = 'all sub-issues closed'; closed != verified (see #14, #15). Spec section 9 phase acceptance is not mirrored. #6 is the exception.", "confidence": "high"},
        {"umbrella": 5, "kind": "ownership_mismatch", "evidence": "#50 residual scope", "detail": "#50's remaining scope (volume ownership/persistence after down/up, progress.md) is U2/governance, not U5 robustness.", "confidence": "medium"},
        {"umbrella": 4, "kind": "child_exceeds_parent_contract", "evidence": "#24 comment 2026-12-01", "detail": "#24 now contains unresolved research that may change the U4 design (whole-file eligibility may be infeasible).", "confidence": "high"},
    ]
    tree = [{"number": u, "title": raw[u]["title"], "classification": {k: C[u][k] for k in ("difficulty", "impact")},
             "children": [{"number": c, "title": raw[c]["title"], "github_state": raw[c]["state"]} for c in inv[u]["observed"]["native_sub_issues"]]} for u in umbrellas]
    dump("ownership_hierarchy.json", envelope("ownership_hierarchy", meta, levels=["portfolio", "epic(umbrella)", "atomic"],
                                              note="No intermediate workstream level exists or is needed; the umbrellas map 1:1 to spec section 9 phases (U6 covers phases 5-6).",
                                              portfolio={"id": meta["repo"], "purpose": "PoC: embed DuckDB in Spark executors to offload scan/filter/project, answering four evidence questions (long-term-prompt.md section 1)."},
                                              epics=tree, findings=hier_findings, ownership_cycles=own_cycles, scope_gaps=gaps))
    check("V10", "error", not own_cycles, "No cycles in the ownership hierarchy", own_cycles)
    check("V11", "warning", not [f for f in hier_findings if f["kind"] in ("orphan_atomic_issue", "declared_vs_native_parent_mismatch", "multiple_declared_parents", "umbrella_checklist_vs_native_mismatch")],
          "Declared and native parent-child relationships agree; no orphans", [f for f in hier_findings if f["kind"] in ("orphan_atomic_issue", "declared_vs_native_parent_mismatch", "multiple_declared_parents", "umbrella_checklist_vs_native_mismatch")])
    check("V12", "info", not [f for f in hier_findings if f["kind"] in ("checklist_checkbox_drift", "checklist_title_drift")],
          "Umbrella checklists mirror child state and titles", [f for f in hier_findings if f["kind"] in ("checklist_checkbox_drift", "checklist_title_drift")])

    # -------------------------------------------------------- dependency graph
    edges = []
    for n in N:
        for c in inv[n]["observed"]["native_sub_issues"]:
            edges.append({"id": f"H-{n}-{c}", "source": n, "target": c, "type": "parent_of", "provenance": "observed_github_native",
                          "explicit": True, "evidence_strength": "high", "evidence_source": "GitHub sub-issues + issue body",
                          "sync_eligible": True, "synced": True})
    assess = {(a["source"], a["target"]): a for a in rel["native_edge_assessments"]}
    for n in N:
        for b in inv[n]["observed"]["native_blocked_by"]:
            declared = b in (inv[n]["declared"]["blocked_by"] or [])
            e = {"id": f"B-{b}-{n}", "source": b, "target": n, "type": "blocks", "provenance": "observed_github_native",
                 "explicit": declared, "evidence_strength": "high" if declared else "medium",
                 "evidence_source": "GitHub dependency + '**Bloqueada por:**' in issue body" if declared else "GitHub dependency only",
                 "sync_eligible": True, "synced": True}
            if (b, n) in assess:
                e["assessment"] = assess[(b, n)]
            edges.append(e)
    native_pairs = {(e["source"], e["target"]): e for e in edges if e["type"] == "blocks"}
    for r in rel["edges"]:
        approved_edge = f"EDGE-{r['id']}" in approved
        if r["type"] == "blocks" and (r["source"], r["target"]) in native_pairs:
            ne = native_pairs[(r["source"], r["target"])]
            ne.update(curated_id=r["id"],
                      evidence_ref=r["evidence_ref"], rationale=r["rationale"], decision=f"EDGE-{r['id']}" if approved_edge else None)
            continue
        edges.append({"id": r["id"], "source": r["source"], "target": r["target"], "type": r["type"],
                      "provenance": "human_decision" if approved_edge else ("agent_inference" if not r["explicit"] else "explicit_issue_declaration"),
                      "explicit": r["explicit"], "evidence_strength": r["evidence_strength"], "evidence_source": r["evidence_source"],
                      "evidence_ref": r["evidence_ref"], "rationale": r["rationale"],
                      "sync_eligible": bool(r["type"] == "blocks" and approved_edge and not r.get("conflict")),
                      "sync_candidate": bool(r.get("sync_candidate")), "approved": approved_edge, "synced": False,
                      **({"conflict": r["conflict"]} if r.get("conflict") else {}), **({"note": r["note"]} if r.get("note") else {})})
    for e in edges:
        e["audited_at"] = rel["audited_at"]

    # declared vs native blocked_by
    created_refs = load("model/created_issues.json") if (ROOT / "model/created_issues.json").exists() else {}
    rref = lambda x: x if isinstance(x, int) else created_refs.get(x.split(":", 1)[1])
    decided_pairs = set()
    for a in load("model/sync_actions.json")["actions"]:
        if a["decision"] in approved and a["kind"] == "add_dependency":
            decided_pairs.add((rref(a["blocker"]), rref(a["target"])))
    for r in rel["edges"]:
        if f"EDGE-{r['id']}" in approved and r["type"] == "blocks":
            decided_pairs.add((r["source"], r["target"]))
    decl_mismatch = []
    for n in N:
        d = inv[n]["declared"]["blocked_by"]
        nat = sorted(b for b in inv[n]["observed"]["native_blocked_by"] if (b, n) not in decided_pairs)
        if d is None and not inv[n]["is_umbrella"]:
            decl_mismatch.append({"issue": n, "kind": "missing_bloqueada_por_line", "native": nat})
        elif d is not None and sorted(d) != nat:
            decl_mismatch.append({"issue": n, "kind": "declared_vs_native_blockers", "declared": sorted(d), "native": nat})
    check("V20", "warning", not decl_mismatch, "Body '**Bloqueada por:**' declarations match native blocked_by", decl_mismatch)

    ids = [e["id"] for e in edges]
    check("V21", "error", all(e["source"] in raw and e["target"] in raw for e in edges), "All edge endpoints exist",
          [e["id"] for e in edges if e["source"] not in raw or e["target"] not in raw])
    check("V22", "error", len(ids) == len(set(ids)) and len({(e["source"], e["target"], e["type"]) for e in edges}) == len(edges), "No duplicate edges",
          sorted({i for i in ids if ids.count(i) > 1}))
    check("V23", "error", all(e["source"] != e["target"] for e in edges), "No self-references", [e["id"] for e in edges if e["source"] == e["target"]])
    check("V24", "warning", all(not (e["type"] == "blocks" and (parent.get(e["source"]) == e["target"] or parent.get(e["target"]) == e["source"])) for e in edges),
          "No blocks edge between a parent and its own child", [e["id"] for e in edges if e["type"] == "blocks" and (parent.get(e["source"]) == e["target"] or parent.get(e["target"]) == e["source"])])

    def find_cycles(es):
        g = defaultdict(list)
        for e in es:
            g[e["source"]].append(e["target"])
        color, stack, found = {}, [], []

        def dfs(u):
            color[u] = 1
            stack.append(u)
            for v in sorted(g[u]):
                if color.get(v) == 1:
                    found.append(stack[stack.index(v):] + [v])
                elif not color.get(v):
                    dfs(v)
            stack.pop()
            color[u] = 2
        for u in sorted(g):
            if not color.get(u):
                dfs(u)
        return found
    native_blocks = [e for e in edges if e["type"] == "blocks" and e["provenance"] == "observed_github_native"]
    all_blocks = [e for e in edges if e["type"] == "blocks"]
    native_cycles = find_cycles(native_blocks)
    proposed_cycles = find_cycles(all_blocks)
    check("V25", "error", not native_cycles, "Native execution graph is a DAG", native_cycles)
    check("V26", "warning", not proposed_cycles, "Native + proposed blocks edges remain a DAG", [{"cycle": c, "origin": "R03 (#49 criterion requires CI #17) vs R04 (CI cannot be green while main does not compile)"} for c in proposed_cycles])

    # blockers pointing at closed-but-unverified work, filled after readiness
    dump_graph_later = (edges, native_cycles, proposed_cycles, decl_mismatch)

    # --------------------------------------------------------------- readiness
    E = {int(k): v for k, v in evd["issues"].items()}
    preds = defaultdict(list)
    for e in native_blocks + [e for e in all_blocks if e.get("approved")]:
        preds[e["target"]].append(e["source"])
    state, reasons, gh_blocked = {}, {}, {}

    def pr_status(nums):
        out = {"open": [], "draft": [], "merged": []}
        for p in nums:
            if p not in prs:
                continue
            pr = prs[p]
            if pr["state"] == "MERGED":
                out["merged"].append(p)
            elif pr["state"] == "OPEN":
                out["draft" if pr["isDraft"] else "open"].append(p)
        return out

    def derive(n):
        if n in state:
            return state[n]
        i, ev = raw[n], E.get(n, {})
        why = []
        if inv[n]["is_umbrella"]:
            kids = inv[n]["observed"]["native_sub_issues"]
            ks = [derive(k) for k in kids]
            if ks and all(s == "completed" for s in ks):
                st = "completed"
            elif all(s in ("blocked", "completed", "not_planned") for s in ks):
                st = "blocked"
            else:
                st = "in_progress"
            why.append("aggregate of children: " + ", ".join(f"{s}={ks.count(s)}" for s in STATES if ks.count(s)))
            state[n], reasons[n] = st, why
            return st
        ps = pr_status(ev.get("prs", []) + [p["number"] for p in i["closedByPullRequestsReferences"]["nodes"]])
        if i["state"] == "CLOSED":
            if i.get("stateReason") == "NOT_PLANNED":
                st = "not_planned"
                why.append("closed as not planned")
            else:
                v = ev.get("verification", "verified" if any(p["merged"] for p in i["closedByPullRequestsReferences"]["nodes"]) else "integrated_unverified")
                if v == "verified":
                    st = "completed"
                    why.append("closed; evidence on default branch")
                elif v == "unintegrated":
                    st = "in_review" if ps["open"] else ("in_progress" if ps["draft"] else "validation_pending")
                    why.append(f"closed on GitHub but deliverable/evidence only on unmerged PR(s) {ps['open'] + ps['draft']}")
                else:
                    st = "validation_pending"
                    why.append(f"closed; verification={v}")
                why += ev.get("caveats", [])
        else:
            unresolved = [b for b in sorted(set(preds[n])) if derive(b) != "completed"]
            gh_open = [b for b in sorted(set(preds[n])) if raw[b]["state"] == "OPEN"]
            gh_blocked[n] = gh_open
            if ev.get("needs_clarification"):
                st = "needs_clarification"
                why.append(ev["needs_clarification"])
                if unresolved:
                    why.append("also has unresolved predecessors: " + ", ".join(f"#{b}({state[b]})" for b in unresolved))
            elif unresolved:
                st = "blocked"
                why.append("unresolved predecessors: " + ", ".join(f"#{b}({state[b]})" for b in unresolved))
                if ps["open"] or ps["draft"]:
                    why.append(f"activity detected on PR(s) {ps['open'] + ps['draft']}")
            elif ev.get("remaining") and not ps["draft"]:
                st = "validation_pending"
                why.append("remaining: " + "; ".join(ev["remaining"]))
            elif ps["open"]:
                st = "in_review"
                why.append(f"open PR(s) {ps['open']}")
            elif ps["draft"]:
                st = "in_progress"
                why.append(f"draft PR(s) {ps['draft']}" + ("; remaining: " + "; ".join(ev["remaining"]) if ev.get("remaining") else ""))
            elif ev.get("verification") == "partial":
                st = "validation_pending"
            else:
                st = "ready"
                why.append("all predecessors completed; acceptance criteria present in body")
        state[n], reasons[n] = st, why
        return st

    for n in N:
        derive(n)
    readiness = []
    for n in N:
        readiness.append({"number": n, "title": raw[n]["title"], "github_state": raw[n]["state"], "derived_state": state[n],
                          "consistent_with_github": not ((raw[n]["state"] == "CLOSED") != (state[n] in ("completed", "not_planned"))),
                          "blocked_by_evidence_view": [b for b in sorted(set(preds[n])) if state[b] != "completed"],
                          "blocked_by_github_view": gh_blocked.get(n, []),
                          "reasons": reasons[n], "evidence": E.get(n, {}).get("evidence", []), "provenance": "derived"})
    R = {r["number"]: r for r in readiness}
    dump("execution_readiness.json", envelope("execution_readiness", meta, states=STATES,
                                              rules=["Execution state is a projection; it never overrides GitHub state.",
                                                     "A predecessor satisfies a dependency only when its derived state is 'completed' (evidence view). The GitHub view (predecessor closed) is reported alongside.",
                                                     "Closed issues are 'completed' only when evidence exists on the default branch."],
                                              repository_observations=evd["repository_observations"], issues=readiness))

    stale_blockers = [{"edge": f"#{e['source']} blocks #{e['target']}", "blocker_state": state[e["source"]]}
                      for e in native_blocks if raw[e["source"]]["state"] == "CLOSED" and state[e["source"]] != "completed"]
    check("V27", "warning", not stale_blockers, "Dependencies on closed work are backed by verified completion", stale_blockers)
    inconsistent = [{"issue": r["number"], "github": r["github_state"], "derived": r["derived_state"]} for r in readiness if not r["consistent_with_github"] and not inv[r["number"]]["is_umbrella"]]
    check("V28", "warning", not [x for x in inconsistent if x["github"] == "CLOSED"], "No closed issue lacks verified completion", [x for x in inconsistent if x["github"] == "CLOSED"])
    unchecked_closed = [n for n in N if raw[n]["state"] == "CLOSED" and inv[n]["declared"]["acceptance_checkboxes"]["unchecked"] > 0]
    check("V29", "info", not unchecked_closed, "Closed issues have no unchecked acceptance boxes", [f"#{n} ({inv[n]['declared']['acceptance_checkboxes']['unchecked']} unchecked)" for n in unchecked_closed])

    # DoD reachability: open atomic issues not upstream of the DoD gate (#38)
    g_rev = defaultdict(set)
    for e in native_blocks:
        g_rev[e["target"]].add(e["source"])
    upstream, todo = set(), [38]
    while todo:
        x = todo.pop()
        for p in g_rev[x]:
            if p not in upstream:
                upstream.add(p)
                todo.append(p)
    dangling = [n for n in N if not inv[n]["is_umbrella"] and n != 38 and n not in upstream and state[n] != "completed"]
    check("V30", "warning", not dangling, "Every unfinished atomic issue is upstream of the definition-of-done gate (#38)",
          [f"#{n} {raw[n]['title']}" for n in dangling])
    script_breakers = [n for n in N if inv[n]["declared"]["umbrella"] and inv[n]["declared"]["blocked_by"] is None]
    check("V31", "warning", not script_breakers, "Local sync_github_issue_dependencies.py can parse every child issue",
          [f"#{n}: no '**Bloqueada por:**' line -> script raises SyncError and aborts" for n in script_breakers])
    dead_ends = [n for n in N if not inv[n]["is_umbrella"] and not inv[n]["observed"]["native_blocking"] and n != 38]
    check("V32", "info", True, "Atomic issues with no native downstream consumer (informational)", [f"#{n}" for n in dead_ends])

    edges_out, native_cycles, proposed_cycles, decl_mismatch = dump_graph_later
    dump("dependency_graph.json", envelope("dependency_graph", meta, conventions=rel["conventions"],
                                           nodes=[{"number": n, "title": raw[n]["title"], "umbrella": parent[n] if parent[n] else (n if inv[n]["is_umbrella"] else None),
                                                   "derived_state": state[n]} for n in N],
                                           edges=edges_out, cycles={"native_blocks": native_cycles, "with_proposed_blocks": proposed_cycles},
                                           declaration_mismatches=decl_mismatch))

    # ---------------------------------------------------------- cross-boundary
    def epic(n):
        return n if inv[n]["is_umbrella"] else parent[n]
    category = {"blocks": "genuine_prerequisite", "consumes_evidence_from": "shared_capability", "extends": "shared_capability",
                "reuses": "shared_capability", "validates_with": "optional_validation_input", "provides_evidence_for": "optional_validation_input",
                "benchmarks": "benchmark_overlap", "references": "architectural_reference", "related_to": "architectural_reference",
                "candidate_for": "future_integration_opportunity", "optional_input": "optional_validation_input"}
    cross = []
    for e in edges_out:
        if e["type"] == "parent_of":
            continue
        a, b = epic(e["source"]), epic(e["target"])
        if a != b:
            cross.append({"source": e["source"], "source_epic": a, "target": e["target"], "target_epic": b, "relationship": e["type"],
                          "category": category.get(e["type"], "architectural_reference"),
                          "evidence": e.get("evidence_ref") or e["evidence_source"], "blocking": e["type"] == "blocks",
                          "native": e["provenance"] == "observed_github_native", "confidence": e["evidence_strength"],
                          **({"assessment": e["assessment"]["assessment"]} if e.get("assessment") else {})})
    epic_matrix, epic_matrix_proposed = defaultdict(int), defaultdict(int)
    for c in cross:
        if c["blocking"]:
            (epic_matrix if c["native"] else epic_matrix_proposed)[f"#{c['source_epic']}->#{c['target_epic']}"] += 1
    dump("cross_relationship_manifest.json", envelope("cross_relationship_manifest", meta,
                                                      note="Epics are ownership boundaries, not execution boundaries.",
                                                      blocking_edges_between_epics={"native": dict(sorted(epic_matrix.items())), "proposed": dict(sorted(epic_matrix_proposed.items()))}, relationships=cross,
                                                      external_dependencies=[{"issue": n, "dependency": C[n]["external_dependency"]} for n in N if C[n].get("external_dependency")]))

    # ---------------------------------------------------------------- portfolio
    atomic = [n for n in N if not inv[n]["is_umbrella"]]
    matrix = {d: {i: [] for i in ("I1", "I2", "I3", "I4", "I5")} for d in ("D1", "D2", "D3", "D4", "D5")}
    for n in atomic:
        matrix[C[n]["difficulty"]][C[n]["impact"]].append(n)
    open_nodes = [n for n in atomic if state[n] != "completed"]
    g = defaultdict(list)
    for e in native_blocks:
        g[e["source"]].append(e["target"])
    w = {n: (0.0 if state[n] == "completed" else (0.25 if raw[n]["state"] == "CLOSED" else SIZE_DAYS.get(inv[n]["size"], 1.0))) for n in atomic}
    memo = {}

    def longest(u):
        if u in memo:
            return memo[u]
        best = (0.0, [])
        for v in g[u]:
            cand = longest(v)
            if cand[0] > best[0]:
                best = cand
        memo[u] = (w.get(u, 0) + best[0], [u] + best[1])
        return memo[u]
    starts = [n for n in open_nodes]
    cp = max((longest(n) for n in starts), key=lambda x: (x[0], -x[1][0]))
    cp_path = [n for n in cp[1] if state.get(n) != "completed"]

    def descendants(u):
        seen, st = set(), [u]
        while st:
            x = st.pop()
            for v in g[x]:
                if v not in seen:
                    seen.add(v)
                    st.append(v)
        return seen
    bottlenecks = sorted(({"issue": n, "title": raw[n]["title"], "transitive_dependents": len(descendants(n)), "direct_dependents": len(g[n]),
                           "derived_state": state[n], "impact": C[n]["impact"], "difficulty": C[n]["difficulty"]} for n in open_nodes if g[n]),
                         key=lambda x: (-x["transitive_dependents"], x["issue"]))[:8]
    # topological waves over unfinished atomic work
    indeg = {n: 0 for n in open_nodes}
    for e in native_blocks:
        if e["source"] in indeg and e["target"] in indeg:
            indeg[e["target"]] += 1
    waves, frontier, remaining = [], sorted(n for n in open_nodes if indeg[n] == 0), dict(indeg)
    while frontier:
        waves.append(frontier)
        nxt = []
        for u in frontier:
            for v in g[u]:
                if v in remaining:
                    remaining[v] -= 1
                    if remaining[v] == 0:
                        nxt.append(v)
        frontier = sorted(nxt)
    by_state = defaultdict(list)
    for n in atomic:
        by_state[state[n]].append(n)
    d45 = [n for n in open_nodes if C[n]["difficulty"] in ("D4", "D5")]
    portfolio = {
        "native_blocks_count": len(native_blocks),
        "difficulty_x_impact": {"counts": {d: {i: len(v) for i, v in row.items()} for d, row in matrix.items()},
                                "issues": {d: {i: v for i, v in row.items() if v} for d, row in matrix.items()},
                                "population": f"{len(atomic)} atomic issues (umbrellas excluded)"},
        "difficulty_x_impact_unfinished": {d: {i: len([n for n in v if state[n] != 'completed']) for i, v in row.items()} for d, row in matrix.items()},
        "state_distribution": {s: sorted(by_state[s]) for s in STATES if by_state[s]},
        "critical_path": {"weight_unit": "approx. days from size labels (XS .25, S 1, M 2.5, L 3); completed nodes weigh 0; closed-but-unverified nodes weigh 0.25 (integration/verification only)",
                          "length_days": round(cp[0], 2), "path": cp_path, "titles": [raw[n]["title"] for n in cp_path]},
        "bottlenecks": bottlenecks,
        "parallel_waves": [{"wave": k + 1, "issues": wv} for k, wv in enumerate(waves)],
        "actionable_now": sorted(by_state["ready"] + by_state["in_review"] + by_state["in_progress"] + by_state["validation_pending"] + by_state["needs_clarification"]),
        "high_difficulty_unfinished": {"count": len(d45), "issues": d45},
        "external_dependencies": sorted(n for n in N if C[n].get("external_dependency")),
        "insufficient_decomposition": sorted(n for n in N if C[n].get("decomposition_recommended")),
        "per_epic": [{"epic": u, "title": raw[u]["title"], "derived_state": state[u],
                      "children": len(inv[u]["observed"]["native_sub_issues"]),
                      "completed": sum(state[c] == "completed" for c in inv[u]["observed"]["native_sub_issues"]),
                      "closed_on_github": sum(raw[c]["state"] == "CLOSED" for c in inv[u]["observed"]["native_sub_issues"]),
                      "remaining_days": round(sum(w[c] for c in inv[u]["observed"]["native_sub_issues"]), 2)} for u in umbrellas],
    }
    dump("portfolio_matrix.json", envelope("portfolio_matrix", meta, provenance="derived", **portfolio))

    # --------------------------------------------------------------- sync plan
    used = lambda key: sorted({t for n in N for t in (C[n][key] if isinstance(C[n][key], list) else [C[n][key]])})
    label_defs = ([{"name": f"difficulty:{d}", "description": cls["scales"]["difficulty"][d][:100]} for d in sorted({C[n]["difficulty"] for n in N})] +
                  [{"name": f"impact:{i}", "description": cls["scales"]["impact"][i][:100]} for i in sorted({C[n]["impact"] for n in N})] +
                  [{"name": f"type:{t}", "description": ""} for t in used("work_types")] +
                  [{"name": f"domain:{t}", "description": ""} for t in used("domain")] +
                  [{"name": "external-dependency", "description": "Requires a capability outside this repository"}])
    existing = {l["name"] for l in load("snapshot/labels.json")}
    label_adds = []
    for n in N:
        want = {f"difficulty:{C[n]['difficulty']}", f"impact:{C[n]['impact']}", f"domain:{C[n]['domain']}"} | {f"type:{t}" for t in C[n]["work_types"]}
        if C[n].get("external_dependency"):
            want.add("external-dependency")
        add = sorted(want - set(inv[n]["labels"]))
        if add:
            label_adds.append({"issue": n, "add": add})
    colors = {"difficulty": "F9D0C4", "impact": "C2E0C6", "type": "EDEDED", "domain": "BFD4F2"}
    for l in label_defs:
        l["color"] = colors.get(l["name"].split(":")[0], "FBCA04")
    actions_model = load("model/sync_actions.json")["actions"]
    created = load("model/created_issues.json") if (ROOT / "model/created_issues.json").exists() else {}
    executable = []
    if "DEC-01" in approved:
        executable += [{"kind": "create_label", "decision": "DEC-01", **l} for l in label_defs if l["name"] not in existing]
        executable += [{"kind": "add_labels", "decision": "DEC-01", "issue": a["issue"], "labels": a["add"]} for a in label_adds]
    executable += [a for a in actions_model if a["decision"] in approved and not a.get("superseded_by")]
    sync_plan = envelope("sync_plan", meta, mode="dry-run", github_mutations_performed=False,
                         policy={"additive_only": True, "never_automated": ["removing labels or relationships", "replacing a parent", "rewriting issue bodies (only appending a checklist line for a newly created child)", "reopening/closing issues"]},
                         decisions={d["id"]: d["status"] for d in dec["decisions"]},
                         created_issue_refs=created,
                         executable_actions=executable,
                         labels_to_create=[l for l in label_defs if l["name"] not in existing],
                         label_additions=label_adds,
                         dependency_additions=[{"edge": e["id"], "change": f"#{e['target']} blocked_by #{e['source']}", "approved": e["approved"],
                                                "executable": e["sync_eligible"], "evidence": e["evidence_ref"]}
                                               for e in edges_out if e["type"] == "blocks" and e.get("sync_candidate")],
                         conflicts=[{"kind": "cycle", "cycle": c} for c in proposed_cycles],
                         ambiguous=[{"edge": f"#{a['source']} blocks #{a['target']}", "assessment": a["assessment"], "recommendation": a["recommendation"]} for a in rel["native_edge_assessments"]],
                         excluded_from_sync=[{"edge": e["id"], "type": e["type"], "reason": "non-blocking relationship type (kept in manifests only)" if e["type"] != "blocks" else ("conflict: " + e.get("conflict", "") if e.get("conflict") else "inferred / not approved")}
                                             for e in edges_out if e["provenance"] != "observed_github_native" and not e.get("sync_eligible")],
                         pending_decisions=[d for d in dec["decisions"] if d["status"] == "pending"])
    dump("sync_plan.json", sync_plan)

    # -------------------------------------------------------------- validation
    fails = [c for c in checks if c["status"] == "fail"]
    dump("validation_report.json", envelope("validation_report", meta, summary={"checks": len(checks), "failed": len(fails),
                                            "errors": sum(c["severity"] == "error" for c in fails), "warnings": sum(c["severity"] == "warning" for c in fails),
                                            "info": sum(c["severity"] == "info" for c in fails)}, checks=checks))

    # ------------------------------------------------------------------ report
    write_report(meta, raw, inv, C, state, R, readiness, matrix, portfolio, checks, cross, hier_findings, gaps, rel, dec, evd, sync_plan, epic_matrix)
    print(f"built out/: {len(N)} issues, {len(edges_out)} edges, {len(fails)} failing checks "
          f"({sum(c['severity'] == 'error' for c in fails)} errors)")
    return 1 if any(c["severity"] == "error" for c in fails) else 0


def write_report(meta, raw, inv, C, state, R, readiness, matrix, pf, checks, cross, hier_findings, gaps, rel, dec, evd, sync_plan, epic_matrix):
    t = lambda n: f"#{n} {re.sub(r'^\[[^\]]+\]\s*', '', raw[n]['title'])}"
    prs = load("snapshot/pull_requests.json")
    milestones = load("snapshot/milestones.json")
    n_umb = sum(1 for n in raw if inv[n]["is_umbrella"])
    pr_states = defaultdict(int)
    for p in prs:
        pr_states["DRAFT" if p["state"] == "OPEN" and p["isDraft"] else p["state"]] += 1
    open_prs = [f"#{p['number']}" + (" (draft)" if p["isDraft"] else "") for p in prs if p["state"] == "OPEN"]
    label_families = sorted({l["name"].split(":")[0] + (":*" if ":" in l["name"] else "") for l in load("snapshot/labels.json")})
    L = [f"# Portfolio audit — {meta['repo']}", "",
         f"Snapshot `{meta['captured_at']}`, default branch head `{meta['default_branch_head'][:7]}`. Generated by `portfolio/build_portfolio.py`; "
         "every statement below is traceable to `out/*.json`. No GitHub mutation was performed.", "",
         "Provenance legend: **observed** (GitHub/repo data) · **declared** (issue body/comment) · **inferred** (agent judgment, unapproved) · **derived** (computed state) · **decided** (human).", "",
         "## 1. Headline findings", ""]
    closed_unverified = [r for r in readiness if r["github_state"] == "CLOSED" and r["derived_state"] != "completed"]
    L += [f"1. **{len(closed_unverified)} closed issue(s) not evidence-complete** (derived): " + (", ".join(f"{t(r['number'])} → `{r['derived_state']}`" for r in closed_unverified) or "none") + ".",
          "2. **2026-12-02: PRs #47 and #48 squash-merged.** `main` (`47f9436`) has a tree byte-identical to one validated in Docker: all 3 sbt projects compile, 18/18 tests pass, the assembly JAR builds (observation O11). That clears the integration gaps behind #9, #14, #15, #18 and #23. #10 closed; arm64 continues in #51.",
          "3. **Still no CI on any branch** (O13). The definition of done requires 'CI verde'; #49 stays open only for CI coverage, and #17 is blocked behind #13's failure-path validation.",
          "4. **`main` is not scalafmt-clean** (O12): `scalafmtOnCompile` rewrites three source files on every build, leaving local diffs.",
          "5. **The offload design still depends on an unresolved research question** (are final splits known at replacement time under AQE/DPP?). It is now its own issue, #52, and gates #24.",
          (lambda b: f"6. **Top bottleneck: {t(b['issue'])}** (`{b['derived_state']}`): {b['transitive_dependents']} transitive / {b['direct_dependents']} direct dependents.")(pf["bottlenecks"][0]) if pf["bottlenecks"] else "6. No unfinished bottlenecks.",
          "7. **Not upstream of the DoD gate (#38) by design:** " + ", ".join(t(n) for n in [int(x.split()[0][1:]) for x in next(c for c in checks if c['id'] == 'V30')['details']]) + ".",
          "8. **`issues.py create --apply` is destructive** (DEC-10): it rewrites every issue body from stale tuples. Do not run it.", ""]

    L += ["## 2. Inventory (observed)", "",
          f"{len(raw)} issues ({n_umb} umbrellas, {len(raw) - n_umb} atomic), {sum(r['state'] == 'CLOSED' for r in raw.values())} closed; "
          f"{len(prs)} PRs (" + ", ".join(f"{v} {k.lower()}" for k, v in sorted(pr_states.items())) + (f"; open: {', '.join(open_prs)}" if open_prs else "") + "). "
          f"Milestones: {len(milestones)}. Label families: {', '.join(f'`{f}`' for f in label_families)}. "
          "Native sub-issue and `blocked_by` agreement with issue bodies: see checks V11 and V20.", "",
          "| # | Title | GitHub | Derived | D | I | Size |", "|---|---|---|---|---|---|---|"]
    for n in sorted(raw):
        L.append(f"| {n} | {re.sub(r'^\[[^\]]+\]\s*', '', raw[n]['title'])[:60]} | {raw[n]['state'].lower()} | `{state[n]}` | {C[n]['difficulty']} | {C[n]['impact']} | {(inv[n]['size'] or '').replace('size:', '')} |")
    L += ["", "## 3. Classification (inferred, unapproved)", "",
          "Difficulty × Impact over atomic issues (umbrellas excluded). Cells list issue numbers.", "",
          "| | I1 | I2 | I3 | I4 | I5 |", "|---|---:|---:|---:|---:|---:|"]
    for d, row in matrix.items():
        L.append(f"| **{d}** | " + " | ".join((f"{len(v)} ({', '.join(map(str, v))})" if v else "0") for v in row.values()) + " |")
    d4i4 = matrix["D4"]["I4"]
    L += ["", f"Reading: work concentrates in D4×I4, the runtime/offload core ({len(d4i4)} issues: {', '.join('#' + str(n) for n in d4i4)}; {sum(state[n] != 'completed' for n in d4i4)} unfinished). I5 is reserved for the four issues whose output is the PoC's scientific answer (#30, #34, #35, #38). "
          "No priority was assigned; the repo has no priority signal and priority must not be derived from D/I.", "",
          "Multi-type issues recommended for decomposition: " + ", ".join(f"{t(n)}: {C[n]['decomposition_recommended']}" for n in pf["insufficient_decomposition"]) + "", ""]

    L += ["## 4. Ownership hierarchy", "",
          f"`portfolio → {n_umb} umbrellas (≙ spec §9 phases) → {len(raw) - n_umb} atomic issues`. No intermediate level is needed. "
          f"Orphans: {sum(f['kind'] == 'orphan_atomic_issue' for f in hier_findings)}; ownership cycles: check V10 → {next(c for c in checks if c['id'] == 'V10')['status']}; "
          f"declared vs native parents: check V11 → {next(c for c in checks if c['id'] == 'V11')['status']}.", ""]
    for f in hier_findings:
        L.append(f"- `{f['kind']}` on #{f['issue']}: " + json.dumps({k: v for k, v in f.items() if k not in ('kind', 'issue')}, ensure_ascii=False))
    L += ["", "Scope gaps and ownership issues:", ""]
    for gp in gaps:
        L.append(f"- **{gp['kind']}** ({'#' + str(gp['umbrella']) if gp['umbrella'] else 'cross-epic'}, confidence {gp['confidence']}): {gp['detail']} _Evidence: {gp['evidence']}_")

    L += ["", "## 5. Dependency graph", "",
          f"Native `blocks` edges: {pf['native_blocks_count']}; DAG check V25 → **{next(c for c in checks if c['id'] == 'V25')['status']}**. "
          f"Adding proposed edges → **{next(c for c in checks if c['id'] == 'V26')['status']}** (cycle #17 ↔ #49, see DEC-06).", "",
          "Proposed typed edges (none synced; `blocks` candidates need approval):", "",
          "| Edge | Relationship | Strength | Explicit | Rationale |", "|---|---|---|---|---|"]
    for e in rel["edges"]:
        L.append(f"| {e['id']} | #{e['source']} **{e['type']}** #{e['target']} | {e['evidence_strength']} | {'yes' if e['explicit'] else 'no'} | {e['rationale']} |")
    L += ["", "Assessments of existing native edges (no change proposed without approval):", ""]
    for a in rel["native_edge_assessments"]:
        L.append(f"- #{a['source']} blocks #{a['target']}: **{a['assessment']}** — {a['rationale']} → {a['recommendation']}")

    L += ["", "## 6. Cross-epic relationships", "",
          "Blocking edges between epics (native): " + ", ".join(f"{k}: {v}" for k, v in epic_matrix.items()) + ".", "",
          "| Source | Target | Relationship | Category | Blocking? | Native? | Confidence |", "|---|---|---|---|---|---|---|"]
    for c in cross:
        L.append(f"| #{c['source']} (#{c['source_epic']}) | #{c['target']} (#{c['target_epic']}) | {c['relationship']}{' — ' + c['assessment'] if c.get('assessment') else ''} | {c['category']} | {'yes' if c['blocking'] else 'no'} | {'yes' if c['native'] else 'no'} | {c['confidence']} |")

    L += ["", "## 7. Execution readiness (derived)", "",
          "A predecessor counts as satisfied only when its derived state is `completed`. The GitHub view, where closed counts as satisfied, is also recorded per issue in `execution_readiness.json`.", ""]
    for s, ns in pf["state_distribution"].items():
        L.append(f"- **{s}** ({len(ns)}): " + ", ".join(f"#{n}" for n in ns))
    L += ["", "Why each non-blocked unfinished issue is where it is:", ""]
    for r in readiness:
        if r["derived_state"] not in ("blocked", "completed") and not inv[r["number"]]["is_umbrella"]:
            L.append(f"- {t(r['number'])} → `{r['derived_state']}`: " + " · ".join(r["reasons"]))

    cp = pf["critical_path"]
    L += ["", "## 8. Portfolio analysis (derived)", "",
          f"**Critical path** (~{cp['length_days']} days by size labels, serial): " + " → ".join(f"#{n}" for n in cp["path"]), "",
          "**Bottlenecks** (transitive dependents):", ""]
    for b in pf["bottlenecks"]:
        L.append(f"- {t(b['issue'])}: {b['transitive_dependents']} transitive / {b['direct_dependents']} direct, `{b['derived_state']}`, {b['difficulty']}/{b['impact']}")
    L += ["", "**Parallel waves** of unfinished work (native edges): " + " | ".join(f"W{w['wave']}: " + ", ".join(f"#{n}" for n in w['issues']) for w in pf["parallel_waves"]), "",
          f"**High-difficulty unfinished (D4/D5):** {pf['high_difficulty_unfinished']['count']} issues. **External dependencies:** " + ", ".join(f"#{n}" for n in pf["external_dependencies"]) + ".", "",
          "**Per epic:**", "", "| Epic | Derived | Children | Closed (GitHub) | Completed (evidence) | Remaining ~days |", "|---|---|---:|---:|---:|---:|"]
    for e in pf["per_epic"]:
        L.append(f"| {t(e['epic'])} | `{e['derived_state']}` | {e['children']} | {e['closed_on_github']} | {e['completed']} | {e['remaining_days']} |")
    L += ["", "**Recommended next actions** (critical-path ordering, not priority):", "",
          "1. Finish #13's real-Docker failure-path validation (partial cluster, timeout, restart). It is the head of the critical path and unblocks #16, #17, #19 and #28.",
          "2. Start #52 (split-timing spike) in parallel; it is ready once #9's evidence counts, and its outcome can invalidate the whole-file eligibility design.",
          "3. #51 (arm64) is ready and independent of everything else.",
          "4. Format `main` once with scalafmt so builds stop rewriting sources (O12); then CI (#17) can enforce formatting.", ""]

    L += ["## 9. Validation", "", "| Check | Severity | Status | Title |", "|---|---|---|---|"]
    for c in checks:
        L.append(f"| {c['id']} | {c['severity']} | {'✅' if c['status'] == 'pass' else '❌'} {c['status']} | {c['title']} |")
    L += ["", "Details for each check are in `validation_report.json`.", ""]

    kinds = defaultdict(int)
    for x in sync_plan["executable_actions"]:
        kinds[x["kind"]] += 1
    L += ["## 10. Synchronization plan", "",
          "Executable actions (approved decisions only; additive): " + ", ".join(f"{k}={v}" for k, v in sorted(kinds.items())) + ".",
          "Apply with `python3 portfolio/sync_github.py --apply`. It previews by default, re-reads live GitHub state, skips work already done, aborts before any write on conflicts or cycles, and logs to `portfolio/sync_log/`.", "",
          f"- Edges excluded from sync: {len(sync_plan['excluded_from_sync'])} (non-blocking types, inferred or not approved). They stay in the manifests only.",
          "- Never automated: label/relationship removal, parent replacement, rewriting issue bodies, reopen/close.",
          "- Execution state is **not** synced as labels: it is a projection that would go stale between recomputations.", "",
          "## 11. Decisions", "", "| Id | Status | Chosen | Rationale |", "|---|---|---|---|"]
    for d in dec["decisions"]:
        L.append(f"| {d['id']} | {d['status']} | {d.get('chosen', '—')} | {d.get('rationale', d['topic'])} |")
    L.append("")
    L.append("Decided by: " + ", ".join(sorted({d.get('decided_by', 'pending') for d in dec['decisions']})) + ".")
    L += ["", "## 12. Agentic tracking model", "",
          "See `portfolio/README.md`. Agents read `out/*.json`, cite edge/observation ids (`R..`, `O..`, `V..`), and write only proposals. Decisions change only through `model/decisions.json`.", ""]
    (ROOT / "out" / "audit_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
