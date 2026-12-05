#!/bin/bash
# Runs the native command-palette ranking tripwire under Xvfb with a
# fresh HOME against the debug GUI binary. Run from the repo root via
#   pixi run test-palette
# Requires xvfb-run on PATH (Linux-only gate; the Windows build does
# not run it). Results land in build/debug/verify_palette.results.
set -e
cd "$(dirname "$0")/../.."
HOME_DIR=$(mktemp -d /tmp/palette-test-home.XXXXXX)
trap 'rm -rf "$HOME_DIR"' EXIT
mkdir -p build/debug
# Install the ModernDisplay workbench into the test HOME so the script
# can also compare each C++ first row against the live Python palette
# (the true agreement check). Without it only the frozen-query check
# runs. Source is the display-layer copy next to the repo; if it is
# absent the run still proceeds, frozen-only.
if [ -d ../display-layer/ModernDisplay ]; then
    mkdir -p "$HOME_DIR/.local/share/FreeCAD/Mod"
    cp -r ../display-layer/ModernDisplay \
        "$HOME_DIR/.local/share/FreeCAD/Mod/ModernDisplay"
else
    echo "WARNING: ../display-layer/ModernDisplay not found;" \
        "Python-side agreement check will be skipped" >&2
fi
HOME="$HOME_DIR" xvfb-run -a -s "-screen 0 1920x1080x24" \
    build/debug/bin/FreeCAD src/Gui/verify_command_palette.py
