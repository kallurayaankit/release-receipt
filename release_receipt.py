"""Bind fresh JUnit evidence to a Git commit in a trusted CI job."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


class Rejected(ValueError):
    """Evidence cannot support release."""


def git(*args):
    answer = subprocess.run(["git", *args], capture_output=True, text=True)
    if answer.returncode:
        raise Rejected("run inside a readable Git checkout")
    return answer.stdout.strip()


def snapshot():
    if git("status", "--porcelain", "--untracked-files=no"):
        raise Rejected("tracked checkout is dirty; commit or revert changes first")
    return git("rev-parse", "--verify", "HEAD")


def name(element):
    return element.tag.rsplit("}", 1)[-1]


def describe(report):
    if not report.is_file() or report.is_symlink():
        raise Rejected("JUnit report is missing or not a regular file")
    with report.open("rb") as handle:
        raw = handle.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise Rejected("JUnit report exceeds 8 MiB")
    if b"<!doctype" in raw.replace(b"\0", b"").lower():
        raise Rejected("JUnit report must not contain a document type declaration")
    root = ET.fromstring(raw)
    if name(root) not in {"testsuites", "testsuite"}:
        raise Rejected("expected a JUnit testsuite or testsuites document")
    # Follow only suite structure; extension/metadata trees cannot define tests.
    suites = [root]
    cases = []
    while suites:
        suite = suites.pop()
        kind = name(suite)
        for child in suite:
            child_kind = name(child)
            if child_kind == "testsuite":
                suites.append(child)
            elif kind == "testsuite" and child_kind == "testcase":
                cases.append(child)
    if len(cases) != sum(name(element) == "testcase" for element in root.iter()):
        raise Rejected("testcase outside a JUnit testsuite")
    markers = [{name(child) for child in case} for case in cases]
    failures = sum(bool({"failure", "error"} & status) for status in markers)
    skipped = sum("skipped" in status for status in markers)
    if failures or len(cases) == skipped:
        raise Rejected(f"JUnit rejected: {len(cases)} cases, {failures} failed, {skipped} skipped")
    return {"sha256": hashlib.sha256(raw).hexdigest(),
            "tests": len(cases), "skipped": skipped}


def record(report, receipt, command):
    if not command:
        raise Rejected("record requires a test command after --")
    if report.exists() or report.is_symlink() or receipt.exists() or receipt.is_symlink():
        raise Rejected("use fresh paths for both the JUnit report and receipt")
    commit = snapshot()
    result = subprocess.run(command)
    if result.returncode:
        raise Rejected(f"test command exited {result.returncode}")
    if snapshot() != commit:
        raise Rejected("HEAD changed during the test command")
    evidence = describe(report)
    # Link a fully written temporary file into place without overwriting anything.
    with tempfile.TemporaryDirectory(dir=receipt.parent) as directory:
        staged = Path(directory) / "receipt"
        staged.write_text(json.dumps({"schema": 1, "commit": commit, "junit": evidence},
                                     sort_keys=True, indent=2) + "\n", encoding="utf-8")
        os.link(staged, receipt)
    return commit


def verify(report, receipt):
    commit = snapshot()
    with receipt.open("rb") as handle:
        raw = handle.read(4097)
    if len(raw) > 4096:
        raise Rejected("receipt exceeds 4 KiB")
    record_data = json.loads(raw)
    if type(record_data) is not dict or type(record_data.get("schema")) is not int:
        raise Rejected("invalid receipt schema")
    if record_data.get("commit") != commit:
        raise Rejected("receipt commit does not match checkout HEAD")
    observed = {"schema": 1, "commit": commit, "junit": describe(report)}
    if json.dumps(record_data, sort_keys=True) != json.dumps(observed, sort_keys=True):
        raise Rejected("report bytes or test counts do not match receipt")
    return commit


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("record", "verify"):
        sub = commands.add_parser(action)
        sub.add_argument("--report", required=True, type=Path)
        sub.add_argument("--receipt", required=True, type=Path)
        if action == "record":
            sub.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    try:
        if args.action == "record":
            command = args.command[1:] if args.command[:1] == ["--"] else []
            commit = record(args.report, args.receipt, command)
        else:
            commit = verify(args.report, args.receipt)
    except (ValueError, OSError, ET.ParseError) as exc:
        print(f"REJECT: {exc}", file=sys.stderr)
        return 1
    print(f"PASS: {args.action} {commit}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
