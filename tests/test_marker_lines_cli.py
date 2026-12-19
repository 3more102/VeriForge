"""Physical test-marker line boundaries in the CLI runner."""

import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

from veriforge.cli import _init_project, main
from veriforge.history import list_runs
from veriforge.runner import parse_test_markers


class MarkerLineTests(unittest.TestCase):
    def test_adjacent_pass_then_failure_cannot_report_pass(self):
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=newline), tempfile.TemporaryDirectory() as directory:
                root = _init_project(Path(directory) / "demo")

                def simulate(command, **kwargs):
                    if command[0] == "/usr/bin/verilator":
                        (root / ".veriforge/build/Vtb_top").write_text("fixture executable")
                        return CompletedProcess(command, 0, "build succeeded\n")
                    return CompletedProcess(
                        command, 0, f"VFTEST: first PASS{newline}"
                        f"VFTEST: second FAIL expected 1, got 0{newline}"
                    )

                with patch("veriforge.runner.shutil.which", return_value="/usr/bin/verilator"), \
                     patch("veriforge.runner.subprocess.run", side_effect=simulate), \
                     redirect_stdout(StringIO()):
                    code = main(["run", str(root)])

                self.assertEqual(code, 1)
                result = json.loads((root / ".veriforge/run.json").read_text())
                self.assertEqual(result["status"], "failed")
                self.assertEqual(result["tests"], [
                    {"id": "first", "status": "pass", "detail": ""},
                    {"id": "second", "status": "fail", "detail": "expected 1, got 0"},
                ])
                history = list_runs(root)
                self.assertEqual((history[0]["test_count"], history[0]["passed_tests"]), (2, 1))

    def test_adjacent_passing_markers_keep_their_own_details(self):
        self.assertEqual(parse_test_markers("VFTEST: alpha PASS\nVFTEST:\tbeta\tPASS details"), [
            {"id": "alpha", "status": "pass", "detail": ""},
            {"id": "beta", "status": "pass", "detail": "details"},
        ])
