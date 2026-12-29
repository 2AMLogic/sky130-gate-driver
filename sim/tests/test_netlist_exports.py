"""Committed netlists stay unmodified ``klt netlist`` exports.

CI has no xschem, so it cannot run ``klt netlist --check``. This catches the
hand edit that would make that check fail for good: dropping the header lines.
"""

import unittest
from pathlib import Path

DESIGN = Path(__file__).resolve().parents[2] / "design"


class NetlistExportHeaders(unittest.TestCase):
    def test_every_schematic_has_an_unedited_export_header(self):
        schematics = sorted(DESIGN.glob("*.sch"))
        self.assertTrue(schematics)
        for schematic in schematics:
            with self.subTest(schematic=schematic.name):
                lines = schematic.with_suffix(".spice").read_text().splitlines()
                self.assertTrue(lines[0].startswith("** klt-netlist-inputs:"))
                self.assertEqual(lines[1], f"** sch_path: design/{schematic.name}")


if __name__ == "__main__":
    unittest.main()
