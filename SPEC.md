# Release Receipt
A deterministic gate for a trusted CI job: run the specified verifier inside a Git checkout, record the exact commit and JUnit bytes, and reject false-green, stale, missing or modified evidence before a release handoff.
- Accept standard JUnit testsuite/testsuites and count actual testcase nodes, never summary attributes.
- Require a nonempty suite with at least one executed test and no failures or errors.
- Record only a successful command, a fresh report, and the same clean tracked checkout before and after.
- Validate the complete receipt against current HEAD and the supplied JUnit report. Exit nonzero on every rejection.
- Scope: release_receipt.py, test_release_receipt.py, demo.py, README.md, SPEC.md. Standard library only.
- Non-goals: running untrusted PR commands with secrets, signing receipts, protecting against a malicious CI writer, deploying or authorizing a merge.
- Verification: python3 -m unittest -v, including disposable Git repos and CLI exit status.
- CI: run the same test suite and isolated demo from a read-only GitHub Actions job.
