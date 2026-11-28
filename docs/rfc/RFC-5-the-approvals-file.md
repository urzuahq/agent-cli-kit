---
Stable-Id: 01M8J4W3YBY3QPT1WHAEV1965A
Status: Draft
Date: 2026-11-28
Author: beauwilliams
---
# 5 — The approvals file

## Summary

A CI workflow can ask the forge who opened a pull request, who pushed its head commit and who
approved it. A tool that judges the change cannot ask, because a tool never fetches (RFC-4). So the
workflow writes the answer to a file, and the tool reads the file. This RFC defines that file and
its schema, `schemas/approvals.schema.json`, so that urzua's CI gate and garita read the same one.

The file reports facts about one pull request at one head commit. It does not say whose approval
counts. That is each tool's policy.

The schema is a draft. Like the receipt, it is outside the release promise of RFC-1 §4 and may
change in any release until the word `draft` leaves its title.

The decision that the kit owns this schema, and that garita and urzua cite it, was put to the
maintainer as "Put the shared approvals-file schema to agent-cli-kit" (decision 5 on the org's
status page). They answered "yes" on 2026-11-28.

## Motivation

**urzua already reads such a file and calls it the actors file.** `actors.sh` in its gate action
writes `{"schema": 1, "pr_author": "alice", "head_sha": "<sha>", "approvers": ["bob"]}`, and
`urzua check --actors FILE` reads it. A reviewer's latest approving, changes-requesting or
dismissing review is the one that counts, and an approval is listed only when it was given on the
head commit. The reader requires `"schema": 1`, a `pr_author` that is a non-blank string or null,
and an `approvers` that is a list of non-blank strings, or null or absent. It ignores every other
key, and it does not read `head_sha`.

**garita needs more than that file says.** It judges how many approvals a change has and from what
kind of account, and it compares accounts by identity. For that it needs the account that pushed
the head commit, a stable id beside each login, the forge's own account type for each approver,
and the commit each approval was given on. A login can be renamed and then reused by someone else,
so a login alone is not an identity.

**Two private formats would drift.** Each tool would extend the file in its own way and a workflow
would have to write two files. One schema, owned here, lets one workflow step serve both.

## Proposal

### 1. What the file is

The file is an input to one run of one tool. A CI workflow writes it from the forge's API, one file
for each pull request and for one head commit. Nobody commits it, and a later run writes a new one.

It is JSON. Its name and location are the caller's to choose and the tool is told where it is
(open question 2 asks whether the kit should fix them).

### 2. The keys

The file is one JSON object. Four keys are required, and they are the four urzua's writer prints
today.

| Key | Type | Meaning |
|---|---|---|
| `schema` | the integer 1 | The version of the file. |
| `pr_author` | login string, or null | The account that opened the pull request. |
| `head_sha` | 40 lowercase hex characters | The head commit of the pull request. |
| `approvers` | list of login strings | The logins whose latest review is an approval given on `head_sha`. |

Four more keys are optional. A writer that does not know a value leaves the key out, or writes
null where the type allows it.

| Key | Type | Meaning |
|---|---|---|
| `pr_author_id` | integer ≥ 0, or null | The forge's stable numeric id of the author. |
| `last_pusher` | login string, or null | The account that pushed the head commit. |
| `last_pusher_id` | integer ≥ 0, or null | The forge's stable numeric id of that account. |
| `approvals` | list of approval entries | Each approving reviewer, with what a reader needs to judge the approval. |

A login is a non-blank string. **Readers compare accounts by `id`**, never by login, wherever the
file carries an id; a login identifies an account only where the file has no id for it.

An entry of `approvals` has four keys, all required, and no others:

| Key | Type | Meaning |
|---|---|---|
| `login` | non-blank string | The reviewer's login. |
| `id` | integer ≥ 0 | The forge's stable numeric id of the reviewer. |
| `type` | non-blank string | The forge's own account type, copied as the API gives it. |
| `commit` | 40 lowercase hex characters | The commit the approval was given on. |

`type` is never inferred from a name. On GitHub the values are `User`, `Bot`, `Organization` and
`Mannequin`. The schema leaves the set open, because another forge has other types and GitHub may
add some. Whether a type counts is the reader's policy: garita counts only `User`.

The list holds approvals only and has no `state` field. Each reviewer appears once, with their
latest review, and is listed only when that latest review is an approval. A reviewer's latest
review is the latest of their approving, changes-requesting and dismissing reviews, as in urzua's
writer today. A review that only comments changes nothing. So a reviewer who later requested
changes, or whose approval was dismissed, is not listed. An approval given on an older commit is
listed with that commit, so a reader can see it is stale and need not be told.

The top level allows other keys: the schema sets no `additionalProperties` there, the same choice
the receipt makes, and urzua's reader ignores unknown keys. An entry of `approvals` is closed with
`additionalProperties: false`, so a misspelt key in an entry is an error and not a silent absence.

### 3. Rules for a writer

JSON Schema cannot state these, so they are rules for the workflow that writes the file.

- **`approvers` is unchanged in meaning.** When `approvals` is present, `approvers` equals the
  `login` of each entry whose `commit` equals `head_sha`, and nothing else. A reader that reads
  both keys and finds them disagree treats the file as unreadable.
- **Each reviewer appears once.** No login and no `id` is listed twice in `approvals`.
- **`head_sha` is the head commit the reviews were read against.** If the head moves between the
  reads, an approval's `commit` differs from `head_sha` and the approval counts as stale, never as
  current.
- **Logins and types are written as the API gives them.** A writer does not trim, lower-case or
  guess.

### 4. What the file does not say

**Who counts is each tool's own policy.** The file reports facts. Whether the author may approve,
whether the pusher may approve, whether a bot counts, and how many approvals a change needs are
decisions of the tool that reads it. An entry in `approvals` grants one seat toward the approvals
the reader's policy requires, and nothing more.

Two things are left out on purpose. The person a change was requested by is not in the file:
garita reads that from a git trailer. The class of a change and the number of seats it needs are
not in the file either: both come from the base policy the reader has already loaded.

Identity is the forge account, its `id` and its login, and never a person in chat or a name a
commit message gives.

### 5. Staleness and revocation

An approval goes stale on any new push, because its `commit` no longer equals `head_sha`. A reader
refuses to count it.

Revocation needs no field. A reviewer is listed only when their latest review is an approval, so a
changes-requested review or a dismissal removes them from `approvals` and from `approvers`.

A reader refuses a file whose `head_sha` is not the commit it is judging. garita does so. A file
written for an earlier head is old evidence about a different change.

### 6. Trust

The file is as trustworthy as the workflow and the token that write it. A tool does not check the
forge, and cannot tell a file that came from the API from one a change wrote for itself. The
workflow that writes the file must be one the change under review cannot alter, which is the
host's setting and not something the schema can enforce.

A tool never fetches. A file that is missing, unreadable, not JSON, or of another `schema` is the
reader's could-not-run and never a pass. urzua already behaves so: `urzua check --actors` on such a
file exits 2 with a `not-run` report, because a run told who made a change and unable to read it
must not pass as if it had not been told. A tool that was given the file and has no rule that reads
it says so, as urzua does with a warning notice, and does not ignore it silently.

### 7. Migration

**urzua changes by addition only.** The file stays `"schema": 1`, and what urzua's writer prints
today is valid as it is: the four required keys are those it prints.

- urzua's reader ignores unknown keys, so it reads a file with every key in §2 unchanged.
- Comparing accounts by `id` is a later, additive change to urzua's reader. That change is urzua's
  to make. The kit only defines the keys.
- urzua's writer, `actors.sh`, can add the new keys from the API responses it already reads: the
  pull request's `user.id`, a review's `user.id` and `user.type`, and a review's `commit_id`.
- garita reads the file with its own reader, and refuses a file whose `head_sha` is not the commit
  it judges.

The one value `actors.sh` does not read today is who pushed the head commit. It is an open
question below.

## Open questions

1. **The `type` values.** This RFC names `User`, `Bot`, `Organization` and `Mannequin` for GitHub
   and leaves the schema open. Should the kit list a closed set instead, or a set for each forge?
2. **The file's name and location.** The caller chooses today. Should the kit name one, such as a
   fixed file name in the workflow's temporary directory, so that two tools in one workflow find
   the same file?
3. **`schema` 2.** The file stays at 1 while every change is additive. If a later field cannot be
   additive, `schema` goes to 2, and urzua's reader refuses it as it does today. Is that the rule,
   or should a field that cannot be additive wait for a new file?
4. **Dismissed reviews.** Revocation needs none, because a dismissed reviewer is simply not listed.
   Does any reader need to see that an approval was dismissed, or that changes were requested?
5. **Who pushed head.** `last_pusher` needs a field of the forge's API, and which one is not yet
   settled. The pull request response and the reviews response do not name a pusher. A commit's
   author and committer are not the pusher. The candidates are the `sender` of the triggering event
   when it is a push to the pull request, which is wrong for a run started by a label or a re-run,
   the `pusher` of a push event, and the repository events list, which keeps only recent events.
   Each may need another call or another event. Until one is chosen, a writer leaves `last_pusher`
   and `last_pusher_id` null or out, and garita's rules about the pusher cannot be judged.
6. **Signing or hashing.** Should the file carry a digest, or be signed, so that a reader can tell
   it was not changed after the workflow wrote it? It would not make the workflow itself more
   trustworthy, since the file is only as trustworthy as the workflow and token that write it
   (§6).

## Revisions

| Date | Change |
|---|---|
| 2026-11-28 | Draft. The maintainer was asked "Put the shared approvals-file schema to agent-cli-kit" (decision 5, on the org's status page) and answered "yes". The record builds on urzua's actors file, adds only optional keys, and takes garita's needs: stable ids, the forge's account type, and the commit of each approval. |

## Non-goals

- Saying whose approval counts, or how many a change needs. That is each tool's policy.
- Who requested a change, and the class or seat count of a change.
- Fetching. A tool reads the file and never calls the forge.
- Replacing urzua's `--actors` flag or the workflow step that writes the file. Both stay urzua's.

## References

- RFC-1, the agent CLI contract, §4: releases and draft schemas
- RFC-4, structured in and out: a tool declares its inputs and never fetches
- urzua `SPEC-3`, configuration: the actors file, and its `diff.decider-required` rule
- garita's draft RFC on approvals
