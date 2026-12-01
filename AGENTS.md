# Release Receipt contributor instructions

Run `python3 -m unittest -v` and `python3 demo.py` before proposing a merge.
Preserve fail-closed behavior; a report from another commit or a false-green
summary must not pass. Keep runtime dependencies at zero. Treat CI output as
trusted only within the documented boundary. Do not include third-party
repositories, private fixtures, secrets, or another project's evidence in reviews.
Never claim a Qodo review ran unless its result covers this project.
