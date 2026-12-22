"""The `no-turkish` command, run by pre-commit with the files to check."""

import argparse
import sys
from pathlib import Path

from motion_policy import PolicyError
from motion_policy.policy import POLICY_FILE, check_files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="no-turkish",
        description=f"Print `file:line: token` for each Turkish letter or Turkish word; exit 1 on any. Exempt paths: {POLICY_FILE}.",
    )
    parser.add_argument("files", nargs="*", type=Path, help="files to check, relative to the repo root")
    arguments = parser.parse_args(argv)
    if not arguments.files:
        print("error: no file to check; pass the files, e.g. from `git ls-files`", file=sys.stderr)
        return 2
    try:
        findings = check_files(arguments.files, Path(POLICY_FILE))
    except PolicyError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for finding in findings:
        print(finding)
    return 1 if findings else 0
