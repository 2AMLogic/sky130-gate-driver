"""The README's target-specification table must match the spec's section 4.

Catalog ingestion reads the first table under the README's
``## Target specification`` heading, so deleting it or letting it drift from
``spec/target-spec.md`` would publish a wrong or empty row set.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _first_table(path: Path, heading: str) -> list[dict[str, str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(heading))
    table: list[list[str]] = []
    for line in lines[start + 1 :]:
        if line.startswith("|"):
            table.append([cell.strip() for cell in line.strip("|").split("|")])
        elif table or re.match(r"#+ ", line):
            break
    if not table:
        return []
    return [dict(zip(table[0], cells)) for cells in table[2:]]


class ReadmeSpecTableTest(unittest.TestCase):
    def test_readme_rows_match_spec_rows(self) -> None:
        readme = _first_table(ROOT / "README.md", "## Target specification")
        spec = _first_table(ROOT / "spec" / "target-spec.md", "## 4. Target table")
        self.assertTrue(spec)
        columns = ("ID", "Parameter", "Target", "Stretch", "Status")
        self.assertEqual(
            [[row.get(c) for c in columns] for row in readme],
            [[row.get(c) for c in columns] for row in spec],
        )


if __name__ == "__main__":
    unittest.main()
