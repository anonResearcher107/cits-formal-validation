"""Small, independent regression tests for the three research questions."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import artifact
import report
from usecase import replay, verify


class MaskTests(unittest.TestCase):
    def test_exact_target(self):
        target = artifact.inspect_mask(153)
        self.assertEqual((target["Q"], target["R"]), (9, 9))
        self.assertTrue(target["tests"]["exact"])
        self.assertFalse(target["tests"]["mutant_diff"])

    def test_stale_request(self):
        stale = artifact.inspect_mask(157)
        self.assertEqual(stale["extra"], ["q21"])
        self.assertEqual(stale["missing"], [])
        self.assertTrue(stale["tests"]["graph"])
        self.assertFalse(stale["tests"]["paired"])

    def test_swapped_destinations(self):
        # R = 9, Q = 6. Four links and a matching graph still allow both wrong requests.
        row = artifact.inspect_mask(150)
        self.assertTrue(row["tests"]["count_graph"])
        self.assertEqual(row["extra"], ["q12", "q21"])
        self.assertEqual(row["missing"], ["q11", "q22"])

    def test_mask_bounds(self):
        for value in (-1, 256):
            with self.assertRaises(ValueError):
                artifact.inspect_mask(value)


class StudyTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.path = Path(workspace.name)
        self.enterContext(patch.object(replay, "OUT", self.path))
        self.patches = {p["case"]: p for p in report.load(artifact.STUDY / "patches.json")}

    def test_minimal_changes(self):
        changes = artifact.profile_changes(replay)
        self.assertEqual(changes["onboard"]["remove"], [])
        self.assertEqual(changes["migrate"]["remove"], ["q21", "r21"])
        self.assertEqual(changes["migrate"]["preserve"], ["q11", "r11"])

    def test_two_valid_controls(self):
        for name in ("onboard", "migrate"):
            self.assertTrue(replay.apply_patch(self.patches[name])["ready"])

    def test_wrong_clause_only(self):
        result = replay.apply_patch(self.patches["onboard-wrong-source"])
        self.assertTrue(result["graph_ok"])
        self.assertEqual(result["missing"] + result["extra"], [])
        self.assertEqual(result["unsupported"], ["+r21"])
        self.assertFalse(result["ready"])

    def test_omitted_removal_only(self):
        result = replay.apply_patch(self.patches["migrate-stale-request"])
        self.assertTrue(result["graph_ok"])
        self.assertFalse(result["ready"])
        self.assertEqual(result["unsupported"], [])
        self.assertEqual(result["extra"], ["q21"])

    def test_graph_discrepancies(self):
        for name in ("onboard-omission", "migrate-retain-old"):
            self.assertFalse(replay.apply_patch(self.patches[name])["graph_ok"])

    def test_invalid_operation_preconditions(self):
        base = self.patches["onboard"]
        for op in ("+q11", "-q22", "+r33", "+q21", "?q22"):
            invalid = dict(base, edits=base["edits"] + [[op, "P1", "6.2.3.4.1"]])
            with self.subTest(op=op), self.assertRaises(ValueError):
                replay.apply_patch(invalid)
        self.assertFalse((self.path / "onboard.json").exists())

    def test_asymmetric_witness(self):
        witness = artifact.mutation_witness(replay, self.path)
        self.assertEqual(witness["extra_arcs"],
                         [("E1:replyUnavailable", "A2:validationBlocked")])
        self.assertNotIn("r21", witness["links"])

    def test_inverse_association_corruption(self):
        model = report.load(artifact.ARCHIVE / "P0.json")
        model["assets"]["1"]["associated_assets"]["senders"]["0"] = "A2"
        artifact.save(self.path / "tampered.json", model)
        with patch.object(verify, "RESULTS", self.path), self.assertRaises(AssertionError):
            verify.links("tampered")

    def test_replay_does_not_overwrite(self):
        with self.assertRaisesRegex(ValueError, "already exists"):
            artifact.reproduce(self.path)

    def test_output_mismatch(self):
        baseline, regenerated = self.path / "base", self.path / "run"
        baseline.mkdir()
        regenerated.mkdir()
        artifact.save(baseline / "summary.json", {"graph": 16})
        artifact.save(regenerated / "summary.json", {"graph": 15})
        with self.assertRaisesRegex(ValueError, "summary.json"):
            artifact.check_files(baseline, regenerated)
