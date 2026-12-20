"""Hermetic tests for the offline checks CI runs beside the extractor suite.

    python3 -m unittest discover -s sim/tests -v

PDK-free and stdlib-only like ``test_gate_driver.py``. Three things are
pinned here:

- ``scripts/reuse-check.py`` accepts this repo and rejects a block layer
  that has stopped reusing the generic sim-harness core;
- its ``layout/toolchain.json`` validation accepts a well-formed pin and
  rejects every malformed shape the field reference in that file forbids
  -- a floating branch, a short sha, an install URL and a "last verified"
  commit that disagree, an empty command list, an empty package floor, a key
  declared twice, invalid JSON;
- ``.github/workflows/ci.yml`` runs the same two commands on ``pull_request``,
  ``merge_group`` and ``push`` to ``main``, unconditionally, and those are the
  commands ``sim/README.md`` tells a human to run.
"""

from __future__ import annotations

import contextlib
import importlib.util
import inspect
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]


def load_reuse_check():
    """``scripts/reuse-check.py`` as a module (its name has a hyphen, so by path)."""
    spec = importlib.util.spec_from_file_location("reuse_check", REPO_ROOT / "scripts" / "reuse-check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reuse = load_reuse_check()

SHA = "c3e630d28f19e0f309e8fe6709daf90b8f1cb6c2"
INSTALL = f"git+https://github.com/2AMLogic/klayout-tools@{SHA}"
GOOD_PIN = {
    "klt_install": INSTALL,
    "klt_required_commands": ["drc"],
    "klt_last_verified_commit": SHA,
    "klayout_package_min": "klayout>=0.30",
}

TEST_COMMAND = "python3 -m unittest discover -s sim/tests -v"
REUSE_COMMAND = "python3 scripts/reuse-check.py"


class ReuseCheckTests(unittest.TestCase):
    def test_this_repo_passes_both_checks(self):
        self.assertEqual(reuse.harness_problems(), [])
        self.assertEqual(reuse.toolchain_problems(), [])
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(reuse.main(), 0)
        self.assertIn("PASS:", stdout.getvalue())

    def test_block_layer_that_trims_the_grid_is_caught(self):
        real = reuse.gate_driver.p45_grid
        with mock.patch.object(reuse.gate_driver, "p45_grid", lambda: real()[:44]):
            problems = reuse.harness_problems()
        self.assertTrue(any("p45_grid() differs from corners.build_grid" in p for p in problems), problems)

    def test_block_layer_that_carries_a_copy_of_corners_is_caught(self):
        with mock.patch.object(reuse.gate_driver, "corners", mock.Mock()):
            problems = reuse.harness_problems()
        self.assertTrue(any("is not the core's corners module" in p for p in problems), problems)

    def test_a_core_grid_that_shrinks_is_reported_once_because_both_layers_follow_it(self):
        with mock.patch.object(reuse.corners, "DEFAULT_TEMPERATURES_C", (-40.0, 27.0)):
            problems = reuse.harness_problems()
        self.assertTrue(any("core grid has 30 points, expected 45" in p for p in problems), problems)
        self.assertFalse(any("differs from corners.build_grid" in p for p in problems), problems)

    def test_a_dropped_cold_low_line_point_is_reported(self):
        with mock.patch.object(reuse.corners, "supply_points", lambda *a, **k: [5.0, 5.5]):
            problems = reuse.harness_problems()
        self.assertTrue(any("lacks the cold low-line points" in p for p in problems), problems)

    def test_extractor_no_longer_exported_is_reported(self):
        for name in reuse.EXTRACTORS:
            with self.subTest(name=name), mock.patch.object(reuse.gate_driver, name, None):
                problems = reuse.harness_problems()
            self.assertIn(
                f"gate_driver no longer exports {name}(), which the hermetic suite tests", problems
            )

    def test_every_public_function_of_the_block_layer_is_in_the_checked_list(self):
        functions = {
            name
            for name, obj in vars(reuse.gate_driver).items()
            if inspect.isfunction(obj)
            and obj.__module__ == reuse.gate_driver.__name__
            and not name.startswith("_")
        }
        self.assertEqual(functions, set(reuse.EXTRACTORS))


def without(key):
    return {name: value for name, value in GOOD_PIN.items() if name != key}


URL_ONLY = INSTALL.rpartition("@")[0]


class PinProblemsTests(unittest.TestCase):
    def assert_one_problem(self, data, fragment):
        problems = reuse.pin_problems(data, "pin.json")
        self.assertEqual(len(problems), 1, problems)
        self.assertTrue(problems[0].startswith("pin.json: "), problems[0])
        self.assertIn(fragment, problems[0])

    def test_well_formed_pin_passes(self):
        self.assertEqual(reuse.pin_problems(GOOD_PIN, "pin.json"), [])
        with_comment = {**GOOD_PIN, "_comment": ["free-form commentary"]}
        grown = {**GOOD_PIN, "klt_required_commands": ["drc", "extract", "lvs"]}
        self.assertEqual(reuse.pin_problems(with_comment, "pin.json"), [])
        self.assertEqual(reuse.pin_problems(grown, "pin.json"), [])

    def test_malformed_pins_are_rejected_naming_the_field(self):
        commands = "klt_required_commands must be a non-empty list"
        bare = "is not a bare klt command name"
        commit = "klt_last_verified_commit must be a full 40-hex commit sha"
        floating = "never a branch or a short sha"
        floor = "klayout_package_min must be a non-empty klayout version floor"
        cases = [
            ("empty command list", {"klt_required_commands": []}, commands),
            ("command list is a string", {"klt_required_commands": "drc"}, commands),
            ("blank command", {"klt_required_commands": ["drc", ""]}, f"klt_required_commands[1] {bare}"),
            ("command with a space", {"klt_required_commands": ["drc lvs"]}, f"klt_required_commands[0] {bare}"),
            ("command is a number", {"klt_required_commands": [3]}, f"klt_required_commands[0] {bare}"),
            ("short verified sha", {"klt_last_verified_commit": SHA[:12]}, commit),
            ("uppercase verified sha", {"klt_last_verified_commit": SHA.upper()}, commit),
            ("missing verified sha", {"klt_last_verified_commit": None}, commit),
            ("install on a branch", {"klt_install": URL_ONLY + "@main"}, floating),
            ("install unpinned", {"klt_install": URL_ONLY}, floating),
            ("install one hex short", {"klt_install": INSTALL[:-1]}, floating),
            ("install and verified disagree", {"klt_install": INSTALL.replace(SHA, "f" * 40)}, "klt_install is pinned to"),
            ("empty floor", {"klayout_package_min": ""}, floor),
            ("floor without a package name", {"klayout_package_min": "0.30"}, floor),
            ("missing floor", {"klayout_package_min": None}, floor),
        ]
        for label, override, fragment in cases:
            with self.subTest(label):
                self.assert_one_problem({**GOOD_PIN, **override}, fragment)
        for label, key, fragment in (
            ("no install url", "klt_install", "klt_install must be a VCS URL string"),
            ("no command list", "klt_required_commands", commands),
        ):
            with self.subTest(label):
                self.assert_one_problem(without(key), fragment)

    def test_every_problem_is_reported_not_only_the_first(self):
        problems = reuse.pin_problems(
            {"klt_install": "x@main", "klt_required_commands": [], "klt_last_verified_commit": "abc",
             "klayout_package_min": ""},
            "pin.json",
        )
        self.assertEqual(len(problems), 4)
        self.assertEqual(reuse.pin_problems([1, 2], "pin.json"), ["pin.json: must contain a JSON object"])

    def test_pin_file_is_read_strictly(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "toolchain.json"
            path.write_text(json.dumps(GOOD_PIN), encoding="utf-8")
            self.assertEqual(reuse.load_pin(path), GOOD_PIN)
            self.assertEqual(reuse.toolchain_problems(path, "pin.json"), [])

            path.write_text('{"klt_install": "a", "klt_install": "b"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate JSON object key 'klt_install'"):
                reuse.load_pin(path)

            path.write_text("{not json", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "is not valid JSON"):
                reuse.load_pin(path)

            problems = reuse.toolchain_problems(path, "ignored")
            self.assertEqual(len(problems), 1)
            self.assertTrue(problems[0].startswith(f"{path} is not valid JSON"))

            missing = reuse.toolchain_problems(Path(tmp) / "absent.json", "pin.json")
            self.assertEqual(len(missing), 1)
            self.assertIn("cannot be read", missing[0])

    def test_committed_pin_passes_and_its_sha_matches_its_url(self):
        data = reuse.load_pin(reuse.TOOLCHAIN_PIN)
        self.assertEqual(reuse.pin_problems(data), [])
        self.assertTrue(data["klt_install"].endswith("@" + data["klt_last_verified_commit"]))


class MainExitTests(unittest.TestCase):
    def test_main_exits_nonzero_and_names_each_problem(self):
        broken = "layout/toolchain.json: klt_install must be a VCS URL string, got None"
        stdout = io.StringIO()
        with mock.patch.object(reuse, "toolchain_problems", return_value=[broken]):
            with contextlib.redirect_stdout(stdout):
                status = reuse.main()
        self.assertEqual(status, 1)
        self.assertEqual(stdout.getvalue(), f"FAIL: {broken}\n")

    def test_main_prefixes_harness_problems_with_their_origin(self):
        dropped = "gate_driver no longer exports timing()"
        stdout = io.StringIO()
        with mock.patch.object(reuse, "harness_problems", return_value=[dropped]):
            with contextlib.redirect_stdout(stdout):
                status = reuse.main()
        self.assertEqual(status, 1)
        self.assertIn(f"FAIL: harness: {dropped}", stdout.getvalue())


def workflow_lines():
    """``ci.yml`` without blank or comment lines, so only what GitHub reads remains."""
    text = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    return [line for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]


def workflow_triggers(lines):
    """The ``on:`` block, up to the next top-level key, as stripped lines."""
    start = lines.index("on:")
    end = next(i for i in range(start + 1, len(lines)) if not lines[i].startswith((" ", "-")))
    return [line.strip() for line in lines[start + 1 : end]]


class CiWorkflowTests(unittest.TestCase):
    def test_runs_on_pull_request_merge_group_and_push_to_main(self):
        triggers = workflow_triggers(workflow_lines())
        for event in ("pull_request:", "merge_group:", "push:"):
            self.assertIn(event, triggers)
        push = triggers.index("push:")
        self.assertEqual(triggers[push + 1], "branches: [main]")

    def test_runs_the_two_documented_commands_unconditionally(self):
        lines = workflow_lines()
        runs = [line.split("run:", 1)[1].strip() for line in lines if "run:" in line]
        self.assertEqual(runs, [TEST_COMMAND, REUSE_COMMAND])
        self.assertFalse([line for line in lines if "if:" in line])
        self.assertEqual(lines.count("jobs:"), 1)

    def test_nothing_is_installed_beyond_a_stock_interpreter(self):
        lines = workflow_lines()
        uses = [line.split("uses:", 1)[1].strip() for line in lines if "uses:" in line]
        self.assertEqual(len(uses), 2)
        self.assertTrue(uses[0].startswith("actions/checkout@"))
        self.assertTrue(uses[1].startswith("actions/setup-python@"))
        installs = [line for line in lines if "pip" in line or " uv " in line or "apt" in line]
        self.assertEqual(installs, [])

    def test_readme_documents_the_same_commands(self):
        readme = (REPO_ROOT / "sim" / "README.md").read_text(encoding="utf-8")
        self.assertIn(TEST_COMMAND, readme)
        self.assertIn(REUSE_COMMAND, readme)


if __name__ == "__main__":
    unittest.main()
