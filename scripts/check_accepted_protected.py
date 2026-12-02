"""Fail when an accepted RFC is missing from any of the three lists that keep it the maintainer's."""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
garita = (root / ".garita/config.yaml").read_text()
owners = (root / ".github/CODEOWNERS").read_text().splitlines()
urzua = (root / ".urzua/config.yaml").read_text()

failed = False
for record in sorted((root / "docs/rfc").glob("*.md")):
    status = re.search(r"^Status:\s*(\S+)", record.read_text(), re.M)
    if not status or status.group(1) not in ("Accepted", "Superseded"):
        continue
    path = record.relative_to(root).as_posix()
    missing = []
    if f'"{path}"' not in garita:
        missing.append(".garita/config.yaml risk.protected")
    if not any(line.split()[:1] == [f"/{path}"] and len(line.split()) > 1 for line in owners):
        missing.append(".github/CODEOWNERS")
    if f'"{path}"' not in urzua:
        missing.append(".urzua/config.yaml authority gate paths")
    for where in missing:
        print(f"FAIL  {path} is {status.group(1)} but not in {where}", file=sys.stderr)
        failed = True

sys.exit(1 if failed else 0)
