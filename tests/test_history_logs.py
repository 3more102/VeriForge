"""Verify that archived evidence stays associated with a particular run."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from veriforge.cli import _init_project, main
from veriforge.history import list_runs
from veriforge.project import load_project
from veriforge.runner import _write_result


def run_result(scenario="seed_1"):
    return {
        "started_at": "2026-12-19T09:00:00+00:00",
        "simulator": "icarus",
        "top_module": "tb_top",
        "status": "passed",
        "scenario": scenario,
        "tests": [{"id": "smoke", "status": "pass"}],
    }


class HistoryLogTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = _init_project(Path(scratch.name) / "demo")
        self.project = load_project(self.root)

    def test_later_same_case_run_preserves_earlier_transcript(self):
        one = "VFTEST: smoke PASS first run\n"
        two = "VFTEST: smoke PASS second run\n"
        _write_result(self.project, run_result(), one)
        _write_result(self.project, run_result(), two)
        new, old = list_runs(self.root)
        self.assertNotEqual(old["log_path"], new["log_path"])
        self.assertEqual((self.root / old["log_path"]).read_bytes(), one.encode())
        self.assertEqual((self.root / new["log_path"]).read_bytes(), two.encode())
        self.assertEqual((self.root / "logs/icarus-seed_1.log").read_text(), two)
        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["history", str(self.root)]), 0)
        self.assertIn(str(self.root / old["log_path"]), output.getvalue())
        self.assertIn(str(self.root / new["log_path"]), output.getvalue())

    def test_identical_transcripts_share_an_archive_across_cases(self):
        transcript = "same complete transcript\n"
        for name in ("seed_1", "seed_2"):
            _write_result(self.project, run_result(name), transcript)
        new, old = list_runs(self.root)
        self.assertEqual(old["log_path"], new["log_path"])
        self.assertEqual((self.root / old["log_path"]).read_bytes(), transcript.encode())
        self.assertEqual(len(list((self.root / ".veriforge/logs").glob("*.log"))), 1)

    def test_archive_failure_keeps_latest_alias_without_recording_wrong_path(self):
        result = run_result()
        transcript = "latest transcript\n"
        with patch("tempfile.NamedTemporaryFile",
                   side_effect=OSError("archive disk full")):
            _write_result(self.project, result, transcript)
        self.assertEqual(list_runs(self.root), [])
        self.assertIn("archive disk full", result["history_error"])
        self.assertEqual((self.root / "logs/icarus-seed_1.log").read_text(), transcript)
        self.assertTrue((self.root / ".veriforge/run.json").is_file())
