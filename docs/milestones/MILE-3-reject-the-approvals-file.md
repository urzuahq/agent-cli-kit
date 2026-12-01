---
Stable-Id: 01M8STQN524EX9C2NS7Z9W6TR4
Status: Done
Date: 2026-12-01
Author: beauwilliams
Blocked-on: —
Implements: RFC-5
---
# 3 — Reject the approvals file

## What

Reject RFC-5, remove the draft approvals schema and its examples, and close MILE-1 as WontDo.

## Why

garita reads the approvals GitHub computes, and urzua reports which group a change still needs
(decisions 784 and 643 on the org's status page), so no tool reads an approvals file. The
maintainer approved the org plan and the rejection (decision 702) in the org's central thread on
2026-12-01: "in terms of the plan, I think everything looks good ... the approvals file get rid of it project [reject] it. Yeah, I'm happy with the direction of everything."

## Done means

- RFC-5 has Status `Rejected` and a revision row quoting the maintainer. — evidence: spec:docs/rfc/RFC-5-the-approvals-file.md
- MILE-1 has Status `WontDo`. — evidence: spec:docs/milestones/MILE-1-settle-the-approvals-file-s-open-questions.md
- `schemas/approvals.schema.json` and the `approvals.*` examples are gone, the README no longer lists them, and `make check` passes. — waived: process-outcome -- a removal has no path to cite; the pull request's diff and its CI run show it
