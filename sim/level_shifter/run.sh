#!/usr/bin/env bash
# From any directory, including the batch runner's unpacked source archive.
set -eu
cd "$(dirname "$0")/../.."
exec python3 -m sim.harness.level_shifter run "$@"
