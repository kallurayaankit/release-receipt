"""Verify a full check matrix and a separately pinned human decision."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET

from release_receipt import Rejected, describe, snapshot


def require(condition, message):
    if not condition:
        raise Rejected(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate JSON field')
        result[key] = value
    return result


def read_json(path, pinned=None):
    require(path.is_file() and not path.is_symlink(), f'not a regular input: {path}')
    with path.open('rb') as handle:
        raw = handle.read(65537)
    require(len(raw) <= 65536, 'JSON input too large')
    if pinned is not None:
        require(digest(raw) == pinned, f'fingerprint mismatch: {path.name}')
    return json.loads(raw, object_pairs_hook=unique)


def candidate(policy_file, policy_sha, checks, expected_commit):
    require(snapshot() == expected_commit, 'checkout HEAD does not match candidate commit')
    policy = read_json(policy_file, policy_sha)
    require(type(policy) is dict and set(policy) == {'schema', 'required_checks'}
            and type(policy['schema']) is int and policy['schema'] == 1, 'invalid policy schema')
    names = policy['required_checks']
    require(type(names) is list and 1 <= len(names) <= 32 and all(
        type(n) is str and re.fullmatch(r'[a-z][a-z0-9_-]{0,63}', n) for n in names)
        and len(names) == len(set(names)), 'invalid required check list')
    expected = {f'{name}.{ext}' for name in names for ext in ('xml', 'json')}
    require(checks.is_dir() and not checks.is_symlink()
            and {p.name for p in checks.iterdir()} == expected, 'missing or unexpected check files')
    proofs = {}
    for name in sorted(names):
        report = describe(checks / f'{name}.xml')
        producer = read_json(checks / f'{name}.json')
        require(canonical(producer) == canonical(dict(schema=1, commit=expected_commit, junit=report)),
                f'{name}: producer evidence does not match report and commit')
        proofs[name] = report
    require(snapshot() == expected_commit, 'checkout changed during verification')
    return dict(schema=1, commit=expected_commit, policy_sha256=policy_sha, checks=proofs)


def name(value):
    require(type(value) is str and 0 < len(value.strip()) <= 120
            and value.isprintable(), 'invalid reviewer name')
    return value.strip()


def approve(value, path, reviewer):
    event = dict(schema=1, evidence_sha256=digest(canonical(value)), reviewer=name(reviewer),
                 commit=value['commit'], approved_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                 assurance='self-attested')
    raw = canonical(event)
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        staged = Path(folder) / 'approval.json'
        staged.write_bytes(raw)
        os.link(staged, path)
    return digest(raw)


def gate(value, path, pinned):
    approval = read_json(path, pinned)
    require(type(approval) is dict and set(approval) == {
        'schema', 'commit', 'evidence_sha256', 'reviewer', 'approved_at', 'assurance'
    }, 'invalid approval fields')
    require(type(approval['schema']) is int and approval['schema'] == 1
            and approval['commit'] == value['commit']
            and approval['evidence_sha256'] == digest(canonical(value))
            and approval['assurance'] == 'self-attested', 'approval does not cover current evidence')
    stamp = dt.datetime.fromisoformat(approval['approved_at'])
    require(stamp.utcoffset() == dt.timedelta(0), 'approval timestamp must be UTC')
    return name(approval['reviewer'])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='mode', required=True)
    for mode in ('inspect', 'approve', 'gate'):
        parser = sub.add_parser(mode)
        parser.add_argument('--policy', type=Path, required=True)
        parser.add_argument('--policy-sha', required=True)
        parser.add_argument('--checks', type=Path, required=True)
        parser.add_argument('--commit', required=True)
        if mode != 'inspect':
            parser.add_argument('--approval', type=Path, required=True)
        if mode == 'approve':
            parser.add_argument('--reviewer', required=True)
            parser.add_argument('--evidence-sha', required=True)
        if mode == 'gate':
            parser.add_argument('--approval-sha', required=True)
    v = cli.parse_args()
    try:
        evidence = candidate(v.policy, v.policy_sha, v.checks, v.commit)
        if v.mode == 'inspect':
            print(canonical(evidence).decode(), end='')
        elif v.mode == 'approve':
            require(digest(canonical(evidence)) == v.evidence_sha,
                    'evidence changed since human inspection')
            print(approve(evidence, v.approval, v.reviewer))
        else:
            reviewer = gate(evidence, v.approval, v.approval_sha)
            print(f'Gate passed for {v.commit}; self-attested reviewer: {reviewer}')
    except (OSError, ValueError, TypeError, ET.ParseError) as error:
        cli.exit(1, f'Release gate rejected: {error}\n')


if __name__ == '__main__':
    main()
