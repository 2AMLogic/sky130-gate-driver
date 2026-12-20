#!/usr/bin/env python3
"""Offline reuse validation: the block layer reuses the generic core, and the
layout toolchain pin is well formed.

    python3 scripts/reuse-check.py

Runs with nothing but ``python3`` -- no ngspice, no ``klt``, no PDK -- on the
same PDK-free CI runner as the hermetic suite (``.github/workflows/ci.yml``),
so it is the one place that checks, without simulating anything:

**Harness reuse.** ``sim/harness/gate_driver.py`` is the block-specific layer
on the generic sim-harness-core. This script imports both and fails if the
block layer has stopped *reusing* the core: it must hold the core's own
``corners`` module (not a copy of it), and its 45-point grid
(``gate_driver.p45_grid``) must be the grid the core's ``build_grid`` /
``resolve_corners`` / ``supply_points`` produce -- five MOS corners by three
temperatures by three supply points, with unique artifact ids and the cold
low-line point present for every corner. A mismatch means the grid or the
corner list was retyped in the block layer, so a later edit to the core would
silently not reach it. Every extractor the hermetic suite covers must still be
exported under its tested name.

**Layout toolchain pin.** ``layout/toolchain.json`` is read the way the
generic core reads its own inputs -- through ``strict_json.no_duplicate_keys``,
so a key declared twice is refused rather than silently collapsed -- and
checked offline: a non-empty list of required ``klt`` command names, a full
40-hex commit in ``klt_last_verified_commit`` that is exactly the commit
``klt_install`` is pinned to (never a branch or a short sha), and a non-empty
``klayout`` package floor. Nothing is installed or executed: this validates
the shape of the pin, not that any host satisfies it.

Exit status is 0 when every check passes and 1 otherwise, with one ``FAIL:``
line per problem.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SIM_DIR = REPO_ROOT / "sim"
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

from harness import corners, gate_driver, strict_json  # noqa: E402

TOOLCHAIN_PIN = REPO_ROOT / "layout" / "toolchain.json"

SHA_RE = re.compile(r"[0-9a-f]{40}")
COMMAND_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")
FLOOR_RE = re.compile(r"klayout\s*>=\s*\d+(?:\.\d+)*")

MOS_CORNERS = ("tt", "ff", "ss", "fs", "sf")
GRID_POINTS = 45

#: Every public function of the block layer, by name -- the hermetic suite
#: ``sim/tests/test_gate_driver.py`` tests each one, so each must stay exported.
EXTRACTORS = (
    "timing",
    "peak_currents",
    "pullup_resistance",
    "pulldown_resistance",
    "shoot_through_charge",
    "uvlo_thresholds",
    "operating_supply_gate",
    "hold_low_check",
    "terminal_stresses",
    "soa_check",
    "crop",
    "p45_grid",
    "vddl_of",
)


def harness_problems() -> list[str]:
    """Problems (empty list == none) in the block layer's reuse of the core."""
    problems: list[str] = []
    for name in EXTRACTORS:
        if not callable(getattr(gate_driver, name, None)):
            problems.append(f"gate_driver no longer exports {name}(), which the hermetic suite tests")
    names = [corner.name for corner in corners.resolve_corners(None)]
    if tuple(names) != MOS_CORNERS:
        problems.append(
            f"core default corner set is {names}, expected {list(MOS_CORNERS)}: grid P45 is built on it"
        )
    grid = corners.build_grid(
        corners.resolve_corners(None), corners.DEFAULT_TEMPERATURES_C, corners.supply_points()
    )
    if len(grid) != GRID_POINTS:
        problems.append(f"core grid has {len(grid)} points, expected {GRID_POINTS}")
    try:
        corners.check_unique_artifact_ids(grid)
    except corners.DuplicateArtifactError as exc:
        problems.append(f"core grid: {exc}")
    ids = {point.corner_id for point in grid}
    missing = [f"{name}_-40c_4.50v" for name in names if f"{name}_-40c_4.50v" not in ids]
    if missing:
        problems.append(f"core grid lacks the cold low-line points {missing}")
    if gate_driver.corners is not corners:
        problems.append(
            "gate_driver.corners is not the core's corners module: the block layer must import "
            "harness.corners, not carry a copy"
        )
    if callable(getattr(gate_driver, "p45_grid", None)) and gate_driver.p45_grid() != grid:
        problems.append(
            "gate_driver.p45_grid() differs from corners.build_grid(resolve_corners(None), "
            "DEFAULT_TEMPERATURES_C, supply_points()): the block layer must reuse the core's grid"
        )
    return problems


def pin_problems(data: object, source: str = "layout/toolchain.json") -> list[str]:
    """Problems (empty list == none) in an already-parsed toolchain pin mapping."""
    if not isinstance(data, dict):
        return [f"{source}: must contain a JSON object"]
    problems: list[str] = []
    commands = data.get("klt_required_commands")
    if not isinstance(commands, list) or not commands:
        problems.append(
            f"{source}: klt_required_commands must be a non-empty list of klt command names, "
            f"got {commands!r}"
        )
    else:
        for index, command in enumerate(commands):
            if not isinstance(command, str) or not COMMAND_RE.fullmatch(command):
                problems.append(
                    f"{source}: klt_required_commands[{index}] is not a bare klt command name, "
                    f"got {command!r}"
                )
    commit = data.get("klt_last_verified_commit")
    commit_ok = isinstance(commit, str) and bool(SHA_RE.fullmatch(commit))
    if not commit_ok:
        problems.append(
            f"{source}: klt_last_verified_commit must be a full 40-hex commit sha, got {commit!r}"
        )
    install = data.get("klt_install")
    if not isinstance(install, str):
        problems.append(f"{source}: klt_install must be a VCS URL string, got {install!r}")
    else:
        url, at, ref = install.rpartition("@")
        if not url or not at or not SHA_RE.fullmatch(ref):
            problems.append(
                f"{source}: klt_install must be a VCS URL pinned with @<40-hex sha>, never a branch "
                f"or a short sha, got {install!r}"
            )
        elif commit_ok and ref != commit:
            problems.append(
                f"{source}: klt_install is pinned to {ref} but klt_last_verified_commit says {commit}; "
                "update both together"
            )
    floor = data.get("klayout_package_min")
    if not isinstance(floor, str) or not FLOOR_RE.fullmatch(floor):
        problems.append(
            f"{source}: klayout_package_min must be a non-empty klayout version floor such as "
            f'"klayout>=0.30", got {floor!r}'
        )
    return problems


def load_pin(path: Path) -> object:
    """Parse a toolchain pin file, refusing invalid JSON and a key declared twice.

    Raises ``ValueError`` with ``path`` prefixed, like the core's ``load_pins``.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(f"{path} cannot be read: {exc}") from exc
    try:
        return json.loads(text, object_pairs_hook=strict_json.no_duplicate_keys)
    except ValueError as exc:
        raise ValueError(f"{path} is not valid JSON: {exc}") from exc


def toolchain_problems(
    path: Path = TOOLCHAIN_PIN, source: str = "layout/toolchain.json"
) -> list[str]:
    """Problems (empty list == none) in the layout toolchain pin at ``path``."""
    try:
        data = load_pin(path)
    except ValueError as exc:
        return [str(exc)]
    return pin_problems(data, source)


def main() -> int:
    problems = [f"harness: {problem}" for problem in harness_problems()]
    problems += toolchain_problems()
    for problem in problems:
        print(f"FAIL: {problem}")
    if problems:
        return 1
    print(
        f"PASS: gate_driver reuses harness.corners and its {GRID_POINTS}-point grid; "
        f"every tested extractor is exported; "
        f"{TOOLCHAIN_PIN.relative_to(REPO_ROOT)} is a well-formed pin"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
