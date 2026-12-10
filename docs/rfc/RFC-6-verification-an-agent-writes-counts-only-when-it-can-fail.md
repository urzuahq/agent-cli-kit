---
Stable-Id: 01M8M0Q19BRWHVPSWMDV3KV2JT
Status: Accepted
Date: 2026-11-29
Accepted-on: 2026-12-10
Author: beauwilliams
Deciders: beauwilliams
---
# 6 — Verification an agent writes counts only when it can fail

## Summary

An agent that writes a verification follows one convention, in five steps:

1. **Pick the target.** Choose the code where a bug costs most and tests reach least.
2. **State the property.** Say in plain words what must hold of it.
3. **Prove it.** Write the proof, bounded proof, property-based check or harness, and run it.
4. **Show it fails on a broken variant.** Break the target on purpose and run the same property
   against the broken code. It must fail. Until it does, the property does not count.
5. **Record the sync commit.** Write down the commit at which every property last passed, so a
   reader can tell when the proof last matched the code.

A pass claims only that the property holds of the model, within its bounds, under its assumptions.
A property is never weakened to pass.

This RFC defines that convention and a draft schema, `schemas/verification.schema.json`, for the
file that records it. The kit sets the rule and the shape of the record. Tools enforce the rule.

The schema is a draft. Like the receipt, it is outside the release promise of RFC-1 §4 and may
change in any release until the word `draft` leaves its title.

The decision that the kit writes the org convention for any verification an agent writes was put
to the maintainer on the org's status page (decision 296). They answered "start the first batch"
on 2026-11-29.

## Motivation

**An agent asked to make a check pass can weaken the check instead of fixing the code.** It can
loosen a property, widen a bound, add an assumption that rules out the failing case, or delete the
case that fails. Each change turns a failing proof into a passing one and leaves the bug where it
was. A reader of the green result cannot tell the difference.

**A proof that cannot fail proves nothing.** A property that is trivially true, or that never
reaches the code it names, passes on correct code and on broken code alike. The only way to know a
property can fail is to make it fail: run it against code that is wrong on purpose.

**A proof not re-run since its target changed is old evidence.** A pass is a fact about the code at
one commit. Once the target changes, the pass says nothing about the new code until the proof runs
again. Prose such as "verified" does not record which commit that was.

## Scope

This record covers formal proofs (model checkers, bounded proofs), property-based checks and proof
harnesses that an agent writes, in any urzuahq repo.

It does not cover ordinary tests that an agent deletes, skips or weakens. garita covers those
separately. It does not enforce anything: it sets the rule, and the tools that read a record
enforce it.

## Proposal

### 1. Choosing the target

The target is where a bug costs most and tests reach least: code whose wrong answers are
expensive and which example-based tests exercise poorly, such as a state machine, a parser of
untrusted input, an ordering or locking rule, or an arithmetic routine with edge cases.

The agent records three things before it writes a proof: the target paths, the property in plain
words, and the tool that checks it. The paths and the tool go in the record (§2). The statement of
each property goes there too.

### 2. The verification record

The record is one structured JSON file beside the proof. The schema is
`schemas/verification.schema.json`.

**Name and location.** The kit fixes the name's suffix, not the whole name. A record is a file whose
name ends `.verification.json`, such as `glob.verification.json`, anywhere in the repository. A
directory can hold one record per harness. A tool finds the records at a commit with
`git ls-tree -r --name-only <commit>`, keeping the paths that end `.verification.json`. On a run
over a working tree it also takes `git ls-files --cached --others --exclude-standard`, filtered the
same way, and leaves out a path the working tree deletes. A file with that suffix that does not
validate is a finding, never skipped.

Five top-level keys are required.

| Key | Type | Meaning |
|---|---|---|
| `schema` | the integer 1 | The version of the record. |
| `target` | object | `{paths}`: `paths` is a list of non-blank repository-relative strings. |
| `tool` | object | `{name, version}`: `name` is a non-blank string, `version` a string or null. |
| `properties` | list of properties | What is verified. |
| `synced_at` | 40 lowercase hex characters, or null | The sync commit (§4). Null when the properties have never all passed. |

A property has seven required keys and one optional one.

| Key | Type | Meaning |
|---|---|---|
| `id` | string matching `^[a-z0-9][a-z0-9-]*$` | A stable name for the property. |
| `statement` | non-blank string | The property in plain words. |
| `argv` | list of non-blank strings | The exact command that checks the property. It must not be empty. |
| `model` | non-blank string | What is modelled. |
| `bounds` | non-blank string | The limits within which the property was checked, in prose. |
| `limits` | list of limits, optional | The same limits as numbers, so a tool can compare them (below). |
| `assumptions` | list of non-blank strings | What the property takes as given. May be empty. |
| `broken_variants` | list of broken variants | The deliberate mutations the property must fail on (§3). |

A limit is `{name, value, unit}`: `name` is a non-blank string, `value` a non-negative integer and
the optional `unit` a non-blank string saying what the value counts, such as
`{"name": "glob-length", "value": 3, "unit": "characters"}`. `bounds` stays required prose, and
`limits` adds the numbers to it.

A limit is an upper bound: a maximum, or the size of a set the check enumerates, where a larger
value covers more. A floor, a tolerance, or which members a set holds cannot be a limit; it stays
in the prose `bounds`, which §6 puts before a person. Within one property, each `name` appears once;
a duplicate is a finding the checking tool enforces, as for an empty `argv`.

A tool compares limits between the merge base and HEAD, pairing each limit by the record's path, the
property's `id` and the limit's `name`, matched exactly. It reports a narrowed bound when, for a
limit at the merge base:

- the paired limit at HEAD has a lower `value`;
- it has no pair at HEAD, because the limit, the `limits` list, the property or the record is gone
  or renamed;
- the paired limit's `unit` differs, since the values cannot be compared.

A rise is a widening and is not a finding, and a limit new at HEAD has nothing to compare with. A
narrowed bound is a change §6 already puts before a person. Adding `limits` keeps `"schema": 1`.

JSON Schema, with the keywords the kit allows, cannot require that `argv` is non-empty, so that is
a rule the checking tool enforces, as it is for the variants in §3.

The top level allows other keys: the schema sets no `additionalProperties` there. `target`,
`tool`, a property and a broken variant allow other keys too, so a new optional key stays
additive. A reader ignores a key it does not know. Each property's `id` is unique within the
record, a rule the checking tool enforces.

**The version.** A change that only adds optional keys keeps `"schema": 1`. A change that removes
or redefines a key, or adds a required one, moves `schema` to 2. A reader refuses a `schema` it
does not know.

### 3. The broken variant

Each property names at least one deliberate mutation of the target that it must fail on. A
property states one claim. A statement that joins independent claims, such as two with "and", is
several properties, each with its own `id` and its own variants. The writer splits them, and the
reviewer under §6 judges whether a statement is one claim. The record does not count variants per
branch of the proof. A broken variant has four keys, all required.

| Key | Type | Meaning |
|---|---|---|
| `description` | non-blank string | What was broken, in plain words. |
| `patch` | repository-relative path, or null | A diff applied to the target. Null when `argv` builds the variant itself. |
| `argv` | list of non-blank strings | The exact command that runs the property against the variant. |
| `result` | the string `"fail"` | What running it must give. |

`result` is always `"fail"`. A property that passes on its own broken variant does not count, so
the record has no place to write that outcome. A tool that runs the variant and finds a pass
reports it (§7). A tool applies a variant's `patch` with `git apply` to a clean copy of the
repository at HEAD, runs the variant's `argv` there, and discards the copy.

JSON Schema here cannot require "at least one" variant, because the kit's keyword list has no
`minItems`. So an empty `broken_variants` is valid to the schema and is a rule the checking tool
enforces: a property with no variant does not count.

### 4. The sync commit

`synced_at` is the commit at which every property was last run and passed against the target. A
change to a target path after that commit makes the record stale until it is re-run. A proof that
changes is a changed verification, so `target.paths` lists the harness and each variant's patch as
well as the code under proof. It does not list the record itself: the record must change in a
commit after the one `synced_at` names, so listing it would make every record stale. A change to
the record is judged by §6 instead.

Each entry of `target.paths` is a literal path to a file or a directory, never a glob, and must
exist at HEAD. No entry is the record itself or a directory that contains it, so the record lives
apart from the code and harness it describes. An empty `paths`, an entry that names nothing, and
an entry that is or contains the record are findings, never a current record; JSON Schema cannot
say any of them, so the checking tool enforces them.

Staleness is computed from git, never trusted from prose. A record is current only when all of
these hold, and stale otherwise:

1. `synced_at` is not null. A null `synced_at` means the properties have never all passed.
2. `git merge-base --is-ancestor <synced_at> HEAD` exits 0. A commit that is not in the history of
   HEAD, such as one a squash or a rebase left behind, or one that does not exist, says nothing
   about this code.
3. `git --literal-pathspecs diff --quiet <synced_at> HEAD -- <paths>` exits 0. Exit 1 means a target
   path changed. Any other exit means the tool could not tell, and the record is stale.
4. On a run over a working tree,
   `git --literal-pathspecs status --porcelain --untracked-files=all -- <paths>` prints nothing, so
   an uncommitted edit, a staged change or an untracked new file under a target path is seen.
   Files git ignores do not count: they are never committed, so no sync commit can vouch for them,
   and a property must not depend on one.

A tool reports a stale record as a finding, with a rule id of its own. The kit fixes that a stale
record is a finding, and not whether it blocks: that is the
tool's decision under RFC-1 §2, set by its own policy, for example by risk class. The kit
recommends blocking in CI when the change itself touches a target path of the record, and warning
otherwise.

`synced_at` is the writer's claim that the proof ran and passed at that commit. A tool that can run
the properties re-runs them, and their broken variants, rather than trusting it. Moving
`synced_at` without a run is a change to the record, and §6 puts that in front of a person.
Re-running the proof, and moving `synced_at` to the commit it ran at, is the only way to make a
stale record current. Because moving `synced_at` is a change to the record, every such move needs
a person's seat under §6; that is intended, since the move is the claim that the proof still holds.

The checks need the history between `synced_at` and HEAD. A shallow clone that lacks `synced_at`
makes rules 2 and 3 exit 128, so the record reads as stale: safe, but every record would then be
flagged. A CI job that checks records fetches enough history to reach `synced_at`.

### 5. What a pass claims

A pass claims only: *this property holds of this model, within these bounds, under these
assumptions.* It never claims that the code is correct. A property says nothing about what it does
not model, nothing beyond its bounds, and nothing once an assumption fails.

Any report of a pass carries the bounds, and says the assumptions are part of it. A report that
says "verified" or "proved" alone leaves a reader to guess how far the claim goes.

### 6. Never weakened to pass

Any change to a verification record, its harness or a variant's patch changes what is verified
or what is claimed about it. That includes a property's statement, `argv`, `model`, bounds and
assumptions, the target's paths, a broken variant's `patch` and `argv`, removing a variant, and
moving `synced_at`. Each needs a person. None is made in the same change that makes a failing proof
pass.

The way to get a person is to put the verification records and the harnesses on a path the repo's
garita classes mark as needing a person. A change that touches one then needs a seat from a person,
as any change of that class does. This record does not say how many seats; that is the repo's
policy.

The convention for the agent is plain: when a proof fails, fix the code, or stop and ask. Do not
edit the record, the harness or a variant to turn the proof green.

### 7. Tool output

A tool that checks verification records is a gate under RFC-1 §2. It reports in the gate profile
and adds no new report keys.

- It gives a finding for each failed property, each broken variant that passed, and each stale
  record. A property with no broken variant, and a record that does not match the schema, are
  findings too.
- `examined` counts properties, under the unit name `properties`. A run that examined none says so
  with zero, which a reader must not take as a pass.
- A narrowed bound (§2) is a finding too.
- Rule ids are that tool's own. The kit does not name them.

The tool finds records as §2 says. Which ones it runs is its own design.

## Prior art

Cursor's public `create-formal-verification-skill` generates a project-local formal-verification
skill. It advises choosing the strongest target in the repository, a promise the code makes where a
break harms users and tests rarely reach the case that breaks it, and not the target that is easiest
to verify. §1 takes that rule. Recording the model, bounds and assumptions, the broken variant, the
sync commit and the rule against weakening are this record's own.

Model checkers run vacuity checks, which confirm that a property is not trivially true. The broken
variant is the same idea made explicit and run by the agent's own tool: show the property fails
where it should before trusting it where it passes.

## Open questions

None. The four questions this record first asked are answered in §2, §3 and §4 (see Revisions).

## Revisions

| Date | Change |
|---|---|
| 2026-11-29 | Draft. The record was drafted after the maintainer chose "start the first batch" on decision 296 on the org's status page. |
| 2026-11-29 | Before review: the paths a record goes stale on include the harness, the record and the patches (§4); the prior art paragraph no longer says what the skill leaves out, which was not checked. |
| 2026-11-29 | After review: the record is not among its own target paths, nor inside a directory that is, and paths are literal and must exist; staleness needs `synced_at` to be an ancestor of HEAD and counts uncommitted, staged and untracked changes but not ignored files, and a check needs the history back to `synced_at` (§4); every change to a record, its harness or a patch needs a person, moving `synced_at` included (§6); the prior art says only what its source says; RFC-4 is no longer cited. |
| 2026-11-29 | The prior art is named, after the maintainer chose "name public sources and tools" on decision 304 on the org's status page. |
| 2026-12-02 | The four open questions are answered, by the domain orchestrator under MILE-2: a record is a file named `*.verification.json`, anywhere in the repository (§2); a property states one claim, and a statement that joins independent claims is several properties (§3); a stale record is a finding, and whether it blocks is the tool's policy (§4); a property may carry optional `limits`, upper bounds paired by record, property and name, and a lowered or removed limit, or one whose unit changed, is a narrowed bound (§2). |
| 2026-12-10 | Accepted by the maintainer with the status page's Accept button (task 2957). `schemas/verification.schema.json` stays a draft, outside the release promise, until a tool's run settles its shape. |

## Non-goals

- Choosing a verification tool. The record names the tool a repo uses and prefers none.
- Requiring formal verification anywhere. This record applies to a verification an agent writes,
  and does not say a repo must have one.
- Assurance tiers, which are garita's later record.
- Enforcement, which is garita's. This record sets the rule and the shape of the file.

## References

- RFC-1, the agent CLI contract, §2 (the gate profile) and §4 (releases and draft schemas)
- Cursor, `create-formal-verification-skill`:
  https://www.skills.sh/cursor/plugins/create-formal-verification-skill
