# Release Receipt

**A green test report can be real and still belong to the wrong release.**

Release Receipt is a small Python CLI for a trusted CI pipeline. It runs a test command in a clean tracked Git checkout, then records the exact commit and SHA-256 of a fresh JUnit report. A later step can verify those same bytes against the commit it is about to release. A nonzero exit means stop and investigate, not retry until green.

## Try it

Requires Python 3.10+ and Git. No runtime packages. From a clean committed checkout:

```sh
python3 -m unittest -v
python3 demo.py
```

The demo works entirely in a disposable Git repository. It produces a small passing JUnit fixture, verifies it, advances HEAD without changing the report, then shows the old receipt being rejected. It does not touch your source or deploy anything.

## Use it with your tests

```sh
work="$(mktemp -d)"
python3 release_receipt.py record --report "$work/junit.xml" --receipt "$work/receipt.json" -- \
  python3 -m pytest --junitxml="$work/junit.xml"
python3 release_receipt.py verify --report "$work/junit.xml" --receipt "$work/receipt.json"
```

The example assumes pytest is already installed and the checkout contains tests. In CI, transfer both files via the trusted build's artifact channel and run `verify` from the release checkout. Hand off only on exit 0. Older or edited artifacts, missing/empty/all-skipped reports, failed tests, and an unsuccessful runner fail closed.

## Scope and trust

The receipt is unsigned. It is a consistency check, not a provenance attestation. Anyone who can rewrite both artifacts can forge a receipt. The runner, test command, tool revision and artifact channel must be trusted. Untracked files are ignored by the clean-tree check; use a fresh isolated CI checkout and keep generated artifacts outside it. The project does not prove suite relevance or test effectiveness and does not deploy, merge or approve releases.

## Hackathon disclosure

This is a standalone entry built during the event by Ankit Kalluraya with OpenAI Codex assistance. It contains no code, benchmark or data from a prior project. All demo data is synthetic. Qodo-specific review evidence, if any, is recorded separately; deterministic tests are not attributed to Qodo.

## Release gate: named checks and human sign-off

In the candidate checkout, use the original `record` command in trusted test jobs
to produce `unit.xml` / `unit.json`, `integration.xml` / `integration.json`, or
the equivalent pair for every configured check. Put only these files in the
check directory. The protected policy can be as simple as
`{"schema":1,"required_checks":["unit","integration"]}`.

Run `release_gate.py inspect --policy PATH --policy-sha SHA256 --checks DIRECTORY
--commit FULL_GIT_ID` and save its output as `evidence.json` outside the check
directory. After inspecting it, run `approve` with the same inputs plus
`--approval PATH --reviewer NAME --evidence-sha SHA256_OF_EVIDENCE_JSON`.
Retain the emitted approval fingerprint separately. For the final verification,
run `gate` with the same candidate inputs, `--approval PATH` and
`--approval-sha RETAINED_SHA256`.

Pin the policy, candidate commit, and approval through trusted channels, not
by recomputing pins from potentially replaced files just before the gate.
The check names express the policy of your trusted producer: this tool cannot
prove a command really ran from a JSON file alone. Approval records the
reviewer's declared name; it is not identity authentication or authorization
to deploy. Run `python3 demo.py` to reproduce successful and blocked cases.
