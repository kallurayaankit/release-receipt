"""Show a trusted green report rejected against a different commit."""
from pathlib import Path
import subprocess
import sys
import tempfile

CLI = Path(__file__).with_name("release_receipt.py").resolve()


def main():
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)

        def run(*args, **kwargs):
            return subprocess.run(args, cwd=work, **kwargs)

        run("git", "init", "-q", check=True)
        run("git", "config", "user.name", "Release Receipt Demo", check=True)
        run("git", "config", "user.email", "demo@example.invalid", check=True)
        run("git", "commit", "--allow-empty", "-qm", "Tested release", check=True)
        args = ("--report", "junit.xml", "--receipt", "receipt.json")
        fixture = "<testsuite><testcase name='sample smoke test'/></testsuite>"
        run(sys.executable, str(CLI), "record", *args, "--", sys.executable, "-c",
            f"from pathlib import Path; Path('junit.xml').write_text({fixture!r})", check=True)
        run(sys.executable, str(CLI), "verify", *args, check=True)
        run("git", "commit", "--allow-empty", "-qm", "Untested release", check=True)
        refused = run(sys.executable, str(CLI), "verify", *args,
                      capture_output=True, text=True)
        if refused.returncode != 1 or "receipt commit does not match" not in refused.stderr:
            raise RuntimeError(f"Expected stale evidence rejection: {refused}")
        print(refused.stderr.strip())
        print("Demo passed: the same green report cannot vouch for a different commit.")


if __name__ == "__main__":
    main()
