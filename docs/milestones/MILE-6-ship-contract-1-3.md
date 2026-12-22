---
Stable-Id: 01M9WZ3VF3KDKVAVPG47FAHG3J
Status: Done
Date: 2026-12-15
Author: beauwilliams
Priority: P1
Target: 2026-12-29
Estimate: 1 day
Implements: RFC-9
Blocked-on: —
---
# 6 — Ship contract 1.3

## What

Turn `v1.3.0-rc.1` into `v1.3.0`: the `cannot_run` key on a hook command that RFC-9 added, in a
release that a consumer has passed.

## Why

RFC-9 was accepted on 2026-12-09 and its schema change shipped in `v1.3.0-rc.1`, but no tool has
run against it: urzua vendors `v1.1.0` and garita `v1.2.0-rc.3`. A candidate with no consumer is
untested, and urzua's ADR-114 waits on the final tag to declare `report` on its hooks.

## Done means

- The release candidate is the last `v1.3.0-rc.N` cut: `v1.3.0-rc.1` unless a consumer finds a fault that needs another. — waived: process-outcome -- no consumer found a contract fault, so `v1.3.0-rc.1` was the only candidate; a tag is not a path here
- urzua vendors the release candidate, declares `cannot_run` on its hook commands, and passes `scripts/conform.py --require-run` against it in its CI. — waived: process-outcome -- urzua#897 and urzua#899 vendored and declared it, and urzua#900's required CI ran the runner with `--require-run` at 6252d39 (11 commands exercised, no error); the pass lives in another repository's CI
- urzua's own tests show each installed hook script, with the binary taken away, printing the `not-run` report and acting as its declared `cannot_run` says (RFC-9; the runner does not run hooks, RFC-4 §8). — waived: process-outcome -- urzua#901 and urzua#911 cover the pre-commit, pre-push and edit hooks with the binary missing; the tests live in another repository. The post-command and session-start hooks cannot stop an action, and by urzua's account the question and answer hooks run no check, so they keep their own text or say nothing (RFC-9 §1)
- garita passes the runner against the release candidate, or the release notes say why it stays on 1.2. — waived: process-outcome -- garita main at 4d320ef passed the runner at 6252d39 with the 1.3 schemas and `--require-run` (exit 0, both queries exercised), in a local run on 2026-12-22; garita's CI still pins `v1.2.0-rc.3`
- `v1.3.0` is tagged on the release candidate's commit by the scope's release domain. — waived: process-outcome -- `v1.3.0` resolves to 6252d39, the commit of `v1.3.0-rc.1`; a tag is not a path here
- `README.md` names `v1.3.0` as the current release, and its vendoring example uses `v1.3.0`. — evidence: code:README.md
