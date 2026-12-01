# RR-01: Count tests only in JUnit suites

A release report may include extension or metadata nodes. A testcase nested under
an unrelated node must not count as executed evidence, including when there are
also legitimate test cases.

- Keep accepting direct testcase children of testsuite nodes, including nested
  suites and namespace-qualified reports.
- Reject a testcase found outside a recognised suite, and produce no receipt.
- Keep the CLI and schema unchanged; use the Python standard library.
- Add regressions for malformed placement and nested/namespaced suites. Run the
  README test and demo commands from a clean checkout.
