import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

class ReleaseCheckTests(unittest.TestCase):
    def test_release_cli_isolated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = root / "report.json"
            forbidden = root / "must-not-create"
            env = dict(os.environ, SPARETRACK_DATA_DIR=str(forbidden))
            result = subprocess.run([sys.executable, "main.py", "--self-test", str(report)],
                                    cwd=Path(__file__).resolve().parents[1], env=env,
                                    capture_output=True, text=True, timeout=60)
            payload = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(result.returncode, 0, (payload, result.stderr))
            self.assertEqual(payload["status"], "ok")
            self.assertEqual(len(payload["checks"]), 6)
            self.assertFalse(forbidden.exists())
