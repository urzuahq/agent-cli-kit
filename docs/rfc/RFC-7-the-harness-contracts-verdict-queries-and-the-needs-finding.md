---
Stable-Id: 01M8V5YBNEJ1YSFW7W2QJJGRWJ
Status: Accepted
Date: 2026-12-02
Accepted-on: 2026-12-07
Author: beauwilliams
Deciders: beauwilliams
---
# 7 — The harness contracts: verdict, queries and the needs finding

## Summary

Before an agent writes a file, its harness asks a judge whether the write may happen, whether a
person must say yes first, or whether it is refused. The harness has to act on that answer without
knowing which tool gave it. This RFC defines what they exchange, in five draft schemas:

1. **The verdict** (`verdict.schema.json`): `allow`, `ask` or `refuse`, bound to each path and the
   sha256 of the bytes judged, with who may answer an `ask` and every reason for a `refuse`. It is
   an object a gate report carries, not a new profile.
2. **The query** (`query.schema.json`): one JSON document on stdin that asks either the policy
   query (which paths need a person) or the judge query (judge these proposed bytes).
3. **The two answers**: the policy report (`policy-report.schema.json`), one answer per path, and
   the judge report (`judge-report.schema.json`), one verdict for the whole call. Both are gate
   reports, so `ask` and `refuse` exit 1 with `blocking: true`.
4. **The needs finding** (`needs-finding.schema.json`): a finding that carries `needs: {group,
   logins, resolved_at}`, saying that a change needs a person in a group. A native tool such as
   urzua prints it; a judge recognises it by the key, whatever tool printed it.

Nothing a release has promised changes. The schemas are drafts, outside RFC-1 §4's promise, and
may change in any release until `draft` leaves their titles.

The org's plan puts one verdict in garita, called by CI, pre-commit and the harness, with native
tools behind adapters and GitHub as the approvals ledger. The maintainer approved it in the org's
central thread on 2026-12-01: "in terms of the plan, I think everything looks good ... Yeah, I'm
happy with the direction of everything." garita's RFC-13 §6 proposes the verdict, the adapter input
and the decider finding to this kit, and says they stay garita's extended contract until the kit
takes them. MILE-4 plans this record.

## Motivation

Three tools meet at one write. The harness hooks the agent's write tools. garita decides, from its
path policy and the checks it runs on the proposed bytes. urzua judges records, and from now on
only says which group must decide a gated change; it no longer checks who approved (decisions 643
and 784 on the org's status page).

Today each seam is described only in the tool that owns one side of it: garita's RFC-12 (the
policy query) and RFC-13 (the judge), and urzua's proposed `diff.decider-required` finding. The
harness, which is to move into a package of its own once garita's judge is wired in (decision
785), needs a shape it can read that does not depend on garita's internals or urzua's rule ids.
urzua's MILE-392 has the harness call both tools only through their JSON command lines; this RFC
is the JSON.

## Proposal

### 1. The verdict

`schemas/verdict.schema.json`, title `Verdict (draft)`.

```json
{
  "schema": 1,
  "kind": "ask",
  "bound": [
    { "path": "docs/adr/ADR-4-x.md",
      "sha256": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08" }
  ],
  "base": "5d41402abc4b2a76b9719d911017c592a3f0b2c1",
  "person": "alice",
  "whom": [ { "group": "deciders", "source": "urzua" } ],
  "why": [ { "rule": "urzua/diff.decider-required", "path": "docs/adr/ADR-4-x.md",
             "message": "ADR-4 Status Draft to Accepted needs the group deciders" } ],
  "reasons": []
}
```

| Key | Type | Meaning |
|---|---|---|
| `schema` | the integer 1 | The version of this object. |
| `kind` | `allow`, `ask` or `refuse` | What the caller does. Ordered `allow` < `ask` < `refuse`. |
| `bound` | list of `{path, sha256}` | What the verdict covers: each repository-relative path asked, with the sha256 (64 lowercase hex characters) of the full bytes the write would leave. The judge hashes the bytes it judged; it never copies a hash from the request. |
| `base` | full commit id | The `base` the request named (§3), echoed. |
| `person` | string or null | The forge login the request named, echoed. |
| `whom` | list of `{group, source}` | Each group a member of which must answer an `ask`. `group` is the tool's group id, or null for any person attached to the session. `source` names the tool or policy that asked, so two tools' groups of the same name never merge. |
| `why` | list of causes | What raised each `ask`. |
| `reasons` | list of causes | Every reason for a `refuse`, not the first. |

A cause is `{rule, path, message}`. `rule` is a stable id, written `<source>/<rule>` for a wrapped
tool's rule (RFC-3 §5). `path` is a string, or null when the cause is about the whole call, in
which case it counts against every path. `message` is shown and never parsed (RFC-4 §4). The kit
fixes no `rule` word: a reader shows rules and never branches on them.

**One verdict governs the whole call.** A write that touches several files is written whole or not
at all. A reader holding several verdicts acts on the strictest.

**An answer covers `bound` and nothing else.** Different bytes, another path, another base or
another person need a new call. A verdict is spent by the write it judged.

**`ask` names one person.** It means that `person`, and only `person`, may answer, as a member of
every group in `whom`. The judge checks membership; it returns `ask` only when `person` is not null
and is a member of every group named, at every commit it read. Otherwise the same cause is a
`refuse`.

### 2. A reader fails closed

A reader treats the whole call as `refuse`, for every path asked, when any of these holds:

- no answer within the reader's own ceiling, stdout that is not one JSON object, or an exit code
  other than 0 or 1;
- `status` `not-run`, a missing `verdict` (or `policy`), a `schema` other than 1, or a `kind` it
  does not know;
- the exit code or `blocking` disagreeing with `kind`: exit 0 and `blocking: false` exactly when
  `kind` is `allow`;
- `bound` (or `policy.paths`) not being exactly the paths asked, each once, or, for a judge, a
  `sha256` other than the one the reader computed itself from the bytes it sent;
- `person` or `base` other than the one sent;
- an `ask` with an empty `whom`, an empty `why`, a non-empty `reasons` or a null `person`; an
  `allow` with a non-empty `whom`, `why` or `reasons`; a `refuse` with an empty `reasons` or a
  non-empty `whom` or `why`. A policy entry's `ask` follows the same rules for `whom` and `person`;
- a path's own `kind` stricter than the call's.

Unknown keys are ignored (RFC-1 §1). An unknown `kind` is not: RFC-1 §4 says a reader does not
guess a value it does not know, and for a verdict not guessing is refusing. This extends RFC-4 §5.1,
which blocks a hook that cannot run its tool, to an answer the reader cannot read in full.

The schemas check what JSON Schema can say with the keywords the kit allows: the empty lists each
`kind` requires, `blocking` agreeing with `kind` and with the policy entries, and the shapes of
commits, hashes and base64. "Not empty" needs `minItems`, which is not on the list, "each once"
needs `uniqueItems`, and "exactly the paths asked" spans two documents, so those are reader rules
above, tested by the reader, not by the schema.

### 3. The query

`schemas/query.schema.json`, title `Query (draft)`. One JSON document on stdin, declared in
`describe` as `stdin: {"format": "json", ...}` (RFC-4 §6).

```json
{
  "schema": 1,
  "query": "judge",
  "base": "5d41402abc4b2a76b9719d911017c592a3f0b2c1",
  "person": "alice",
  "paths": [
    { "path": "docs/adr/ADR-4-x.md", "content": "LS0tClN0YXR1czogQWNjZXB0ZWQK" }
  ]
}
```

- `query` is `policy` or `judge`. A command asked a query it does not answer prints `not-run` with
  `error_kinds: ["usage"]`.
- `base` is a full commit id, never a ref name: the target branch's tip, as the harness pinned it.
  Policy and authority are read from commits at or below it, never from the work tree or the
  proposed bytes. Which commits exactly (garita reads the merge base and the tip) is the judge's.
- `person` is the forge login of the person attached to the session, from the harness's own
  configuration, never from the repository, or null when there is none.
- `paths` holds repository-relative paths. In a `judge` query each entry carries `content`, the
  standard base64 (RFC 4648 §4) of the full file the write would leave; for an edit, the harness
  applies the edit first. In a `policy` query no entry carries `content`, and a judge answers one
  that does `not-run` (a reader rule: the schema does not check it).
- **Strict in.** A path given twice, or a key the judge does not accept, is `not-run`. A request
  may carry a judge's own keys, such as garita's repository pins (`git_dir`, `work_tree`,
  `root_id`); a judge that does not define one refuses the request, so no pin is silently dropped.
  The kit fixes none of them. Size limits are each judge's own; over one, it refuses every path.

Why a document on stdin and not flags. RFC-4 §6 leaves a tool's flags to the tool, and garita's
drafts take `--path` and `--content` pairs. But a harness must speak to any judge one way, a write
that touches several files must arrive whole, and proposed content should never be written to disk
first. The kit fixes the document as RFC-3 §6 fixed how a command accepts its scopes. A judge may
keep its flags beside it.

### 4. The policy report

`schemas/policy-report.schema.json`, title `Report (policy query, draft)`: a gate report plus
`policy`.

```json
{
  "status": "fail", "blocking": true, "findings": [], "examined": { "paths": 2 },
  "next_action": null, "next_action_reason": null, "next_action_inputs": [],
  "policy": {
    "schema": 1,
    "base": "5d41402abc4b2a76b9719d911017c592a3f0b2c1",
    "person": null,
    "paths": [
      { "path": ".agent/settings.json", "kind": "refuse", "needs_person": true,
        "reason": "needs-person" },
      { "path": "docs/guide.md", "kind": "allow", "needs_person": false,
        "reason": "no-person-needed" }
    ]
  }
}
```

- **One entry per path asked**, each with `path`, `kind`, `needs_person` and `reason`. An `ask`
  entry also carries `whom`, as in §1.
- `kind` is what the harness does with the path. `needs_person` is the CI fact: whether the forge
  must see a person's approval for a change to it. They differ on purpose: a path can need a
  person in CI and still be `allow` in session, and the reverse. A reader acts on `kind` alone.
- `reason` is the judge's own stable word, opaque to the reader. garita's `class`, `source` and
  `matched_by` stay garita's own keys on the entry.
- `blocking` is true, and the exit code 1, exactly when any entry is not `allow`.
- **A policy answer covers the path, for any content, at `base`.** It judges no bytes. A policy
  `ask` is actionable only when the harness holds the bytes it will write: it puts the question to
  `person`, binds a yes to the path and the sha256 of those bytes, and checks them after the write
  as for `allow` (§8). With no bytes to hash, or a null `person`, a policy `ask` is `refuse`.

The per-path word is `kind`, where garita's RFC-12 says `mode`, so a reader has one list of words
and one rule for it at both levels.

### 5. The judge report

`schemas/judge-report.schema.json`, title `Report (judge query, draft)`: a gate report plus
`verdict` (§1), required unless `status` is `not-run`.

```json
{
  "status": "fail", "blocking": true, "examined": { "paths": 1 },
  "next_action": null, "next_action_reason": null, "next_action_inputs": [],
  "findings": [
    { "rule": "urzua/diff.decider-required", "severity": "error", "check": "records",
      "file": "docs/adr/ADR-4-x.md", "message": "ADR-4 Status Draft to Accepted needs deciders",
      "needs": { "group": "deciders", "logins": ["alice", "bob"],
                 "resolved_at": "5d41402abc4b2a76b9719d911017c592a3f0b2c1" } }
  ],
  "verdict": { "schema": 1, "kind": "ask", "...": "as in §1" }
}
```

- `findings` are the evidence. `why` and `reasons` are what a harness needs, so a verdict stands
  alone in a harness's own receipt.
- A judge may list the checks it ran under `checks`, in the run profile's entry shape (RFC-3 §1),
  and print its own keys. None of it changes what the verdict means.
- The judge writes nothing and keeps no state between calls; `describe` marks the command `safe`.

**Exit 1 for `ask` and `refuse`.** RFC-1 §2 makes `blocking` true exactly when the exit code is 1,
and leaves whether a finding blocks to the tool. A verdict that is not `allow` blocks the write, so
it exits 1, and a hook written as `judge || deny` is safe. `status` stays the tool's word; the
example's `fail` is one choice. garita's judge prints `status: fail` with exit 1 for `ask` and
`refuse`, as its policy query does.

### 6. The needs finding

`schemas/needs-finding.schema.json`, title `Finding that needs a group (draft)`: a finding
(RFC-1 §2) plus a required `needs`.

```json
{ "rule": "diff.decider-required", "severity": "error",
  "file": "docs/adr/ADR-4-x.md", "message": "ADR-4 Status Draft to Accepted needs deciders",
  "record": "ADR-4", "field": "Status", "from": "Draft", "to": "Accepted", "gate": "accept",
  "needs": { "group": "deciders", "logins": ["alice", "bob"],
             "resolved_at": "5d41402abc4b2a76b9719d911017c592a3f0b2c1" } }
```

| Key of `needs` | Type | Meaning |
|---|---|---|
| `group` | string | The tool's id for the group whose approval the change needs. |
| `logins` | list of strings | The group's members, as forge logins. |
| `resolved_at` | full commit id | The commit whose authority table gave `logins`. |

- **Resolved at a commit the tool was given**, never from the head, the work tree or the proposed
  bytes, and `resolved_at` says which. A tool that read its configuration from the work tree has no
  commit to name, so it prints the finding without `needs` and at `error`, whatever its usual
  severity. A judge refuses it as any finding at `error`, which is garita RFC-13 §2's interim rule
  for urzua until it reads at a commit.
- **One finding names one group.** A change that needs two groups gives two findings, and both
  hold.
- **A judge reads `needs` whatever the finding's severity**, and no severity filter drops it.
  Whether it blocks the tool's own report stays the tool's decision (RFC-1 §2). In CI the forge
  counts approvals, so a tool that only reports who must decide does not make its own report block
  on this finding alone. urzua's does not block on it alone today; once garita reads the forge's
  approvals (urzua MILE-393), the finding never blocks urzua's report and garita alone decides.
- **Every `needs` holds.** A change that needs two groups needs both. "Any one of" several groups
  cannot be said, and is not proposed.
- **A judge turns it into `ask`** only when `resolved_at` is a commit the judge supplied, the
  request's `person` is in `logins` at every commit the judge read, and nothing else refuses.
  Otherwise it is `refuse`, with a reason naming the group. An empty `logins`, or a `needs` the
  judge cannot read, is `refuse`.
- **The rest is the tool's.** `rule`, and urzua's `record`, `field`, `from`, `to` and `gate`, are
  the tool's extended contract (RFC-1 §5). A native tool prints its rule id bare; the judge that
  wraps it adds the `<source>/` prefix (RFC-3 §5).

This nests urzua's proposed flat `group` and `logins` under one key, with the commit they came
from, for three reasons: a judge recognises the finding from any tool without a list of rule ids;
`group` is a common word another tool's findings may already use for something else; and one
reserved name on a finding is a smaller collision surface than two (RFC-1 §4). urzua has not built
the finding (its MILE-391), so the change costs nothing shipped.

### 7. The adapter input

A judge passes a native tool the proposed bytes, a path and a commit; RFC-13 §2 describes how
garita does it for urzua today, through `urzua check --stdin-path`. The kit does not fix that
interface in this draft. A native tool keeps its own way of taking content, and the judge's adapter
wraps it (RFC-3 §7). What the kit fixes is the rule the needs finding carries: whatever the
interface, the tool reads its configuration and authority at the commit the judge gives, and says
which commit in `resolved_at`. A native tool may instead accept the §3 document with
`query: "judge"` and print a gate report, but the kit does not require it.

### 8. What a harness does with each verdict

Before the first call in a repository the harness reads the judge's `describe` and refuses every
write there when the command does not read JSON on stdin or the contract major differs. It computes
the sha256 of each path's proposed bytes itself before every call.

- **`allow`.** The write may happen. Afterwards the harness hashes the bytes on disk and compares
  them with `bound`; on a mismatch it stops the session. The verdict is never reused for other
  bytes.
- **`ask`.** The harness renders the question itself, not through the agent: the paths, the hashes,
  the groups and each `why` message. It puts it only to `person`, through the host's own question
  mechanism, never through a message, a file or a tool's output. A yes is `allow` for the same
  `bound`; a no, a timeout, or a host that cannot show who answered is `refuse`. The answer gates
  the session only: it is never sent to the judge and never counts as a forge approval, and CI
  still requires the group through the forge. A repeat question may be skipped only when a fresh
  call returns `ask` with the same `whom` for the same `bound`.
- **`refuse`.** The write does not happen. The harness relays every entry of `reasons` to the agent
  in the host's refusal format (RFC-4 §5). A session answer never turns a `refuse` into an `allow`,
  and the harness never runs `next_action` to get round one.
- **Anything else** is `refuse` (§2). Nothing turns this off.
- **A write tool that gives no bytes first.** A policy query before, where `ask` is `refuse` since
  there is nothing to bind, and a judge query on the written file after, where anything but `allow`
  stops the session.
- **A delete or a rename.** A delete has no content, so the policy query alone judges it. A rename
  is a delete of the old path and a write of the new one, and both must be `allow`. This matches
  RFC-3, where a renamed file matches on its old path too.

### 9. Fit with the layers, and versioning

- **Base and gate are unchanged.** Both answers are gate reports and validate against
  `gate-report.schema.json` as it stands, since unknown keys are allowed. A judge that runs checks
  may also be a run report (RFC-3).
- **No new profile.** A profile names a report shape, and `describe`'s `profile` holds one value.
  A verdict is an object a gate report may carry, as a receipt is a file a gate may write.
- **`examined` counts `paths`.** RFC-1 §2's unit names are examples of an open map, so `paths`
  needs no change there.
- **Reserved names.** `verdict` and `policy` on a report, `needs` on a finding, and `queries` on a
  command in `describe` (at the first graduation step). No example in the kit uses them otherwise.
- **The keyword list holds.** The five schemas use only keywords `scripts/check_keywords.py`
  allows, and no boolean subschema. One construct is new to the kit's schemas: `const` with an
  empty array (`"const": []`), which says a list is empty where `maxItems` is not on the list. It
  uses a listed keyword with a JSON value, which RFC-1 §4's readers already handle, and is named
  here so a consumer is told. A null `group` is `"type": ["string", "null"]`, never a null inside
  an `enum`.
- **Versioning.** Each object carries `"schema": 1`. An optional key may be added under 1 only when
  a reader that ignores it ends at least as strict as one that reads it: **an addition never
  weakens an `allow`.** A new `kind` would keep 1, since every reader refuses a `kind` it does not
  know. A condition on `allow`, a narrower meaning for `bound`, or a new required key moves the
  object to `schema` 2, and a reader refuses a `schema` it does not know.
- **Graduation.** It comes in two steps, each in a minor release, as a release candidate first.
  The verdict, the query document and the two reports leave `draft` once garita's two queries
  validate against them in garita's own tests; a command in `describe` may then carry `queries`, a
  list of `policy` and `judge`, naming the queries it answers, so a harness need not probe. Until
  then a harness reads `stdin.format` and refuses when a query answers `not-run` with `usage`. The
  needs finding leaves `draft` once urzua's finding validates against it in urzua's own tests;
  `needs` then joins `finding.schema.json` as an optional key. Neither of the first four schemas
  refers to the needs finding, so the steps do not wait on each other.

### 10. What the kit fixes, and what stays each tool's

| The kit fixes | garita's own | urzua's own | The harness's own |
|---|---|---|---|
| The three `kind` words and their order | Repository pins and how they are checked | Its rule ids, and `record`, `field`, `from`, `to`, `gate` | Session state and receipts |
| `bound`, and that the judge hashes | Which commits policy is read at; classes, `matched_by`, `reason` words | Its authority table and its format | How the host puts the question |
| The reader's fail-closed rules | Which checks run in session, timeouts, size limits | How it reads at a commit | Path canonicalisation and link checks |
| The query document | Membership rules stricter than §6 | Whether the finding blocks its own report | Writes made through a shell |
| `needs`, and `blocking` agreeing with `kind` | Its `checks` and the reasons a check failed | `check --stdin-path` | Its ceiling |

### 11. What each tool changes

- **garita.** `judge.verdict` becomes the top-level `verdict` object, `judge.bound` its `bound`,
  and RFC-12's per-path `mode` becomes `kind`; it may keep its own `policy` and `judge` keys while
  it migrates. A cause gains `message`, and its `rule` takes the `<source>/` prefix; `check` stays
  as garita's own key. The verdict and the policy report echo `base` and `person`. It reads the §3
  document on stdin, beside its flags, and exits 1 for `ask` and `refuse`.
- **urzua.** Its `diff.decider-required` finding carries `needs` in place of top-level `group` and
  `logins`, with `resolved_at`.
- **The harness.** It reads only the verdict, and follows §8.

## Where the ideas came from

This record was drafted by a design council: three models wrote proposals from one brief, two
others scored them with the authors hidden, and the strongest ideas were merged here.

- **Proposal C (Claude Fable 5.2)**, ranked first by one scorer and second by the other, gave the
  base: the verdict as an object on a gate report, exit 1 for `ask` and `refuse`, the query on
  stdin, the reader computing hashes, `person` echoed, the nested `needs` with a required
  `resolved_at`, and the rule that an addition never weakens an `allow`.
- **Proposal B (Claude Opus 5.5)** gave the cross-checks in §2 (exit code agrees with `kind`, a
  path's `kind` never stricter than the call's), `needs_person` as the CI fact beside the session
  `kind`, the harness reading `describe` before its first call, and the repeat-question rule. Its
  content input for native tools is left open (§7).
- **Proposal A (GPT-6 Luna)**, ranked first by the other scorer, argued for staying close to
  garita's drafts and urzua's existing interfaces. That argument kept the adapter interface the
  tool's own (§7) and the repository pins out of the kit's document (§3).

One scorer held that `ask` and `refuse` should exit 0, reading RFC-1 as tying the exit code to
whether the command ran. RFC-1 §2 ties exit 1 to `blocking`, so the record keeps exit 1.

## Open questions

None. garita and urzua answered the eight this record first asked, and each answer kept the
default:

1. **Stdin or flags** (garita): the §3 document on stdin, read beside garita's flags, which stay for
   tests and manual runs. garita's pins are its own keys in the document.
2. **`needs` nested or flat** (urzua): nested, as §6 says.
3. **Whether the needs finding blocks the tool's own report** (urzua): not on its own (§6).
4. **"Any one of" several groups** (urzua): not proposed; every `needs` holds (§6).
5. **The adapter input** (garita): the kit does not require the §3 document of a native tool (§7).
6. **Deletions and renames** (garita): as §8 says.
7. **Declaring a judge in `describe`** (garita): a `queries` key at the first graduation step (§9).
8. **Accepted risks** (garita): both carry over. `person` is not authenticated (garita RFC-13 §1),
   and the post-write hash misses a link swapped in and back out (garita RFC-12). A judge also reads
   policy from git objects the session can write, so it checks each object's hash and never trusts
   the object store (garita#104).

## Revisions

| Date | Change |
|---|---|
| 2026-12-02 | Draft, from a design council of three proposals and two blind scorings. Asked for by central for the org plan the maintainer approved on 2026-12-01, and planned as MILE-4. |
| 2026-12-02 | After review: the verdict echoes `base`; the policy report's schema ties `blocking` to its entries; strict base64; every `if` requires `kind`; no boolean subschema, and `"const": []` named (§9); §2 lists every rule the schemas hold; when a policy `ask` is actionable (§4); garita's changes in full (§11); a needs finding from work-tree configuration follows garita RFC-13 §2's interim rule (§6). |
| 2026-12-02 | Open questions settled with garita's answers (Q1, Q5 to Q8, on PR #43) and urzua's (Q2 to Q4), relayed by central: stdin beside flags; nested `needs`; the finding does not block urzua's report on its own and is non-blocking once garita reads approvals; every `needs` holds; no required adapter input; deletes by policy alone and renames as delete plus write (§8); `queries` in `describe` at graduation (§9); a judge checks object hashes. |
| 2026-12-07 | §5: garita's judge prints `status: fail` with exit 1 for `ask` and `refuse`, as its policy query does; the earlier note that it printed `status: pass` for every verdict was stale. |
| 2026-12-07 | §9: graduation in two steps. The verdict, query and reports graduate on garita's tests, with `queries` in `describe`; the needs finding waits for urzua's. |
| 2026-12-07 | Accepted by the maintainer with the status page's Accept button (task 1318), after the open questions were settled (#45), §5 matched garita's judge (#50) and §9 split graduation (#51). The schemas stay drafts until their graduation release (§9). |

## Non-goals

- Who may approve, how many approvals a change needs, or which paths need a person. Those are
  each tool's policy, and the forge counts approvals.
- How a judge pins a repository or canonicalises a path.
- The harness's own receipts, session state and override rules.
- Recording a session answer as a forge approval. It never is one.

## References

- RFC-1, the agent CLI contract: §1 the base report, §2 the gate profile, §4 releases and drafts,
  §5 extended contracts
- RFC-3, the run profile: §5 rule ids of a wrapped tool, §6 how a command accepts its scopes,
  §7 what is not taken
- RFC-4, structured in and out: §4 text inside the report, §5 commands that speak a host's
  protocol, §6 `describe` declares a tool's inputs
- RFC 4648, §4: base64
- garita RFC-12, an in-session policy query; RFC-13, judging a proposed edit
- urzua ADR-109; MILE-391, MILE-392
