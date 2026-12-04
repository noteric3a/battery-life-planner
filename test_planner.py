import csv
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from main import read_inputs
from power_model import Component, Supply, compare_scenarios

APP = Path(__file__).resolve().parent


class PlannerChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.file = self.folder / "check.csv"
        self.head = "component,active_ma,sleep_ma,baseline_duty,alternative_duty\n"

    def run_cli(self, *args, commands=""):
        return subprocess.run([sys.executable, str(APP / "main.py"), "--output-dir", str(self.folder), *args],
                              input=commands, text=True, capture_output=True, timeout=40, cwd=self.folder)

    def check_model(self, supply, parts, target=4):
        return compare_scenarios([("Test", supply, parts)], target)[0]

    def test_four_hours_and_cutoff(self):
        result = self.check_model(Supply(1000, 10, 5, 0.8), [Component("test", 400, 400, 1)])
        self.assertEqual((result.usable_wh, result.load_w, result.runtime_h), (8, 2, 4))
        self.assertEqual([result.remaining_wh(x) for x in (0, 1.5, 4, 5)], [8, 5, 0, 0])

    def test_zero_load_and_duty_endpoints(self):
        a = Component("A", 100, 0, 0)
        b = Component("B", 400, 3, 1)
        s = Supply(1000, 10, 5, .8)
        r = self.check_model(s, [a])
        self.assertEqual(r.runtime_h, math.inf)
        self.assertEqual(r.remaining_wh(1000), 8)
        r = self.check_model(s, [a, b])
        self.assertEqual(r.power_w, {"A": 0, "B": 2})
        self.assertEqual(r.runtime_h, 4)

    def test_capacity_efficiency_and_simultaneous_loads(self):
        parts = [Component("A", 100, 0, 1), Component("B", 300, 0, 1)]
        expected = [(1000, .8, 4), (2000, .8, 8), (1000, .4, 2)]
        for capacity, efficiency, hours in expected:
            self.assertEqual(self.check_model(Supply(capacity, 10, 5, efficiency), parts).runtime_h, hours)

    def test_bad_supply_and_components(self):
        good = Component("OK", 10, 1, .1)
        for supply in (Supply(0), Supply(-1), Supply(battery_v=0), Supply(rail_v=float("nan")),
                       Supply(efficiency=90), Supply(efficiency=0), Supply(efficiency=float("nan"))):
            with self.assertRaises(ValueError):
                self.check_model(supply, [good])
        for parts in ([], [good, good], [Component("", 10, 1, .2)], [Component("bad", 10, 1, 1.2)],
                      [Component("bad", float("inf"), 1, .2)], [Component("bad", -1, 0, .1)]):
            with self.assertRaises(ValueError):
                self.check_model(Supply(), parts)
        with self.assertRaises(ValueError):
            self.check_model(Supply(), [good], 0)

    def test_bad_csv(self):
        with self.assertRaises(FileNotFoundError):
            read_inputs(self.file)
        for body in ("", "name,active,sleep,d1,d2\nx,0,0,1,1", self.head + "A,bad,1,1,1",
                     self.head + "A,1,1,1", self.head + "A,1,1,1,1,extra", self.head + "A,1,1,,1"):
            self.file.write_text(body)
            with self.assertRaises(ValueError):
                read_inputs(self.file)

    def test_demo_cli_exports(self):
        proc = self.run_cli("--demo")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("86.19 h | MISSES", proc.stdout)
        self.assertIn("154.23 h | MEETS", proc.stdout)
        folder, = self.folder.glob("run-*")
        with (folder / "scenario_summary.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([r["meets_target"] for r in rows], ["False", "True"])
        self.assertAlmostEqual(float(rows[1]["remaining_wh_at_target"]), 5.532)
        with (folder / "component_budget.csv").open() as f:
            parts = list(csv.DictReader(f))
        self.assertEqual(len(parts), 6)
        for row in rows:
            self.assertAlmostEqual(sum(float(p["power_w"]) for p in parts if p["scenario"] == row["scenario"]),
                                   float(row["load_w"]))
        self.assertTrue((folder / "comparison.png").read_bytes().startswith(b"\x89PNG"))

    def test_custom_cli_recovery_and_repeat(self):
        self.file.write_text(self.head + "Load,400,400,0,1\n")
        commands = ["wrong", "2", str(self.folder / "missing.csv"), "2", str(self.file),
                    "-1", "4", "1000", "10", "5", "80", ".8", "", "", "", "", "1", "q"]
        proc = self.run_cli(commands="\n".join(commands) + "\n")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Choose 1, 2, or q.", proc.stdout)
        self.assertIn("No such file", proc.stdout)
        self.assertIn("4.00 h | MEETS target", proc.stdout)
        self.assertIn("154.23 h", proc.stdout)
        self.assertEqual(len(list(self.folder.glob("run-*"))), 2)

    def test_flat_line_chart(self):
        self.file.write_text(self.head + "Load,0,0,0,1\n")
        commands = "\n".join(["2", str(self.file), "4"] + [""] * 8 + ["q"]) + "\n"
        proc = self.run_cli(commands=commands)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.count("no finite depletion time"), 2)
        png, = self.folder.glob("run-*/comparison.png")
        self.assertGreater(png.stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
