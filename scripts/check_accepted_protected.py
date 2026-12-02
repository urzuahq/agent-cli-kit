"""Fail when an accepted RFC is missing from any of the three lists that keep it the maintainer's."""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def lines(path):
    return [line.split("#", 1)[0] for line in (root / path).read_text().splitlines()]


garita = lines(".garita/config.yaml")
owners = lines(".github/CODEOWNERS")
urzua = lines(".urzua/config.yaml")


def in_list_item(text, path):
    return any(re.fullmatch(rf'\s*-\s*"{re.escape(path)}"\s*', line) for line in text)


def in_gate_paths(text, path):
    return any(
        re.match(r"\s*-?\s*paths:\s*\[", line) and f'"{path}"' in line for line in text
    )


def owned(text, path):
    return any(line.split()[:1] == [f"/{path}"] and len(line.split()) > 1 for line in text)


failed = False
for record in sorted((root / "docs/rfc").glob("*.md")):
    status = re.search(r'^status:\s*"?([A-Za-z]+)"?', record.read_text(), re.M | re.I)
    if not status or status.group(1).lower() not in ("accepted", "superseded"):
        continue
    path = record.relative_to(root).as_posix()
    missing = []
    if not in_list_item(garita, path):
        missing.append(".garita/config.yaml risk.protected")
    if not owned(owners, path):
        missing.append(".github/CODEOWNERS")
    if not in_gate_paths(urzua, path):
        missing.append(".urzua/config.yaml authority gate paths")
    for where in missing:
        print(f"FAIL  {path} is {status.group(1)} but not in {where}", file=sys.stderr)
        failed = True

sys.exit(1 if failed else 0)
