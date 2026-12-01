---
Stable-Id: 01M8J4W3YBY3QPT1WHAEV1965A
Status: Rejected
Date: 2026-11-28
Author: beauwilliams
---
# 5 — The approvals file

## Summary

Rejected on 2026-12-01. garita reads the approvals GitHub computes, so no tool reads this file,
and its draft schema and examples are removed. The rest of this record is kept as written.

A CI workflow can ask the forge who opened a pull request, who pushed its head commit and who
approved it. A tool that judges the change does not call the forge itself: what it judges arrives
as declared input (RFC-4). So the workflow writes the answer to a file, and the tool reads the
file. This RFC defines that file and its schema, `schemas/approvals.schema.json`, so that urzua's
CI gate and garita read the same one.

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
head commit. The reader requires `"schema": 1`, a `pr_author` that is a non-blank string, null or
absent, and an `approvers` that is a list of non-blank strings, or null or absent. It also accepts
a file with no `head_sha`, so it reads some files this schema rejects; the schema requires both
keys, which urzua's writer always prints. It trims logins and
compares them without regard to case. It ignores every other key, and it does not read `head_sha`.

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

It is JSON. The workflow writes it outside the repository's checkout, for example under the
runner's temporary directory, and tells the tool where it is. A file inside the working tree could
have been committed by the change under review, so a reader refuses one; garita does so. The file's
name is the caller's to choose (open question 1).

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

An entry of `approvals` has four keys, all required:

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
review is the latest of their approving, changes-requesting and dismissing reviews, on any commit,
ordered by when it was submitted, as in urzua's writer today. A review that only comments changes
nothing. So a reviewer who later requested changes, or whose approval was dismissed, is not listed,
and since there is one latest review per reviewer, no login or id is listed twice. An approval
given on an older commit is listed with that commit, so a reader can see it is stale and need not
be told.

**Why approvals only.** urzua asked that changes-requesting and dismissing reviews be kept in the
list with their state, so the latest-review rule could be checked. garita asked for approvals only.
The list stays approvals only. A reader counts as seats the entries whose `commit` equals
`head_sha`, and an entry
that is not an approval would be one a reader must remember to skip, so a reader that forgot would
count a revoked approval. The latest-review rule is the writer's, and a file is no more checkable
than the workflow that writes it (§6). If a reader later needs every decisive review, an optional
`reviews` key with a `state` for each can be added at `"schema": 1` without changing what
`approvals` means. `type` stays the account type and never carries a review state.

The top level allows other keys: the schema sets no `additionalProperties` there, the same choice
the receipt makes, and urzua's reader ignores unknown keys. An entry of `approvals` allows other
keys too. A closed entry would make every new optional key, such as a reviewer's email, an error
for a reader still on an older copy of the schema, and so would not be additive. A reader ignores a
key it does not know, in an entry as at the top level.

**The version.** A change that only adds optional keys keeps `"schema": 1`. A change that removes or
redefines a key, or adds a required one, moves `schema` to 2. A reader refuses a `schema` it does
not know, as urzua's reader does today, so a move to 2 waits for a urzua release that reads it.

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
decisions of the tool that reads it. An entry in `approvals` whose `commit` equals `head_sha`
grants one seat toward the approvals the reader's policy requires, and nothing more; a stale entry
grants none (§5). A file with `approvers` and no `approvals` is valid,
and a reader that counts seats only from `approvals`, as garita does, finds none in it.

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

The file carries no signature and no digest. It is written and read in the same CI run, by a
workflow defined on the target branch, under a check the forge requires, so its trust is the
workflow's and the forge's, and a signature would add none. A reader that wants a record of what it
read keeps the digest itself: garita records the file's sha256 in its own receipt.

**The file proves authorship and approval, not who decided.** Where agents open pull requests under
the maintainer's own token, `pr_author` is always the maintainer. Numeric ids, `last_pusher` and the
commit of each approval do not change that. Only a separate identity for the agent would.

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
- urzua's writer, `actors.sh`, can add the new keys from the API responses it already reads, with
  no new call: the pull request's `user.id`, a review's `user.id` and `user.type`, and a review's
  `commit_id`. urzua has confirmed this.
- urzua's writer groups reviews by login today. Once it writes ids, it groups them by `id`, so a
  renamed account is still one reviewer and the rule in §3 that no login or id is listed twice
  holds.
- garita reads the file with its own reader, and refuses a file whose `head_sha` is not the commit
  it judges.

The one value `actors.sh` does not read today is who pushed the head commit, and it needs one new
call. Neither the pull request nor the commit names the pusher: a commit's author and committer
can be set by anyone. The source is the head repository's activity list for the head branch,
`GET /repos/{owner}/{repo}/activity?ref=refs/heads/{head_ref}`, where `{owner}/{repo}` is the pull
request's `head.repo.full_name`, so a fork's own repository is asked. The writer takes the entry
whose `after` equals `head_sha`, whatever its `activity_type`: an ordinary push, a force push and
the push that created the branch all move the head. The list is newest first and paged, so the
writer reads pages until it finds the entry or runs out. The entry's `actor` is an account object,
and its `actor.login` and `actor.id` are `last_pusher` and `last_pusher_id`. A writer that cannot
read the list, or finds no entry for `head_sha`, writes null and never a guess. The `sender` of a
`synchronize` event is not a source, not even as a fallback, since a later event changes it.
urzua checked the response on a live pull request on 2026-11-28, and its `actor` was an object
with `login` and `id`; open question 2 lists what is still untested.

## Open questions

1. **The file's name.** The file lives outside the checkout (§1) and the caller names it. Should
   the kit fix a name, such as one file name in the runner's temporary directory, so that two tools
   in one workflow find the same file? garita asks only that the runner's temporary directory be
   recommended, not required. urzua's gate action writes `actors.json` in its job's own output
   directory; garita reads it only if that directory is outside the checkout.
2. **The pusher source, tested.** §7 names the activity list as the source of `last_pusher`. A
   writer test should confirm it before garita relies on the field: a pull request from a fork, a
   head moved by a force push, a branch whose only push created it, and how long the forge keeps
   activity entries. Until then a writer may leave `last_pusher` and `last_pusher_id`
   null or out, and garita fails closed on its rules about the pusher.

## Revisions

| Date | Change |
|---|---|
| 2026-11-28 | Draft. The maintainer was asked "Put the shared approvals-file schema to agent-cli-kit" (decision 5, on the org's status page) and answered "yes". The record builds on urzua's actors file, adds only optional keys, and takes garita's needs: stable ids, the forge's account type, and the commit of each approval. |
| 2026-11-28 | garita answered revocation and signing: no field for either, and no digest in the file, since garita keeps the file's sha256 in its receipt (§6). The file is written outside the checkout, and a reader refuses one inside it (§1). |
| 2026-11-28 | garita confirmed `head_sha` and the writer rules. An `approvals` entry is open to other keys, so a new optional key stays additive, and the rule for moving to `schema` 2 is stated (§2). |
| 2026-11-28 | urzua confirmed its reader and writer as described, and that it needs no closed `type` set and no record of dismissed reviews, so both questions are closed. The trust section says the file proves authorship, not who decided (§6). |
| 2026-11-28 | urzua named the source of `last_pusher` (§7) and confirmed the writer rules. `approvals` stays approvals only, against urzua's request to keep other reviews with their state; the reason and the additive way to add them are in §2. |
| 2026-11-28 | After review: only an entry on `head_sha` is a seat (§2, §4); urzua's reader accepts a file without `pr_author` or `head_sha`; the pusher entry is matched on `after` whatever its activity type, across pages, from the head repository (§7). |
| 2026-12-01 | Rejected (decision 702 on the org's status page). The maintainer said in the org's central thread: "in terms of the plan, I think everything looks good ... the approvals file get rid of it project [reject] it. Yeah, I'm happy with the direction of everything." garita reads the approvals GitHub computes (decisions 643 and 784). `schemas/approvals.schema.json` and its examples are removed; MILE-3 records it. |

## Non-goals

- Saying whose approval counts, or how many a change needs. That is each tool's policy.
- Who requested a change, and the class or seat count of a change.
- Fetching. A tool reads the file and never calls the forge.
- Replacing urzua's `--actors` flag or the workflow step that writes the file. Both stay urzua's.

## References

- RFC-1, the agent CLI contract, §4: releases and draft schemas
- RFC-4, structured in and out: a tool declares its inputs
- urzua `SPEC-3`, configuration: the actors file, and its `diff.decider-required` rule
- garita's draft RFC on approvals
