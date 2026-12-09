---
Stable-Id: 01M9E6ZFHD3B4M5G63M4Q175PM
Status: Accepted
Date: 2026-12-09
Accepted-on: 2026-12-09
Author: beauwilliams
Deciders: beauwilliams
---
# 9 — A hook that cannot run may report

## Summary

RFC-4 §5.1 makes every hook that cannot run its tool block, for every tool, with nothing to turn it
off. This RFC lets a tool choose, per hook command, between that and reporting: the hook shows the
`not-run` report and lets the action through. The choice is declared in `describe` as
`cannot_run`, `block` or `report`, defaults to `block`, and is fixed in the tool's release, so no
flag, variable or configuration key changes it at run time. It ships in contract version 1.3.

## Motivation

§5.1 rests on one view of a hook: it exists so that nothing happens unless the tool looked. The
org's tools now take another view for agent sessions. The maintainer chose a session that is
cooperative but fallible, steered rather than refused, with CI as the guarantee (decisions 1974 and
1977 on the org's status page). urzua's ADR-114 (Proposed) follows it: a hook that cannot run
reports instead of blocking. Under §5.1 as accepted, that makes urzua non-conforming to 1.1, and
the contract would mark the org's own chosen posture as a failure.

What §5.1 protects is still worth keeping: a harness or a person must be able to rely on what a
hook does when the tool is missing, and no switch at run time may quietly weaken it. A declared,
versioned property keeps that and allows both postures.

## Proposal

### 1. `cannot_run` in `describe`

An `exempt` command (RFC-4 §5) may carry `cannot_run`, `"block"` or `"report"`. Absent means
`block`. Only a command whose `protocol` names a hook the host consults before it acts, and whose
answer can stop the action (RFC-4 §5.1, "Which hooks"), carries it; on any other command it means
nothing, and the schema does not check which protocols those are, since the list of protocol words
is open.

### 2. What each value means

- **`block`** is RFC-4 §5.1 unchanged.
- **`report`**: when the hook could not get a verdict (§5.1, "When it applies"), it prints the
  `not-run` report in the host's format, where the host shows text, and lets the action through. For
  a git hook that is exit status 0 with the report on stdout or stderr. For an agent harness hook it
  is the host's answer that allows the action, with the report as the text the host shows.

A hook that ran and got a verdict is unaffected: `cannot_run` says nothing about what a tool does
with a verdict, which stays the tool's (RFC-4 §5.1, "Nothing turns this off", second half).

### 3. The hook script follows the declaration

When the tool's binary is missing, a hook script cannot ask `describe`. The script the tool
installs carries the same choice as the release that installed it, and prints the same `not-run`
literal RFC-4 §5 fixes in either case. A tool that changes `cannot_run` changes its installed
scripts in the same release.

### 4. Nothing changes it at run time

RFC-4 §5.1's "Nothing turns this off" now reads: no configuration key, flag or environment variable
changes what a hook does when it cannot run; `cannot_run` is part of the tool's release, read from
`describe`. A tool that wants to offer both postures ships two hook commands, each declared.

### 5. Readers

A harness or person that needs a hook to block reads `cannot_run` and refuses to rely on a hook
that reports, or runs the tool itself. A reader that finds no `cannot_run` assumes `block`, which
every 1.1 and 1.2 tool does.

### 6. What else stays

"A hook with nothing to govern" and "a hook that runs after the fact" (RFC-4 §5.1) are unchanged;
both already let the action through. The conformance runner runs no hooks (RFC-4 §8), so it does
not change. RFC-7's verdict is unaffected: a judge that answers is not a hook that could not run.

### 7. Contract and schema

`describe.schema.json` gains the optional `cannot_run` on a command, `{"enum": ["block",
"report"]}`, with a valid and an invalid example. It is a minor change: contract version 1.3, in a
release candidate first. A tool that prints `contract_version` `"1.3"` conforms to 1.2 except that a
hook declared `report` follows §2 in place of RFC-4 §5.1.

## Alternatives

- **Keep §5.1.** urzua stays non-conforming while it follows the maintainer's chosen posture, or
  reverses ADR-114 against that choice.
- **Remove the rule and leave each tool to say nothing.** A harness could no longer know what a hook
  does when the tool is missing.
- **A configuration key.** RFC-4 §5.1 rejected that so a repository's settings cannot quietly weaken
  a hook, and this RFC keeps the reason.

## Open questions

None.

## Revisions

| Date | Change |
|---|---|
| 2026-12-09 | Draft, asked for by central for urzua's ADR-114, which the maintainer will decide together with this RFC. |
| 2026-12-09 | Accepted by the maintainer with the status page's Accept button (task 2351), together with urzua's ADR-114 (its card 2348). The schema change of §7 follows in its own pull request and ships in `v1.3.0-rc.1`. |

## References

- RFC-4 §5 and §5.1, commands that speak a host's protocol; §8, the runner.
- RFC-7 §10, what stays each tool's.
