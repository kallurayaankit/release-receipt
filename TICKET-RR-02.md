# RR-02: Require every check and a fresh human sign-off

## Outcome
Reject a release if any policy-required test receipt is missing, stale, or modified,
or if the prior approval belongs to different evidence. Retain the single-check CLI.

## Contract
Inputs are a separately pinned policy, named v1 producer receipts and JUnit files,
the candidate checkout, and a separately pinned human approval. The decision is
self-attested, not a signature. Reject extra evidence, policy drift, tracked changes,
and unexpected Git revision changes. Never deploy or auto-merge.

## Verification
Run `python3 -m unittest -v` and `python3 demo.py`; the latter demonstrates a
valid gate, stale approval on changed same-commit evidence, and stale commit.
