"""Bundled examples must keep producing the decision and exit code the README promises."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "skills" / "infra-team" / "scripts" / "policy.py"
EXAMPLES = ROOT / "examples"

# (report, candidate, expected decision) -- all examples are schema 2 without a live receipt.
CASES = [
    ("decision.json", "candidate.md", "CONDITIONAL"),
    ("blocked-review.json", "blocked-candidate.md", "REJECT"),
    ("synthetic-ready.json", "synthetic-ready.md", "CONDITIONAL"),
]
EXIT = {"APPROVE": 0, "CONDITIONAL": 2, "REJECT": 3}


class ExampleTests(unittest.TestCase):
    def test_every_example_json_is_covered(self):
        covered = {case[0] for case in CASES}
        self.assertEqual(covered, {path.name for path in EXAMPLES.glob("*.json")})

    def test_examples_produce_documented_decisions(self):
        for report, candidate, expected in CASES:
            with self.subTest(report=report):
                data = json.loads((EXAMPLES / report).read_text(encoding="utf-8"))
                command = [sys.executable, "-B", str(POLICY), "check", str(EXAMPLES / report),
                           "--profile", data["profile"], "--candidate", str(EXAMPLES / candidate)]
                result = subprocess.run(command, capture_output=True, encoding="utf-8", check=False)
                self.assertEqual(result.returncode, EXIT[expected], result.stderr)
                output = json.loads(result.stdout)
                self.assertEqual(output["decision"], expected)
                self.assertNotEqual(output["decision"], "APPROVE")


if __name__ == "__main__":
    unittest.main()
