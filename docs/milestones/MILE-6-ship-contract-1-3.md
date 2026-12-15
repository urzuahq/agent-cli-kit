---
Stable-Id: 01M9WZ3VF3KDKVAVPG47FAHG3J
Status: Planned
Date: 2026-12-15
Author: beauwilliams
Priority: P1
Target: 2026-12-29
Estimate: 1 day
Implements: RFC-9
Blocked-on: urzua vendoring `v1.3.0-rc.1` and declaring `cannot_run` on its hooks (its ADR-114); no consumer vendors a 1.3 candidate yet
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

- urzua vendors `v1.3.0-rc.1`, declares `cannot_run` on its hook commands, and passes `scripts/conform.py --require-run` against it in its CI.
- garita passes the runner against `v1.3.0-rc.1`, or the release notes say why it stays on 1.2.
- `v1.3.0` is tagged on the candidate's commit, or on the next candidate's if a consumer finds a fault, by the scope's release domain.
- `README.md` names `v1.3.0` as the current release.
