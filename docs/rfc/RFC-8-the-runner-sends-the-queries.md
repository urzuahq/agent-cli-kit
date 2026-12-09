---
Stable-Id: 01M9A0XN7TZX3YBJW2TEHCHA1Y
Status: Accepted
Date: 2026-12-08
Accepted-on: 2026-12-08
Author: beauwilliams
Deciders: beauwilliams
---
# 8 — The runner sends the queries

## Summary

A command whose `describe` entry lists `queries` (RFC-7 §9) answers a query document on stdin. The
conformance runner (RFC-4 §8) gives every command an empty stdin, so it never sees a policy or
judge report, and a judge can pass it while a harness would refuse every answer it gives. This RFC
has the runner send each declared query once, check the answer against RFC-7's schemas and reader
rules, and send three requests a judge must refuse to read. Passing it becomes part of what
conformance to 1.2 means.

## Motivation

RFC-7 makes a harness fail closed: an answer it cannot read in full is a `refuse` for every path
(RFC-7 §2). A judge that echoes the wrong `base`, hashes other bytes or answers a path twice is
refused in every session, and nothing in a tool's CI says so unless the tool wrote its own test for
each rule. RFC-4 §8 settled that the kit checks what a schema cannot, by running the tool's own
safe commands. A judge's queries are safe commands (RFC-7 §5: the judge writes nothing), so the
same runner can check them.

`v1.2.0-rc.1` carries the four schemas out of draft and the `queries` key. Without this RFC the
final `v1.2.0` would graduate shapes that only each tool's own tests have checked.

## Proposal

### 1. Which commands

The runner does what RFC-4 §8 says for every safe command, as today: one run with the `example`
arguments, or none, and an empty stdin. A command whose `describe` entry carries `queries` then gets
the runs below, with the same arguments. A command that lists `queries` must declare
`stdin.format` `json` (RFC-4 §6); one that does not fails, and gets no query runs.

### 2. The documents it sends

Every document is a query (RFC-7 §3) with:

- `base`: the full commit id of `HEAD` in the directory the runner was started in. With no commit,
  the runner reports `not-run` with `error_kinds: ["environment"]`.
- `person`: null. With no person, a correct judge never answers `ask` (RFC-7 §1), so the runner
  sees `allow` or `refuse`, and either passes.
- `paths`: one path, the first regular file (mode 100644 or 100755) whose name is UTF-8 that `git ls-tree
  -r -z --full-tree HEAD` lists, which is byte order from the repository's root and ignores the
  work tree and the index, or the path given with `--query-path`. Symlinks and submodules are
  skipped, and so are names that are not UTF-8, which a JSON string cannot carry. For a `judge` query its `content` is the
  file's bytes in that commit, so the write judged is one that changes nothing. A judge that
  refuses the file for a limit of its own (RFC-7 §3) passes.
- the judge's own keys, when the caller gives them with `--query-keys`, a JSON object whose keys
  the runner adds to every document it sends, the three of §3 included. RFC-7 §3 lets a request
  carry a judge's own keys, such as garita's repository pins, and lets a judge refuse a request
  without one it requires. A pin names one repository on one machine, so `describe` cannot carry
  it; the tool's CI computes it and passes it here. The runner does not read the values. A key the
  query itself defines (`schema`, `query`, `base`, `person`, `paths`) or `conform_unknown_key` is a
  usage error, and so is anything other than a JSON object.

### 3. The runs

For each query in `queries`, one run with that query. For each run the runner checks RFC-4 §8 step
3 as for any run, then, unless `status` is `not-run`:

- the report validates against `policy-report.schema.json` or `judge-report.schema.json`;
- every reader rule of RFC-7 §2 that a schema cannot state holds: `policy.paths` or `verdict.bound`
  names exactly the path sent, once; a judge's `sha256` is the runner's own hash of the bytes it
  sent; `base` and `person` are the ones sent; `whom`, `why` and `reasons` are empty or not as the
  `kind` requires; and no path's own `kind` is stricter than the call's.

A `not-run` answer to a declared query passes with a warning, as a `not-run` does in RFC-4 §8, and
the `--require-run` flag fails a run where every declared query answered `not-run`. A query answered
past `not-run` counts as a command that got further than `not-run` (RFC-4 §8), so a tool whose only
safe command is a judge passes `--require-run` when its queries are exercised.

Then three requests a judge must refuse to read, each sent once with the first declared query, and
each answered `not-run`, and the first also with `usage` in `error_kinds` (RFC-7 §3 fixes `usage`
only for a query the command does not answer):

- the query the command does not list, when it lists only one;
- the same path twice (RFC-7 §3, strict in);
- a key no judge defines, `conform_unknown_key` (RFC-7 §3: a judge that does not define a key
  refuses the request).

A different answer to any of the three fails.

### 4. What the runner does not check

Whether a path should be `allow` or `refuse` is each judge's policy (RFC-7 §10). The runner never
sends a person or a write that changes a file, sends a judge's own keys only as `--query-keys`
gives them (§2), and runs nothing outside the tool's own repository, as RFC-4 §8 says. Whether a
judge may fill a missing pin from its working directory is the judge's own rule; the runner gives
no tool a reason to.

### 5. What conformance to 1.2 means

A tool that prints `contract_version` `"1.2"` conforms to 1.1 (RFC-4 §9) and, for each command that
lists `queries`, passes the runs above in its CI. A tool that lists no `queries` conforms to 1.2
exactly when it conforms to 1.1.

### 6. Release

The runner ships in `v1.2.0-rc.2`, and `--query-keys` in `v1.2.0-rc.3`. `v1.2.0` is tagged when
garita passes the runner against a candidate that carries both.
The needs finding is unaffected and waits for urzua (RFC-7 §9).

## Alternatives

- **Leave each judge to test itself.** That is RFC-4's "conformance is asserted" problem again,
  for the contract where a mistake refuses every write.
- **A fixture repository with a known policy.** It would test policy, which is each judge's own,
  and every tool would need the kit's fixture. A no-op write in the tool's own repository needs
  nothing.
- **Send a person.** Membership is the judge's and the forge's; the runner would need a login the
  tool's policy knows. `person: null` tests the shape without it.

## Open questions

None. `v1.2.0` waits for this runner (§6): the maintainer chose "wait: v1.2.0 after garita passes
rc.2" on decision 1482.

## Revisions

| Date | Change |
|---|---|
| 2026-12-08 | Draft. |
| 2026-12-08 | The maintainer answered the open question on decision 1482: "wait: v1.2.0 after garita passes rc.2" (§6). From the implementation's review: the path is chosen from the repository's root and skips names that are not UTF-8 (§2), and an exercised query satisfies `--require-run` (§3). |
| 2026-12-08 | Accepted by the maintainer with the status page's Accept button (task 1483). |
| 2026-12-08 | Amendment: `--query-keys` (§2, §4, §6). garita's judge requires its repository pins (RFC-7 §3) and answered every query from `v1.2.0-rc.2`'s runner `not-run`, so `--require-run` failed it. A pin is machine-specific, so the tool's CI passes it to the runner rather than `describe` or a default from the working directory. Ships in `v1.2.0-rc.3`. |

## References

- RFC-4 §8, the conformance runner; §9, what conformance to 1.1 means.
- RFC-7 §1 to §5, the verdict, reader rules, query and reports; §9, graduation and `queries`.
