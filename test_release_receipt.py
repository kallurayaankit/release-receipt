from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).with_name("release_receipt.py").resolve()
GREEN = "<testsuite><testcase name='checkout'/></testsuite>"


class GateTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.repo = Path(work.name)
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Test")
        (self.repo / "app").write_text("v1")
        self.git("add", "app")
        self.git("commit", "-qm", "initial")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, check=True,
                              capture_output=True, text=True)

    def cli(self, action, *args):
        return subprocess.run([sys.executable, str(CLI), action, "--report", "report.xml",
                               "--receipt", "receipt.json", *args], cwd=self.repo,
                              capture_output=True, text=True)

    def record(self, xml=GREEN, extra=""):
        return self.cli("record", "--", sys.executable, "-c",
                        f"from pathlib import Path; Path('report.xml').write_text({xml!r}); {extra}")

    def reject(self, result, reason):
        self.assertEqual(result.returncode, 1, result)
        self.assertIn(reason, result.stderr)

    def test_valid_then_replay_on_new_commit(self):
        self.assertEqual(self.record().returncode, 0)
        self.assertEqual(self.cli("verify").returncode, 0)
        self.git("commit", "--allow-empty", "-qm", "different release")
        self.reject(self.cli("verify"), "commit does not match")

    def test_bit_change_with_same_test_counts(self):
        self.assertEqual(self.record().returncode, 0)
        (self.repo / "report.xml").write_text(GREEN + "\n")
        self.reject(self.cli("verify"), "report bytes")

    def test_failed_test_under_false_green_summary(self):
        self.reject(self.record("<testsuite failures='0'><testcase><failure/></testcase></testsuite>"),
                    "1 failed")
        self.assertFalse((self.repo / "receipt.json").exists())

    def test_empty_with_false_summary(self):
        self.reject(self.record("<testsuite tests='9'/>"), "0 cases")

    def test_case_in_metadata_cannot_make_report_green(self):
        xml = "<testsuite><metadata><testcase/></metadata></testsuite>"
        self.reject(self.record(xml), "testcase outside a JUnit testsuite")
        self.assertFalse((self.repo / "receipt.json").exists())

    def test_stray_case_rejected_even_with_valid_case(self):
        xml = "<testsuites><testsuite><testcase/></testsuite><testcase/></testsuites>"
        self.reject(self.record(xml), "testcase outside a JUnit testsuite")

    def test_namespaced_nested_suites_are_supported(self):
        xml = ("<testsuites xmlns='urn:example:junit'><testsuite><testsuite>"
               "<testcase/></testsuite></testsuite></testsuites>")
        self.assertEqual(self.record(xml).returncode, 0)
        self.assertEqual(self.cli("verify").returncode, 0)

    def test_skipped_only(self):
        self.reject(self.record("<testsuite><testcase><skipped/></testcase></testsuite>"), "1 skipped")

    def test_nonzero_command_with_green_report(self):
        self.reject(self.record(extra="raise SystemExit(42)"), "exited 42")

    def test_dirty_checkout(self):
        (self.repo / "app").write_text("dirty")
        self.reject(self.record(), "checkout is dirty")

    def test_command_makes_tracked_change(self):
        self.reject(self.record(extra="Path('app').write_text('dirty')"), "checkout is dirty")

    def test_preexisting_report(self):
        (self.repo / "report.xml").write_text(GREEN)
        self.reject(self.record(), "fresh paths")

    def test_document_type_rejected(self):
        self.reject(self.record("<!DOCTYPE testsuite>" + GREEN), "document type")

    def test_missing_report(self):
        self.reject(self.cli("record", "--", sys.executable, "-c", "pass"), "report is missing")

    def test_no_overwrite_existing_receipt(self):
        (self.repo / "receipt.json").write_text("existing")
        self.reject(self.record(), "fresh paths")
        self.assertEqual((self.repo / "receipt.json").read_text(), "existing")

    def test_report_symlink_rejected(self):
        self.reject(self.record(extra="Path('report.xml').rename('other.xml'); "
                                "Path('report.xml').symlink_to('other.xml')"), "regular file")
