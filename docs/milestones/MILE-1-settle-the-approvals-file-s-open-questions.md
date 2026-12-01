---
Stable-Id: 01M8RCV87THHS3P34068SHXTKD
Status: Planned
Date: 2026-12-01
Author: beauwilliams
Blocked-on: a writer test of the `last_pusher` source, which urzua's writer owns
Implements: RFC-5
---
# 1 — Settle the approvals file's open questions

## What

Answer the two questions RFC-5 leaves open: whether the kit fixes the approvals file's name, and
whether the activity-list source of `last_pusher` holds in a writer test.

## Why

RFC-5 merged as a Draft with both questions open. Until the pusher source is tested, garita fails
closed on its rules about the pusher, and two tools in one workflow may look for the file under
different names.

## Done means

- RFC-5 says whether the kit fixes the file's name, and the open question on it is removed.
- RFC-5 cites a writer test against a live pull request that covers a fork, a force push, a branch whose only push created it and the activity list's retention, and the open question on the pusher source is removed.
- `schemas/approvals.schema.json` and its examples match whatever the answers change, and `make check` passes.
