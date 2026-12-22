"""Hermetic tests for the generic run preflight the CLI shares with block layers.

``cli._toolchain_preflight`` is the one toolchain-pin check behind ``run``,
``selftest`` and the output-stage bench (``harness.output_stage``), which
hands it its own simulation directory. No ngspice, no PDK, no ``klt``.
"""

from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[2]
SIM_DIR = REPO_ROOT / "sim"
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

from harness import cli  # noqa: E402
from harness.pdk import Pdk  # noqa: E402
from harness.runner import NgspiceMissing  # noqa: E402


class ToolchainPreflight(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.elsewhere = self.root / "elsewhere"
        self.elsewhere.mkdir()
        (self.root / "model.lib").touch()
        self.pdk = Pdk("fixture", self.root, "fixture", "test", "model.lib")
        self.pins = self.root / "toolchain.json"

    def preflight(self, allow_drift, **kwargs):
        """``(result, stderr)`` of the preflight against a mocked ngspice 47,
        with this module's ``SIM_DIR`` pointing at the fixture."""
        errors = io.StringIO()
        with (
            patch.object(cli, "SIM_DIR", self.root),
            patch.object(cli, "ngspice_version", return_value="ngspice-47"),
            redirect_stderr(errors),
        ):
            return cli._toolchain_preflight(self.pdk, allow_drift, **kwargs), errors.getvalue()

    def test_pins_come_from_this_modules_sim_dir_unless_the_caller_names_its_own(self):
        self.pins.write_text('{"ngspice_min_major": 47}')
        (self.elsewhere / "toolchain.json").write_text('{"ngspice_min_major": 48}')
        pre, errors = self.preflight(False)
        self.assertEqual(pre, ("ngspice-47", {
            "pins": {"ngspice_min_major": 47}, "pinned": True, "conforms": True,
            "drift_allowed": False, "drift": [],
        }))
        self.assertEqual(errors, "")
        pre, errors = self.preflight(False, sim_dir=self.elsewhere)
        self.assertEqual(pre, 3)
        self.assertIn("toolchain drift:", errors)

    def test_malformed_pins_are_never_overridden(self):
        self.pins.write_text('{"ngspice_min_major": "bad"}')
        for allow_drift in (False, True):
            with self.subTest(allow_drift=allow_drift):
                pre, errors = self.preflight(allow_drift, warn_on_override=True)
                self.assertEqual(pre, 1)
                self.assertIn("error: invalid toolchain pins: ", errors)
                self.assertIn("'ngspice_min_major' must be a positive integer, got 'bad'", errors)
                self.assertNotIn("warning:", errors)

    def test_drift_is_refused_unless_overridden_and_then_qualifies_the_result(self):
        self.pins.write_text('{"ngspice_min_major": 48}')
        pre, errors = self.preflight(False)
        self.assertEqual(pre, 3)
        self.assertIn("toolchain drift:", errors)
        pre, errors = self.preflight(True)
        self.assertEqual(pre, ("ngspice-47", {
            "pins": {"ngspice_min_major": 48}, "pinned": True, "conforms": False,
            "drift_allowed": True,
            "drift": [{"tool": "ngspice", "pinned": ">= 48", "found": "47",
                       "detail": "older than the validated engine"}],
        }))
        self.assertEqual(errors, "")
        pre, errors = self.preflight(True, warn_on_override=True)
        self.assertIn("warning: --allow-toolchain-drift given", errors)
        self.assertIn("older than the validated engine", errors)

    def test_a_missing_simulator_exits_one_with_its_diagnostic(self):
        errors = io.StringIO()
        with patch.object(cli, "ngspice_version", side_effect=NgspiceMissing("no ngspice on PATH")), \
                redirect_stderr(errors):
            self.assertEqual(cli._toolchain_preflight(self.pdk, False), 1)
        self.assertEqual(errors.getvalue(), "no ngspice on PATH\n")


if __name__ == "__main__":
    unittest.main()
