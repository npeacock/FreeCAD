# Modern Display GUI gates — canonical home

This package is the canonical home of the Modern Display GUI gate
scripts (2026-12-11 review, R-1). Corpus copies under
`shapes-corpus/gui/` and `sketch-corpus/gui/` in the code-study
workspace are synced mirrors for the existing gate scripts; when
they differ, this package wins and the mirror is re-synced
(md5-checked).

## Contents

- `gate_harness.py` — shared recorder (per-gate check recording,
  loud SKIP, manifest comparison in `finish()`), frozen layout,
  and `click_at_until` predicate canvas clicks with clear-between
  attempts, jitter, fresh projection, and pick diagnostics.
- `check_manifest.json` — the exact expected check names per gate
  (F0 suite, walkthrough) and per preserved sketch script. A run
  that executes fewer or more checks than the manifest FAILS,
  even if every executed check passes. This is what makes
  "green means green": a panel that stops opening now *increases*
  the FAIL count (loud SKIP + manifest mismatch) instead of
  shrinking the denominator.
- `lint_modern_display.py` — R-10 gate lint (duplicate defs,
  override signatures, CMake listing, dangerous except-pass
  ratchet). Run standalone against the module root, or through
  `gate_r10` in the F0 suite, which also seeds each defect.
- `verify_f0_gui.py` — shapes-phase GUI suite (30 gates).
- `verify_final_walk.py` — walkthrough W1–W7.
- `verify_r2_restart.py` — R-2 cross-restart shown-list gate
  (pin in one process, verify in a second, shared HOME;
  `--suite r2`).
- `verify_r4_restart.py` — R-4 cross-restart quick-bar gate
  (pin Pattern + Ellipse via the Add… picker in one process,
  verify both subsets on the bar in a second, shared HOME;
  `--suite r4`).
- `verify_r12_gui.py` — R-12 honest placeholders + visible
  refusals: placeholder reasons, single-option labels,
  D-confirm teaching/refusal, new-sketch consistency, and the
  static user-string lint (seeded defects caught).
- `verify_r13_gui.py` + `verify_r13_restart.py` — R-13 settings
  home + first-run teaching: banner shows once in a fresh HOME
  and stays gone across a restart (shared-HOME phases), every
  switch in the one Settings home flips its behaviour, S/D
  separate switches, palette empty-state teaching, timeline
  Label (`--suite r13`).
- `verify_hx1_gui.py` — HX-1 hands-on defect gates: Neal's
  2026-12-12 video sequence scripted (white canvas contrast,
  eye-toggle restore, happy-path report-view silence, status
  wrap, invalid-preview honesty, hidden-model recovery;
  `--suite hx1`, also part of `--suite all`).
- `verify_asm0_gui.py` — assembly acceptance gates (ASM-0
  baseline, flipped piece by piece; 151 checks at ASM-9).
  Desired-behaviour checks with an exact known-failing set in
  the manifest (1 remaining at ASM-9: the ASM-10 simulation
  entry); each ASM piece flips its rows green and updates the
  manifest in the same commit. Any other change, better or
  worse, fails the runner (`--suite asm0`, also part of
  `--suite all`; allow a 600 s runner timeout).
- `sketch/verify_s*_gui.py` — preserved sketch-phase GUI gates
  (18 scripts). All eighteen are trusted (1223 checks,
  `--suite sketch`); the sketch-gate triage (2026-12-11) fixed
  the product bugs (portrait-GL projection, constraint grey-out
  dead end, drag recorded-cursor) and the gate artifacts behind
  the seven formerly known-failing pins, so `--suite sketch-all`
  now runs the same set. `sketch/skh1_core.py` and
  `sketch/s8b_core.py` are the headless core checks.
- `verify_r18_gui.py` — R-18 file splits, slices 1-8: the
  preference-pack cluster in `ModernDisplayPacks.py`, the
  delete guard + Settings toggle accessors in
  `ModernDisplayDeleteGuard.py`, and the selection cluster in
  `ModernDisplaySelection.py`, all behind the
  `ModernDisplayCmd` re-export shim, plus the Guided F12/F8/F7
  headless cluster and the Piece 2 revolve core in
  `ModernDisplayGuidedCore.py` behind the
  `ModernDisplayGuided` shim, plus the Guided sketch
  helpers in the same GuidedCore (slice 26), plus the
  Guided document/Body helpers in the same GuidedCore
  (slice 27), plus the Guided close-gaps helper in the
  same GuidedCore (slice 29), plus the guided Pocket
  core helpers in the same GuidedCore (slice 30), plus
  the guided pattern / mirror core helpers in the same
  GuidedCore (slice 31), plus the guided offset-plane
  helpers in the same GuidedCore (slice 32), plus
  the guided split cluster in the same GuidedCore
  (slice 33), plus the hole thread table in the
  same GuidedCore (slice 34), plus the guided Hole
  core helpers in the same GuidedCore (slice 35),
  plus the hole presets + multi-thickness
  visibility pair in the same GuidedCore
  (slice 36), plus the profile / tool core helpers
  in the same GuidedCore (slice 37), plus the
  Loft / Sweep core helpers in the same GuidedCore
  (slice 38), plus the Fillet / Chamfer / Shell
  tangent-chain and closed-loop helpers in the
  same GuidedCore (slice 39), plus the Fillet /
  Chamfer / Shell face / base helpers and
  create functions in the same GuidedCore
  (slice 40), plus the edit-snapshot
  helpers-first subset and midplane pair in the
  same GuidedCore (slice 42), plus the Gui command
  classes and `_show_dialog` in
  `ModernDisplayCommands.py` behind the Cmd shim
  (slice 43), plus the removed-volume trio and
  warn / scrub pair in the same GuidedCore behind
  the Guided shim, with the warn helper and scrub
  implementation in the new headless leaf
  `ModernDisplayRollback.py` (slice 44, final
  slice), plus
  the S6 spline headless
  core, the HX-1 sketch-contrast cluster, the core
  status / plane-pick / grid+snap cluster, the S2
  dimension parse/spec cluster, the dimension
  apply/edit/driving engine, the S10 modify cluster
  (Trim / Extend / Break), the S11 offset / fillet /
  chamfer cluster, the S12 mirror / patterns / move /
  scale / copy cluster, the S7 constraint engine,
  the S8 snap / inference engine, the S5 ellipse /
  slot / polygon / text create cluster, the S3
  live-box values cluster, the constraint
  grey-out cluster, the tangent-arc helpers, the
  S3 create cluster, the S4 circles/arcs cluster, the
  S4 live-box values cluster, the S8b assumption-log
  cluster, the parameters / drag cluster and the
  SK-H1 sketch-health cleanup cluster, the
  plane-entries helper (slice 28) and the S14
  visibility helpers-first subset (slice 41;
  slice_active / set_slice stay in Sketch) in
  `ModernDisplaySketchCore.py` behind the
  `ModernDisplaySketch` shim (identity, live rebound-state
  delegation, no cycle either import order, pack apply/revert
  and toggle round-trips; `--suite r18`).
- `verify_r19_gui.py` — R-19 panel option parity: pick filter
  on every guided pick panel (All = off), Pocket Direction row,
  Along-path pattern, several originals, Mirror suppression
  (`--suite r19`).
- `verify_handson_gui.py` — hands-on chrome fixes: welcome
  banner real-click/Esc dismiss and placement, cube and
  timeline inside the window at 1920 and 1366 (guided panel
  open included), application bar right cluster reachable,
  body eye hides the solid only (`--suite handson`).
- `run_gui_gates.py` — external runner: one fresh-HOME xvfb
  process per script, marker + manifest verification, `--repeat`
  for flake proof.
- `update_manifest.py` — regenerate the manifest from an
  inspected clean run. The manifest diff is the review surface
  for "checks changed" in later pieces; never regenerate from a
  run you have not read.

## Running

```sh
python3 run_gui_gates.py --freecad build/debug/bin/FreeCAD --suite all
python3 run_gui_gates.py --freecad build/debug/bin/FreeCAD \
    --suite f0 --repeat 2
python3 run_gui_gates.py --freecad build/debug/bin/FreeCAD \
    --suite sketch          # trusted sketch gates
python3 run_gui_gates.py --freecad build/debug/bin/FreeCAD \
    --suite sketch-all      # + known-failing, exact state
python3 run_gui_gates.py --freecad build/debug/bin/FreeCAD \
    --suite r2              # cross-restart shown-list gate
python3 run_gui_gates.py --freecad build/debug/bin/FreeCAD \
    --suite r4              # cross-restart quick-bar gate
python3 run_gui_gates.py --freecad build/debug/bin/FreeCAD \
    --suite asm0            # assembly baseline, exact known-fail
python3 run_gui_gates.py --freecad build/debug/bin/FreeCAD \
    --suite hx1             # hands-on defect gates
python3 run_gui_gates.py --freecad build/debug/bin/FreeCAD \
    --suite r13             # settings + first-run gates
```

Headless corpora (shapes/sketch/TNP/rollback cases) stay in the
code-study workspace; this package owns the GUI verifiers and the
manifest that pins them.

## Rules

- SKIP is a FAIL. A section that cannot run records
  `skip_<where>` FAIL plus a manifest mismatch for every check it
  never reached.
- Canvas edge picks use `click_at_until` with a panel-state
  predicate and the panel's Clear path; aim just outside the
  silhouette where the edge is the boundary. Face-centre clicks
  may use the default non-empty-selection predicate.
- New gates/checks land with a manifest update in the same
  commit; the manifest diff shows exactly what was added.
