"""Coverage import must preserve distinct points at shared source locations."""
import csv
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from veriforge.scanner import StaticEvidence
from veriforge.ucis import import_ucis_file


class UcisBinIdentityTests(unittest.TestCase):
    def import_rows(self, *instances):
        xml = ("<UCIS><sourceFiles><sourceFile id='1' fileName='tb/top.sv'/>"
               "</sourceFiles>" + "".join(instances) + "</UCIS>")
        static = StaticEvidence()
        static.coverage_ids["REQ-01"] = ["combined"]
        with tempfile.TemporaryDirectory() as folder:
            project = SimpleNamespace(root=Path(folder))
            fixture = project.root / "coverage.xml"
            fixture.write_text(xml, encoding="utf-8")
            result = import_ucis_file(project, fixture, static)
            with result["coverage_path"].open(encoding="utf-8", newline="") as report:
                rows = list(csv.DictReader(report))
        self.assertEqual(result["row_count"], 1)
        return rows[0]

    @staticmethod
    def instance(instance, group, points):
        body = "".join(
            f"<{kind} name='{name}' alias='combined'>"
            f"<bin name='seen' type='default' coverageCount='{count}'/>"
            f"</{kind}>" for kind, name, count in points
        )
        return (f"<cgInstance name='{instance}'><cgId cgName='{group}'/>"
                f"<cgSourceId file='1' line='41'/>{body}</cgInstance>")

    def test_different_coverpoints_do_not_collapse_at_same_group_line(self):
        row = self.import_rows(self.instance("i0", "cg", [
            ("coverpoint", "accepted", 1), ("coverpoint", "stalled", 0),
        ]))
        self.assertEqual((row["hits"], row["bins"]), ("1", "2"))
        self.assertEqual((row["source_file"], row["source_line"]), ("tb/top.sv", "41"))

    def test_cross_and_coverpoint_names_are_separate(self):
        row = self.import_rows(self.instance("i0", "cg", [
            ("coverpoint", "traffic", 1), ("cross", "traffic", 0),
        ]))
        self.assertEqual((row["hits"], row["bins"]), ("1", "2"))

    def test_different_covergroups_at_same_source_are_separate(self):
        row = self.import_rows(
            self.instance("i0", "cg0", [("coverpoint", "traffic", 1)]),
            self.instance("i1", "cg1", [("coverpoint", "traffic", 0)]),
        )
        self.assertEqual((row["hits"], row["bins"]), ("1", "2"))

    def test_same_logical_bin_across_instances_preserves_merge(self):
        row = self.import_rows(
            self.instance("i0", "cg", [("coverpoint", "traffic", 1)]),
            self.instance("i1", "cg", [("coverpoint", "traffic", 3)]),
        )
        self.assertEqual((row["hits"], row["bins"], row["observed_hits"]), ("1", "1", "3"))


if __name__ == "__main__":
    unittest.main()
