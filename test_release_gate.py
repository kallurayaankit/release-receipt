import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import release_gate as gate


class GateTest(unittest.TestCase):
    def test_matrix_and_approval_are_bound(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            policy = root / 'policy.json'
            policy.write_bytes(gate.canonical(dict(schema=1, required_checks=['unit','integration'])))
            pin = gate.digest(policy.read_bytes())
            checks = root / 'checks'
            checks.mkdir()
            commit = 'a' * 40

            def put(name, case, rev=commit):
                xml = checks / f'{name}.xml'
                xml.write_text(f'<testsuite><testcase name="{case}"/></testsuite>')
                (checks / f'{name}.json').write_bytes(gate.canonical(dict(
                    schema=1, commit=rev, junit=gate.describe(xml))))

            put('unit', 'A')
            with patch.object(gate, 'snapshot', return_value=commit):
                def inspect():
                    return gate.candidate(policy, pin, checks, commit)

                with self.assertRaisesRegex(ValueError, 'missing'):
                    inspect()
                put('integration', 'B', 'b' * 40)
                with self.assertRaisesRegex(ValueError, 'does not match'):
                    inspect()
                put('integration', 'B')
                evidence = inspect()
                approval = root / 'approval.json'
                receipt = gate.approve(evidence, approval, 'Reviewer')
                self.assertEqual(gate.gate(evidence, approval, receipt), 'Reviewer')
                with self.assertRaises(FileExistsError):
                    gate.approve(evidence, approval, 'Another')
                with self.assertRaisesRegex(ValueError, 'fingerprint'):
                    gate.gate(evidence, approval, '0' * 64)
                put('integration', 'different B')
                with self.assertRaisesRegex(ValueError, 'does not cover'):
                    gate.gate(inspect(), approval, receipt)
                policy.write_text('{}')
                with self.assertRaisesRegex(ValueError, 'fingerprint'):
                    inspect()

    def test_noncanonical_records_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'record.json'
            path.write_text('{"schema":1,"schema":2}')
            with self.assertRaisesRegex(ValueError, 'duplicate JSON field'):
                gate.read_json(path)
