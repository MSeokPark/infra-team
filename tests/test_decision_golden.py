"""Golden parity for policy.decision(): its outputs over every saved report and example are pinned."""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "infra-team" / "scripts"))
import policy  # noqa: E402

# Recompute with: python3 -c "import tests.test_decision_golden as t; print(t.digest())" after an intended change.
EXPECTED = "44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a"


def reports():
    # Only the bundled examples: saved eval results stay out of the repository.
    files = sorted(ROOT.glob("skills/infra-team/examples/*.json"))
    for path in files:
        report = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(report, dict) and "schema_version" in report:
            yield path.relative_to(ROOT).as_posix(), report


def variants(report):
    yield "base", report
    changed = copy.deepcopy(report)
    changed["audit"] = None
    yield "no_audit", changed
    yield "as_schema2", {**copy.deepcopy(report), "schema_version": 2}
    changed = copy.deepcopy(report)
    if isinstance(changed.get("audit"), dict):
        changed["audit"]["evidence_classes"] = None
    yield "no_classes", changed
    yield "persist_null", {**copy.deepcopy(report), "persistent_data": None}


def outputs():
    result = {}
    for name, report in reports():
        for variant, data in variants(report):
            for legacy in (True, False):
                for digest in (None, data.get("snapshot")):
                    key = f"{name}|{variant}|{legacy}|{digest is not None}"
                    try:
                        result[key] = policy.decision(copy.deepcopy(data), data.get("profile"), digest, None,
                                                      permit_legacy=legacy)
                    except Exception as error:  # the error text is part of the pinned behaviour
                        result[key] = f"{type(error).__name__}: {error}"
    return result


def digest():
    blob = json.dumps(outputs(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class DecisionGoldenTests(unittest.TestCase):
    def test_decision_outputs_are_unchanged(self):
        self.assertEqual(digest(), EXPECTED, "decision() output changed; if intended, update EXPECTED")


if __name__ == "__main__":
    unittest.main()
