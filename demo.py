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


def matrix_demo():
    from hashlib import sha256

    gate = CLI.with_name("release_gate.py")
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)

        def call(*args, check=True):
            return subprocess.run(args, cwd=work, check=check, capture_output=True, text=True)

        def git(*args):
            return call("git", *args).stdout.strip()

        git("init", "-q")
        git("config", "user.name", "Synthetic Demo")
        git("config", "user.email", "demo@example.invalid")
        git("config", "commit.gpgsign", "false")
        (work / "pricing.py").write_text("def total(quantity, unit_price):\n    return quantity * unit_price\n")
        (work / "run_check.py").write_text("""import sys
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, ElementTree
from pricing import total
name, output, label = sys.argv[1:]
examples = {"unit": (2, 9, 18), "integration": (4, 80, 320)}
quantity, price, expected = examples[name]
assert total(quantity, price) == expected
suite = Element("testsuite")
SubElement(suite, "testcase", name=name + "-" + label)
ElementTree(suite).write(output, encoding="utf-8")
""")
        git("add", "pricing.py", "run_check.py")
        git("commit", "-qm", "Candidate")
        commit = git("rev-parse", "HEAD")
        policy = b'{"schema":1,"required_checks":["unit","integration"]}'
        (work / "policy.json").write_bytes(policy)
        (work / "checks").mkdir()

        def produce(name, label, folder="checks"):
            call(sys.executable, str(CLI), "record", "--report", f"{folder}/{name}.xml",
                 "--receipt", f"{folder}/{name}.json", "--", sys.executable, "run_check.py",
                 name, f"{folder}/{name}.xml", label)

        for check in ("unit", "integration"):
            produce(check, "original")
        args = ("--policy", "policy.json", "--policy-sha", sha256(policy).hexdigest(),
                "--checks", "checks", "--commit", commit)
        inspected = call(sys.executable, str(gate), "inspect", *args).stdout
        approval = call(sys.executable, str(gate), "approve", *args, "--approval", "approval.json",
                        "--reviewer", "Synthetic Reviewer",
                        "--evidence-sha", sha256(inspected.encode()).hexdigest()).stdout.strip()
        gate_cmd = (sys.executable, str(gate), "gate", *args, "--approval", "approval.json",
                    "--approval-sha", approval)
        print(call(*gate_cmd).stdout.strip())
        (work / "rerun").mkdir()
        produce("unit", "original", "rerun")
        produce("integration", "rerun", "rerun")
        changed = tuple("rerun" if item == "checks" else item for item in gate_cmd)
        refused = call(*changed, check=False)
        assert refused.returncode == 1 and "approval does not cover" in refused.stderr
        print(refused.stderr.strip())
        git("commit", "--allow-empty", "-qm", "New commit")
        stale = call(*gate_cmd, check=False)
        assert stale.returncode == 1 and "HEAD does not match" in stale.stderr
        print(stale.stderr.strip())
        print("Matrix demo passed: real checks ran; neither report replacement nor commit drift inherited approval.")


if __name__ == "__main__":
    main()
    matrix_demo()
