#!/usr/bin/env python3
"""Check one tool against the agent CLI contract by running its own safe commands.

usage: conform.py BINARY [--schemas DIR] [--timeout SECONDS] [--require-run]
                  [--query-path PATH] [--query-keys JSON]

Run it in the tool's own repository, against the tool's own binary. It runs
`BINARY describe`, then every command `describe` marks safe and not exempt, in
the current directory. It prints one gate report on stdout and exits 0 when the
tool conforms, 1 when it does not, and 2 when the check could not run.

A command that answers `not-run` conforms, and was not exercised. The report
says so with a warning for each and a count in `examined`. With --require-run,
a run in which no safe command got further than `not-run` fails.

A command whose `describe` entry lists `queries` (RFC-8) is then sent each query
it lists on stdin, for one path at HEAD: the first regular file at HEAD in byte
order, or --query-path. --query-keys JSON, an object, adds a judge's own keys to every
document sent, the three requests below included. The runner checks each answer against its report schema and
the reader rules a schema cannot state, then sends three requests the command
must refuse to read. A query answered `not-run` warns, and with --require-run a
run in which every declared query answered `not-run` fails. With queries
declared and no commit at HEAD, the check cannot run.
"""
import argparse
import base64
import hashlib
import json
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

VALIDATOR = "check-jsonschema==0.39.0"
SCHEMA_OF_PROFILE = {"base": "report", "gate": "gate-report", "run": "run-report"}
ERROR_KINDS = ["usage", "config", "environment", "internal"]
SCHEMA_OF_QUERY = {"policy": "policy-report", "judge": "judge-report"}
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\+?=")

findings = []


def fail(rule, message, command=None, severity="error"):
    finding = {"rule": f"conform/{rule}", "severity": severity, "message": message}
    if command is not None:
        finding["check"] = command
    findings.append(finding)


class CannotRun(Exception):
    kind = "environment"


class Usage(CannotRun):
    kind = "usage"


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Usage(message)


def validator_command():
    if shutil.which("uvx"):
        return ["uvx", VALIDATOR]
    if shutil.which("pipx"):
        return ["pipx", "run", "--spec", VALIDATOR, "check-jsonschema"]
    raise CannotRun("neither uvx nor pipx is installed, and one is needed to validate")


def validate(schemas, schema, instances):
    """Validate {label: value} against one schema; return {label: [messages]}."""
    if not instances:
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        label_of = {}
        for number, (label, value) in enumerate(instances.items()):
            path = pathlib.Path(tmp) / f"{number}.json"
            path.write_text(json.dumps(value))
            label_of[str(path)] = label
        done = subprocess.run(
            validator_command()
            + ["--output-format", "json", "--base-uri", schemas.resolve().as_uri() + "/"]
            + ["--schemafile", str(schemas / f"{schema}.schema.json")]
            + list(label_of),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
        )
        try:
            result = json.loads(done.stdout)
        except json.JSONDecodeError:
            raise CannotRun(f"the validator did not answer: {done.stderr.strip()[:300]}")
        errors = {}
        for error in result.get("errors", []) + result.get("parse_errors", []):
            label = label_of.get(error.get("filename"), schema)
            errors.setdefault(label, []).append(f"{error.get('path', '$')}: {error.get('message')}")
        if result.get("status") != "ok" and not errors:
            raise CannotRun(f"the validator failed on {schema}: {done.stdout.strip()[:300]}")
        return errors


def run(argv, timeout, env, document=None):
    given = {"stdin": subprocess.DEVNULL} if document is None else {"input": json.dumps(document)}
    try:
        return subprocess.run(
            argv,
            **given,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return None
    except OSError as error:
        raise CannotRun(f"could not start {argv[0]}: {error}")


def one_object(text):
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def split_one_process(string):
    """Split a command as a POSIX shell would, or return None when a shell would do
    anything but run one program with literal arguments: an operator, an expansion,
    a comment, an assignment or a second line."""
    words, word, quote, started = [], [], None, False
    i = 0
    while i < len(string):
        char = string[i]
        if quote == "'":
            if char == "'":
                quote = None
            else:
                word.append(char)
        elif quote == '"':
            if char == '"':
                quote = None
            elif char == "\\" and i + 1 < len(string) and string[i + 1] in '$`"\\':
                word.append(string[i + 1])
                i += 1
            elif char in "$`" or (char == "\\" and string[i + 1 : i + 2] == "\n"):
                return None
            else:
                word.append(char)
        elif char in "'\"":
            quote, started = char, True
        elif char == "\\":
            if i + 1 >= len(string) or string[i + 1] == "\n":
                return None
            word.append(string[i + 1])
            started = True
            i += 1
        elif char in " \t":
            if started:
                words.append("".join(word))
                word, started = [], False
        elif char in "\n<>|&;()$`*?[]{}" or (char in "~#" and not started):
            return None
        else:
            word.append(char)
            started = True
        i += 1
    if quote is not None:
        return None
    if started:
        words.append("".join(word))
    if not words or words[0] == "!" or ASSIGNMENT.match(string.lstrip()):
        return None
    return words


def agrees(string, argv):
    return split_one_process(string) == argv


def check_describe(describe):
    """Check what the schema cannot, and return whether a usable log is declared."""
    top = describe.get("args", [])
    env = [entry["name"] for entry in describe.get("env", [])]
    top_names = [arg["name"] for arg in top]
    scopes = [(None, top, top_names)]
    for command in describe["commands"]:
        own = command.get("args", [])
        scopes.append((command["name"], own, top_names + [arg["name"] for arg in own]))
    for name, args, names in scopes:
        repeated = sorted({n for n in names if names.count(n) > 1})
        if repeated and (name is not None or not describe["commands"]):
            fail("arg-name-repeated", f"argument names are not unique: {repeated}", name)
        for arg in args:
            if arg["kind"] == "flag" and "type" in arg:
                fail("arg-flag-type", f"{arg['name']} is a flag and has a type", name)
            if "required_unless" in arg and arg["required"]:
                fail("arg-required-unless", f"{arg['name']} has required_unless and required true", name)
            for key in ("conflicts_with", "requires", "requires_any", "required_unless"):
                if key in arg and (not arg[key] or arg["name"] in arg[key]):
                    fail("arg-rule", f"{key} of {arg['name']} is empty or names the argument itself", name)
                for other in arg.get(key, []):
                    if other not in names:
                        fail("arg-name-unknown", f"{arg['name']} names {other} in {key}, which is not declared", name)
    log = describe.get("log")
    if log is None:
        return False
    if len(log) != 1:
        fail("log-declaration", "log names exactly one of arg or env")
    elif "arg" in log and log["arg"] not in [arg["name"] for arg in top if arg["kind"] == "flag"]:
        fail("log-declaration", f"log names {log['arg']}, which is not a top-level flag")
    elif "env" in log and log["env"] not in env:
        fail("log-declaration", f"log names {log['env']}, which is not declared in env")
    else:
        return True
    return False


def check_exit_code(profile, report, code, command):
    not_run = report.get("status") == "not-run"
    if not_run != (code == 2):
        fail("exit-code", f"status is {report.get('status')!r} and the exit code is {code}", command)
    elif not not_run and profile in ("gate", "run"):
        if (code == 1) != (report.get("blocking") is True):
            fail("exit-code", f"blocking is {report.get('blocking')!r} and the exit code is {code}", command)
    elif not not_run and code not in (0, 1):
        fail("exit-code", f"the exit code is {code}", command)


def check_error_kinds(report, command):
    """Only called on a report that already validated against its schema."""
    if "error_kind" in report:
        fail("error-kind-replaced", "the report prints error_kind, which error_kinds replaced", command)
    kinds = report.get("error_kinds")
    if kinds is not None and (not kinds or kinds != [kind for kind in ERROR_KINDS if kind in kinds]):
        fail("error-kinds", f"error_kinds is {kinds}: it is never empty, and is in the fixed order, each once", command)


def check_commands_as_arguments(report, command):
    """Only called on a report that already validated against its schema."""
    if "next_action_argv" not in report:
        fail("argv-missing", "the report has no next_action_argv", command)
        return
    argv = report["next_action_argv"]
    if argv is not None:
        if not argv:
            fail("argv-empty", "next_action_argv is empty", command)
        elif not agrees(report["next_action"], argv):
            fail("argv-disagrees", "next_action is not next_action_argv as one shell command", command)
    for entry in report["next_action_inputs"]:
        index = entry.get("index")
        if index is None:
            fail("input-index-missing", f"the input {entry['placeholder']} has no index", command)
        elif argv is None or index >= len(argv) or argv[int(index)] != entry["placeholder"]:
            fail("input-index-wrong", f"the element at index {index} is not {entry['placeholder']}", command)
    for finding in report.get("findings", []):
        if "fix" in finding and "fix_argv" not in finding:
            fail("fix-argv-missing", f"the finding {finding['rule']} has a fix and no fix_argv", command)
        elif "fix_argv" in finding and "fix" not in finding:
            fail("fix-argv-orphan", f"the finding {finding['rule']} has a fix_argv and no fix", command)
        elif "fix" in finding and not agrees(finding["fix"], finding["fix_argv"]):
            fail("fix-argv-disagrees", f"the fix of {finding['rule']} is not its fix_argv", command)


def git(*args):
    done = subprocess.run(["git", *args], stdin=subprocess.DEVNULL, capture_output=True)
    return done.stdout if done.returncode == 0 else None


def is_utf8(name):
    try:
        name.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def query_target(query_path):
    """Return the commit at HEAD, the path to send and its bytes there."""
    head = git("rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    if head is None:
        raise CannotRun("there is no commit at HEAD to send as the queries' base")
    if query_path is None:
        listed = git("ls-tree", "-r", "-z", "--full-tree", "HEAD") or b""
        entries = [entry.split(b"\t", 1) for entry in listed.split(b"\0") if entry]
        names = sorted(name for meta, name in entries if meta.split(b" ")[0] in (b"100644", b"100755"))
        names = [name for name in names if is_utf8(name)]
        if not names:
            raise CannotRun("there is no file at HEAD to send in the queries")
        query_path = names[0].decode("utf-8")
    content = git("cat-file", "blob", f"HEAD:{query_path}")
    if content is None:
        raise Usage(f"--query-path {query_path} is not a file at HEAD")
    return head.decode().strip(), query_path, content


QUERY_OWN_KEYS = ("schema", "query", "base", "person", "paths", "conform_unknown_key")


def query_keys_of(text):
    if text is None:
        return {}
    try:
        keys = json.loads(text)
    except ValueError:
        raise Usage("--query-keys is not JSON")
    if not isinstance(keys, dict):
        raise Usage("--query-keys is a JSON object")
    taken = [key for key in QUERY_OWN_KEYS if key in keys]
    if taken:
        raise Usage(f"--query-keys cannot carry {', '.join(taken)}, which the runner sets")
    return keys


def query_document(query, base, path, content, times=1, keys=None):
    entry = {"path": path}
    if query == "judge":
        entry["content"] = base64.b64encode(content).decode()
    document = {"schema": 1, "query": query, "base": base, "person": None, "paths": [entry] * times}
    return {**(keys or {}), **document}


def check_kind_lists(kind, answer, label, command):
    full = {key for key in ("whom", "why", "reasons") if answer.get(key)}
    must_be_full = {"allow": set(), "ask": {"whom", "why"}, "refuse": {"reasons"}}[kind]
    wrong = sorted(full ^ must_be_full)
    if wrong:
        fail("query-kind-lists", f"{label} is {kind}, and {', '.join(wrong)} is empty or not as {kind} requires", command)


def check_answer(query, report, base, path, content, command):
    """Check the reader rules of RFC-7 §2 on an answer that validated and is not not-run."""
    label = f"the {query} answer"
    answer = report["verdict"] if query == "judge" else report["policy"]
    entries = answer["bound"] if query == "judge" else answer["paths"]
    if [entry["path"] for entry in entries] != [path]:
        fail("query-paths", f"{label} does not name exactly {path!r}, once", command)
    if query == "judge":
        sent = hashlib.sha256(content).hexdigest()
        if any(entry["path"] == path and entry["sha256"] != sent for entry in entries):
            fail("query-sha256", f"{label} binds {path!r} to a sha256 other than that of the bytes sent", command)
    if answer["base"] != base:
        fail("query-base", f"{label} names base {answer['base']!r}, not the {base!r} sent", command)
    if answer["person"] is not None:
        fail("query-person", f"{label} names person {answer['person']!r}, and none was sent", command)
    if query == "judge":
        check_kind_lists(answer["kind"], answer, label, command)
        return
    for entry in entries:
        if entry["kind"] == "ask" and not entry.get("whom"):
            fail("query-kind-lists", f"{label} is ask for {entry['path']!r} with an empty whom", command)
        if entry["kind"] == "ask" and answer["person"] is None:
            fail("query-ask-person", f"{label} is ask for {entry['path']!r}, and no person was sent", command)
    if any(entry["kind"] != "allow" for entry in entries) != (report["blocking"] is True):
        fail("query-blocking", f"{label} has blocking {report['blocking']!r}, which disagrees with its strictest entry", command)


def check_queries(runnable, binary, timeout, env, schemas, strict, query_path, keys):
    """Send each declared query, then the three requests a command must refuse (RFC-8).
    Return how many queries were sent and how many got further than not-run."""
    declared = []
    for command in runnable:
        if not command.get("queries"):
            continue
        if (command.get("stdin") or {}).get("format") != "json":
            fail("queries-stdin", "lists queries and does not declare stdin format json", command["name"])
        else:
            declared.append(command)
    if not declared:
        return 0, 0
    base, path, content = query_target(query_path)
    sent = []
    for command in declared:
        argv = [binary] + command["name"].split(" ") + command.get("example", [])
        queries = command["queries"]
        for query in queries:
            sent.append((command, argv, None, query_document(query, base, path, content, keys=keys)))
        first = queries[0]
        if set(queries) == {first}:
            unlisted = "judge" if first == "policy" else "policy"
            sent.append((command, argv, "query-refuse-unlisted", query_document(unlisted, base, path, content, keys=keys)))
        sent.append((command, argv, "query-refuse-duplicate", query_document(first, base, path, content, 2, keys)))
        unknown = dict(query_document(first, base, path, content, keys=keys), conform_unknown_key=True)
        sent.append((command, argv, "query-refuse-unknown-key", unknown))

    answers = {}
    for number, (command, argv, refuse, document) in enumerate(sent):
        name, query = command["name"], document["query"]
        done = run(argv, timeout, env, document)
        if done is None:
            fail("timeout", f"did not finish in {timeout:g} seconds on a {query} query", name)
            continue
        report = one_object(done.stdout)
        if report is None:
            fail("stdout", f"stdout is not one JSON object on a {query} query", name)
            continue
        if strict and done.stderr:
            fail("stderr", f"wrote to stderr on a {query} query", name)
        answers[number] = (report, done.returncode)

    valid = {}
    for query, schema in SCHEMA_OF_QUERY.items():
        of_query = {number: answers[number][0] for number in answers if sent[number][3]["query"] == query}
        errors = validate(schemas, schema, of_query)
        for number, messages in errors.items():
            for message in messages:
                fail("report-schema", f"a {sent[number][3]['query']} answer: {message}", sent[number][0]["name"])
        valid.update({number: answers[number] for number in of_query if number not in errors})

    asked = exercised = 0
    for number, (command, argv, refuse, document) in enumerate(sent):
        name, query = command["name"], document["query"]
        asked += refuse is None
        if refuse is not None and number in answers:
            report, code = answers[number]
            usage = refuse != "query-refuse-unlisted" or "usage" in (report.get("error_kinds") or [])
            if report.get("status") != "not-run" or not usage or code != 2:
                what = refuse.removeprefix("query-refuse-")
                needed = "not-run with usage" if refuse == "query-refuse-unlisted" else "not-run"
                fail(refuse, f"a request it must refuse ({what}) was not answered {needed} and exit 2", name)
        if number not in valid:
            continue
        report, code = valid[number]
        check_exit_code("gate", report, code, name)
        if strict:
            check_commands_as_arguments(report, name)
            check_error_kinds(report, name)
        if refuse is not None:
            continue
        if report["status"] == "not-run":
            kinds = ", ".join(report.get("error_kinds", [])) or "no error_kinds"
            fail("query-not-run", f"answered the {query} query not-run ({kinds}), so it was not exercised", name, "warning")
        else:
            exercised += 1
            check_answer(query, report, base, path, content, name)
    return asked, exercised


def stable(report, code):
    """What the contract fixes in a report, leaving out what may differ between two
    runs: durations, times, run ids and paths that carry them."""
    return (
        code,
        sorted(report),
        report.get("status"),
        report.get("blocking"),
        report.get("next_action"),
        report.get("next_action_argv"),
        report.get("next_action_inputs"),
        report.get("examined"),
        report.get("error_kinds"),
        [
            (f.get("rule"), f.get("severity"), f.get("message"), f.get("file"), f.get("line"), f.get("check"))
            for f in report.get("findings", [])
        ],
        [(c.get("name"), c.get("kind"), c.get("status"), c.get("examined")) for c in report.get("checks", [])],
        [(n.get("severity"), n.get("subject")) for n in report.get("notices", [])],
    )


def main(arguments):
    parser = Parser(add_help=False)
    parser.add_argument("binary")
    parser.add_argument("--schemas", default=str(pathlib.Path(__file__).resolve().parent.parent / "schemas"))
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--require-run", action="store_true")
    parser.add_argument("--query-path")
    parser.add_argument("--query-keys")
    options = parser.parse_args(arguments)
    if not (math.isfinite(options.timeout) and options.timeout > 0):
        raise Usage("--timeout is a number of seconds greater than 0")
    keys = query_keys_of(options.query_keys)
    schemas = pathlib.Path(options.schemas)
    binary, timeout = options.binary, options.timeout
    if not (schemas / "describe.schema.json").is_file():
        raise CannotRun(f"no schemas in {schemas}")

    env = dict(os.environ)
    done = run([binary, "describe"], timeout, env)
    nothing = {"commands": 0, "exercised": 0}
    if done is None:
        fail("timeout", f"did not finish in {timeout:g} seconds", "describe")
        return nothing
    describe = one_object(done.stdout)
    if describe is None or done.returncode != 0:
        fail("describe", f"describe exited {done.returncode} and did not print one JSON object")
        return nothing
    for message in validate(schemas, "describe", {"describe": describe}).get("describe", []):
        fail("describe-schema", message)
    if findings:
        return nothing
    strict = describe["contract_version"] != "1.0"
    log = describe.get("log") or {}
    if log.get("env") in env:
        del env[log["env"]]
        done = run([binary, "describe"], timeout, env)
    has_log = False
    if strict:
        if done is None or done.stderr:
            fail("stderr", "describe wrote to stderr", "describe")
        has_log = check_describe(describe)

    runnable = [c for c in describe["commands"] if c["safe"] and c["profile"] != "exempt"]
    ran = {}
    for command in runnable:
        name = command["name"]
        argv = [binary] + name.split(" ") + command.get("example", [])
        done = run(argv, timeout, env)
        if done is None:
            fail("timeout", f"did not finish in {timeout:g} seconds", name)
            continue
        report = one_object(done.stdout)
        if report is None:
            fail("stdout", "stdout is not one JSON object", name)
            continue
        if strict and done.stderr:
            fail("stderr", "wrote to stderr", name)
        ran[name] = (command, argv, report, done.returncode)

    valid = {}
    for profile, schema in SCHEMA_OF_PROFILE.items():
        of_profile = {name: r[2] for name, r in ran.items() if r[0]["profile"] == profile}
        errors = validate(schemas, schema, of_profile)
        for name, messages in errors.items():
            for message in messages:
                fail("report-schema", message, name)
        valid.update({name: ran[name] for name in of_profile if name not in errors})
    exercised = 0
    for name, (command, argv, report, code) in valid.items():
        check_exit_code(command["profile"], report, code, name)
        if strict:
            check_commands_as_arguments(report, name)
            check_error_kinds(report, name)
        if report["status"] == "not-run":
            kinds = ", ".join(report.get("error_kinds", [])) or "no error_kinds"
            fail("not-run", f"answered not-run ({kinds}), so it was not exercised", name, "warning")
        else:
            exercised += 1
    queries, queries_exercised = check_queries(runnable, binary, timeout, env, schemas, strict, options.query_path, keys)
    if options.require_run and queries and queries_exercised == 0:
        fail("queries-nothing-ran", "every declared query answered not-run")
    if options.require_run and exercised + queries_exercised == 0:
        fail("nothing-ran", "no safe command got further than not-run")

    first = next((c["name"] for c in runnable if c["name"] in valid), None)
    if has_log and first is not None:
        name, (command, argv, report, code) = first, valid[first]
        log_env, log_argv = dict(env), list(argv)
        if "arg" in log:
            log_argv.insert(1 + len(name.split(" ")), log["arg"])
        else:
            log_env[log["env"]] = "1"
        done = run(log_argv, timeout, log_env)
        if done is None:
            fail("timeout", f"did not finish in {timeout:g} seconds with the log on", name)
        else:
            lines = {}
            for number, line in enumerate(done.stderr.splitlines(), start=1):
                value = one_object(line)
                if value is None:
                    fail("log-line", f"line {number} of the log is not one JSON object", name)
                else:
                    lines[f"line {number}"] = value
            for label, messages in validate(schemas, "log-line", lines).items():
                for message in messages:
                    fail("log-line", f"{label} of the log: {message}", name)
            logged = one_object(done.stdout)
            schema = SCHEMA_OF_PROFILE[command["profile"]]
            if logged is None:
                fail("log-changes-report", "stdout is not one JSON object with the log on", name)
            elif validate(schemas, schema, {name: logged}):
                fail("log-changes-report", "the report is not valid with the log on", name)
            elif stable(logged, done.returncode) != stable(report, code):
                fail("log-changes-report", "the report or the exit code changed with the log on", name)

    if strict:
        done = run([binary, "--version"], timeout, env)
        expected = f"{describe['name']} {describe['version']}\n"
        if done is None or done.returncode != 0 or done.stdout != expected:
            fail("version-line", f"--version did not print exactly {expected!r} and exit 0")
        elif done.stderr:
            fail("stderr", "--version wrote to stderr")
    return {
        "commands": len(runnable),
        "exercised": exercised,
        "queries": queries,
        "queries_exercised": queries_exercised,
    }


def emit(report, code):
    json.dump(report, sys.stdout, indent=2)
    sys.stdout.write("\n")
    sys.exit(code)


def not_run(error, kind):
    emit(
        {
            "status": "not-run",
            "error": error,
            "error_kinds": [kind],
            "next_action": None,
            "next_action_reason": None,
            "next_action_argv": None,
            "next_action_inputs": [],
        },
        2,
    )


if __name__ == "__main__":
    try:
        examined = main(sys.argv[1:])
    except CannotRun as error:
        not_run(str(error), error.kind)
    except Exception as error:
        not_run(f"the runner failed: {type(error).__name__}: {error}", "internal")
    blocking = any(finding["severity"] == "error" for finding in findings)
    emit(
        {
            "status": "fail" if blocking else "warn" if findings else "pass",
            "blocking": blocking,
            "findings": findings,
            "examined": examined,
            "next_action": None,
            "next_action_reason": None,
            "next_action_argv": None,
            "next_action_inputs": [],
        },
        1 if blocking else 0,
    )
