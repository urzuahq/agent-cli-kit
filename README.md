# agent-cli-kit

The agent CLI contract for the `urzuahq` tools: what a command line tool prints and returns so that
an agent, or a control plane such as `garita`, can read it without a per-tool parser. This
repository holds the contract record, JSON Schemas, example reports, and a CI check that the
examples validate. The record is
[RFC-1](docs/rfc/RFC-1-the-agent-cli-contract.md). The released contract is version 1.1, which
adds to 1.0 the run profile of
[RFC-3](docs/rfc/RFC-3-the-run-profile-a-gate-that-runs-other-checks.md) and the rules of
[RFC-4](docs/rfc/RFC-4-structured-in-and-out.md): everything that goes into a tool or comes out of
it is structured and declared.

## The layers

| Layer | Applies to | Required |
|---|---|---|
| Base | Any command that reports a result | `status`, `next_action`, `next_action_reason`, `next_action_inputs`; one JSON object on stdout; exit 0, 1 or 2 |
| Gate | A command that judges something | The base, plus `blocking`, `findings`, `examined` (not required when `status` is `not-run`) |
| Run (1.1) | A command that runs other checks | The gate, plus `checks` (not required when `status` is `not-run`) |

A tool also answers `<tool> describe`, and a gate writes a receipt for each run. Both are in the
RFC. A verification an agent writes follows the convention in
[RFC-6](docs/rfc/RFC-6-verification-an-agent-writes-counts-only-when-it-can-fail.md). What an agent
harness and a judge exchange before a write (the verdict, the policy and judge queries, and the
finding that says a change needs a group) is in
[RFC-7](docs/rfc/RFC-7-the-harness-contracts-verdict-queries-and-the-needs-finding.md).

## How a tool conforms

Validate the tool's own output against the schemas, in the tool's own tests: `report.schema.json`
for a base report, `gate-report.schema.json` for a gate report, `run-report.schema.json` for a run
report, `describe.schema.json` for `describe`. A tool that reads a verification record is checked
against `verification.schema.json`. A judge's answers are checked against
`policy-report.schema.json` and `judge-report.schema.json`, the document it reads against
`query.schema.json`, and a finding that needs a group against `needs-finding.schema.json`. These
are stable from `v1.2.0`, which first carried them as `v1.2.0-rc.1`; the needs finding is still a
draft.
[`examples/`](examples) shows what passes and what does not.

Vendor the schemas from a release tag. Tests then run against the local copy and need no network.
The current release is `v1.2.0`.

```sh
(
  set -eu
  tag=v1.2.0
  dest=tests/contract
  tmp="$(mktemp -d)"
  git clone --quiet --depth 1 --branch "$tag" https://github.com/urzuahq/agent-cli-kit "$tmp"
  mkdir -p "$dest"
  rm -f "${dest:?}"/*.schema.json
  cp "$tmp"/schemas/*.schema.json "$tmp"/schemas/SHA256SUMS "$dest"/
  printf '%s %s\n' "$tag" "$(git -C "$tmp" rev-parse HEAD)" > "$dest/VERSION"
  rm -rf "$tmp"
)
```

The subshell stops at the first failure, so a tag that does not exist leaves the old copy in place.

The schemas `$ref` each other by relative path, so point the validator's base URI at the vendored
directory. Their `$id` is a name, not where a test should fetch from.

Check the copy in two places. Locally and offline, it must match its own checksums:

```sh
(cd tests/contract && sha256sum -- *.schema.json | diff - SHA256SUMS)
```

In CI, it must also match the release it claims to be:

```sh
cd tests/contract
read -r tag commit < VERSION
curl -fsSL "https://raw.githubusercontent.com/urzuahq/agent-cli-kit/$commit/schemas/SHA256SUMS" \
  | diff - SHA256SUMS
```

To move to a newer release, run the vendoring commands again with the new tag and commit the result.

## Releases

A release is a tag `v<major>.<minor>.<patch>`; `<major>.<minor>` is the `contract_version` a tool
prints. A patch changes nothing a schema accepts, a minor adds optional keys or list values, and a
major may break. The receipt schema, the verification-record schema
(`verification.schema.json`) and the needs-finding schema are drafts and may change in any release.
The rules are in RFC-1 §4.

A consumer may read the schemas with its own code and stop on a JSON Schema keyword it does not
know. The schemas use a fixed list of keywords, held in `scripts/check_keywords.py`, and the check
fails on any other. A change that adds a keyword to that list is announced to the consuming tools
before the release that carries it, and ships in a release candidate first.

## Check a tool against the contract (1.1)

```sh
python3 scripts/conform.py path/to/your-tool --require-run
```

Run it in the tool's own repository, in CI: clone this repository at the commit in the vendored
`VERSION` and run the script from that clone, with `--schemas` pointing at the vendored copy. It
runs `describe`, then every command the tool marks `safe`, and checks that stdout is one JSON object
valid for the command's profile, that stderr is empty (and, when the tool declares a log, that each
line of it is one valid JSON object once it is turned on), that the exit code agrees with the
report, and that each command printed as a string and as arguments is the same command. It skips
commands declared `exempt` and commands not marked `safe`. A tool that prints `contract_version`
`"1.0"` is checked only against what 1.0 required. It prints one report and exits 0, 1 or 2 like any
other gate. A command that answers `not-run` conforms but was not exercised: the report carries a
warning for each and counts the exercised ones in `examined`, and `--require-run` fails a run in
which no safe command got further than `not-run`. Use the flag wherever the tool is set up to work,
so that a broken fixture cannot pass unnoticed. It needs `python3` and either `uvx` or `pipx`.
`--schemas DIR` points it at a vendored copy of the schemas, and `--timeout SECONDS` changes the
limit for each command, which is 60.

A command whose `describe` entry lists `queries` must declare `stdin` format `json`. The runner
sends it each query it lists, with `person` null, `base` the commit at `HEAD` and one path: the
first regular file at `HEAD` in byte order, or the one `--query-path PATH` names. `--query-keys JSON`, an object, adds a judge's own keys,
such as repository pins, to every document the runner sends, the three requests below included;
the runner does not read the values, and a key the query defines or `conform_unknown_key` is a
usage error. It checks each
answer against its report schema and the reader rules of RFC-7 §2, then sends three requests the
command must refuse to read, each to be answered `not-run` with exit 2, and the undeclared query
also with `usage` (RFC-8).

## Run the check locally

```sh
make check
```

This validates every file in `examples/valid/`, confirms that every file in `examples/invalid/` is
rejected, checks `schemas/SHA256SUMS`, and tests the conformance runner against a small tool in
`tests/fixture/`, once as it is and once for each rule it can be made to break. After changing a
schema, run `make sums`. The schema is chosen from the filename: `<schema>.<case>.json`. It needs
`python3` and either `uvx` or `pipx`, and runs a pinned `check-jsonschema`.

## Deferred

No Rust crate and no shared library. RFC-2 proposes a crate and records why it waits: the org does
not publish Rust crates yet, and neither tool can depend on one any other way.
