---
Stable-Id: 01M8STQNKWMAFD1012TFFDDXFS
Status: Done
Date: 2026-12-01
Author: beauwilliams
Blocked-on: —
Implements: RFC-7
---
# 4 — Draft the harness contracts RFC

## What

One Draft RFC, with draft schemas and examples, for three contracts: the `needs:{group}` finding
a gate emits when a change still needs a group's approval, the input and output of a garita
adapter and the judge's verdict, and the hook-facing profile a harness relies on.

## Why

The org plan puts one verdict in garita, called by CI, pre-commit and the harness through
adapters, with GitHub as the ledger (decisions 784 and 785 on the org's status page). Those
callers need one shape to read. The maintainer approved the plan in the org's central thread on
2026-12-01: "in terms of the plan, I think everything looks good ... the approvals file get rid of it project [reject] it. Yeah, I'm happy with the direction of everything."

## Done means

- A Draft RFC under `docs/rfc/` defines the `needs:{group}` finding, the adapter's input and output (or states why the kit leaves the input to each tool), the judge's verdict and the hook-facing profile. — evidence: spec:docs/rfc/RFC-7-the-harness-contracts-verdict-queries-and-the-needs-finding.md
- Each contract has a draft schema under `schemas/` with valid and invalid examples under `examples/`, and `make check` passes. — evidence: code:schemas/verdict.schema.json
- garita and urzua have each answered whether the shapes meet their needs, and the RFC's revision rows record the answers. — evidence: spec:docs/rfc/RFC-7-the-harness-contracts-verdict-queries-and-the-needs-finding.md
