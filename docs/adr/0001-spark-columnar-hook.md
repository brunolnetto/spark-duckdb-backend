# ADR-0001: Spark columnar planning hook

- **Status:** Proposed — requires execution evidence from spike #9.
- **Date:** 2026-11-30

## Context

The first offload candidate is a complete `Project? -> Filter? -> FileSourceScan Parquet` subplan. Spark 4.1.4 exposes `SparkSessionExtensions.injectColumnar`, which installs a `ColumnarRule` with two phases.

## Options

1. `preColumnarTransitions`: replace a supported row-oriented scan/subplan before Spark inserts row/columnar transitions.
2. `postColumnarTransitions`: inspect or replace already inserted transitions, or perform columnar cleanup.
3. Both phases: use the first for eligibility/replacement and the second only for a narrowly justified transition adjustment.

## Provisional direction

Prefer `preColumnarTransitions` as the candidate replacement point because Spark documents it as the phase where columnar implementations replace plan nodes before transitions are inserted. Do not implement the production replacement until the probe confirms node shape and behavior with AQE and whole-stage codegen on/off.

The probe registers identity rules in both phases and records the visible plan. It also registers a `SparkPlugin` to observe driver/executor lifecycle separately; plugin lifecycle is not a substitute for SQL planning hooks.

## Consequences and unresolved evidence

- `ColumnarRule` is an unstable/experimental Spark extension API; version pinning and a focused compatibility test are required.
- The production rule must return the original plan when eligibility is uncertain.
- The probe has not yet been executed in the container or on a real cluster; no hook ordering or AQE behavior is claimed as empirically verified.
