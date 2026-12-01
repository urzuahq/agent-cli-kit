---
Stable-Id: 01M8RCV8WF4YRJ4NN5256MX6QN
Status: Planned
Date: 2026-12-01
Author: beauwilliams
Blocked-on: —
Implements: RFC-6
---
# 2 — Settle the verification record's open questions

## What

Answer the four questions RFC-6 leaves open: the verification record's name and location, how
many broken variants a property needs, whether a stale record warns or blocks, and whether
`bounds` becomes structured.

## Why

RFC-6 merged as a Draft with these questions open. garita enforces the record, and the first
proof pilot needs settled answers to write records a tool can find and judge.

## Done means

- RFC-6 says whether the kit fixes the record's file name and location, and the open question on it is removed.
- RFC-6 says how many broken variants a property needs, and the open question on it is removed.
- RFC-6 says whether a stale record warns or blocks, and the open question on it is removed.
- RFC-6 says whether `bounds` is structured; if it is, `schemas/verification.schema.json` and its examples carry the structure and `make check` passes.
