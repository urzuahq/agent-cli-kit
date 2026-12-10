---
Stable-Id: 01M9A0XNMPKP18KRP9N8P9CG24
Status: Done
Date: 2026-12-08
Author: beauwilliams
Blocked-on: —
Implements: RFC-8
---
# 5 — Check the queries in the conformance runner

## What

`scripts/conform.py` sends each query a command lists in `queries`, checks the answer against
RFC-7's schemas and reader rules, and sends the three requests a judge must refuse, as RFC-8 says.

## Why

`v1.2.0-rc.1` takes the verdict, query and reports out of draft, but the runner gives every
command an empty stdin and never sees a policy or judge report (RFC-8 Motivation). `v1.2.0` should
mean garita passed one shared test in its own CI.

## Done means

- `scripts/conform.py` runs the query checks of RFC-8 §3 for a command that lists `queries`. — evidence: code:scripts/conform.py
- The fixture tool answers both queries, and `scripts/check_conform.sh` shows the runner fail it for each reader rule and each of the three refused requests broken on purpose. — evidence: test:scripts/check_conform.sh
- `make check` passes. — evidence: test:scripts/check.sh
- garita passes the runner against `v1.2.0-rc.3` in its CI. — waived: process-outcome -- garita's CI passed the runner against `v1.2.0-rc.3`, and `v1.2.0` was tagged at d58c5a9 on the maintainer's decision 2483; the pass lives in another repository's CI, not at a path here
