"""CLI regression coverage for the manifest's canonical seed field."""

import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from veriforge.cli import _init_project, main
from veriforge.project import load_project


class RegressionSeedCLI(unittest.TestCase):
    def run_case(self, contents):
        with tempfile.TemporaryDirectory() as directory:
            root = _init_project(Path(directory) / "demo")
            project = load_project(root)
            project.regression_file.write_text(contents, encoding="utf-8")
            stderr, stdout = StringIO(), StringIO()
            result = {
                "status": "passed", "simulator": "icarus", "run_id": 1,
                "tests": [], "waveform": None, "message": None,
            }
            with patch("veriforge.regression.run_simulation", return_value=(0, result)) as simulate, \
                 redirect_stderr(stderr), redirect_stdout(stdout):
                code = main(["regress", str(root)])
            summary_file = root / ".veriforge" / "regression.json"
            summary = json.loads(summary_file.read_text()) if summary_file.is_file() else None
            return code, simulate.call_args, stdout.getvalue(), stderr.getvalue(), summary

    def test_runtime_arguments_cannot_supply_or_duplicate_the_reserved_seed(self):
        for arguments in ('arguments=["+veriforge_seed=19"]\n',
                          'seed=5\narguments=["+veriforge_seed"]\n',
                          'seed=5\narguments=["+veriforge_seed=19"]\n'):
            with self.subTest(arguments=arguments):
                code, call, stdout, stderr, summary = self.run_case(
                    "[[case]]\nname='repro'\n" + arguments
                )
                self.assertEqual(code, 2)
                self.assertIsNone(call)
                self.assertEqual(stdout, "")
                self.assertIn("set the case's seed field instead", stderr)
                self.assertIsNone(summary)

    def test_zero_seed_and_unrelated_plusargs_are_recorded(self):
        code, call, stdout, stderr, summary = self.run_case(
            "[[case]]\nname='repro'\nseed=0\narguments=['+veriforge_seed_aux=5']\n"
        )
        self.assertEqual(code, 0, stderr)
        self.assertEqual(call.kwargs["seed"], 0)
        self.assertEqual(call.kwargs["runtime_args"], ["+veriforge_seed_aux=5", "+veriforge_seed=0"])
        self.assertIn("repro seed=0: passed", stdout)
        self.assertEqual(summary["cases"][0]["seed"], 0)
