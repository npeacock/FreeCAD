# SPDX-License-Identifier: LGPL-2.1-or-later
"""Modern UI clone — Piece 1: Guided Extrude (Modern_Extrude).

Gui Python only. Drives the stock App features ``PartDesign::Pad``
(Join / New Body) and ``PartDesign::Pocket`` (Cut) through their public
properties; no stock command is intercepted or replaced, no App/C++
change.

Behaviour is copied from Neal's Modern usage recording
(Modern-Usage-Recording-Notes.md §2 Extrude, §3, §4 C-3/C-4/C-5),
which OVERRIDES the original plan wording where they conflict:

* The dialog opens EMPTY: nothing is pre-selected, the Profiles row
  sits on "Select", and OK stays GREYED until the input is valid.
  The panel never errors on incomplete input — it waits.
* The profile is picked INSIDE the panel, in the canvas: clicking a
  sketch region selects exactly that region ("1 selected"); several
  clicks accumulate ("N selected"). Never the whole sketch, never
  pre-selected beforehand. (Piece 3 adds the region list in the panel
  as a second pick path — the same regions, checkable, with areas.)
* Operation is AUTO-DETECTED from intersection: New Body when the new
  volume touches nothing, Join when it touches without overlapping
  (shared face / edge — QA SF-2, Modern's three-way rule), Cut when it
  intersects. The preview shows it: RED translucent = Cut, solid
  colour = Join / New Body, so a wrong default is obvious instantly.
  The Operation dropdown offers a manual override (Automatic / Join /
  Cut / New Body).
* Speed bar: Extrude ≤ ~7 s / ≤ 4 clicks (open dialog, region click,
  type distance, OK), zero stalls, zero modals, zero workbench
  switches.

Flow owned by the panel: ensure document -> ensure Body (auto-create,
the New Sketch ``makeBody`` pattern: SketchWorkflow.cpp
createBodyOrThrow calls ``PartDesignGui::makeBody``) -> ensure sketch
(inline "New sketch" with a plane picker, or the panel waits for the
user to draw one) -> profile picked in-canvas -> length/type/direction
params with live recompute preview from the first keystroke (the
feature object is created on panel open and its properties are written
per change, the same mechanism the stock panel uses) -> OK commits,
Cancel aborts cleanly.

Core helpers (``ensure_document``, ``ensure_body``, ``find_sketches``,
``sketch_is_closed``, ``create_guided_pad``, ``tool_shape``,
``detect_operation``, ``pocket_params_for_interval``) are GUI-optional
so the Piece 0 corpus can drive them headless from FreeCADCmd. The
TaskDialog and the command class need FreeCADGui and are defined only
when it imports.

Piece 2 (Guided Revolve, ``Modern_Revolve``) drives the stock
``PartDesign::Revolution`` (Join / New Body) and ``PartDesign::Groove``
(Cut) through their public properties, subclassing ``GuidedPanelBase``.
The axis is picked INSIDE the panel — no silent default (recording
§4 C-1): a sketch/model edge clicked in the canvas, an origin axis
line, or a standard axis (sketch H/V, Body X/Y/Z) from the list.
Angle 360 is pre-filled (recording §2 Revolve #1/#2); the operation
is auto-detected the same three-way way as P1, with the red Cut
preview. Measured difference from the Pad/Pocket pair (probe4,
Dec 5): Groove with IDENTICAL parameters cuts exactly the interval
Revolution with those parameters adds — no Pocket-style mirror
mapping is needed; ``_apply_params`` writes the same Type/Angle/
Angle2/Reversed/Midplane to either feature.

Piece 3 (region picker, ``sketch_regions`` + the panel region list)
closes the plan's §9 pick-chain risk: the ``SoSketchFaces`` /
``getElementPicked`` chain was verified LIVE (P1 gate: a canvas click
returns ``('Sketch', ['InternalFace1'])``; P3 re-verifies it for two
distinct regions plus an open line). The panel lists the profile
sketch's closed regions (one row per ``InternalFaceN``, with its
area) and lets the user check one, several, or all — in the panel
or in the canvas, both ways staying in sync through the 3D-view
selection. Open geometry never appears in the list and can never
break a region pick; "All regions" selects every region explicitly
(never the whole sketch), so an open line is still ignored.

Piece 4 (gap-locating "wire is not closed") names the gap the P1
status only hinted at: the panel says WHERE the profile is open
(true open ends only — P1's ``open_endpoints`` returned every
vertex of every open wire, corners included; P4 counts endpoint
occurrences over the regular geometry, so an endpoint occurring
exactly once is an open end), HIGHLIGHTS the open ends in the 3D
view with yellow PLUS markers (the stock Validate dialog's
``showPoints`` mechanism, in Python via pivy, on the sketch
view-provider root), and offers two one-click fixes in the panel:
"Add coincidences" (stock Validate-sketch logic —
``detectMissingPointOnPointConstraints`` at the stock default
tolerance 1e-4 mm, scoped to pairs touching an open end, so it
only ever constrains the gap) and "Mark open lines construction"
(every regular geometry with an open endpoint becomes
construction, so the profile closes on the closed wire that is
left). Both fixes keep the profile picked — no re-selection — and
OK stays greyed until the profile is closable. The gap section
lives in the shared base, so Extrude and Revolve get it together.

Piece 5 (sketch creation inside the flow) closes the plan's §1(c)
jump-back for the sketch round-trip: "New sketch" creates the sketch
and enters sketch edit at once, "Edit sketch…" leaves for the
sketch, and closing the sketch editor returns STRAIGHT to the
feature panel — the sketch already the profile, the feature object
the SAME object (no delete-recreate churn, architect SF-4), the
panel's params/operation/axis restored, no re-selection. The panel
MUST be torn down before setEdit (calling setEdit while a guided
panel is open blocks indefinitely — measured Dec 5, probe_p5a; the
P1 teardown-first path works), so the return re-creates the panel
from a state snapshot and re-opens it via a QTimer watcher that
polls getInEdit() until the sketch edit has been seen and ended.
The restored panel runs outside a transaction (option (a) — the
same as a P1 session after a mid-panel sketch creation), with the
feature marked committed so its Cancel still removes the feature.

Piece 6a (guided Pocket, ``Modern_Pocket``) drives the stock
``PartDesign::Pocket`` through its public properties, subclassing
``GuidedPanelBase`` — the first of the four Piece 6 commands
(Pocket, Hole, Fillet, Chamfer, one per piece, same shell). The
panel is the standalone Pocket command, not a duplicate of the P1
Cut path (which creates a Pocket only as the Cut flavour of
Extrude): it opens EMPTY with the profile on "Select" and OK
greyed, accepts an already-used sketch as its profile without
re-prompting (sketch reuse, plan §1(b) — the same sketch that drove
the Pad drives the Pocket), and shows the cut DIRECTION in the
panel ("cuts 5.0 mm above/below the sketch plane") with the
Reversed control visible. The Dec 5 finding is the headline: a
Pocket cuts -normal by default, so on the corpus geometry (sketch
at z=0, solid above) the stock default removes NOTHING — and stock
PartDesign calls that valid (measured Dec 5: Length 5, Reversed
False leaves 1000 mm³, feature valid). The panel therefore computes
the removed volume geometrically (tool ∩ base, see
``pocket_removed_volume``) and, when it is zero, says so inline
("This direction removes nothing — flip Reversed to cut the other
way") and greys OK instead of silently succeeding; flipping
Reversed clears the warning and the cut proceeds. The panel
defaults Reversed ON, so the canonical case cuts into the solid —
the same direction the P1 Cut path already produces for that
geometry. Type list is Dimension / Through all: Pocket
"?TwoLengths" is invalid on 26.3 in every SideType combination
("Resulting fused extrusion is null", measured Dec 5), so no
two-sided Pocket is offered in v1; the P1 helper
``pocket_params_for_interval`` still returns the "TwoLengths"
string for that case, which is NOT in the Pocket enum — a latent
P1 Cut-path wart (the Type write raises inside a blanket
try/except, so a Two-dimensions Cut keeps stale params), recorded
here, not fixed here: no Pocket param set expresses a two-sided
cut on stock 26.3, so the fix belongs with the two-sided Pocket,
not in this piece.

Piece 6b (guided Hole, ``Modern_Hole``) drives the stock
``PartDesign::Hole`` through its public properties, subclassing
``GuidedPanelBase`` — the second of the four Piece 6 commands.
The App mechanism was verified by execution on the 26.3 binary
(probes p6b_probe / probe2 / probe3, Dec 5): the Hole's Profile
is a sketch whose REGULAR ``Part.Point`` geometry are the hole
centres (construction points are ignored, lines are ignored, an
empty or construction-only sketch is invalid); it cuts -normal
from the sketch plane by default (Reversed flips it to +normal),
so a top-face sketch cuts into the solid and a bottom-face sketch
cuts into air while staying valid — the same silent-no-op trap as
the Pocket, and an off-solid centre is silently ignored too
(two centres, one off-solid, valid at the one-hole volume). The
panel therefore owns the whole flow: pick a FACE in the canvas
(the solid stays visible for that row), and the panel creates a
sketch on that face inline with a point at the face centre — the
hole position is picked inside the panel, in the canvas, with
nothing pre-selected and OK greyed until the input is valid; an
existing sketch with points can be picked instead (tree click, or
a canvas click on its point). Diameter + depth (+ Through all)
with live preview from the first keystroke; the preview is RED
(Cut, same as P1/P6a). DrillPoint is set Flat in v1 — the stock
default is Angled (118 deg), which adds a cone past the depth, so
Flat is what makes the panel's geometric removed volume exact
(D5 d5 removes exactly 98.2 mm^3 Flat vs 108.0 Angled); Angled,
threads, and counterbore/countersink (HoleCutType) are later
refinements. The headline check is the P6a rule again: the
removed volume is computed geometrically (fused tool ∩ base, see
``hole_removed_volume``) and, when it is zero, the panel says so
inline and greys OK instead of silently succeeding; a centre that
removes nothing while others cut is named in the warning (OK
stays enabled — the feature still does something). Reversed
defaults OFF (the stock default, which already cuts into the
solid on the canonical top-face geometry — unlike the Pocket,
whose stock default cut away).

Piece 6c (guided Fillet, ``Modern_Fillet``) drives the stock
``PartDesign::Fillet`` through its public properties, subclassing
``GuidedPanelBase`` — the third of the four Piece 6 commands.
The App mechanism was verified by execution on the 26.3 binary
(probe p6c_probe, Dec 5): the Fillet's ``Base`` is a LinkSub naming
the feature to round plus edge and/or face subnames; a FACE sub
is accepted directly and fillets all its edges (the recording's
Fillet #2 — Base=(tip, ["Face6"]) removes exactly what the
expanded edge list removes, 18.5825 mm^3 on the corpus solid), so
the panel stores face picks as face subs. ``Radius`` defaults to
1.0 and may be set before ``Base``; ``UseAllEdges`` exists but is
not offered in v1. A too-large radius leaves the feature Invalid
with the LAST GOOD shape still attached (r=10 keeps the r=1
volume), so the panel reads validity, never the stale shape, and
radius 0 is invalid the same way; a Fillet with no Base is
"valid" with a null shape, so the panel never recomputes one.
The panel opens EMPTY with the Edges/Faces row on "Select" and OK
greyed; edges/faces are picked INSIDE the panel, in the canvas
(clicks accumulate; a face pick adds all its edges), with the
solid force-shown for the pick row (the P6b face-row pattern:
hide the body's sketches, re-assert the solid on a 250 ms timer).
Once the Fillet is valid its own Tip covers the pick point (P6b
bug 10), so later picks land on the Tip and are mapped back to
the base edges/faces geometrically (``fillet_edge_to_base`` /
``fillet_face_to_base``) instead of being dropped. Radius has live
preview from the first keystroke; a radius the fillet cannot be
built with is reported inline ("too large for the selected
edges — try a smaller radius") and greys OK instead of failing
only in the Report view. There is no tangent-chain option in
stock (no such property on 26.3) — a picked edge fillets just
that edge; Tangent Chain stays a recorded Modern parity gap.

Piece 7 (flow return / no-jump-back) closes the plan §1(c) close
behaviour in the shared ``GuidedPanelBase``, so all six panels get
it: after OK/Cancel the selection stays on the new feature (or the
surviving Tip), the workbench the panel opened from is
re-asserted, and the timeline strip is refreshed to show it
(``_return_to_flow``) — one ``runCommand`` then starts the next
guided operation on the same Body with the previous feature as its
base. The close itself was already clean; the jump-back that was
left was the selection-switching observer: the first canvas click
on the new solid after OK switched the ribbon to PartDesign
(probe2, Dec 5). ``ModernDisplayCmd`` now keeps the user in
Modern mode on PartDesign selections (the Modern ribbon already
holds those tools) — the piece-(c) D3 gate is unaffected, it never
selects a PartDesign object while Modern mode is active. Cross-Body
profiles arrive via ShapeBinder (``region_edges`` /
``create_shape_binder``): picking a sketch from another Body stages
an inline "Use via ShapeBinder" offer; accepting it creates a
``PartDesign::ShapeBinder`` in this Body (whole sketch, or the
picked regions' edges — ``InternalFaceN`` is not a valid binder
sub, measured Dec 5) and the feature profiles from the binder.
New Body as a second Body object (Extrude/Revolve only): when the
resolved operation is New Body the panel offers a "Create as a
separate Body object" checkbox; on OK the feature is re-created in
a new Body via the same binder (``_move_feature_to_new_body``) and
the old Body's Tip reverts.

Piece 10a (guided Shell, ``Modern_Shell``) drives the stock
``PartDesign::Thickness`` through its public properties,
subclassing ``GuidedPanelBase`` — the first of the Piece 10 second
wave (Shell / Pattern / Mirror / Loft / Sweep, one per piece, same
shell). The App mechanism was verified by execution on the 26.3
binary (probes p10a_probe–p10a_probe4, Dec 6): the wall thickness
is the ``Value`` property (there is no ``Thickness`` property;
``Value`` defaults to 1.0 and may be set before ``Base``); ``Base``
is a LinkSub naming the feature to shell plus the face subnames to
remove; ``Mode`` defaults to 'Skin', ``Join`` to 'Arc',
``Reversed`` to True (inward shell — the Modern behaviour; setting
Reversed=False flips to a different 23-face geometry, so the panel
pins all three). A too-large thickness does NOT go Invalid: the
feature stays valid=True, State Up-to-date, with the BASE solid
still attached (t=6 on the 10 mm block: vol 1000, 6 faces), so the
panel's headline check is geometric — a shell that builds has
strictly less volume than its base; a failed shell keeps the base
volume exactly (see ``shell_removed_volume``). A Shell with no Base
is "valid" with the base shape, so the panel never recomputes one
(the Fillet pattern). The panel opens EMPTY with the Faces row on
"Select" and OK greyed; faces are picked INSIDE the panel, in the
canvas (clicks accumulate; an edge pick is refused inline — a shell
removes whole faces), with the solid force-shown for the pick row
(the P6b face-row pattern). Once the Shell is valid its own Tip
covers the pick point (P6b bug 10), so later picks land on the Tip
and are mapped back to the base faces geometrically
(``shell_face_to_base``, an alias of ``fillet_face_to_base``). A
thickness the shell cannot be built with is reported inline ("too
large for the solid — try a smaller thickness") and greys OK;
with live preview off, ``accept()`` recomputes and refuses with
the same reason inline (the base backstop cannot catch it — the
feature stays valid — so the Shell panel checks geometrically
before letting the base commit). Inside/outside direction is NOT
offered in v1 (recorded follow-up); the panel always shells
inward.

Piece 10b (guided Pattern, ``Modern_Pattern``) drives the stock
``PartDesign::LinearPattern`` (rectangular) and
``PartDesign::PolarPattern`` (circular) through their public
properties, subclassing ``GuidedPanelBase`` — the second of the
Piece 10 second wave, ONE panel with a mode switch (Rectangular /
Circular) driving the two stock features. The App mechanism was
verified by execution on the 26.3 binary (probes p10b_probe–
p10b_probe10, Dec 6): ``Originals`` is the list of features to
pattern; ``Direction`` / ``Axis`` are LinkSubs naming a sketch
axis (``V_Axis`` / ``H_Axis`` / ``N_Axis``), an origin axis
(``App::Line``, sub ``""``), a model edge (``EdgeN``) — or, for
LinearPattern only, a model face (``FaceN``, its normal is the
direction; a face is NOT a valid PolarPattern axis — it goes
Invalid). ``Mode`` is 'Extent' / 'Spacing' on both: Extent takes
``Length`` (linear, total extent) / ``Angle`` (polar, total angle),
Spacing takes ``Offset`` (linear spacing / polar step in degrees);
``Occurrences`` is the copy count. Defaults: Linear Length 100,
Offset 10, Occurrences 2; Polar Angle 360, Offset 120,
Occurrences 3. Stock traps the panel handles: a pattern with no
Direction / no Originals stays valid with the BASE shape (probes
p10b_probe2/6/7 — validity alone cannot detect the missing
input, so the panel requires both itself); Occurrences 0 or 1 is
valid with no copies (the panel requires >= 2); Offset/Length 0
or a negative linear Offset goes Invalid ("Pattern length too
small" / "Cannot transform invalid support shape"); copies that
all miss the solid leave the volume exactly at the base volume
(the panel's headline geometric check — a pattern that adds
nothing reports inline and greys OK, the P6a Pocket precedent).
Copy volumes UNION, they do not sum — translated copies of a cut
overlap each other (probe10: N_Axis Offset 1, Occ 2 removes 24,
not 40). ``body.addObject`` does NOT advance the Tip for a
Transformed feature (unlike DressUp — probe5: Tip stays on the
original after addObject, BaseFeature None until recompute), so
the panel keeps the Tip on the base solid while open (picks land
on the base solid directly — no Tip-pick map-back is needed; the
pattern shows as the translucent preview) and sets
``body.Tip = pattern`` in ``accept()`` before the base commit
(probe7: safe — BaseFeature stays the original across
recomputes; Cancel aborts the transaction, which restores the
Tip). A second direction (``Direction2``) is NOT offered in v1
(recorded follow-up); the panel is single-direction. Timeline
Edit falls back to the stock panel (no ``_GUIDED_EDIT_KIND``
entry — the P10a Shell precedent); the kind-map entry "pattern"
exists for the snapshot round-trip.

Piece 10c (guided Mirror, ``Modern_Mirror``) drives the stock
``PartDesign::Mirrored`` through its public properties,
subclassing ``GuidedPanelBase`` — the third of the Piece 10 second
wave, ONE panel, no mode switch (a mirror has no numeric
parameters; ``TransformMode`` is pinned to 'Features' in v1).
The App mechanism was verified by execution on the 26.3 binary
(probes p10c_probe–p10c_probe4, Dec 6): ``Originals`` is the list
of features to mirror (v1 mirrors exactly one — a multi-original
[Pad, Pocket] mirror swallows the pocket's copy, 980, an unprobed
stock quirk); ``MirrorPlane`` is a LinkSub naming an origin plane
(``App::Plane``, sub ``""``), a datum plane (``PartDesign::Plane``,
sub ``""``), or a planar face (``FaceN``); a cylindrical face or an
edge as the plane goes Invalid. Stock traps the panel handles: a
Mirrored with Originals but no plane goes Invalid with a null
shape (unlike a Pattern, which stays valid — so the panel never
recomputes until BOTH picks are set, or it would log "No mirror
plane reference specified"); a mirror whose copy falls outside
the solid stays valid with the base shape (the panel's headline
geometric check — delta 0 reports inline and greys OK);
Originals emptied after a compute is valid with the STALE shape
(the panel never reads a delta without an original). A
Transformed feature's BaseFeature is the feature immediately
preceding it in the Body's group order — the solid state at the
mirror's position in the chain (probe4) — so the panel creates
the mirror last and reads the delta against the cached Tip at
open. ``body.addObject`` does NOT advance the Tip for a
Transformed feature, so the panel keeps the Tip on the base solid
while open and sets ``body.Tip = mirror`` in ``accept()``. The
panel opens EMPTY with the Feature and Mirror plane rows on
"Select" and OK greyed; the feature and the plane are picked
INSIDE the panel, in the canvas (a planar face) or from the
standard-plane list / tree (origin and datum planes); a
non-planar face is refused inline. Timeline Edit falls back to
the stock panel (no ``_GUIDED_EDIT_KIND`` entry — the P10a Shell
precedent); the kind-map entry "mirror" exists for the snapshot
round-trip.

Piece 10d (guided Loft, ``Modern_Loft``) drives the stock
``PartDesign::AdditiveLoft`` through its public properties,
subclassing ``GuidedPanelBase`` — the fourth of the Piece 10 second
wave, ONE panel, no mode switch (a loft has no numeric parameters
in v1; ``Ruled`` and ``Closed`` are pinned to their stock defaults
— probes show ``Ruled`` changes nothing on the measured cases).
The App mechanism was verified by execution on the 26.3 binary
(probes p10d_probe–p10d_probe5, Dec 6): ``Profile`` is a LinkSub
naming the first profile sketch (whole sketch, or a single-region
sketch's ``InternalFace1``), ``Sections`` is a LinkSubList naming
the later profiles in order; ``Operation`` is 'Union' (the only
enum value). ``body.addObject`` DOES advance the Tip for an
AdditiveLoft (unlike a Transformed feature), so ``BaseFeature`` is
set at creation — the previous Tip, or None for a first-feature
loft in an empty body — and the panel caches it at open. Stock
traps the panel handles: a Loft with only a Profile goes Invalid
with a null shape (so the panel never recomputes until TWO
profiles are picked); a cleared Loft recomputed goes Invalid with
the STALE shape still attached (probe2 §7/§8 — read validity,
never the shape, the Fillet pattern); a loft whose profiles are
coplanar, or on perpendicular planes, stays VALID with volume
exactly 0.0 (probes §4c/§6 — so the headline check is geometric:
the loft must build AND change the volume, the P6a Pocket
precedent); an open-wire profile goes Invalid ('BRep_API: command
not done'); a multi-region sketch can NEVER be a single-region
profile — even via ``InternalFace1`` the wire-count check reads
the whole sketch ('Sections need to have the same amount of wires
or vertices as the base section'), and a region sub does NOT
restrict the loft (probe5 §2: IF1→IF1 lofts 2 solids, 1151.5 mm³,
not the 583.33 mm³ of the one region) — so the panel picks WHOLE
sketches only and refuses multi-region sketches inline, and the P3
region picker does NOT apply to Loft; a stray open line breaks a
profile even via ``InternalFace1`` (probe4 §3), while construction
geometry is ignored (probe5 §3/§4). A rect→triangle or
rect→circle loft BUILDS (503.91 / 548.84 mm³) — there is no
vertex-count incompatibility in stock. Guide rails do not exist
on ``PartDesign::AdditiveLoft`` (no such property — probe §9), so
they are a recorded follow-up, not v1. The panel opens EMPTY with
the Profiles row on "Select" and OK greyed; profiles are picked
INSIDE the panel, in the canvas (clicks accumulate in pick order)
or from the tree, with the solid hidden while picking (the P1/P2
profile-row pattern — a face would win the pick over a sketch
region at the same screen point). Face profiles are stock-proven
(probe §7) but NOT offered in v1 (they need a pick-mode switch —
recorded follow-up). Subtractive loft is stock-proven too
(``PartDesign::SubtractiveLoft``, same properties, 870.0 mm³ on
the inside-solid fixture — probe2 §3) but NOT built in v1
(recorded follow-up). Timeline Edit falls back to the stock panel
(no ``_GUIDED_EDIT_KIND`` entry — the P10a Shell precedent); the
kind-map entry "loft" exists for the snapshot round-trip.

Piece 10e (guided Sweep, ``Modern_Sweep``) drives the stock
``PartDesign::AdditivePipe`` through its public properties,
subclassing ``GuidedPanelBase`` — the fifth of the Piece 10 second
wave, ONE panel, no mode switch (a sweep has no numeric parameters
in v1; ``Mode`` / ``Transition`` are pinned to their stock defaults
'Standard' / 'Transformed' — probes show both build the same
cylinder on the measured cases). The App mechanism was verified by
execution on the 26.3 binary (probes p10e_probe–p10e_probe2, Dec 6):
``Profile`` is a LinkSub naming the profile sketch (whole sketch),
``Spine`` is a LinkSub naming the path sketch (single open edge,
sub "Edge1" — every Spine form works: "Edge1", "", [], plain
object, probe §3); ``Mode`` is 'Standard' / 'Fixed' / 'Frenet' /
'Auxiliary' / 'Binormal', ``Transition`` is 'Transformed' /
'Right corner' / 'Round corner'. ``body.addObject`` DOES advance
the Tip for an AdditivePipe (unlike a Transformed feature), so
``BaseFeature`` is set at creation — the previous Tip, or None for
a first-feature sweep in an empty body — and the panel caches it at
open. Stock traps the panel handles: a Pipe with only a Profile
goes Invalid ('No spine linked', probe §2) and with only a Spine
goes Invalid ('A fatal error occurred when making the pipe', probe
§3), so the panel never recomputes until BOTH are picked; a cleared
Pipe recomputed goes Invalid with the STALE shape still attached
(probe §12 — read validity, never the shape, the Fillet pattern);
a sweep along a path in the profile plane stays VALID with volume
exactly 0.0 (probe2 §5b — so the headline check is geometric: the
sweep must build AND change the volume, the P6a Pocket precedent);
an open profile goes Invalid (probe §6). The central stock finding
is the re-anchor (probe2 §5): stock ignores where the spine
actually is and sweeps from the profile along the spine's
direction — a path starting at z=5 sweeps z=0..20, a path offset
to x=10 still sweeps at x=0 — so the panel checks the
spine-to-profile-face distance itself and refuses a path that does
not touch the profile face (the check is deliberately against the
FACE, not the plane: a path crossing the plane at x=10 while the
profile sits at the origin crosses the plane but misses the face,
probe2 §5c). Region subs are NOT honored (probe §4: IF1 on a
2-region sketch sweeps 2 solids, 502.65 mm³, not one region's
251.33) — so the panel picks WHOLE sketches only and refuses
multi-region profiles inline, and the P3 region picker does NOT
apply to Sweep; a multi-edge path sketch is refused too (probe
§11b: a 2-edge whole-sketch spine sweeps only the first leg,
125.66 mm³, not the 251.33 mm³ two-leg sweep). A model edge as the
spine is stock-proven (probe §8) but NOT offered in v1 (needs a
pick-mode switch — recorded follow-up). Subtractive pipe is
stock-proven too (``PartDesign::SubtractivePipe``, 1748.67 mm³
through a 2000 mm³ block — probe §10) but NOT built in v1
(recorded follow-up). The panel opens EMPTY with the Profile and
Path rows on "Select" and OK greyed; the profile is picked first
and auto-arms the Path row (the Mirror precedent); the solid is
hidden while picking (the P1/P2 profile-row pattern). Timeline
Edit falls back to the stock panel (no ``_GUIDED_EDIT_KIND``
entry — the P10a Shell precedent); the kind-map entry "sweep"
exists for the snapshot round-trip.

Piece 11 (guided Offset Plane, ``Modern_OffsetPlane``) drives
the stock ``PartDesign::Plane`` through its public properties,
subclassing ``GuidedPanelBase`` — the CONSTRUCT offset plane from the
Modern usage recording (§2, ~128-139 s, 5 clicks). The App mechanism
was verified by execution on the 26.3 binary (probe p11_probe, Dec
6): the datum plane is ``PartDesign::Plane``
(``PartDesign::DatumPlane`` does NOT exist as a document object type);
``AttachmentSupport`` = the picked face, ``MapMode`` = "FlatFace",
``AttachmentOffset`` drives the offset. The sign rule is measured:
FlatFace orients local +Z along the picked face's outward normal, so
a Modern offset 0.50 in INTO the solid is a NEGATIVE local-Z offset
(-12.7 mm) — the panel takes the distance as a positive number in
inches and applies -distance, with a Flip checkbox reversing it; a
naive +distance puts the plane outside the solid and the P12 split
then removes nothing. ``body.addObject`` does NOT advance the Tip
for a datum plane (unlike AdditivePipe/Loft), so the Tip stays the
solid feature; the panel caches it at open and restores it on
Cancel. An unattached plane is Valid (MapMode "Deactivated"), so the
panel's validity check is panel state only (a face picked) — feature
validity cannot gate it. The plane's Shape is an infinite plane (1
face, area 8e+100, bbox ±1e100) — fine for attachment and UpToFace,
but the visible size/colour in the 3D view is a live-GUI check
(open Q-P11a). The panel opens EMPTY with the Plane row on "Select"
and OK greyed; the face is picked in-canvas (the solid stays VISIBLE
while picking — hide_solid=False, the opposite of the sketch
panels); Distance defaults to 0.00 in and auto-focuses on the face
pick (P1 QA SF-4), so typing moves the plane preview live per
keystroke with no extra click — the v1 answer to recording §4 gap 7
(in-canvas input at the cursor); no floating input widget is built.
Timeline Edit falls back to the stock panel (no ``_GUIDED_EDIT_KIND``
entry — the P10a Shell precedent); the kind-map entry "offsetplane"
exists for the snapshot round-trip. The CONSTRUCT strip button goes
live in this piece (Modify / Split Body stays reserved for P12).

Piece 12 (guided Split Body, ``Modern_SplitBody``) drives the
stock ``PartDesign::Pocket`` (``Type = "UpToFace"``) through its
public properties, subclassing ``GuidedPanelBase`` — the MODIFY split
from the Modern usage recording (§2, ~145-152 s, ~7 s, ~6-7 clicks).
There is NO ``PartDesign::Split`` feature on 26.3, so the v1
mechanism is split-via-cut: the committed feature carries Label
"Split Body" while its TypeId stays ``PartDesign::Pocket``
(architect condition 1; Neal's option-(a) decision, Dec 5). The
profile is a sketch covering the FULL cross-section (Q-P12b): the
face profile is valid for block-like models only — on the P0 corpus
model it removes only 500 mm^3 and leaves the cylinder's wings
above the plane (kept 2856.1945, zmax 10.0), while the
full-cross-section sketch achieves the true flat split (kept
2549.1021, zmax 5.0). The cap side is the tool plane's normal side
(the support face's outward normal for a FlatFace datum plane, the
face's outward normal for a face); the profile sketch sits on a
plane parallel to the tool plane beyond the Body's extreme extent
on the cap side. Extend is a no-op for datum-plane tools (the
plane's shape is already infinite) and is shown disabled with the
reason stated, never as a working control (architect condition 2).
The preview is blue = keep (the Pocket's own preview, PreviewColor
blue) and red = split off (a transient red transparent Coin overlay
of the split-off solid — the P4 gap-marker pattern, no document
object), computed by a transient ``SplitAPI.slice`` (Q-P12a). A tool
plane that does not intersect the target Body warns inline ("the
plane misses the body — nothing would be removed") and greys OK
instead of a silently succeeding Pocket that removes nothing (the P6
rule). No datum plane in the document → the Splitting Tool row
offers "create offset plane" inline, which opens the P11 panel and
returns with the new plane already the tool (the P5 return-watcher
pattern). The panel opens EMPTY with the tool on "Select" and OK
greyed; the Body defaults to the active Body, shown explicitly,
changeable by clicking another body in-canvas. Timeline Edit falls
back to the guided Pocket panel (``PartDesign::Pocket`` maps to
"pocket" — the P10a Shell precedent); the kind-map entry
"splitbody" exists for the snapshot round-trip. The MODIFY strip
button goes live in this piece; with it the guided set is complete
(P1-P12).

Piece 8 (Modern mode shell) assembles the mode around the guided
panels: the task strip carries the guided commands (see
``ModernDisplayTaskStrip.COMMAND_SECTIONS``), the timeline strip's
Edit opens the GUIDED panel for a feature
(``edit_snapshot_for_feature`` + ``open_guided_edit`` — the panel
drives the SAME feature object inside one edit transaction, so
Cancel restores the original values and the original feature after
a Pad<->Pocket / Revolution<->Groove flip; architect SF-4), and
the panel offers a mid-panel Body picker when the target is
ambiguous (several Bodies, none active — architect SF-5).
"""

import time

import FreeCAD as App
import Part

try:
    import Sketcher
except Exception:  # noqa: BLE001 - Sketcher is App-level; guard anyway
    Sketcher = None

try:
    import FreeCADGui as Gui
except Exception:  # noqa: BLE001 - FreeCADCmd has no Gui
    Gui = None

try:
    from PySide import QtCore, QtWidgets
except Exception:  # noqa: BLE001 - headless
    QtCore = None
    QtWidgets = None


# ---------------------------------------------------------------------------
# GUI-optional core: document / Body / sketch / Pad / tool shape / operation
# ---------------------------------------------------------------------------

def ensure_document():
    """Return the active document, creating one if none is open."""
    doc = App.ActiveDocument
    if doc is None:
        doc = App.newDocument("Modern")
    return doc


def get_bodies(doc):
    return [o for o in doc.Objects
            if o.isDerivedFrom("PartDesign::Body")]


def active_body(doc):
    """Return the active Body, or the single Body, or None.

    Mirrors the stock auto-activate rule (Utils.cpp getBody: exactly one
    Body is silently auto-activated) without ever opening the modal
    DlgActiveBody.
    """
    bodies = get_bodies(doc)
    if not bodies:
        return None
    if Gui is not None:
        try:
            view = Gui.ActiveDocument.ActiveView
            active = view.getActiveObject("Body")
            if active is not None and active in bodies:
                return active
        except Exception:
            pass
    if len(bodies) == 1:
        return bodies[0]
    return bodies[0]


def ensure_body(doc):
    """Return a Body, auto-creating + activating one when missing.

    The New Sketch ``makeBody`` pattern (SketchWorkflow.cpp,
    createBodyOrThrow, 26.3): ``addObject('PartDesign::Body')`` then
    make it the active Body.  No feature command does this today
    (flow measurement S2); the guided flow does.
    """
    body = active_body(doc)
    if body is not None:
        return body
    body = doc.addObject("PartDesign::Body", "Body")
    doc.recompute()
    if Gui is not None and getattr(Gui, "ActiveDocument", None) is not None:
        try:
            Gui.ActiveDocument.ActiveView.setActiveObject("Body", body)
        except Exception as exc:  # noqa: BLE001 - activation is best-effort
            App.Console.PrintWarning(
                "Modern_Extrude: could not set active Body (%s)\n" % exc)
    return body


def active_body_explicit(doc):
    """The view's active Body, or None — no silent fallback.

    Piece 8: ``active_body()`` silently takes the first Body when
    several exist and none is active (architect SF-5); this returns
    only what the view actually has active, so the panel can tell
    the ambiguous case apart from a real choice."""
    if Gui is None:
        return None
    try:
        view = Gui.ActiveDocument.ActiveView
        active = view.getActiveObject("Body")
        bodies = get_bodies(doc)
        if active is not None and active in bodies:
            return active
    except Exception:
        pass
    return None


def body_choice_ambiguous(doc):
    """True when several Bodies exist and none is active — the case
    where the panel must offer a Body picker instead of silently
    taking the first (architect SF-5, Piece 8)."""
    return len(get_bodies(doc)) > 1 and active_body_explicit(doc) is None


def feature_parent_body(feature):
    """The PartDesign Body owning ``feature``, or None."""
    if feature is None:
        return None
    try:
        parent = feature.getParentGeoFeatureGroup()
        if parent is not None and parent.isDerivedFrom("PartDesign::Body"):
            return parent
    except Exception:
        pass
    try:
        doc = feature.Document
        for body in get_bodies(doc):
            if body.hasObject(feature):
                return body
    except Exception:
        pass
    return None


# Piece 8: guided edit — the timeline strip's Edit opens the GUIDED
# panel for a feature (plan §1(e)), with the feature's current
# values.  The snapshot is the same dict ``_snapshot_state`` builds
# for the Piece 5 sketch return, plus ``"edit": True``; the panel is
# re-opened through ``_reopen_guided_panel`` (Gui branch), which
# opens one edit transaction around the session (architect SF-4:
# no mid-panel commits combined with replacement — Cancel aborts
# the transaction, restoring the original values AND the original
# feature object after a Pad<->Pocket / Revolution<->Groove flip;
# verified headless, probe3, Dec 5).
_GUIDED_EDIT_KIND = {
    "PartDesign::Pad": "extrude",
    "PartDesign::Pocket": "pocket",
    "PartDesign::Revolution": "revolve",
    "PartDesign::Groove": "revolve",
    "PartDesign::Hole": "hole",
    "PartDesign::Fillet": "fillet",
    "PartDesign::Chamfer": "chamfer",
}
_GUIDED_EDIT_COMMAND = {
    "extrude": "Modern Extrude",
    "revolve": "Modern Revolve",
    "pocket": "Modern Pocket",
    "hole": "Modern Hole",
    "fillet": "Modern Fillet",
    "chamfer": "Modern Chamfer",
}


def _binder_profile_parts(binder):
    """(sketch, region subs) behind a ShapeBinder's Support.

    Whole-sketch binders carry the sketch bare; region binders carry
    ``(sketch, [edge subs])`` — the regions are recovered by matching
    each closed region's edges (``region_edges``) against the bound
    edges.  Returns (None, []) when the Support names no sketch."""
    sketch = None
    edge_subs = []
    try:
        support = binder.Support
    except Exception:
        return None, []
    if support is None:
        return None, []
    if isinstance(support, tuple):
        support = list(support)
    if isinstance(support, list):
        if not support:
            return None, []
        first = support[0]
        if isinstance(first, tuple):
            sketch = first[0]
            edge_subs = list(first[1]) if len(first) > 1 else []
        else:
            sketch = first
    else:
        sketch = support
    if sketch is None:
        return None, []
    if not edge_subs:
        return sketch, []
    subs = []
    try:
        for subname, _area in sketch_regions(sketch):
            edges = region_edges(sketch, subname)
            if edges and all(e in edge_subs for e in edges):
                subs.append(subname)
    except Exception:
        pass
    return sketch, subs


def _profile_link_parts(feature):
    """(sketch, subs, binder) behind ``feature.Profile``.

    ``Profile`` reads back as a tuple ``(obj, [subs])`` on 26.3.
    When the link points at a ShapeBinder, the sketch is recovered
    from the binder's Support (whole-sketch, or the regions whose
    edges the binder binds) and the binder is returned so the panel
    keeps profiling through it."""
    sketch = None
    subs = []
    binder = None
    try:
        prof = feature.Profile
    except Exception:
        return None, [], None
    if prof is None:
        return None, [], None
    obj = prof[0] if isinstance(prof, tuple) else prof
    raw_subs = list(prof[1]) if isinstance(prof, tuple) and len(prof) > 1 else []
    if obj is None:
        return None, [], None
    try:
        if obj.isDerivedFrom("PartDesign::ShapeBinder"):
            binder = obj
            sketch, subs = _binder_profile_parts(binder)
            return sketch, subs, binder
    except Exception:
        pass
    try:
        if obj.isDerivedFrom("Sketcher::SketchObject"):
            sketch = obj
            subs = [s for s in raw_subs if isinstance(s, str)]
    except Exception:
        pass
    return sketch, subs, binder


def _axis_snapshot_parts(feature):
    """(object Name, subname) for ``feature.ReferenceAxis``, or None."""
    try:
        ref = feature.ReferenceAxis
    except Exception:
        return None
    if ref is None:
        return None
    try:
        obj = ref[0] if isinstance(ref, tuple) else ref
        subs = list(ref[1]) if isinstance(ref, tuple) and len(ref) > 1 else []
    except Exception:
        return None
    if obj is None:
        return None
    return (obj.Name, subs[0] if subs else "")


def _hole_face_parts(sketch):
    """(object Name, subname) for the face a Hole's profile sketch was
    attached to, or None (a manual point sketch).  The auto sketch is
    attached FlatFace to (feature, "FaceN")."""
    if sketch is None:
        return None
    try:
        support = sketch.AttachmentSupport
    except Exception:
        return None
    if not support:
        return None
    try:
        first = support[0]
        if isinstance(first, tuple):
            obj = first[0]
            subs = list(first[1]) if len(first) > 1 else []
        else:
            obj = first
            subs = []
    except Exception:
        return None
    if obj is None or not subs or not subs[0].startswith("Face"):
        return None
    try:
        if not obj.isDerivedFrom("Part::Feature"):
            return None
    except Exception:
        return None
    return (obj.Name, subs[0])


# Piece 9: sketch editing inside the flow — the profile-link break
# signal and the sketch's consumers.
#
# Measured (probe1/probe3, Dec 6): deleting the geometry of a profiled
# region breaks the feature's element-map link — the stored Profile sub
# becomes ``?InternalFaceN`` and the feature goes invalid.  But
# RE-WRITING the plain sub name (exactly what the panel's
# ``_set_feature_profile`` does on every sync) silently HEALS the link
# to the RENUMBERED region (probe3: CoM (5,5) -> (25,5), same area, same
# volume — nothing in the volume betrays it).  So the break must be
# detected from the STORED link BEFORE any rewrite, never from a
# re-resolved name: ``stored_profile_link_broken`` reads the feature's
# stored Profile subs for the ``?`` prefix.  A legitimate rework does
# NOT trip it: deleting an arc and redrawing it — identical or with a
# different radius — keeps the link intact and the feature follows
# (probe2, Q4b/Q4c: valid, no ``?``, volume follows).  The signal is
# therefore the element map's verdict, not a shape fingerprint (a
# fingerprint would false-positive on exactly that rework).
def stored_profile_link_broken(feature):
    """The broken sub name behind ``feature``'s stored Profile link,
    or None when the link resolves.

    Reads the STORED subs (``?``-prefixed when the element map could
    not resolve them after a sketch change) — never
    ``sketch.getSubObject``, which re-resolves the bare name to
    whatever region now holds it (probe3).  A ShapeBinder profile is
    checked through its Support the same way.  Headless-safe: pure
    App-level reads, used by the P9 core gate.
    """
    if feature is None:
        return None
    try:
        prof = feature.Profile
    except Exception:
        return None
    if prof is None:
        return None
    obj = prof[0] if isinstance(prof, tuple) else prof
    raw_subs = list(prof[1]) if isinstance(prof, tuple) and len(prof) > 1 else []
    if obj is None:
        return None
    try:
        if obj.isDerivedFrom("PartDesign::ShapeBinder"):
            try:
                support = obj.Support
            except Exception:
                return None
            if support is None:
                return None
            if isinstance(support, tuple):
                support = list(support)
            subs = []
            if isinstance(support, list):
                for entry in support:
                    if isinstance(entry, tuple) and len(entry) > 1:
                        subs.extend(list(entry[1]))
            for sub in subs:
                if isinstance(sub, str) and sub.startswith("?"):
                    return sub.lstrip("?")
            return None
    except Exception:
        pass
    for sub in raw_subs:
        if isinstance(sub, str) and sub.startswith("?"):
            return sub.lstrip("?")
    return None


def sketch_consumers(sketch):
    """PartDesign features consuming ``sketch`` as their profile, in
    Body Group order (all Bodies in the document — a cross-Body
    consumer via ShapeBinder counts too).  Headless-safe; used by the
    P9 core gate and the browser/timeline flow return.
    """
    consumers = []
    if sketch is None:
        return consumers
    try:
        doc = sketch.Document
    except Exception:
        return consumers
    if doc is None:
        return consumers
    for body in get_bodies(doc):
        try:
            group = list(body.Group)
        except Exception:
            group = []
        for obj in group:
            if obj is sketch:
                continue
            try:
                if not obj.isDerivedFrom("PartDesign::Feature"):
                    continue
            except Exception:
                continue
            try:
                s2, _subs2, _binder2 = _profile_link_parts(obj)
            except Exception:
                continue
            if s2 is not None and s2.Name == sketch.Name:
                consumers.append(obj)
    return consumers


def flow_return_target(sketch):
    """The feature the flow returns to after a sketch edit: the LAST
    consumer in Body order (the latest feature the sketch feeds), or
    the sketch itself when nothing consumes it.  Headless-safe.
    """
    consumers = sketch_consumers(sketch)
    if consumers:
        return consumers[-1]
    return sketch


def edit_snapshot_for_feature(feature):
    """Build the Piece 5 snapshot for EDITING ``feature`` in its
    guided panel (Piece 8), from the feature's live values — or
    None when the feature is not guided-editable (the timeline
    falls back to the stock panel).

    Not guided-editable: a TypeId with no guided panel; a Pad /
    Revolution / Pocket / Hole whose type enum the guided panel
    does not offer (e.g. Pocket UpToFace — the P12 split mechanism
    — or Pad UpToFirst); a suppressed feature (its params do not
    recompute, so the panel cannot show live values); a feature
    with no parent Body.  The committed operation is recorded as a
    MANUAL override (never "Automatic"): the feature IS a Join /
    Cut / New Body already, and re-detecting on open could flip a
    committed Join into a Cut (the corpus Revolve auto-detects
    Cut) and replace the feature before the user touches anything.
    """
    if feature is None:
        return None
    try:
        if getattr(feature, "Suppressed", False):
            return None
    except Exception:
        pass
    kind = _GUIDED_EDIT_KIND.get(feature.TypeId)
    if kind is None:
        return None
    body = feature_parent_body(feature)
    if body is None:
        return None
    try:
        doc = feature.Document
    except Exception:
        return None
    sketch, subs, binder = _profile_link_parts(feature)
    params = {}
    operation = "Automatic"
    try:
        if kind == "extrude":
            type_map = {"Length": "Dimension",
                        "TwoLengths": "Two dimensions",
                        "UpToLast": "Up to last"}
            type_ = type_map.get(feature.Type)
            if type_ is None:
                return None
            params = {
                "type": type_,
                "length": float(feature.Length),
                "length2": float(feature.Length2),
                "reversed": bool(feature.Reversed),
                "midplane": bool(feature.Midplane),
            }
            if feature.BaseFeature is not None:
                operation = "Join"
            else:
                operation = "New Body"
        elif kind == "pocket":
            type_map = {"Length": "Dimension",
                        "ThroughAll": "Through all"}
            type_ = type_map.get(feature.Type)
            if type_ is None:
                return None
            params = {
                "type": type_,
                "depth": float(feature.Length),
                "reversed": bool(feature.Reversed),
                "midplane": bool(feature.Midplane),
            }
            operation = "Cut"
        elif kind == "revolve":
            type_map = {"Angle": "Angle",
                        "?TwoAngles": "Two angles"}
            type_ = type_map.get(feature.Type)
            if type_ is None:
                return None
            axis = _axis_snapshot_parts(feature)
            params = {
                "type": type_,
                "angle": float(feature.Angle),
                "angle2": float(feature.Angle2),
                "reversed": bool(feature.Reversed),
                "midplane": bool(feature.Midplane),
                "axis": list(axis) if axis is not None else None,
            }
            if feature.TypeId == "PartDesign::Groove":
                operation = "Cut"
            elif feature.BaseFeature is not None:
                operation = "Join"
            else:
                operation = "New Body"
        elif kind == "hole":
            type_map = {"Dimension": "Dimension",
                        "ThroughAll": "Through all"}
            type_ = type_map.get(feature.DepthType)
            if type_ is None:
                return None
            face = _hole_face_parts(sketch)
            params = {
                "type": type_,
                "diameter": float(feature.Diameter),
                "depth": float(feature.Depth),
                "reversed": bool(feature.Reversed),
                "face": list(face) if face is not None else None,
                "face_sketch": (sketch.Name if face is not None
                                and sketch is not None else None),
            }
            operation = "Cut"
        elif kind in ("fillet", "chamfer"):
            try:
                base = feature.Base
            except Exception:
                base = None
            edge_subs = []
            face_subs = []
            if base is not None:
                try:
                    raw = list(base[1]) if isinstance(base, tuple) else []
                except Exception:
                    raw = []
                for sub in raw:
                    if isinstance(sub, str) and sub.startswith("Face"):
                        face_subs.append(sub)
                    elif isinstance(sub, str) and sub.startswith("Edge"):
                        edge_subs.append(sub)
            if kind == "fillet":
                params = {"radius": float(feature.Radius),
                          "edges": edge_subs, "faces": face_subs}
                operation = "Fillet"
            else:
                params = {"size": float(feature.Size),
                          "edges": edge_subs, "faces": face_subs}
                operation = "Chamfer"
    except Exception:
        return None
    try:
        wb = Gui.activeWorkbench()
        wb_name = (wb.name() if callable(getattr(wb, "name", None))
                   else str(wb))
    except Exception:
        wb_name = None
    return {
        "panel": kind,
        "command": _GUIDED_EDIT_COMMAND[kind],
        "wb": wb_name,
        "doc": doc.Name,
        "body": body.Name,
        "feature": feature.Name,
        "sketch": sketch.Name if sketch is not None else None,
        "subs": list(subs),
        "binder": binder.Name if binder is not None else None,
        "operation": operation,
        "recompute": True,
        "params": params,
        "edit": True,
    }


def find_sketches(doc, body=None):
    """Sketches usable as a profile, preferring the Body's own."""
    sketches = [o for o in doc.Objects
                if o.isDerivedFrom("Sketcher::SketchObject")]
    if body is not None:
        in_body = [s for s in sketches if body.hasObject(s)]
        if in_body:
            return in_body
    return sketches


def sketch_is_closed(sketch):
    """True if the sketch has at least one closed wire (whole-sketch Pad
    needs this; Dec 5 rule: only closure matters, fully constrained
    is NOT required)."""
    try:
        shape = sketch.Shape
    except Exception:
        return False
    if shape.isNull():
        return False
    wires = shape.Wires
    return any(w.isClosed() for w in wires)


def sketch_fully_closed(sketch):
    """True if the sketch has at least one wire and EVERY wire is closed.

    A whole-sketch Pad needs this: one open regular line anywhere
    breaks it ("Wire is not closed").  Construction geometry is not in
    the Shape, so it never counts here.  (Architect SF-2 / note 6:
    ``sketch_is_closed`` is true when ANY wire is closed, which lets a
    mixed sketch past validation and fail only at accept().)
    """
    try:
        shape = sketch.Shape
    except Exception:
        return False
    if shape.isNull():
        return False
    wires = shape.Wires
    return bool(wires) and all(w.isClosed() for w in wires)


def _open_end_records(sketch):
    """[(geoId, posId, local_point, global_point)] for the sketch's
    true open ends.

    Counts endpoint occurrences over the REGULAR (non-construction)
    geometry in sketch-local coordinates: an endpoint occurring
    exactly once is an open end.  Construction geometry is not in
    the Shape, so it never counts; external geometry is not in
    ``sketch.Geometry``, so it never counts either.  Coincident
    endpoints count once per geometry sharing them, so a closed
    rectangle corner (two lines) is not an open end, a line dangling
    from a corner is (its free end counts once), and a near-miss
    (endpoints a few 1e-5 mm apart) counts as two open ends — the
    case the Validate fix snaps shut.  Endpoints are keyed at 1e-6
    mm, so only sub-nanometre noise merges.  ``posId`` is the
    Sketcher convention: 1 = start, 2 = end.
    """
    records = []
    if sketch is None:
        return records
    try:
        geometry = sketch.Geometry
    except Exception:
        return records
    try:
        placement = sketch.Placement
    except Exception:
        placement = None
    ends = []  # (geoId, posId, local Vector)
    counts = {}
    for geo_id, geo in enumerate(geometry):
        try:
            if sketch.getConstruction(geo_id):
                continue
        except Exception:
            pass
        for pos_id, attr in ((1, "StartPoint"), (2, "EndPoint")):
            try:
                point = getattr(geo, attr)
            except Exception:
                continue
            if point is None:
                continue
            key = (round(point.x, 6), round(point.y, 6))
            counts[key] = counts.get(key, 0) + 1
            ends.append((geo_id, pos_id, point))
    for geo_id, pos_id, point in ends:
        key = (round(point.x, 6), round(point.y, 6))
        if counts.get(key, 0) != 1:
            continue
        if placement is not None:
            try:
                global_point = placement.multVec(point)
            except Exception:
                global_point = point
        else:
            global_point = point
        records.append((geo_id, pos_id, point, global_point))
    return records


def open_endpoints(sketch):
    """Open ends of the sketch, as (x, y) sketch-plane pairs.

    P4 semantics (corrected from P1): only TRUE open ends — an
    endpoint occurring exactly once over the regular geometry —
    in sketch-local coordinates.  P1 returned every vertex of
    every open wire, closed corners included, which named the gap
    wrong (a U-shape reported four points for a two-end gap).
    """
    return [(round(p.x, 3), round(p.y, 3))
            for _gid, _pos, p, _g in _open_end_records(sketch)]


def open_gap_points(sketch):
    """Global positions of the sketch's open ends, as [App.Vector].

    The 3D-view gap highlight (Piece 4) marks exactly these points.
    """
    return [g for _gid, _pos, _p, g in _open_end_records(sketch)]


def open_gap_endpoints(sketch):
    """(geoId, posId) of every open endpoint — the addresses the
    Validate fix constrains and the construction fix marks."""
    return [(gid, pos) for gid, pos, _p, _g in _open_end_records(sketch)]


def open_gap_geometries(sketch):
    """GeoIds of the regular geometries with an open endpoint — the
    "open lines" the construction fix marks.  A geometry whose
    endpoints all coincide with others (e.g. the bottom of a
    U-shape, or every side of a closed rectangle next to a stray
    line) is NOT open, so it survives the fix and the closed wire
    it belongs to stays a valid profile."""
    return sorted({gid for gid, _pos, _p, _g in _open_end_records(sketch)})


def nearest_gap_distance(sketch):
    """Distance in mm between the two closest open ends, or None
    when fewer than two open ends exist.  Names how wide the gap
    is — and whether the Validate fix can snap it (its tolerance
    is 1e-4 mm)."""
    points = open_gap_points(sketch)
    if len(points) < 2:
        return None
    best = None
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            try:
                d = points[i].distanceToPoint(points[j])
            except Exception:
                continue
            if best is None or d < best:
                best = d
    return best


def close_gaps_by_coincidence(sketch, tolerance=1e-4):
    """Close the gap the Validate-sketch way: add coincident
    constraints on the open endpoints.

    Stock detection (``detectMissingPointOnPointConstraints`` at the
    stock default tolerance 1e-4 mm — the Validate dialog's default
    list entry), scoped to pairs touching an open end, so the fix
    only ever constrains the gap and never the sketch's other
    unconstrained corners.  The solver snaps near-miss ends
    together on recompute (measured: a 5e-5 mm miss closes and the
    Pad proceeds at exactly 1000 mm^3); ends further apart than the
    tolerance are not found and nothing is added.  Returns
    (added, found): constraints added, and missing coincidences
    detected in the whole sketch.  Recomputes when anything was
    added.
    """
    if sketch is None or Sketcher is None:
        return (0, 0)
    try:
        open_ends = set(open_gap_endpoints(sketch))
        if not open_ends:
            return (0, 0)
        sketch.detectMissingPointOnPointConstraints(float(tolerance),
                                                  True)
        missing = list(sketch.MissingPointOnPointConstraints)
        added = 0
        for first, first_pos, second, second_pos, _type in missing:
            if ((first, first_pos) in open_ends
                    or (second, second_pos) in open_ends):
                try:
                    sketch.addConstraint(Sketcher.Constraint(
                        "Coincident", first, first_pos, second,
                        second_pos))
                    added += 1
                except Exception:
                    pass
        if added:
            try:
                sketch.Document.recompute()
            except Exception:
                pass
        return (added, len(missing))
    except Exception:
        return (0, 0)


def mark_open_geometry_construction(sketch):
    """Turn every regular geometry with an open endpoint into
    construction geometry, so the profile closes on the closed wire
    that is left (a stray line next to a closed rectangle leaves
    the rectangle; a U-shape's sides go construction and the
    bottom line is left open, honestly reported — there is no
    closed wire to fall back on).  Returns [geoId] marked, and
    recomputes when non-empty."""
    if sketch is None:
        return []
    marked = []
    try:
        for geo_id in open_gap_geometries(sketch):
            try:
                if sketch.getConstruction(geo_id):
                    continue
            except Exception:
                pass
            try:
                sketch.setConstruction(geo_id, True)
                marked.append(geo_id)
            except Exception:
                pass
        if marked:
            try:
                sketch.Document.recompute()
            except Exception:
                pass
    except Exception:
        return []
    return marked


def origin_planes(body):
    """(name, object) pairs for the Body origin planes, XY/XZ/YZ order."""
    planes = []
    try:
        origin = body.Origin
        feats = origin.OriginFeatures if origin else []
    except Exception:
        return planes
    wanted = {"XY_Plane": "XY plane", "XZ_Plane": "XZ plane",
              "YZ_Plane": "YZ plane"}
    by_role = {}
    for feat in feats:
        role = getattr(feat, "Role", "")
        if role in wanted:
            by_role[role] = feat
    for role in ("XY_Plane", "XZ_Plane", "YZ_Plane"):
        if role in by_role:
            planes.append((wanted[role], by_role[role]))
    return planes


def _plane_base_feature(body, feature):
    """The feature owning the solid before the feature under edit.

    On the create path the Body Tip is the new, still-empty feature,
    so the Tip is not the base solid; on the edit path the feature
    is mid-chain and the Tip already contains its effect. The base
    is ``feature.BaseFeature`` when the feature has one, else the
    Tip — the same rule as ``_base_shape``, but returning the
    feature (the sketch attach needs the owner, not just its shape).
    Returns None when there is no prior solid.
    """
    base = None
    if feature is not None:
        try:
            base = feature.BaseFeature
        except Exception:
            base = None
    if base is None:
        try:
            base = body.Tip
        except Exception:
            base = None
    return base


def planar_faces(body, feature=None):
    """(label, (feature, subname)) pairs for planar faces of the
    Body's base solid.

    Lets a new sketch attach to an existing planar face, not only to
    an origin plane. The faces belong to the base solid (see
    ``_plane_base_feature``): reading the Body Tip lists no faces at
    all on the create path, because the Tip is the new empty feature
    (F3 probe: the plane combo showed only origin planes with a
    1000 mm^3 block present). Empty until the Body has a solid.
    """
    faces = []
    try:
        base = _plane_base_feature(body, feature)
        if base is None:
            return faces
        shape = base.Shape
        if shape is None or shape.isNull():
            return faces
        for i, face in enumerate(shape.Faces):
            surf = face.Surface
            if surf.TypeId == "Part::GeomPlane":
                faces.append(("Face %d of %s" % (i + 1, base.Label),
                              (base, "Face%d" % (i + 1))))
    except Exception:
        pass
    return faces


def create_sketch(doc, body, support):
    """Create a sketch in ``body`` attached to ``support``.

    ``support`` is (object, subname) — an origin plane (subname "")
    or a planar face (subname "FaceN").  Returns the sketch.
    """
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    obj, sub = support
    try:
        sk.AttachmentSupport = [(obj, sub)]
    except Exception:
        sk.Support = [(obj, sub)]
    sk.MapMode = "FlatFace"
    doc.recompute()
    return sk


def create_guided_pad(doc, body, sketch, length=10.0):
    """Create a Pad on ``sketch`` in ``body`` and recompute.

    The same App calls the stock flow makes (Command.cpp base_worker):
    new ``PartDesign::Pad``, ``body.addObject``, ``Profile = sketch``,
    ``Length``.  No transaction is opened here — the GUI panel owns
    the transaction; the headless corpus calls this directly.
    """
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    if sketch is not None:
        pad.Profile = sketch
    pad.Length = float(length)
    doc.recompute()
    return pad


def pad_volume(pad):
    """Volume in mm^3, or None if the Pad has no valid solid."""
    try:
        if pad is None or pad.Shape.isNull():
            return None
        if not pad.isValid():
            return None
        return pad.Shape.Volume
    except Exception:
        return None


def profile_faces(sketch, subs=None):
    """Faces of the profile: the named ``InternalFaceN`` subelements,
    or one face per closed wire for a whole-sketch profile."""
    faces = []
    if subs:
        for sub in subs:
            try:
                face = sketch.getSubObject(sub)
            except Exception:
                face = None
            if face is not None and hasattr(face, "Area"):
                faces.append(face)
        return faces
    try:
        shape = sketch.Shape
        if shape.isNull():
            return faces
        for wire in shape.Wires:
            if not wire.isClosed():
                continue
            try:
                faces.append(Part.Face(wire))
            except Exception:
                pass
    except Exception:
        pass
    return faces


def face_normal(face):
    """Outward normal of a planar face, at its parameter centre (F2).

    A solid-face profile has no sketch placement to take the normal
    from, so the tool builders take it from the face itself. Measured
    on the corpus block: top face (0, 0, 1), side face (0, -1, 0).
    Falls back to the plane's axis, then +Z, so a degenerate face
    still yields a direction instead of raising.
    """
    if face is None:
        return App.Vector(0, 0, 1)
    try:
        u0, u1, v0, v1 = face.ParameterRange
        return face.normalAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
    except Exception:
        pass
    try:
        return face.Surface.Axis
    except Exception:
        return App.Vector(0, 0, 1)


def sketch_regions(sketch):
    """Closed regions of a sketch: [(subname, area), ...].

    One entry per closed wire, named ``InternalFaceN`` in the order
    of ``InternalShape.Faces`` (verified headless, P3: a 10x10 +
    20x10 sketch reports areas [100, 200] both through
    ``InternalShape.Faces`` and through
    ``getSubObject("InternalFaceN")``). The name is resolved through
    ``getSubObject``, never assumed from the face order alone, so the
    returned names are exactly the ones a Pad/Revolution
    ``Profile = (sketch, [names])`` accepts. Open geometry yields no
    face and is ignored by construction; a regular line through a
    region splits it, a construction line does not (recording §4.9 —
    both verified headless, P3 core). Returns [] for a sketch with no
    closed wire (``InternalShape`` null) or no sketch at all.
    """
    regions = []
    if sketch is None:
        return regions
    try:
        shape = sketch.InternalShape
    except Exception:
        return regions
    if shape is None or shape.isNull():
        return regions
    try:
        count = len(shape.Faces)
    except Exception:
        return regions
    for i in range(1, count + 1):
        name = "InternalFace%d" % i
        try:
            face = sketch.getSubObject(name)
        except Exception:
            face = None
        if face is not None and hasattr(face, "Area"):
            try:
                regions.append((name, float(face.Area)))
            except Exception:
                pass
    return regions


def route_click_to_sketch_region(panel, pnt):
    """Route a canvas click on a solid to the sketch region under it.

    QA SF-3: on a hide-row (profile row) the user clicks a sketch
    region, but the ray hits the solid sitting on top of the sketch
    first, so the pick lands on a Pad face and the panel has to
    recover. Instead, intersect the view ray through the click
    point with each candidate sketch's plane and test the hit
    against the sketch's regions — the click then lands on the
    region directly (verified in probe3: a (5, 5, 10) Pad-face
    click routes to InternalFace1, ``isInside`` True).

    Candidates: the panel's current sketch first, then the other
    sketches of the panel's Body. Returns (sketch, region_name) or
    None when no region contains the hit. Read-only geometry
    queries only — safe to call inside the pick notification.
    """
    if panel is None or pnt is None:
        return None
    try:
        point = App.Vector(pnt)
    except Exception:
        return None
    # View direction (the direction the camera looks); fall back to
    # an orthogonal projection when the view is unavailable.
    direction = None
    try:
        view = Gui.ActiveDocument.ActiveView
        direction = App.Vector(view.getViewDirection())
        if direction.Length < 1e-9:
            direction = None
        else:
            direction.normalize()
    except Exception:
        direction = None
    # Candidate sketches: the panel's own first, then the Body's.
    sketches = []
    try:
        current = getattr(panel, "sketch", None)
        if current is not None:
            sketches.append(current)
        doc = getattr(panel, "doc", None)
        body = getattr(panel, "body", None)
        if doc is not None:
            for sk in find_sketches(doc, body):
                if all(s is not sk for s in sketches):
                    sketches.append(sk)
    except Exception:
        return None
    for sk in sketches:
        try:
            # F1: a hidden sketch's regions are not pickable — the
            # pick ray must not pass through it to a region. A
            # sketch with no view provider (headless) is treated
            # as visible.
            _vobj = getattr(sk, "ViewObject", None)
            if _vobj is not None and not _vobj.Visibility:
                continue
            placement = sk.Placement
            base = placement.Base
            normal = placement.Rotation.multVec(App.Vector(0, 0, 1))
            hit = None
            if direction is not None:
                denom = direction.dot(normal)
                if abs(denom) >= 1e-9:
                    t = (base - point).dot(normal) / denom
                    if t >= 0:
                        hit = point + direction * t
            if hit is None:
                # Ray parallel to the plane (or the plane behind the
                # click point): project the click point onto the
                # plane along the plane normal instead.
                hit = point - normal * (point - base).dot(normal)
            for name, _area in sketch_regions(sk):
                try:
                    face = sk.getSubObject(name)
                except Exception:
                    face = None
                if face is None:
                    continue
                try:
                    if face.isInside(hit, 1e-4, True):
                        return (sk, name)
                except Exception:
                    continue
        except Exception:
            continue
    return None


def region_edges(sketch, subname):
    """Edge subnames of the closed wire behind ``InternalFaceN``.

    Piece 7 (ShapeBinder): a ``PartDesign::ShapeBinder`` resolves its
    ``Support`` subs against the sketch's public ``Shape`` (wires /
    edges only) — ``InternalFaceN`` is NOT a valid subname there
    (\"Invalid shape name InternalFace2\", measured Dec 5, probe1), so
    a region binder is built from the region's EDGES instead. The
    match is geometric: a sketch edge belongs to the region when it
    coincides with one of the face's edges (distance 0 and equal
    length). Verified headless (probe3): region 1 -> Edge1..4,
    region 2 -> Edge5..8 on a two-rectangle sketch. Returns [] for a
    sketch with no such face or no sketch at all.
    """
    edges = []
    if sketch is None:
        return edges
    try:
        face = sketch.getSubObject(subname)
    except Exception:
        return edges
    if face is None:
        return edges
    try:
        face_edges = face.Edges
        shape_edges = sketch.Shape.Edges
    except Exception:
        return edges
    for i, edge in enumerate(shape_edges):
        for fedge in face_edges:
            try:
                if (edge.distToShape(fedge)[0] <= 1e-7
                        and abs(edge.Length - fedge.Length) <= 1e-7):
                    edges.append("Edge%d" % (i + 1))
                    break
            except Exception:
                pass
    return edges


def create_shape_binder(doc, body, sketch, subs=None):
    """Create a ``PartDesign::ShapeBinder`` in ``body`` for ``sketch``.

    Piece 7 (ShapeBinder): the clean cross-Body profile route (the
    headless cross-Body Pad works with only an out-of-scope warning,
    plan §1(b) — the binder is the route the flow offers). With
    ``subs`` (region picks) the binder binds exactly those regions'
    edges (``region_edges`` — ``InternalFaceN`` is not a valid binder
    sub); without subs it binds the whole sketch. Verified headless
    (probe2): a whole-sketch binder drives a Pad of 2000 mm^3 (both
    regions), an edge-sub binder drives exactly 1000 mm^3, and a
    binder of a point sketch drives a Hole of 901.8252 mm^3 — the
    same volumes as the direct profiles. The binder follows sketch
    edits through its ``Support`` link.
    """
    binder = doc.addObject("PartDesign::ShapeBinder", "ShapeBinder")
    body.addObject(binder)
    if subs:
        edge_subs = []
        for sub in subs:
            for edge in region_edges(sketch, sub):
                if edge not in edge_subs:
                    edge_subs.append(edge)
        binder.Support = [(sketch, edge_subs)]
    else:
        binder.Support = sketch
    # Object-level recompute only: a whole-doc recompute here would
    # also recompute the panel's profile-less feature and log a
    # spurious "no profile" error (P1). The panel's normal sync
    # recomputes the document right after.
    try:
        binder.recompute()
    except Exception:
        pass
    return binder


def tool_interval(length, length2, type_, reversed_, midplane):
    """(lo, hi) of the extruded tool along the sketch normal.

    Pad convention: Length extends +normal, Length2 extends -normal;
    Reversed flips both; Midplane splits Length either side.
    """
    length = float(length)
    length2 = float(length2)
    if midplane and type_ in ("Length", "TwoLengths"):
        return (-length / 2.0, length / 2.0)
    if type_ == "TwoLengths":
        if reversed_:
            return (-length, length2)
        return (-length2, length)
    if reversed_:
        return (-length, 0.0)
    return (0.0, length)


def tool_shape_from_faces(faces, normal, length, length2=0.0,
                          type_="Length", reversed_=False, midplane=False):
    """The extruded tool solid for given faces + normal, or None.

    The extrusion core of ``tool_shape`` — the faces may come from a
    sketch profile (``profile_faces``) or from a picked solid face
    (F2: a face profile has no sketch, so its normal is the face
    normal). Used for the operation auto-detection (and for nothing
    else — the feature itself is the real solid).
    """
    if not faces:
        return None
    lo, hi = tool_interval(length, length2, type_, reversed_, midplane)
    if hi - lo <= 0.0:
        return None
    solids = []
    for face in faces:
        try:
            solid = face.extrude(normal * (hi - lo))
        except Exception:
            continue
        if abs(lo) > 1e-9:
            try:
                solid.translate(normal * lo)
            except Exception:
                pass
        solids.append(solid)
    if not solids:
        return None
    tool = solids[0]
    for extra in solids[1:]:
        try:
            tool = tool.fuse(extra)
        except Exception:
            pass
    return tool


def tool_shape(sketch, subs, length, length2=0.0, type_="Length",
               reversed_=False, midplane=False):
    """The extruded tool solid for the profile, or None.

    Built from the profile faces extruded along the sketch normal over
    ``tool_interval``.  Used for the operation auto-detection (and for
    nothing else — the feature itself is the real solid).
    """
    faces = profile_faces(sketch, subs)
    if not faces:
        return None
    try:
        normal = sketch.Placement.Rotation.multVec(App.Vector(0, 0, 1))
    except Exception:
        normal = App.Vector(0, 0, 1)
    return tool_shape_from_faces(faces, normal, length, length2, type_,
                                 reversed_, midplane)


def _base_shape(body, feature):
    """The Body's existing solid EXCLUDING the feature being edited.

    The feature under edit is itself the Body Tip on the create path,
    so comparing the tool against the Tip would compare it against
    its own solid (a fresh Pad always "intersects" itself).  The
    correct base is the feature's BaseFeature — the solid before this
    feature.

    Piece 8 fix: the old code used the Tip whenever the feature was
    NOT the Tip.  On the edit path the feature is mid-chain (the Tip
    is a later feature), so the Tip already contains this feature's
    own effect — a Pocket's tool then intersects the Tip by zero and
    the removed-volume check reads 0, disabling OK.  The BaseFeature
    is the solid before the feature on both paths, so it is used
    whenever the feature has one; the Tip is used only when there is
    no feature yet (feature is None).  Returns None when there is no
    prior solid.
    """
    try:
        tip = body.Tip
    except Exception:
        return None
    base = None
    if feature is not None:
        try:
            base = feature.BaseFeature
        except Exception:
            base = None
    else:
        base = tip
    if base is None:
        return None
    try:
        shape = base.Shape
    except Exception:
        return None
    if shape is None or shape.isNull():
        return None
    return shape


def detect_operation(body, sketch, subs, length, length2=0.0,
                     type_="Length", reversed_=False, midplane=False,
                     feature=None):
    """Auto-detected operation (recording §4 C-4, three-way — QA SF-2):
    "NewBody" when the new volume touches nothing, "Join" when it
    touches the Body's existing solid without overlapping (zero-volume
    contact: a shared face, edge or vertex — the common case is a boss
    extruded from a sketch on an existing face), "Cut" when it
    volumetrically intersects.  Returns "NewBody" when there is no
    solid yet, when the tool cannot be built, or when the extent type
    has no bounded tool (UpToLast and friends).

    ``feature`` is the feature being edited (its own solid is excluded
    from the intersection test — see _base_shape); pass None only when
    no feature exists yet, in which case the Tip is used as-is.
    """
    if type_ not in ("Length", "TwoLengths"):
        # Unbounded extent (UpToLast and friends): no tool to test, so
        # no auto-Cut; the operation is New Body / Join by the override.
        return "NewBody"
    tool = tool_shape(sketch, subs, length, length2, type_,
                      reversed_, midplane)
    if tool is None:
        return "NewBody"
    return _detect_from_tool(body, tool, feature)


def detect_operation_faces(body, faces, normal, length, length2=0.0,
                           type_="Length", reversed_=False, midplane=False,
                           feature=None):
    """Auto-detected operation for a solid-face profile (F2): the same
    three-way rule as ``detect_operation``, with the tool extruded
    from the picked face along its normal instead of from a sketch
    profile. Returns "NewBody" when there is no solid yet, when the
    tool cannot be built, or when the extent type has no bounded tool.
    """
    if type_ not in ("Length", "TwoLengths"):
        return "NewBody"
    tool = tool_shape_from_faces(faces, normal, length, length2, type_,
                                 reversed_, midplane)
    if tool is None:
        return "NewBody"
    return _detect_from_tool(body, tool, feature)


def _detect_from_tool(body, tool, feature):
    """Three-way rule (recording §4 C-4, QA SF-2) for an already-built
    tool solid: "NewBody" when it touches nothing, "Join" when it
    touches the Body's existing solid without overlapping, "Cut" when
    it volumetrically intersects.  Shared by the extrude and revolve
    detectors so the rule cannot drift between panels."""
    base_shape = _base_shape(body, feature)
    if base_shape is None:
        return "NewBody"
    # Distance first: it is the only test that separates "touching"
    # from "disjoint".  OCC's common() returns an EMPTY compound for
    # both a face/edge contact and for disjoint solids, so the common
    # alone cannot tell Join from New Body (measured Dec 5).
    try:
        dist = tool.distToShape(base_shape)[0]
    except Exception:
        dist = None
    if dist is not None and dist > 1e-6:
        return "NewBody"
    try:
        common = tool.common(base_shape)
        if common is None or common.isNull():
            return "NewBody"
        if common.Volume > 1e-6:
            return "Cut"
        # Zero-volume common at zero distance: face/edge/vertex
        # contact — Join, not New Body.
        return "Join"
    except Exception:
        return "NewBody"


def pocket_params_for_interval(lo, hi):
    """Pocket (Type, Length, Length2, Reversed, Midplane) whose cut
    volume is exactly the tool interval [lo, hi] along the sketch
    normal.  Pocket cuts -normal by default (Dec 5 finding), so the
    mapping mirrors the Pad tool interval (see tool_interval)."""
    lo = float(lo)
    hi = float(hi)
    if lo < 0.0 and hi > 0.0 and abs(lo + hi) < 1e-9:
        return ("Length", hi - lo, 0.0, False, True)
    if lo == 0.0:
        return ("Length", hi, 0.0, True, False)
    if hi == 0.0:
        return ("Length", -lo, 0.0, False, False)
    return ("TwoLengths", -lo, hi, False, False)


# F4 (D6): the stock two-sided extent with different lengths cannot
# be built on this version — the feature comes out invalid — so the
# guided panels never write "TwoLengths" to a feature: the option is
# disabled-with-reason and the commit path refuses it loudly instead.
# The underlying repair is C-SH1. Defined at module level (outside
# the Gui-only block below) so the SH-5 corpus case can assert the
# refusal headlessly.
TWO_DIMENSIONS_UNAVAILABLE = (
    "“Two dimensions” is unavailable: two-sided with different "
    "lengths cannot be built in this version — the feature comes "
    "out invalid. Use two one-sided features instead.")


def two_lengths_refusal(type_):
    """The F4 (D6) refusal for a two-sided extent with different
    lengths: the user-facing reason, or None when the type is
    buildable. Shared by the panels' validation and commit paths so
    the reason cannot drift — and by the SH-5 corpus case, which
    asserts the refusal headlessly."""
    if type_ == "TwoLengths":
        return TWO_DIMENSIONS_UNAVAILABLE
    return None


# ---------------------------------------------------------------------------
# Piece 6a core: guided Pocket — cut interval / removed volume (GUI-optional)
# ---------------------------------------------------------------------------

def pocket_cut_interval(length, length2, type_, reversed_, midplane):
    """(lo, hi) along the sketch normal that a Pocket with these
    params actually removes, or None for an unbounded / unbuildable
    type.

    Pocket cuts -normal by default (Dec 5 finding — the trap this
    piece surfaces): Length extends -normal, Reversed flips it to
    +normal; Midplane splits Length either side.  This is the inverse
    of ``pocket_params_for_interval`` (which maps a Pad interval to
    Pocket params); the two agree on every case the panel offers.
    "ThroughAll" is unbounded, so it returns None — use
    ``pocket_tool_shape`` with a base shape for that case.
    "?TwoLengths" returns None too: stock 26.3 cannot build such a
    Pocket at all ("Resulting fused extrusion is null", measured
    Dec 5 in every SideType combination), so there is no interval a
    panel could honestly show for it.
    """
    length = float(length)
    if type_ == "ThroughAll":
        return None
    if type_ != "Length":
        return None
    if midplane:
        return (-length / 2.0, length / 2.0)
    if reversed_:
        return (0.0, length)
    return (-length, 0.0)


def pocket_tool_shape_faces(faces, normal, origin, length, length2=0.0,
                            type_="Length", reversed_=False, midplane=False,
                            base_shape=None):
    """The tool solid a Pocket with these params would remove, for
    given faces + normal + origin (F2: a solid-face profile has no
    sketch placement to take the normal and origin from — the face
    supplies both). "ThroughAll" extrudes the profile through the
    base solid's whole extent along the normal in the cut direction.
    Returns None when there is no tool (no profile faces, no base
    for ThroughAll, empty interval).
    """
    if type_ == "ThroughAll":
        if not faces or base_shape is None:
            return None
        try:
            bbox = base_shape.BoundBox
            corners = [
                App.Vector(x, y, z)
                for x in (bbox.XMin, bbox.XMax)
                for y in (bbox.YMin, bbox.YMax)
                for z in (bbox.ZMin, bbox.ZMax)
            ]
            dots = [(c - origin).dot(normal) for c in corners]
            lo = min(dots) - 1.0
            hi = max(dots) + 1.0
        except Exception:
            return None
        if reversed_:
            span_lo, span_hi = 0.0, hi
        else:
            span_lo, span_hi = lo, 0.0
        if span_hi - span_lo <= 0.0:
            return None
        solids = []
        for face in faces:
            try:
                solid = face.extrude(normal * (span_hi - span_lo))
            except Exception:
                continue
            if abs(span_lo) > 1e-9:
                try:
                    solid.translate(normal * span_lo)
                except Exception:
                    pass
            solids.append(solid)
        if not solids:
            return None
        tool = solids[0]
        for extra in solids[1:]:
            try:
                tool = tool.fuse(extra)
            except Exception:
                pass
        return tool
    interval = pocket_cut_interval(length, length2, type_, reversed_,
                                   midplane)
    if interval is None:
        return None
    lo, hi = interval
    if hi - lo <= 0.0:
        return None
    tool = tool_shape_from_faces(faces, normal, hi - lo, 0.0, "Length",
                                 False, False)
    if tool is None:
        return None
    if abs(lo) > 1e-9:
        try:
            tool.translate(normal * lo)
        except Exception:
            pass
    return tool


def pocket_tool_shape(sketch, subs, length, length2=0.0, type_="Length",
                      reversed_=False, midplane=False, base_shape=None):
    """The tool solid a Pocket with these params would remove.

    Bounded types use the cut interval (see pocket_cut_interval)
    via the shared ``tool_shape`` builder, translated to the
    interval.  "ThroughAll" extrudes the profile through the base
    solid's whole extent along the sketch normal in the cut
    direction (Reversed False cuts -normal, True +normal — measured
    Dec 5), so the removed volume is computable even though the
    extent is unbounded.  Returns None when there is no tool (no
    profile faces, no base for ThroughAll, empty interval).
    """
    faces = profile_faces(sketch, subs)
    if not faces:
        return None
    try:
        normal = sketch.Placement.Rotation.multVec(App.Vector(0, 0, 1))
    except Exception:
        normal = App.Vector(0, 0, 1)
    try:
        origin = sketch.Placement.Base
    except Exception:
        origin = App.Vector(0, 0, 0)
    return pocket_tool_shape_faces(faces, normal, origin, length,
                                   length2, type_, reversed_, midplane,
                                   base_shape)


def pocket_removed_volume(body, sketch, subs, length, length2=0.0,
                          type_="Length", reversed_=False, midplane=False,
                          feature=None):
    """Volume in mm^3 the Pocket params would remove from the Body's
    existing solid, 0.0 when the tool misses it entirely, None when
    there is no solid to cut or no tool to cut with.

    This is the panel's headline check (Piece 6a): a Pocket whose
    tool misses the solid removes NOTHING yet stays valid in stock
    PartDesign (measured Dec 5: Length 5, Reversed False on the
    corpus solid leaves 1000 mm^3, feature valid) — the panel must
    say so instead of silently succeeding.  Computed geometrically
    (tool ∩ base), so it does not depend on the feature's recompute
    state or the live-preview flag.
    """
    base_shape = _base_shape(body, feature)
    if base_shape is None:
        return None
    tool = pocket_tool_shape(sketch, subs, length, length2, type_,
                             reversed_, midplane, base_shape)
    if tool is None:
        return None
    try:
        common = tool.common(base_shape)
        if common is None or common.isNull():
            return 0.0
        return float(common.Volume)
    except Exception:
        return None


def pocket_removed_volume_faces(body, faces, normal, origin, length,
                                length2=0.0, type_="Length",
                                reversed_=False, midplane=False,
                                feature=None):
    """Volume in mm^3 the Pocket params would remove, for a solid-face
    profile (F2): the same geometric (tool ∩ base) rule as
    ``pocket_removed_volume``, with the tool built from the picked
    face along its normal. ``origin`` is the face's centre of mass
    (the ThroughAll extent reference).
    """
    base_shape = _base_shape(body, feature)
    if base_shape is None:
        return None
    tool = pocket_tool_shape_faces(faces, normal, origin, length,
                                   length2, type_, reversed_, midplane,
                                   base_shape)
    if tool is None:
        return None
    try:
        common = tool.common(base_shape)
        if common is None or common.isNull():
            return 0.0
        return float(common.Volume)
    except Exception:
        return None


def create_guided_pocket(doc, body, sketch, depth=5.0, reversed_=True):
    """Create a Pocket on ``sketch`` in ``body`` and recompute.

    The headless mirror of what the guided Pocket panel commits:
    stock ``PartDesign::Pocket``, ``Profile = sketch``, Type Length,
    Length ``depth``, Reversed ``reversed_`` (default True — the
    panel default, cutting +normal into the corpus solid; stock
    Reversed False cuts -normal, away from it).  No transaction is
    opened here — the GUI panel owns the transaction; the headless
    corpus calls this directly.
    """
    pocket = doc.addObject("PartDesign::Pocket", "Pocket")
    body.addObject(pocket)
    if sketch is not None:
        pocket.Profile = sketch
    pocket.Type = "Length"
    pocket.Length = float(depth)
    pocket.Reversed = bool(reversed_)
    doc.recompute()
    return pocket


# ---------------------------------------------------------------------------
# Piece 6b core: guided Hole — centres / tool shape / removed volume
# (GUI-optional)
# ---------------------------------------------------------------------------

def hole_points(sketch):
    """[(x, y)] sketch-plane coords of the sketch's hole centres.

    Only regular (non-construction) ``Part.Point`` geometry counts:
    stock Hole drills exactly those — construction points are
    ignored (probe2 H9: regular + construction -> only the regular
    one drilled; H12: construction-only -> invalid), and lines or
    other geometry in the same sketch are ignored too (H10).  An
    empty list means the sketch has no hole centres at all.
    """
    points = []
    if sketch is None:
        return points
    try:
        geometries = sketch.Geometry
    except Exception:
        return points
    for i, geo in enumerate(geometries):
        try:
            if not isinstance(geo, Part.Point):
                continue
        except Exception:
            continue
        try:
            if sketch.getConstruction(i):
                continue
        except Exception:
            pass
        try:
            points.append((float(geo.X), float(geo.Y)))
        except Exception:
            continue
    return points


def _hole_span(sketch, depth, type_, reversed_, base_shape):
    """(length, cut-vector, normal) for a Hole's tool, or None when
    the params describe no tool (unknown type, non-positive depth).

    A Hole cuts -normal from the sketch plane by default (Reversed
    False — probe H1/H8: a top-face sketch cuts down into the
    solid, a bottom-face sketch cuts into air; Reversed flips it
    to +normal).  "ThroughAll" spans from the sketch plane through
    the base solid's whole extent in the cut direction (the Pocket
    ThroughAll pattern, pocket_tool_shape), with a 1 mm floor so a
    base that does not extend in the cut direction still yields a
    tool — one that misses, so the removed volume reads 0.0 instead
    of None.
    """
    try:
        normal = sketch.Placement.Rotation.multVec(App.Vector(0, 0, 1))
        origin = sketch.Placement.Base
    except Exception:
        normal = App.Vector(0, 0, 1)
        origin = App.Vector(0, 0, 0)
    cut = normal if reversed_ else normal * -1.0
    if type_ == "ThroughAll":
        if base_shape is None:
            return None
        try:
            bbox = base_shape.BoundBox
            corners = [
                App.Vector(x, y, z)
                for x in (bbox.XMin, bbox.XMax)
                for y in (bbox.YMin, bbox.YMax)
                for z in (bbox.ZMin, bbox.ZMax)
            ]
            dots = [(c - origin).dot(normal) for c in corners]
            lo = min(dots) - 1.0
            hi = max(dots) + 1.0
        except Exception:
            return None
        length = hi if reversed_ else -lo
        if length <= 0.0:
            length = 1.0
        return (length, cut, normal)
    if type_ != "Dimension":
        return None
    if float(depth) <= 0.0:
        return None
    return (float(depth), cut, normal)


def _hole_cylinder(sketch, x, y, diameter, length, cut, normal):
    """One hole's cylinder: the circle at sketch-plane (x, y),
    extruded ``length`` along ``cut`` (which starts at the sketch
    plane, so a Dimension hole spans exactly the depth in the cut
    direction)."""
    radius = float(diameter) / 2.0
    centre = sketch.Placement.multVec(App.Vector(x, y, 0))
    circle = Part.makeCircle(radius, centre, normal)
    face = Part.Face(Part.Wire(circle))
    return face.extrude(cut * length)


def hole_tool_shape(sketch, diameter, depth, type_="Dimension",
                    reversed_=False, base_shape=None):
    """The fused tool solid a Hole with these params would remove.

    One cylinder per centre (see _hole_cylinder), fused — so the
    tool is exact when holes overlap or break out of the solid.
    Returns None when there are no centres, the diameter is not
    positive, or the params describe no tool (see _hole_span).
    """
    points = hole_points(sketch)
    if not points or float(diameter) <= 0.0:
        return None
    span = _hole_span(sketch, depth, type_, reversed_, base_shape)
    if span is None:
        return None
    length, cut, normal = span
    solids = []
    for (x, y) in points:
        try:
            solids.append(_hole_cylinder(sketch, x, y, diameter,
                                         length, cut, normal))
        except Exception:
            continue
    if not solids:
        return None
    tool = solids[0]
    for extra in solids[1:]:
        try:
            tool = tool.fuse(extra)
        except Exception:
            pass
    return tool


def hole_centre_volumes(body, sketch, diameter, depth, type_="Dimension",
                        reversed_=False, feature=None):
    """[(x, y, removed)] per centre: the volume that centre's hole
    would remove from the Body's existing solid, 0.0 when that
    centre misses the solid entirely (off the solid, or the cut
    direction points away from it).  None when there is no solid
    to cut or no tool at all.  This is the panel's per-centre
    warning list — stock Hole silently ignores an off-solid centre
    (probe H5: two centres, one off-solid, valid at the one-hole
    volume), so the panel must name it instead.
    """
    base_shape = _base_shape(body, feature)
    if base_shape is None:
        return None
    points = hole_points(sketch)
    if not points or float(diameter) <= 0.0:
        return None
    span = _hole_span(sketch, depth, type_, reversed_, base_shape)
    if span is None:
        return None
    length, cut, normal = span
    out = []
    for (x, y) in points:
        try:
            cyl = _hole_cylinder(sketch, x, y, diameter, length,
                                 cut, normal)
            common = cyl.common(base_shape)
            if common is None or common.isNull():
                vol = 0.0
            else:
                vol = float(common.Volume)
        except Exception:
            vol = 0.0
        out.append((x, y, vol))
    return out


def hole_removed_volume(body, sketch, diameter, depth, type_="Dimension",
                        reversed_=False, feature=None):
    """Total volume in mm^3 the Hole params would remove from the
    Body's existing solid, 0.0 when the tool misses it entirely,
    None when there is no solid to cut or no tool to cut with.

    The panel's headline check (Piece 6b, same rule as the P6a
    Pocket): a Hole whose tool misses the solid removes NOTHING
    yet stays valid in stock PartDesign (probe H8: a bottom-face
    sketch cuts into air, valid at 1000 mm^3) — the panel must say
    so instead of silently succeeding.  Computed geometrically
    (fused tool ∩ base), so it does not depend on the feature's
    recompute state or the live-preview flag, and it stays exact
    when holes overlap or break out (a per-centre sum would
    double-count both).
    """
    base_shape = _base_shape(body, feature)
    if base_shape is None:
        return None
    tool = hole_tool_shape(sketch, diameter, depth, type_, reversed_,
                           base_shape)
    if tool is None:
        return None
    try:
        common = tool.common(base_shape)
        if common is None or common.isNull():
            return 0.0
        return float(common.Volume)
    except Exception:
        return None


def create_guided_hole(doc, body, sketch, diameter=5.0, depth=5.0,
                       reversed_=False):
    """Create a Hole on ``sketch`` in ``body`` and recompute.

    The headless mirror of what the guided Hole panel commits:
    stock ``PartDesign::Hole``, ``Profile = sketch``, DepthType
    Dimension, Diameter ``diameter``, Depth ``depth``, Reversed
    ``reversed_`` (default False — the stock default, which cuts
    -normal into the solid on the canonical top-face geometry).
    DrillPoint is set Flat (the stock default is Angled, which
    adds a 118-degree cone past the depth — probe H1/H7: D5 d5
    removes 108.0 mm^3 Angled vs exactly 98.2 mm^3 Flat — so Flat
    is what makes the panel's geometric removed volume exact; the
    Angled drill point is a later refinement, not a silent
    default).  No transaction is opened here — the GUI panel owns
    the transaction; the headless corpus calls this directly.
    """
    hole = doc.addObject("PartDesign::Hole", "Hole")
    body.addObject(hole)
    if sketch is not None:
        hole.Profile = sketch
    hole.DepthType = "Dimension"
    hole.Diameter = float(diameter)
    hole.Depth = float(depth)
    hole.DrillPoint = "Flat"
    hole.Reversed = bool(reversed_)
    doc.recompute()
    return hole


# ---------------------------------------------------------------------------
# Piece 6c core: guided Fillet — face edges / Tip-pick mapping /
# removed volume (GUI-optional)
# ---------------------------------------------------------------------------

def face_edges(base_shape, face_sub):
    """Edge subnames ("EdgeN") of one face of ``base_shape``.

    The face-based fillet mechanism (recording Fillet #2): picking
    a whole face means "fillet all edges of this face".  Stock
    PartDesign::Fillet accepts the face sub directly in Base
    (probe p6c_probe, Dec 5: Base=(tip, ["Face6"]) removes exactly
    what the expanded edge list removes, 18.5825 mm^3 on the corpus
    solid), so the panel stores the face sub — but the edge list is
    still needed for the panel readout ("Face6 — 4 edges"), for
    dropping individually picked edges when their face is picked,
    and for the core gate's cross-check.  Matching is by OCC
    identity (``isSame``), not by index arithmetic.
    """
    if base_shape is None or not isinstance(face_sub, str):
        return []
    if not face_sub.startswith("Face"):
        return []
    try:
        face = base_shape.getElement(face_sub)
    except Exception:
        return []
    if face is None:
        return []
    try:
        face_edge_list = face.Edges
    except Exception:
        return []
    names = []
    for i, edge in enumerate(base_shape.Edges):
        for fe in face_edge_list:
            try:
                if edge.isSame(fe):
                    names.append("Edge%d" % (i + 1))
                    break
            except Exception:
                continue
    return names


def fillet_edge_to_base(picked_edge, base_shape, tol=1e-4):
    """Base edge subnames a picked edge of the FILLETED shape maps to.

    After the first pick the Fillet is valid, so its Tip (the
    rounded solid) is what the canvas shows, and later edge clicks
    land on the Tip, not on the base solid (measured in P6b bug 10:
    once a feature is valid its own solid covers the pick point).
    The panel must therefore map a Tip edge back to the base edge
    it came from.  A base edge matches when the picked edge lies ON
    it: the picked edge's start, middle and end points are all
    within ``tol`` of the base edge.  A trimmed neighbour of a
    filleted edge is a sub-segment of its base edge, so endpoint
    equality would miss it; distance-to-segment does not.  (A plain
    edge-to-edge distance would false-match any two edges sharing
    a vertex, so the per-point test is load-bearing.)  A
    fillet-generated edge (a tangent boundary of the round) lies
    ~0.29*r off the base edges, so it matches nothing at this
    tolerance and the panel refuses it inline instead of guessing.
    Matches are sorted by length closeness, so a collinear split
    (two base edges on one line) resolves to the nearer-length one
    first.
    """
    if picked_edge is None or base_shape is None:
        return []
    try:
        first = picked_edge.FirstParameter
        last = picked_edge.LastParameter
        pts = [picked_edge.valueAt(first),
               picked_edge.valueAt((first + last) / 2.0),
               picked_edge.valueAt(last)]
    except Exception:
        return []
    try:
        picked_len = float(picked_edge.Length)
    except Exception:
        picked_len = 0.0
    matches = []
    for i, bedge in enumerate(base_shape.Edges):
        try:
            ok = True
            for p in pts:
                d = Part.Vertex(p).distToShape(bedge)[0]
                if d is None or d > tol:
                    ok = False
                    break
            if not ok:
                continue
            try:
                base_len = float(bedge.Length)
            except Exception:
                base_len = 0.0
            matches.append((abs(base_len - picked_len),
                            "Edge%d" % (i + 1)))
        except Exception:
            continue
    matches.sort()
    return [name for _d, name in matches]


def fillet_face_to_base(picked_face, base_shape, tol=1e-4):
    """Base face subname a picked face of the FILLETED shape maps to,
    or None.

    The face half of the Tip-pick mapping (see
    ``fillet_edge_to_base``): a trimmed original face maps back to
    its base face, a fillet (round) face maps to nothing.  The probe
    point is a point ON the picked face (its parameter centre —
    CenterOfMass is off-surface for curved faces), which must lie
    on the base face patch (distance ~0) and inside its bounds
    (``isInside``).  A fillet face's centre sits ~0.29*r off the
    adjacent base face planes, so it fails the distance test at
    this tolerance.
    """
    if picked_face is None or base_shape is None:
        return None
    try:
        u0, u1, v0, v1 = picked_face.ParameterRange
        probe = picked_face.valueAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
    except Exception:
        try:
            probe = picked_face.CenterOfMass
        except Exception:
            return None
    for i, bface in enumerate(base_shape.Faces):
        try:
            d = Part.Vertex(probe).distToShape(bface)[0]
        except Exception:
            continue
        if d is None or d > tol:
            continue
        try:
            if not bface.isInside(probe, tol, True):
                continue
        except Exception:
            pass
        return "Face%d" % (i + 1)
    return None


def fillet_removed_volume(body, base, subs, radius, feature=None):
    """Signed volume change (base - filleted) in mm^3 for a Fillet
    with ``subs`` (edge and/or face subnames) at ``radius`` on
    ``base`` (the feature whose edges/faces the subs name), or None
    when there is no base solid, no subs, or the fillet does not
    build.

    Positive = material removed (convex edge — the usual case);
    negative = material added (concave edge).  When ``feature`` is
    given it is the live Fillet (already synced by the panel) and
    its validity is read, never its stale shape: a too-large radius
    leaves the feature Invalid with the LAST GOOD shape still
    attached (probe p6c_probe: r=10 on the corpus solid keeps the
    r=1 volume 2376.8157), so a delta read off the stale shape
    would lie.  Without a feature a scratch Fillet is built,
    measured, and removed again (the Tip is restored by the
    recompute after removal).
    """
    if base is None or not subs:
        return None
    try:
        base_shape = base.Shape
        if base_shape is None or base_shape.isNull():
            return None
        base_vol = float(base_shape.Volume)
    except Exception:
        return None
    fil = feature
    scratch = False
    if fil is None:
        try:
            doc = base.Document
            fil = doc.addObject("PartDesign::Fillet", "FilletScratch")
            body.addObject(fil)
            scratch = True
        except Exception:
            return None
    try:
        if scratch:
            fil.Base = (base, list(subs))
            fil.Radius = float(radius)
            base.Document.recompute()
        if not fil.isValid():
            return None
        try:
            if fil.Shape is None or fil.Shape.isNull():
                return None
            return base_vol - float(fil.Shape.Volume)
        except Exception:
            return None
    finally:
        if scratch:
            try:
                doc = base.Document
                doc.removeObject(fil.Name)
                doc.recompute()
            except Exception:
                pass


def create_guided_fillet(doc, body, base, subs, radius=1.0):
    """Create a Fillet on ``base`` with ``subs`` (edge and/or face
    subnames) at ``radius`` and recompute.

    The headless mirror of what the guided Fillet panel commits:
    stock ``PartDesign::Fillet``, ``Base = (base, subs)``, ``Radius
    = radius``.  ``body.addObject`` sets the Fillet's BaseFeature
    to the Body's current Tip (verified in the core gate: it is
    ``base`` when ``base`` is the Tip).  No transaction is opened
    here — the GUI panel owns the transaction; the headless corpus
    calls this directly.  A face sub in ``subs`` fillets all its
    edges (probe p6c_probe: identical volume to the expanded edge
    list); an empty ``subs`` leaves Base unset and the Fillet
    uncomputed (no spurious error — a no-Base Fillet is "valid"
    with a null shape, so the panel never recomputes one).
    """
    fil = doc.addObject("PartDesign::Fillet", "Fillet")
    body.addObject(fil)
    if base is not None and subs:
        fil.Base = (base, list(subs))
    fil.Radius = float(radius)
    doc.recompute()
    return fil


def chamfer_removed_volume(body, base, subs, size, feature=None):
    """Signed volume change (base - chamfered) in mm^3 for a Chamfer
    with ``subs`` (edge and/or face subnames) at ``size`` on
    ``base`` (the feature whose edges/faces the subs name), or None
    when there is no base solid, no subs, or the chamfer does not
    build.

    Positive = material removed (convex edge — the usual case);
    negative = material added (concave edge).  When ``feature`` is
    given it is the live Chamfer (already synced by the panel) and
    its validity is read, never its stale shape: a too-large size
    leaves the feature Invalid with the LAST GOOD shape still
    attached (probe p6d_probe: s=10 on the block keeps the s=6 volume
    820.0), so a delta read off the stale shape
    would lie.  Without a feature a scratch Chamfer is built,
    measured, and removed again (the Tip is restored by the
    recompute after removal).
    """
    if base is None or not subs:
        return None
    try:
        base_shape = base.Shape
        if base_shape is None or base_shape.isNull():
            return None
        base_vol = float(base_shape.Volume)
    except Exception:
        return None
    cham = feature
    scratch = False
    if cham is None:
        try:
            doc = base.Document
            cham = doc.addObject("PartDesign::Chamfer", "ChamferScratch")
            body.addObject(cham)
            scratch = True
        except Exception:
            return None
    try:
        if scratch:
            cham.Base = (base, list(subs))
            cham.Size = float(size)
            base.Document.recompute()
        if not cham.isValid():
            return None
        try:
            if cham.Shape is None or cham.Shape.isNull():
                return None
            return base_vol - float(cham.Shape.Volume)
        except Exception:
            return None
    finally:
        if scratch:
            try:
                doc = base.Document
                doc.removeObject(cham.Name)
                doc.recompute()
            except Exception:
                pass



def create_guided_chamfer(doc, body, base, subs, size=1.0):
    """Create a Chamfer on ``base`` with ``subs`` (edge and/or face
    subnames) at ``size`` and recompute.

    The headless mirror of what the guided Chamfer panel commits:
    stock ``PartDesign::Chamfer``, ``Base = (base, subs)``, ``Size
    = size``.  ``body.addObject`` sets the Chamfer's BaseFeature
    to the Body's current Tip (verified in the core gate: it is
    ``base`` when ``base`` is the Tip).  No transaction is opened
    here — the GUI panel owns the transaction; the headless corpus
    calls this directly.  A face sub in ``subs`` chamfers all its
    edges (probe p6d_probe: identical volume to the expanded edge
    list, 18.6667 mm^3 on the block); an empty ``subs`` leaves Base unset and the Chamfer
    uncomputed (no spurious error — a no-Base Chamfer is INVALID with a null shape (probe
    p6d_probe — unlike a Fillet, which is "valid" with a null
    shape), so the panel never recomputes one).
    """
    cham = doc.addObject("PartDesign::Chamfer", "Chamfer")
    body.addObject(cham)
    if base is not None and subs:
        cham.Base = (base, list(subs))
    cham.Size = float(size)
    doc.recompute()
    return cham



def chamfer_edge_to_base(picked_edge, base_shape, tol=1e-4):
    """Alias of ``fillet_edge_to_base`` for the Chamfer panel.

    The mapping is geometry-generic (a picked edge maps to the base
    edge it lies on; a chamfer-generated edge lies ~size off the base
    edges and maps to nothing) — it is not fillet-specific, so the
    Chamfer panel calls it by its own name.
    """
    return fillet_edge_to_base(picked_edge, base_shape, tol)


def chamfer_face_to_base(picked_face, base_shape, tol=1e-4):
    """Alias of ``fillet_face_to_base`` for the Chamfer panel.

    The mapping is geometry-generic (a trimmed original face maps
    back to its base face; a chamfer face's centre sits ~0.7*size off
    the adjacent base face planes and maps to nothing).
    """
    return fillet_face_to_base(picked_face, base_shape)



def shell_face_to_base(picked_face, base_shape, tol=1e-4):
    """Alias of ``fillet_face_to_base`` for the Shell panel.

    The mapping is geometry-generic (a picked face maps back to the
    base face its parameter centre lies on; a shell-generated face
    — an inner cavity face, offset ``thickness`` inward — lies off
    every base face plane and maps to nothing) — it is not
    fillet-specific, so the Shell panel calls it by its own name.
    """
    return fillet_face_to_base(picked_face, base_shape, tol)


def shell_removed_volume(body, base, subs, thickness, feature=None):
    """Cavity volume (base - shelled) in mm^3 for a Shell with
    ``subs`` (face subnames to remove) at ``thickness`` on ``base``
    (the feature whose faces the subs name), or None when there is
    no base solid, no subs, or the shell does not build.

    THE BUILD TEST IS GEOMETRIC, not ``isValid()``: stock
    ``PartDesign::Thickness`` reports valid=True with the BASE
    solid still attached when the thickness is too large (probes
    p10a_probe / p10a_probe4, Dec 6: t=6 on the 10 mm block stays
    valid, State Up-to-date, vol 1000, 6 faces), so validity alone
    would let a failed shell pass as built. A shell that builds
    removes the cavity, so its volume is strictly below the base
    volume; a failed shell keeps the base volume exactly (the shape
    is the base solid). ``isValid()`` is still read first — an
    invalid feature with a stale good shape would lie the other
    way. When ``feature`` is given it is the live Thickness
    (already synced by the panel). Without a feature a scratch
    Thickness is built, measured, and removed again (the Tip is
    restored by the recompute after removal).
    """
    if base is None or not subs:
        return None
    try:
        base_shape = base.Shape
        if base_shape is None or base_shape.isNull():
            return None
        base_vol = float(base_shape.Volume)
    except Exception:
        return None
    th = feature
    scratch = False
    if th is None:
        try:
            doc = base.Document
            th = doc.addObject("PartDesign::Thickness", "ThicknessScratch")
            body.addObject(th)
            scratch = True
        except Exception:
            return None
    try:
        if scratch:
            th.Base = (base, list(subs))
            th.Value = float(thickness)
            th.Mode = "Skin"
            th.Join = "Arc"
            th.Reversed = True
            base.Document.recompute()
        if not th.isValid():
            return None
        try:
            if th.Shape is None or th.Shape.isNull():
                return None
            vol = float(th.Shape.Volume)
        except Exception:
            return None
        if vol >= base_vol - 1e-9 * max(1.0, base_vol):
            return None
        return base_vol - vol
    finally:
        if scratch:
            try:
                doc = base.Document
                doc.removeObject(th.Name)
                doc.recompute()
            except Exception:
                pass


def create_guided_shell(doc, body, base, subs, thickness=1.0):
    """Create a Thickness on ``base`` with ``subs`` (face subnames
    to remove) at ``thickness`` and recompute.

    The headless mirror of what the guided Shell panel commits:
    stock ``PartDesign::Thickness``, ``Base = (base, subs)``,
    ``Value = thickness``. ``body.addObject`` sets the Thickness's
    BaseFeature to the Body's current Tip (verified in the core
    gate: it is ``base`` when ``base`` is the Tip). ``Mode``,
    ``Join`` and ``Reversed`` are pinned to the stock defaults
    ('Skin' / 'Arc' / True — probes p10a_probe3/4: Reversed=False
    flips to a different 23-face geometry, so the panel never
    leaves them to chance). No transaction is opened here — the GUI
    panel owns the transaction; the headless corpus calls this
    directly. An empty ``subs`` leaves Base unset and the
    Thickness uncomputed (no spurious error — a no-Base Thickness
    is "valid" with the base shape (probe p10a_probe — the Fillet
    pattern), so the panel never recomputes one).
    """
    th = doc.addObject("PartDesign::Thickness", "Thickness")
    body.addObject(th)
    if base is not None and subs:
        th.Base = (base, list(subs))
    th.Value = float(thickness)
    th.Mode = "Skin"
    th.Join = "Arc"
    th.Reversed = True
    doc.recompute()
    return th


def pattern_delta_volume(feature, base):
    """Signed volume change (pattern - base) in mm^3 for a
    LinearPattern / PolarPattern ``feature`` against ``base`` (the
    feature whose solid it patterns — normally the pattern's
    BaseFeature), or None when either shape is missing/invalid.

    The panel's headline geometric check: a pattern whose copies
    all miss the solid (or coincide with the original) leaves the
    volume exactly at the base volume, while the feature itself
    stays valid — so the panel reads the delta, never validity
    alone. (Probes p10b_probe2/7: Direction None is valid with
    the base shape; Originals [] is valid with a null shape when
    never set, or the stale last-computed shape when emptied
    after a compute — the panel never reads a delta without an
    original.) A pattern that builds has a non-zero delta (copies
    add or remove volume); copies UNION, they do not sum (probe10).
    """
    if feature is None or base is None:
        return None
    try:
        if not feature.isValid():
            return None
    except Exception:
        return None
    try:
        fshape = feature.Shape
        bshape = base.Shape
        if fshape is None or fshape.isNull():
            return None
        if bshape is None or bshape.isNull():
            return None
        return float(fshape.Volume) - float(bshape.Volume)
    except Exception:
        return None


def create_guided_linear_pattern(doc, body, original, direction,
                                 mode="Spacing", size=10.0,
                                 occurrences=3, reversed_=False):
    """Create a LinearPattern on ``original`` along ``direction``
    (an (object, subname) ref — sketch axis, origin axis, model
    edge, or model face) and recompute.

    The headless mirror of what the guided Pattern panel commits
    in Rectangular mode: stock ``PartDesign::LinearPattern``,
    ``Originals = [original]``, ``Direction = direction``,
    ``Mode`` 'Spacing' (``Offset = size``) or 'Extent'
    (``Length = size``), ``Occurrences``, ``Reversed``.
    ``body.addObject`` does NOT advance the Tip for a Transformed
    feature (probe5), so the Tip is set explicitly here — the
    panel does the same in ``accept()`` — and the recompute after
    it keeps BaseFeature on the original (probe7). No transaction
    is opened here — the GUI panel owns the transaction.
    """
    lp = doc.addObject("PartDesign::LinearPattern", "LinearPattern")
    body.addObject(lp)
    if original is not None:
        lp.Originals = [original]
    if direction is not None:
        lp.Direction = (direction[0], [direction[1]])
    lp.Mode = mode
    if mode == "Spacing":
        lp.Offset = float(size)
    else:
        lp.Length = float(size)
    lp.Occurrences = int(occurrences)
    lp.Reversed = bool(reversed_)
    body.Tip = lp
    doc.recompute()
    return lp


def create_guided_polar_pattern(doc, body, original, axis,
                                mode="Extent", size=360.0,
                                occurrences=3, reversed_=False):
    """Create a PolarPattern on ``original`` about ``axis`` (an
    (object, subname) ref — sketch N_Axis / H_Axis / V_Axis, an
    origin axis, or a model edge; NOT a model face — stock goes
    Invalid on a face axis, probe5) and recompute.

    The headless mirror of what the guided Pattern panel commits
    in Circular mode: stock ``PartDesign::PolarPattern``,
    ``Originals = [original]``, ``Axis = axis``, ``Mode`` 'Extent'
    (``Angle = size``) or 'Spacing' (``Offset = size``),
    ``Occurrences``, ``Reversed``. Tip handling is the LinearPattern
    mirror (see ``create_guided_linear_pattern``).
    """
    pp = doc.addObject("PartDesign::PolarPattern", "PolarPattern")
    body.addObject(pp)
    if original is not None:
        pp.Originals = [original]
    if axis is not None:
        pp.Axis = (axis[0], [axis[1]])
    pp.Mode = mode
    if mode == "Spacing":
        pp.Offset = float(size)
    else:
        pp.Angle = float(size)
    pp.Occurrences = int(occurrences)
    pp.Reversed = bool(reversed_)
    body.Tip = pp
    doc.recompute()
    return pp


def mirror_delta_volume(feature, base):
    """Signed volume change (mirror - base) in mm^3 for a
    ``PartDesign::Mirrored`` ``feature`` against ``base`` (the
    feature whose solid it mirrors — normally the mirror's
    BaseFeature), or None when either shape is missing/invalid.

    The panel's headline geometric check: a mirror whose copy
    falls outside the solid (or coincides with the original)
    leaves the volume exactly at the base volume, while the
    feature itself stays valid — so the panel reads the delta,
    never validity alone (probes p10c_probe §3/§8: XY-plane and
    top-face mirrors are valid at exactly the base volume).
    Mirrored-specific traps (probes p10c_probe §5): no plane +
    Originals is INVALID with a null shape (unlike a Pattern,
    which stays valid) — ``isValid()`` False reads as None here;
    Originals emptied after a compute is valid with the STALE
    shape — the panel never reads a delta without an original, so
    the stale read cannot happen there. A mirror that builds has
    a non-zero delta (the copy adds or removes volume).
    """
    if feature is None or base is None:
        return None
    try:
        if not feature.isValid():
            return None
    except Exception:
        return None
    try:
        fshape = feature.Shape
        bshape = base.Shape
        if fshape is None or fshape.isNull():
            return None
        if bshape is None or bshape.isNull():
            return None
        return float(fshape.Volume) - float(bshape.Volume)
    except Exception:
        return None


def create_guided_mirror(doc, body, original, plane):
    """Create a Mirrored on ``original`` across ``plane`` (an
    (object, subname) ref — an origin plane (``App::Plane``, sub
    ``""``), a datum plane (``PartDesign::Plane``, sub ``""``), or a
    planar face (``FaceN``)) and recompute.

    The headless mirror of what the guided Mirror panel commits:
    stock ``PartDesign::Mirrored``, ``Originals = [original]``,
    ``MirrorPlane = plane``, ``TransformMode`` 'Features'
    (whole-shape mirroring is a recorded follow-up, not v1).
    ``body.addObject`` does NOT advance the Tip for a Transformed
    feature (probe §1/§2), so the Tip is set explicitly here —
    the panel does the same in ``accept()`` — and the recompute
    after it keeps BaseFeature on the original (probe §2). No
    transaction is opened here — the GUI panel owns the
    transaction.
    """
    mir = doc.addObject("PartDesign::Mirrored", "Mirrored")
    body.addObject(mir)
    mir.TransformMode = "Features"
    if original is not None:
        mir.Originals = [original]
    if plane is not None:
        mir.MirrorPlane = (plane[0], [plane[1]])
    body.Tip = mir
    doc.recompute()
    return mir


def loft_profile_reason(body, sketch):
    """None when ``sketch`` can be a Loft profile, else the inline
    refusal reason — the pick-time rule the guided Loft panel
    enforces (and the headless core gate pins).

    A Loft profiles the WHOLE sketch: region subs are not honored
    by stock (probe5 §2: ``(sk, ["InternalFace1"])`` on a 2-region
    sketch lofts 2 solids, 1151.5 mm³, not the 583.33 mm³ of the
    one region), and the wire-count check reads the whole sketch
    ('Sections need to have the same amount of wires or vertices
    as the base section' — probe3 §1–§5, probe4 §3), so a sketch
    with anything but exactly one closed region is refused, not
    narrowed. A stray open line breaks a profile even via
    ``InternalFace1`` (probe4 §3); construction geometry is ignored
    (probe5 §3/§4 — ``open_endpoints`` skips construction, P4).
    Cross-Body sketches are refused (no ShapeBinder offer in v1 —
    recorded follow-up, the P7 pattern unbuilt for Loft).
    """
    if sketch is None:
        return "Pick a sketch as a loft profile."
    try:
        if body is not None and not body.hasObject(sketch):
            return ("That sketch belongs to another Body — pick a "
                    "sketch in %s."
                    % (body.Label if body is not None else "this Body"))
    except Exception:
        pass
    try:
        regions = sketch_regions(sketch)
    except Exception:
        regions = []
    if len(regions) == 0:
        return ("That sketch has no closed region — a loft profile "
                "needs exactly one closed region.")
    if len(regions) != 1:
        return ("That sketch has %d closed regions — a loft profile "
                "needs exactly one (a region pick does not restrict "
                "a loft: stock lofts the whole sketch)."
                % len(regions))
    try:
        if open_endpoints(sketch):
            return ("That sketch has open geometry — close the wire "
                    "first (a stray open line breaks the loft).")
    except Exception:
        pass
    return None


def loft_delta_volume(feature, base):
    """Signed volume change (loft - base) in mm^3 for a
    ``PartDesign::AdditiveLoft`` ``feature`` against ``base`` (the
    feature whose solid it lofts onto — normally the loft's
    BaseFeature), or the loft's own volume when ``base`` is None
    (a first-feature loft in an empty body has no base to delta
    against), or None when the loft does not build.

    The panel's headline geometric check: a loft whose profiles
    are coplanar, or on perpendicular planes, stays VALID with
    volume exactly 0.0 (probes §4c/§6), while the feature itself
    stays valid — so the panel reads the volume, never validity
    alone (the P6a Pocket precedent). A loft that builds has a
    non-zero delta (or, with no base, a non-zero volume); a
    cleared loft recomputed goes Invalid with the STALE shape
    still attached (probe2 §7/§8), so ``isValid()`` False reads
    as None here and the panel never reads a delta without at
    least two profiles.
    """
    if feature is None:
        return None
    try:
        if not feature.isValid():
            return None
    except Exception:
        return None
    try:
        fshape = feature.Shape
        if fshape is None or fshape.isNull():
            return None
        fvol = float(fshape.Volume)
    except Exception:
        return None
    if base is None:
        return fvol
    try:
        bshape = base.Shape
        if bshape is None or bshape.isNull():
            return None
        return fvol - float(bshape.Volume)
    except Exception:
        return None


def create_guided_loft(doc, body, profiles):
    """Create an AdditiveLoft on ``profiles`` — a list of (object,
    subname-string) refs in pick order — and recompute.

    The headless mirror of what the guided Loft panel commits:
    stock ``PartDesign::AdditiveLoft``, ``Profile`` = the first
    profile, ``Sections`` = the rest, in order. ``Ruled`` /
    ``Closed`` stay at their stock defaults (False / False —
    probes show ``Ruled`` changes nothing on the measured cases).
    ``body.addObject`` DOES advance the Tip for an AdditiveLoft
    (probes §1/§6 — unlike a Transformed feature, whose Tip stays
    put), so ``BaseFeature`` is already the previous Tip at
    creation; the Tip is set explicitly here anyway, as the panel
    does in ``accept()``. No transaction is opened here — the GUI
    panel owns the transaction.

    ``profiles`` needs at least two entries for a buildable loft:
    with fewer, the links are still written and the recompute
    still runs, demonstrating the stock trap (a Loft with only a
    Profile goes Invalid with a null shape — probe §2).
    """
    loft = doc.addObject("PartDesign::AdditiveLoft", "Loft")
    body.addObject(loft)
    if profiles:
        obj, sub = profiles[0]
        loft.Profile = (obj, [sub])
        if len(profiles) > 1:
            loft.Sections = [(o, [s]) for (o, s) in profiles[1:]]
    body.Tip = loft
    doc.recompute()
    return loft


def sweep_profile_reason(body, sketch):
    """None when ``sketch`` can be a Sweep profile, else the inline
    refusal reason — the pick-time rule the guided Sweep panel
    enforces (and the headless core gate pins).

    A Sweep profiles the WHOLE sketch: region subs are not honored
    by stock (probe §4: ``(sk, ["InternalFace1"])`` on a 2-region
    sketch sweeps 2 solids, 502.65 mm³, not the 251.33 mm³ of the
    one region), so a sketch with anything but exactly one closed
    region is refused, not narrowed. A stray open line breaks a
    profile even via ``InternalFace1`` (probe §6 — an open profile
    goes Invalid, 'A fatal error occurred when making the pipe');
    construction geometry is ignored (``open_endpoints`` skips
    construction, P4). Cross-Body sketches are refused (no
    ShapeBinder offer in v1 — recorded follow-up, the P7 pattern
    unbuilt for Sweep). The rule is the Loft rule
    (``loft_profile_reason``) with sweep wording.
    """
    if sketch is None:
        return "Pick a sketch as a sweep profile."
    try:
        if body is not None and not body.hasObject(sketch):
            return ("That sketch belongs to another Body — pick a "
                    "sketch in %s."
                    % (body.Label if body is not None else "this Body"))
    except Exception:
        pass
    try:
        regions = sketch_regions(sketch)
    except Exception:
        regions = []
    if len(regions) == 0:
        return ("That sketch has no closed region — a sweep profile "
                "needs exactly one closed region.")
    if len(regions) != 1:
        return ("That sketch has %d closed regions — a sweep profile "
                "needs exactly one (a region pick does not restrict "
                "a sweep: stock sweeps the whole sketch)."
                % len(regions))
    try:
        if open_endpoints(sketch):
            return ("That sketch has open geometry — close the wire "
                    "first (a stray open line breaks the sweep).")
    except Exception:
        pass
    return None


def sweep_path_reason(body, sketch):
    """None when ``sketch`` can be a Sweep path, else the inline
    refusal reason — the pick-time rule the guided Sweep panel
    enforces (and the headless core gate pins).

    A Sweep path is ONE open edge: exactly one non-construction
    edge, and it must not be closed. A multi-edge sketch is refused
    (probe §11b: a 2-edge whole-sketch spine sweeps only the first
    leg, 125.66 mm³ of the 251.33 mm³ two-leg sweep, so the panel
    refuses rather than silently building half a sweep). A closed
    loop (a circle) is refused — closed-loop paths are not in v1.
    Cross-Body sketches are refused (no ShapeBinder offer in v1).
    Construction geometry is not in the sketch Shape, so
    ``Shape.Edges`` is already the non-construction edge list.
    """
    if sketch is None:
        return "Pick a sketch as a sweep path."
    try:
        if body is not None and not body.hasObject(sketch):
            return ("That sketch belongs to another Body — pick a "
                    "sketch in %s."
                    % (body.Label if body is not None else "this Body"))
    except Exception:
        pass
    try:
        shape = sketch.Shape
        edges = [] if shape is None or shape.isNull() else shape.Edges
    except Exception:
        edges = []
    if len(edges) == 0:
        return ("That sketch has no path geometry — a sweep path "
                "needs a single open line or curve.")
    if len(edges) != 1:
        return ("That sketch has %d edges — a sweep path needs "
                "exactly one open edge (stock sweeps only the first "
                "edge of a multi-edge path sketch, so the panel "
                "refuses it rather than building half a sweep)."
                % len(edges))
    try:
        if edges[0].isClosed():
            return ("That sketch is a closed loop — a sweep path "
                    "needs an open line or curve (closed-loop paths "
                    "are not in this panel yet).")
    except Exception:
        pass
    return None


def sweep_spine_meets_profile_reason(profile_sketch, spine_sketch):
    """None when the spine (path) sketch's single edge touches the
    profile sketch's closed region, else the inline refusal reason.

    The piece's central stock finding (probe2 §5): stock re-anchors
    the sweep to the profile and ignores where the spine actually
    is — a path starting at z=5 sweeps z=0..20, a path offset to
    x=10 still sweeps at x=0 — so a path that does not touch the
    profile face would silently build a tube somewhere the user did
    not ask for. The check is the spine-edge-to-profile-face
    distance (``distToShape``); a path that crosses the profile
    PLANE at x=10 while the profile sits at the origin crosses the
    plane but misses the face (probe2 §5c), so the check is
    deliberately against the FACE, not the plane. The tolerance
    (1e-4 mm) is float noise, not a design gap: a genuine miss is
    millimetres. Returns None (do not block) when the geometry
    cannot be read — the volume-delta check is the backstop then.
    """
    if profile_sketch is None or spine_sketch is None:
        return None
    try:
        faces = profile_faces(profile_sketch)
    except Exception:
        faces = []
    if not faces:
        return None
    try:
        shape = spine_sketch.Shape
        edges = [] if shape is None or shape.isNull() else shape.Edges
    except Exception:
        edges = []
    if len(edges) != 1:
        return None
    try:
        dist = float(edges[0].distToShape(faces[0])[0])
    except Exception:
        return None
    if dist <= 1e-4:
        return None
    return ("The path does not meet the profile — the sweep would "
            "start at the profile, not on the path. Pick a path "
            "that touches the profile face.")


def sweep_delta_volume(feature, base):
    """Signed volume change (sweep - base) in mm^3 for a
    ``PartDesign::AdditivePipe`` ``feature`` against ``base`` (the
    feature whose solid it sweeps onto — normally the pipe's
    BaseFeature), or the sweep's own volume when ``base`` is None
    (a first-feature sweep in an empty body has no base to delta
    against), or None when the sweep does not build.

    The panel's headline geometric check: a sweep along a path in
    the profile plane stays VALID with volume exactly 0.0 (probe2
    §5b), while the feature itself stays valid — so the panel reads
    the volume, never validity alone (the P6a Pocket precedent). A
    sweep that builds has a non-zero delta (or, with no base, a
    non-zero volume); a cleared pipe recomputed goes Invalid with
    the STALE shape still attached (probe §12), so ``isValid()``
    False reads as None here and the panel never reads a delta
    without both inputs picked.
    """
    if feature is None:
        return None
    try:
        if not feature.isValid():
            return None
    except Exception:
        return None
    try:
        fshape = feature.Shape
        if fshape is None or fshape.isNull():
            return None
        fvol = float(fshape.Volume)
    except Exception:
        return None
    if base is None:
        return fvol
    try:
        bshape = base.Shape
        if bshape is None or bshape.isNull():
            return None
        return fvol - float(bshape.Volume)
    except Exception:
        return None


def create_guided_sweep(doc, body, profile, spine):
    """Create an AdditivePipe on ``profile`` + ``spine`` — each a
    (object, subname-string) ref or a plain object — and recompute.

    The headless mirror of what the guided Sweep panel commits:
    stock ``PartDesign::AdditivePipe``, ``Profile`` = the profile
    sketch (whole sketch, sub ""), ``Spine`` = the path sketch
    (single open edge, sub "Edge1"), ``Mode`` / ``Transition`` at
    their stock defaults ('Standard' / 'Transformed' — probes show
    both build the same cylinder on the measured cases).
    ``body.addObject`` DOES advance the Tip for an AdditivePipe
    (probes §1/§2/§9 — unlike a Transformed feature, whose Tip
    stays put), so ``BaseFeature`` is already the previous Tip at
    creation; the Tip is set explicitly here anyway, as the panel
    does in ``accept()``. No transaction is opened here — the GUI
    panel owns the transaction.

    Both refs are needed for a buildable sweep: with only one set,
    the links are still written and the recompute still runs,
    demonstrating the stock traps (profile-only → Invalid, 'No
    spine linked', probe §2; spine-only → Invalid, 'A fatal error
    occurred when making the pipe', probe §3).
    """
    pipe = doc.addObject("PartDesign::AdditivePipe", "Pipe")
    body.addObject(pipe)
    if profile is not None:
        pipe.Profile = profile
    if spine is not None:
        pipe.Spine = spine
    body.Tip = pipe
    doc.recompute()
    return pipe


MM_PER_IN = 25.4


def offset_plane_offset_mm(distance_in, flip=False):
    """Signed local-Z AttachmentOffset in mm for a user distance in
    inches. The sign rule (scope §1.1, measured): FlatFace orients
    local +Z along the picked face's outward normal, so a Modern
    offset INTO the solid is a NEGATIVE local-Z offset — the panel
    takes the distance as a positive number and applies -distance;
    Flip reverses it (positive, out of the solid)."""
    try:
        d = float(distance_in) * MM_PER_IN
    except Exception:
        d = 0.0
    return d if flip else -d


def offset_plane_face_reason(body, obj, sub):
    """None when (obj, sub) is a usable offset-plane support — a
    planar face of a solid feature in ``body`` — else the inline
    refusal string the panel shows. The panel's own datum plane is
    refused (its infinite GeomPlane face would pass the planar test,
    but a plane cannot be offset from itself); sketches, edges,
    vertices, whole-object picks, cross-Body faces and non-planar
    faces are all refused with the reason, never a recompute error.
    """
    if obj is None:
        return "Select a planar face in the canvas."
    if getattr(obj, "TypeId", "") == "PartDesign::Plane":
        return "Pick a model face — not a datum plane."
    if obj.isDerivedFrom("Sketcher::SketchObject"):
        return "Pick a model face — not a sketch."
    if obj.isDerivedFrom("App::Plane") or obj.isDerivedFrom("App::Line"):
        return "Pick a model face on the solid — not an origin plane or axis."
    if not isinstance(sub, str) or not sub.startswith("Face"):
        return "Click on a flat face — not an edge, a vertex, or the whole object."
    try:
        shape = obj.Shape
    except Exception:
        return "That object has no shape to pick a face from."
    if shape is None or shape.isNull():
        return "That object has no shape to pick a face from."
    try:
        idx = int(sub[4:])
    except Exception:
        return "Click on a flat face — not an edge, a vertex, or the whole object."
    if idx < 1 or idx > len(shape.Faces):
        return "That face does not exist on %s." % obj.Label
    try:
        surf = shape.Faces[idx - 1].Surface
    except Exception:
        return "That face cannot be read — pick another flat face."
    if surf.TypeId != "Part::GeomPlane":
        return "That face is not flat — pick a planar face."
    # Body membership last: a face that is not flat is unusable in
    # any Body, so the planar reason outranks the cross-Body one.
    try:
        # Compare by Name: FreeCAD returns a fresh Python wrapper
        # per fetch, so ``is`` / ``==`` on wrappers is False for the
        # same document object (P8).
        in_body = any(o.Name == obj.Name for o in body.Group)
    except Exception:
        in_body = False
    if not in_body:
        return "That face belongs to another Body — pick a face in %s." % body.Label
    return None


def create_guided_offset_plane(doc, body, face_ref, distance_in=0.0,
                               flip=False):
    """Create a PartDesign::Plane in ``body`` offset from ``face_ref``
    — (object, subname-string) — and recompute.

    The headless mirror of what the guided Offset Plane panel
    commits: stock ``PartDesign::Plane`` (``PartDesign::DatumPlane``
    does NOT exist as a document object type — probe §1),
    ``AttachmentSupport`` = the picked face, ``MapMode`` =
    "FlatFace", ``AttachmentOffset.z`` = the signed offset
    (``offset_plane_offset_mm`` — negative into the solid). The Body
    Tip stays the solid feature: ``body.addObject`` does NOT advance
    the Tip for a datum plane (probe §2 — unlike AdditivePipe/Loft,
    whose addObject does). No transaction is opened here — the GUI
    panel owns the transaction.
    """
    obj, sub = face_ref
    if isinstance(sub, (list, tuple)):
        sub = sub[0] if sub else ""
    plane = doc.addObject("PartDesign::Plane", "Plane")
    body.addObject(plane)
    plane.AttachmentSupport = [(obj, [sub])]
    plane.MapMode = "FlatFace"
    plane.AttachmentOffset = App.Placement(
        App.Vector(0, 0, offset_plane_offset_mm(distance_in, flip)),
        App.Rotation())
    doc.recompute()
    return plane
# The v1 App mechanism (scope §2.2, verified by execution on 26.3):
# there is NO PartDesign::Split feature. The net effect of Modern's
# Split Body — Body1 sliced flat at the plane, cap gone, other bodies
# untouched — is a stock PartDesign::Pocket, Type = "UpToFace",
# UpToFace = the splitting tool, with a profile covering the FULL
# cross-section of the target Body. The committed feature carries
# Label "Split Body" while its TypeId stays PartDesign::Pocket
# (architect condition 1; Neal's option-(a) decision, Dec 5).
#
# Q-P12b (profile choice): the face profile the scope first assumed
# is valid for block-like models only. On the P0 corpus model (Pad +
# revolved cylinder) it removes only 500 mm^3 and leaves the
# cylinder's wings above the plane (kept 2856.1945, zmax 10.0),
# while a sketch profile covering the full cross-section achieves
# the true flat split (kept 2549.1021, zmax 5.0 — cross-checked
# against independent Part::Slice verification 2549.1021 /
# 807.0924). The panel therefore ALWAYS builds a profile sketch
# covering the full cross-section (a rectangle over the Body's
# bounding box projected onto the tool plane, with margin), on a
# plane parallel to the tool plane beyond the Body's extreme extent
# on the cap side. The sketch is panel-internal scaffolding: it is
# created by the panel, rebuilt when the tool changes, removed on
# Cancel / Body change, and kept (as the Pocket's Profile) on OK.
#
# Cap side / keep side: the tool plane's normal points at the cap.
# For a FlatFace datum plane the normal is the support face's
# outward normal (the P11 sign rule); for a planar face it is the
# face's outward normal. The Pocket removes the material on the
# +normal side of the tool plane; the keep side is -normal.
#
# Preview (Q-P12a): transient BOPTools.SplitAPI.slice of the target
# Body's Tip shape against a finite plane face spanning the Body
# (built from the tool plane — the datum plane's own Shape is
# infinite and a finite face tool would not span the cross-section).
# Exactly two non-trivial solids = the plane cuts the Body; anything
# else (0 solids: the plane misses entirely; 1 solid: tangent or
# coincident with a boundary) means "the plane misses the body —
# nothing would be removed". The same slice gives the keep / split-
# off volumes for the status readout and the red-cap overlay.
import Part
import Sketcher

SPLIT_PROFILE_MARGIN = 5.0


def _same_obj(a, b):
    """True when ``a`` and ``b`` are the same document object.
    FreeCAD returns a fresh Python wrapper per fetch, so ``is`` /
    ``==`` on the wrappers is False for the same object (P8) —
    compare by Name."""
    if a is None or b is None:
        return False
    try:
        return a.Name == b.Name
    except Exception:
        return False


def split_tool_reason(body, obj, sub):
    """None when (obj, sub) is a usable splitting tool for ``body``
    — a PartDesign::Plane in this Body, or a planar face of a solid
    feature in this Body — else the inline refusal string the panel
    shows. The tool is what the Pocket cuts UpToFace to, so it must
    resolve inside the target Body; anything else is refused with
    the reason, never a recompute error."""
    if obj is None:
        return "Select a splitting tool in the canvas."
    if getattr(obj, "TypeId", "") == "PartDesign::Plane":
        try:
            in_body = any(o.Name == obj.Name for o in body.Group)
        except Exception:
            in_body = False
        if not in_body:
            return ("That plane belongs to another Body — pick a "
                    "datum plane in %s." % body.Label)
        return None
    if obj.isDerivedFrom("Sketcher::SketchObject"):
        return "Pick a datum plane or a planar face — not a sketch."
    if obj.isDerivedFrom("App::Plane") or obj.isDerivedFrom("App::Line"):
        return ("Pick a datum plane or a planar face — not an origin "
                "plane or axis.")
    if not isinstance(sub, str) or not sub.startswith("Face"):
        return ("Click a datum plane or a flat face — not an edge, a "
                "vertex, or the whole object.")
    try:
        shape = obj.Shape
    except Exception:
        return "That object has no shape to pick a face from."
    if shape is None or shape.isNull():
        return "That object has no shape to pick a face from."
    try:
        idx = int(sub[4:])
    except Exception:
        return ("Click a datum plane or a flat face — not an edge, a "
                "vertex, or the whole object.")
    if idx < 1 or idx > len(shape.Faces):
        return "That face does not exist on %s." % obj.Label
    try:
        surf = shape.Faces[idx - 1].Surface
    except Exception:
        return "That face cannot be read — pick another flat face."
    if surf.TypeId != "Part::GeomPlane":
        return "That face is not flat — pick a planar face."
    # Body membership last: a face that is not flat is unusable in
    # any Body, so the planar reason outranks the cross-Body one
    # (the P11 reason-order fix).
    try:
        in_body = any(o.Name == obj.Name for o in body.Group)
    except Exception:
        in_body = False
    if not in_body:
        return ("That face belongs to another Body — pick a face in "
                "%s." % body.Label)
    return None


def split_tool_plane(tool):
    """(point, normal) of the splitting plane for a tool tuple —
    ("plane", obj) for a datum plane, ("face", (obj, sub)) for a
    planar face. The normal points at the cap side (the side the
    Pocket removes): the support face's outward normal for a
    FlatFace datum plane, the face's outward normal for a face."""
    kind, ref = tool
    if kind == "plane":
        pl = ref.Placement
        return (pl.Base, pl.Rotation.multVec(App.Vector(0, 0, 1)))
    obj, sub = ref
    idx = int(sub[4:])
    face = obj.Shape.Faces[idx - 1]
    surf = face.Surface
    return (surf.Position, surf.Axis)


def split_tool_label(tool):
    """Display string for a tool tuple, or "—" when None."""
    if tool is None:
        return "—"
    kind, ref = tool
    try:
        if kind == "plane":
            return "%s" % ref.Label
        obj, sub = ref
        return "%s %s" % (obj.Label, sub)
    except Exception:
        return "?"


def _plane_frame(point, normal):
    """(rotation, x-axis, y-axis, unit normal) for a plane through
    ``point`` with ``normal``. The rotation maps local +Z to the
    normal (shortest arc); local X/Y are then deterministic."""
    n = App.Vector(normal.x, normal.y, normal.z)
    n.normalize()
    rot = App.Rotation(App.Vector(0, 0, 1), n)
    return (rot, rot.multVec(App.Vector(1, 0, 0)),
            rot.multVec(App.Vector(0, 1, 0)), n)


def split_tool_shape(tool, base_shape):
    """A finite plane face spanning ``base_shape``, on the tool
    plane — the tool shape SplitAPI.slice cuts against. Centred on
    the Body's bounding-box centre projected onto the tool plane
    (the tool point itself can sit far from the Body along the
    plane, e.g. a plane attached to a distant face), sized to the
    projected bounding box plus margin, so the slice always spans
    the full cross-section. A datum plane's own Shape is infinite
    and a finite face tool would not span it — neither is usable
    directly as the slice tool."""
    point, normal = split_tool_plane(tool)
    rot, xax, yax, n = _plane_frame(point, normal)
    bb = base_shape.BoundBox
    centre = App.Vector((bb.XMin + bb.XMax) / 2.0,
                        (bb.YMin + bb.YMax) / 2.0,
                        (bb.ZMin + bb.ZMax) / 2.0)
    # NOTE: Vector.multiply() mutates IN PLACE (verified) — the
    # operators (+, -, *) return new vectors and are used here, so
    # ``n`` / ``xax`` / ``yax`` are never scaled by accident (a
    # scaled ``n`` flips makePlane's local axes and shifts the face
    # off the body — the first-version bug).
    centre_on_plane = centre - n * (centre - point).dot(n)
    corners = [App.Vector(x, y, z)
               for x in (bb.XMin, bb.XMax)
               for y in (bb.YMin, bb.YMax)
               for z in (bb.ZMin, bb.ZMax)]
    us = [(c - centre_on_plane).dot(xax) for c in corners]
    vs = [(c - centre_on_plane).dot(yax) for c in corners]
    half = max(max(us) - min(us), max(vs) - min(vs)) / 2.0 \
        + SPLIT_PROFILE_MARGIN
    origin = centre_on_plane - xax * half - yax * half
    return Part.makePlane(2.0 * half, 2.0 * half, origin, n)


def split_preview_pieces(base_shape, tool):
    """(keep_solid, off_solid) from a transient SplitAPI.slice of
    ``base_shape`` against the tool plane, or (None, None) when the
    plane does not cut the Body. The keep solid is the piece on the
    -normal side of the tool plane (centroid sign), the split-off
    piece the one on the +normal (cap) side. Exactly two solids are
    required: 0 solids = the plane misses the Body entirely, 1
    solid = tangent / coincident with a boundary — in both cases
    nothing would be removed. No document object is created."""
    if base_shape is None or base_shape.isNull():
        return (None, None)
    try:
        from BOPTools import SplitAPI
        tool_shape = split_tool_shape(tool, base_shape)
        res = SplitAPI.slice(base_shape, [tool_shape], "Split")
        solids = list(res.Solids)
    except Exception:
        return (None, None)
    if len(solids) != 2:
        return (None, None)
    point, normal = split_tool_plane(tool)
    n = App.Vector(normal.x, normal.y, normal.z)
    n.normalize()
    try:
        d0 = (solids[0].CenterOfMass - point).dot(n)
        d1 = (solids[1].CenterOfMass - point).dot(n)
    except Exception:
        return (None, None)
    # The slice splits along the plane, so one piece's centroid is
    # on the keep (-normal) side and the other's on the cap side.
    # The keep piece is the one with the smaller signed centroid
    # distance (more negative = further on the keep side).
    if d0 <= d1:
        return (solids[0], solids[1])
    return (solids[1], solids[0])


def split_preview_volumes(base_shape, tool):
    """(keep_mm3, off_mm3) for the preview, or (None, None) when the
    plane does not cut the Body (see ``split_preview_pieces``)."""
    keep, off = split_preview_pieces(base_shape, tool)
    if keep is None or off is None:
        return (None, None)
    try:
        return (float(keep.Volume), float(off.Volume))
    except Exception:
        return (None, None)


def _add_profile_rectangle(sk, x0, y0, x1, y1):
    """A closed rectangle in the sketch, with coincident corners
    (the corpus add_rectangle)."""
    i0 = sk.addGeometry(Part.LineSegment(App.Vector(x0, y0, 0),
                                         App.Vector(x1, y0, 0)), False)
    i1 = sk.addGeometry(Part.LineSegment(App.Vector(x1, y0, 0),
                                         App.Vector(x1, y1, 0)), False)
    i2 = sk.addGeometry(Part.LineSegment(App.Vector(x1, y1, 0),
                                         App.Vector(x0, y1, 0)), False)
    i3 = sk.addGeometry(Part.LineSegment(App.Vector(x0, y1, 0),
                                         App.Vector(x0, y0, 0)), False)
    sk.addConstraint(Sketcher.Constraint("Coincident", i0, 2, i1, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i1, 2, i2, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i2, 2, i3, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i3, 2, i0, 1))


def create_split_profile(doc, body, tool, base_shape,
                         margin=SPLIT_PROFILE_MARGIN):
    """Create the panel-internal profile sketch for a split: a
    rectangle covering the Body's full cross-section (Q-P12b), on a
    plane parallel to the tool plane beyond the Body's extreme
    extent on the cap (+normal) side by ``margin``. The Pocket cuts
    from this sketch plane UpToFace to the tool plane, so every bit
    of material on the cap side is removed — the face profile
    (scope §2.2 first draft) is NOT used: on a non-block model it
    leaves the wings above the plane (corpus SF-5: 500 mm^3
    removed, kept 2856.1945, zmax 10.0). Returns (sketch, maxd)
    where maxd is the Body's max signed distance from the tool
    plane on the cap side (negative when the plane misses the
    Body). Unattached + explicit Placement (the corpus step 05
    pattern); the parametric drive is via the tool plane, not this
    sketch."""
    point, normal = split_tool_plane(tool)
    rot, xax, yax, n = _plane_frame(point, normal)
    bb = base_shape.BoundBox
    corners = [App.Vector(x, y, z)
               for x in (bb.XMin, bb.XMax)
               for y in (bb.YMin, bb.YMax)
               for z in (bb.ZMin, bb.ZMax)]
    ds = [(c - point).dot(n) for c in corners]
    maxd = max(ds)
    origin = point + n * (maxd + margin)
    us = [(c - origin).dot(xax) for c in corners]
    vs = [(c - origin).dot(yax) for c in corners]
    sk = doc.addObject("Sketcher::SketchObject", "SketchSplit")
    body.addObject(sk)
    sk.Placement = App.Placement(origin, rot)
    _add_profile_rectangle(sk, min(us) - margin, min(vs) - margin,
                           max(us) + margin, max(vs) + margin)
    doc.recompute()
    return sk, maxd


def split_extend_reason(tool):
    """Why the Extend Splitting Tool(s) checkbox is a no-op in v1
    (architect condition 2): the checkbox is shown for Modern
    parity but disabled, with this reason stated — never shown as a
    working control when it is a no-op."""
    if tool is None:
        return ("Extend is a no-op for a datum plane — its shape is "
                "already infinite, so there is nothing to extend.")
    if tool[0] == "plane":
        return ("Extend is a no-op for this datum plane — its shape "
                "is already infinite, so there is nothing to "
                "extend.")
    return ("Extending a face tool is not implemented in this "
            "version — the split uses the face's plane as-is.")


def split_misses_reason():
    """The inline warning when the tool plane does not intersect the
    target Body (same rule as the P6 Pocket direction warning): a
    Pocket that removes nothing must say so instead of silently
    succeeding."""
    return "The plane misses the body — nothing would be removed."


def create_guided_split(doc, body, tool, label="Split Body"):
    """Create the Split Body feature in ``body`` for ``tool`` — the
    headless mirror of what the guided Split Body panel commits:
    stock ``PartDesign::Pocket``, Type = "UpToFace", UpToFace = the
    tool, Profile = a sketch covering the full cross-section
    (``create_split_profile`` — Q-P12b), Label "Split Body" while
    TypeId stays PartDesign::Pocket. Returns (pocket, sketch).
    Raises ValueError when the tool plane does not cut the Body
    (the panel refuses with the misses warning instead). No
    transaction is opened here — the GUI panel owns the transaction.
    """
    base = None
    try:
        base = body.Tip.Shape
    except Exception:
        base = None
    if base is None or base.isNull():
        raise ValueError("The target Body has no solid to split.")
    keep, off = split_preview_volumes(base, tool)
    if keep is None or off is None:
        raise ValueError(split_misses_reason())
    poc = doc.addObject("PartDesign::Pocket", "SplitPocket")
    body.addObject(poc)
    sk, _maxd = create_split_profile(doc, body, tool, base)
    poc.Profile = sk
    poc.Type = "UpToFace"
    if tool[0] == "plane":
        poc.UpToFace = (tool[1], ["Face1"])
    else:
        poc.UpToFace = (tool[1][0], [tool[1][1]])
    poc.Label = label
    doc.recompute()
    return poc, sk
# ---------------------------------------------------------------------------
# Piece 2 core: revolve axis / tool shape / operation (GUI-optional)
# ---------------------------------------------------------------------------

def _norm_axis_ref(axis_ref):
    """Normalise an axis ref to (object, subname-string).

    Callers write the subname both ways — "V_Axis" (the
    ``resolve_axis`` convention) and ["V_Axis"] (the
    ``PropertyLinkSub`` assignment form) — so accept either; an
    empty list becomes "" (a whole-object axis, e.g. an
    ``App::Line``).
    """
    if axis_ref is None:
        return None
    try:
        obj, sub = axis_ref
    except Exception:
        return None
    if isinstance(sub, (list, tuple)):
        sub = sub[0] if sub else ""
    return (obj, sub if isinstance(sub, str) else "")


def resolve_axis(axis_ref):
    """(base Vector, direction Vector) of a revolve axis, or None.

    ``axis_ref`` is (object, subname): a sketch ("H_Axis" / "V_Axis" /
    "EdgeN"), a Body origin axis (``App::Line``, subname "") or any
    model edge ("EdgeN").  Only straight lines resolve — an arc or
    curve edge is not a valid axis and returns None.  All coordinates
    are global (document) coordinates.
    """
    axis_ref = _norm_axis_ref(axis_ref)
    if axis_ref is None:
        return None
    try:
        obj, sub = axis_ref
    except Exception:
        return None
    try:
        if obj.isDerivedFrom("Sketcher::SketchObject"):
            if sub == "H_Axis":
                return (obj.Placement.Base,
                        obj.Placement.Rotation.multVec(App.Vector(1, 0, 0)))
            if sub == "V_Axis":
                return (obj.Placement.Base,
                        obj.Placement.Rotation.multVec(App.Vector(0, 1, 0)))
        if obj.isDerivedFrom("App::Line"):
            try:
                direction = obj.Shape.Edges[0].Curve.Direction
            except Exception:
                return None
            vec = App.Vector(direction)
            vec.normalize()
            return (obj.Placement.Base, vec)
        if isinstance(sub, str) and sub.startswith("Edge"):
            try:
                edge = obj.getSubObject(sub)
            except Exception:
                return None
            if edge is None or not hasattr(edge, "Curve"):
                return None
            try:
                if edge.Curve.TypeId != "Part::GeomLine":
                    return None
                direction = edge.Curve.Direction
                base = edge.Vertexes[0].Point
            except Exception:
                return None
            vec = App.Vector(direction)
            vec.normalize()
            return (base, vec)
    except Exception:
        return None
    return None


def axis_candidates(doc, body, sketch, include_others=True):
    """(label, axis_ref) pairs the panel's axis list offers: the
    profile sketch's H/V axes (only once a profile sketch exists —
    they are not clickable in the canvas), the Body origin axes, and
    (F5) every other sketch's axes and drawn straight edges,
    labelled by sketch.  The normal axis (``N_Axis``) is never
    listed: it is perpendicular to its own sketch's plane, so it
    can never be a valid axis.  ``include_others`` is False for
    callers whose list must stay exactly as it was (the Pattern
    direction list).
    """
    cands = []
    if sketch is not None:
        cands.append(("Sketch H axis", (sketch, "H_Axis")))
        cands.append(("Sketch V axis", (sketch, "V_Axis")))
    if body is not None:
        try:
            origin = body.Origin
            feats = origin.OriginFeatures if origin else []
        except Exception:
            feats = []
        for role, label in (("X_Axis", "Body X axis"),
                            ("Y_Axis", "Body Y axis"),
                            ("Z_Axis", "Body Z axis")):
            for feat in feats:
                if getattr(feat, "Role", "") == role:
                    cands.append((label, (feat, "")))
    if include_others and doc is not None:
        try:
            others = [o for o in doc.Objects
                      if o.isDerivedFrom("Sketcher::SketchObject")
                      and o is not sketch]
        except Exception:
            others = []
        for other in others:
            label = other.Label
            cands.append(("%s H axis" % label, (other, "H_Axis")))
            cands.append(("%s V axis" % label, (other, "V_Axis")))
            try:
                shape = other.Shape
                edges = shape.Edges if shape is not None else []
            except Exception:
                edges = []
            for i, _edge in enumerate(edges):
                sub = "Edge%d" % (i + 1)
                if resolve_axis((other, sub)) is None:
                    continue  # an arc or curve edge is not an axis
                cands.append(("%s %s" % (label, sub), (other, sub)))
    return cands


def profile_plane(profile):
    """(base Vector, normal Vector) of a profile's plane, or None.

    ``profile`` is a sketch object, or a (feature, "FaceN") face ref
    (F2).  A non-planar face has no plane, and None has none — both
    return None, and callers let the feature decide instead of
    refusing on a guess.
    """
    if profile is None:
        return None
    try:
        if isinstance(profile, tuple):
            obj, sub = profile
            face = obj.getSubObject(sub)
            if face is None:
                return None
            surface = getattr(face, "Surface", None)
            if getattr(surface, "TypeId", "") != "Part::GeomPlane":
                return None
            normal = App.Vector(surface.Axis)
            normal.normalize()
            return (face.CenterOfMass, normal)
        if profile.isDerivedFrom("Sketcher::SketchObject"):
            normal = profile.Placement.Rotation.multVec(
                App.Vector(0, 0, 1))
            normal.normalize()
            return (profile.Placement.Base, normal)
    except Exception:
        return None
    return None


def axis_line(axis_ref):
    """(base Vector, direction Vector) of an axis ref, or None.

    ``resolve_axis`` plus the sketch normal axis (``N_Axis``): the
    normal is a straight line through the sketch origin, so it
    resolves here even though it can never be a valid revolve axis
    — the refusal check below needs its direction to name the
    reason.  ``resolve_axis`` itself is untouched (its None for
    ``N_Axis`` is load-bearing in the tool-shape builders).
    """
    axis = resolve_axis(axis_ref)
    if axis is not None:
        return axis
    try:
        obj, sub = _norm_axis_ref(axis_ref)
    except Exception:
        return None
    try:
        if (obj is not None and sub == "N_Axis"
                and obj.isDerivedFrom("Sketcher::SketchObject")):
            direction = obj.Placement.Rotation.multVec(
                App.Vector(0, 0, 1))
            direction.normalize()
            return (obj.Placement.Base, direction)
    except Exception:
        return None
    return None


def axis_refusal_reason(axis_ref, profile):
    """Reason string when ``axis_ref`` cannot revolve ``profile``,
    else None.

    The stock feature fails exactly when the axis is perpendicular
    to the profile plane ("Axis must not be perpendicular to the
    sketch plane").  An axis parallel to the plane but offset from
    it builds fine — measured: an XZ-sketch X-direction edge at
    z=5 revolves an XY profile valid (25.1327 mm^3), and a top-face
    profile revolves about the Body X axis at z=0 (F2 gate D) — so
    only perpendicularity is refused, never mere offset.  When the
    plane or the axis cannot be determined (no profile yet, a
    non-planar face, an arc edge) this returns None and the
    feature's own validity check is the backstop.
    """
    if axis_ref is None or profile is None:
        return None
    plane = profile_plane(profile)
    if plane is None:
        return None
    line = axis_line(axis_ref)
    if line is None:
        return None
    _base, normal = plane
    _axis_base, direction = line
    try:
        if abs(direction.dot(normal)) > 1.0 - 1e-6:
            return ("That axis is perpendicular to the profile's "
                    "plane, so the feature cannot build — pick an "
                    "axis that runs along the profile's plane (an "
                    "edge or axis in the same plane as the profile).")
    except Exception:
        return None
    return None


def axis_label(axis_ref, doc=None, body=None, sketch=None):
    """Display label for an axis ref: the candidate label when it is
    a standard axis, else "EdgeN of <object label>"."""
    if axis_ref is None:
        return "Select"
    for label, ref in axis_candidates(doc, body, sketch):
        if ref[0] == axis_ref[0] and ref[1] == axis_ref[1]:
            return label
    obj, sub = axis_ref
    try:
        name = obj.Label
    except Exception:
        name = "?"
    return "%s of %s" % (sub if sub else "axis", name)


def revolve_angle_intervals(angle, angle2=0.0, type_="Angle",
                            reversed_=False, midplane=False):
    """[(a0, a1), ...] swept-angle intervals, in degrees, of a
    Revolution with these parameters — the sign convention of the
    stock feature, verified against probe4 (Dec 5): unreversed
    "Angle" sweeps [0, +Angle]; Reversed sweeps [0, -Angle];
    Midplane sweeps [-Angle/2, +Angle/2]; "TwoAngles" sweeps
    [0, +Angle] and [-Angle2, 0], Reversed swaps the two sides.
    """
    angle = float(angle)
    angle2 = float(angle2)
    if type_ == "?TwoAngles":
        if reversed_:
            return [(0.0, -angle), (angle2, 0.0)]
        return [(0.0, angle), (-angle2, 0.0)]
    if midplane:
        return [(-angle / 2.0, angle / 2.0)]
    if reversed_:
        return [(0.0, -angle)]
    return [(0.0, angle)]


def revolve_tool_shape_from_faces(faces, axis_ref, angle, angle2=0.0,
                                  type_="Angle", reversed_=False,
                                  midplane=False):
    """The revolved tool solid for given faces + axis, or None.

    The revolution core of ``revolve_tool_shape`` — the faces may come
    from a sketch profile or from a picked solid face (F2). Used for
    the operation auto-detection (and for nothing else — the feature
    itself is the real solid).
    """
    if not faces:
        return None
    axis = resolve_axis(axis_ref)
    if axis is None:
        return None
    base, direction = axis
    intervals = revolve_angle_intervals(angle, angle2, type_,
                                        reversed_, midplane)
    solids = []
    for a0, a1 in intervals:
        if abs(a1 - a0) < 1e-9:
            continue
        for face in faces:
            try:
                moved = face.copy()
                if abs(a0) > 1e-9:
                    moved.rotate(base, direction, a0)
                solid = moved.revolve(base, direction, a1 - a0)
            except Exception:
                continue
            solids.append(solid)
    if not solids:
        return None
    tool = solids[0]
    for extra in solids[1:]:
        try:
            tool = tool.fuse(extra)
        except Exception:
            pass
    return tool


def revolve_tool_shape(sketch, subs, axis_ref, angle, angle2=0.0,
                       type_="Angle", reversed_=False, midplane=False):
    """The revolved tool solid for the profile, or None.

    Built from the profile faces revolved about the resolved axis
    over ``revolve_angle_intervals``.  Used for the operation
    auto-detection (and for nothing else — the feature itself is the
    real solid), mirroring ``tool_shape`` for extrude.
    """
    faces = profile_faces(sketch, subs)
    if not faces:
        return None
    return revolve_tool_shape_from_faces(faces, axis_ref, angle, angle2,
                                         type_, reversed_, midplane)


def detect_operation_revolve(body, sketch, subs, axis_ref, angle,
                             angle2=0.0, type_="Angle", reversed_=False,
                             midplane=False, feature=None):
    """Auto-detected operation for a revolve (same three-way rule as
    ``detect_operation`` — see ``_detect_from_tool``).  Returns
    "NewBody" when there is no solid yet, when the tool cannot be
    built, when no axis is picked, or when the extent type has no
    bounded tool.
    """
    if type_ not in ("Angle", "?TwoAngles"):
        return "NewBody"
    tool = revolve_tool_shape(sketch, subs, axis_ref, angle, angle2,
                              type_, reversed_, midplane)
    if tool is None:
        return "NewBody"
    return _detect_from_tool(body, tool, feature)


def detect_operation_revolve_faces(body, faces, axis_ref, angle,
                                   angle2=0.0, type_="Angle",
                                   reversed_=False, midplane=False,
                                   feature=None):
    """Auto-detected operation for a revolve from a solid-face profile
    (F2): the same three-way rule as ``detect_operation_revolve``,
    with the tool revolved from the picked face instead of from a
    sketch profile.
    """
    if type_ not in ("Angle", "?TwoAngles"):
        return "NewBody"
    tool = revolve_tool_shape_from_faces(faces, axis_ref, angle, angle2,
                                         type_, reversed_, midplane)
    if tool is None:
        return "NewBody"
    return _detect_from_tool(body, tool, feature)


def profile_crosses_axis(sketch, subs, axis_ref):
    """True when the revolve axis passes through the profile face —
    the S11 failure (a profile crossing its axis fails recompute with
    no panel-level guidance).  Only decidable when the axis lies in
    the sketch plane (sketch H/V axes, sketch edges): the profile's
    closed wires are tested in sketch-local 2D for vertices strictly
    on both sides of the axis line.  Out-of-plane axes (Body axes,
    model edges) return False — the feature-validity check still
    greys OK for those, with the generic message.
    """
    axis = resolve_axis(axis_ref)
    if axis is None or sketch is None:
        return False
    base, direction = axis
    try:
        inv = sketch.Placement.inverse()
        base_l = inv.multVec(base)
        dir_l = inv.Rotation.multVec(direction)
        if abs(dir_l.z) > 1e-6:
            return False
        dx, dy = dir_l.x, dir_l.y
        faces = profile_faces(sketch, subs)
        for face in faces:
            try:
                wires = face.Wires
            except Exception:
                continue
            for wire in wires:
                ds = []
                for vertex in wire.Vertexes:
                    p = inv.multVec(vertex.Point)
                    ds.append((p.x - base_l.x) * dy
                              - (p.y - base_l.y) * dx)
                if ds and min(ds) < -1e-6 and max(ds) > 1e-6:
                    return True
    except Exception:
        return False
    return False


def create_guided_revolution(doc, body, sketch, axis_ref, angle=360.0):
    """Create a Revolution on ``sketch`` about ``axis_ref`` in ``body``
    and recompute — the same App calls the stock flow makes, and the
    helper the guided panel drives.  No transaction is opened here —
    the GUI panel owns the transaction; the headless corpus calls this
    directly.
    """
    rev = doc.addObject("PartDesign::Revolution", "Revolution")
    body.addObject(rev)
    if sketch is not None:
        rev.Profile = sketch
    if axis_ref is not None:
        obj, sub = _norm_axis_ref(axis_ref)
        rev.ReferenceAxis = (obj, [sub])
    rev.Angle = float(angle)
    doc.recompute()
    return rev



# ---------------------------------------------------------------------------
# GUI: TaskDialog + command (only when FreeCADGui is available)
# ---------------------------------------------------------------------------

_active_panel = None


if Gui is not None and QtWidgets is not None:

    def _find_ok_button():
        """The task view's OK button, or None.

        The button box is built by the task view from
        getStandardButtons(); the panel finds it under the main window
        so OK can be greyed until the input is valid (Modern's normal
        waiting state — recording §4 C-5).

        Prefer a VISIBLE Ok button: after a sketch-edit round-trip
        (P5) the pre-edit dialog's button box can linger invisible
        under the main window, and findChildren() returns it first —
        measured Dec 5 (Hole gate phase 6): the OK click then hits
        an enabled-but-invisible button three times and the dialog
        never closes, while accept() is never called.  Fall back to
        the first Ok button found when none is visible, so the
        pre-show greying (no box shown yet) keeps working.
        """
        try:
            mw = Gui.getMainWindow()
        except Exception:
            return None
        if mw is None:
            return None
        first = None
        for box in mw.findChildren(QtWidgets.QDialogButtonBox):
            btn = box.button(QtWidgets.QDialogButtonBox.Ok)
            if btn is None:
                continue
            if first is None:
                first = btn
            try:
                if btn.isVisible():
                    return btn
            except Exception:
                return btn
        return first

    def _suspend_selection_switching():
        """Suspend the piece-(c) selection-driven workbench switching
        while the guided panel is open: picking a sketch region would
        otherwise switch the ribbon to Sketcher mid-dialog, breaking
        the zero-workbench-switches bar.  The observer object is
        removed and re-added on teardown; no parameter is touched.

        Logs a warning when the observer is not found (architect
        SF-6): a silent miss here would leave the switching live
        mid-panel — the exact failure the suspend exists to prevent —
        with no trail.
        """
        try:
            import ModernDisplayCmd as Cmd
            obs = getattr(Cmd, "_SELECTION_OBSERVER", None)
            if obs is None:
                App.Console.PrintWarning(
                    "Modern guided panel: selection observer not found "
                    "— workbench switching stays live while the panel "
                    "is open (architect SF-6)\n")
                return False
            Gui.Selection.removeObserver(obs)
            return True
        except Exception as exc:  # noqa: BLE001 - warn, don't crash
            App.Console.PrintWarning(
                "Modern guided panel: could not suspend selection "
                "switching (%s)\n" % exc)
            return False

    def _resume_selection_switching(suspended):
        if not suspended:
            return
        try:
            import ModernDisplayCmd as Cmd
            obs = getattr(Cmd, "_SELECTION_OBSERVER", None)
            if obs is None:
                App.Console.PrintWarning(
                    "Modern guided panel: selection observer not found "
                    "on resume — switching stays suspended\n")
                return
            Gui.Selection.addObserver(obs)
        except Exception as exc:  # noqa: BLE001 - warn, don't crash
            App.Console.PrintWarning(
                "Modern guided panel: could not resume selection "
                "switching (%s)\n" % exc)

    _coin = None
    _coin_tried = False

    def _coin_module():
        """pivy.coin, imported lazily once (Piece 4 gap markers).
        Returns None when pivy is unavailable — the gap is still
        named in the panel, just not marked in the 3D view."""
        global _coin, _coin_tried
        if _coin_tried:
            return _coin
        _coin_tried = True
        try:
            from pivy import coin as _c
            _coin = _c
        except Exception:
            _coin = None
        return _coin

    class _GuidedPickObserver:
        """Selection observer: canvas (or tree) picks become the
        panel's input.  Callback args are NAMES, not objects (verified
        live in ModernDisplayCmd).  Dispatches to the owning panel's
        ``_on_canvas_pick`` / ``_on_canvas_unpick`` hooks, so every
        guided panel shares one observer class (architect SF-1).

        Dispatch is DEFERRED out of the pick traversal (architect
        final SF-1): the observer fires inside FreeCAD's pick
        handling, and a panel's reaction (recompute, preview colour,
        scene-graph work) mutates state during that traversal — the
        same hazard class P12's probe proved with a segfault (Coin
        'modification of scene graph layout during action
        traversal').  Picks are queued and processed on a
        singleShot(0), so all scene-graph work happens outside any
        traversal.  One click can deliver a burst of notifications —
        only the first per kind is queued; echoes arriving before the
        deferred run are dropped (the queued notification is the
        real one)."""

        def __init__(self, panel):
            self._panel = panel
            # Queued (kind, target, sub, pnt) notifications, in
            # arrival order; at most one per kind. See _process_queued.
            self._queue = []
            self._scheduled = False

        def _resolve_target(self, doc, obj):
            """Resolve (doc, obj) names to a document object, or None."""
            try:
                doc_obj = (App.getDocument(doc) if isinstance(doc, str)
                           else doc)
                target = (doc_obj.getObject(obj)
                          if doc_obj is not None and isinstance(obj, str)
                          else obj)
            except Exception:
                return None
            return target

        def _queue_notification(self, kind, target, sub, pnt):
            """Queue a pick/unpick for deferred dispatch.

            Drops notifications the panel raised itself: every
            panel's pick handlers start with an ``_applying`` guard,
            and the panel sets ``_applying`` while it mutates the
            selection itself (``_sync_region_selection`` clear+add,
            ``_apply_pick_visibility``). With synchronous delivery
            the echo arrived while the guard was up and was dropped
            by the handler; with deferred delivery the guard is down
            by process time, so the echo must be dropped HERE, at
            queue time, while the panel's own mutation is still
            running. A real user pick can never arrive with the
            guard up (the guard only spans the panel's own
            synchronous selection code)."""
            panel = self._panel
            if panel is not None and getattr(panel, "_applying", False):
                return
            for item in self._queue:
                if item[0] == kind:
                    return  # burst echo of an already-queued pick
            self._queue.append((kind, target, sub, pnt))
            if not self._scheduled:
                self._scheduled = True
                try:
                    QtCore.QTimer.singleShot(0, self._process_queued)
                except Exception:
                    # No event loop to defer on — process now.
                    self._process_queued()

        def _process_queued(self):
            """Run the queued picks/unpicks, in arrival order, outside
            any pick traversal (see the class docstring)."""
            self._scheduled = False
            panel = self._panel
            if panel is None or getattr(panel, "_closed", True):
                self._queue = []
                return
            while self._queue:
                kind, target, sub, pnt = self._queue.pop(0)
                try:
                    if kind == "pick":
                        panel._on_canvas_pick(target, sub)
                    else:
                        panel._on_canvas_unpick(target, sub)
                except (RuntimeError, ReferenceError) as exc:
                    # The panel's widgets (or its Body) are gone —
                    # its dialog was closed without teardown.
                    # Unregister so this observer can never throw on
                    # a later click again.
                    App.Console.PrintWarning(
                        "Modern_Extrude: dropping dead pick observer "
                        "(panel %s, closed=%s): %r\n"
                        % (id(panel), getattr(panel, "_closed", "?"), exc))
                    self._queue = []
                    try:
                        Gui.Selection.removeObserver(self)
                    except Exception:
                        pass
                    return
                except Exception:
                    # A stale pick (document closed between queue
                    # and process) or a handler bug — drop this item
                    # and keep the observer alive. The warning keeps
                    # the failure visible in gate logs; the gates
                    # assert the outcome, so a dropped pick still
                    # fails loudly there.
                    import traceback as _tb
                    App.Console.PrintWarning(
                        "Modern guided panel: dropping failed %s "
                        "(%r):\n%s\n"
                        % (kind, target, _tb.format_exc()))
                    continue
            # A notification may have arrived while processing (via a
            # nested event loop inside a handler) — schedule again.
            if self._queue and not self._scheduled:
                self._scheduled = True
                try:
                    QtCore.QTimer.singleShot(0, self._process_queued)
                except Exception:
                    self._process_queued()

        def flush_queued(self):
            """Process the queued picks/unpicks synchronously.

            For a panel's OK path only: OK comes from a button click,
            never from inside a pick traversal, so running the
            queued handlers here is safe — and it keeps OK from
            committing a stale (pre-pick) state when a pick arrived
            a moment before the click. Never call from inside a pick
            notification."""
            self._process_queued()

        def addSelection(self, doc, obj, sub, pnt):
            panel = self._panel
            if panel is None or panel._closed:
                return
            target = self._resolve_target(doc, obj)
            if target is None:
                return
            sub = sub if isinstance(sub, str) else ""
            # QA SF-3: on a hide-row the click should land on the
            # sketch region, not the solid on top of it. A face pick
            # on a hide-row is routed through the click point to the
            # region under it; a pick that is already a sketch
            # region (or a non-face pick) is left alone. A routing
            # failure falls back to the original pick.
            try:
                if (sub.startswith("Face")
                        and getattr(panel, "_pick_rows", {}).get(
                            getattr(panel, "_current_pick_row", None),
                            False)):
                    is_sketch = False
                    try:
                        is_sketch = target.isDerivedFrom(
                            "Sketcher::SketchObject")
                    except Exception:
                        pass
                    if not is_sketch:
                        routed = route_click_to_sketch_region(panel, pnt)
                        if routed is not None:
                            target, sub = routed
            except Exception:
                pass
            self._queue_notification("pick", target, sub, pnt)

        def removeSelection(self, doc, obj, sub):
            # NOTE (P6c): FreeCAD calls this with THREE arguments
            # (doc, obj, sub) — unlike addSelection, there is no
            # click point.  The previous four-argument signature
            # (with ``pnt``) raised TypeError on every unpick
            # notification, so no panel's _on_canvas_unpick ever
            # fired (measured Dec 5, P6c GUI gate run 1: a
            # Ctrl-click deselected the edge in the 3D view while
            # the panel kept it).  This is a shared-base fix: it
            # enables unpick for every guided panel.
            panel = self._panel
            if panel is None or panel._closed:
                return
            target = self._resolve_target(doc, obj)
            if target is None:
                return
            self._queue_notification(
                "unpick", target, sub if isinstance(sub, str) else "",
                None)

        def clearSelection(self, doc):
            pass

        def setSelection(self, doc):
            pass

    class GuidedPanelBase:
        """Shared shell for the guided Modern panels (architect SF-1).

        Owns the lifecycle every ``Modern_*`` panel repeats, so P2–P10
        subclass it instead of copy-pasting ``GuidedExtrudePanel``:
        pick-observer register/teardown, OK-greying, transaction
        handling incl. the mid-panel commit rule, hide/restore with a
        per-pick-row policy, accept/reject guards, and the feature
        identity contract.  It also owns the behaviour every panel
        shares verbatim: the profile pick/unpick (region clicks in
        the canvas, whole-sketch via tree click, P3 checkable region
        list with per-region areas), the profile section (plane
        picker, "New sketch", "Edit sketch…"), the P4 gap section
        (names the gap, marks it in the 3D view, one-click fixes),
        the standard
        OK/Cancel buttons, the parameter-change hook, and the red
        Cut / solid Join preview colour — subclasses own only their
        own rows, params, operation resolution and feature sync.

        Subclass hooks (all required unless noted):
        * ``_is_valid()`` — True when the panel's input can commit.
        * ``_sync_feature()`` — make the feature object match the
          panel's resolved input (create/replace + params + preview).
        * ``_resolved_operation()`` — ("Join" | "Cut" | "NewBody",
          auto: bool); used by the shared preview colour.
        * ``_refresh_status()`` — update the panel's status/volume
          readouts (and call ``_update_ok_button``).
        * ``_on_canvas_pick(target, sub)`` / ``_on_canvas_unpick``
          — pick-row handlers, called by the shared observer; use
          ``_try_profile_pick`` / ``_try_profile_unpick`` for the
          profile half of the dispatch.
        * ``_build_form()`` — build ``self.form`` (called by the
          subclass ``__init__`` after ``super().__init__``).

        Subclasses set, before ``_build_form()``:
        * ``self.sketch``, ``self._subs``, ``self._edit_sketch`` —
          the profile state the shared helpers mutate.
        * ``self._command_name`` ("Modern Extrude") — the wording
          of the shared "New sketch" / "Edit sketch…" messages.
        * ``self.profile_btn``, ``self.clear_btn``,
          ``self.plane_combo``, ``self.edit_sketch_btn`` — the
          profile-section widgets the shared helpers drive.

        Feature identity (architect SF-4) — READ THIS BEFORE P7/P8:
        the panel's feature object is REPLACED whenever the resolved
        operation flips type (Pad <-> Pocket, Revolution <-> Groove —
        the types are distinct, so one object cannot do both). Any
        consumer holding a reference to the created feature (timeline
        strip rows, P7 flow return, P8 Edit opening guided panels)
        MUST track ``panel.feature`` live, never the object the
        command created; ``add_feature_listener`` runs callbacks on
        every replacement. And the P8 EDIT path must not combine
        mid-panel commits with feature replacement: once a sketch
        creation commits the transaction mid-panel, a later Cancel
        removes the current feature but the original feature object
        (if already replaced) is already gone — the pre-edit feature
        is not restorable. The edit path must therefore set
        ``_allow_mid_panel_commit = False`` (or preserve a copy of
        the original feature) before any mid-panel commit can happen.

        Piece 9 resolves the edit-path sketch leave the same way the
        create path leaves (P5), with one guard: the leave is allowed
        ONLY while the feature has NOT been replaced during this edit
        session (``_edit_session_replaced_feature`` — the session's
        opening feature is recorded in
        ``_edit_original_feature_name``).  A leave commits the edit
        session so far — the sketch round-trip is a commit point, as
        on the create path — and the return opens a FRESH edit
        session, so Cancel after returning restores to the
        sketch-entry state, not the pre-edit state; a leave after a
        flip is refused inline (OK or Cancel first, then edit the
        sketch from the browser/timeline).  The same guard covers
        "New sketch" on the edit path: creating a sketch opens a
        transaction, and opening one COMMITS the active edit
        transaction (measured, probe1 — FreeCAD transactions do not
        nest), so an unguarded New-sketch would commit a flip
        implicitly.  A profile link broken by a sketch edit is
        detected from the STORED link before any rewrite
        (``stored_profile_link_broken`` — a rewrite would silently
        heal it to the renumbered region, probe3); the panel refuses
        to rewrite it (``_set_feature_profile``) and says so loudly
        instead of failing silently.

        Hide-while-picking (architect SF-3): the solid is hidden only
        for pick rows that need it. Register each row with
        ``_register_pick_row(name, hide_solid)`` — sketch/profile
        picks hide the solid (FreeCAD's picker cannot click through
        it), solid picks (P2's axis, P12's Body) show it. The
        pick-through limitation is an accepted deviation (Modern
        keeps the solid visible); no C-item costs pick-through.
        Measured (P2 probe): PartDesign hides the BaseFeature behind
        the Tip the moment the panel's feature is created, so the
        hide bookkeeping alone never shows it — a show-row must
        FORCE the solid visible (``_show_solid_for_pick``, recording
        the original state in ``_shown_for_pick``) or a model-edge
        axis would be unpickable; teardown always un-forces it.

        Flow return (Piece 7): after OK/Cancel the panel stays in
        the flow instead of jumping back — ``accept()`` /
        ``reject()`` call ``_return_to_flow`` (selection on the new
        feature / surviving Tip, the opening workbench re-asserted,
        the timeline strip refreshed), and the selection-switching
        observer no longer switches away from Modern mode on a
        PartDesign selection (the first canvas click on the new
        solid after OK used to switch the ribbon to PartDesign —
        probe2, Dec 5). One ``runCommand`` then starts the next
        guided operation on the same Body with the previous feature
        as its base. Cross-Body profiles arrive via ShapeBinder:
        picking a sketch from another Body stages an inline offer
        (``_offer_shape_binder``); accepting it creates a
        ``PartDesign::ShapeBinder`` in this Body (whole sketch, or
        the picked regions' edges — ``InternalFaceN`` is not a valid
        binder sub) and the feature profiles from the binder, so
        the sketch stays editable with all consumers following.
        New Body as a second Body object (Extrude/Revolve only):
        when the resolved operation is New Body the panel offers a
        "Create as a separate Body object" checkbox; on OK the
        feature is re-created in a new Body via the same binder
        (``_move_feature_to_new_body``). A mid-panel Body picker
        (Piece 8) offers the target Body when several Bodies exist
        and none is active — the feature object is MOVED (identity
        preserved), the panel input is cleared, and the user
        re-picks; the stock path (activate a Body, run the command)
        still targets another Body too.
        """

        def __init__(self, doc, body, feature):
            self.doc = doc
            self.body = body
            self.feature = feature
            self._feature_body = body
            self._closed = False
            self._torn_down = False
            # The feature lives in the transaction opened by the
            # command.  If a sketch is created mid-panel the command
            # commits that transaction first (so the sketch survives
            # Cancel); then _feature_committed is True and reject()
            # removes the feature explicitly instead of aborting.
            self._feature_committed = False
            self._leaving_for_sketch = False
            self._txn_open = True
            self._applying = False
            # F4 (D6): the last loud commit-path failure (a property
            # write that failed — the message names the property and
            # the value), or None. While set, OK is greyed and the
            # status line shows the message instead of the normal
            # status; _apply_params clears it on each fresh attempt.
            self._apply_error = None
            # Edit-path guard (architect SF-4): the create path allows
            # mid-panel commits; the P8 edit path must set this False
            # (see the class docstring) before any sketch is created
            # mid-panel.
            self._allow_mid_panel_commit = True
            # Piece 8: True on the timeline-Edit path (set by
            # _reopen_guided_panel) — the panel then targets the
            # feature's own Body, hides the Body picker, and runs
            # inside one edit transaction.
            self._is_edit = False
            # Piece 9: the feature this edit session opened on (set
            # by _reopen_guided_panel on the edit path) — the SF-4
            # guard predicate compares the live feature against it.
            self._edit_original_feature_name = None
            self._profile_pick_explicit = False  # P9: set by
            # _try_profile_pick / the binder offer accept — an explicit
            # user re-pick of the profile, which is the documented fix
            # for a broken link (it may rewrite the same region name
            # after the geometry was restored).
            self._hidden_for_pick = []  # (obj, was_visible) hidden
            self._shown_for_pick = []  # (obj, was_visible) forced visible
            # Piece 4 gap markers: the Coin node on the sketch root,
            # the sketch it belongs to, and the points it marks (so
            # the node is rebuilt only when the gap has moved).
            self._gap_marker_node = None
            self._gap_marker_sketch = None
            self._gap_marker_points = None
            self._pick_rows = {}  # name -> hide_solid bool
            self._current_pick_row = None
            self._feature_listeners = []  # callbacks(new_feature)
            # Piece 7 (ShapeBinder): the binder carrying a cross-Body
            # profile sketch into this Body (None until the user
            # accepts the offer), and the pending cross-Body pick the
            # offer is staged for ((sketch, sub) or None).
            self._binder = None
            self._cross_body = None
            # F2 (face-as-profile): (target, sub) of a solid-face
            # profile, or None. Kept apart from sketch/_subs so the
            # region path is untouched — a face pick replaces a
            # sketch profile and vice versa, never both at once.
            self._face_profile = None
            # F2 (pick filter): None (off — the prior behaviour) or
            # one of "sketch" / "face" / "edge" / "vertex". The row
            # itself is the off-switch (D8): All is the default.
            self._pick_filter = None
            # F3 (sketch-on-face): True while the plane picker is
            # waiting for a canvas face pick ("Pick a face in the
            # canvas…" chosen, New sketch pressed). While armed,
            # canvas picks go to _try_plane_pick instead of the
            # profile handler. The pick row active before arming is
            # kept in _plane_pick_prev_row and restored on disarm.
            self._plane_pick_armed = False
            self._plane_pick_prev_row = None
            # Piece 7 (flow return): the workbench the panel opened
            # from — accept()/reject() re-assert it, so the close
            # never drops the user back to another workbench.
            self._open_wb = None
            try:
                import ModernDisplayCmd as _Cmd
                self._open_wb = _Cmd._active_workbench_name()
            except Exception:
                pass
            # Wording of the shared "New sketch" / "Edit sketch…"
            # messages; subclasses override before _build_form().
            self._command_name = "Modern"
            # Panel kind for the Piece 5 return snapshot ("extrude" /
            # "revolve"); subclasses override before _build_form().
            self._panel_kind = "panel"
            self._switching_suspended = _suspend_selection_switching()
            self._observer = _GuidedPickObserver(self)
            try:
                Gui.Selection.addObserver(self._observer)
            except Exception:
                pass
            # F1: remember every sketch's visibility as the panel
            # found it. The panel never re-shows a hidden sketch
            # (R-1); Cancel restores this snapshot, OK hides only
            # the profile sketches it committed (see _teardown and
            # _hide_profile_sketches_after_commit).
            self._sketch_visibility_snapshot = {}
            try:
                for _sk in find_sketches(self.doc, self.body):
                    _vobj = getattr(_sk, "ViewObject", None)
                    if _vobj is not None:
                        self._sketch_visibility_snapshot[_sk.Name] = (
                            bool(_vobj.Visibility))
            except Exception:
                pass
            self._solid_reaffirm_timer = None
            # Arm the form-destroyed reap (see
            # _arm_form_destroyed_hook): closeDialog() never calls
            # reject(), so a panel closed from outside would
            # otherwise leave the shared _active_panel global
            # pointing at deleted widgets.
            QtCore.QTimer.singleShot(0, self._arm_form_destroyed_hook)

        # -- feature identity (architect SF-4) ------------------------
        def add_feature_listener(self, callback):
            """Register ``callback(new_feature)``, run whenever the
            panel's feature object is replaced.  Consumers MUST track
            ``panel.feature`` live — never cache the created object."""
            self._feature_listeners.append(callback)

        def _set_feature(self, new_feature):
            """Replace the panel's feature object and notify listeners
            (architect SF-4).  All replacements go through here."""
            self.feature = new_feature
            for cb in list(self._feature_listeners):
                try:
                    cb(new_feature)
                except Exception as exc:  # noqa: BLE001 - warn, keep going
                    App.Console.PrintWarning(
                        "Modern guided panel: feature listener failed "
                        "(%s)\n" % exc)

        def _commit_feature_transaction(self):
            """Commit the panel's feature transaction (mid-panel sketch
            creation).  Returns False — and logs a warning — when
            mid-panel commits are disallowed (the P8 edit path, see
            the class docstring); callers must handle that case.
            Piece 9: the edit-path sketch LEAVE does not use this
            helper — it does its own guarded commit (see
            ``_leave_for_sketch_edit``), allowed only while the
            feature has not been replaced this session."""
            if not self._allow_mid_panel_commit:
                App.Console.PrintWarning(
                    "Modern guided panel: mid-panel commit refused "
                    "(edit path — the original feature must survive)\n")
                return False
            if self._txn_open:
                try:
                    self.doc.commitTransaction()
                except Exception:
                    pass
                self._txn_open = False
                self._feature_committed = True
            return True

        # -- Piece 9: edit-session replacement guard + broken profile --
        def _edit_session_replaced_feature(self):
            """True when this edit session replaced the feature object
            (a Pad <-> Pocket / Revolution <-> Groove flip through the
            operation combo) — the SF-4 guard predicate.  False on the
            create path (no original to protect) and whenever the
            session opened on the live feature."""
            if not getattr(self, "_is_edit", False):
                return False
            orig = getattr(self, "_edit_original_feature_name", None)
            if orig is None or self.feature is None:
                return False
            return self.feature.Name != orig

        def _profile_broken_reason(self):
            """A message naming why the panel's profile link is broken,
            or None when it is intact.  The check reads the FEATURE's
            stored link (``stored_profile_link_broken`` — the
            element-map ``?`` after a sketch edit removed geometry the
            feature uses) and, for a whole-sketch profile, whether any
            closed wire is left.  It deliberately does NOT fire on a
            merely-invalid feature: other panels report their own
            invalidity (too-large radius, Pocket removing nothing) and
            this message must not override them.  A legitimate rework
            (arc deleted and redrawn, probe2) keeps the link intact
            and returns None here.  Panels with no profile sketch
            (Fillet/Chamfer) always return None."""
            sketch = getattr(self, "sketch", None)
            if sketch is None or getattr(self, "feature", None) is None:
                return None
            subs = list(getattr(self, "_subs", None) or [])
            if subs:
                broken = stored_profile_link_broken(self.feature)
                if broken is not None:
                    return ("The sketch edit removed geometry this "
                            "feature uses — region “%s” no longer "
                            "resolves. Re-pick a region, or Cancel."
                            % broken)
                return None
            # Whole-sketch profile: deliberately None. An open wire
            # here is the P4 gap flow's own case (its status names
            # the open wire and shows the Gap section with
            # coordinates) — a "no closed wire" message from here
            # would override that status and hide the gap detail
            # (regression, P4 GUI 94/95, Dec 6). The P9 loud-failure
            # mechanism is the element-map ``?`` on region subs
            # above; a whole-sketch profile with no closed wire is
            # already loud through the normal invalidity path (OK
            # greyed, gap status).

        def _refresh_status_broken(self):
            """When the profile link is broken, say so loudly in the
            status line and grey OK (via ``_update_ok_button``) —
            instead of the panel's normal status, which would show the
            renumbered region's area as if nothing had happened
            (probe3).  Returns True when it handled the status (the
            caller returns early); False when the link is intact."""
            reason = self._profile_broken_reason()
            if reason is None:
                return False
            try:
                self.status_label.setText(reason)
            except Exception:
                pass
            try:
                self.volume_label.setText("Volume: — (profile broken)")
            except Exception:
                pass
            self._update_ok_button()
            return True

        # -- hide solid while picking (architect SF-3) -----------------
        def _register_pick_row(self, name, hide_solid):
            """Register a pick row's hide policy: True hides the solid
            while that row is picking (sketch/profile rows), False
            keeps it visible (solid picks: P2 axis, P12 Body)."""
            self._pick_rows[name] = bool(hide_solid)
            if self._current_pick_row is None:
                self._current_pick_row = name

        def _set_pick_row(self, name):
            """Activate a pick row, applying its hide policy now."""
            if name not in self._pick_rows:
                return
            self._current_pick_row = name
            self._apply_pick_visibility()

        def _apply_pick_visibility(self):
            """Apply the current pick row's hide policy."""
            if getattr(self, "_pick_filter", None) == "face":
                # F2: a face pick needs the solid visible — it IS the
                # pick target. The row's hide policy is suspended
                # while the filter is Faces; it resumes when the
                # filter changes (the re-affirm timer keeps the
                # solid visible, the same mechanism F1 uses when no
                # sketch is visible).
                self._restore_hidden_for_pick()
                self._show_solid_for_pick(force=True)
                self._start_solid_reaffirm_timer()
                return
            if self._pick_rows.get(self._current_pick_row, False):
                self._restore_shown_for_pick()
                self._hide_solid_for_pick()
            else:
                # F1: the show-row branch owns the solid's visibility
                # itself — the F1 re-affirm timer must not fight it.
                self._stop_solid_reaffirm_timer()
                self._restore_hidden_for_pick()
                self._show_solid_for_pick()

        def _show_solid_for_pick(self, force=False):
            """Force the solid under edit visible for a show-row.

            PartDesign hides the feature's BaseFeature behind the Tip
            the moment the panel's feature is created, so by panel
            open the solid is already invisible and the hide
            bookkeeping has nothing to restore. A show-row (P2 axis)
            must therefore force it visible itself, recording the
            original state so teardown can put it back. Without this
            a model edge could never be picked as an axis — the solid
            would be invisible for the whole axis pick. Only while
            the current pick row wants it shown.

            F1: force=True bypasses the row check — when no body
            sketch is visible the solid must be visible for a face
            click to reach it at all (the panel would otherwise
            hide it and the canvas would show nothing clickable).
            """
            if not force and self._pick_rows.get(self._current_pick_row, False):
                return
            try:
                base = self.feature.BaseFeature
            except Exception:
                base = None
            if base is None:
                return
            try:
                vobj = base.ViewObject
                if vobj is None:
                    return
                if any(o is base for o, _w in self._shown_for_pick):
                    return
                self._shown_for_pick.append((base, bool(vobj.Visibility)))
                vobj.Visibility = True
                # Measured (P2 dbg5): the set sticks synchronously
                # but the next Gui.updateGui() flips it back to
                # False — the body view provider enforces "only the
                # Tip is visible" on the pending view update, once.
                # Flush that update, then re-assert: after the
                # one-shot hide has fired, a set sticks (P2 dbg4).
                try:
                    Gui.updateGui()
                except Exception:
                    pass
                vobj.Visibility = True
            except Exception:
                pass

        def _restore_shown_for_pick(self):
            """Undo _show_solid_for_pick: back to the recorded state."""
            for obj, was_visible in self._shown_for_pick:
                try:
                    if obj.ViewObject is not None:
                        obj.ViewObject.Visibility = bool(was_visible)
                except Exception:
                    pass
            self._shown_for_pick = []

        def _body_sketches_visible(self):
            """True when at least one sketch of this Body is
            currently visible (F1 b). A sketch with no view
            provider (headless) counts as visible, so headless
            runs keep the old hide-while-picking behaviour."""
            try:
                sketches = find_sketches(self.doc, self.body)
            except Exception:
                return True
            for sk in sketches:
                try:
                    vobj = getattr(sk, "ViewObject", None)
                    if vobj is None or vobj.Visibility:
                        return True
                except Exception:
                    return True
            return False

        def _start_solid_reaffirm_timer(self):
            """Re-assert the forced-visible solid every 250 ms while
            the panel lives (F1 b) — the body view provider's Tip
            enforcement can re-hide it on a later view update (the
            same one-shot hide P2 measured for _show_solid_for_
            pick). Idempotent: an existing timer is reused."""
            if getattr(self, "_solid_reaffirm_timer", None) is not None:
                return
            if self._closed or self._torn_down:
                return
            try:
                timer = QtCore.QTimer()
                timer.setInterval(250)
                timer.timeout.connect(self._reaffirm_solid_visible)
                timer.start()
                self._solid_reaffirm_timer = timer
            except Exception:
                self._solid_reaffirm_timer = None

        def _stop_solid_reaffirm_timer(self):
            """Stop the F1 re-affirm timer (F1 b)."""
            timer = getattr(self, "_solid_reaffirm_timer", None)
            if timer is None:
                return
            try:
                timer.stop()
            except Exception:
                pass
            self._solid_reaffirm_timer = None

        def _reaffirm_solid_visible(self):
            """Timer tick (F1 b): while no body sketch is visible,
            keep the forced-visible solid visible; stop the timer
            the moment a sketch becomes visible (the hide branch
            takes over) or the panel closes."""
            if self._closed or self._torn_down:
                self._stop_solid_reaffirm_timer()
                return
            if self._body_sketches_visible():
                self._stop_solid_reaffirm_timer()
                return
            try:
                base = self.feature.BaseFeature
            except Exception:
                base = None
            if base is None:
                return
            try:
                vobj = base.ViewObject
                if vobj is not None and not vobj.Visibility:
                    vobj.Visibility = True
            except Exception:
                pass

        def _restore_sketch_visibility_snapshot(self):
            """Restore the sketch visibility the panel found at open
            (F1 c) — Cancel (and any external close) must leave the
            model exactly as the user left it. Only sketches recorded
            in the snapshot are touched; a sketch created mid-panel
            (P5) is not in it and keeps its own state."""
            snapshot = getattr(self, "_sketch_visibility_snapshot", None)
            if not snapshot:
                return
            try:
                sketches = {sk.Name: sk
                            for sk in find_sketches(self.doc, self.body)}
            except Exception:
                sketches = {}
            for name, was_visible in snapshot.items():
                sk = sketches.get(name)
                if sk is None:
                    continue
                try:
                    if sk.ViewObject is not None:
                        sk.ViewObject.Visibility = bool(was_visible)
                except Exception:
                    pass

        def _hide_profile_sketches_after_commit(self):
            """Hide the profile sketches after OK (F1 a).

            A committed feature owns its profile; the sketch
            staying visible beside the new solid is what made
            the next panel's face clicks land on the sketch
            (R-1). Hides only the profile sketch this panel
            committed — never any other sketch. The user
            re-shows it from the tree when the sketch itself
            is wanted again."""
            targets = []
            try:
                if getattr(self, "sketch", None) is not None:
                    targets.append(self.sketch)
            except Exception:
                pass
            for sk in targets:
                try:
                    if sk.ViewObject is not None:
                        sk.ViewObject.Visibility = False
                except Exception:
                    pass

        def _arm_form_destroyed_hook(self):
            """Connect the form's destroyed signal to teardown (F1 d).

            closeDialog() never calls reject(), so a panel closed
            from outside (harness, another command) would otherwise
            leave the shared _active_panel global pointing at
            deleted widgets. The form is deleted when the dialog
            closes; the signal reaps the panel then. Idempotent:
            _teardown() early-returns when it already ran."""
            if self._closed or self._torn_down:
                return
            form = getattr(self, "form", None)
            if form is None:
                return
            try:
                form.destroyed.connect(self._on_form_destroyed)
            except Exception:
                pass

        def _on_form_destroyed(self, _obj=None):
            """The task dialog's form was deleted — reap the panel
            (see _arm_form_destroyed_hook). Never raises: the
            signal fires during Qt object destruction."""
            try:
                self._teardown()
            except Exception:
                pass

        def _hide_solid_for_pick(self):
            """Hide the solid under edit (the feature's BaseFeature)
            so the sketch regions are visible and clickable in the
            canvas — but only while the current pick row wants it
            hidden (architect SF-3).  Only while no profile is picked
            (subclasses that pick without a profile override this
            guard by calling it directly)."""
            if getattr(self, "sketch", None) is not None:
                return
            if not self._pick_rows.get(self._current_pick_row, False):
                return
            # F1: when no body sketch is visible there is nothing
            # to pick in the canvas except the solid — hiding it
            # would leave the canvas empty (and a hidden sketch
            # must never be re-shown to fill it). Force the solid
            # visible instead, re-affirmed while the panel lives.
            if not self._body_sketches_visible():
                self._restore_hidden_for_pick()
                self._show_solid_for_pick(force=True)
                self._start_solid_reaffirm_timer()
                return
            self._stop_solid_reaffirm_timer()
            try:
                base = self.feature.BaseFeature
            except Exception:
                base = None
            if base is None:
                return
            try:
                vobj = base.ViewObject
                if vobj is not None and vobj.Visibility:
                    self._hidden_for_pick.append((base, True))
                    vobj.Visibility = False
            except Exception:
                pass

        def _restore_hidden_for_pick(self):
            for obj, _was in self._hidden_for_pick:
                try:
                    if obj.ViewObject is not None:
                        obj.ViewObject.Visibility = True
                except Exception:
                    pass
            self._hidden_for_pick = []

        # -- OK-greying -------------------------------------------------
        def _update_ok_button(self):
            btn = _find_ok_button()
            if btn is not None:
                try:
                    # Piece 9: a profile link broken by a sketch edit
                    # greys OK in every panel — the panel must not
                    # commit a feature whose profile no longer resolves.
                    # F4 (D6): a loud commit-path failure greys OK too.
                    btn.setEnabled(self._is_valid()
                                   and self._profile_broken_reason()
                                   is None
                                   and self._apply_error is None)
                except Exception:
                    pass

        def _report_apply_error(self, detail):
            """F4 (D6): a property write in the commit path failed —
            say so loudly in the status line and grey OK, instead of
            swallowing it. ``detail`` names the property and the
            value that failed."""
            self._apply_error = detail
            try:
                self.status_label.setText(detail)
            except Exception:
                pass
            self._update_ok_button()

        def _clear_apply_error(self):
            """Clear the loud commit-path failure — a fresh
            _apply_params attempt starts clean, so a fixed input
            does not stay refused."""
            self._apply_error = None

        def _refresh_status_apply_error(self):
            """When a commit-path write failed, say so loudly in the
            status line and grey OK (via _update_ok_button) — instead
            of the panel's normal status, which would show the stale
            values as if nothing had happened. Returns True when it
            handled the status (the caller returns early); False
            when there is no apply error. Mirrors
            _refresh_status_broken."""
            if getattr(self, "_apply_error", None) is None:
                return False
            try:
                self.status_label.setText(self._apply_error)
            except Exception:
                pass
            try:
                self.volume_label.setText(
                    "Volume: — (settings could not be applied)")
            except Exception:
                pass
            self._update_ok_button()
            return True

        # -- shared profile behaviour (P1 + P2) -------------------------
        # Every guided panel picks its profile the same way (recording
        # C-3): region clicks in the canvas accumulate ("N selected"),
        # a tree click takes the whole sketch.  The dispatch itself
        # stays in the subclass — P2 also accepts edge picks as its
        # axis — but the profile mutation lives here, once.
        def _try_profile_pick(self, target, sub):
            """Apply a profile pick; True when the profile changed.

            Owns InternalFaceN / whole-sketch (sub "") picks on
            sketches, and solid-face (FaceN) picks on Part features
            (F2: a solid face IS a profile — the App accepts it
            directly, SH-1).  Returns False without a message for
            anything else (an edge sub is P2's axis, not an error
            here) — the caller decides what an unconsumed pick
            means.  A cross-Body sketch stages the Piece 7
            ShapeBinder offer instead of refusing
            (``_offer_shape_binder``) — the profile is set only when
            the user accepts the offer.  A face pick replaces a
            sketch profile and vice versa, never both at once.
            """
            if (target.isDerivedFrom("Part::Feature")
                    and sub.startswith("Face")):
                # A face pick replaces any sketch profile (and a
                # sketch pick replaces it back — see below); the
                # same face twice is a no-op. Faces are identified
                # by the pick itself, never by assumed subname
                # order (F0 §4 finding 4).
                if self._face_profile == (target, sub):
                    return False
                self.sketch = None
                self._subs = []
                self._edit_sketch = None
                self._drop_shape_binder()
                self._face_profile = (target, sub)
                self._profile_pick_explicit = True
                return True
            if not target.isDerivedFrom("Sketcher::SketchObject"):
                return False
            if sub.startswith("InternalFace"):
                if not self.body.hasObject(target):
                    self._offer_shape_binder(target, sub)
                    return False
                if self.sketch is not None and self.sketch != target:
                    # A region of another sketch replaces the profile.
                    self.sketch = target
                    self._subs = [sub]
                elif self.sketch is None:
                    self.sketch = target
                    self._subs = [sub]
                elif sub not in self._subs:
                    if self._subs:
                        self._subs.append(sub)
                    else:
                        # Whole sketch was the profile; a region pick
                        # narrows it to that region.
                        self._subs = [sub]
                else:
                    # P9: already selected — but when the feature's
                    # stored link is broken, re-picking the same
                    # region IS the fix: it re-writes the link,
                    # healing it to the region that is there now
                    # (the panel's automatic syncs refuse that write,
                    # so without this the single-region case would
                    # have no working fix path). Treat it as a
                    # change so the caller syncs with the explicit
                    # flag set.
                    if (getattr(self, "feature", None) is not None
                            and stored_profile_link_broken(
                                self.feature) is not None):
                        self._profile_pick_explicit = True
                        return True
                    return False  # already selected
            elif sub == "":
                # Whole sketch (e.g. tree click).
                if not self.body.hasObject(target):
                    self._offer_shape_binder(target, sub)
                    return False
                if self.sketch is target and not self._subs:
                    return False
                self.sketch = target
                self._subs = []
            else:
                return False
            # A sketch pick replaces a face profile (see the face
            # branch above) — never both at once.
            self._face_profile = None
            self._edit_sketch = target
            # P9: an explicit user pick — the documented fix for a
            # broken profile link — may rewrite even the same region
            # (after the geometry was restored); automatic syncs
            # never set this flag.
            self._profile_pick_explicit = True
            return True

        def _try_profile_unpick(self, target, sub):
            """Undo a profile pick; True when the profile changed."""
            if self._face_profile is not None:
                if (target == self._face_profile[0]
                        and sub == self._face_profile[1]):
                    self._face_profile = None
                    return True
                return False
            if self.sketch is None or target != self.sketch:
                return False
            if sub.startswith("InternalFace") and sub in self._subs:
                self._subs.remove(sub)
                if not self._subs:
                    self.sketch = None
            elif sub == "":
                self.sketch = None
                self._subs = []
            else:
                return False
            if self.sketch is None:
                # Piece 7: unpicking the last region drops the
                # ShapeBinder too — it only ever carried this profile.
                self._drop_shape_binder()
            return True

        def _profile_count(self):
            if self._face_profile is not None:
                return 1
            if self.sketch is None:
                return 0
            if self._subs:
                return len(self._subs)
            return 1

        def _has_profile(self):
            """True when any profile is picked — sketch or face (F2)."""
            return (self.sketch is not None
                    or self._face_profile is not None)

        def _profile_faces(self):
            """Faces of the current profile, sketch or face (F2).

            Sketch profiles resolve through ``profile_faces``; a face
            profile IS its face. Used for the area readout and the
            tool builders, so the panels never assume a sketch.
            """
            if self._face_profile is not None:
                target, sub = self._face_profile
                try:
                    face = target.getSubObject(sub)
                except Exception:
                    return []
                if face is not None and hasattr(face, "Area"):
                    return [face]
                return []
            if self.sketch is None:
                return []
            return profile_faces(self.sketch, self._subs)

        def _profile_normal(self):
            """Profile normal: the sketch placement normal, or the
            face normal for a face profile (F2)."""
            if self._face_profile is not None:
                faces = self._profile_faces()
                if faces:
                    return face_normal(faces[0])
                return App.Vector(0, 0, 1)
            if self.sketch is None:
                return App.Vector(0, 0, 1)
            try:
                return self.sketch.Placement.Rotation.multVec(
                    App.Vector(0, 0, 1))
            except Exception:
                return App.Vector(0, 0, 1)

        def _update_profile_button(self):
            n = self._profile_count()
            if n == 0:
                self.profile_btn.setText("Select")
            elif n == 1:
                self.profile_btn.setText("1 selected")
            else:
                self.profile_btn.setText("%d selected" % n)
            self.clear_btn.setEnabled(n > 0)
            # Piece 5: "Edit sketch…" follows the profile — a sketch
            # picked by tree/canvas click sets _edit_sketch, but only
            # _refresh_profile_section (New sketch) re-enabled the
            # button, so it stayed disabled after a pick (measured in
            # the P5 gate: Edit sketch… silently did nothing).
            edit_btn = getattr(self, "edit_sketch_btn", None)
            if edit_btn is not None:
                try:
                    edit_btn.setEnabled(self._edit_sketch is not None)
                except Exception:
                    pass
            # P3: the region list follows every profile change —
            # canvas pick, list pick, Clear, tree click.
            self._refresh_region_list()
            # P4: the gap section follows every profile change too.
            self._refresh_gap_section()

        def _on_profile_button(self):
            self._set_pick_row("profile")
            self.status_label.setText(
                "Click a sketch region or a solid face in the canvas "
                "to select the profile. Several clicks accumulate; "
                "the profile area shows below once picked.")

        def _on_clear_profile(self):
            self.sketch = None
            self._subs = []
            self._face_profile = None
            # Piece 7: Clear drops the ShapeBinder too — it only ever
            # carried this profile.
            self._drop_shape_binder()
            self._sync_feature()

        # -- F2 pick filter (shared by the profile panels) --------------
        # A filter row (All / Sketch regions / Faces / Edges /
        # Vertices) constrains what the pick observer accepts. The
        # row itself is the off-switch (D8): All is the default and
        # the prior behaviour. Enforcement is panel-side, in each
        # panel's _on_canvas_pick via _filter_allows — deliberately
        # NOT the stock selection gate: the gate was probed (F2
        # probe, Xvfb) and it DOES filter before the observer, but a
        # gated pick produces no notification at all, so the panel
        # could never show the inline refusal the acceptance
        # requires ("refused inline" — a click that does nothing and
        # says nothing is exactly the stall this work fights). The
        # gate is also global: a missed removal would silently break
        # picking everywhere. Panel-side enforcement keeps the
        # refusal local and messaged.
        def _create_filter_row(self):
            """Build the pick-filter row; subclasses insert the
            returned container in ``_build_form()`` after the
            Profiles row. Creates ``self._filter_buttons`` (key ->
            button) and ``self._filter_row``."""
            container = QtWidgets.QWidget()
            layout = QtWidgets.QHBoxLayout(container)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.addWidget(QtWidgets.QLabel("Pick:"))
            self._filter_group = QtWidgets.QButtonGroup(container)
            self._filter_group.setExclusive(True)
            self._filter_buttons = {}
            for key, label, tip in (
                    ("all", "All",
                     "No filter — sketch regions, faces, edges and "
                     "vertices are all pickable, as before."),
                    ("sketch", "Sketch regions",
                     "Only sketch regions (and whole sketches) are "
                     "pickable — solid faces are refused."),
                    ("face", "Faces",
                     "Only solid faces are pickable — sketch regions "
                     "are refused. The solid stays visible while "
                     "picking."),
                    ("edge", "Edges",
                     "Only edges are pickable — regions and faces "
                     "are refused."),
                    ("vertex", "Vertices",
                     "Only vertices are pickable — regions, faces "
                     "and edges are refused.")):
                btn = QtWidgets.QPushButton(label)
                btn.setCheckable(True)
                btn.setToolTip(tip)
                btn.clicked.connect(
                    lambda _checked, k=key: self._on_filter_changed(k))
                self._filter_group.addButton(btn)
                self._filter_buttons[key] = btn
                layout.addWidget(btn)
            layout.addStretch(1)
            self._filter_buttons["all"].setChecked(True)
            self._filter_row = container
            return container

        def _on_filter_changed(self, key):
            """A filter button was clicked: apply the filter, re-apply
            the pick visibility (Faces needs the solid visible), and
            refresh the status so the panel says what it accepts."""
            self._pick_filter = None if key == "all" else key
            self._apply_pick_visibility()
            self._refresh_status()

        def _filter_allows(self, target, sub):
            """(allowed, kind) for a canvas pick under the current
            filter. kind is one of "sketch" / "face" / "edge" /
            "vertex" / "other". With no filter everything is
            allowed; with one, only its kind passes."""
            if sub.startswith("InternalFace") or (
                    sub == ""
                    and target.isDerivedFrom("Sketcher::SketchObject")):
                kind = "sketch"
            elif sub.startswith("Face"):
                kind = "face"
            elif sub.startswith("Edge"):
                kind = "edge"
            elif sub.startswith("Vertex"):
                kind = "vertex"
            else:
                kind = "other"
            if self._pick_filter is None:
                return True, kind
            return self._pick_filter == kind, kind

        def _filter_refusal(self, kind):
            """Status text for a pick the filter refuses — the inline
            refusal: it names the filter and what was filtered out,
            so the click is never silently re-routed or swallowed."""
            names = {"sketch": "sketch regions", "face": "solid faces",
                     "edge": "edges", "vertex": "vertices",
                     "other": "that pick"}
            want = {"sketch": "Sketch regions", "face": "Faces",
                    "edge": "Edges", "vertex": "Vertices"}.get(
                        self._pick_filter, "All")
            return ("Pick filter is set to %s — %s are filtered out. "
                    "Switch the filter to All to pick them."
                    % (want, names.get(kind, "that pick")))
            # P3: Clear also clears the canvas highlight — without
            # this the region stays selected in the 3D view while the
            # panel profile is empty (stale highlight, P1/P2 wart).
            self._sync_region_selection()
            self._hide_solid_for_pick()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        # -- Piece 7: cross-Body profiles via ShapeBinder --------------
        # Picking a sketch from another Body stages an inline offer
        # instead of refusing (plan §1(b) — the headless cross-Body
        # Pad works with only an out-of-scope warning, but the
        # binder is the clean route). Accepting the offer creates a
        # PartDesign::ShapeBinder in this Body for the sketch (whole
        # sketch, or the picked regions' edges) and the feature
        # profiles from the binder, so the sketch stays editable
        # with all consumers following. The binder is created inside
        # the panel's transaction, so Cancel's abort removes it; if
        # the transaction was already committed mid-panel, reject()
        # removes it explicitly.
        def _create_binder_section(self):
            """Build the ShapeBinder offer section; subclasses insert
            the returned container in ``_build_form()`` after the
            Profiles row. Hidden until a cross-Body sketch is picked.
            Creates ``self.binder_label``, ``self.binder_use_btn``,
            ``self.binder_dismiss_btn`` and ``self.binder_section``.
            """
            container = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(container)
            layout.setContentsMargins(0, 0, 0, 0)
            self.binder_label = QtWidgets.QLabel()
            self.binder_label.setWordWrap(True)
            layout.addWidget(self.binder_label)
            row = QtWidgets.QHBoxLayout()
            self.binder_use_btn = QtWidgets.QPushButton(
                "Use via ShapeBinder")
            self.binder_use_btn.setToolTip(
                "Create a ShapeBinder in this Body for that sketch "
                "and use it as the profile — the sketch stays "
                "editable and the feature follows it.")
            self.binder_use_btn.clicked.connect(
                self._on_accept_shape_binder)
            row.addWidget(self.binder_use_btn)
            self.binder_dismiss_btn = QtWidgets.QPushButton("Dismiss")
            self.binder_dismiss_btn.setToolTip(
                "Keep the current profile — do not use that sketch.")
            self.binder_dismiss_btn.clicked.connect(
                self._on_dismiss_shape_binder)
            row.addWidget(self.binder_dismiss_btn)
            row.addStretch(1)
            layout.addLayout(row)
            container.setVisible(False)
            self.binder_section = container
            return container

        def _offer_shape_binder(self, target, sub):
            """Stage the ShapeBinder offer for a cross-Body pick."""
            self._cross_body = (target, sub)
            label = getattr(self, "binder_label", None)
            if label is not None:
                label.setText(
                    "That sketch belongs to %s — use it via a "
                    "ShapeBinder in %s, so the sketch stays editable "
                    "and this feature follows it."
                    % (target.Label, self.body.Label))
            section = getattr(self, "binder_section", None)
            if section is not None:
                section.setVisible(True)
            self.status_label.setText(
                "That sketch belongs to another Body — use it via "
                "ShapeBinder below, or pick a sketch in %s."
                % self.body.Label)

        def _on_dismiss_shape_binder(self):
            """Dismiss the ShapeBinder offer; the profile is unchanged."""
            self._cross_body = None
            section = getattr(self, "binder_section", None)
            if section is not None:
                section.setVisible(False)
            self.status_label.setText(
                "Pick a sketch in %s for the profile."
                % self.body.Label)

        def _on_accept_shape_binder(self):
            """Create the binder for the staged cross-Body pick and
            make it the profile (one click from the offer)."""
            if self._cross_body is None:
                return
            target, sub = self._cross_body
            self._cross_body = None
            section = getattr(self, "binder_section", None)
            if section is not None:
                section.setVisible(False)
            try:
                self._binder = create_shape_binder(
                    self.doc, self.body, target,
                    [sub] if sub.startswith("InternalFace") else None)
            except Exception as exc:  # noqa: BLE001 - report inline
                self.status_label.setText(
                    "Could not create the ShapeBinder: %s" % exc)
                return
            self.sketch = target
            self._subs = [sub] if sub.startswith("InternalFace") else []
            self._edit_sketch = target
            # The foreign sketch must stay visible for region
            # highlights and list picks (own sketches are made
            # visible in __init__; this one is not ours).
            try:
                if (hasattr(target, "ViewObject")
                        and target.ViewObject is not None):
                    target.ViewObject.Visibility = True
            except Exception:
                pass
            self._restore_hidden_for_pick()
            # P9: accepting the binder offer is an explicit user pick.
            self._profile_pick_explicit = True
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()
            if self._is_valid():
                self._focus_param_field()

        def _sync_shape_binder(self):
            """Rebuild the binder's Support from the current profile
            (whole sketch, or the picked regions' edges)."""
            if self._binder is None or self.sketch is None:
                return
            try:
                if self.doc.getObject(self._binder.Name) is None:
                    self._binder = None
                    return
                if self._subs:
                    edge_subs = []
                    for sub in self._subs:
                        for edge in region_edges(self.sketch, sub):
                            if edge not in edge_subs:
                                edge_subs.append(edge)
                    self._binder.Support = [(self.sketch, edge_subs)]
                else:
                    self._binder.Support = self.sketch
            except Exception:
                pass

        def _set_feature_profile(self):
            """Write the panel's profile onto the feature: the
            ShapeBinder when one carries a cross-Body sketch, else
            ``(sketch, subs)`` / the whole sketch. Every panel's
            ``_apply_params`` goes through here so the binder is the
            single source of the profile link.

            Piece 9: when the feature's STORED link is already broken
            (``?`` — a sketch edit removed geometry it uses) AND the
            panel would write the SAME link back, the write is
            REFUSED. Re-writing the plain sub name silently heals the
            link to the renumbered region (probe3: the other region,
            same area, same volume — nothing betrays it), so the
            broken ``?`` is left in place for the panel to report
            loudly. The comparison strips the ``?`` first: the stored
            subs read ``["?InternalFace1"]`` while the panel holds
            ``["InternalFace1"]`` — without the strip the guard never
            fires (gate failure, Dec 6: the panel healed the link and
            OK stayed enabled). Re-picking a different profile still
            writes — the re-pick is the fix, and the intended link
            then differs from the stored one. An EXPLICIT user re-pick
            (``_profile_pick_explicit``) also writes, even of the same
            region: after the user restores the deleted geometry the
            region exists again and the re-pick is the informed heal.
            Automatic syncs (return, parameter change) never set the
            flag and stay refused."""
            if self.feature is None:
                return
            if self._face_profile is not None:
                # F2: a face profile writes as a plain PropertyLinkSub
                # face ref — the App accepts it directly (SH-1) and
                # the plain ref is what lets a later piece mix it with
                # a cross-sketch axis (F5). It bypasses the broken-link
                # guard below: that guard is about sketch regions
                # renumbering after an edit (the heal-to-the-wrong-
                # region trap); a face ref re-written after a solid
                # edit is the normal path, and the feature's own
                # validity check catches a real break. F13's delete
                # guard must learn face references too (plan §8 risk,
                # recorded in the F2 results doc).
                target, sub = self._face_profile
                try:
                    self.feature.Profile = (target, [sub])
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not set the profile to face %s: %s"
                        % (sub, exc))
                return
            if self.sketch is None:
                return
            explicit_pick = getattr(self, "_profile_pick_explicit", False)
            self._profile_pick_explicit = False
            try:
                if (not explicit_pick
                        and stored_profile_link_broken(self.feature)
                        is not None):
                    cur_sketch, cur_subs, cur_binder = \
                        _profile_link_parts(self.feature)
                    stored = [s[1:] if s.startswith("?") else s
                              for s in cur_subs]
                    same = (cur_sketch is not None
                            and cur_sketch.Name == self.sketch.Name
                            and sorted(stored) == sorted(list(self._subs))
                            and ((cur_binder is None
                                  and self._binder is None)
                                 or (cur_binder is not None
                                     and self._binder is not None
                                     and cur_binder.Name
                                     == self._binder.Name)))
                    if same:
                        return
            except Exception:
                pass
            if self._binder is not None:
                _profile_desc = "binder %s" % self._binder.Name
            elif self._subs:
                _profile_desc = ("sketch %s regions %s"
                                 % (self.sketch.Name,
                                    list(self._subs)))
            else:
                _profile_desc = "sketch %s" % self.sketch.Name
            try:
                if self._binder is not None:
                    self._sync_shape_binder()
                    self.feature.Profile = self._binder
                elif self._subs:
                    self.feature.Profile = (self.sketch,
                                            list(self._subs))
                else:
                    self.feature.Profile = self.sketch
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the profile (%s): %s"
                    % (_profile_desc, exc))

        def _drop_shape_binder(self):
            """Remove the panel's ShapeBinder (if any) — used when the
            profile is cleared/unpicked, or on Cancel after a
            mid-panel commit. A no-op when there is no binder."""
            if self._binder is None:
                return
            binder = self._binder
            self._binder = None
            try:
                if self.doc.getObject(binder.Name) is not None:
                    self.doc.removeObject(binder.Name)
            except Exception:
                pass

        def _refresh_new_body_offer(self):
            """Show the "separate Body object" checkbox only while
            a profile is picked AND the resolved operation is New
            Body (Extrude/Revolve only — the other panels have no
            such checkbox). With no profile yet ``_resolved_operation``
            defaults to New Body, which must NOT show the box — the
            offer only makes sense once a disjoint profile exists."""
            box = getattr(self, "new_body_check", None)
            if box is None:
                return
            try:
                op, _auto = self._resolved_operation()
            except Exception:
                op = None
            try:
                show = self.sketch is not None and op == "NewBody"
                box.setVisible(show)
                if not show:
                    box.setChecked(False)
            except Exception:
                pass

        def _new_body_requested(self):
            """True when the panel offers the New-Body checkbox and
            it is checked (Extrude/Revolve only)."""
            box = getattr(self, "new_body_check", None)
            if box is None:
                return False
            try:
                return bool(box.isChecked())
            except Exception:
                return False

        def _clone_feature_to_body(self, new_body, binder):
            """Create the panel's feature in ``new_body`` with
            ``binder`` as its profile (Piece 7 New-Body move).
            Subclasses implement it (Extrude: Pad, Revolve:
            Revolution, same params); the base returns None, so
            panels without a clone keep the feature in this Body.
            """
            return None

        def _move_feature_to_new_body(self):
            """Move the panel's feature to a new Body object (Piece
            7): create Body2, a ShapeBinder of the profile sketch in
            it, and a clone of the feature there; remove the panel's
            feature from this Body. Returns True when the move
            happened (``self.feature``/``self.body`` now point at
            the new Body); False when it did not (the original
            feature is untouched). The caller owns the transaction:
            inside the panel's open transaction the move is part of
            it, otherwise the move opens and commits its own.
            """
            if self.sketch is None or self.feature is None:
                return False
            old_feature = self.feature
            old_body = self.body
            new_body = None
            binder = None
            new_feature = None
            own_txn = False
            try:
                if not self._txn_open:
                    self.doc.openTransaction("Modern New Body")
                    own_txn = True
                new_body = self.doc.addObject("PartDesign::Body", "Body")
                self.doc.recompute()
                binder = create_shape_binder(
                    self.doc, new_body, self.sketch,
                    list(self._subs) if self._subs else None)
                new_feature = self._clone_feature_to_body(new_body, binder)
                if new_feature is None:
                    raise RuntimeError("no clone for this panel")
                self.doc.recompute()
                if not new_feature.isValid():
                    raise RuntimeError("the new Body feature is invalid")
                # The clone is good: drop the original. The old
                # Body's Tip reverts to the previous feature.
                self.doc.removeObject(old_feature.Name)
                self.doc.recompute()
                self._set_feature(new_feature)  # notifies listeners
                self.body = new_body
                self._feature_body = new_body
                # The move binder belongs to the new feature's
                # history now, not to the panel.
                self._binder = None
                if own_txn:
                    self.doc.commitTransaction()
                return True
            except Exception as exc:  # noqa: BLE001 - warn, keep going
                App.Console.PrintWarning(
                    "Modern guided panel: could not create the "
                    "second Body (%s) — keeping the feature in %s\n"
                    % (exc, old_body.Label))
                try:
                    if own_txn:
                        self.doc.abortTransaction()
                    else:
                        if new_feature is not None:
                            self.doc.removeObject(new_feature.Name)
                        if binder is not None:
                            self.doc.removeObject(binder.Name)
                        if new_body is not None:
                            self.doc.removeObject(new_body.Name)
                except Exception:
                    pass
                return False

        # -- Piece 8: mid-panel Body picker --------------------------
        # Shown only when the target Body is ambiguous (several
        # Bodies, none active — architect SF-5).  The feature object
        # is MOVED between Bodies (identity preserved, SF-4), not
        # deleted and recreated; the panel input belonged to the old
        # Body's solid/sketch, so it is cleared and the user
        # re-picks (a cross-Body sketch re-pick stages the P7
        # ShapeBinder offer as usual).
        def _create_body_picker_section(self):
            """Build the Body picker row; subclasses insert the
            returned container in ``_build_form()`` after the Body
            label.  Visible only when the target is ambiguous at
            panel open; hidden on the edit path (see
            ``_finish_restore``).  Creates ``self.body_picker_combo``
            and ``self.body_picker_row``."""
            container = QtWidgets.QWidget()
            layout = QtWidgets.QHBoxLayout(container)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.addWidget(QtWidgets.QLabel("Target Body:"))
            self.body_picker_combo = QtWidgets.QComboBox()
            self.body_picker_combo.setToolTip(
                "Several Bodies exist and none is active — pick the "
                "Body this feature belongs to. The feature moves to "
                "that Body; the profile/edges are cleared and picked "
                "again.")
            for b in get_bodies(self.doc):
                self.body_picker_combo.addItem(b.Label, b.Name)
            try:
                idx = self.body_picker_combo.findData(self.body.Name)
                if idx >= 0:
                    self.body_picker_combo.setCurrentIndex(idx)
            except Exception:
                pass
            self.body_picker_combo.currentIndexChanged.connect(
                self._on_body_picked)
            layout.addWidget(self.body_picker_combo, 1)
            container.setVisible(
                body_choice_ambiguous(self.doc)
                and not getattr(self, "_is_edit", False))
            self.body_picker_row = container
            return container

        def _refresh_body_picker(self):
            """Hide the Body picker row (Piece 8): it resolves the
            create-path ambiguity only; an edit panel already targets
            the feature's own Body."""
            row = getattr(self, "body_picker_row", None)
            if row is not None:
                try:
                    row.setVisible(False)
                except Exception:
                    pass

        def _on_body_picked(self, index):
            """Body picker combo changed — retarget the feature."""
            if self._applying or self._closed:
                return
            try:
                name = self.body_picker_combo.itemData(index)
            except Exception:
                return
            if not name:
                return
            try:
                new_body = self.doc.getObject(name)
            except Exception:
                new_body = None
            if new_body is None or new_body is self.body:
                return
            if not self._retarget_body(new_body):
                # Retarget failed — put the combo back on the real
                # target without firing again.
                try:
                    combo = self.body_picker_combo
                    combo.blockSignals(True)
                    idx = combo.findData(self.body.Name)
                    if idx >= 0:
                        combo.setCurrentIndex(idx)
                    combo.blockSignals(False)
                except Exception:
                    pass

        def _retarget_body(self, new_body):
            """Move the panel's feature to ``new_body`` (Piece 8).
            Returns True when the target changed.  The feature object
            is moved (``removeObject`` / ``addObject`` — the new
            Body's Tip becomes its BaseFeature, verified headless,
            probe1), so its identity — and the panel's live
            ``panel.feature`` tracking (SF-4) — is preserved.  The
            new target becomes the active Body (the ambiguity is
            resolved).  The panel input is cleared (it belonged to
            the old Body) and the feature re-synced."""
            if new_body is None or new_body is self.body:
                return False
            feature = self.feature
            old_body = self.body
            if feature is None:
                return False
            try:
                old_body.removeObject(feature)
                new_body.addObject(feature)
                self.doc.recompute()
            except Exception as exc:  # noqa: BLE001 - warn, restore
                App.Console.PrintWarning(
                    "Modern guided panel: could not move the feature "
                    "to %s (%s) — keeping it in %s\n"
                    % (new_body.Label, exc, old_body.Label))
                try:
                    old_body.addObject(feature)
                    self.doc.recompute()
                except Exception:
                    pass
                return False
            self.body = new_body
            self._feature_body = new_body
            try:
                self.body_label.setText("Body: %s" % new_body.Label)
            except Exception:
                pass
            try:
                Gui.ActiveDocument.ActiveView.setActiveObject(
                    "Body", new_body)
            except Exception:
                pass
            # Fillet/Chamfer cache their base solid at open — the
            # move changes it to the new Body's Tip.
            if hasattr(self, "_base_obj"):
                try:
                    self._base_obj = feature.BaseFeature
                except Exception:
                    self._base_obj = None
            self._clear_input_for_body_change()
            try:
                self._sync_feature()
            except Exception:
                pass
            self._refresh_status()
            try:
                self.status_label.setText(
                    "Target Body is now %s — pick a profile (the "
                    "previous input belonged to %s)."
                    % (new_body.Label, old_body.Label))
            except Exception:
                pass
            return True

        def _clear_input_for_body_change(self):
            """Clear the panel's input after a Body retarget (Piece
            8): the profile / axis / face / edges belonged to the old
            Body, so they are dropped and the user re-picks.  The
            feature object itself is moved, not recreated.
            Subclasses clear their own extra state after calling
            this (Revolve: axis; Hole: face; Fillet/Chamfer:
            edges/faces)."""
            try:
                self._drop_shape_binder()
            except Exception:
                pass
            self.sketch = None
            self._subs = []
            self._face_profile = None
            self._edit_sketch = None
            try:
                self._update_profile_button()
            except Exception:
                pass
            try:
                self._refresh_region_list()
            except Exception:
                pass
            try:
                self._sync_region_selection()
            except Exception:
                pass

        def _return_to_flow(self, feature):
            """Piece 7: after OK/Cancel, stay in the flow — the
            selection stays on ``feature`` (the new feature, or the
            surviving Tip), the workbench the panel opened from is
            re-asserted, and the timeline strip is refreshed to show
            it. Called AFTER teardown (which resumes selection
            switching), so the selection change is made with
            switching suspended again — selecting the feature
            afterwards would otherwise switch the ribbon to
            PartDesign (probe2: the first canvas click after OK did
            exactly that). Never raises: the close must not fail
            because the return did.
            """
            if Gui is None:
                return
            try:
                suspended = _suspend_selection_switching()
                try:
                    if feature is not None:
                        try:
                            Gui.Selection.clearSelection()
                            Gui.Selection.addSelection(feature)
                        except Exception:
                            pass
                    if self._open_wb:
                        try:
                            Gui.activateWorkbench(self._open_wb)
                        except Exception:
                            pass
                    try:
                        import ModernDisplayTimeline as Timeline
                        Timeline.ensure_timeline_dock()
                        strip = Timeline.timeline_strip()
                        if strip is not None:
                            strip.refresh()
                    except Exception:
                        pass
                finally:
                    _resume_selection_switching(suspended)
            except Exception:
                pass

        # -- P3 region list (shared by every guided panel) ------------
        # The panel lists the profile sketch's closed regions (one row
        # per InternalFaceN, with its area) and lets the user check
        # one, several, or all — in the panel or in the canvas, both
        # ways staying in sync through the 3D-view selection. Open
        # geometry never appears here (sketch_regions only returns
        # closed wires), so a list pick can never fail on an open
        # line. "All regions" selects every region EXPLICITLY (as
        # subs, never the whole sketch), so an open line in the
        # sketch is still ignored — the whole-sketch Pad would fail
        # on it (corpus step 07, S9).
        def _create_region_section(self):
            """Build the region-list section; subclasses insert the
            returned container in ``_build_form()`` after the
            Profiles row. Creates ``self.region_list`` and
            ``self.region_all_btn``; the list is rebuilt by
            ``_refresh_region_list()`` on every profile change (via
            ``_update_profile_button``)."""
            container = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(container)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.addWidget(QtWidgets.QLabel("Regions:"))
            self.region_list = QtWidgets.QListWidget()
            self.region_list.setMaximumHeight(110)
            self.region_list.setToolTip(
                "Closed regions of the profile sketch. Check one, "
                "several, or all — open geometry never appears here, "
                "so picking a region can never fail on an open line.")
            self.region_list.itemChanged.connect(
                self._on_region_item_changed)
            layout.addWidget(self.region_list)
            row = QtWidgets.QHBoxLayout()
            self.region_all_btn = QtWidgets.QPushButton("All regions")
            self.region_all_btn.setToolTip(
                "Select every closed region (as explicit regions, so "
                "an open line in the sketch is still ignored).")
            self.region_all_btn.clicked.connect(self._on_region_all)
            row.addWidget(self.region_all_btn)
            row.addStretch(1)
            layout.addLayout(row)
            return container

        def _refresh_region_list(self):
            """Rebuild the region list from the profile sketch."""
            region_list = getattr(self, "region_list", None)
            if region_list is None:
                return
            all_btn = getattr(self, "region_all_btn", None)
            try:
                region_list.blockSignals(True)
                region_list.clear()
                if self._face_profile is not None:
                    # F2: the profile is a solid face — show it, not
                    # the sketch's regions. Not checkable: a face
                    # profile is one face, picked or not.
                    target, sub = self._face_profile
                    try:
                        face = target.getSubObject(sub)
                        area = face.Area if face is not None else 0.0
                    except Exception:
                        area = 0.0
                    item = QtWidgets.QListWidgetItem(
                        "Face %s — %.1f mm²" % (sub, area))
                    item.setFlags(QtCore.Qt.NoItemFlags)
                    region_list.addItem(item)
                    if all_btn is not None:
                        all_btn.setEnabled(False)
                    return
                if self.sketch is None:
                    item = QtWidgets.QListWidgetItem(
                        "No sketch selected — click a region in the "
                        "canvas or a sketch in the tree.")
                    item.setFlags(QtCore.Qt.NoItemFlags)
                    region_list.addItem(item)
                    if all_btn is not None:
                        all_btn.setEnabled(False)
                    return
                regions = sketch_regions(self.sketch)
                if not regions:
                    item = QtWidgets.QListWidgetItem(
                        "No closed regions in this sketch — draw a "
                        "closed profile (Edit sketch…).")
                    item.setFlags(QtCore.Qt.NoItemFlags)
                    region_list.addItem(item)
                    if all_btn is not None:
                        all_btn.setEnabled(False)
                    return
                # Whole-sketch mode (subs empty) covers every region,
                # so every row shows checked; toggling one narrows
                # the profile to explicit subs (see
                # _on_region_item_changed).
                whole = not self._subs
                for name, area in regions:
                    try:
                        num = int(name[len("InternalFace"):])
                    except Exception:
                        num = name
                    item = QtWidgets.QListWidgetItem(
                        "Region %s — %.1f mm²" % (num, area))
                    item.setData(QtCore.Qt.UserRole, name)
                    item.setFlags(item.flags()
                                  | QtCore.Qt.ItemIsUserCheckable)
                    item.setCheckState(
                        QtCore.Qt.Checked
                        if (whole or name in self._subs)
                        else QtCore.Qt.Unchecked)
                    region_list.addItem(item)
                if all_btn is not None:
                    all_btn.setEnabled(True)
            finally:
                region_list.blockSignals(False)

        def _on_region_item_changed(self, item):
            """A region row was checked/unchecked in the panel list."""
            if self._applying or self._closed:
                return
            if self.sketch is None:
                return
            try:
                sub = item.data(QtCore.Qt.UserRole)
            except Exception:
                return
            if not isinstance(sub, str) or not sub.startswith(
                    "InternalFace"):
                return
            checked = item.checkState() == QtCore.Qt.Checked
            regions = [name for name, _area in
                       sketch_regions(self.sketch)]
            if sub not in regions:
                return
            if checked:
                if self._subs and sub not in self._subs:
                    self._subs.append(sub)
                # Whole-sketch mode already includes every region;
                # a check there is a no-op.
            else:
                if self._subs:
                    if sub in self._subs:
                        self._subs.remove(sub)
                    if not self._subs:
                        # Last region unchecked: no profile left.
                        self.sketch = None
                else:
                    # Whole-sketch mode: unchecking one region
                    # narrows the profile to every region except it.
                    self._subs = [name for name in regions
                                  if name != sub]
            self._set_pick_row("profile")
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            # Revolve shows sketch H/V axes once a profile sketch
            # exists; a list pick that drops the sketch must refresh
            # that list too. Extrude has no axis combo.
            if hasattr(self, "_refresh_axis_combo"):
                self._refresh_axis_combo()
            self._update_ok_button()
            self._refresh_status()

        def _on_region_all(self):
            """Select every closed region, explicitly (never the whole
            sketch — see the section header)."""
            if self._applying or self._closed or self.sketch is None:
                return
            regions = [name for name, _area in
                       sketch_regions(self.sketch)]
            if not regions:
                return
            self._subs = list(regions)
            self._set_pick_row("profile")
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            if hasattr(self, "_refresh_axis_combo"):
                self._refresh_axis_combo()
            self._update_ok_button()
            self._refresh_status()

        def _sync_region_selection(self):
            """Mirror the panel profile into the 3D-view selection, so
            a region picked in the list highlights in the canvas
            exactly like a canvas click (and Clear clears the
            highlight). The observer echo is suppressed with
            ``_applying`` — the subclass pick handlers return early
            on it — and selection notifications are synchronous, so
            the guard covers the whole call."""
            if Gui is None:
                return
            self._applying = True
            try:
                try:
                    Gui.Selection.clearSelection()
                except Exception:
                    pass
                if self.sketch is not None:
                    try:
                        if self._subs:
                            for sub in self._subs:
                                Gui.Selection.addSelection(self.sketch,
                                                         sub)
                        else:
                            Gui.Selection.addSelection(self.sketch)
                    except Exception:
                        pass
                if self._face_profile is not None:
                    # F2: highlight the profiled face the same way a
                    # picked region is highlighted.
                    try:
                        Gui.Selection.addSelection(
                            self._face_profile[0], self._face_profile[1])
                    except Exception:
                        pass
            finally:
                self._applying = False

        # -- P4 gap section (shared by every guided panel) ------------
        # When the chosen profile is a whole sketch with an open wire,
        # the panel says WHERE: the open ends are named (sketch-plane
        # coordinates + which geometry endpoint each one is) and marked
        # in the 3D view with yellow PLUS markers (the stock Validate
        # dialog's showPoints mechanism, in Python via pivy, on the
        # sketch view-provider root), and two one-click fixes are
        # offered — "Add coincidences" (Validate-sketch logic, scoped
        # to the gap) and "Mark open lines construction".  The section
        # is only present while a gap blocks the profile: with regions
        # picked the profile is closed by construction, and with no
        # sketch there is no gap to name.  Both fixes keep the profile
        # picked — no re-selection — and OK stays greyed until the
        # profile is closable (the shared _is_valid already requires
        # a fully closed whole-sketch profile).
        def _create_gap_section(self):
            """Build the gap section; subclasses insert the returned
            container in ``_build_form()`` after the region list.
            Creates ``self.gap_section``, ``self.gap_label``,
            ``self.gap_coinc_btn`` and ``self.gap_constr_btn``; the
            section is shown/hidden by ``_refresh_gap_section()`` on
            every profile change (via ``_update_profile_button``)."""
            container = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(container)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.addWidget(QtWidgets.QLabel("Gap:"))
            self.gap_label = QtWidgets.QLabel()
            self.gap_label.setWordWrap(True)
            layout.addWidget(self.gap_label)
            row = QtWidgets.QHBoxLayout()
            self.gap_coinc_btn = QtWidgets.QPushButton("Add coincidences")
            self.gap_coinc_btn.setToolTip(
                "Close the gap the Validate-sketch way: add coincident "
                "constraints on the open endpoints (only ends within "
                "0.0001 mm count).")
            self.gap_coinc_btn.clicked.connect(self._on_gap_coincidences)
            row.addWidget(self.gap_coinc_btn)
            self.gap_constr_btn = QtWidgets.QPushButton(
                "Mark open lines construction")
            self.gap_constr_btn.setToolTip(
                "Turn the open lines into construction geometry, so "
                "the profile closes on the closed wire that is left.")
            self.gap_constr_btn.clicked.connect(self._on_gap_construction)
            row.addWidget(self.gap_constr_btn)
            row.addStretch(1)
            layout.addLayout(row)
            self.gap_section = container
            return container

        def _gap_end_label(self, geo_id, pos_id):
            """'line 3 end' — the geometry kind + index + which end."""
            kind = "geometry"
            try:
                type_id = self.sketch.Geometry[geo_id].TypeId
                kind = {"Part::GeomLineSegment": "line",
                        "Part::GeomArcOfCircle": "arc",
                        "Part::GeomCircle": "circle",
                        "Part::GeomEllipse": "ellipse",
                        "Part::GeomBSplineCurve": "spline",
                        }.get(type_id, "geometry")
            except Exception:
                pass
            return "%s %d %s" % (kind, geo_id,
                                 "start" if pos_id == 1 else "end")

        def _gap_state(self):
            """(points, ends, nearest) while the current profile is
            an open whole-sketch profile, else None.  points are (x,
            y) sketch-plane pairs, ends are (geoId, posId), nearest
            is the closest open-end distance in mm (None when fewer
            than two open ends exist)."""
            if self.sketch is None or self._subs:
                return None
            if sketch_fully_closed(self.sketch):
                return None
            return (open_endpoints(self.sketch),
                    open_gap_endpoints(self.sketch),
                    nearest_gap_distance(self.sketch))

        def _refresh_gap_section(self):
            """Show/hide the gap section + markers with the gap
            state; the label names every open end and how wide the
            gap is, so the user can tell at a glance whether Add
            coincidences can snap it."""
            section = getattr(self, "gap_section", None)
            if section is None:
                return
            state = self._gap_state()
            if state is None:
                section.setVisible(False)
                self._remove_gap_markers()
                return
            points, ends, nearest = state
            if points:
                end_labels = []
                for (x, y), (gid, pos) in zip(points, ends):
                    end_labels.append("(%.3f, %.3f) — %s"
                                      % (x, y,
                                         self._gap_end_label(gid, pos)))
                text = ("Gap: %d open end%s — %s."
                        % (len(points), "s" if len(points) != 1 else "",
                           "; ".join(end_labels)))
            else:
                text = ("Gap: the sketch has an open wire, but no free "
                        "end was found — draw the missing side, or mark "
                        "the open lines construction.")
            if nearest is None:
                text += (" One open end — nothing to coincide with; "
                         "mark the open line construction, or draw the "
                         "missing side.")
            elif nearest <= 1e-4:
                text += (" Nearest ends %.4f mm apart — Add coincidences "
                         "can close this gap." % nearest)
            else:
                text += (" Nearest ends %.3f mm apart — wider than the "
                         "0.0001 mm snap tolerance, so Add coincidences "
                         "cannot close it; drag the ends together, or "
                         "mark the open lines construction." % nearest)
            try:
                self.gap_label.setText(text)
            except Exception:
                pass
            section.setVisible(True)
            self._sync_gap_markers()

        def _sync_gap_markers(self):
            """Yellow PLUS markers at the open ends, on the sketch
            view-provider root (stock Validate's showPoints, in
            Python via pivy).  Rebuilt only when the gap points
            moved; removed when the gap closes."""
            if Gui is None:
                return
            if self.sketch is None:
                self._remove_gap_markers()
                return
            try:
                points = open_gap_points(self.sketch)
            except Exception:
                points = []
            if not points:
                self._remove_gap_markers()
                return
            key = [(round(p.x, 6), round(p.y, 6), round(p.z, 6))
                   for p in points]
            if (key == self._gap_marker_points
                    and self._gap_marker_sketch is self.sketch
                    and self._gap_marker_node is not None):
                return
            self._remove_gap_markers()
            coin = _coin_module()
            if coin is None:
                return
            try:
                root = self.sketch.ViewObject.RootNode
                if root is None:
                    return
            except Exception:
                return
            try:
                group = coin.SoGroup()
                style = coin.SoDrawStyle()
                style.pointSize = 6
                group.addChild(style)
                sep = coin.SoSeparator()
                basecol = coin.SoBaseColor()
                basecol.rgb.setValue(1.0, 0.5, 0.0)
                coords = coin.SoCoordinate3()
                coords.point.setValues(
                    [(float(p.x), float(p.y), float(p.z))
                     for p in points])
                pointset = coin.SoPointSet()
                sep.addChild(basecol)
                sep.addChild(coords)
                sep.addChild(pointset)
                markcol = coin.SoBaseColor()
                markcol.rgb.setValue(1.0, 1.0, 0.0)
                marker = coin.SoMarkerSet()
                try:
                    marker.markerIndex = coin.SoMarkerSet.PLUS_9_9
                except Exception:
                    pass
                sep.addChild(markcol)
                sep.addChild(marker)
                group.addChild(sep)
                root.addChild(group)
                self._gap_marker_node = group
                self._gap_marker_sketch = self.sketch
                self._gap_marker_points = key
            except Exception:
                self._gap_marker_node = None
                self._gap_marker_sketch = None
                self._gap_marker_points = None

        def _remove_gap_markers(self):
            node = getattr(self, "_gap_marker_node", None)
            sk = getattr(self, "_gap_marker_sketch", None)
            self._gap_marker_node = None
            self._gap_marker_sketch = None
            self._gap_marker_points = None
            if node is None or sk is None:
                return
            try:
                root = sk.ViewObject.RootNode
                if root is not None:
                    root.removeChild(node)
            except Exception:
                pass

        def _on_gap_coincidences(self):
            """One click: close the gap with coincident constraints
            on the open endpoints (Validate-sketch logic)."""
            if self._applying or self._closed or self.sketch is None:
                return
            added, _found = close_gaps_by_coincidence(self.sketch)
            self._sync_feature()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()
            if added:
                self.status_label.setText(
                    "Added %d coincident constraint%s — the gap is "
                    "closed and the profile validates now."
                    % (added, "s" if added != 1 else ""))
            elif _found:
                # F4: coincident pairs existed but the constraints
                # could not be added — say so instead of claiming
                # the ends are too far apart.
                self.status_label.setText(
                    "Could not add the %d coincident constraint%s — "
                    "the gap is still open; edit the sketch "
                    "directly." % (_found, "s" if _found != 1 else ""))
            else:
                nearest = nearest_gap_distance(self.sketch)
                if nearest is None:
                    self.status_label.setText(
                        "No coincident ends at the gap — the open end "
                        "has nothing to coincide with. Draw the "
                        "missing side, or mark the open lines "
                        "construction.")
                else:
                    self.status_label.setText(
                        "No coincident ends within 0.0001 mm — the "
                        "nearest open ends are %.3f mm apart. Drag "
                        "them together in the sketch, or mark the open "
                        "lines construction." % nearest)

        def _on_gap_construction(self):
            """One click: mark the open lines construction, so the
            profile closes on the closed wire that is left."""
            if self._applying or self._closed or self.sketch is None:
                return
            marked = mark_open_geometry_construction(self.sketch)
            self._sync_feature()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()
            if marked:
                if sketch_regions(self.sketch):
                    self.status_label.setText(
                        "Marked %d open line%s construction — the "
                        "profile closes on the closed wire that is "
                        "left." % (len(marked),
                                  "s" if len(marked) != 1 else ""))
                else:
                    self.status_label.setText(
                        "Marked %d open line%s construction — no closed "
                        "profile is left; draw a closed profile (Edit "
                        "sketch…)."
                        % (len(marked), "s" if len(marked) != 1 else ""))
            elif open_gap_geometries(self.sketch):
                # F4: open lines remain but none were marked — say
                # so instead of claiming there are no open lines.
                self.status_label.setText(
                    "Could not mark the open lines construction — "
                    "the gap is still open; edit the sketch "
                    "directly.")
            else:
                self.status_label.setText(
                    "No open lines to mark construction.")

        def _refresh_profile_section(self):
            self._applying = True
            try:
                self._plane_entries = [
                    (label, (obj, "")) for label, obj in
                    origin_planes(self.body)]
                self._plane_entries += planar_faces(
                    self.body, self.feature)
                # F3: the canvas face pick is a plane source too —
                # support None marks the sentinel entry; New sketch
                # arms the canvas pick instead of creating a sketch.
                self._plane_entries.append(
                    ("Pick a face in the canvas…", None))
                self.plane_combo.clear()
                for label, _support in self._plane_entries:
                    self.plane_combo.addItem(label)
                self.edit_sketch_btn.setEnabled(
                    self._edit_sketch is not None)
            finally:
                self._applying = False

        def _on_new_sketch(self):
            if not self._plane_entries:
                self.status_label.setText(
                    "No plane is available to sketch on — the Body "
                    "has no origin. This should not happen; report it.")
                return
            label, support = self._plane_entries[
                self.plane_combo.currentIndex()]
            # Commit the feature transaction first so the new sketch is
            # NOT part of it and survives a later Cancel (base helper;
            # refused on the P8 edit path — see GuidedPanelBase).
            # Piece 9, edit path: the same SF-4 guard as the leave —
            # creating the sketch opens a transaction, which would
            # implicitly COMMIT the edit session (FreeCAD transactions
            # do not nest, probe1), so a flip in this session must
            # refuse here too. Otherwise the commit is explicit, and
            # the leave that follows opens a fresh edit session on
            # return (the sketch round-trip is a commit point).
            if getattr(self, "_is_edit", False):
                if self._edit_session_replaced_feature():
                    self.status_label.setText(
                        "Cannot create a sketch — the feature was "
                        "replaced (%s → %s) in this edit session. OK "
                        "or Cancel first, then create the sketch."
                        % (self._edit_original_feature_name,
                           self.feature.Name))
                    return
                if self._txn_open:
                    try:
                        self.doc.commitTransaction()
                    except Exception:
                        pass
                    self._txn_open = False
                    self._feature_committed = True
            else:
                self._commit_feature_transaction()
            if support is None:
                # F3: "Pick a face in the canvas…" — arm the canvas
                # pick instead of creating a sketch now. The feature
                # transaction is already committed above, so the
                # sketch created on the picked face is not part of it.
                self._arm_plane_face_pick()
                return
            try:
                self.doc.openTransaction("Modern New Sketch")
                sk = create_sketch(self.doc, self.body, support)
                self.doc.commitTransaction()
            except Exception as exc:  # noqa: BLE001 - report inline
                try:
                    self.doc.abortTransaction()
                except Exception:
                    pass
                self.status_label.setText(
                    "Could not create the sketch on %s: %s"
                    % (label, exc))
                return
            self._edit_sketch = sk
            try:
                if hasattr(sk, "ViewObject") and sk.ViewObject is not None:
                    sk.ViewObject.Visibility = True
            except Exception:
                pass
            # Piece 5: the new sketch IS the profile, and sketch edit
            # opens at once — closing the sketch returns to this panel
            # with the sketch already the profile (no re-selection).
            self.sketch = sk
            self._subs = []
            if not self._leave_for_sketch_edit(sk):
                # The leave was refused (the P8 edit path) — the panel
                # stays open with the sketch created but unedited.
                self._refresh_profile_section()
                self.status_label.setText(
                    "Sketch created on %s — press “Edit sketch…” to "
                    "draw it." % label)
                self._refresh_status()

        # -- F3: canvas face pick for the new sketch's plane --------
        def _plane_entry_is_canvas_pick(self):
            """True when the plane combo's current entry is the canvas
            face-pick sentinel (support None)."""
            try:
                idx = self.plane_combo.currentIndex()
                if idx < 0 or idx >= len(self._plane_entries):
                    return False
                return self._plane_entries[idx][1] is None
            except Exception:
                return False

        def _arm_plane_face_pick(self):
            """Arm the canvas face pick for the new sketch's plane.

            The solid must be visible and clickable: the plane row
            (hide_solid=False) suspends the profile row's hide policy
            and the observer's hide-row face routing, so a face click
            reaches this panel as a face. With no base solid yet the
            pick is refused inline with the reason and nothing arms.
            """
            base = _plane_base_feature(self.body, self.feature)
            if (base is None or getattr(base, "Shape", None) is None
                    or base.Shape.isNull()):
                self.status_label.setText(
                    "No solid face to pick yet — build a solid first, "
                    "then pick a face for the new sketch.")
                return
            self._plane_pick_armed = True
            self._plane_pick_prev_row = self._current_pick_row
            self._register_pick_row("plane", hide_solid=False)
            self._set_pick_row("plane")
            self.status_label.setText(
                "Click a flat solid face in the canvas for the new "
                "sketch.")

        def _disarm_plane_pick(self):
            """Leave the canvas face-pick mode; the previous pick row
            resumes (the profile row's hide policy returns)."""
            self._plane_pick_armed = False
            try:
                prev = self._plane_pick_prev_row
                if prev in self._pick_rows:
                    self._set_pick_row(prev)
            except Exception:
                pass
            self._plane_pick_prev_row = None

        def _try_plane_pick(self, target, sub):
            """Consume a canvas pick while the plane face-pick is
            armed (F3).

            Returns True when the pick was handled: a planar face of
            this Body creates the sketch attached FlatFace to it and
            the panel leaves for sketch edit, exactly as the combo
            path does; any other pick is refused inline with the
            reason and the pick stays armed. Returns False when the
            plane pick is not armed, or the combo moved off the
            canvas entry while armed (disarms, and the pick falls
            through to normal handling).
            """
            if not getattr(self, "_plane_pick_armed", False):
                return False
            if not self._plane_entry_is_canvas_pick():
                self._disarm_plane_pick()
                return False
            sub = sub if isinstance(sub, str) else ""
            if (target is None
                    or not target.isDerivedFrom("Part::Feature")
                    or not sub.startswith("Face")):
                self.status_label.setText(
                    "Click a solid face in the canvas for the new "
                    "sketch.")
                return True
            if not self.body.hasObject(target):
                self.status_label.setText(
                    "That face belongs to another Body — pick a face "
                    "of this Body for the new sketch.")
                return True
            try:
                face = target.getSubObject(sub)
            except Exception:
                face = None
            if face is None or getattr(
                    getattr(face, "Surface", None),
                    "TypeId", "") != "Part::GeomPlane":
                self.status_label.setText(
                    "That face is not flat — pick a flat face for "
                    "the sketch.")
                return True
            # Planar face of this Body: create the sketch on it and
            # leave for sketch edit, exactly as the combo path does.
            self._disarm_plane_pick()
            label = "Face %s of %s" % (sub, target.Label)
            try:
                self.doc.openTransaction("Modern New Sketch")
                sk = create_sketch(self.doc, self.body, (target, sub))
                self.doc.commitTransaction()
            except Exception as exc:  # noqa: BLE001 - report inline
                try:
                    self.doc.abortTransaction()
                except Exception:
                    pass
                self.status_label.setText(
                    "Could not create the sketch on %s: %s"
                    % (label, exc))
                return True
            self._edit_sketch = sk
            try:
                if hasattr(sk, "ViewObject") and sk.ViewObject is not None:
                    sk.ViewObject.Visibility = True
            except Exception:
                pass
            self.sketch = sk
            self._subs = []
            if not self._leave_for_sketch_edit(sk):
                self._refresh_profile_section()
                self.status_label.setText(
                    "Sketch created on %s — press “Edit sketch…” to "
                    "draw it." % label)
                self._refresh_status()
            return True

        def _on_edit_sketch(self):
            sk = self._edit_sketch or self.sketch
            if sk is None:
                return
            # Piece 5: leave for sketch edit; closing the sketch
            # returns straight to this panel with the (edited) sketch
            # already the profile — no re-running the command, no
            # re-selection.  The feature was committed on leaving and
            # the restored panel drives the same object.
            self._leave_for_sketch_edit(sk)

        # -- Piece 5: sketch round-trip (snapshot / leave / restore) ---
        # The panel MUST be torn down before setEdit: calling setEdit
        # while a guided panel is open blocks indefinitely (measured
        # Dec 5, probe_p5a — the call never returns; the P1
        # teardown-first path works).  So the return re-creates the
        # panel from a snapshot (below) and re-opens it via the
        # module-level QTimer watcher (see _SketchReturnWatcher).
        # The FEATURE OBJECT is never snapshotted — it survives the
        # round-trip (committed before leaving) and the restored panel
        # drives the SAME object (architect SF-4 identity contract:
        # no delete-recreate churn).
        def _snapshot_state(self):
            """Serialisable snapshot of the panel's state, taken when
            leaving for sketch edit so the panel can be re-created
            with its state restored on return.  Subclasses add their
            params via ``_snapshot_params``."""
            try:
                wb = Gui.activeWorkbench()
                wb_name = (wb.name() if callable(getattr(wb, "name", None))
                           else str(wb))
            except Exception:
                wb_name = None
            return {
                "panel": self._panel_kind,
                "command": self._command_name,
                "wb": wb_name,
                "doc": self.doc.Name,
                "body": self.body.Name,
                "feature": (self.feature.Name
                            if self.feature is not None else None),
                "sketch": (self.sketch.Name
                           if self.sketch is not None else None),
                "subs": list(self._subs),
                "binder": (self._binder.Name
                           if self._binder is not None else None),
                "operation": self.operation_combo.currentText(),
                "recompute": bool(self.recompute_check.isChecked()),
                "params": self._snapshot_params(),
            }

        def _snapshot_params(self):
            """Subclass hook: the panel's own params as a dict."""
            return {}

        def _restore_state(self, state):
            """Apply a snapshot from ``_snapshot_state`` to this panel
            (freshly constructed on the same feature object).  The
            base applies the shared keys; subclasses apply their
            params via ``_restore_params``; the base then finishes
            (profile highlight, pick visibility, feature sync,
            status).  All widget writes run under ``_applying`` so no
            half-restored change handler fires mid-restore."""
            self._applying = True
            try:
                if state.get("sketch"):
                    try:
                        self.sketch = self.doc.getObject(state["sketch"])
                    except Exception:
                        self.sketch = None
                else:
                    self.sketch = None
                self._subs = list(state.get("subs") or [])
                self._edit_sketch = self.sketch
                # Piece 7: re-attach the ShapeBinder by name (the
                # binder object survives the round-trip like the
                # feature does), and return to the flow from the
                # workbench the panel left — not the one active at
                # construction (sketch edit leaves it in Sketcher).
                if state.get("binder"):
                    try:
                        self._binder = self.doc.getObject(
                            state["binder"])
                    except Exception:
                        self._binder = None
                else:
                    self._binder = None
                if state.get("wb"):
                    self._open_wb = state["wb"]
                try:
                    idx = self.operation_combo.findText(
                        state.get("operation") or "Automatic")
                    if idx >= 0:
                        self.operation_combo.setCurrentIndex(idx)
                except Exception:
                    pass
                try:
                    self.recompute_check.setChecked(
                        bool(state.get("recompute", True)))
                except Exception:
                    pass
                self._restore_params(state.get("params") or {})
            finally:
                self._applying = False
            # Piece 9: the return notes that the pre-sketch edits are
            # committed (edit path only — see _leave_for_sketch_edit).
            self._edit_round_trip_note = bool(
                state.get("edit_round_trip"))
            self._finish_restore()

        def _restore_params(self, params):
            """Subclass hook: apply the ``params`` dict from a snapshot."""
            pass

        def _finish_restore(self):
            """Finish a state restore: profile UI + highlight, pick
            visibility, feature sync, status, param focus."""
            self._update_profile_button()
            # Piece 8: an edit panel targets the feature's own Body —
            # the picker (which resolves the create-path ambiguity)
            # is hidden on the edit path.
            if getattr(self, "_is_edit", False):
                self._refresh_body_picker()
            if hasattr(self, "_refresh_axis_combo"):
                self._refresh_axis_combo()
            # The profile is picked, so the solid returns (it was
            # hidden while picking, before the sketch round-trip).
            self._restore_hidden_for_pick()
            self._sync_region_selection()
            self._sync_feature()
            self._refresh_status()
            if (getattr(self, "_edit_round_trip_note", False)
                    and self._profile_broken_reason() is None):
                # Piece 9: one-time note on the returned edit panel —
                # the pre-sketch edits are committed, so Cancel
                # restores to the sketch-entry state, not the pre-edit
                # state.  Not appended when the profile is broken: the
                # breakage message outranks it.
                try:
                    self.status_label.setText(
                        self.status_label.text()
                        + " Note: edits made before the sketch "
                        "round-trip are already committed.")
                except Exception:
                    pass
                self._edit_round_trip_note = False
            if self._is_valid():
                self._focus_param_field()

        def _focus_param_field(self):
            """Subclass hook: focus the param field once the restored
            panel is valid (P1 QA SF-4: typing goes straight there)."""
            pass

        def _post_show_refresh(self):
            """After showDialog: the task view has built the buttons
            (grey OK) and the panel is visible — so the param focus
            set during restore, which a not-yet-shown widget drops,
            is (re-)applied here (P5 gate: the Length field had no
            focus after the return).  The focus itself goes through a
            short delay: a singleShot(0) can still fire before the
            widget is shown, and setFocus on a hidden widget is a
            no-op; 100 ms later the dialog is up."""
            if self._closed:
                return
            self._update_ok_button()
            try:
                QtCore.QTimer.singleShot(100, self._refocus_param_field)
            except Exception:
                pass

        def _refocus_param_field(self):
            if self._closed:
                return
            if self._is_valid():
                self._focus_param_field()

        def _leave_for_sketch_edit(self, sk):
            """Leave the panel for sketch edit (Piece 5) and arm the
            return: on sketch-edit close the panel is re-created on
            the SAME feature object with its state restored.

            Returns False when the leave is refused — the panel stays
            open.  Piece 9 resolves the P8 limitation ("Edit sketch…"
            from an edit panel was refused by the SF-4 guard): the
            leave is now ALLOWED on the edit path, but only while the
            feature has NOT been replaced during this session.  A
            leave commits the edit session so far — the sketch
            round-trip is a commit point, as on the create path — and
            the return opens a FRESH edit session, so Cancel after
            returning restores to the sketch-entry state, not the
            pre-edit state.  A leave after a Pad <-> Pocket flip is
            refused inline instead: committing then would make the
            original feature unrecoverable (architect SF-4), so the
            user OKs or Cancels first and edits the sketch from the
            browser/timeline.
            """
            if sk is None:
                return False
            if getattr(self, "_is_edit", False):
                if self._edit_session_replaced_feature():
                    self.status_label.setText(
                        "Cannot open the sketch — the feature was "
                        "replaced (%s → %s) in this edit session. OK "
                        "or Cancel first, then edit the sketch from "
                        "the browser or timeline."
                        % (self._edit_original_feature_name,
                           self.feature.Name))
                    return False
                # Guarded commit of the session so far (the generic
                # helper refuses on the edit path by design — this
                # commit is the guarded one).  The snapshot carries
                # "edit" so the return opens a fresh edit session.
                if self._txn_open:
                    try:
                        self.doc.commitTransaction()
                    except Exception:
                        pass
                    self._txn_open = False
                    self._feature_committed = True
                snapshot = self._snapshot_state()
                snapshot["edit"] = True
                snapshot["edit_round_trip"] = True
            else:
                if not self._commit_feature_transaction():
                    self.status_label.setText(
                        "Cannot open the sketch from here — the feature "
                        "must stay uncommitted on this path. Close the "
                        "panel first.")
                    return False
                snapshot = self._snapshot_state()
            _arm_sketch_return(snapshot)
            self._leaving_for_sketch = True
            # closeDialog() does NOT call reject() (P1, verified live):
            # tear down explicitly here, or this panel's selection
            # observer stays registered with deleted widgets and
            # throws on every later canvas click.
            self._teardown(restore_hidden=True)
            try:
                Gui.Control.closeDialog()
            except Exception:
                pass
            try:
                Gui.ActiveDocument.setEdit(sk.Name)
            except Exception as exc:  # noqa: BLE001 - report, don't crash
                App.Console.PrintWarning(
                    "%s: could not open sketch edit (%s)\n"
                    % (self._command_name, exc))
                _disarm_sketch_return()
                return False
            return True

        # -- shared TaskDialog protocol + preview -----------------------
        def getStandardButtons(self):
            return (QtWidgets.QDialogButtonBox.Ok
                    | QtWidgets.QDialogButtonBox.Cancel)

        def isAllowedAlterDocument(self):
            return True

        def _on_params_changed(self, _value=None):
            if self._applying:
                return
            self._sync_feature()
            self._update_ok_button()
            self._refresh_status()

        def _apply_preview_color(self):
            """RED translucent = Cut, solid colour = Join / New Body
            (recording §4 C-4).  The preview node is translucent by
            stock design (defaultTransparency 0.8); the colour is the
            signal, set through the ViewProviderPreviewExtension's
            PreviewColor property."""
            if self.feature is None:
                return
            try:
                vobj = self.feature.ViewObject
                if vobj is None:
                    return
                op, _auto = self._resolved_operation()
                if op == "Cut" and self.sketch is not None:
                    vobj.PreviewColor = (1.0, 0.0, 0.0)
                else:
                    try:
                        vobj.PreviewColor = tuple(vobj.ShapeColor)[:3]
                    except Exception:
                        vobj.PreviewColor = (0.8, 0.8, 0.8)
            except Exception:
                pass

        # -- teardown / OK / Cancel -------------------------------------
        def _teardown(self, restore_hidden=True):
            if self._torn_down:
                return
            self._torn_down = True
            self._closed = True
            try:
                Gui.Selection.removeObserver(self._observer)
            except Exception:
                pass
            # F1: stop the re-affirm timer, and restore the sketch
            # visibility the panel found at open — Cancel (and any
            # external close) leaves the model as the user left it.
            # On OK the caller hides the profile sketches itself
            # after this returns (see accept()).
            self._stop_solid_reaffirm_timer()
            self._restore_sketch_visibility_snapshot()
            # Piece 4: gap markers live on the sketch root, not in
            # the document — remove them on every close path.
            self._remove_gap_markers()
            _resume_selection_switching(self._switching_suspended)
            # Always un-force a shown solid: after OK the base stays
            # hidden behind the new Tip; after Cancel the Tip revert
            # re-shows it. (Hidden-restore is gated on restore_hidden
            # as before.)
            self._restore_shown_for_pick()
            if restore_hidden:
                self._restore_hidden_for_pick()
            if self.feature is not None:
                try:
                    self.feature.ViewObject.showPreview(False)
                except Exception:
                    pass
            global _active_panel
            if _active_panel is self:
                _active_panel = None

        def accept(self):
            if self._closed:
                return False
            if not self._is_valid():
                self._refresh_status()
                return False
            # Piece 9: a profile link broken by a sketch edit refuses
            # OK too. With live preview off the feature has not
            # recomputed yet, so this pre-sync check may not see the
            # break — but accept() recomputes below and the
            # post-recompute validity check refuses with the reason
            # inline instead. Either way the dialog stays open and
            # the broken link is never committed.
            if self._profile_broken_reason() is not None:
                self._refresh_status()
                return False
            # F4 (D6): a commit-path write failed loudly — the dialog
            # stays open with the reason instead of committing a
            # feature whose settings never applied.
            if getattr(self, "_apply_error", None) is not None:
                self._refresh_status()
                return False
            self._sync_feature()
            # F4: the accept-time sync itself may have failed loudly
            # (a param change since the last live sync) — refuse
            # before the recompute/commit below.
            if getattr(self, "_apply_error", None) is not None:
                self._refresh_status()
                return False
            try:
                self.doc.recompute()
            except Exception:
                pass
            if self.feature is None or not self.feature.isValid():
                self._refresh_status()
                return False
            # Piece 7: New Body as a second Body object, when the
            # user asked for it and the operation is New Body. A
            # failed move keeps the feature in this Body (the move
            # reports inline) and the OK proceeds.
            if (self._new_body_requested()
                    and self._resolved_operation()[0] == "NewBody"):
                if not self._move_feature_to_new_body():
                    try:
                        self.status_label.setText(
                            "Could not create the second Body — the "
                            "feature stays in %s." % self.body.Label)
                    except Exception:
                        pass
                try:
                    self.doc.recompute()
                except Exception:
                    pass
                if self.feature is None or not self.feature.isValid():
                    self._refresh_status()
                    return False
            if self._txn_open:
                try:
                    self.doc.commitTransaction()
                except Exception:
                    pass
                self._txn_open = False
            # Select the feature BEFORE teardown: teardown resumes the
            # piece-(c) selection switching, and selecting the feature
            # afterwards would switch the workbench to PartDesign.
            try:
                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(self.feature)
            except Exception:
                pass
            # On OK the previous solid stays hidden behind the new Tip,
            # which is normal PartDesign display — do not restore it.
            self._teardown(restore_hidden=False)
            # F1: the committed feature owns its profile — hide the
            # profile sketches so the next panel's face clicks land
            # on the solid, not on the sketch (R-1). Teardown first
            # restored the open-time snapshot; the commit-hide runs
            # after it so it is not undone.
            self._hide_profile_sketches_after_commit()
            # Piece 7: stay in the flow — selection on the new
            # feature, opening workbench re-asserted, strip refreshed.
            self._return_to_flow(self.feature)
            return True

        def reject(self):
            if self._torn_down:
                # Already torn down (e.g. left for sketch edit) — the
                # feature was committed and must stay.
                return True
            if self._leaving_for_sketch:
                # The panel was closed to enter sketch edit; the feature
                # was already committed and must stay.
                self._teardown(restore_hidden=True)
                return True
            self._teardown(restore_hidden=True)
            if self._txn_open:
                try:
                    self.doc.abortTransaction()
                except Exception:
                    pass
                self._txn_open = False
            elif self._feature_committed and self.feature is not None:
                # Transaction was committed when a sketch was created
                # mid-panel; remove only this panel's own feature.
                try:
                    if self.doc.getObject(self.feature.Name) is not None:
                        self.doc.removeObject(self.feature.Name)
                    self.doc.recompute()
                except Exception:
                    pass
                # Piece 7: a binder created mid-panel was committed
                # too — remove it, or it lingers with no consumer.
                self._drop_shape_binder()
            # F1: _teardown() already restored the sketch
            # visibility snapshot, so Cancel leaves the model exactly
            # as the user left it.
            # Piece 7: stay in the flow — selection on the Tip that
            # survived, opening workbench re-asserted, strip refreshed.
            try:
                tip = (self.body.Tip if self.body is not None else None)
            except Exception:
                tip = None
            self._return_to_flow(tip)
            return True

    class GuidedExtrudePanel(GuidedPanelBase):
        """Python TaskDialog driving PartDesign::Pad / ::Pocket.

        Precedent: Draft's ``_BaseTaskPanel`` /
        ``Gui.Control.showDialog`` (DraftGui.py).  The form is built in
        code (no .ui file); standard buttons are OK/Cancel, with OK
        greyed until a valid profile is picked.
        """

        def __init__(self, doc, body, feature):
            super().__init__(doc, body, feature)
            self._command_name = "Modern Extrude"
            self._panel_kind = "extrude"
            self._feature_kind = ("Pocket" if feature.TypeId
                                  == "PartDesign::Pocket" else "Pad")
            # Profile state: Modern picks regions in-canvas; the panel
            # opens EMPTY and never pre-selects (recording C-3).
            self.sketch = None
            self._subs = []  # ["InternalFaceN", ...] or [] = whole sketch
            self._edit_sketch = None  # sketch "Edit sketch…" opens
            # Pick rows (architect SF-3): the profile row hides the
            # solid while picking; later rows (P2 axis, P12 Body)
            # register with hide_solid=False.
            self._register_pick_row("profile", hide_solid=True)
            self._build_form()
            self._refresh_profile_section()
            self._update_ok_button()
            self._refresh_status()
            try:
                self.feature.ViewObject.showPreview(True)
            except Exception:
                pass
            # F1: sketches stay exactly as the user left them — a
            # hidden sketch is never re-shown by a panel open.
            # A visible sketch is clickable as before; a hidden
            # one is picked from the tree, or a new sketch is made.
            # The existing solid would occlude the sketch regions in
            # the canvas (its top face sits over them), so while no
            # profile is picked yet the solid is hidden — the regions
            # become visible and clickable. It returns the moment a
            # profile is picked, or on Cancel / leaving for the sketch.
            # (Modern keeps the solid visible; the clone cannot pick
            # through it, so hiding-while-picking is the P1 answer.)
            self._hide_solid_for_pick()

        # -- form ---------------------------------------------------------
        def _build_form(self):
            form = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(form)

            title = QtWidgets.QLabel("<b>Modern Extrude</b>")
            layout.addWidget(title)

            # Target Body (architect SF-5): when several Bodies exist
            # and none is active, active_body() silently picks the
            # first — the panel shows which one it targeted, and
            # offers the picker below (Piece 8) instead.
            self.body_label = QtWidgets.QLabel(
                "Body: %s" % self.body.Label)
            layout.addWidget(self.body_label)
            # Piece 8: the Body picker row (shown only when the
            # target is ambiguous — several Bodies, none active).
            layout.addWidget(self._create_body_picker_section())

            self.status_label = QtWidgets.QLabel()
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # Profiles row — Modern: "Profiles: Select" until picked.
            layout.addWidget(QtWidgets.QLabel("Profiles:"))
            prof_row = QtWidgets.QHBoxLayout()
            self.profile_btn = QtWidgets.QPushButton("Select")
            self.profile_btn.setToolTip(
                "Click a sketch region or a solid face in the "
                "canvas to select the profile. Several clicks "
                "accumulate (\"N selected\").")
            self.profile_btn.clicked.connect(self._on_profile_button)
            prof_row.addWidget(self.profile_btn, 1)
            self.clear_btn = QtWidgets.QPushButton("Clear")
            self.clear_btn.setToolTip("Clear the profile selection.")
            self.clear_btn.clicked.connect(self._on_clear_profile)
            prof_row.addWidget(self.clear_btn)
            layout.addLayout(prof_row)
            layout.addWidget(self._create_filter_row())
            layout.addWidget(self._create_binder_section())
            layout.addWidget(self._create_region_section())
            layout.addWidget(self._create_gap_section())

            plane_row = QtWidgets.QHBoxLayout()
            plane_row.addWidget(QtWidgets.QLabel("New sketch on:"))
            self.plane_combo = QtWidgets.QComboBox()
            plane_row.addWidget(self.plane_combo, 1)
            self.new_sketch_btn = QtWidgets.QPushButton("New sketch")
            self.new_sketch_btn.setToolTip(
                "Create a sketch on the chosen plane and draw it — "
                "closing the sketch returns here with the sketch "
                "already the profile.")
            self.new_sketch_btn.clicked.connect(self._on_new_sketch)
            plane_row.addWidget(self.new_sketch_btn)
            layout.addLayout(plane_row)

            self.edit_sketch_btn = QtWidgets.QPushButton("Edit sketch…")
            self.edit_sketch_btn.setToolTip(
                "Close this panel (the extrude stays) and open the "
                "sketch to draw. Closing the sketch returns to this "
                "panel with the sketch already the profile.")
            self.edit_sketch_btn.clicked.connect(self._on_edit_sketch)
            layout.addWidget(self.edit_sketch_btn)

            # Operation row — auto-detected, manual override offered.
            op_row = QtWidgets.QHBoxLayout()
            op_row.addWidget(QtWidgets.QLabel("Operation:"))
            self.operation_combo = QtWidgets.QComboBox()
            self.operation_combo.addItems(
                ["Automatic", "Join", "Cut", "New Body"])
            self.operation_combo.currentIndexChanged.connect(
                self._on_params_changed)
            op_row.addWidget(self.operation_combo, 1)
            layout.addLayout(op_row)
            self.operation_label = QtWidgets.QLabel()
            self.operation_label.setWordWrap(True)
            layout.addWidget(self.operation_label)
            # Piece 7: New Body as a second Body object — offered
            # only when the resolved operation is New Body.
            self.new_body_check = QtWidgets.QCheckBox(
                "Create as a separate Body object")
            self.new_body_check.setToolTip(
                "When the new solid touches nothing, create it as a "
                "second Body object (via a ShapeBinder of the profile "
                "sketch) instead of a second solid in this Body.")
            self.new_body_check.setChecked(False)
            self.new_body_check.setVisible(False)
            layout.addWidget(self.new_body_check)

            # Parameters
            layout.addWidget(QtWidgets.QLabel("Extrude:"))
            grid = QtWidgets.QGridLayout()

            grid.addWidget(QtWidgets.QLabel("Type:"), 0, 0)
            self.type_combo = QtWidgets.QComboBox()
            self.type_combo.addItems(
                ["Dimension", "Two dimensions", "Up to last"])
            # F4 (D6): "Two dimensions" is disabled-with-reason (see
            # two_lengths_refusal) — the stock two-sided extrude
            # builds an invalid solid, so the option must not be
            # pickable. The model item's tooltip carries the reason;
            # a programmatic selection is still refused loudly by
            # _is_valid / _apply_params below.
            _two_dim_model = self.type_combo.model()
            if hasattr(_two_dim_model, "item"):
                _two_dim_item = _two_dim_model.item(
                    self.type_combo.findText("Two dimensions"))
                if _two_dim_item is not None:
                    _two_dim_item.setEnabled(False)
                    _two_dim_item.setToolTip(
                        TWO_DIMENSIONS_UNAVAILABLE)
            self.type_combo.currentIndexChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.type_combo, 0, 1)

            grid.addWidget(QtWidgets.QLabel("Length:"), 1, 0)
            self.length_spin = QtWidgets.QDoubleSpinBox()
            self.length_spin.setRange(0.0, 100000.0)
            self.length_spin.setValue(10.0)
            self.length_spin.setSuffix(" mm")
            self.length_spin.setDecimals(3)
            self.length_spin.valueChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.length_spin, 1, 1)

            grid.addWidget(QtWidgets.QLabel("Length 2:"), 2, 0)
            self.length2_spin = QtWidgets.QDoubleSpinBox()
            self.length2_spin.setRange(0.0, 100000.0)
            self.length2_spin.setValue(10.0)
            self.length2_spin.setSuffix(" mm")
            self.length2_spin.setDecimals(3)
            self.length2_spin.setEnabled(False)
            self.length2_spin.valueChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.length2_spin, 2, 1)

            layout.addLayout(grid)

            self.reversed_check = QtWidgets.QCheckBox("Reversed")
            self.reversed_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.reversed_check)
            self.midplane_check = QtWidgets.QCheckBox("Midplane")
            self.midplane_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.midplane_check)

            self.recompute_check = QtWidgets.QCheckBox(
                "Recompute on change (live preview)")
            self.recompute_check.setChecked(True)
            self.recompute_check.setToolTip(
                "When off, parameter edits do nothing visible until "
                "OK — the stock panel goes dead the same way (S13).")
            self.recompute_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.recompute_check)

            self.volume_label = QtWidgets.QLabel()
            layout.addWidget(self.volume_label)
            layout.addStretch(1)

            self.form = form
            self._plane_entries = []  # (label, (obj, subname))

        # -- profile (shared behaviour lives in GuidedPanelBase) -------
        def _on_canvas_pick(self, target, sub):
            if self._applying or self._closed:
                return
            # F3: while the plane face-pick is armed, canvas picks
            # are plane picks, not profile picks.
            if self._try_plane_pick(target, sub):
                return
            # F2: the pick filter refuses inline, with the reason in
            # the status line — never silently re-routed.
            allowed, kind = self._filter_allows(target, sub)
            if not allowed:
                self.status_label.setText(self._filter_refusal(kind))
                return
            if self._try_profile_pick(target, sub):
                self._restore_hidden_for_pick()
                self._sync_feature()
                # P3: keep every picked region highlighted in the
                # canvas — a plain canvas click would otherwise leave
                # only the last-clicked region selected in the view
                # while the panel holds several.
                self._sync_region_selection()
                self._update_profile_button()
                self._update_ok_button()
                self._refresh_status()
                # QA SF-4: the Length field takes focus when the profile
                # becomes valid, so typing goes straight there — no extra
                # click on the field, and the counted flow is honestly
                # 4 actions (open, region click, type, OK).
                if self._is_valid():
                    try:
                        self.length_spin.setFocus()
                    except Exception:
                        pass
                return
            # Unconsumed: the base helper owns no message for edge
            # subs, so the panel says it here.
            if target.isDerivedFrom("Sketcher::SketchObject"):
                if sub.startswith("Edge"):
                    self.status_label.setText(
                        "Pick a closed region (the face), not an edge — "
                        "click inside the rectangle.")
            elif target.isDerivedFrom("Part::Feature"):
                self.status_label.setText(
                    "Pick a sketch region or a solid face for the "
                    "profile — not an edge or a vertex.")

        def _on_canvas_unpick(self, target, sub):
            if self._applying or self._closed:
                return
            if not self._try_profile_unpick(target, sub):
                return
            self._sync_feature()
            # P3: drop the unpicked region's canvas highlight.
            self._sync_region_selection()
            if self.sketch is None:
                self._hide_solid_for_pick()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        # -- operation + feature sync --------------------------------------
        def _pad_type(self):
            type_map = {"Dimension": "Length",
                        "Two dimensions": "TwoLengths",
                        "Up to last": "UpToLast"}
            return type_map.get(self.type_combo.currentText(), "Length")

        def _resolved_operation(self):
            """("Join" | "Cut" | "NewBody", auto: bool)."""
            choice = self.operation_combo.currentText()
            if choice != "Automatic":
                return ({"Join": "Join", "Cut": "Cut",
                         "New Body": "NewBody"}[choice], False)
            if self._face_profile is not None:
                # F2: the tool is extruded from the picked face along
                # its normal — the same three-way rule as a sketch.
                op = detect_operation_faces(
                    self.body, self._profile_faces(),
                    self._profile_normal(),
                    self.length_spin.value(), self.length2_spin.value(),
                    self._pad_type(), self.reversed_check.isChecked(),
                    self.midplane_check.isChecked(),
                    feature=self.feature)
                return (op, True)
            if self.sketch is None:
                return ("NewBody", True)
            op = detect_operation(
                self.body, self.sketch, self._subs,
                self.length_spin.value(), self.length2_spin.value(),
                self._pad_type(), self.reversed_check.isChecked(),
                self.midplane_check.isChecked(),
                feature=self.feature)
            return (op, True)

        def _sync_feature(self):
            """Make the feature object match the resolved operation.

            Join / New Body -> PartDesign::Pad; Cut -> PartDesign::Pocket
            (same tool interval, mirrored into Pocket params).
            Switching deletes and recreates the feature inside the
            panel's transaction.  "New Body" stays in this Body for
            Piece 1: the label/preview still say New Body (Modern
            semantics — a separate solid), but a second Body object
            would need the profile sketch to move across Bodies —
            Piece 7 does it as an opt-in on OK ("Create as a
            separate Body object", via a ShapeBinder).
            The earlier code created that
            Body when the Tip became valid — but the Tip IS this
            feature once it computes, so the check was
            self-referential: typing a length moved the Pad into a
            new Body001, left Body empty, and the next panel opened
            on Body001 where the sketch does not live.  A disjoint
            second solid is VALID on 26.3 (PartDesign 1.0+ allows
            several solids per Body — measured: two disjoint 10x10
            Pads give 2 solids, 2000 mm^3); the gap is browser Body
            semantics (one Body with two solids, not Body1/Body2),
            not validity — see the results doc correction (QA SF-3).
            """
            if not self._has_profile():
                self._apply_preview_color()
                return
            op, _auto = self._resolved_operation()
            want_kind = "Pocket" if op == "Cut" else "Pad"
            want_body = self.body
            if (self._feature_kind != want_kind
                    or self._feature_body != want_body):
                self._replace_feature(want_kind, want_body)
            else:
                self._apply_params()
            self._apply_preview_color()
            if self.recompute_check.isChecked():
                try:
                    self.doc.recompute()
                except Exception:
                    pass

        def _replace_feature(self, kind, body):
            # Piece 9: never replace the feature while its profile
            # link is broken — the new object would profile from the
            # renumbered region (probe3) and the loud failure would
            # silently become a wrong feature. The panel stays on the
            # old feature with the breakage message until the user
            # re-picks a profile or Cancels.
            if self._profile_broken_reason() is not None:
                return
            old = self.feature
            try:
                if old is not None:
                    try:
                        old.ViewObject.showPreview(False)
                    except Exception:
                        pass
                    self.doc.removeObject(old.Name)
            except Exception:
                pass
            if kind == "Pocket":
                feat = self.doc.addObject("PartDesign::Pocket", "Pocket")
            else:
                feat = self.doc.addObject("PartDesign::Pad", "Pad")
            body.addObject(feat)
            self._set_feature(feat)  # notifies listeners (SF-4)
            self._feature_kind = kind
            self._feature_body = body
            self._apply_params()
            try:
                feat.ViewObject.showPreview(True)
            except Exception:
                pass

        def _apply_params(self):
            if self.feature is None:
                return
            # F4 (D6): a fresh attempt starts clean — a fixed input
            # must not stay refused by a stale failure.
            self._clear_apply_error()
            type_ = self._pad_type()
            self.length2_spin.setEnabled(type_ == "TwoLengths")
            # F4: "Two dimensions" never reaches a feature — the
            # option is disabled-with-reason, and this refusal is
            # the backstop for a programmatic selection (e.g.
            # restored params). Nothing is written: the feature keeps
            # its previous params instead of silently building
            # one-sided.
            _refusal = two_lengths_refusal(type_)
            if _refusal is not None:
                self._report_apply_error(_refusal)
                return
            # Piece 7: the profile link goes through the shared
            # helper — the ShapeBinder when one carries a
            # cross-Body sketch, else (sketch, subs) / the sketch.
            self._set_feature_profile()
            if self._apply_error is not None:
                return
            try:
                if self._feature_kind == "Pocket":
                    lo, hi = tool_interval(
                        self.length_spin.value(),
                        self.length2_spin.value(), type_,
                        self.reversed_check.isChecked(),
                        self.midplane_check.isChecked())
                    if type_ == "UpToLast":
                        self.feature.Type = "ThroughAll"
                        self.feature.Length = 10.0
                    else:
                        ptype, plen, plen2, prev, pmid = \
                            pocket_params_for_interval(lo, hi)
                        # F4: a two-sided Pocket interval maps to
                        # "TwoLengths", which the stock Pocket cannot
                        # build either — refuse loudly instead of
                        # keeping the Pocket's stale params.
                        _refusal = two_lengths_refusal(ptype)
                        if _refusal is not None:
                            self._report_apply_error(_refusal)
                            return
                        self.feature.Type = ptype
                        self.feature.Length = float(plen)
                        self.feature.Length2 = float(plen2)
                        self.feature.Reversed = bool(prev)
                        self.feature.Midplane = bool(pmid)
                else:
                    self.feature.Type = type_
                    self.feature.Length = float(self.length_spin.value())
                    self.feature.Length2 = float(self.length2_spin.value())
                    self.feature.Reversed = bool(
                        self.reversed_check.isChecked())
                    self.feature.Midplane = bool(
                        self.midplane_check.isChecked())
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not apply Extrude settings (Type=%r, "
                    "Length=%.3f, Length2=%.3f): %s"
                    % (type_, self.length_spin.value(),
                       self.length2_spin.value(), exc))

        def _clone_feature_to_body(self, new_body, binder):
            """Clone this panel's Pad into ``new_body`` (Piece 7
            New-Body move): same params, ``binder`` as the profile.
            Returns None when the feature is not a Pad (a Pocket
            cannot be a New Body — Cut implies intersection).
            """
            if self._feature_kind != "Pad":
                return None
            try:
                feat = self.doc.addObject("PartDesign::Pad", "Pad")
                new_body.addObject(feat)
                feat.Profile = binder
                feat.Type = self._pad_type()
                feat.Length = float(self.length_spin.value())
                feat.Length2 = float(self.length2_spin.value())
                feat.Reversed = bool(self.reversed_check.isChecked())
                feat.Midplane = bool(self.midplane_check.isChecked())
                return feat
            except Exception:
                return None

        # -- parameters / live preview ------------------------------------
        def _is_valid(self):
            # F4: "Two dimensions" can never commit
            # (disabled-with-reason); a programmatic selection (e.g.
            # restored params) is refused here as well as in
            # _apply_params.
            if two_lengths_refusal(self._pad_type()) is not None:
                return False
            if self._face_profile is not None:
                # F2: a face is closed by construction — only the
                # extent needs checking.
                type_ = self._pad_type()
                if type_ in ("Length", "TwoLengths"):
                    if self.length_spin.value() <= 0.0:
                        return False
                    if (type_ == "TwoLengths"
                            and self.length2_spin.value() <= 0.0):
                        return False
                return True
            if self.sketch is None:
                return False
            if self._subs:
                return True
            # Whole-sketch profile: EVERY wire must be closed (arch
            # SF-2 / note 6).  sketch_is_closed is true when ANY wire
            # is closed, so a mixed sketch used to pass validation and
            # fail only at accept() — the S15 pattern.  OK stays greyed
            # until the profile can actually build.
            if not sketch_fully_closed(self.sketch):
                return False
            type_ = self._pad_type()
            if type_ in ("Length", "TwoLengths"):
                if self.length_spin.value() <= 0.0:
                    return False
                if (type_ == "TwoLengths"
                        and self.length2_spin.value() <= 0.0):
                    return False
            return True

        def _refresh_status(self):
            # Piece 9: a profile link broken by a sketch edit says so
            # loudly instead of the normal status (which would show
            # the renumbered region's area as if nothing happened).
            if self._refresh_status_broken():
                return
            # F4 (D6): a commit-path write failed loudly — the status
            # shows the failure instead of the stale normal status.
            if self._refresh_status_apply_error():
                return
            op, auto = self._resolved_operation()
            op_names = {"Join": "Join", "Cut": "Cut", "NewBody": "New Body"}
            if not self._has_profile():
                if find_sketches(self.doc, self.body):
                    msgs = ["Click a sketch region or a solid face in "
                            "the canvas to select the profile — the "
                            "dialog waits here until you do."]
                    if self._hidden_for_pick:
                        msgs.append("The existing solid is hidden while "
                                    "you pick, so the regions are visible.")
                else:
                    msgs = ["No sketch yet — pick a plane above and "
                            "press “New sketch”, or draw a sketch first."]
                self.operation_label.setText("Operation: —")
            else:
                if self._face_profile is not None:
                    # F2: a face is closed by construction — the area
                    # is the face's, and there is no open wire to
                    # report.
                    faces = self._profile_faces()
                    area = sum(f.Area for f in faces) if faces else 0.0
                    msgs = ["1 profile · Area: %.1f mm² — adjust the "
                            "length, the preview updates as you type."
                            % area]
                elif not self._subs and not sketch_fully_closed(self.sketch):
                    msgs = ["Sketch “%s” has an open wire — the gap is "
                            "named in the Gap section below, with "
                            "one-click fixes; or pick a region instead."
                            % self.sketch.Label]
                else:
                    faces = profile_faces(self.sketch, self._subs)
                    area = sum(f.Area for f in faces) if faces else 0.0
                    n = self._profile_count()
                    msgs = ["%d profile%s · Area: %.1f mm² — adjust the "
                            "length, the preview updates as you type."
                            % (n, "s" if n != 1 else "", area)]
                if auto:
                    if op == "Cut":
                        self.operation_label.setText(
                            "Operation: Cut (auto — intersects the "
                            "existing solid; preview is red)")
                    elif op == "Join":
                        self.operation_label.setText(
                            "Operation: Join (auto — touches the "
                            "existing solid without overlapping)")
                    else:
                        self.operation_label.setText(
                            "Operation: New Body (auto — the new volume "
                            "touches nothing)")
                else:
                    self.operation_label.setText(
                        "Operation: %s (manual override)"
                        % op_names[op])
            self.status_label.setText(" ".join(msgs))
            vol = pad_volume(self.feature) if self.feature is not None else None
            if vol is not None:
                self.volume_label.setText("Volume: %.1f mm³" % vol)
            elif self._has_profile():
                self.volume_label.setText(
                    "Volume: — (feature is not valid with these settings)")
            else:
                self.volume_label.setText("Volume: —")
            self._update_profile_button()
            self._refresh_new_body_offer()
            self._update_ok_button()

        # -- Piece 5: param snapshot / restore -------------------------
        def _snapshot_params(self):
            return {
                "type": self.type_combo.currentText(),
                "length": self.length_spin.value(),
                "length2": self.length2_spin.value(),
                "reversed": bool(self.reversed_check.isChecked()),
                "midplane": bool(self.midplane_check.isChecked()),
            }

        def _restore_params(self, params):
            try:
                idx = self.type_combo.findText(
                    params.get("type") or "Dimension")
                if idx >= 0:
                    self.type_combo.setCurrentIndex(idx)
            except Exception:
                pass
            try:
                self.length_spin.setValue(float(params.get("length", 10.0)))
            except Exception:
                pass
            try:
                self.length2_spin.setValue(
                    float(params.get("length2", 10.0)))
            except Exception:
                pass
            try:
                self.reversed_check.setChecked(
                    bool(params.get("reversed", False)))
                self.midplane_check.setChecked(
                    bool(params.get("midplane", False)))
            except Exception:
                pass

        def _focus_param_field(self):
            try:
                self.length_spin.setFocus()
            except Exception:
                pass


    def _open_guided_panel(command_name):
        """Re-entry guard shared by the ``Modern_*`` commands (QA SF-1
        follow-up): refuse while a guided panel is genuinely open;
        reap a stale panel — a dialog closed without teardown (e.g.
        an external closeDialog, or a harness force-close) — and let
        the caller proceed.  Returns True when the caller may open
        its panel.  ``_active_panel`` is the re-entry guard
        (architect note 1); ``GuidedPanelBase`` clears it on teardown.
        """
        global _active_panel
        if _active_panel is not None and not _active_panel._closed:
            if Gui.Control.activeTaskDialog() is not None:
                # A guided panel is genuinely open — don't stack a
                # second one on the same Body.
                App.Console.PrintWarning(
                    "%s: a guided panel is already open\n" % command_name)
                return False
            # Stale: the dialog was closed without teardown. The
            # panel's widgets are gone; reap it so the command is
            # not bricked, then proceed.
            App.Console.PrintWarning(
                "%s: reaping a stale guided panel\n" % command_name)
            try:
                _active_panel._teardown()
            except Exception:
                pass
            _active_panel = None
        return True

    # -- Piece 5: sketch return watcher ----------------------------------
    # Armed by GuidedPanelBase._leave_for_sketch_edit with the panel's
    # state snapshot; polls getInEdit() until the sketch edit has been
    # SEEN and has ENDED, then re-opens the panel on the same feature
    # object.  The watcher must see the edit start first: the ticks
    # between arming and setEdit would otherwise fire it at once.
    _return_watcher = None

    class _SketchReturnWatcher:
        """QTimer poll for the end of a sketch edit started from a
        guided panel (Piece 5).  Fires only after the sketch has been
        observed in edit AND the edit has ended AND the sketch task
        dialog has closed.  Disarms itself on fire, on a missing
        document, or after a generous arming timeout (15 min — a
        sketch session can be long; after that the user re-runs the
        command, nothing is lost: feature and sketch are committed)."""

        _POLL_MS = 200
        _ARM_TIMEOUT_S = 900.0

        def __init__(self, snapshot, saw_edit=False):
            self.snapshot = snapshot
            # Armed with the edit already observed (architect final
            # SF-2): the only arm site (_leave_for_sketch_edit) calls
            # Gui.ActiveDocument.setEdit synchronously right after
            # arming — and disarms if setEdit fails — so the edit is
            # already open by the time any tick can run. A 200 ms
            # poll can otherwise miss a short session entirely (the
            # edit opens AND closes between two ticks, _saw_edit
            # stays False, the watcher waits out its 15 min timeout
            # and the panel never returns).
            self._saw_edit = saw_edit
            self._armed_at = time.time()
            self._timer = QtCore.QTimer()
            self._timer.timeout.connect(self._tick)
            self._timer.start(self._POLL_MS)

        def stop(self):
            try:
                self._timer.stop()
            except Exception:
                pass
            global _return_watcher
            if _return_watcher is self:
                _return_watcher = None

        def _tick(self):
            try:
                if time.time() - self._armed_at > self._ARM_TIMEOUT_S:
                    App.Console.PrintWarning(
                        "Modern guided panel: sketch return timed out "
                        "— re-run the command to continue the feature\n")
                    self.stop()
                    return
                doc = App.getDocument(self.snapshot["doc"])
            except Exception:
                self.stop()
                return
            if doc is None:
                self.stop()
                return
            try:
                # Another document may be active (the user switched
                # away mid-edit) — wait for ours to come back.
                active = App.ActiveDocument
                if active is None or active.Name != doc.Name:
                    return
                gui_doc = Gui.ActiveDocument
                in_edit = (gui_doc.getInEdit()
                           if gui_doc is not None else None)
            except Exception:
                in_edit = None
            if in_edit is not None:
                self._saw_edit = True
                return
            if not self._saw_edit:
                return  # setEdit has not happened yet
            try:
                dlg = Gui.Control.activeTaskDialog()
            except Exception:
                dlg = None
            if dlg is not None:
                return  # the sketch dialog is still closing
            self.stop()
            _reopen_guided_panel(self.snapshot)

    def _arm_sketch_return(snapshot):
        global _return_watcher
        if _return_watcher is not None:
            try:
                _return_watcher.stop()
            except Exception:
                pass
        # saw_edit=True: the leave path enters edit synchronously
        # right after this call (see _SketchReturnWatcher).
        _return_watcher = _SketchReturnWatcher(snapshot, saw_edit=True)

    def _disarm_sketch_return():
        global _return_watcher
        if _return_watcher is not None:
            try:
                _return_watcher.stop()
            except Exception:
                pass
            _return_watcher = None

    # -- Piece 9: sketch-edit flow return (browser / timeline entry) --
    # A sketch edit started OUTSIDE any guided panel (browser
    # double-click, timeline) has no panel to return to — so the
    # return target is the FLOW: the feature that uses the sketch
    # (``flow_return_target`` — the last consumer), selected with the
    # timeline refreshed, the feature recomputed, no re-selection.
    # Arming is lazy: the timeline strip's 500 ms poll calls
    # ``arm_flow_return_if_sketch_editing`` whenever it sees a sketch
    # in edit and no P5 watcher / guided panel owns the return — the
    # same QTimer-poll pattern as the P5 watcher, and the same
    # 15-minute arming timeout.  The return never asserts a
    # workbench: stock sketch-edit close already restores the one
    # the user left from (measured, P5).  ``LAST_FLOW_RETURN`` is the
    # gate-readable record of the last return (like the timeline's
    # LAST_POLL_CORRECTION).
    _flow_watcher = None
    LAST_FLOW_RETURN = {}

    class _SketchFlowReturnWatcher:
        """QTimer poll for the end of a sketch edit started outside a
        guided panel (Piece 9).  Armed only once the sketch has been
        observed in edit, so it fires on the edit END (plus the
        sketch task dialog closing) and never at arm time."""

        _POLL_MS = 200
        _ARM_TIMEOUT_S = 900.0

        def __init__(self, snapshot):
            self.snapshot = snapshot
            self._armed_at = time.time()
            self._timer = QtCore.QTimer()
            self._timer.timeout.connect(self._tick)
            self._timer.start(self._POLL_MS)

        def stop(self):
            try:
                self._timer.stop()
            except Exception:
                pass
            global _flow_watcher
            if _flow_watcher is self:
                _flow_watcher = None

        def _tick(self):
            try:
                if time.time() - self._armed_at > self._ARM_TIMEOUT_S:
                    App.Console.PrintWarning(
                        "Modern sketch edit: flow return timed out — "
                        "the feature is unchanged, re-select it\\n")
                    self.stop()
                    return
                doc = App.getDocument(self.snapshot["doc"])
            except Exception:
                self.stop()
                return
            if doc is None:
                self.stop()
                return
            try:
                active = App.ActiveDocument
                if active is None or active.Name != doc.Name:
                    return
                gui_doc = Gui.ActiveDocument
                in_edit = (gui_doc.getInEdit()
                           if gui_doc is not None else None)
            except Exception:
                in_edit = None
            if in_edit is not None:
                return  # still editing
            try:
                dlg = Gui.Control.activeTaskDialog()
            except Exception:
                dlg = None
            if dlg is not None:
                return  # the sketch dialog is still closing
            self.stop()
            flow_return_for_sketch(self.snapshot)

    def flow_return_armed():
        """True while a Piece 9 flow-return watcher is armed."""
        return _flow_watcher is not None

    def arm_flow_return_if_sketch_editing():
        """Arm the flow return when a sketch is in edit and nobody
        owns the return yet.  Called from the timeline strip's poll
        (Modern mode): arms only when no P5 return watcher is armed
        (a panel left for the sketch — it owns the return) and no
        guided panel is open (a setEdit while one is open blocks,
        P5).  Returns True when it armed.  Never raises.
        """
        global _flow_watcher
        try:
            if _flow_watcher is not None:
                return False
            if _return_watcher is not None:
                return False
            if guided_panel_open():
                return False
            gui_doc = Gui.ActiveDocument
            in_edit = (gui_doc.getInEdit()
                       if gui_doc is not None else None)
            if in_edit is None:
                return False
            obj = getattr(in_edit, "Object", None)
            if obj is None:
                return False
            if not obj.isDerivedFrom("Sketcher::SketchObject"):
                return False
            doc = App.ActiveDocument
            if doc is None or doc.Name != obj.Document.Name:
                return False
            _flow_watcher = _SketchFlowReturnWatcher(
                {"doc": doc.Name, "sketch": obj.Name})
            return True
        except Exception:
            return False

    def flow_return_for_sketch(snapshot):
        """Return to the flow after a browser/timeline sketch edit:
        recompute, select the feature that uses the sketch (the last
        consumer — or the sketch itself when nothing consumes it),
        refresh the timeline strip if it exists.  A consumer left
        invalid by the edit fails LOUD: a console warning, the
        invalid consumer as the return target (so the user lands on
        the broken feature), and the record in LAST_FLOW_RETURN.
        Returns True when a return happened."""
        try:
            doc = App.getDocument(snapshot["doc"])
        except Exception:
            doc = None
        if doc is None:
            return False
        sketch = doc.getObject(snapshot["sketch"])
        if sketch is None:
            return False
        try:
            doc.recompute()
        except Exception:
            pass
        consumers = sketch_consumers(sketch)
        broken = []
        volumes = {}
        for feat in consumers:
            try:
                if not feat.isValid():
                    broken.append(feat.Name)
            except Exception:
                pass
            try:
                volumes[feat.Name] = (float(feat.Shape.Volume)
                                      if feat.isValid() else None)
            except Exception:
                volumes[feat.Name] = None
        target = consumers[-1] if consumers else sketch
        if broken:
            # Land on the FIRST broken consumer, not the last one.
            try:
                first_broken = doc.getObject(broken[0])
                if first_broken is not None:
                    target = first_broken
            except Exception:
                pass
        LAST_FLOW_RETURN.clear()
        LAST_FLOW_RETURN.update({
            "doc": doc.Name,
            "sketch": sketch.Name,
            "target": target.Name,
            "consumers": [c.Name for c in consumers],
            "broken": list(broken),
            "volumes": volumes,
        })
        try:
            suspended = _suspend_selection_switching()
            try:
                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(target)
            finally:
                _resume_selection_switching(suspended)
        except Exception:
            pass
        try:
            import ModernDisplayTimeline as Timeline
            strip = Timeline.timeline_strip()
            if strip is not None:
                strip.refresh()
        except Exception:
            pass
        if broken:
            App.Console.PrintWarning(
                "Modern sketch edit: the sketch edit left feature(s) "
                "%s invalid — the edit removed geometry they use. "
                "The flow returned to %s.\\n"
                % (", ".join(broken), target.Name))
        return True

    def _reopen_guided_panel(snapshot):
        """Re-open a guided panel on sketch-edit close (Piece 5) or
        for timeline Edit (Piece 8): the SAME feature object, the
        snapshot's state restored, the workbench it left from
        restored too (plan §1(c)).

        Piece 5 return: the restored panel runs OUTSIDE a transaction
        (option (a) — the same as a P1 session after a mid-panel
        sketch creation: the feature transaction was already
        committed on leaving, so there is nothing to commit and
        nothing to abort).  Its ``_feature_committed`` is set so
        Cancel still removes the feature (reject(): no txn to abort,
        explicit remove).

        Piece 8 edit (``snapshot["edit"]``): the restored panel runs
        INSIDE one edit transaction opened here, and
        ``_allow_mid_panel_commit`` is False (architect SF-4: no
        mid-panel commits combined with replacement).  OK commits
        the edit as a single undo step; Cancel aborts it, restoring
        the original values — and the original feature object after
        a Pad<->Pocket / Revolution<->Groove flip.

        Piece 9: a snapshot that ALSO carries ``"edit_round_trip"``
        is the return from a sketch edit left from an edit panel
        (``_leave_for_sketch_edit`` committed the session so far, so
        the "edit transaction" opened here is a FRESH session and
        Cancel restores to the sketch-entry state, not the pre-edit
        state).  Either way the panel records the feature it opened
        on (``_edit_original_feature_name``) for the SF-4 guard.
        """
        kind = snapshot.get("panel")
        panel_cls = {"extrude": GuidedExtrudePanel,
                     "revolve": GuidedRevolvePanel,
                     "pocket": GuidedPocketPanel,
                     "hole": GuidedHolePanel,
                     "fillet": GuidedFilletPanel,
                     "chamfer": GuidedChamferPanel,
                     "shell": GuidedShellPanel,
                     "pattern": GuidedPatternPanel,
                     "mirror": GuidedMirrorPanel,
                     "loft": GuidedLoftPanel,
                     "sweep": GuidedSweepPanel,
                     "offsetplane": GuidedOffsetPlanePanel,
                     "splitbody": GuidedSplitBodyPanel}.get(kind)
        if panel_cls is None:
            App.Console.PrintWarning(
                "Modern guided panel: unknown panel kind %r — cannot "
                "return to the feature panel\n" % (kind,))
            return False
        if not _open_guided_panel(snapshot.get("command") or "Modern"):
            return False
        try:
            doc = App.getDocument(snapshot["doc"])
        except Exception:
            doc = None
        if doc is None:
            return False
        body = doc.getObject(snapshot["body"])
        feature = doc.getObject(snapshot["feature"])
        if body is None or feature is None:
            App.Console.PrintWarning(
                "Modern guided panel: the Body or feature is gone — "
                "cannot return to the feature panel\n")
            return False
        # Piece 8 (edit path): one edit transaction around the
        # session (see the docstring).  Open it BEFORE constructing
        # the panel, so the restore's first sync is covered by it;
        # abort it again if construction fails.
        is_edit = bool(snapshot.get("edit"))
        edit_txn = False
        if is_edit:
            try:
                doc.openTransaction(
                    "Edit %s" % (feature.Label or feature.Name))
                edit_txn = True
            except Exception as exc:  # noqa: BLE001 - refuse, don't strand
                App.Console.PrintWarning(
                    "Modern guided panel: could not open the edit "
                    "transaction (%s) — cannot edit %s\n"
                    % (exc, feature.Name))
                return False
        global _active_panel
        try:
            panel = panel_cls(doc, body, feature)
        except Exception as exc:  # noqa: BLE001 - report, don't strand
            if edit_txn:
                try:
                    doc.abortTransaction()
                except Exception:
                    pass
            App.Console.PrintError(
                "Modern guided panel: could not re-open the panel "
                "(%s)\n" % exc)
            return False
        if is_edit:
            panel._txn_open = True
            panel._feature_committed = False
            panel._allow_mid_panel_commit = False
            panel._is_edit = True
            # Piece 9: the feature this edit session opened on — the
            # SF-4 guard predicate for a sketch leave / New sketch.
            panel._edit_original_feature_name = snapshot["feature"]
        else:
            # The feature was committed when leaving for sketch edit;
            # the restored session makes no transaction (see the
            # docstring).
            panel._txn_open = False
            panel._feature_committed = True
        try:
            panel._restore_state(snapshot)
        except Exception as exc:  # noqa: BLE001 - open empty, don't strand
            App.Console.PrintWarning(
                "Modern guided panel: state restore failed (%s) — the "
                "panel opens empty\n" % exc)
        if snapshot.get("wb"):
            try:
                Gui.activateWorkbench(snapshot["wb"])
            except Exception:
                pass
        _active_panel = panel
        Gui.Control.showDialog(panel)
        try:
            QtCore.QTimer.singleShot(0, panel._post_show_refresh)
        except Exception:
            pass
        return True

    def guided_panel_open():
        """True when a guided panel is open (Piece 8: the timeline
        Edit must not stack a stock edit on top of one — setEdit
        while a guided panel is open blocks, P5)."""
        try:
            return _active_panel is not None and not _active_panel._closed
        except Exception:
            return False

    def open_guided_edit(feature):
        """Open the guided edit panel for ``feature`` (Piece 8,
        timeline Edit).  Returns True when a guided panel opened,
        False when the feature is not guided-editable (the caller
        falls back to the stock panel) or a guided panel is already
        open (the re-entry guard refuses).  The panel drives the
        SAME feature object with the feature's current values
        (``edit_snapshot_for_feature``) inside one edit transaction
        — Cancel restores the original values."""
        if feature is None:
            return False
        if not _open_guided_panel("Modern_Edit"):
            return False
        snapshot = edit_snapshot_for_feature(feature)
        if snapshot is None:
            return False
        return _reopen_guided_panel(snapshot)

    class ModernExtrudeCommand:
        """Guided Extrude — Modern-style extrude driving PartDesign::Pad
        (Join / New Body) or ::Pocket (Cut)."""

        def GetResources(self):
            return {
                "MenuText": "Modern Extrude…",
                "Pixmap": "PartDesign_Pad",
                "ToolTip": "Guided extrude: creates the Body and sketch "
                           "if needed, then extrudes a region you click "
                           "in the canvas, with a live preview. Drives "
                           "PartDesign::Pad / ::Pocket.",
            }

        def Activated(self):
            global _active_panel
            if not _open_guided_panel("Modern_Extrude"):
                return
            doc = ensure_document()
            body = ensure_body(doc)
            # The panel opens EMPTY (recording C-3): nothing is
            # pre-selected, not even a selected or single sketch. The
            # profile is picked in-canvas inside the panel.
            doc.openTransaction("Modern Extrude")
            try:
                pad = doc.addObject("PartDesign::Pad", "Pad")
                body.addObject(pad)
                pad.Length = 10.0
                # No Profile yet, no recompute: the Pad is invalid until
                # a region is picked; recomputing now would only log a
                # spurious "no profile" error.
            except Exception as exc:  # noqa: BLE001 - abort, report
                doc.abortTransaction()
                App.Console.PrintError(
                    "Modern_Extrude: could not create the Pad (%s)\n"
                    % exc)
                raise
            panel = GuidedExtrudePanel(doc, body, pad)
            _active_panel = panel
            Gui.Control.showDialog(panel)
            # The task view builds the OK/Cancel buttons after
            # showDialog returns; grey OK once they exist.
            try:
                QtCore.QTimer.singleShot(0, panel._update_ok_button)
            except Exception:
                pass

        def IsActive(self):
            return True

    class GuidedRevolvePanel(GuidedPanelBase):
        """Python TaskDialog driving PartDesign::Revolution / ::Groove.

        Behaviour copied from Neal's Modern usage recording
        (Modern-Usage-Recording-Notes.md §2 Revolve #1/#2, §3, §4
        C-1/C-4/C-5), which OVERRIDES the plan's Piece 2 wording
        where they conflict:

        * The dialog opens EMPTY: Profile "Select", Axis "Select",
          OK GREYED until both are picked.  It never errors on
          incomplete input — it waits (C-5).
        * NO default axis (C-1): the Axis row sits on "Select" until
          the user picks one — a sketch/model edge clicked in the
          canvas, an origin axis line, or a standard axis (sketch
          H/V, Body X/Y/Z) from the list.  The stock silent default
          (sketch V axis or Body Y) is never applied.
        * The profile is picked INSIDE the panel, in the canvas
          (region click, several clicks accumulate), exactly as in
          P1 — the shared base helpers own that half.
        * Picks dispatch by subelement type, as in Modern: a region
          click is a profile pick, an edge click is an axis pick —
          no arming click is needed between them.  The Axis button
          only switches the pick row (solid visible — architect
          SF-3: the axis pick needs the solid VISIBLE) and prompts.
        * Angle 360 is pre-filled (the recording: angle was 360
          throughout, never typed); params update the live preview
          from the first keystroke, the feature object being created
          on panel open.
        * Operation is AUTO-DETECTED the same three-way way as P1
          (New Body / Join / Cut, red Cut preview).  The corpus
          geometry auto-detects Cut — exactly the recording's
          Revolve #1, where Neal flipped it to Join in 2 clicks
          because the red preview made the wrong default obvious.
        * A profile crossing the axis fails the recompute (S11);
          the panel greys OK with the inline reason instead of
          failing at accept() — the feature-validity check in
          ``_is_valid`` (live-preview on only).
        * Groove takes the SAME parameters as Revolution (measured,
          probe4): no Pocket-style mirror mapping.
        """

        def __init__(self, doc, body, feature):
            super().__init__(doc, body, feature)
            self._command_name = "Modern Revolve"
            self._panel_kind = "revolve"
            self._feature_kind = ("Groove" if feature.TypeId
                                  == "PartDesign::Groove"
                                  else "Revolution")
            # Profile state (shared base helpers own the mutation).
            self.sketch = None
            self._subs = []  # ["InternalFaceN", ...] or [] = whole sketch
            self._edit_sketch = None  # sketch "Edit sketch…" opens
            # Axis state: None until picked; (object, subname).
            self.axis = None
            # Pick rows (architect SF-3): the profile row hides the
            # solid while picking; the axis row keeps it VISIBLE —
            # the axis is often a model edge ON the solid.
            self._register_pick_row("profile", hide_solid=True)
            self._register_pick_row("axis", hide_solid=False)
            self._build_form()
            self._refresh_profile_section()
            self._refresh_axis_combo()
            self._update_ok_button()
            self._refresh_status()
            try:
                self.feature.ViewObject.showPreview(True)
            except Exception:
                pass
            # F1: sketches stay exactly as the user left them — a
            # hidden sketch is never re-shown by a panel open.
            # A visible sketch is clickable as before; a hidden
            # one is picked from the tree, or a new sketch is made.
            # The existing solid would occlude the sketch regions in
            # the canvas, so while no profile is picked yet the solid
            # is hidden — it returns the moment a profile is picked,
            # or on Clear / Cancel / leaving for the sketch.
            self._hide_solid_for_pick()

        # -- form ---------------------------------------------------------
        def _build_form(self):
            form = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(form)

            title = QtWidgets.QLabel("<b>Modern Revolve</b>")
            layout.addWidget(title)

            # Target Body (architect SF-5): the panel shows which Body
            # it targeted — and offers the picker below (Piece 8)
            # when several Bodies exist and none is active.
            self.body_label = QtWidgets.QLabel(
                "Body: %s" % self.body.Label)
            layout.addWidget(self.body_label)
            # Piece 8: the Body picker row (shown only when the
            # target is ambiguous — several Bodies, none active).
            layout.addWidget(self._create_body_picker_section())

            self.status_label = QtWidgets.QLabel()
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # Profiles row — Modern: "Profiles: Select" until picked.
            layout.addWidget(QtWidgets.QLabel("Profiles:"))
            prof_row = QtWidgets.QHBoxLayout()
            self.profile_btn = QtWidgets.QPushButton("Select")
            self.profile_btn.setToolTip(
                "Click a sketch region or a solid face in the "
                "canvas to select the profile. Several clicks "
                "accumulate (\"N selected\").")
            self.profile_btn.clicked.connect(self._on_profile_button)
            prof_row.addWidget(self.profile_btn, 1)
            self.clear_btn = QtWidgets.QPushButton("Clear")
            self.clear_btn.setToolTip("Clear the profile selection.")
            self.clear_btn.clicked.connect(self._on_clear_profile)
            prof_row.addWidget(self.clear_btn)
            layout.addLayout(prof_row)
            layout.addWidget(self._create_filter_row())
            layout.addWidget(self._create_binder_section())
            layout.addWidget(self._create_region_section())
            layout.addWidget(self._create_gap_section())

            plane_row = QtWidgets.QHBoxLayout()
            plane_row.addWidget(QtWidgets.QLabel("New sketch on:"))
            self.plane_combo = QtWidgets.QComboBox()
            plane_row.addWidget(self.plane_combo, 1)
            self.new_sketch_btn = QtWidgets.QPushButton("New sketch")
            self.new_sketch_btn.setToolTip(
                "Create a sketch on the chosen plane and draw it — "
                "closing the sketch returns here with the sketch "
                "already the profile.")
            self.new_sketch_btn.clicked.connect(self._on_new_sketch)
            plane_row.addWidget(self.new_sketch_btn)
            layout.addLayout(plane_row)

            self.edit_sketch_btn = QtWidgets.QPushButton("Edit sketch…")
            self.edit_sketch_btn.setToolTip(
                "Close this panel (the revolve stays) and open the "
                "sketch to draw. Closing the sketch returns to this "
                "panel with the sketch already the profile.")
            self.edit_sketch_btn.clicked.connect(self._on_edit_sketch)
            layout.addWidget(self.edit_sketch_btn)

            # Axis row — Modern: "Axis: Select" until picked (C-1).
            # No silent default; the axis is picked in the canvas
            # (an edge) or from the standard-axis list.
            layout.addWidget(QtWidgets.QLabel("Axis:"))
            axis_row = QtWidgets.QHBoxLayout()
            self.axis_btn = QtWidgets.QPushButton("Select")
            self.axis_btn.setToolTip(
                "Click an edge in the canvas to use it as the revolve "
                "axis — a sketch edge, or a model edge on the solid. "
                "The solid stays visible while you pick.")
            self.axis_btn.clicked.connect(self._on_axis_button)
            axis_row.addWidget(self.axis_btn, 1)
            self.axis_clear_btn = QtWidgets.QPushButton("Clear")
            self.axis_clear_btn.setToolTip("Clear the axis selection.")
            self.axis_clear_btn.clicked.connect(self._on_clear_axis)
            axis_row.addWidget(self.axis_clear_btn)
            layout.addLayout(axis_row)

            std_row = QtWidgets.QHBoxLayout()
            std_row.addWidget(QtWidgets.QLabel("Standard axis:"))
            self.axis_combo = QtWidgets.QComboBox()
            self.axis_combo.setToolTip(
                "Sketch H/V axes and Body X/Y/Z axes — these cannot "
                "be clicked in the canvas, so pick them here.")
            self.axis_combo.currentIndexChanged.connect(
                self._on_axis_combo)
            std_row.addWidget(self.axis_combo, 1)
            layout.addLayout(std_row)

            # Operation row — auto-detected, manual override offered.
            op_row = QtWidgets.QHBoxLayout()
            op_row.addWidget(QtWidgets.QLabel("Operation:"))
            self.operation_combo = QtWidgets.QComboBox()
            self.operation_combo.addItems(
                ["Automatic", "Join", "Cut", "New Body"])
            self.operation_combo.currentIndexChanged.connect(
                self._on_params_changed)
            op_row.addWidget(self.operation_combo, 1)
            layout.addLayout(op_row)
            self.operation_label = QtWidgets.QLabel()
            self.operation_label.setWordWrap(True)
            layout.addWidget(self.operation_label)
            # Piece 7: New Body as a second Body object — offered
            # only when the resolved operation is New Body.
            self.new_body_check = QtWidgets.QCheckBox(
                "Create as a separate Body object")
            self.new_body_check.setToolTip(
                "When the new solid touches nothing, create it as a "
                "second Body object (via a ShapeBinder of the profile "
                "sketch) instead of a second solid in this Body.")
            self.new_body_check.setChecked(False)
            self.new_body_check.setVisible(False)
            layout.addWidget(self.new_body_check)

            # Parameters — Angle 360 pre-filled (recording: never
            # typed in either revolve); live preview per keystroke.
            layout.addWidget(QtWidgets.QLabel("Revolve:"))
            grid = QtWidgets.QGridLayout()

            grid.addWidget(QtWidgets.QLabel("Type:"), 0, 0)
            self.type_combo = QtWidgets.QComboBox()
            self.type_combo.addItems(["Angle", "Two angles"])
            self.type_combo.currentIndexChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.type_combo, 0, 1)

            grid.addWidget(QtWidgets.QLabel("Angle:"), 1, 0)
            self.angle_spin = QtWidgets.QDoubleSpinBox()
            self.angle_spin.setRange(0.0, 360.0)
            self.angle_spin.setValue(360.0)
            self.angle_spin.setSuffix(" deg")
            self.angle_spin.setDecimals(1)
            self.angle_spin.valueChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.angle_spin, 1, 1)

            grid.addWidget(QtWidgets.QLabel("Angle 2:"), 2, 0)
            self.angle2_spin = QtWidgets.QDoubleSpinBox()
            self.angle2_spin.setRange(0.0, 360.0)
            self.angle2_spin.setValue(0.0)
            self.angle2_spin.setSuffix(" deg")
            self.angle2_spin.setDecimals(1)
            self.angle2_spin.setEnabled(False)
            self.angle2_spin.valueChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.angle2_spin, 2, 1)

            layout.addLayout(grid)

            self.reversed_check = QtWidgets.QCheckBox("Reversed")
            self.reversed_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.reversed_check)
            self.midplane_check = QtWidgets.QCheckBox("Midplane")
            self.midplane_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.midplane_check)

            self.recompute_check = QtWidgets.QCheckBox(
                "Recompute on change (live preview)")
            self.recompute_check.setChecked(True)
            self.recompute_check.setToolTip(
                "When off, parameter edits do nothing visible until "
                "OK — the stock panel goes dead the same way (S13).")
            self.recompute_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.recompute_check)

            self.volume_label = QtWidgets.QLabel()
            layout.addWidget(self.volume_label)
            layout.addStretch(1)

            self.form = form
            self._plane_entries = []  # (label, (obj, subname))
            self._axis_entries = []  # (label, axis_ref)

        # -- axis ---------------------------------------------------------
        def _refresh_axis_combo(self):
            """Rebuild the standard-axis list (sketch H/V entries
            appear once a profile sketch exists)."""
            self._applying = True
            try:
                self._axis_entries = [("Standard axis…", None)]
                self._axis_entries += axis_candidates(
                    self.doc, self.body, self.sketch)
                self.axis_combo.clear()
                for label, _ref in self._axis_entries:
                    self.axis_combo.addItem(label)
                self._update_axis_button()
            finally:
                self._applying = False

        def _update_axis_button(self):
            if self.axis is None:
                self.axis_btn.setText("Select")
            else:
                self.axis_btn.setText(axis_label(
                    self.axis, self.doc, self.body, self.sketch))
            self.axis_clear_btn.setEnabled(self.axis is not None)
            # Keep the list in step with a canvas pick: a standard
            # axis shows its entry, a canvas edge resets to the
            # placeholder.
            try:
                idx = 0
                for i, (_label, ref) in enumerate(self._axis_entries):
                    if (ref is not None and self.axis is not None
                            and ref[0] == self.axis[0]
                            and ref[1] == self.axis[1]):
                        idx = i
                        break
                self._applying = True
                try:
                    self.axis_combo.setCurrentIndex(idx)
                finally:
                    self._applying = False
            except Exception:
                pass

        def _on_axis_button(self):
            # Arm canvas axis picking: the solid must be VISIBLE
            # (architect SF-3) — the axis is often a model edge on it.
            self._set_pick_row("axis")
            self.status_label.setText(
                "Click an edge in the canvas to use it as the revolve "
                "axis, or pick a standard axis from the list below. "
                "The dialog waits until you do.")

        def _on_clear_axis(self):
            self.axis = None
            self._sync_feature()
            self._update_axis_button()
            self._update_ok_button()
            self._refresh_status()

        def _clear_input_for_body_change(self):
            """Piece 8: the axis belonged to the old Body (a model
            edge on its solid, or one of its Body axes) — clear it
            with the profile."""
            super()._clear_input_for_body_change()
            self.axis = None
            try:
                self._update_axis_button()
            except Exception:
                pass

        def _on_axis_combo(self, index):
            if self._applying:
                return
            if index <= 0 or index >= len(self._axis_entries):
                # Placeholder: arm canvas picking.
                self._on_axis_button()
                return
            ref = self._axis_entries[index][1]
            # F5: a perpendicular axis is refused inline, with the
            # reason — the feature would only go Invalid later.
            reason = axis_refusal_reason(ref, self._current_profile())
            if reason is not None:
                self.status_label.setText(reason)
                self._update_axis_button()  # restores the previous pick
                return
            self.axis = ref
            self._set_pick_row("axis")
            self._sync_feature()
            self._update_axis_button()
            self._update_ok_button()
            self._refresh_status()
            self._focus_angle_if_valid()

        def _current_profile(self):
            """The profile the axis rule checks against: the sketch
            object, or the (feature, sub) face ref (F2), or None."""
            if self._face_profile is not None:
                return self._face_profile
            return self.sketch

        def _recheck_axis_for_profile(self):
            """After the profile changes, drop an axis that cannot
            revolve it — the axis was picked when there was no
            profile (or a different one) to check against.  Returns
            the refusal reason when the axis was dropped, else None.
            Only clears the panel's axis choice; the feature keeps
            its stale axis until a new one is picked, exactly as
            after Clear (OK stays greyed while no axis is set)."""
            if self.axis is None or not self._has_profile():
                return None
            reason = axis_refusal_reason(self.axis,
                                         self._current_profile())
            if reason is None:
                return None
            self.axis = None
            self._update_axis_button()
            return reason

        def _finish_restore(self):
            # F5: a sketch round-trip can leave an axis that cannot
            # revolve the profile that came back (a new sketch on a
            # different plane) — drop it with the reason instead of
            # leaving the feature Invalid behind a generic message.
            super()._finish_restore()
            reason = self._recheck_axis_for_profile()
            if reason is not None:
                self._sync_feature()
                self._update_ok_button()
                self.status_label.setText(
                    reason + " The previous axis was dropped — pick "
                    "an axis that runs along this profile's plane.")

        def _try_axis_pick(self, target, sub):
            """Apply an axis pick; True when the axis changed.

            Accepts a linear edge (sketch or model) or an origin
            axis line.  Origin lines normalise to (line, "") whatever
            subelement the click reported.  An arc/curve edge is not
            a valid axis and reports why inline.
            """
            if target.isDerivedFrom("App::Line"):
                ref = (target, "")
            elif isinstance(sub, str) and sub.startswith("Edge"):
                ref = (target, sub)
            else:
                return False
            if resolve_axis(ref) is None:
                self.status_label.setText(
                    "That edge cannot be a revolve axis — pick a "
                    "straight edge (a line, not an arc or curve).")
                return False
            # F5: a perpendicular axis is refused inline, with
            # the reason — the same rule as the combo path.
            reason = axis_refusal_reason(ref, self._current_profile())
            if reason is not None:
                self.status_label.setText(reason)
                return False
            if (self.axis is not None and self.axis[0] == ref[0]
                    and self.axis[1] == ref[1]):
                return False  # already the axis
            self.axis = ref
            self._set_pick_row("axis")
            return True

        def _focus_angle_if_valid(self):
            # QA SF-4 (P1 Length analogue): the Angle field takes
            # focus when profile + axis become valid, so the angle
            # can be typed with no extra click — and the counted
            # flow stays honest.
            if self._is_valid():
                try:
                    self.angle_spin.setFocus()
                except Exception:
                    pass

        # -- picks --------------------------------------------------------
        def _on_canvas_pick(self, target, sub):
            if self._applying or self._closed:
                return
            # F3: while the plane face-pick is armed, canvas picks
            # are plane picks, not profile picks.
            if self._try_plane_pick(target, sub):
                return
            sub = sub if isinstance(sub, str) else ""
            # F2: the pick filter refuses inline, with the reason in
            # the status line — never silently re-routed.
            allowed, kind = self._filter_allows(target, sub)
            if not allowed:
                self.status_label.setText(self._filter_refusal(kind))
                return
            # Profile: a sketch region, the whole sketch (tree
            # click), or a solid face (F2).  Dispatch is by
            # subelement type, as in Modern: a region click is a
            # profile pick, an edge click an axis pick — no arming
            # click between them.
            if sub.startswith("InternalFace") or (
                    sub == ""
                    and target.isDerivedFrom("Sketcher::SketchObject")) or (
                    sub.startswith("Face")
                    and target.isDerivedFrom("Part::Feature")):
                if self._try_profile_pick(target, sub):
                    # F5: the new profile may not admit the axis
                    # picked earlier — drop it with the reason.
                    axis_reason = self._recheck_axis_for_profile()
                    self._restore_hidden_for_pick()
                    self._sync_feature()
                    # P3: keep every picked region highlighted (see
                    # the Extrude panel).
                    self._sync_region_selection()
                    self._update_profile_button()
                    self._refresh_axis_combo()
                    self._update_ok_button()
                    self._refresh_status()
                    if axis_reason is not None:
                        self.status_label.setText(
                            axis_reason + " The previous axis was "
                            "dropped — pick an axis that runs along "
                            "this profile's plane.")
                    self._focus_angle_if_valid()
                return
            # Axis: a linear edge (sketch or model) or an origin
            # axis line.
            if sub.startswith("Edge") or target.isDerivedFrom("App::Line"):
                if self._try_axis_pick(target, sub):
                    self._sync_feature()
                    self._update_axis_button()
                    self._update_ok_button()
                    self._refresh_status()
                    self._focus_angle_if_valid()
                return
            if target.isDerivedFrom("Part::Feature"):
                self.status_label.setText(
                    "Pick a sketch region or a solid face for the "
                    "profile, or an edge for the axis.")

        def _on_canvas_unpick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            if (sub.startswith("InternalFace") or sub == ""
                    or (sub.startswith("Face")
                        and target.isDerivedFrom("Part::Feature"))):
                if not self._try_profile_unpick(target, sub):
                    return
                self._sync_feature()
                # P3: drop the unpicked region's canvas highlight.
                self._sync_region_selection()
                if self.sketch is None:
                    self._hide_solid_for_pick()
                self._update_profile_button()
                self._refresh_axis_combo()
                self._update_ok_button()
                self._refresh_status()
                return
            if sub.startswith("Edge") or target.isDerivedFrom("App::Line"):
                if target.isDerivedFrom("App::Line"):
                    ref = (target, "")
                else:
                    ref = (target, sub)
                if (self.axis is not None and self.axis[0] == ref[0]
                        and self.axis[1] == ref[1]):
                    self.axis = None
                    self._sync_feature()
                    self._update_axis_button()
                    self._update_ok_button()
                    self._refresh_status()

        # -- operation + feature sync --------------------------------------
        def _revolve_type(self):
            type_map = {"Angle": "Angle",
                        "Two angles": "?TwoAngles"}
            return type_map.get(self.type_combo.currentText(), "Angle")

        def _resolved_operation(self):
            """("Join" | "Cut" | "NewBody", auto: bool)."""
            choice = self.operation_combo.currentText()
            if choice != "Automatic":
                return ({"Join": "Join", "Cut": "Cut",
                         "New Body": "NewBody"}[choice], False)
            if self._face_profile is not None:
                # F2: revolve the picked face about the chosen axis
                # — the same three-way rule as a sketch profile.
                if self.axis is None:
                    return ("NewBody", True)
                op = detect_operation_revolve_faces(
                    self.body, self._profile_faces(), self.axis,
                    self.angle_spin.value(), self.angle2_spin.value(),
                    self._revolve_type(), self.reversed_check.isChecked(),
                    self.midplane_check.isChecked(),
                    feature=self.feature)
                return (op, True)
            if self.sketch is None or self.axis is None:
                return ("NewBody", True)
            op = detect_operation_revolve(
                self.body, self.sketch, self._subs, self.axis,
                self.angle_spin.value(), self.angle2_spin.value(),
                self._revolve_type(), self.reversed_check.isChecked(),
                self.midplane_check.isChecked(),
                feature=self.feature)
            return (op, True)

        def _sync_feature(self):
            """Make the feature object match the resolved operation.

            Join / New Body -> PartDesign::Revolution; Cut ->
            PartDesign::Groove, with the SAME parameters (measured:
            Groove with identical params cuts exactly the interval
            Revolution adds — unlike Pad/Pocket, no mirror mapping).
            "New Body" stays in this Body for Piece 2 (same as P1:
            a disjoint second solid is valid on 26.3; the second
            Body object is Piece 7's opt-in New-Body checkbox).
            With no profile or no
            axis yet there is nothing to compute: apply the preview
            colour and return WITHOUT recomputing, so a Revolution
            with no axis does not log a spurious error.
            """
            if not self._has_profile() or self.axis is None:
                self._apply_preview_color()
                return
            op, _auto = self._resolved_operation()
            want_kind = "Groove" if op == "Cut" else "Revolution"
            want_body = self.body
            if (self._feature_kind != want_kind
                    or self._feature_body != want_body):
                self._replace_feature(want_kind, want_body)
            else:
                self._apply_params()
            self._apply_preview_color()
            if self.recompute_check.isChecked():
                try:
                    self.doc.recompute()
                except Exception:
                    pass

        def _replace_feature(self, kind, body):
            # Piece 9: never replace the feature while its profile
            # link is broken — the new object would profile from the
            # renumbered region (probe3) and the loud failure would
            # silently become a wrong feature. The panel stays on the
            # old feature with the breakage message until the user
            # re-picks a profile or Cancels.
            if self._profile_broken_reason() is not None:
                return
            old = self.feature
            try:
                if old is not None:
                    try:
                        old.ViewObject.showPreview(False)
                    except Exception:
                        pass
                    self.doc.removeObject(old.Name)
            except Exception:
                pass
            if kind == "Groove":
                feat = self.doc.addObject("PartDesign::Groove", "Groove")
            else:
                feat = self.doc.addObject("PartDesign::Revolution",
                                          "Revolution")
            body.addObject(feat)
            self._set_feature(feat)  # notifies listeners (SF-4)
            self._feature_kind = kind
            self._feature_body = body
            self._apply_params()
            try:
                feat.ViewObject.showPreview(True)
            except Exception:
                pass

        def _apply_params(self):
            if self.feature is None:
                return
            self._clear_apply_error()
            # Piece 7: the profile link goes through the shared
            # helper — the ShapeBinder when one carries a
            # cross-Body sketch, else (sketch, subs) / the sketch.
            self._set_feature_profile()
            if self._apply_error is not None:
                return
            if self.axis is not None:
                try:
                    obj, sub = self.axis
                    self.feature.ReferenceAxis = (obj, [sub])
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not set the revolve axis (%s): %s"
                        % (self.axis, exc))
                    return
            try:
                # Groove takes the identical parameters (probe4).
                self.feature.Type = self._revolve_type()
                self.feature.Angle = float(self.angle_spin.value())
                self.feature.Angle2 = float(self.angle2_spin.value())
                self.feature.Reversed = bool(
                    self.reversed_check.isChecked())
                self.feature.Midplane = bool(
                    self.midplane_check.isChecked())
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not apply Revolve settings (Type=%r, "
                    "Angle=%.3f, Angle2=%.3f): %s"
                    % (self._revolve_type(), self.angle_spin.value(),
                       self.angle2_spin.value(), exc))

        def _clone_feature_to_body(self, new_body, binder):
            """Clone this panel's Revolution into ``new_body``
            (Piece 7 New-Body move): same params, ``binder`` as the
            profile. The axis reference rides along unchanged — a
            sketch/model axis from the old Body is a cross-Body link
            of the same class as the profile (works headless with an
            out-of-scope warning, probe3). Returns None when the
            feature is not a Revolution (a Groove cannot be a New
            Body — Cut implies intersection).
            """
            if self._feature_kind != "Revolution":
                return None
            try:
                feat = self.doc.addObject("PartDesign::Revolution",
                                          "Revolution")
                new_body.addObject(feat)
                feat.Profile = binder
                if self.axis is not None:
                    obj, sub = self.axis
                    feat.ReferenceAxis = (obj, [sub])
                feat.Type = self._revolve_type()
                feat.Angle = float(self.angle_spin.value())
                feat.Angle2 = float(self.angle2_spin.value())
                feat.Reversed = bool(self.reversed_check.isChecked())
                feat.Midplane = bool(self.midplane_check.isChecked())
                return feat
            except Exception:
                return None

        # -- parameters / live preview ------------------------------------
        def _is_valid(self):
            if not self._has_profile() or self.axis is None:
                return False
            if self._face_profile is not None:
                pass  # a face is closed by construction
            elif self._subs:
                pass  # a region is closed by construction
            elif not sketch_fully_closed(self.sketch):
                return False
            type_ = self._revolve_type()
            if type_ == "Angle":
                if self.angle_spin.value() <= 0.0:
                    return False
            else:
                if (self.angle_spin.value() <= 0.0
                        and self.angle2_spin.value() <= 0.0):
                    return False
            # S11: a profile crossing the axis (or any other bad
            # setting) fails the recompute — OK greys with the inline
            # reason instead of failing at accept().  Only consulted
            # while live preview is on: with recompute off the feature
            # is never computed, so its validity is stale and OK must
            # stay usable (accept() recomputes and refuses if invalid).
            if self.recompute_check.isChecked():
                if self.feature is not None and not self.feature.isValid():
                    return False
            return True

        def _refresh_status(self):
            # Piece 9: a profile link broken by a sketch edit says so
            # loudly instead of the normal status.
            if self._refresh_status_broken():
                return
            # F4 (D6): a commit-path write failed loudly — the status
            # shows the failure instead of the stale normal status.
            if self._refresh_status_apply_error():
                return
            op, auto = self._resolved_operation()
            op_names = {"Join": "Join", "Cut": "Cut", "NewBody": "New Body"}
            # Angle 2 is live only for the two-angle type.
            self.angle2_spin.setEnabled(
                self._revolve_type() == "?TwoAngles")
            if not self._has_profile():
                if find_sketches(self.doc, self.body):
                    msgs = ["Click a sketch region or a solid face in "
                            "the canvas to select the profile — the "
                            "dialog waits here until you do."]
                    if self._hidden_for_pick:
                        msgs.append("The existing solid is hidden while "
                                    "you pick, so the regions are visible.")
                else:
                    msgs = ["No sketch yet — pick a plane above and "
                            "press “New sketch”, or draw a sketch first."]
                self.operation_label.setText("Operation: —")
            elif self.axis is None:
                if self._face_profile is not None:
                    # F2: a face is closed by construction.
                    faces = self._profile_faces()
                    area = sum(f.Area for f in faces) if faces else 0.0
                    msgs = ["1 profile · Area: %.1f mm² — now pick an "
                            "axis: click an edge in the canvas, or "
                            "choose a standard axis from the list."
                            % area]
                elif not self._subs and not sketch_fully_closed(self.sketch):
                    msgs = ["Sketch “%s” has an open wire — the gap is "
                            "named in the Gap section below, with "
                            "one-click fixes; or pick a region instead."
                            % self.sketch.Label]
                else:
                    faces = profile_faces(self.sketch, self._subs)
                    area = sum(f.Area for f in faces) if faces else 0.0
                    n = self._profile_count()
                    msgs = ["%d profile%s · Area: %.1f mm² — now pick "
                            "an axis: click an edge in the canvas, or "
                            "choose a standard axis from the list."
                            % (n, "s" if n != 1 else "", area)]
                self.operation_label.setText("Operation: —")
            else:
                if self._face_profile is not None:
                    # F2: a face is closed by construction and cannot
                    # cross the axis in the sketch sense — the stock
                    # feature still fails loud if the swept face hits
                    # the axis, and the invalid message below covers
                    # that via the feature's own isValid().
                    faces = self._profile_faces()
                    area = sum(f.Area for f in faces) if faces else 0.0
                    msgs = ["1 profile · Area: %.1f mm² · Axis: %s "
                            "— adjust the angle, the preview updates "
                            "as you type."
                            % (area, axis_label(self.axis, self.doc,
                                                self.body, self.sketch))]
                elif not self._subs and not sketch_fully_closed(self.sketch):
                    msgs = ["Sketch “%s” has an open wire — the gap is "
                            "named in the Gap section below, with "
                            "one-click fixes; or pick a region instead."
                            % self.sketch.Label]
                elif (self.feature is not None
                        and self.recompute_check.isChecked()
                        and not self.feature.isValid()):
                    # F5: a perpendicular axis fails the recompute —
                    # name it (the pick-time refusal is the first
                    # line of defence; this covers an axis set before
                    # the profile changed).
                    axis_reason = axis_refusal_reason(
                        self.axis, self._current_profile())
                    if axis_reason is not None:
                        msgs = [axis_reason]
                    elif profile_crosses_axis(self.sketch, self._subs,
                                              self.axis):
                        msgs = ["The profile crosses the revolve axis, "
                                "so the feature cannot build — pick a "
                                "different axis (an edge on the far "
                                "side, or the other sketch axis) or "
                                "move the profile clear of the axis."]
                    else:
                        msgs = ["The feature is not valid with these "
                                "settings — check the axis and the "
                                "angle; the preview shows nothing "
                                "until it builds."]
                else:
                    faces = profile_faces(self.sketch, self._subs)
                    area = sum(f.Area for f in faces) if faces else 0.0
                    n = self._profile_count()
                    msgs = ["%d profile%s · Area: %.1f mm² · Axis: %s "
                            "— adjust the angle, the preview updates "
                            "as you type."
                            % (n, "s" if n != 1 else "", area,
                               axis_label(self.axis, self.doc, self.body,
                                          self.sketch))]
                if auto:
                    if op == "Cut":
                        self.operation_label.setText(
                            "Operation: Cut (auto — intersects the "
                            "existing solid; preview is red)")
                    elif op == "Join":
                        self.operation_label.setText(
                            "Operation: Join (auto — touches the "
                            "existing solid without overlapping)")
                    else:
                        self.operation_label.setText(
                            "Operation: New Body (auto — the new volume "
                            "touches nothing)")
                else:
                    self.operation_label.setText(
                        "Operation: %s (manual override)"
                        % op_names[op])
            self.status_label.setText(" ".join(msgs))
            vol = pad_volume(self.feature) if self.feature is not None else None
            if vol is not None:
                self.volume_label.setText("Volume: %.1f mm³" % vol)
            elif self.sketch is not None and self.axis is not None:
                self.volume_label.setText(
                    "Volume: — (feature is not valid with these settings)")
            else:
                self.volume_label.setText("Volume: —")
            self._update_profile_button()
            self._update_axis_button()
            self._refresh_new_body_offer()
            self._update_ok_button()

        # -- Piece 5: param snapshot / restore -------------------------
        def _snapshot_params(self):
            return {
                "type": self.type_combo.currentText(),
                "angle": self.angle_spin.value(),
                "angle2": self.angle2_spin.value(),
                "reversed": bool(self.reversed_check.isChecked()),
                "midplane": bool(self.midplane_check.isChecked()),
                "axis": ((self.axis[0].Name, self.axis[1])
                         if self.axis is not None else None),
            }

        def _restore_params(self, params):
            try:
                idx = self.type_combo.findText(
                    params.get("type") or "Angle")
                if idx >= 0:
                    self.type_combo.setCurrentIndex(idx)
            except Exception:
                pass
            try:
                self.angle_spin.setValue(float(params.get("angle", 360.0)))
            except Exception:
                pass
            try:
                self.angle2_spin.setValue(float(params.get("angle2", 0.0)))
            except Exception:
                pass
            try:
                self.reversed_check.setChecked(
                    bool(params.get("reversed", False)))
                self.midplane_check.setChecked(
                    bool(params.get("midplane", False)))
            except Exception:
                pass
            axis = params.get("axis")
            if axis:
                try:
                    obj = self.doc.getObject(axis[0])
                    if obj is not None:
                        self.axis = (obj, axis[1])
                    else:
                        self.axis = None
                except Exception:
                    self.axis = None
            self._update_axis_button()

        def _focus_param_field(self):
            try:
                self.angle_spin.setFocus()
            except Exception:
                pass

    class GuidedPocketPanel(GuidedPanelBase):
        """Python TaskDialog driving PartDesign::Pocket (Piece 6a).

        The standalone Guided Pocket command — not a duplicate of
        the P1 Cut path (which creates a Pocket only as the Cut
        flavour of Extrude).  Behaviour:

        * The dialog opens EMPTY: Profiles "Select", OK GREYED until
          the input is valid.  It never errors on incomplete input —
          it waits (recording §4 C-5).  The profile is picked INSIDE
          the panel, in the canvas (region click → InternalFaceN,
          several clicks accumulate; whole-sketch via tree click) —
          and an ALREADY-USED sketch is accepted as the profile
          without re-prompting (plan §1(b): the same sketch that
          drove the Pad drives the Pocket; only a genuinely
          cross-Body sketch is offered via ShapeBinder (Piece 7).
        * The cut DIRECTION is shown in the panel: which side of the
          sketch plane the cut goes, with the Reversed control
          visible next to it.  A Pocket cuts -normal by default
          (Dec 5 finding), so the panel defaults Reversed ON — the
          canonical case (sketch at z=0, solid above) cuts into the
          solid, the same direction the P1 Cut path already produces
          for that geometry.
        * The headline check: the removed volume is computed
          geometrically (tool ∩ base, see pocket_removed_volume) and
          shown; when it is zero the panel says so inline ("This
          direction removes nothing — flip Reversed to cut the other
          way") and OK stays GREYED instead of silently succeeding
          (stock PartDesign calls a no-op Pocket valid — measured
          Dec 5).  Flipping Reversed clears the warning and the cut
          proceeds.  With no solid to cut yet, OK is likewise greyed
          with "No solid to cut yet — extrude a solid first".
        * Type list is Dimension / Through all.  There is no
          "Two dimensions": Pocket "?TwoLengths" is invalid on 26.3
          in every SideType combination ("Resulting fused extrusion
          is null", measured Dec 5), so no two-sided Pocket is
          offered in v1.
        * Live preview: the Pocket preview is RED (Cut), same as the
          P1 Cut path; Depth/Type/Reversed/Midplane update it from
          the first keystroke.  No feature replacement ever happens
          (always a Pocket), so _feature_kind is constant.
        """

        def __init__(self, doc, body, feature):
            super().__init__(doc, body, feature)
            self._command_name = "Modern Pocket"
            self._panel_kind = "pocket"
            # Always a Pocket — no Pad <-> Pocket replacement as in
            # Extrude, so _feature_kind never changes after this.
            self._feature_kind = "Pocket"
            # Profile state (shared base helpers own the mutation).
            self.sketch = None
            self._subs = []  # ["InternalFaceN", ...] or [] = whole sketch
            self._edit_sketch = None  # sketch "Edit sketch…" opens
            # Pick rows (architect SF-3): the profile row hides the
            # solid while picking.
            self._register_pick_row("profile", hide_solid=True)
            self._build_form()
            self._refresh_profile_section()
            self._update_ok_button()
            self._refresh_status()
            try:
                self.feature.ViewObject.showPreview(True)
            except Exception:
                pass
            # F1: sketches stay exactly as the user left them — a
            # hidden sketch is never re-shown by a panel open.
            # A visible sketch is clickable as before; a hidden
            # one is picked from the tree, or a new sketch is made.
            # The existing solid would occlude the sketch regions in
            # the canvas (its top face sits over them), so while no
            # profile is picked yet the solid is hidden — the regions
            # become visible and clickable. It returns the moment a
            # profile is picked, or on Cancel / leaving for the sketch.
            self._hide_solid_for_pick()

        # -- form ---------------------------------------------------------
        def _build_form(self):
            form = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(form)

            title = QtWidgets.QLabel("<b>Modern Pocket</b>")
            layout.addWidget(title)

            # Target Body (architect SF-5): the panel shows which Body
            # it targeted — and offers the picker below (Piece 8)
            # when several Bodies exist and none is active.
            self.body_label = QtWidgets.QLabel(
                "Body: %s" % self.body.Label)
            layout.addWidget(self.body_label)
            # Piece 8: the Body picker row (shown only when the
            # target is ambiguous — several Bodies, none active).
            layout.addWidget(self._create_body_picker_section())

            self.status_label = QtWidgets.QLabel()
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # Profiles row — Modern: "Profiles: Select" until picked.
            layout.addWidget(QtWidgets.QLabel("Profiles:"))
            prof_row = QtWidgets.QHBoxLayout()
            self.profile_btn = QtWidgets.QPushButton("Select")
            self.profile_btn.setToolTip(
                "Click a sketch region or a solid face in the "
                "canvas to select the profile. Several clicks "
                "accumulate (\"N selected\"). A sketch already "
                "used by another feature works — it is reused, "
                "not re-prompted.")
            self.profile_btn.clicked.connect(self._on_profile_button)
            prof_row.addWidget(self.profile_btn, 1)
            self.clear_btn = QtWidgets.QPushButton("Clear")
            self.clear_btn.setToolTip("Clear the profile selection.")
            self.clear_btn.clicked.connect(self._on_clear_profile)
            prof_row.addWidget(self.clear_btn)
            layout.addLayout(prof_row)
            layout.addWidget(self._create_filter_row())
            layout.addWidget(self._create_binder_section())
            layout.addWidget(self._create_region_section())
            layout.addWidget(self._create_gap_section())

            plane_row = QtWidgets.QHBoxLayout()
            plane_row.addWidget(QtWidgets.QLabel("New sketch on:"))
            self.plane_combo = QtWidgets.QComboBox()
            plane_row.addWidget(self.plane_combo, 1)
            self.new_sketch_btn = QtWidgets.QPushButton("New sketch")
            self.new_sketch_btn.setToolTip(
                "Create a sketch on the chosen plane and draw it — "
                "closing the sketch returns here with the sketch "
                "already the profile.")
            self.new_sketch_btn.clicked.connect(self._on_new_sketch)
            plane_row.addWidget(self.new_sketch_btn)
            layout.addLayout(plane_row)

            self.edit_sketch_btn = QtWidgets.QPushButton("Edit sketch…")
            self.edit_sketch_btn.setToolTip(
                "Close this panel (the pocket stays) and open the "
                "sketch to draw. Closing the sketch returns to this "
                "panel with the sketch already the profile.")
            self.edit_sketch_btn.clicked.connect(self._on_edit_sketch)
            layout.addWidget(self.edit_sketch_btn)

            # Operation row — a Pocket is always a Cut; the combo
            # exists (disabled, single entry) so the shared snapshot
            # code, which reads operation_combo, keeps working.
            op_row = QtWidgets.QHBoxLayout()
            op_row.addWidget(QtWidgets.QLabel("Operation:"))
            self.operation_combo = QtWidgets.QComboBox()
            self.operation_combo.addItems(["Cut"])
            self.operation_combo.setEnabled(False)
            op_row.addWidget(self.operation_combo, 1)
            layout.addLayout(op_row)
            self.operation_label = QtWidgets.QLabel()
            self.operation_label.setWordWrap(True)
            layout.addWidget(self.operation_label)

            # Direction row — which way the cut goes, and what it
            # removes.  This is the headline of the piece: the
            # direction is SHOWN, not left to the stock default.
            self.direction_label = QtWidgets.QLabel()
            self.direction_label.setWordWrap(True)
            layout.addWidget(self.direction_label)

            # Parameters — Depth 5.0 pre-filled (the corpus pocket);
            # Reversed ON by default so the canonical case cuts into
            # the solid (see the class docstring).
            layout.addWidget(QtWidgets.QLabel("Pocket:"))
            grid = QtWidgets.QGridLayout()

            grid.addWidget(QtWidgets.QLabel("Type:"), 0, 0)
            self.type_combo = QtWidgets.QComboBox()
            self.type_combo.addItems(["Dimension", "Through all"])
            self.type_combo.currentIndexChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.type_combo, 0, 1)

            grid.addWidget(QtWidgets.QLabel("Depth:"), 1, 0)
            self.depth_spin = QtWidgets.QDoubleSpinBox()
            self.depth_spin.setRange(0.0, 100000.0)
            self.depth_spin.setValue(5.0)
            self.depth_spin.setSuffix(" mm")
            self.depth_spin.setDecimals(3)
            self.depth_spin.valueChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.depth_spin, 1, 1)

            layout.addLayout(grid)

            self.reversed_check = QtWidgets.QCheckBox("Reversed")
            self.reversed_check.setChecked(True)
            self.reversed_check.setToolTip(
                "Which side of the sketch plane the cut goes. "
                "Unchecked cuts below the sketch plane (−normal, "
                "the stock default); checked cuts above it (+normal, "
                "into the solid on the corpus geometry).")
            self.reversed_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.reversed_check)
            self.midplane_check = QtWidgets.QCheckBox("Midplane")
            self.midplane_check.setToolTip(
                "Split the depth either side of the sketch plane.")
            self.midplane_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.midplane_check)

            self.recompute_check = QtWidgets.QCheckBox(
                "Recompute on change (live preview)")
            self.recompute_check.setChecked(True)
            self.recompute_check.setToolTip(
                "When off, parameter edits do nothing visible until "
                "OK — the stock panel goes dead the same way (S13).")
            self.recompute_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.recompute_check)

            self.volume_label = QtWidgets.QLabel()
            layout.addWidget(self.volume_label)
            layout.addStretch(1)

            self.form = form
            self._plane_entries = []  # (label, (obj, subname))

        # -- profile (shared behaviour lives in GuidedPanelBase) -------
        def _on_canvas_pick(self, target, sub):
            if self._applying or self._closed:
                return
            # F3: while the plane face-pick is armed, canvas picks
            # are plane picks, not profile picks.
            if self._try_plane_pick(target, sub):
                return
            # F2: the pick filter refuses inline, with the reason in
            # the status line — never silently re-routed.
            allowed, kind = self._filter_allows(target, sub)
            if not allowed:
                self.status_label.setText(self._filter_refusal(kind))
                return
            if self._try_profile_pick(target, sub):
                self._restore_hidden_for_pick()
                self._sync_feature()
                # P3: keep every picked region highlighted in the
                # canvas — a plain canvas click would otherwise leave
                # only the last-clicked region selected in the view
                # while the panel holds several.
                self._sync_region_selection()
                self._update_profile_button()
                self._update_ok_button()
                self._refresh_status()
                # QA SF-4: the Depth field takes focus when the profile
                # becomes valid, so typing goes straight there — no extra
                # click on the field, and the counted flow is honestly
                # 4 actions (open, region click, type, OK).
                if self._is_valid():
                    try:
                        self.depth_spin.setFocus()
                    except Exception:
                        pass
                return
            # Unconsumed: the base helper owns no message for edge
            # subs, so the panel says it here.
            if target.isDerivedFrom("Sketcher::SketchObject"):
                if sub.startswith("Edge"):
                    self.status_label.setText(
                        "Pick a closed region (the face), not an edge — "
                        "click inside the rectangle.")
            elif target.isDerivedFrom("Part::Feature"):
                self.status_label.setText(
                    "Pick a sketch region or a solid face for the "
                    "profile — not an edge or a vertex.")

        def _on_canvas_unpick(self, target, sub):
            if self._applying or self._closed:
                return
            if not self._try_profile_unpick(target, sub):
                return
            self._sync_feature()
            # P3: drop the unpicked region's canvas highlight.
            self._sync_region_selection()
            if self.sketch is None:
                self._hide_solid_for_pick()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        # -- operation + feature sync --------------------------------------
        def _pocket_type(self):
            type_map = {"Dimension": "Length",
                        "Through all": "ThroughAll"}
            return type_map.get(self.type_combo.currentText(), "Length")

        def _resolved_operation(self):
            """("Cut", False) — a Pocket is always a Cut."""
            return ("Cut", False)

        def _removed_volume(self):
            """Volume the current params would remove (see
            pocket_removed_volume): float, 0.0 when the tool misses
            the solid, None when there is no solid or no tool."""
            if self._face_profile is not None:
                # F2: the tool is built from the picked face along
                # its normal; the origin is the face's centre of
                # mass (the ThroughAll extent reference).
                faces = self._profile_faces()
                if not faces:
                    return None
                return pocket_removed_volume_faces(
                    self.body, faces, self._profile_normal(),
                    faces[0].CenterOfMass,
                    self.depth_spin.value(), 0.0, self._pocket_type(),
                    self.reversed_check.isChecked(),
                    self.midplane_check.isChecked(),
                    feature=self.feature)
            if self.sketch is None:
                return None
            return pocket_removed_volume(
                self.body, self.sketch, self._subs,
                self.depth_spin.value(), 0.0, self._pocket_type(),
                self.reversed_check.isChecked(),
                self.midplane_check.isChecked(),
                feature=self.feature)

        def _direction_text(self):
            """(direction line, removed volume or None) for the
            status area.  The direction is stated as a side of the
            sketch plane, with the removed volume when it is known.
            """
            type_ = self._pocket_type()
            depth = self.depth_spin.value()
            reversed_ = self.reversed_check.isChecked()
            midplane = self.midplane_check.isChecked()
            # F2: a face profile cuts from the face plane, not a
            # sketch plane — the direction line says which.
            plane = ("face plane" if self._face_profile is not None
                     else "sketch plane")
            if type_ == "ThroughAll":
                if reversed_:
                    text = ("Direction: through all, above the %s "
                            "(+normal)" % plane)
                else:
                    text = ("Direction: through all, below the %s "
                            "(−normal)" % plane)
            elif midplane:
                text = ("Direction: cuts %.1f mm each side of the "
                        "%s" % (depth, plane))
            elif reversed_:
                text = ("Direction: cuts %.1f mm above the %s "
                        "(+normal)" % (depth, plane))
            else:
                text = ("Direction: cuts %.1f mm below the %s "
                        "(−normal)" % (depth, plane))
            return text, self._removed_volume()

        def _sync_feature(self):
            """Make the feature object match the panel's input.

            Always a Pocket — the panel's params ARE the Pocket's
            params (no Pad/Pocket mirroring as in Extrude's Cut
            path), so there is no feature replacement here.  With no
            profile yet there is nothing to compute: apply the
            preview colour and return WITHOUT recomputing, so a
            Pocket with no profile does not log a spurious error.
            """
            if not self._has_profile():
                self._apply_preview_color()
                return
            self._apply_params()
            self._apply_preview_color()
            if self.recompute_check.isChecked():
                try:
                    self.doc.recompute()
                except Exception:
                    pass

        def _apply_params(self):
            if self.feature is None:
                return
            self._clear_apply_error()
            # Piece 7: the profile link goes through the shared
            # helper — the ShapeBinder when one carries a
            # cross-Body sketch, else (sketch, subs) / the sketch.
            self._set_feature_profile()
            if self._apply_error is not None:
                return
            try:
                self.feature.Type = self._pocket_type()
                self.feature.Length = float(self.depth_spin.value())
                self.feature.Length2 = 0.0
                self.feature.Reversed = bool(
                    self.reversed_check.isChecked())
                self.feature.Midplane = bool(
                    self.midplane_check.isChecked())
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not apply Pocket settings (Type=%r, "
                    "Depth=%.3f): %s"
                    % (self._pocket_type(), self.depth_spin.value(),
                       exc))

        # -- parameters / live preview ------------------------------------
        def _is_valid(self):
            if not self._has_profile():
                return False
            if self._face_profile is not None:
                pass  # a face is closed by construction
            elif self._subs:
                pass  # a region is closed by construction
            elif not sketch_fully_closed(self.sketch):
                return False
            if (self._pocket_type() == "Length"
                    and self.depth_spin.value() <= 0.0):
                return False
            # The headline check: the cut must remove something, and
            # there must be a solid to cut.  Computed geometrically
            # (tool ∩ base), so it holds with live preview off too —
            # unlike P2's feature-validity check, this does not read
            # the feature's recompute state.
            removed = self._removed_volume()
            if removed is None:
                return False
            if removed <= 1e-6:
                return False
            return True

        def _refresh_status(self):
            # Piece 9: a profile link broken by a sketch edit says so
            # loudly instead of the normal status.
            if self._refresh_status_broken():
                return
            # F4 (D6): a commit-path write failed loudly — the status
            # shows the failure instead of the stale normal status.
            if self._refresh_status_apply_error():
                return
            # Depth / Midplane are live only for the Dimension type.
            bounded = self._pocket_type() == "Length"
            self.depth_spin.setEnabled(bounded)
            self.midplane_check.setEnabled(bounded)
            self.operation_label.setText(
                "Operation: Cut (pocket — removes material)")
            if not self._has_profile():
                if find_sketches(self.doc, self.body):
                    msgs = ["Click a sketch region or a solid face in "
                            "the canvas to select the profile — the "
                            "dialog waits here until you do."]
                    if self._hidden_for_pick:
                        msgs.append("The existing solid is hidden while "
                                    "you pick, so the regions are visible.")
                else:
                    msgs = ["No sketch yet — pick a plane above and "
                            "press “New sketch”, or draw a sketch first."]
                self.direction_label.setText("Direction: —")
            else:
                if self._face_profile is not None:
                    # F2: a face is closed by construction.
                    faces = self._profile_faces()
                    area = sum(f.Area for f in faces) if faces else 0.0
                    msgs = ["1 profile · Area: %.1f mm² — adjust "
                            "the depth, the preview updates as you type."
                            % area]
                    direction, removed = self._direction_text()
                    if removed is None:
                        self.direction_label.setText(
                            direction + " — no solid to cut yet")
                        msgs.append("No solid to cut yet — extrude a "
                                    "solid first; the Pocket has nothing "
                                    "to remove.")
                    elif removed <= 1e-6:
                        self.direction_label.setText(
                            "%s — removes nothing" % direction)
                        msgs.append("This direction removes nothing — "
                                    "flip Reversed to cut the other way.")
                    else:
                        self.direction_label.setText(
                            "%s — removes %.1f mm³"
                            % (direction, removed))
                elif not self._subs and not sketch_fully_closed(self.sketch):
                    msgs = ["Sketch “%s” has an open wire — the gap is "
                            "named in the Gap section below, with "
                            "one-click fixes; or pick a region instead."
                            % self.sketch.Label]
                    self.direction_label.setText("Direction: —")
                else:
                    faces = profile_faces(self.sketch, self._subs)
                    area = sum(f.Area for f in faces) if faces else 0.0
                    n = self._profile_count()
                    msgs = ["%d profile%s · Area: %.1f mm² — adjust "
                            "the depth, the preview updates as you type."
                            % (n, "s" if n != 1 else "", area)]
                    direction, removed = self._direction_text()
                    if removed is None:
                        self.direction_label.setText(
                            direction + " — no solid to cut yet")
                        msgs.append("No solid to cut yet — extrude a "
                                    "solid first; the Pocket has nothing "
                                    "to remove.")
                    elif removed <= 1e-6:
                        self.direction_label.setText(
                            direction + " — removes nothing")
                        msgs.append("This direction removes nothing — "
                                    "flip Reversed to cut the other way.")
                    else:
                        self.direction_label.setText(
                            "%s — removes %.1f mm³"
                            % (direction, removed))
            self.status_label.setText(" ".join(msgs))
            vol = pad_volume(self.feature) if self.feature is not None else None
            if self._has_profile() and _base_shape(
                    self.body, self.feature) is None:
                # No solid to cut: the feature's own volume is the
                # tool volume (measured Dec 5: an empty-body Pocket
                # reports 500 mm³) — not a body volume, so say so.
                self.volume_label.setText(
                    "Volume: — (no solid to cut yet)")
            elif vol is not None:
                self.volume_label.setText("Volume: %.1f mm³" % vol)
            elif self._has_profile():
                self.volume_label.setText(
                    "Volume: — (feature is not valid with these settings)")
            else:
                self.volume_label.setText("Volume: —")
            self._update_profile_button()
            self._update_ok_button()

        # -- Piece 5: param snapshot / restore -------------------------
        def _snapshot_params(self):
            return {
                "type": self.type_combo.currentText(),
                "depth": self.depth_spin.value(),
                "reversed": bool(self.reversed_check.isChecked()),
                "midplane": bool(self.midplane_check.isChecked()),
            }

        def _restore_params(self, params):
            try:
                idx = self.type_combo.findText(
                    params.get("type") or "Dimension")
                if idx >= 0:
                    self.type_combo.setCurrentIndex(idx)
            except Exception:
                pass
            try:
                self.depth_spin.setValue(float(params.get("depth", 5.0)))
            except Exception:
                pass
            try:
                self.reversed_check.setChecked(
                    bool(params.get("reversed", True)))
                self.midplane_check.setChecked(
                    bool(params.get("midplane", False)))
            except Exception:
                pass

        def _focus_param_field(self):
            try:
                self.depth_spin.setFocus()
            except Exception:
                pass

    class ModernPocketCommand:
        """Guided Pocket — Modern-style pocket driving
        PartDesign::Pocket."""

        def GetResources(self):
            return {
                "MenuText": "Modern Pocket…",
                "Pixmap": "PartDesign_Pocket",
                "ToolTip": "Guided pocket: cuts a region you click "
                           "in the canvas out of the solid, with the "
                           "cut direction shown and a warning when "
                           "the direction removes nothing. Drives "
                           "PartDesign::Pocket.",
            }

        def Activated(self):
            global _active_panel
            if not _open_guided_panel("Modern_Pocket"):
                return
            doc = ensure_document()
            body = ensure_body(doc)
            # The panel opens EMPTY (recording C-3): no profile — it
            # is picked in-canvas inside the panel.  The Pocket is
            # invalid until a profile is picked; recomputing now
            # would only log a spurious error.
            doc.openTransaction("Modern Pocket")
            try:
                pocket = doc.addObject("PartDesign::Pocket", "Pocket")
                body.addObject(pocket)
                pocket.Length = 5.0
                # Reversed ON: the canonical case (sketch at the
                # bottom of the solid) cuts into the solid — the
                # same direction the P1 Cut path produces there.
                pocket.Reversed = True
            except Exception as exc:  # noqa: BLE001 - abort, report
                doc.abortTransaction()
                App.Console.PrintError(
                    "Modern_Pocket: could not create the Pocket (%s)\n"
                    % exc)
                raise
            panel = GuidedPocketPanel(doc, body, pocket)
            _active_panel = panel
            Gui.Control.showDialog(panel)
            # The task view builds the OK/Cancel buttons after
            # showDialog returns; grey OK once they exist.
            try:
                QtCore.QTimer.singleShot(0, panel._update_ok_button)
            except Exception:
                pass

        def IsActive(self):
            return True

    class GuidedHolePanel(GuidedPanelBase):
        """Python TaskDialog driving PartDesign::Hole (Piece 6b).

        The standalone Guided Hole command — the second of the four
        Piece 6 commands.  Behaviour:

        * The dialog opens EMPTY: Face "Select", Profiles "Select",
          OK GREYED until the input is valid.  It never errors on
          incomplete input — it waits (recording §4 C-5).  The hole
          position is picked INSIDE the panel, in the canvas.
        * Face pick (the fast path): click a planar face of the
          solid in the canvas — the solid stays VISIBLE for that
          row (a show-row, the P2 axis pattern) — and the panel
          creates a sketch on that face inline, attached FlatFace
          (the P5 create_sketch pattern), with a single point at
          the face centre.  The face is then the hole's position;
          the sketch is the Hole's Profile.  Picking another face
          is refused while one is set (Clear the face to pick
          another — the auto sketch is NOT deleted on Clear, it
          survives in the document and can be tree-picked back:
          the P1 "don't delete user work" rule).
        * Sketch pick (the manual path): an existing sketch with
          points can be picked instead — tree click (the reliable
          path), or a canvas click on one of its points (a Vertex
          pick selects the whole sketch) where the pick lands.  A
          Hole always uses the WHOLE sketch (its points are the
          centres); region subs are dropped.  "New sketch" / "Edit
          sketch…" are the shared P5 round-trip: draw or move
          points, close, and the panel returns with the same
          feature object and params restored.  Known limitation
          (measured Dec 5, four probes): a canvas click on a point
          sketch's Vertex does NOT land in the 26.3 debug GUI
          under Xvfb — free and attached sketches, exact projected
          point plus a +-9 px spiral, top view (0,0,-1), all miss
          — while the same click on a sketch region, a solid face,
          and a tree pick all land.  The Vertex dispatch stays (it
          fires if a Vertex pick ever arrives), but the gate tests
          the manual path by tree pick; the pick itself is a
          Sketcher view-provider question, out of scope here.
        * Diameter + depth (+ Through all) with live preview from
          the first keystroke; the preview is RED (Cut, same as
          the P1 Cut path and P6a).  DrillPoint is Flat in v1 (see
          create_guided_hole): the stock Angled default adds a
          cone past the depth, so Flat is what makes the removed
          volume exact.  Reversed defaults OFF — the stock
          default, which already cuts into the solid on the
          canonical top-face geometry.
        * The headline check (the P6a rule): the removed volume
          is computed geometrically (fused tool ∩ base, see
          hole_removed_volume) and shown; when it is zero the
          panel says so inline ("This hole removes nothing — the
          centre is off the solid, or the direction points away
          from it (flip Reversed to cut the other way)") and OK
          stays GREYED instead of silently succeeding (stock
          PartDesign calls a no-op Hole valid — measured Dec 5:
          a bottom-face sketch cuts into air, valid at 1000
          mm^3).  A centre that removes nothing while others cut
          is NAMED in the warning, with OK still enabled — the
          feature still does something.  With no solid to cut
          yet, OK is likewise greyed with "No solid to cut yet".
        * No region list and no gap section: a Hole's profile is
          points, not regions, and points have no gaps — the
          shared refresh helpers guard on the missing widgets, so
          omitting the sections is safe (verified by the gate:
          no AttributeError on any profile change).
        """

        def __init__(self, doc, body, feature):
            super().__init__(doc, body, feature)
            self._command_name = "Modern Hole"
            self._panel_kind = "hole"
            # Always a Hole — no feature replacement ever happens,
            # so _feature_kind never changes after this.
            self._feature_kind = "Hole"
            # Profile state (shared base helpers own the mutation).
            self.sketch = None
            self._subs = []  # always [] for a Hole (whole sketch)
            self._edit_sketch = None  # sketch "Edit sketch…" opens
            # Face state: (object, subname) of the picked face, and
            # the sketch auto-created on it (if any).
            self._face = None
            self._face_sketch = None
            # Sketches hidden while the face row is current (see
            # _apply_pick_visibility): (sketch, was_visible).
            self._hidden_sketches_for_face = []
            # Timer that re-asserts the solid's visibility while
            # the face row is current (see _apply_pick_visibility).
            self._face_row_timer = None
            # Pick rows (architect SF-3): the face row keeps the
            # solid VISIBLE (the face is ON the solid); the profile
            # row hides it.  The face row is registered first, so
            # it is the current row on open.
            self._register_pick_row("face", hide_solid=False)
            self._register_pick_row("profile", hide_solid=True)
            self._build_form()
            self._refresh_profile_section()
            self._update_ok_button()
            self._refresh_status()
            try:
                self.feature.ViewObject.showPreview(True)
            except Exception:
                pass
            # F1: sketches stay exactly as the user left them — a
            # hidden sketch is never re-shown by a panel open.
            # A visible sketch is clickable as before; a hidden
            # one is picked from the tree, or a new sketch is made.
            # The face row wants the solid visible (a show-row):
            # force the BaseFeature visible so its faces are
            # clickable — the P2 axis-row pattern.
            self._apply_pick_visibility()

        # -- face-row sketch visibility ---------------------------------
        def _apply_pick_visibility(self):
            """Base solid policy, plus sketch visibility per row.

            Measured Dec 5 (minimal probe): with the Pad's sketch
            visible, a canvas click at the centre of the top face
            returns the sketch's InternalFace1, not Face6 — the
            sketch region wins the pick over the solid face at the
            same screen point.  So the face row hides the body's
            sketches (the face is ON the solid, the sketches are
            only in the way), and the profile row shows them again
            (they are the pick target there).  Record/restore
            discipline mirrors _shown_for_pick/_hidden_for_pick.
            """
            super()._apply_pick_visibility()
            if self._pick_rows.get(self._current_pick_row, False):
                self._stop_face_row_timer()
                self._restore_hidden_sketches_for_face()
            else:
                self._hide_body_sketches_for_face()
                self._start_face_row_timer()

        def _start_face_row_timer(self):
            """Re-assert the solid's visibility while the face row
            is current (250 ms).

            Measured Dec 5 (visibility probe): _show_solid_for_pick
            sets the BaseFeature visible at panel open, but the
            Body view provider re-enforces "only the Tip is
            visible" ~0.3 s later, on the next view update — the
            P2 "one-shot flip, then the set sticks" finding does
            NOT hold for the Hole panel (the flip fires after the
            synchronous re-assert, so by click time the Pad is
            invisible and the face is unpickable; the gate's one
            Face6 success was timing luck).  The timer re-asserts
            after the enforcement has fired; a set made after the
            enforcement sticks (P2 dbg4), and the timer keeps it
            true through any later recompute-triggered enforcement
            while the face row is current.  It stops the moment the
            row switches to profile or the panel tears down, so it
            never fights the profile row's hide.
            """
            if self._face_row_timer is not None:
                return
            try:
                timer = QtCore.QTimer()
                timer.setInterval(250)
                timer.timeout.connect(self._reaffirm_face_row_visibility)
                timer.start()
                self._face_row_timer = timer
            except Exception:
                self._face_row_timer = None

        def _stop_face_row_timer(self):
            timer = self._face_row_timer
            self._face_row_timer = None
            if timer is not None:
                try:
                    timer.stop()
                except Exception:
                    pass

        def _reaffirm_face_row_visibility(self):
            if self._closed or self._torn_down:
                self._stop_face_row_timer()
                return
            if self._pick_rows.get(self._current_pick_row, False):
                self._stop_face_row_timer()
                return
            try:
                base = self.feature.BaseFeature
            except Exception:
                base = None
            if base is None:
                return
            try:
                vobj = base.ViewObject
                if vobj is not None and not vobj.Visibility:
                    vobj.Visibility = True
            except Exception:
                pass

        def _hide_body_sketches_for_face(self):
            for sk in find_sketches(self.doc, self.body):
                try:
                    vobj = sk.ViewObject
                    if vobj is None:
                        continue
                    if any(o is sk for o, _w in
                           self._hidden_sketches_for_face):
                        continue
                    if vobj.Visibility:
                        self._hidden_sketches_for_face.append(
                            (sk, True))
                        vobj.Visibility = False
                except Exception:
                    pass

        def _restore_hidden_sketches_for_face(self):
            for obj, was_visible in self._hidden_sketches_for_face:
                try:
                    if obj.ViewObject is not None:
                        obj.ViewObject.Visibility = bool(was_visible)
                except Exception:
                    pass
            self._hidden_sketches_for_face = []


        def _teardown(self, restore_hidden=True):
            # Never leave the body's sketches hidden after the
            # panel closes (the face row hides them while picking).
            self._stop_face_row_timer()
            self._restore_hidden_sketches_for_face()
            super()._teardown(restore_hidden=restore_hidden)

        # -- form ---------------------------------------------------------
        def _build_form(self):
            form = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(form)

            title = QtWidgets.QLabel("<b>Modern Hole</b>")
            layout.addWidget(title)

            # Target Body (architect SF-5): the panel shows which Body
            # it targeted — and offers the picker below (Piece 8)
            # when several Bodies exist and none is active.
            self.body_label = QtWidgets.QLabel(
                "Body: %s" % self.body.Label)
            layout.addWidget(self.body_label)
            # Piece 8: the Body picker row (shown only when the
            # target is ambiguous — several Bodies, none active).
            layout.addWidget(self._create_body_picker_section())

            self.status_label = QtWidgets.QLabel()
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # Face row — Modern: "Face: Select" until picked.  The
            # face is the fast path: the panel creates the centre
            # sketch on it inline.
            layout.addWidget(QtWidgets.QLabel("Face:"))
            face_row = QtWidgets.QHBoxLayout()
            self.face_btn = QtWidgets.QPushButton("Select")
            self.face_btn.setToolTip(
                "Click a planar face in the canvas — the panel "
                "creates a sketch on it with a point at the face "
                "centre, and that point is the hole centre.")
            self.face_btn.clicked.connect(self._on_face_button)
            face_row.addWidget(self.face_btn, 1)
            self.face_clear_btn = QtWidgets.QPushButton("Clear")
            self.face_clear_btn.setToolTip(
                "Clear the face (the sketch created for it stays in "
                "the document — pick it back from the tree).")
            self.face_clear_btn.clicked.connect(self._on_clear_face)
            face_row.addWidget(self.face_clear_btn)
            layout.addLayout(face_row)

            # Centre readout — where the hole goes, in sketch-plane
            # coordinates, with the hole count.
            self.centre_label = QtWidgets.QLabel()
            self.centre_label.setWordWrap(True)
            layout.addWidget(self.centre_label)

            # Profiles row — the manual path: an existing sketch
            # with points (tree click, or a canvas click on one of
            # its points).  No region list and no gap section: a
            # Hole's profile is points, not regions, and points
            # have no gaps.
            layout.addWidget(QtWidgets.QLabel("Profiles:"))
            prof_row = QtWidgets.QHBoxLayout()
            self.profile_btn = QtWidgets.QPushButton("Select")
            self.profile_btn.setToolTip(
                "Pick a sketch with points instead of a face: click "
                "it in the tree, or click one of its points in the "
                "canvas. A Hole always uses the whole sketch.")
            self.profile_btn.clicked.connect(self._on_profile_button)
            prof_row.addWidget(self.profile_btn, 1)
            self.clear_btn = QtWidgets.QPushButton("Clear")
            self.clear_btn.setToolTip("Clear the profile selection.")
            self.clear_btn.clicked.connect(self._on_clear_profile)
            prof_row.addWidget(self.clear_btn)
            layout.addLayout(prof_row)
            layout.addWidget(self._create_binder_section())

            plane_row = QtWidgets.QHBoxLayout()
            plane_row.addWidget(QtWidgets.QLabel("New sketch on:"))
            self.plane_combo = QtWidgets.QComboBox()
            plane_row.addWidget(self.plane_combo, 1)
            self.new_sketch_btn = QtWidgets.QPushButton("New sketch")
            self.new_sketch_btn.setToolTip(
                "Create a sketch on the chosen plane and draw it — "
                "closing the sketch returns here with the sketch "
                "already the profile.")
            self.new_sketch_btn.clicked.connect(self._on_new_sketch)
            plane_row.addWidget(self.new_sketch_btn)
            layout.addLayout(plane_row)

            self.edit_sketch_btn = QtWidgets.QPushButton("Edit sketch…")
            self.edit_sketch_btn.setToolTip(
                "Close this panel (the hole stays) and open the "
                "sketch to draw or move points. Closing the sketch "
                "returns to this panel with the sketch already the "
                "profile.")
            self.edit_sketch_btn.clicked.connect(self._on_edit_sketch)
            layout.addWidget(self.edit_sketch_btn)

            # Operation row — a Hole is always a Cut; the combo
            # exists (disabled, single entry) so the shared snapshot
            # code, which reads operation_combo, keeps working.
            op_row = QtWidgets.QHBoxLayout()
            op_row.addWidget(QtWidgets.QLabel("Operation:"))
            self.operation_combo = QtWidgets.QComboBox()
            self.operation_combo.addItems(["Cut"])
            self.operation_combo.setEnabled(False)
            op_row.addWidget(self.operation_combo, 1)
            layout.addLayout(op_row)
            self.operation_label = QtWidgets.QLabel()
            self.operation_label.setWordWrap(True)
            layout.addWidget(self.operation_label)

            # Direction row — which way the hole goes, and what it
            # removes.  A Hole cuts -normal by default, so the
            # stock default already cuts into the solid on the
            # canonical top-face geometry (unlike the Pocket).
            self.direction_label = QtWidgets.QLabel()
            self.direction_label.setWordWrap(True)
            layout.addWidget(self.direction_label)

            # Parameters — Diameter 5.0 / Depth 5.0 pre-filled (the
            # gate geometry); Reversed OFF by default (stock).
            layout.addWidget(QtWidgets.QLabel("Hole:"))
            grid = QtWidgets.QGridLayout()

            grid.addWidget(QtWidgets.QLabel("Type:"), 0, 0)
            self.type_combo = QtWidgets.QComboBox()
            self.type_combo.addItems(["Dimension", "Through all"])
            self.type_combo.currentIndexChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.type_combo, 0, 1)

            grid.addWidget(QtWidgets.QLabel("Diameter:"), 1, 0)
            self.diameter_spin = QtWidgets.QDoubleSpinBox()
            self.diameter_spin.setRange(0.0, 100000.0)
            self.diameter_spin.setValue(5.0)
            self.diameter_spin.setSuffix(" mm")
            self.diameter_spin.setDecimals(3)
            self.diameter_spin.valueChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.diameter_spin, 1, 1)

            grid.addWidget(QtWidgets.QLabel("Depth:"), 2, 0)
            self.depth_spin = QtWidgets.QDoubleSpinBox()
            self.depth_spin.setRange(0.0, 100000.0)
            self.depth_spin.setValue(5.0)
            self.depth_spin.setSuffix(" mm")
            self.depth_spin.setDecimals(3)
            self.depth_spin.valueChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.depth_spin, 2, 1)

            layout.addLayout(grid)

            self.reversed_check = QtWidgets.QCheckBox("Reversed")
            self.reversed_check.setChecked(False)
            self.reversed_check.setToolTip(
                "Which side of the sketch plane the hole goes. "
                "Unchecked cuts below the sketch plane (−normal, "
                "the stock default — into the solid on a top face); "
                "checked cuts above it (+normal).")
            self.reversed_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.reversed_check)

            self.recompute_check = QtWidgets.QCheckBox(
                "Recompute on change (live preview)")
            self.recompute_check.setChecked(True)
            self.recompute_check.setToolTip(
                "When off, parameter edits do nothing visible until "
                "OK — the stock panel goes dead the same way (S13).")
            self.recompute_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.recompute_check)

            self.volume_label = QtWidgets.QLabel()
            layout.addWidget(self.volume_label)
            layout.addStretch(1)

            self.form = form
            self._plane_entries = []  # (label, (obj, subname))

        # -- face (the fast path) ---------------------------------------
        def _update_face_button(self):
            if self._face is None:
                self.face_btn.setText("Select")
            else:
                self.face_btn.setText(self._face[1])
            self.face_clear_btn.setEnabled(self._face is not None)

        def _on_face_button(self):
            self._set_pick_row("face")
            self.status_label.setText(
                "Click a planar face in the canvas — the panel "
                "creates a sketch on it with a point at the face "
                "centre, and that point is the hole centre.")

        def _clear_face(self):
            """Detach the picked face.  The auto sketch itself is
            NOT deleted: it is panel-created, but the user may have
            added points to it — it survives in the document and
            can be tree-picked back as a profile (the P1 "don't
            delete user work" rule).  Does NOT switch pick rows;
            the caller decides the row."""
            if self._face is None:
                return
            self._face = None
            if self._face_sketch is not None:
                if self.sketch is self._face_sketch:
                    self.sketch = None
                    self._subs = []
                    self._edit_sketch = None
                self._face_sketch = None

        def _on_clear_face(self):
            if self._face is None:
                return
            self._clear_face()
            self._sync_feature()
            self._sync_region_selection()
            # Back to the face row: the solid is visible for
            # re-picking a face.
            self._set_pick_row("face")
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _create_face_sketch(self, target, sub, face):
            """Create the hole-centre sketch on the picked face:
            attached FlatFace (the P5 create_sketch pattern) with
            a single point at the face centre (face CenterOfMass
            in sketch-local coords).  Commits the feature
            transaction first, so the sketch survives a later
            Cancel (the P1 mid-panel-commit rule).  Returns the
            sketch, or None with an inline message."""
            self._commit_feature_transaction()
            try:
                self.doc.openTransaction("Modern Hole Sketch")
                sk = create_sketch(self.doc, self.body, (target, sub))
                try:
                    com = face.CenterOfMass
                    local = sk.Placement.inverse().multVec(com)
                    sk.addGeometry(
                        Part.Point(App.Vector(local.x, local.y, 0)),
                        False)
                except Exception as exc:  # noqa: BLE001 - warn, keep sketch
                    App.Console.PrintWarning(
                        "Modern Hole: could not place the centre point "
                        "(%s) — place one in the sketch.\n" % exc)
                self.doc.commitTransaction()
            except Exception as exc:  # noqa: BLE001 - report inline
                try:
                    self.doc.abortTransaction()
                except Exception:
                    pass
                self.status_label.setText(
                    "Could not create the sketch on %s: %s"
                    % (sub, exc))
                return None
            try:
                if hasattr(sk, "ViewObject") and sk.ViewObject is not None:
                    sk.ViewObject.Visibility = True
            except Exception:
                pass
            return sk

        def _try_face_pick(self, target, sub):
            """Apply a face pick; True when the face changed.

            Creates the hole sketch on the face (see
            _create_face_sketch) and makes it the profile."""
            if self._face is not None:
                self.status_label.setText(
                    "Face already set (%s) — Clear the face to pick "
                    "another." % self._face[1])
                return False
            if not self.body.hasObject(target):
                self.status_label.setText(
                    "That face belongs to another Body — holes stay "
                    "in this Body.")
                return False
            try:
                face = target.Shape.getElement(sub)
            except Exception:
                return False
            if face is None:
                return False
            try:
                is_planar = face.Surface.TypeId == "Part::GeomPlane"
            except Exception:
                is_planar = False
            if not is_planar:
                self.status_label.setText(
                    "That face isn't flat — pick a planar face for "
                    "the hole.")
                return False
            sk = self._create_face_sketch(target, sub, face)
            if sk is None:
                return False
            self._face = (target, sub)
            self._face_sketch = sk
            self.sketch = sk
            self._subs = []
            self._edit_sketch = sk
            # The face is picked: the profile row is current now
            # (the solid returns behind the new Tip; the face row
            # has done its job until Clear).
            self._set_pick_row("profile")
            return True

        # -- profile (shared behaviour lives in GuidedPanelBase) -------
        def _on_clear_profile(self):
            # Clearing the profile also detaches the face (it was
            # only the profile's origin); the auto sketch itself
            # survives — see _clear_face.
            self._clear_face()
            self.sketch = None
            self._subs = []
            # Piece 7: Clear drops the ShapeBinder too.
            self._drop_shape_binder()
            self._sync_feature()
            self._sync_region_selection()
            # Back to the face row: the solid is visible for
            # re-picking a face.
            self._set_pick_row("face")
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _clear_input_for_body_change(self):
            """Piece 8: the face belonged to the old Body's solid —
            detach it with the profile (the auto sketch survives,
            see _clear_face, and can be tree-picked back)."""
            super()._clear_input_for_body_change()
            try:
                self._clear_face()
            except Exception:
                pass

        def _on_new_sketch(self):
            # A hand-drawn sketch replaces the face path: the face
            # is no longer the profile's origin.
            self._clear_face()
            super()._on_new_sketch()

        def _on_canvas_pick(self, target, sub):
            if self._applying or self._closed:
                return
            # F3: while the plane face-pick is armed, canvas picks
            # are plane picks, not profile picks.
            if self._try_plane_pick(target, sub):
                return
            sub = sub if isinstance(sub, str) else ""
            # Profile: a sketch picked whole (tree click), by region
            # (a sketch with closed regions), or by its point (a
            # canvas click on a hole centre selects the sketch that
            # owns it).  A Hole always uses the WHOLE sketch — its
            # points are the centres — so any region subs the shared
            # helper set are dropped right after.
            if target.isDerivedFrom("Sketcher::SketchObject"):
                if sub.startswith("Vertex"):
                    if not self.body.hasObject(target):
                        # Piece 7: a Hole uses the whole sketch, so
                        # the offer is staged for the whole sketch.
                        self._offer_shape_binder(target, "")
                        return
                    if self.sketch is target and not self._subs:
                        return
                    self.sketch = target
                    self._subs = []
                    self._edit_sketch = target
                    picked = True
                elif sub.startswith("InternalFace") or sub == "":
                    picked = self._try_profile_pick(target, sub)
                    if picked:
                        self._subs = []
                else:
                    self.status_label.setText(
                        "Pick a face for the hole, or a sketch with "
                        "points — not a sketch edge.")
                    return
                if not picked:
                    return
                # A manually picked sketch replaces the face path:
                # the face is no longer the profile's origin.
                if self.sketch is not self._face_sketch:
                    self._clear_face()
                self._set_pick_row("profile")
                self._restore_hidden_for_pick()
                self._sync_feature()
                # Keep the picked sketch highlighted in the canvas.
                self._sync_region_selection()
                self._update_profile_button()
                self._update_ok_button()
                self._refresh_status()
                # QA SF-4: the Diameter field takes focus when the
                # profile becomes valid, so typing goes straight
                # there — no extra click on the field, and the
                # counted flow is honestly 3 actions (open, face
                # click, OK) with typing on top.
                if self._is_valid():
                    try:
                        self.diameter_spin.setFocus()
                    except Exception:
                        pass
                return
            # Face: a planar face of a solid in this Body.
            if (target.isDerivedFrom("Part::Feature")
                    and sub.startswith("Face")):
                if self._try_face_pick(target, sub):
                    self._sync_feature()
                    self._update_profile_button()
                    self._update_ok_button()
                    self._refresh_status()
                    if self._is_valid():
                        try:
                            self.diameter_spin.setFocus()
                        except Exception:
                            pass
                return
            if target.isDerivedFrom("Part::Feature"):
                self.status_label.setText(
                    "Pick a planar face for the hole, or a sketch "
                    "with points — not a solid edge.")

        def _on_canvas_unpick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            if not target.isDerivedFrom("Sketcher::SketchObject"):
                # Face unpicks do nothing: the face stays until
                # Clear — a Ctrl-click must not delete the hole's
                # position out from under the panel.
                return
            if not self._try_profile_unpick(target, sub):
                return
            self._sync_feature()
            # P3: drop the unpicked sketch's canvas highlight.
            self._sync_region_selection()
            if self.sketch is None:
                # The profile is gone: the face (if it was the
                # profile's origin) goes with it, and the face row
                # is current again for re-picking.
                self._clear_face()
                self._set_pick_row("face")
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        # -- operation + feature sync --------------------------------------
        def _hole_type(self):
            type_map = {"Dimension": "Dimension",
                        "Through all": "ThroughAll"}
            return type_map.get(self.type_combo.currentText(), "Dimension")

        def _resolved_operation(self):
            """("Cut", False) — a Hole is always a Cut."""
            return ("Cut", False)

        def _removed_volume(self):
            """Volume the current params would remove (see
            hole_removed_volume): float, 0.0 when the tool misses
            the solid, None when there is no solid or no tool."""
            if self.sketch is None:
                return None
            return hole_removed_volume(
                self.body, self.sketch, self.diameter_spin.value(),
                self.depth_spin.value(), self._hole_type(),
                self.reversed_check.isChecked(),
                feature=self.feature)

        def _centre_volumes(self):
            """[(x, y, removed)] per centre (see
            hole_centre_volumes), or None when there is no solid
            or no tool."""
            if self.sketch is None:
                return None
            return hole_centre_volumes(
                self.body, self.sketch, self.diameter_spin.value(),
                self.depth_spin.value(), self._hole_type(),
                self.reversed_check.isChecked(),
                feature=self.feature)

        def _direction_text(self):
            """(direction line, removed volume or None) for the
            status area.  The direction is stated as a side of the
            sketch plane, with the removed volume when it is known.
            """
            type_ = self._hole_type()
            depth = self.depth_spin.value()
            reversed_ = self.reversed_check.isChecked()
            if type_ == "ThroughAll":
                if reversed_:
                    text = ("Direction: through all, above the sketch "
                            "plane (+normal)")
                else:
                    text = ("Direction: through all, below the sketch "
                            "plane (−normal)")
            elif reversed_:
                text = ("Direction: cuts %.1f mm above the sketch "
                        "plane (+normal)" % depth)
            else:
                text = ("Direction: cuts %.1f mm below the sketch "
                        "plane (−normal)" % depth)
            return text, self._removed_volume()

        def _sync_feature(self):
            """Make the feature object match the panel's input.

            Always a Hole — the panel's params ARE the Hole's
            params, so there is no feature replacement here.  With
            no profile yet there is nothing to compute: clear the
            Profile (probe4: Profile=None is accepted) and return
            WITHOUT recomputing, so a Hole with no profile does not
            log a spurious error.
            """
            if self.sketch is None:
                self._clear_apply_error()
                try:
                    self.feature.Profile = None
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not clear the hole Profile link: %s" % exc)
                    return
                self._apply_preview_color()
                return
            self._apply_params()
            self._apply_preview_color()
            if self.recompute_check.isChecked():
                try:
                    self.doc.recompute()
                except Exception:
                    pass

        def _apply_params(self):
            if self.feature is None:
                return
            self._clear_apply_error()
            # Piece 7: the profile link goes through the shared
            # helper — the ShapeBinder when one carries a
            # cross-Body sketch, else the whole sketch (a Hole
            # always takes the whole sketch; region subs are
            # meaningless here).
            self._set_feature_profile()
            if self._apply_error is not None:
                return
            try:
                self.feature.DepthType = self._hole_type()
                self.feature.Diameter = float(self.diameter_spin.value())
                self.feature.Depth = float(self.depth_spin.value())
                # Flat in v1: the stock Angled default adds a cone
                # past the depth (probe H1/H7), so Flat is what
                # makes the panel's geometric removed volume exact.
                self.feature.DrillPoint = "Flat"
                self.feature.Reversed = bool(
                    self.reversed_check.isChecked())
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not apply Hole settings (Type=%r, "
                    "Diameter=%.3f, Depth=%.3f): %s"
                    % (self._hole_type(), self.diameter_spin.value(),
                       self.depth_spin.value(), exc))

        # -- parameters / live preview ------------------------------------
        def _is_valid(self):
            if self.sketch is None:
                return False
            if not hole_points(self.sketch):
                return False
            if self.diameter_spin.value() <= 0.0:
                return False
            if (self._hole_type() == "Dimension"
                    and self.depth_spin.value() <= 0.0):
                return False
            # The headline check: the hole must remove something,
            # and there must be a solid to cut.  Computed
            # geometrically (fused tool ∩ base), so it holds with
            # live preview off too — unlike P2's feature-validity
            # check, this does not read the feature's recompute
            # state.
            removed = self._removed_volume()
            if removed is None:
                return False
            if removed <= 1e-6:
                return False
            return True

        def _refresh_status(self):
            # Piece 9: a profile link broken by a sketch edit says so
            # loudly instead of the normal status.
            if self._refresh_status_broken():
                return
            # F4 (D6): a commit-path write failed loudly — the status
            # shows the failure instead of the stale normal status.
            if self._refresh_status_apply_error():
                return
            # Depth is live only for the Dimension type.
            bounded = self._hole_type() == "Dimension"
            self.depth_spin.setEnabled(bounded)
            self.operation_label.setText(
                "Operation: Cut (hole — removes material)")
            self._update_face_button()
            if self.sketch is None:
                if find_sketches(self.doc, self.body):
                    msgs = ["Pick a face in the canvas for the hole, "
                            "or pick a sketch with points — the dialog "
                            "waits here until you do."]
                else:
                    msgs = ["No sketch yet — pick a face in the "
                            "canvas, or pick a plane above and press "
                            "“New sketch”, then place a point."]
                self.direction_label.setText("Direction: —")
                self.centre_label.setText("Centre: —")
            else:
                points = hole_points(self.sketch)
                if not points:
                    msgs = ["Sketch “%s” has no hole centres — open "
                            "“Edit sketch…” and place a point in it."
                            % self.sketch.Label]
                    self.direction_label.setText("Direction: —")
                    self.centre_label.setText("Centre: none yet")
                else:
                    n = len(points)
                    if n == 1:
                        self.centre_label.setText(
                            "Centre: (%.1f, %.1f) — 1 hole" % points[0])
                    else:
                        self.centre_label.setText(
                            "Centres: %s — %d holes"
                            % (", ".join("(%.1f, %.1f)" % p
                                         for p in points), n))
                    direction, removed = self._direction_text()
                    if removed is None:
                        self.direction_label.setText(
                            direction + " — no solid to cut yet")
                        msgs = ["No solid to cut yet — extrude a "
                                "solid first; the Hole has nothing "
                                "to remove."]
                    elif removed <= 1e-6:
                        self.direction_label.setText(
                            direction + " — removes nothing")
                        msgs = ["This hole removes nothing — the "
                                "centre is off the solid, or the "
                                "direction points away from it (flip "
                                "Reversed to cut the other way)."]
                    else:
                        self.direction_label.setText(
                            "%s — removes %.1f mm³"
                            % (direction, removed))
                        misses = [p for p in (self._centre_volumes()
                                              or [])
                                  if p[2] <= 1e-6]
                        dia = self.diameter_spin.value()
                        if misses:
                            msgs = ["%d hole%s · Ø%.1f mm — removes "
                                    "%.1f mm³. Centre %s removes "
                                    "nothing — it stays out of the hole."
                                    % (n, "s" if n != 1 else "", dia,
                                       removed,
                                       ", ".join("(%.1f, %.1f)"
                                                 % (x, y)
                                                 for x, y, _v in misses))]
                        else:
                            msgs = ["%d hole%s · Ø%.1f mm · removes "
                                    "%.1f mm³ — adjust the diameter or "
                                    "depth, the preview updates as you "
                                    "type."
                                    % (n, "s" if n != 1 else "", dia,
                                       removed)]
            self.status_label.setText(" ".join(msgs))
            vol = pad_volume(self.feature) if self.feature is not None else None
            if self.sketch is None:
                self.volume_label.setText("Volume: —")
            elif _base_shape(self.body, self.feature) is None:
                # No solid to cut: the feature's own volume is not a
                # body volume, so say so (the P6a empty-body Pocket
                # reported its tool volume instead).
                self.volume_label.setText(
                    "Volume: — (no solid to cut yet)")
            elif vol is not None:
                self.volume_label.setText("Volume: %.1f mm³" % vol)
            else:
                self.volume_label.setText(
                    "Volume: — (feature is not valid with these settings)")
            self._update_profile_button()
            self._update_ok_button()

        # -- Piece 5: param snapshot / restore -------------------------
        def _snapshot_params(self):
            face = None
            if self._face is not None:
                try:
                    face = [self._face[0].Name, self._face[1]]
                except Exception:
                    face = None
            return {
                "type": self.type_combo.currentText(),
                "diameter": self.diameter_spin.value(),
                "depth": self.depth_spin.value(),
                "reversed": bool(self.reversed_check.isChecked()),
                "face": face,
                "face_sketch": (self._face_sketch.Name
                                if self._face_sketch is not None
                                else None),
            }

        def _restore_params(self, params):
            try:
                idx = self.type_combo.findText(
                    params.get("type") or "Dimension")
                if idx >= 0:
                    self.type_combo.setCurrentIndex(idx)
            except Exception:
                pass
            try:
                self.diameter_spin.setValue(
                    float(params.get("diameter", 5.0)))
            except Exception:
                pass
            try:
                self.depth_spin.setValue(float(params.get("depth", 5.0)))
            except Exception:
                pass
            try:
                self.reversed_check.setChecked(
                    bool(params.get("reversed", False)))
            except Exception:
                pass
            face = params.get("face")
            if face:
                try:
                    obj = self.doc.getObject(face[0])
                    self._face = (obj, face[1]) if obj is not None else None
                except Exception:
                    self._face = None
            else:
                self._face = None
            fs = params.get("face_sketch")
            if fs:
                try:
                    self._face_sketch = self.doc.getObject(fs)
                except Exception:
                    self._face_sketch = None
            else:
                self._face_sketch = None

        def _finish_restore(self):
            # The restored panel has its profile back: the profile
            # row is current (the solid returns behind the Tip; the
            # face row has done its job).  Without this the fresh
            # __init__ leaves the face row current, which keeps the
            # base solid forced visible on top of the Hole Tip.
            if self.sketch is not None:
                self._set_pick_row("profile")
            super()._finish_restore()

        def _focus_param_field(self):
            try:
                self.diameter_spin.setFocus()
            except Exception:
                pass

    class ModernHoleCommand:
        """Guided Hole — Modern-style hole driving PartDesign::Hole."""

        def GetResources(self):
            return {
                "MenuText": "Modern Hole…",
                "Pixmap": "PartDesign_Hole",
                "ToolTip": "Guided hole: pick a face in the canvas — "
                           "the hole goes at its centre (or pick a "
                           "sketch with points), with diameter and "
                           "depth live. Drives PartDesign::Hole.",
            }

        def Activated(self):
            global _active_panel
            if not _open_guided_panel("Modern_Hole"):
                return
            doc = ensure_document()
            body = ensure_body(doc)
            # The panel opens EMPTY (recording C-3): no face, no
            # profile — both are picked in-canvas inside the panel.
            # The Hole is invalid until a profile is picked;
            # recomputing now would only log a spurious error.
            doc.openTransaction("Modern Hole")
            try:
                hole = doc.addObject("PartDesign::Hole", "Hole")
                body.addObject(hole)
                hole.DepthType = "Dimension"
                hole.Diameter = 5.0
                hole.DrillPoint = "Flat"
                # NOTE: Depth is NOT set here — assigning it with no
                # Profile yet raises "No object linked" (probe5,
                # Dec 5). The panel writes it on the first sync once
                # a profile is picked (see _apply_params); the stock
                # default 25.0 is never shown, because the panel
                # returns without recomputing until then.
                # Reversed OFF: the stock default, which cuts
                # -normal — into the solid on the canonical top-face
                # geometry.
                hole.Reversed = False
            except Exception as exc:  # noqa: BLE001 - abort, report
                doc.abortTransaction()
                App.Console.PrintError(
                    "Modern_Hole: could not create the Hole (%s)\n"
                    % exc)
                raise
            panel = GuidedHolePanel(doc, body, hole)
            _active_panel = panel
            Gui.Control.showDialog(panel)
            # The task view builds the OK/Cancel buttons after
            # showDialog returns; grey OK once they exist.
            try:
                QtCore.QTimer.singleShot(0, panel._update_ok_button)
            except Exception:
                pass

        def IsActive(self):
            return True

    class GuidedFilletPanel(GuidedPanelBase):
        """Python TaskDialog driving PartDesign::Fillet (Piece 6c).

        The standalone Guided Fillet command — the third of the four
        Piece 6 commands.  Behaviour:

        * The dialog opens EMPTY: Edges/Faces "Select", OK GREYED
          until the input is valid.  It never errors on incomplete
          input — it waits (recording §4 C-5).  The edges/faces are
          picked INSIDE the panel, in the canvas: clicks accumulate
          (several edges, several faces, or a mix); a face pick
          adds all its edges (recording Fillet #2 — the block's
          front face, radius 0.20 in, ~10 s / 4 clicks).
        * Pick row (the P6b face-row pattern): the solid stays
          VISIBLE for the pick (the edges/faces are ON it), the
          body's sketches are hidden (a sketch region would win
          the pick over a solid face at the same screen point —
          measured Dec 5, P6b), and a 250 ms timer re-asserts the
          solid's visibility against the Body view provider's
          "only the Tip is visible" enforcement.
        * Tip-pick mapping: once the Fillet is valid its own Tip
          covers the pick point (P6b bug 10), so later picks land
          on the Tip and are mapped back to the base edges/faces
          geometrically (``fillet_edge_to_base`` /
          ``fillet_face_to_base``).  A pick on the round itself
          maps to nothing and is refused inline ("that edge/face
          is part of the fillet itself — pick a sharp edge/face").
        * Radius 1.0 pre-filled (the corpus value; also the stock
          default) with live preview from the first keystroke.
          The preview is the SOLID colour (a fillet rounds edges
          — it is not a Cut, so no red).
        * The headline check: a radius the fillet cannot be built
          with (too large for the selected edges — or radius 0)
          is reported inline ("too large for the selected edges
          — try a smaller radius") and greys OK, instead of
          failing only as a Report-view recompute error.  The
          check reads the feature's validity, never its shape:
          a too-large radius leaves the feature Invalid with the
          LAST GOOD shape still attached (probe p6c_probe), so a
          volume read would lie.  Clearing Base (no selection)
          also clears BaseFeature — stock derives it from the
          Base link, and re-setting Base does NOT restore it
          (probe2, Dec 5) — so the panel caches the base at open
          and restores BaseFeature after a Clear, or a later
          re-pick could never re-set Base (the Clear-then-re-pick
          brick).  With live preview off the validity is stale, so
          OK stays usable and ``accept()`` recomputes and refuses
          (the P2 precedent) — never a silent failure either way.
        * No profile section, no region list, no gap section: a
          Fillet picks edges/faces on a solid, not a sketch — the
          shared refresh helpers guard on the missing widgets, so
          omitting the sections is safe (as for the Hole).  The
          panel never leaves for sketch edit, so the Piece 5
          snapshot/restore is dead code here — but the kind map
          entry ("fillet") exists, and the snapshot carries the
          radius + edge/face lists.
        * Shared-base fix found by this piece's gate: FreeCAD calls
          the pick observer's ``removeSelection`` with THREE
          arguments (doc, obj, sub) — unlike ``addSelection``,
          there is no click point — so the old four-argument
          signature raised TypeError on every unpick and no
          panel's ``_on_canvas_unpick`` ever fired.  The
          signature is corrected here; Ctrl-click unpick now
          works for every guided panel.
        """

        def __init__(self, doc, body, feature):
            super().__init__(doc, body, feature)
            self._command_name = "Modern Fillet"
            self._panel_kind = "fillet"
            # Always a Fillet — no feature replacement ever happens,
            # so _feature_kind never changes after this.
            self._feature_kind = "Fillet"
            # Shared-base profile state (no sketch is ever picked,
            # but the base helpers read these — keep them None/[]).
            self.sketch = None
            self._subs = []  # always [] for a Fillet (no profile)
            self._edit_sketch = None  # no sketch edit from this panel
            # Edge/face state: subnames on the base feature
            # (feature.BaseFeature).  A face sub fillets all its
            # edges (stock accepts it directly — see face_edges).
            self._edges = []
            self._faces = []
            # The base solid, cached at open (see _base): setting
            # Base=None also clears BaseFeature (stock: it is
            # derived from the Base link — probe2, Dec 5), so the
            # panel keeps its own reference and restores
            # BaseFeature after a Clear, or a later re-pick could
            # never re-set Base.
            try:
                self._base_obj = feature.BaseFeature
            except Exception:
                self._base_obj = None
            # Sketches hidden while the pick row is current (see
            # _apply_pick_visibility): (sketch, was_visible).
            self._hidden_sketches_for_pick = []
            # Timer that re-asserts the solid's visibility while
            # the pick row is current (see _apply_pick_visibility).
            self._pick_row_timer = None
            # Pick rows (architect SF-3): the single edges row keeps
            # the solid VISIBLE (the edges/faces are ON the solid).
            self._register_pick_row("edges", hide_solid=False)
            self._build_form()
            self._update_ok_button()
            self._refresh_status()
            try:
                self.feature.ViewObject.showPreview(True)
            except Exception:
                pass
            # The pick row wants the solid visible (a show-row):
            # force the BaseFeature visible so its edges/faces are
            # clickable — the P2 axis-row / P6b face-row pattern.
            self._apply_pick_visibility()

        # -- pick-row sketch visibility + solid re-assert ------------
        def _apply_pick_visibility(self):
            """Base solid policy, plus sketch visibility per row.

            Measured Dec 5 (P6b minimal probe): with the Pad's
            sketch visible, a canvas click at the centre of the top
            face returns the sketch's InternalFace1, not Face6 —
            the sketch region wins the pick over the solid face at
            the same screen point.  So the pick row hides the
            body's sketches (the edges/faces are ON the solid, the
            sketches are only in the way).  Record/restore
            discipline mirrors _shown_for_pick/_hidden_for_pick.
            """
            super()._apply_pick_visibility()
            if self._pick_rows.get(self._current_pick_row, False):
                self._stop_pick_row_timer()
                self._restore_hidden_sketches_for_pick()
            else:
                self._hide_body_sketches_for_pick()
                self._start_pick_row_timer()

        def _start_pick_row_timer(self):
            """Re-assert the solid's visibility while the pick row
            is current (250 ms).

            Measured Dec 5 (P6b visibility probe): _show_solid_
            for_pick sets the BaseFeature visible at panel open,
            but the Body view provider re-enforces "only the Tip
            is visible" ~0.3 s later, on the next view update —
            the P2 "one-shot flip, then the set sticks" finding
            does NOT hold for these panels (the flip fires after
            the synchronous re-assert, so by click time the Pad is
            invisible and the face is unpickable; the gate's one
            Face6 success was timing luck).  The timer re-asserts
            after the enforcement has fired; a set made after the
            enforcement sticks (P2 dbg4), and the timer keeps it
            true through any later recompute-triggered enforcement
            while the panel is open.  It stops on teardown, so it
            never fights the post-OK display.
            """
            if self._pick_row_timer is not None:
                return
            try:
                timer = QtCore.QTimer()
                timer.setInterval(250)
                timer.timeout.connect(self._reaffirm_pick_row_visibility)
                timer.start()
                self._pick_row_timer = timer
            except Exception:
                self._pick_row_timer = None

        def _stop_pick_row_timer(self):
            timer = self._pick_row_timer
            self._pick_row_timer = None
            if timer is not None:
                try:
                    timer.stop()
                except Exception:
                    pass

        def _reaffirm_pick_row_visibility(self):
            if self._closed or self._torn_down:
                self._stop_pick_row_timer()
                return
            if self._pick_rows.get(self._current_pick_row, False):
                self._stop_pick_row_timer()
                return
            try:
                base = self.feature.BaseFeature
            except Exception:
                base = None
            if base is None:
                return
            try:
                vobj = base.ViewObject
                if vobj is not None and not vobj.Visibility:
                    vobj.Visibility = True
            except Exception:
                pass

        def _hide_body_sketches_for_pick(self):
            for sk in find_sketches(self.doc, self.body):
                try:
                    vobj = sk.ViewObject
                    if vobj is None:
                        continue
                    if any(o is sk for o, _w in
                           self._hidden_sketches_for_pick):
                        continue
                    if vobj.Visibility:
                        self._hidden_sketches_for_pick.append(
                            (sk, True))
                        vobj.Visibility = False
                except Exception:
                    pass

        def _restore_hidden_sketches_for_pick(self):
            for obj, was_visible in self._hidden_sketches_for_pick:
                try:
                    if obj.ViewObject is not None:
                        obj.ViewObject.Visibility = bool(was_visible)
                except Exception:
                    pass
            self._hidden_sketches_for_pick = []


        def _teardown(self, restore_hidden=True):
            # Never leave the body's sketches hidden after the
            # panel closes (the pick row hides them while picking).
            self._stop_pick_row_timer()
            self._restore_hidden_sketches_for_pick()
            super()._teardown(restore_hidden=restore_hidden)

        # -- form -------------------------------------------------------
        def _build_form(self):
            form = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(form)

            title = QtWidgets.QLabel("<b>Modern Fillet</b>")
            layout.addWidget(title)

            # Target Body (architect SF-5): the panel shows which Body
            # it targeted — and offers the picker below (Piece 8)
            # when several Bodies exist and none is active.
            self.body_label = QtWidgets.QLabel(
                "Body: %s" % self.body.Label)
            layout.addWidget(self.body_label)
            # Piece 8: the Body picker row (shown only when the
            # target is ambiguous — several Bodies, none active).
            layout.addWidget(self._create_body_picker_section())

            self.status_label = QtWidgets.QLabel()
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # Edges/Faces row — Modern: "Edges/Faces/Features
            # Select" until picked.  Clicks accumulate; a face pick
            # adds all its edges.
            layout.addWidget(QtWidgets.QLabel("Edges/Faces:"))
            pick_row = QtWidgets.QHBoxLayout()
            self.pick_btn = QtWidgets.QPushButton("Select")
            # The shared base calls this widget profile_btn (see
            # _update_profile_button, overridden below) — keep the
            # alias so no base helper ever sees a missing attribute.
            self.profile_btn = self.pick_btn
            self.pick_btn.setToolTip(
                "Click edges or faces in the canvas — several clicks "
                "accumulate. A face pick fillets all its edges.")
            self.pick_btn.clicked.connect(self._on_pick_button)
            pick_row.addWidget(self.pick_btn, 1)
            self.clear_btn = QtWidgets.QPushButton("Clear")
            self.clear_btn.setToolTip(
                "Clear the edge/face selection.")
            self.clear_btn.clicked.connect(self._on_clear_selection)
            pick_row.addWidget(self.clear_btn)
            layout.addLayout(pick_row)

            # Selection readout — what is picked, and how many edges
            # that is (a face counts as all its edges).
            self.selection_label = QtWidgets.QLabel()
            self.selection_label.setWordWrap(True)
            layout.addWidget(self.selection_label)

            # Operation row — a Fillet is always a fillet; the combo
            # exists (disabled, single entry) so the shared snapshot
            # code, which reads operation_combo, keeps working.
            op_row = QtWidgets.QHBoxLayout()
            op_row.addWidget(QtWidgets.QLabel("Operation:"))
            self.operation_combo = QtWidgets.QComboBox()
            self.operation_combo.addItems(["Fillet"])
            self.operation_combo.setEnabled(False)
            op_row.addWidget(self.operation_combo, 1)
            layout.addLayout(op_row)
            self.operation_label = QtWidgets.QLabel()
            self.operation_label.setWordWrap(True)
            layout.addWidget(self.operation_label)

            # Parameters — Radius 1.0 pre-filled (the corpus value;
            # also the stock default).
            layout.addWidget(QtWidgets.QLabel("Fillet:"))
            grid = QtWidgets.QGridLayout()

            grid.addWidget(QtWidgets.QLabel("Radius:"), 0, 0)
            self.radius_spin = QtWidgets.QDoubleSpinBox()
            self.radius_spin.setRange(0.0, 100000.0)
            self.radius_spin.setValue(1.0)
            self.radius_spin.setSuffix(" mm")
            self.radius_spin.setDecimals(3)
            self.radius_spin.valueChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.radius_spin, 0, 1)

            layout.addLayout(grid)

            self.recompute_check = QtWidgets.QCheckBox(
                "Recompute on change (live preview)")
            self.recompute_check.setChecked(True)
            self.recompute_check.setToolTip(
                "When off, parameter edits do nothing visible until "
                "OK — the stock panel goes dead the same way (S13).")
            self.recompute_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.recompute_check)

            self.volume_label = QtWidgets.QLabel()
            layout.addWidget(self.volume_label)
            layout.addStretch(1)

            self.form = form
            self._plane_entries = []  # (label, (obj, subname))

        # -- selection state --------------------------------------------
        def _base(self):
            """The feature whose edges/faces the subs name (the
            Fillet's BaseFeature — the Body Tip before this
            feature), or None when there is no solid yet.

            The cached object from panel open (see __init__):
            setting Base=None clears the feature's BaseFeature,
            so the live property cannot be the source of truth
            after a Clear — the cache is.
            """
            if self._base_obj is not None:
                return self._base_obj
            try:
                return self.feature.BaseFeature
            except Exception:
                return None

        def _base_shape(self):
            base = self._base()
            if base is None:
                return None
            try:
                shape = base.Shape
            except Exception:
                return None
            if shape is None or shape.isNull():
                return None
            return shape

        def _total_edges(self):
            """How many edges the current selection rounds: picked
            edges plus every edge of every picked face."""
            n = len(self._edges)
            shape = self._base_shape()
            if shape is not None:
                for face_sub in self._faces:
                    n += len(face_edges(shape, face_sub))
            return n

        def _selection_text(self):
            if not self._edges and not self._faces:
                return "Edges: —"
            parts = []
            if self._edges:
                parts.append("%d edge%s (%s)"
                             % (len(self._edges),
                                "s" if len(self._edges) != 1 else "",
                                ", ".join(self._edges)))
            for face_sub in self._faces:
                shape = self._base_shape()
                n = (len(face_edges(shape, face_sub))
                     if shape is not None else 0)
                parts.append("1 face (%s — %d edge%s)"
                             % (face_sub, n,
                                "s" if n != 1 else ""))
            total = self._total_edges()
            return ("Edges: %s — %d edge%s total"
                    % (" + ".join(parts), total,
                       "s" if total != 1 else ""))

        def _update_profile_button(self):
            """The pick button follows the selection (the shared
            base's version is profile/sketch shaped, so this panel
            overrides it — no region list or gap section exists
            here, and the shared refresh helpers guard on the
            missing widgets)."""
            total = self._total_edges()
            if not self._edges and not self._faces:
                self.pick_btn.setText("Select")
            elif total == 1:
                self.pick_btn.setText("1 selected")
            else:
                self.pick_btn.setText("%d selected" % total)
            self.clear_btn.setEnabled(
                bool(self._edges or self._faces))

        def _sync_region_selection(self):
            """Mirror the panel's edge/face selection into the 3D
            view, so a picked edge highlights in the canvas exactly
            like a canvas click (and Clear clears the highlight).
            The observer echo is suppressed with ``_applying`` —
            the pick handlers return early on it — and selection
            notifications are synchronous, so the guard covers the
            whole call.  (The base version mirrors a sketch
            profile; this panel has none, so it is overridden.)"""
            if Gui is None:
                return
            self._applying = True
            try:
                try:
                    Gui.Selection.clearSelection()
                except Exception:
                    pass
                base = self._base()
                if base is not None:
                    for sub in list(self._edges) + list(self._faces):
                        try:
                            Gui.Selection.addSelection(base, sub)
                        except Exception:
                            pass
            finally:
                self._applying = False

        def _on_pick_button(self):
            self._set_pick_row("edges")
            self.status_label.setText(
                "Click an edge or a face in the canvas — several "
                "clicks accumulate; a face pick fillets all its "
                "edges.")

        def _on_clear_selection(self):
            if not self._edges and not self._faces:
                return
            self._edges = []
            self._faces = []
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _clear_input_for_body_change(self):
            """Piece 8: the picked edges/faces belonged to the old
            Body's solid — drop them with the profile (the feature
            re-syncs to an empty Base in _retarget_body)."""
            super()._clear_input_for_body_change()
            self._edges = []
            self._faces = []
            try:
                self._update_ok_button()
            except Exception:
                pass

        # -- picks --------------------------------------------------------
        def _add_edge(self, edge_sub):
            """Add one edge sub; True when the selection changed."""
            if edge_sub in self._edges:
                return False
            # Already covered by a picked face: the face rounds it.
            shape = self._base_shape()
            if shape is not None:
                for face_sub in self._faces:
                    if edge_sub in face_edges(shape, face_sub):
                        self.status_label.setText(
                            "%s is already included in %s — the face "
                            "rounds it." % (edge_sub, face_sub))
                        return False
            self._edges.append(edge_sub)
            return True

        def _add_face(self, face_sub):
            """Add one face sub; True when the selection changed.
            Individually picked edges of that face are dropped —
            the face rounds them, and the Base stays clean."""
            if face_sub in self._faces:
                return False
            shape = self._base_shape()
            if shape is not None:
                covered = set(face_edges(shape, face_sub))
                self._edges = [e for e in self._edges
                               if e not in covered]
            self._faces.append(face_sub)
            return True

        def _remove_edge(self, edge_sub):
            if edge_sub in self._edges:
                self._edges.remove(edge_sub)
                return True
            return False

        def _remove_face(self, face_sub):
            if face_sub in self._faces:
                self._faces.remove(face_sub)
                return True
            return False

        def _after_pick_change(self):
            """Sync + status after the selection changed; focus the
            Radius field when the panel becomes valid (P1 QA SF-4),
            so typing goes straight there — no extra click on the
            field, and the counted flow is honestly 4 actions
            (open, click, type, OK)."""
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()
            if self._is_valid():
                try:
                    self.radius_spin.setFocus()
                except Exception:
                    pass

        def _on_canvas_pick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            base = self._base()
            if base is None:
                self.status_label.setText(
                    "No solid to fillet yet — extrude a solid first; "
                    "there are no edges to round.")
                return
            if target.isDerivedFrom("Sketcher::SketchObject"):
                self.status_label.setText(
                    "Pick an edge or a face of the solid — not a "
                    "sketch.")
                return
            base_name = getattr(base, "Name", None)
            feat_name = getattr(self.feature, "Name", None)
            target_name = getattr(target, "Name", None)
            changed = False
            if target_name == base_name:
                # Direct pick on the base solid: the sub names the
                # base edge/face itself.
                if sub.startswith("Edge"):
                    changed = self._add_edge(sub)
                elif sub.startswith("Face"):
                    changed = self._add_face(sub)
                elif sub == "":
                    self.status_label.setText(
                        "Click an edge or a face of the solid — not "
                        "the whole solid.")
                    return
                else:
                    self.status_label.setText(
                        "Pick an edge or a face of the solid.")
                    return
            elif target_name == feat_name:
                # Tip pick: the Fillet is valid, so its own rounded
                # solid covers the pick point (P6b bug 10) — map the
                # picked edge/face back to the base geometrically.
                try:
                    shape = self.feature.Shape
                except Exception:
                    shape = None
                if shape is None or shape.isNull():
                    return
                if sub.startswith("Edge"):
                    try:
                        picked = shape.getElement(sub)
                    except Exception:
                        picked = None
                    names = fillet_edge_to_base(
                        picked, self._base_shape())
                    if names:
                        changed = self._add_edge(names[0])
                    else:
                        self.status_label.setText(
                            "That edge is part of the fillet itself "
                            "— pick a sharp edge of the original "
                            "solid.")
                        return
                elif sub.startswith("Face"):
                    try:
                        picked = shape.getElement(sub)
                    except Exception:
                        picked = None
                    name = fillet_face_to_base(
                        picked, self._base_shape())
                    if name:
                        changed = self._add_face(name)
                    else:
                        self.status_label.setText(
                            "That face is already rounded — pick a "
                            "sharp face of the original solid.")
                        return
                else:
                    return
            elif (target.isDerivedFrom("Part::Feature")
                    and self.body.hasObject(target)):
                self.status_label.setText(
                    "Pick an edge or a face of the current solid — "
                    "not an earlier feature.")
                return
            else:
                self.status_label.setText(
                    "Pick an edge or a face of the solid.")
                return
            if not changed:
                return
            self._after_pick_change()

        def _on_canvas_unpick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            base = self._base()
            if base is None:
                return
            if target.isDerivedFrom("Sketcher::SketchObject"):
                return
            base_name = getattr(base, "Name", None)
            feat_name = getattr(self.feature, "Name", None)
            target_name = getattr(target, "Name", None)
            changed = False
            if target_name == base_name:
                if sub.startswith("Edge"):
                    changed = self._remove_edge(sub)
                elif sub.startswith("Face"):
                    changed = self._remove_face(sub)
                else:
                    return
            elif target_name == feat_name:
                try:
                    shape = self.feature.Shape
                except Exception:
                    shape = None
                if shape is None or shape.isNull():
                    return
                if sub.startswith("Edge"):
                    try:
                        picked = shape.getElement(sub)
                    except Exception:
                        picked = None
                    names = fillet_edge_to_base(
                        picked, self._base_shape())
                    if names:
                        changed = self._remove_edge(names[0])
                    else:
                        return
                elif sub.startswith("Face"):
                    try:
                        picked = shape.getElement(sub)
                    except Exception:
                        picked = None
                    name = fillet_face_to_base(
                        picked, self._base_shape())
                    if name:
                        changed = self._remove_face(name)
                    else:
                        return
                else:
                    return
            else:
                return
            if not changed:
                return
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        # -- operation + feature sync --------------------------------------
        def _resolved_operation(self):
            """("Fillet", False) — a Fillet rounds edges; it is not
            a Cut, so the preview is the solid colour, not red."""
            return ("Fillet", False)

        def _removed_volume(self):
            """Signed volume change (base - filleted) in mm^3 for the
            current params, or None when there is no base, no
            selection, or the fillet does not build (see
            fillet_removed_volume)."""
            base = self._base()
            if base is None:
                return None
            subs = list(self._edges) + list(self._faces)
            if not subs:
                return None
            return fillet_removed_volume(
                self.body, base, subs, self.radius_spin.value(),
                feature=self.feature)

        def _sync_feature(self):
            """Make the feature object match the panel's input.

            Always a Fillet — the panel's params ARE the Fillet's
            params, so there is no feature replacement here.  With
            no edges/faces yet there is nothing to compute: clear
            the Base and return WITHOUT recomputing, so a Fillet
            with no Base does not log a spurious error (and its
            null shape is never shown as a preview).
            """
            if not self._edges and not self._faces:
                self._clear_apply_error()
                try:
                    self.feature.Base = None
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not clear the fillet base: %s" % exc)
                    return
                # Setting Base=None also clears BaseFeature (stock:
                # it is derived from the Base link — probe2, Dec
                # 5), and re-setting Base later does NOT restore
                # it.  Restore it from the cached base now, or the
                # panel loses its solid and a later re-pick can
                # never re-set Base (the Clear-then-re-pick brick).
                if self._base_obj is not None:
                    try:
                        self.feature.BaseFeature = self._base_obj
                    except Exception as exc:  # noqa: BLE001 - loud (F4)
                        self._report_apply_error(
                            "Could not restore the fillet base link: "
                            "%s" % exc)
                        return
                self._apply_preview_color()
                return
            self._clear_apply_error()
            self._apply_params()
            self._apply_preview_color()
            if self.recompute_check.isChecked():
                try:
                    self.doc.recompute()
                except Exception:
                    pass

        def _apply_params(self):
            if self.feature is None:
                return
            base = self._base()
            if base is not None:
                try:
                    self.feature.Base = (
                        base, list(self._edges) + list(self._faces))
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not set the fillet base (%d edges, "
                        "%d faces): %s"
                        % (len(self._edges), len(self._faces), exc))
                    return
            try:
                self.feature.Radius = float(self.radius_spin.value())
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the fillet radius (%.3f mm): %s"
                    % (self.radius_spin.value(), exc))

        # -- parameters / live preview ------------------------------------
        def _is_valid(self):
            if self._base() is None:
                return False
            if not self._edges and not self._faces:
                return False
            if self.radius_spin.value() <= 0.0:
                return False
            # The headline check: the fillet must build with this
            # radius.  Read the feature's validity, never its
            # shape — a too-large radius leaves the feature Invalid
            # with the LAST GOOD shape still attached, so a volume
            # read would lie.  Gated on live preview: with
            # recompute off the validity is stale, so OK stays
            # usable and accept() recomputes and refuses (the P2
            # precedent) — never a silent failure either way.
            if self.recompute_check.isChecked():
                try:
                    if not self.feature.isValid():
                        return False
                except Exception:
                    return False
            return True

        def _refresh_status(self):
            # Piece 9: no profile sketch here (edges/faces only), so
            # the broken-profile early return is a no-op — kept for
            # the shared shape (a future profiled panel inherits it).
            if self._refresh_status_broken():
                return
            # F4 (D6): a commit-path write failed loudly — the status
            # shows the failure instead of the stale normal status.
            if self._refresh_status_apply_error():
                return
            self.operation_label.setText(
                "Operation: Fillet (rounds the selected edges)")
            self.selection_label.setText(self._selection_text())
            base = self._base()
            radius = self.radius_spin.value()
            if base is None:
                msgs = ["No solid to fillet yet — extrude a solid "
                        "first; there are no edges to round."]
            elif not self._edges and not self._faces:
                msgs = ["Pick an edge or a face in the canvas — the "
                        "dialog waits here until you do."]
            elif radius <= 0.0:
                msgs = ["Radius must be more than 0 mm — the fillet "
                        "cannot be built with radius 0."]
            elif not self.recompute_check.isChecked():
                msgs = ["Live preview is off — the radius is not "
                        "checked until OK; the preview shows the "
                        "last recompute."]
            else:
                try:
                    valid = self.feature.isValid()
                except Exception:
                    valid = False
                if not valid:
                    msgs = ["Radius %.1f mm is too large for the "
                            "selected edges — the fillet cannot be "
                            "built. Try a smaller radius."
                            % radius]
                else:
                    removed = self._removed_volume()
                    if removed is None:
                        msgs = ["Fillet · R%.3g mm — the volume "
                                "change could not be measured."
                                % radius]
                    elif abs(removed) <= 1e-6:
                        msgs = ["Fillet · R%.3g mm — the fillet "
                                "builds but changes nothing."
                                % radius]
                    elif removed > 0.0:
                        msgs = ["Fillet · R%.3g mm · %s — removes "
                                "%.1f mm³ — adjust the radius, the "
                                "preview updates as you type."
                                % (radius,
                                   self._selection_text()[len("Edges: "):],
                                   removed)]
                    else:
                        msgs = ["Fillet · R%.3g mm · %s — adds "
                                "%.1f mm³ (concave edge) — adjust "
                                "the radius, the preview updates as "
                                "you type."
                                % (radius,
                                   self._selection_text()[len("Edges: "):],
                                   -removed)]
            self.status_label.setText(" ".join(msgs))
            vol = pad_volume(self.feature) if self.feature is not None else None
            if base is None:
                self.volume_label.setText(
                    "Volume: — (no solid to fillet yet)")
            elif not self._edges and not self._faces:
                self.volume_label.setText("Volume: —")
            elif not self.recompute_check.isChecked():
                if vol is not None:
                    self.volume_label.setText(
                        "Volume: %.1f mm³ (stale — live preview off)"
                        % vol)
                else:
                    self.volume_label.setText(
                        "Volume: — (live preview off)")
            else:
                try:
                    valid = self.feature.isValid()
                except Exception:
                    valid = False
                if not valid:
                    self.volume_label.setText(
                        "Volume: — (feature is not valid with these "
                        "settings)")
                elif vol is not None:
                    self.volume_label.setText("Volume: %.1f mm³" % vol)
                else:
                    self.volume_label.setText(
                        "Volume: — (feature is not valid with these "
                        "settings)")
            self._update_profile_button()
            self._update_ok_button()

        def accept(self):
            """OK, with the refusal reason said inline.

            The base accept() recomputes and refuses when the
            feature is invalid (the recompute-off backstop — with
            live preview off, validity is stale, so OK stays
            usable and accept() is what catches a too-large
            radius).  But the base refusal path calls
            _refresh_status(), which reports "Live preview is off"
            when recompute is off — hiding the reason the dialog
            stayed open.  So on a refusal with edges/faces picked
            and a positive radius, when the feature is invalid,
            say the reason here: the radius is too large.
            """
            ret = super().accept()
            if ret:
                return ret
            if not self._edges and not self._faces:
                return ret
            if self.radius_spin.value() <= 0.0:
                return ret
            try:
                valid = self.feature.isValid()
            except Exception:
                valid = True
            if not valid:
                try:
                    self.status_label.setText(
                        "Radius %.1f mm is too large for the "
                        "selected edges — the fillet cannot be "
                        "built. Try a smaller radius."
                        % self.radius_spin.value())
                except Exception:
                    pass
            return ret

        # -- Piece 5: param snapshot / restore -------------------------
        # The panel never leaves for sketch edit, so this is dead
        # code in practice — but the snapshot carries the radius +
        # edge/face lists, and the kind map entry ("fillet") exists,
        # so a future leave/return path restores the panel exactly.
        def _snapshot_params(self):
            return {
                "radius": self.radius_spin.value(),
                "edges": list(self._edges),
                "faces": list(self._faces),
            }

        def _restore_params(self, params):
            try:
                self.radius_spin.setValue(
                    float(params.get("radius", 1.0)))
            except Exception:
                pass
            try:
                self._edges = list(params.get("edges") or [])
            except Exception:
                self._edges = []
            try:
                self._faces = list(params.get("faces") or [])
            except Exception:
                self._faces = []

        def _focus_param_field(self):
            try:
                self.radius_spin.setFocus()
            except Exception:
                pass

    class ModernFilletCommand:
        """Guided Fillet — Modern-style fillet driving PartDesign::Fillet."""

        def GetResources(self):
            return {
                "MenuText": "Modern Fillet…",
                "Pixmap": "PartDesign_Fillet",
                "ToolTip": "Guided fillet: pick edges or faces in the "
                           "canvas — a face pick fillets all its "
                           "edges — with the radius live. Drives "
                           "PartDesign::Fillet.",
            }

        def Activated(self):
            global _active_panel
            if not _open_guided_panel("Modern_Fillet"):
                return
            doc = ensure_document()
            body = ensure_body(doc)
            # The panel opens EMPTY (recording C-3): no edges, no
            # faces — both are picked in-canvas inside the panel.
            # The Fillet is uncomputed until an edge/face is picked;
            # recomputing now would only show a null shape.
            doc.openTransaction("Modern Fillet")
            try:
                fil = doc.addObject("PartDesign::Fillet", "Fillet")
                body.addObject(fil)
                fil.Radius = 1.0
                # No Base yet, no recompute: the Fillet has no edges
                # to round until the user picks them.
            except Exception as exc:  # noqa: BLE001 - abort, report
                doc.abortTransaction()
                App.Console.PrintError(
                    "Modern_Fillet: could not create the Fillet (%s)\n"
                    % exc)
                raise
            panel = GuidedFilletPanel(doc, body, fil)
            _active_panel = panel
            Gui.Control.showDialog(panel)
            # The task view builds the OK/Cancel buttons after
            # showDialog returns; grey OK once they exist.
            try:
                QtCore.QTimer.singleShot(0, panel._update_ok_button)
            except Exception:
                pass

        def IsActive(self):
            return True

    class GuidedChamferPanel(GuidedPanelBase):
        """Python TaskDialog driving PartDesign::Chamfer (Piece 6d).

        The standalone Guided Chamfer command — the last of the four
        Piece 6 commands.  Behaviour:

        * The dialog opens EMPTY: Edges/Faces "Select", OK GREYED
          until the input is valid.  It never errors on incomplete
          input — it waits (recording §4 C-5).  The edges/faces are
          picked INSIDE the panel, in the canvas: clicks accumulate
          (several edges, several faces, or a mix); a face pick
          adds all its edges (recording Chamfer — the dome's rim
          edge, ~9 s / 4 clicks).
        * Pick row (the P6b face-row pattern): the solid stays
          VISIBLE for the pick (the edges/faces are ON it), the
          body's sketches are hidden (a sketch region would win
          the pick over a solid face at the same screen point —
          measured Dec 5, P6b), and a 250 ms timer re-asserts the
          solid's visibility against the Body view provider's
          "only the Tip is visible" enforcement.
        * Tip-pick mapping: once the Chamfer is valid its own Tip
          covers the pick point (P6b bug 10), so later picks land
          on the Tip and are mapped back to the base edges/faces
          geometrically (``chamfer_edge_to_base`` /
          ``chamfer_face_to_base``).  A pick on the chamfer face itself
          maps to nothing and is refused inline ("that edge/face
          is part of the chamfer itself — pick a sharp edge/face").
        * Size 1.0 pre-filled (the stock default) with live preview from the first keystroke.
          The preview is the SOLID colour (a chamfer bevels edges
          — it is not a Cut, so no red).
        * The headline check: a size the chamfer cannot be built
          with (too large for the selected edges — or size 0)
          is reported inline ("too large for the selected edges
          — try a smaller size") and greys OK, instead of
          failing only as a Report-view recompute error.  The
          check reads the feature's validity, never its shape:
          a too-large size leaves the feature Invalid with the
          LAST GOOD shape still attached (probe p6d_probe: s=10 keeps the s=6 volume 820.0), so a
          volume read would lie.  Clearing Base (no selection)
          also clears BaseFeature — stock derives it from the
          Base link, and re-setting Base does NOT restore it
          (probe p6d_probe §10, Dec 5) — so the panel caches the
          base at open
          and restores BaseFeature after a Clear, or a later
          re-pick could never re-set Base (the Clear-then-re-pick
          brick).  With live preview off the validity is stale, so
          OK stays usable and ``accept()`` recomputes and refuses
          (the P2 precedent) — never a silent failure either way.
        * No profile section, no region list, no gap section: a
          Chamfer picks edges/faces on a solid, not a sketch — the
          shared refresh helpers guard on the missing widgets, so
          omitting the sections is safe (as for the Hole).  The
          panel never leaves for sketch edit, so the Piece 5
          snapshot/restore is dead code here — but the kind map
          entry ("chamfer") exists, and the snapshot carries the
          size + edge/face lists.
        * Shared-base fix this panel relies on (found by the P6c
          gate): FreeCAD calls the pick observer's
          ``removeSelection`` with THREE arguments (doc, obj, sub)
          — unlike ``addSelection``, there is no click point — so
          the old four-argument signature raised TypeError on every
          unpick and no panel's ``_on_canvas_unpick`` ever fired.
          The signature is corrected in the base; Ctrl-click unpick
          works for every guided panel.  Verified present before
          building this piece.
        """

        def __init__(self, doc, body, feature):
            super().__init__(doc, body, feature)
            self._command_name = "Modern Chamfer"
            self._panel_kind = "chamfer"
            # Always a Chamfer — no feature replacement ever happens,
            # so _feature_kind never changes after this.
            self._feature_kind = "Chamfer"
            # Shared-base profile state (no sketch is ever picked,
            # but the base helpers read these — keep them None/[]).
            self.sketch = None
            self._subs = []  # always [] for a Chamfer (no profile)
            self._edit_sketch = None  # no sketch edit from this panel
            # Edge/face state: subnames on the base feature
            # (feature.BaseFeature).  A face sub chamfers all its
            # edges (stock accepts it directly — see face_edges).
            self._edges = []
            self._faces = []
            # The base solid, cached at open (see _base): setting
            # Base=None also clears BaseFeature (stock: it is
            # derived from the Base link — probe p6d_probe
            # §10, Dec 5), so the panel keeps its own reference
            # and restores
            # BaseFeature after a Clear, or a later re-pick could
            # never re-set Base.
            try:
                self._base_obj = feature.BaseFeature
            except Exception:
                self._base_obj = None
            # Sketches hidden while the pick row is current (see
            # _apply_pick_visibility): (sketch, was_visible).
            self._hidden_sketches_for_pick = []
            # Timer that re-asserts the solid's visibility while
            # the pick row is current (see _apply_pick_visibility).
            self._pick_row_timer = None
            # Pick rows (architect SF-3): the single edges row keeps
            # the solid VISIBLE (the edges/faces are ON the solid).
            self._register_pick_row("edges", hide_solid=False)
            self._build_form()
            self._update_ok_button()
            self._refresh_status()
            try:
                self.feature.ViewObject.showPreview(True)
            except Exception:
                pass
            # The pick row wants the solid visible (a show-row):
            # force the BaseFeature visible so its edges/faces are
            # clickable — the P2 axis-row / P6b face-row pattern.
            self._apply_pick_visibility()

        # -- pick-row sketch visibility + solid re-assert ------------
        def _apply_pick_visibility(self):
            """Base solid policy, plus sketch visibility per row.

            Measured Dec 5 (P6b minimal probe): with the Pad's
            sketch visible, a canvas click at the centre of the top
            face returns the sketch's InternalFace1, not Face6 —
            the sketch region wins the pick over the solid face at
            the same screen point.  So the pick row hides the
            body's sketches (the edges/faces are ON the solid, the
            sketches are only in the way).  Record/restore
            discipline mirrors _shown_for_pick/_hidden_for_pick.
            """
            super()._apply_pick_visibility()
            if self._pick_rows.get(self._current_pick_row, False):
                self._stop_pick_row_timer()
                self._restore_hidden_sketches_for_pick()
            else:
                self._hide_body_sketches_for_pick()
                self._start_pick_row_timer()

        def _start_pick_row_timer(self):
            """Re-assert the solid's visibility while the pick row
            is current (250 ms).

            Measured Dec 5 (P6b visibility probe): _show_solid_
            for_pick sets the BaseFeature visible at panel open,
            but the Body view provider re-enforces "only the Tip
            is visible" ~0.3 s later, on the next view update —
            the P2 "one-shot flip, then the set sticks" finding
            does NOT hold for these panels (the flip fires after
            the synchronous re-assert, so by click time the Pad is
            invisible and the face is unpickable; the gate's one
            Face6 success was timing luck).  The timer re-asserts
            after the enforcement has fired; a set made after the
            enforcement sticks (P2 dbg4), and the timer keeps it
            true through any later recompute-triggered enforcement
            while the panel is open.  It stops on teardown, so it
            never fights the post-OK display.
            """
            if self._pick_row_timer is not None:
                return
            try:
                timer = QtCore.QTimer()
                timer.setInterval(250)
                timer.timeout.connect(self._reaffirm_pick_row_visibility)
                timer.start()
                self._pick_row_timer = timer
            except Exception:
                self._pick_row_timer = None

        def _stop_pick_row_timer(self):
            timer = self._pick_row_timer
            self._pick_row_timer = None
            if timer is not None:
                try:
                    timer.stop()
                except Exception:
                    pass

        def _reaffirm_pick_row_visibility(self):
            if self._closed or self._torn_down:
                self._stop_pick_row_timer()
                return
            if self._pick_rows.get(self._current_pick_row, False):
                self._stop_pick_row_timer()
                return
            try:
                base = self.feature.BaseFeature
            except Exception:
                base = None
            if base is None:
                return
            try:
                vobj = base.ViewObject
                if vobj is not None and not vobj.Visibility:
                    vobj.Visibility = True
            except Exception:
                pass

        def _hide_body_sketches_for_pick(self):
            for sk in find_sketches(self.doc, self.body):
                try:
                    vobj = sk.ViewObject
                    if vobj is None:
                        continue
                    if any(o is sk for o, _w in
                           self._hidden_sketches_for_pick):
                        continue
                    if vobj.Visibility:
                        self._hidden_sketches_for_pick.append(
                            (sk, True))
                        vobj.Visibility = False
                except Exception:
                    pass

        def _restore_hidden_sketches_for_pick(self):
            for obj, was_visible in self._hidden_sketches_for_pick:
                try:
                    if obj.ViewObject is not None:
                        obj.ViewObject.Visibility = bool(was_visible)
                except Exception:
                    pass
            self._hidden_sketches_for_pick = []


        def _teardown(self, restore_hidden=True):
            # Never leave the body's sketches hidden after the
            # panel closes (the pick row hides them while picking).
            self._stop_pick_row_timer()
            self._restore_hidden_sketches_for_pick()
            super()._teardown(restore_hidden=restore_hidden)

        # -- form -------------------------------------------------------
        def _build_form(self):
            form = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(form)

            title = QtWidgets.QLabel("<b>Modern Chamfer</b>")
            layout.addWidget(title)

            # Target Body (architect SF-5): the panel shows which Body
            # it targeted — and offers the picker below (Piece 8)
            # when several Bodies exist and none is active.
            self.body_label = QtWidgets.QLabel(
                "Body: %s" % self.body.Label)
            layout.addWidget(self.body_label)
            # Piece 8: the Body picker row (shown only when the
            # target is ambiguous — several Bodies, none active).
            layout.addWidget(self._create_body_picker_section())

            self.status_label = QtWidgets.QLabel()
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # Edges/Faces row — Modern: "Edges/Faces/Features
            # Select" until picked.  Clicks accumulate; a face pick
            # adds all its edges.
            layout.addWidget(QtWidgets.QLabel("Edges/Faces:"))
            pick_row = QtWidgets.QHBoxLayout()
            self.pick_btn = QtWidgets.QPushButton("Select")
            # The shared base calls this widget profile_btn (see
            # _update_profile_button, overridden below) — keep the
            # alias so no base helper ever sees a missing attribute.
            self.profile_btn = self.pick_btn
            self.pick_btn.setToolTip(
                "Click edges or faces in the canvas — several clicks "
                "accumulate. A face pick chamfers all its edges.")
            self.pick_btn.clicked.connect(self._on_pick_button)
            pick_row.addWidget(self.pick_btn, 1)
            self.clear_btn = QtWidgets.QPushButton("Clear")
            self.clear_btn.setToolTip(
                "Clear the edge/face selection.")
            self.clear_btn.clicked.connect(self._on_clear_selection)
            pick_row.addWidget(self.clear_btn)
            layout.addLayout(pick_row)

            # Selection readout — what is picked, and how many edges
            # that is (a face counts as all its edges).
            self.selection_label = QtWidgets.QLabel()
            self.selection_label.setWordWrap(True)
            layout.addWidget(self.selection_label)

            # Operation row — a Chamfer is always a chamfer; the combo
            # exists (disabled, single entry) so the shared snapshot
            # code, which reads operation_combo, keeps working.
            op_row = QtWidgets.QHBoxLayout()
            op_row.addWidget(QtWidgets.QLabel("Operation:"))
            self.operation_combo = QtWidgets.QComboBox()
            self.operation_combo.addItems(["Chamfer"])
            self.operation_combo.setEnabled(False)
            op_row.addWidget(self.operation_combo, 1)
            layout.addLayout(op_row)
            self.operation_label = QtWidgets.QLabel()
            self.operation_label.setWordWrap(True)
            layout.addWidget(self.operation_label)

            # Parameters — Size 1.0 pre-filled (the corpus value;
            # also the stock default).
            layout.addWidget(QtWidgets.QLabel("Chamfer:"))
            grid = QtWidgets.QGridLayout()

            grid.addWidget(QtWidgets.QLabel("Size:"), 0, 0)
            self.size_spin = QtWidgets.QDoubleSpinBox()
            self.size_spin.setRange(0.0, 100000.0)
            self.size_spin.setValue(1.0)
            self.size_spin.setSuffix(" mm")
            self.size_spin.setDecimals(3)
            self.size_spin.valueChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.size_spin, 0, 1)

            layout.addLayout(grid)

            self.recompute_check = QtWidgets.QCheckBox(
                "Recompute on change (live preview)")
            self.recompute_check.setChecked(True)
            self.recompute_check.setToolTip(
                "When off, parameter edits do nothing visible until "
                "OK — the stock panel goes dead the same way (S13).")
            self.recompute_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.recompute_check)

            self.volume_label = QtWidgets.QLabel()
            layout.addWidget(self.volume_label)
            layout.addStretch(1)

            self.form = form
            self._plane_entries = []  # (label, (obj, subname))

        # -- selection state --------------------------------------------
        def _base(self):
            """The feature whose edges/faces the subs name (the
            Chamfer's BaseFeature — the Body Tip before this
            feature), or None when there is no solid yet.

            The cached object from panel open (see __init__):
            setting Base=None clears the feature's BaseFeature,
            so the live property cannot be the source of truth
            after a Clear — the cache is.
            """
            if self._base_obj is not None:
                return self._base_obj
            try:
                return self.feature.BaseFeature
            except Exception:
                return None

        def _base_shape(self):
            base = self._base()
            if base is None:
                return None
            try:
                shape = base.Shape
            except Exception:
                return None
            if shape is None or shape.isNull():
                return None
            return shape

        def _total_edges(self):
            """How many edges the current selection chamfers: picked
            edges plus every edge of every picked face."""
            n = len(self._edges)
            shape = self._base_shape()
            if shape is not None:
                for face_sub in self._faces:
                    n += len(face_edges(shape, face_sub))
            return n

        def _selection_text(self):
            if not self._edges and not self._faces:
                return "Edges: —"
            parts = []
            if self._edges:
                parts.append("%d edge%s (%s)"
                             % (len(self._edges),
                                "s" if len(self._edges) != 1 else "",
                                ", ".join(self._edges)))
            for face_sub in self._faces:
                shape = self._base_shape()
                n = (len(face_edges(shape, face_sub))
                     if shape is not None else 0)
                parts.append("1 face (%s — %d edge%s)"
                             % (face_sub, n,
                                "s" if n != 1 else ""))
            total = self._total_edges()
            return ("Edges: %s — %d edge%s total"
                    % (" + ".join(parts), total,
                       "s" if total != 1 else ""))

        def _update_profile_button(self):
            """The pick button follows the selection (the shared
            base's version is profile/sketch shaped, so this panel
            overrides it — no region list or gap section exists
            here, and the shared refresh helpers guard on the
            missing widgets)."""
            total = self._total_edges()
            if not self._edges and not self._faces:
                self.pick_btn.setText("Select")
            elif total == 1:
                self.pick_btn.setText("1 selected")
            else:
                self.pick_btn.setText("%d selected" % total)
            self.clear_btn.setEnabled(
                bool(self._edges or self._faces))

        def _sync_region_selection(self):
            """Mirror the panel's edge/face selection into the 3D
            view, so a picked edge highlights in the canvas exactly
            like a canvas click (and Clear clears the highlight).
            The observer echo is suppressed with ``_applying`` —
            the pick handlers return early on it — and selection
            notifications are synchronous, so the guard covers the
            whole call.  (The base version mirrors a sketch
            profile; this panel has none, so it is overridden.)"""
            if Gui is None:
                return
            self._applying = True
            try:
                try:
                    Gui.Selection.clearSelection()
                except Exception:
                    pass
                base = self._base()
                if base is not None:
                    for sub in list(self._edges) + list(self._faces):
                        try:
                            Gui.Selection.addSelection(base, sub)
                        except Exception:
                            pass
            finally:
                self._applying = False

        def _on_pick_button(self):
            self._set_pick_row("edges")
            self.status_label.setText(
                "Click an edge or a face in the canvas — several "
                "clicks accumulate; a face pick chamfers all its "
                "edges.")

        def _on_clear_selection(self):
            if not self._edges and not self._faces:
                return
            self._edges = []
            self._faces = []
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _clear_input_for_body_change(self):
            """Piece 8: the picked edges/faces belonged to the old
            Body's solid — drop them with the profile (the feature
            re-syncs to an empty Base in _retarget_body)."""
            super()._clear_input_for_body_change()
            self._edges = []
            self._faces = []
            try:
                self._update_ok_button()
            except Exception:
                pass

        # -- picks --------------------------------------------------------
        def _add_edge(self, edge_sub):
            """Add one edge sub; True when the selection changed."""
            if edge_sub in self._edges:
                return False
            # Already covered by a picked face: the face chamfers it.
            shape = self._base_shape()
            if shape is not None:
                for face_sub in self._faces:
                    if edge_sub in face_edges(shape, face_sub):
                        self.status_label.setText(
                            "%s is already included in %s — the face "
                            "chamfers it." % (edge_sub, face_sub))
                        return False
            self._edges.append(edge_sub)
            return True

        def _add_face(self, face_sub):
            """Add one face sub; True when the selection changed.
            Individually picked edges of that face are dropped —
            the face chamfers them, and the Base stays clean."""
            if face_sub in self._faces:
                return False
            shape = self._base_shape()
            if shape is not None:
                covered = set(face_edges(shape, face_sub))
                self._edges = [e for e in self._edges
                               if e not in covered]
            self._faces.append(face_sub)
            return True

        def _remove_edge(self, edge_sub):
            if edge_sub in self._edges:
                self._edges.remove(edge_sub)
                return True
            return False

        def _remove_face(self, face_sub):
            if face_sub in self._faces:
                self._faces.remove(face_sub)
                return True
            return False

        def _after_pick_change(self):
            """Sync + status after the selection changed; focus the
            Size field when the panel becomes valid (P1 QA SF-4),
            so typing goes straight there — no extra click on the
            field, and the counted flow is honestly 4 actions
            (open, click, type, OK)."""
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()
            if self._is_valid():
                try:
                    self.size_spin.setFocus()
                except Exception:
                    pass

        def _on_canvas_pick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            base = self._base()
            if base is None:
                self.status_label.setText(
                    "No solid to chamfer yet — extrude a solid first; "
                    "there are no edges to chamfer.")
                return
            if target.isDerivedFrom("Sketcher::SketchObject"):
                self.status_label.setText(
                    "Pick an edge or a face of the solid — not a "
                    "sketch.")
                return
            base_name = getattr(base, "Name", None)
            feat_name = getattr(self.feature, "Name", None)
            target_name = getattr(target, "Name", None)
            changed = False
            if target_name == base_name:
                # Direct pick on the base solid: the sub names the
                # base edge/face itself.
                if sub.startswith("Edge"):
                    changed = self._add_edge(sub)
                elif sub.startswith("Face"):
                    changed = self._add_face(sub)
                elif sub == "":
                    self.status_label.setText(
                        "Click an edge or a face of the solid — not "
                        "the whole solid.")
                    return
                else:
                    self.status_label.setText(
                        "Pick an edge or a face of the solid.")
                    return
            elif target_name == feat_name:
                # Tip pick: the Chamfer is valid, so its own chamfered
                # solid covers the pick point (P6b bug 10) — map the
                # picked edge/face back to the base geometrically.
                try:
                    shape = self.feature.Shape
                except Exception:
                    shape = None
                if shape is None or shape.isNull():
                    return
                if sub.startswith("Edge"):
                    try:
                        picked = shape.getElement(sub)
                    except Exception:
                        picked = None
                    names = chamfer_edge_to_base(
                        picked, self._base_shape())
                    if names:
                        changed = self._add_edge(names[0])
                    else:
                        self.status_label.setText(
                            "That edge is part of the chamfer itself "
                            "— pick a sharp edge of the original "
                            "solid.")
                        return
                elif sub.startswith("Face"):
                    try:
                        picked = shape.getElement(sub)
                    except Exception:
                        picked = None
                    name = chamfer_face_to_base(
                        picked, self._base_shape())
                    if name:
                        changed = self._add_face(name)
                    else:
                        self.status_label.setText(
                            "That face is already chamfered — pick a "
                            "sharp face of the original solid.")
                        return
                else:
                    return
            elif (target.isDerivedFrom("Part::Feature")
                    and self.body.hasObject(target)):
                self.status_label.setText(
                    "Pick an edge or a face of the current solid — "
                    "not an earlier feature.")
                return
            else:
                self.status_label.setText(
                    "Pick an edge or a face of the solid.")
                return
            if not changed:
                return
            self._after_pick_change()

        def _on_canvas_unpick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            base = self._base()
            if base is None:
                return
            if target.isDerivedFrom("Sketcher::SketchObject"):
                return
            base_name = getattr(base, "Name", None)
            feat_name = getattr(self.feature, "Name", None)
            target_name = getattr(target, "Name", None)
            changed = False
            if target_name == base_name:
                if sub.startswith("Edge"):
                    changed = self._remove_edge(sub)
                elif sub.startswith("Face"):
                    changed = self._remove_face(sub)
                else:
                    return
            elif target_name == feat_name:
                try:
                    shape = self.feature.Shape
                except Exception:
                    shape = None
                if shape is None or shape.isNull():
                    return
                if sub.startswith("Edge"):
                    try:
                        picked = shape.getElement(sub)
                    except Exception:
                        picked = None
                    names = chamfer_edge_to_base(
                        picked, self._base_shape())
                    if names:
                        changed = self._remove_edge(names[0])
                    else:
                        return
                elif sub.startswith("Face"):
                    try:
                        picked = shape.getElement(sub)
                    except Exception:
                        picked = None
                    name = chamfer_face_to_base(
                        picked, self._base_shape())
                    if name:
                        changed = self._remove_face(name)
                    else:
                        return
                else:
                    return
            else:
                return
            if not changed:
                return
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        # -- operation + feature sync --------------------------------------
        def _resolved_operation(self):
            """("Chamfer", False) — a Chamfer bevels edges; it is not
            a Cut, so the preview is the solid colour, not red."""
            return ("Chamfer", False)

        def _removed_volume(self):
            """Signed volume change (base - chamfered) in mm^3 for the
            current params, or None when there is no base, no
            selection, or the chamfer does not build (see
            chamfer_removed_volume)."""
            base = self._base()
            if base is None:
                return None
            subs = list(self._edges) + list(self._faces)
            if not subs:
                return None
            return chamfer_removed_volume(
                self.body, base, subs, self.size_spin.value(),
                feature=self.feature)

        def _sync_feature(self):
            """Make the feature object match the panel's input.

            Always a Chamfer — the panel's params ARE the Chamfer's
            params, so there is no feature replacement here.  With
            no edges/faces yet there is nothing to compute: clear
            the Base and return WITHOUT recomputing, so a Chamfer
            with no Base does not log a spurious error (and its
            null shape is never shown as a preview).
            """
            if not self._edges and not self._faces:
                self._clear_apply_error()
                try:
                    self.feature.Base = None
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not clear the chamfer base: %s" % exc)
                    return
                # Setting Base=None also clears BaseFeature (stock:
                # it is derived from the Base link — probe
                # p6d_probe §10, Dec 5), and re-setting Base later
                # does NOT restore it.  Restore it from the cached
                # base now, or the panel loses its solid and a later
                # re-pick can never re-set Base (the Clear-then-
                # re-pick brick).
                if self._base_obj is not None:
                    try:
                        self.feature.BaseFeature = self._base_obj
                    except Exception as exc:  # noqa: BLE001 - loud (F4)
                        self._report_apply_error(
                            "Could not restore the chamfer base link: "
                            "%s" % exc)
                        return
                self._apply_preview_color()
                return
            self._clear_apply_error()
            self._apply_params()
            self._apply_preview_color()
            if self.recompute_check.isChecked():
                try:
                    self.doc.recompute()
                except Exception:
                    pass

        def _apply_params(self):
            if self.feature is None:
                return
            base = self._base()
            if base is not None:
                try:
                    self.feature.Base = (
                        base, list(self._edges) + list(self._faces))
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not set the chamfer base (%d edges, "
                        "%d faces): %s"
                        % (len(self._edges), len(self._faces), exc))
                    return
            try:
                self.feature.Size = float(self.size_spin.value())
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the chamfer size (%.3f mm): %s"
                    % (self.size_spin.value(), exc))

        # -- parameters / live preview ------------------------------------
        def _is_valid(self):
            if self._base() is None:
                return False
            if not self._edges and not self._faces:
                return False
            if self.size_spin.value() <= 0.0:
                return False
            # The headline check: the chamfer must build with this
            # size.  Read the feature's validity, never its
            # shape — a too-large size leaves the feature Invalid
            # with the LAST GOOD shape still attached, so a volume
            # read would lie.  Gated on live preview: with
            # recompute off the validity is stale, so OK stays
            # usable and accept() recomputes and refuses (the P2
            # precedent) — never a silent failure either way.
            if self.recompute_check.isChecked():
                try:
                    if not self.feature.isValid():
                        return False
                except Exception:
                    return False
            return True

        def _refresh_status(self):
            # Piece 9: no profile sketch here (edges/faces only), so
            # the broken-profile early return is a no-op — kept for
            # the shared shape (a future profiled panel inherits it).
            if self._refresh_status_broken():
                return
            # F4 (D6): a commit-path write failed loudly — the status
            # shows the failure instead of the stale normal status.
            if self._refresh_status_apply_error():
                return
            self.operation_label.setText(
                "Operation: Chamfer (bevels the selected edges at 45°)")
            self.selection_label.setText(self._selection_text())
            base = self._base()
            size = self.size_spin.value()
            if base is None:
                msgs = ["No solid to chamfer yet — extrude a solid "
                        "first; there are no edges to chamfer."]
            elif not self._edges and not self._faces:
                msgs = ["Pick an edge or a face in the canvas — the "
                        "dialog waits here until you do."]
            elif size <= 0.0:
                msgs = ["Size must be more than 0 mm — the chamfer "
                        "cannot be built with size 0."]
            elif not self.recompute_check.isChecked():
                msgs = ["Live preview is off — the size is not "
                        "checked until OK; the preview shows the "
                        "last recompute."]
            else:
                try:
                    valid = self.feature.isValid()
                except Exception:
                    valid = False
                if not valid:
                    msgs = ["Size %.1f mm is too large for the "
                            "selected edges — the chamfer cannot be "
                            "built. Try a smaller size."
                            % size]
                else:
                    removed = self._removed_volume()
                    if removed is None:
                        msgs = ["Chamfer · Size %.3g mm — the volume "
                                "change could not be measured."
                                % size]
                    elif abs(removed) <= 1e-6:
                        msgs = ["Chamfer · Size %.3g mm — the chamfer "
                                "builds but changes nothing."
                                % size]
                    elif removed > 0.0:
                        msgs = ["Chamfer · Size %.3g mm · %s — removes "
                                "%.1f mm³ — adjust the size, the "
                                "preview updates as you type."
                                % (size,
                                   self._selection_text()[len("Edges: "):],
                                   removed)]
                    else:
                        msgs = ["Chamfer · Size %.3g mm · %s — adds "
                                "%.1f mm³ (concave edge) — adjust "
                                "the size, the preview updates as "
                                "you type."
                                % (size,
                                   self._selection_text()[len("Edges: "):],
                                   -removed)]
            self.status_label.setText(" ".join(msgs))
            vol = pad_volume(self.feature) if self.feature is not None else None
            if base is None:
                self.volume_label.setText(
                    "Volume: — (no solid to chamfer yet)")
            elif not self._edges and not self._faces:
                self.volume_label.setText("Volume: —")
            elif not self.recompute_check.isChecked():
                if vol is not None:
                    self.volume_label.setText(
                        "Volume: %.1f mm³ (stale — live preview off)"
                        % vol)
                else:
                    self.volume_label.setText(
                        "Volume: — (live preview off)")
            else:
                try:
                    valid = self.feature.isValid()
                except Exception:
                    valid = False
                if not valid:
                    self.volume_label.setText(
                        "Volume: — (feature is not valid with these "
                        "settings)")
                elif vol is not None:
                    self.volume_label.setText("Volume: %.1f mm³" % vol)
                else:
                    self.volume_label.setText(
                        "Volume: — (feature is not valid with these "
                        "settings)")
            self._update_profile_button()
            self._update_ok_button()

        def accept(self):
            """OK, with the refusal reason said inline.

            The base accept() recomputes and refuses when the
            feature is invalid (the recompute-off backstop — with
            live preview off, validity is stale, so OK stays
            usable and accept() is what catches a too-large
            size).  But the base refusal path calls
            _refresh_status(), which reports "Live preview is off"
            when recompute is off — hiding the reason the dialog
            stayed open.  So on a refusal with edges/faces picked
            and a positive size, when the feature is invalid,
            say the reason here: the size is too large.
            """
            ret = super().accept()
            if ret:
                return ret
            if not self._edges and not self._faces:
                return ret
            if self.size_spin.value() <= 0.0:
                return ret
            try:
                valid = self.feature.isValid()
            except Exception:
                valid = True
            if not valid:
                try:
                    self.status_label.setText(
                        "Size %.1f mm is too large for the "
                        "selected edges — the chamfer cannot be "
                        "built. Try a smaller size."
                        % self.size_spin.value())
                except Exception:
                    pass
            return ret

        # -- Piece 5: param snapshot / restore -------------------------
        # The panel never leaves for sketch edit, so this is dead
        # code in practice — but the snapshot carries the size +
        # edge/face lists, and the kind map entry ("chamfer") exists,
        # so a future leave/return path restores the panel exactly.
        def _snapshot_params(self):
            return {
                "size": self.size_spin.value(),
                "edges": list(self._edges),
                "faces": list(self._faces),
            }

        def _restore_params(self, params):
            try:
                self.size_spin.setValue(
                    float(params.get("size", 1.0)))
            except Exception:
                pass
            try:
                self._edges = list(params.get("edges") or [])
            except Exception:
                self._edges = []
            try:
                self._faces = list(params.get("faces") or [])
            except Exception:
                self._faces = []

        def _focus_param_field(self):
            try:
                self.size_spin.setFocus()
            except Exception:
                pass

    class ModernChamferCommand:
        """Guided Chamfer — Modern-style chamfer driving PartDesign::Chamfer."""

        def GetResources(self):
            return {
                "MenuText": "Modern Chamfer…",
                "Pixmap": "PartDesign_Chamfer",
                "ToolTip": "Guided chamfer: pick edges or faces in the "
                           "canvas — a face pick chamfers all its "
                           "edges — with the size live. Drives "
                           "PartDesign::Chamfer.",
            }

        def Activated(self):
            global _active_panel
            if not _open_guided_panel("Modern_Chamfer"):
                return
            doc = ensure_document()
            body = ensure_body(doc)
            # The panel opens EMPTY (recording C-3): no edges, no
            # faces — both are picked in-canvas inside the panel.
            # The Chamfer is uncomputed until an edge/face is picked;
            # recomputing now would only show a null shape.
            doc.openTransaction("Modern Chamfer")
            try:
                cham = doc.addObject("PartDesign::Chamfer", "Chamfer")
                body.addObject(cham)
                cham.Size = 1.0
                # v1 is Equal distance only (the recording's type);
                # Two distances / Distance and Angle are recorded
                # follow-ups, not built here.
                cham.ChamferType = "Equal distance"
                # No Base yet, no recompute: the Chamfer has no edges
                # to chamfer until the user picks them.
            except Exception as exc:  # noqa: BLE001 - abort, report
                doc.abortTransaction()
                App.Console.PrintError(
                    "Modern_Chamfer: could not create the Chamfer (%s)\n"
                    % exc)
                raise
            panel = GuidedChamferPanel(doc, body, cham)
            _active_panel = panel
            Gui.Control.showDialog(panel)
            # The task view builds the OK/Cancel buttons after
            # showDialog returns; grey OK once they exist.
            try:
                QtCore.QTimer.singleShot(0, panel._update_ok_button)
            except Exception:
                pass

        def IsActive(self):
            return True

    class GuidedShellPanel(GuidedPanelBase):
        """Python TaskDialog driving PartDesign::Thickness (Piece 10a).

        The first of the Piece 10 second wave (Shell / Pattern /
        Mirror / Loft / Sweep, one per piece, same shell).
        Behaviour:

        * The dialog opens EMPTY: Faces "Select", OK GREYED until
          the input is valid.  It never errors on incomplete input
          — it waits (recording §4 C-5).  The faces to remove are
          picked INSIDE the panel, in the canvas: clicks accumulate
          (several faces); an edge pick is refused inline — a shell
          removes whole faces, not edges.
        * Pick row (the P6b face-row pattern): the solid stays
          VISIBLE for the pick (the faces are ON it), the body's
          sketches are hidden (a sketch region would win the pick
          over a solid face at the same screen point — measured
          Dec 5, P6b), and a 250 ms timer re-asserts the solid's
          visibility against the Body view provider's "only the
          Tip is visible" enforcement.
        * Tip-pick mapping: once the Shell is valid its own Tip
          covers the pick point (P6b bug 10), so later picks land
          on the Tip and are mapped back to the base faces
          geometrically (``shell_face_to_base``).  A pick on a
          shell (cavity) face itself maps to nothing and is
          refused inline ("that face is part of the shell itself
          — pick a face of the original solid").
        * Thickness 1.0 pre-filled (the stock default — the
          ``Value`` property) with live preview from the first
          keystroke; the preview is the SOLID colour (a shell
          hollows the solid — it is not a Cut, so no red).
          Thickness field takes focus when the selection becomes
          valid (P1 QA SF-4).
        * The headline check is GEOMETRIC, not validity: a
          thickness the shell cannot be built with (too large for
          the solid — or thickness 0) is reported inline ("too
          large for the solid — try a smaller thickness") and
          greys OK, instead of failing only as a Report-view
          recompute error.  Stock ``PartDesign::Thickness`` stays
          valid=True with the BASE solid still attached when the
          thickness is too large (probes p10a_probe /
          p10a_probe4: t=6 on the 10 mm block stays valid, State
          Up-to-date, vol 1000, 6 faces), so the panel reads the
          volume, never validity alone (see
          ``shell_removed_volume``).  Clearing Base (no selection)
          also clears BaseFeature — stock derives it from the
          Base link, and re-setting Base does NOT restore it
          (probe p10a_probe §Base-clearing, Dec 6) — so the panel
          caches the base at open and restores BaseFeature after
          a Clear, or a later re-pick could never re-set Base
          (the Clear-then-re-pick brick — the P6c Fillet finding,
          reproduced for Thickness).  With live preview off the
          geometric check is stale, so OK stays usable and
          ``accept()`` recomputes and refuses with the reason
          inline (the P2 precedent — but the base backstop cannot
          catch it, the feature stays valid, so the Shell panel
          checks geometrically before letting the base commit) —
          never a silent failure either way.
        * No profile section, no region list, no gap section: a
          Shell picks faces on a solid, not a sketch.  The panel
          never leaves for sketch edit (the Piece 5 snapshot
          carries thickness + face list anyway, and the kind-map
          entry "shell" exists).
        * Inside/outside direction is NOT offered in v1: the
          panel pins Reversed=True (inward shell, the Modern
          behaviour), Mode='Skin', Join='Arc' in Activated.
          Setting Reversed=False flips to a different 23-face
          geometry (probe p10a_probe3), so it is never left to
          chance.  Inside/outside is a recorded follow-up.
        * Shared-base fix this panel relies on (found by the P6c
          gate): FreeCAD calls the pick observer's
          ``removeSelection`` with THREE arguments (doc, obj, sub)
          — unlike ``addSelection``, there is no click point — so
          the old four-argument signature raised TypeError on every
          unpick and no panel's ``_on_canvas_unpick`` ever fired.
          The signature is corrected in the base; Ctrl-click unpick
          works for every guided panel.  Verified present before
          building this piece.
        """

        def __init__(self, doc, body, feature):
            super().__init__(doc, body, feature)
            self._command_name = "Modern Shell"
            self._panel_kind = "shell"
            # Always a Thickness — no feature replacement ever happens,
            # so _feature_kind never changes after this.
            self._feature_kind = "Thickness"
            # Shared-base profile state (no sketch is ever picked,
            # but the base helpers read these — keep them None/[]).
            self.sketch = None
            self._subs = []  # always [] for a Shell (no profile)
            self._edit_sketch = None  # no sketch edit from this panel
            # Face state: subnames on the base feature
            # (feature.BaseFeature).  A face sub removes that face;
            # the rest of the solid becomes a wall of the given
            # thickness (stock accepts the face sub directly — probe
            # p10a_probe: Base=(pad, ["Face6"]) at t=1 gives 424).
            self._faces = []
            # The base solid, cached at open (see _base): setting
            # Base=None also clears BaseFeature (stock: it is
            # derived from the Base link — probe p10a_probe, Dec 6),
            # so the panel keeps its own reference and restores
            # BaseFeature after a Clear, or a later re-pick could
            # never re-set Base.
            try:
                self._base_obj = feature.BaseFeature
            except Exception:
                self._base_obj = None
            # Sketches hidden while the pick row is current (see
            # _apply_pick_visibility): (sketch, was_visible).
            self._hidden_sketches_for_pick = []
            # Timer that re-asserts the solid's visibility while
            # the pick row is current (see _apply_pick_visibility).
            self._pick_row_timer = None
            # Pick rows (architect SF-3): the single faces row keeps
            # the solid VISIBLE (the faces are ON the solid).
            self._register_pick_row("faces", hide_solid=False)
            self._build_form()
            self._update_ok_button()
            self._refresh_status()
            try:
                self.feature.ViewObject.showPreview(True)
            except Exception:
                pass
            # The pick row wants the solid visible (a show-row):
            # force the BaseFeature visible so its faces are
            # clickable — the P2 axis-row / P6b face-row pattern.
            self._apply_pick_visibility()

        def _apply_pick_visibility(self):
            """Base solid policy, plus sketch visibility per row.

            Measured Dec 5 (P6b minimal probe): with the Pad's
            sketch visible, a canvas click at the centre of the top
            face returns the sketch's InternalFace1, not Face6 —
            the sketch region wins the pick over the solid face at
            the same screen point.  So the pick row hides the
            body's sketches (the faces are ON the solid, the
            sketches are only in the way).  Record/restore
            discipline mirrors _shown_for_pick/_hidden_for_pick.
            """
            super()._apply_pick_visibility()
            if self._pick_rows.get(self._current_pick_row, False):
                self._stop_pick_row_timer()
                self._restore_hidden_sketches_for_pick()
            else:
                self._hide_body_sketches_for_pick()
                self._start_pick_row_timer()

        def _start_pick_row_timer(self):
            """Re-assert the solid's visibility while the pick row
            is current (250 ms).

            Measured Dec 5 (P6b visibility probe): _show_solid_
            for_pick sets the BaseFeature visible at panel open,
            but the Body view provider re-enforces "only the Tip
            is visible" ~0.3 s later, on the next view update —
            the P2 "one-shot flip, then the set sticks" finding
            does NOT hold for these panels (the flip fires after
            the synchronous re-assert, so by click time the Pad is
            invisible and the face is unpickable; the gate's one
            Face6 success was timing luck).  The timer re-asserts
            after the enforcement has fired; a set made after the
            enforcement sticks (P2 dbg4), and the timer keeps it
            true through any later recompute-triggered enforcement
            while the panel is open.  It stops on teardown, so it
            never fights the post-OK display.
            """
            if self._pick_row_timer is not None:
                return
            try:
                timer = QtCore.QTimer()
                timer.setInterval(250)
                timer.timeout.connect(self._reaffirm_pick_row_visibility)
                timer.start()
                self._pick_row_timer = timer
            except Exception:
                self._pick_row_timer = None

        def _stop_pick_row_timer(self):
            timer = self._pick_row_timer
            self._pick_row_timer = None
            if timer is not None:
                try:
                    timer.stop()
                except Exception:
                    pass

        def _reaffirm_pick_row_visibility(self):
            if self._closed or self._torn_down:
                self._stop_pick_row_timer()
                return
            if self._pick_rows.get(self._current_pick_row, False):
                self._stop_pick_row_timer()
                return
            try:
                base = self.feature.BaseFeature
            except Exception:
                base = None
            if base is None:
                return
            try:
                vobj = base.ViewObject
                if vobj is not None and not vobj.Visibility:
                    vobj.Visibility = True
            except Exception:
                pass

        def _hide_body_sketches_for_pick(self):
            for sk in find_sketches(self.doc, self.body):
                try:
                    vobj = sk.ViewObject
                    if vobj is None:
                        continue
                    if any(o is sk for o, _w in
                           self._hidden_sketches_for_pick):
                        continue
                    if vobj.Visibility:
                        self._hidden_sketches_for_pick.append(
                            (sk, True))
                        vobj.Visibility = False
                except Exception:
                    pass

        def _restore_hidden_sketches_for_pick(self):
            for obj, was_visible in self._hidden_sketches_for_pick:
                try:
                    if obj.ViewObject is not None:
                        obj.ViewObject.Visibility = bool(was_visible)
                except Exception:
                    pass
            self._hidden_sketches_for_pick = []


        def _teardown(self, restore_hidden=True):
            # Never leave the body's sketches hidden after the
            # panel closes (the pick row hides them while picking).
            self._stop_pick_row_timer()
            self._restore_hidden_sketches_for_pick()
            super()._teardown(restore_hidden=restore_hidden)

        # -- form -------------------------------------------------------
        def _build_form(self):
            form = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(form)

            title = QtWidgets.QLabel("<b>Modern Shell</b>")
            layout.addWidget(title)

            # Target Body (architect SF-5): the panel shows which Body
            # it targeted — and offers the picker below (Piece 8)
            # when several Bodies exist and none is active.
            self.body_label = QtWidgets.QLabel(
                "Body: %s" % self.body.Label)
            layout.addWidget(self.body_label)
            # Piece 8: the Body picker row (shown only when the
            # target is ambiguous — several Bodies, none active).
            layout.addWidget(self._create_body_picker_section())

            self.status_label = QtWidgets.QLabel()
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # Faces row — Modern: "Faces Select" until picked.
            # Clicks accumulate; a picked face is removed and the
            # rest of the solid becomes a wall.
            layout.addWidget(QtWidgets.QLabel("Faces to remove:"))
            pick_row = QtWidgets.QHBoxLayout()
            self.pick_btn = QtWidgets.QPushButton("Select")
            # The shared base calls this widget profile_btn (see
            # _update_profile_button, overridden below) — keep the
            # alias so no base helper ever sees a missing attribute.
            self.profile_btn = self.pick_btn
            self.pick_btn.setToolTip(
                "Click faces in the canvas — several clicks "
                "accumulate. A picked face is removed; the rest of "
                "the solid becomes a wall of the given thickness.")
            self.pick_btn.clicked.connect(self._on_pick_button)
            pick_row.addWidget(self.pick_btn, 1)
            self.clear_btn = QtWidgets.QPushButton("Clear")
            self.clear_btn.setToolTip(
                "Clear the face selection.")
            self.clear_btn.clicked.connect(self._on_clear_selection)
            pick_row.addWidget(self.clear_btn)
            layout.addLayout(pick_row)

            # Selection readout — what is picked.
            self.selection_label = QtWidgets.QLabel()
            self.selection_label.setWordWrap(True)
            layout.addWidget(self.selection_label)

            # Operation row — a Shell is always a shell; the combo
            # exists (disabled, single entry) so the shared snapshot
            # code, which reads operation_combo, keeps working.
            op_row = QtWidgets.QHBoxLayout()
            op_row.addWidget(QtWidgets.QLabel("Operation:"))
            self.operation_combo = QtWidgets.QComboBox()
            self.operation_combo.addItems(["Shell"])
            self.operation_combo.setEnabled(False)
            op_row.addWidget(self.operation_combo, 1)
            layout.addLayout(op_row)
            self.operation_label = QtWidgets.QLabel()
            self.operation_label.setWordWrap(True)
            layout.addWidget(self.operation_label)

            # Parameters — Thickness 1.0 pre-filled (the stock
            # default, the Value property).
            layout.addWidget(QtWidgets.QLabel("Shell:"))
            grid = QtWidgets.QGridLayout()

            grid.addWidget(QtWidgets.QLabel("Thickness:"), 0, 0)
            self.thickness_spin = QtWidgets.QDoubleSpinBox()
            self.thickness_spin.setRange(0.0, 100000.0)
            self.thickness_spin.setValue(1.0)
            self.thickness_spin.setSuffix(" mm")
            self.thickness_spin.setDecimals(3)
            self.thickness_spin.valueChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.thickness_spin, 0, 1)

            layout.addLayout(grid)

            self.recompute_check = QtWidgets.QCheckBox(
                "Recompute on change (live preview)")
            self.recompute_check.setChecked(True)
            self.recompute_check.setToolTip(
                "When off, parameter edits do nothing visible until "
                "OK — the stock panel goes dead the same way (S13).")
            self.recompute_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.recompute_check)

            self.volume_label = QtWidgets.QLabel()
            layout.addWidget(self.volume_label)

            layout.addStretch(1)

            self.form = form
            self._plane_entries = []  # (label, (obj, subname))

        def _base(self):
            """The feature whose faces the subs name (the
            Shell's BaseFeature — the Body Tip before this
            feature), or None when there is no solid yet.

            The cached object from panel open (see __init__):
            setting Base=None clears the feature's BaseFeature,
            so the live property cannot be the source of truth
            after a Clear — the cache is.
            """
            if self._base_obj is not None:
                return self._base_obj
            try:
                return self.feature.BaseFeature
            except Exception:
                return None

        def _base_shape(self):
            base = self._base()
            if base is None:
                return None
            try:
                shape = base.Shape
            except Exception:
                return None
            if shape is None or shape.isNull():
                return None
            return shape

        def _selection_text(self):
            if not self._faces:
                return "Faces: —"
            if len(self._faces) == 1:
                return "Faces: 1 face (%s)" % self._faces[0]
            return ("Faces: %d faces (%s)"
                    % (len(self._faces), ", ".join(self._faces)))

        def _update_profile_button(self):
            """The pick button follows the selection (the shared
            base's version is profile/sketch shaped, so this panel
            overrides it — no region list or gap section exists
            here, and the shared refresh helpers guard on the
            missing widgets)."""
            if not self._faces:
                self.pick_btn.setText("Select")
            elif len(self._faces) == 1:
                self.pick_btn.setText("1 selected")
            else:
                self.pick_btn.setText("%d selected" % len(self._faces))
            self.clear_btn.setEnabled(bool(self._faces))

        def _sync_region_selection(self):
            """Mirror the panel's face selection into the 3D view,
            so a picked face highlights in the canvas exactly like
            a canvas click (and Clear clears the highlight). The
            observer echo is suppressed with ``_applying`` — the
            pick handlers return early on it — and selection
            notifications are synchronous, so the guard covers the
            whole call.  (The base version mirrors a sketch
            profile; this panel has none, so it is overridden.)"""
            if Gui is None:
                return
            self._applying = True
            try:
                try:
                    Gui.Selection.clearSelection()
                except Exception:
                    pass
                base = self._base()
                if base is not None:
                    for sub in list(self._faces):
                        try:
                            Gui.Selection.addSelection(base, sub)
                        except Exception:
                            pass
            finally:
                self._applying = False

        def _on_pick_button(self):
            self._set_pick_row("faces")
            self.status_label.setText(
                "Click a face in the canvas — several clicks "
                "accumulate; a picked face is removed and the rest "
                "of the solid becomes a wall.")

        def _on_clear_selection(self):
            if not self._faces:
                return
            self._faces = []
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _clear_input_for_body_change(self):
            """Piece 8: the picked faces belonged to the old Body's
            solid — drop them with the profile (the feature
            re-syncs to an empty Base in _retarget_body)."""
            super()._clear_input_for_body_change()
            self._faces = []
            try:
                self._update_ok_button()
            except Exception:
                pass

        def _add_face(self, face_sub):
            """Add one face sub; True when the selection changed."""
            if face_sub in self._faces:
                return False
            self._faces.append(face_sub)
            return True

        def _remove_face(self, face_sub):
            if face_sub in self._faces:
                self._faces.remove(face_sub)
                return True
            return False

        def _after_pick_change(self):
            """Sync + status after the selection changed; focus the
            Thickness field when the panel becomes valid (P1 QA SF-4),
            so typing goes straight there — no extra click on the
            field, and the counted flow is honestly 4 actions
            (open, click, type, OK)."""
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()
            if self._is_valid():
                try:
                    self.thickness_spin.setFocus()
                except Exception:
                    pass

        def _on_canvas_pick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            base = self._base()
            if base is None:
                self.status_label.setText(
                    "No solid to shell yet — extrude a solid first; "
                    "there are no faces to remove.")
                return
            if target.isDerivedFrom("Sketcher::SketchObject"):
                self.status_label.setText(
                    "Pick a face of the solid — not a sketch.")
                return
            base_name = getattr(base, "Name", None)
            feat_name = getattr(self.feature, "Name", None)
            target_name = getattr(target, "Name", None)
            changed = False
            if target_name == base_name:
                # Direct pick on the base solid: the sub names the
                # base face itself.
                if sub.startswith("Face"):
                    changed = self._add_face(sub)
                elif sub.startswith("Edge"):
                    self.status_label.setText(
                        "Pick a face of the solid — a shell removes "
                        "whole faces, not edges.")
                    return
                elif sub == "":
                    self.status_label.setText(
                        "Click a face of the solid — not the whole "
                        "solid.")
                    return
                else:
                    self.status_label.setText(
                        "Pick a face of the solid.")
                    return
            elif target_name == feat_name:
                # Tip pick: the Shell is valid, so its own shelled
                # solid covers the pick point (P6b bug 10) — map the
                # picked face back to the base geometrically.
                try:
                    shape = self.feature.Shape
                except Exception:
                    shape = None
                if shape is None or shape.isNull():
                    return
                if sub.startswith("Face"):
                    try:
                        picked = shape.getElement(sub)
                    except Exception:
                        picked = None
                    name = shell_face_to_base(
                        picked, self._base_shape())
                    if name:
                        changed = self._add_face(name)
                    else:
                        self.status_label.setText(
                            "That face is part of the shell itself "
                            "— pick a face of the original solid.")
                        return
                else:
                    return
            elif (target.isDerivedFrom("Part::Feature")
                    and self.body.hasObject(target)):
                self.status_label.setText(
                    "Pick a face of the current solid — not an "
                    "earlier feature.")
                return
            else:
                self.status_label.setText(
                    "Pick a face of the solid.")
                return
            if not changed:
                return
            self._after_pick_change()

        def _on_canvas_unpick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            base = self._base()
            if base is None:
                return
            if target.isDerivedFrom("Sketcher::SketchObject"):
                return
            base_name = getattr(base, "Name", None)
            feat_name = getattr(self.feature, "Name", None)
            target_name = getattr(target, "Name", None)
            changed = False
            if target_name == base_name:
                if sub.startswith("Face"):
                    changed = self._remove_face(sub)
                else:
                    return
            elif target_name == feat_name:
                try:
                    shape = self.feature.Shape
                except Exception:
                    shape = None
                if shape is None or shape.isNull():
                    return
                if sub.startswith("Face"):
                    try:
                        picked = shape.getElement(sub)
                    except Exception:
                        picked = None
                    name = shell_face_to_base(
                        picked, self._base_shape())
                    if name:
                        changed = self._remove_face(name)
                    else:
                        return
                else:
                    return
            else:
                return
            if not changed:
                return
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _resolved_operation(self):
            """("Shell", False) — a Shell hollows the solid; it is
            not a Cut, so the preview is the solid colour, not red."""
            return ("Shell", False)

        def _removed_volume(self):
            """Cavity volume (base - shelled) in mm^3 for the current
            params, or None when there is no base, no selection, or
            the shell does not build (see shell_removed_volume —
            the build test is geometric, not validity: a too-large
            thickness leaves the feature Valid with the base solid
            still attached)."""
            base = self._base()
            if base is None:
                return None
            if not self._faces:
                return None
            return shell_removed_volume(
                self.body, base, list(self._faces),
                self.thickness_spin.value(), feature=self.feature)

        def _sync_feature(self):
            """Make the feature object match the panel's input.

            Always a Thickness — the panel's params ARE the
            Thickness's params, so there is no feature replacement
            here.  With no faces yet there is nothing to compute:
            clear the Base and return WITHOUT recomputing, so a
            Thickness with no Base does not log a spurious error
            (and its base shape is never shown as a preview).
            """
            if not self._faces:
                self._clear_apply_error()
                try:
                    self.feature.Base = None
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not clear the shell base: %s" % exc)
                    return
                # Setting Base=None also clears BaseFeature (stock:
                # it is derived from the Base link — probe
                # p10a_probe, Dec 6), and re-setting Base later
                # does NOT restore it.  Restore it from the cached
                # base now, or the panel loses its solid and a later
                # re-pick can never re-set Base (the Clear-then-
                # re-pick brick).
                if self._base_obj is not None:
                    try:
                        self.feature.BaseFeature = self._base_obj
                    except Exception as exc:  # noqa: BLE001 - loud (F4)
                        self._report_apply_error(
                            "Could not restore the shell base link: "
                            "%s" % exc)
                        return
                self._apply_preview_color()
                return
            self._clear_apply_error()
            self._apply_params()
            self._apply_preview_color()
            if self.recompute_check.isChecked():
                try:
                    self.doc.recompute()
                except Exception:
                    pass

        def _apply_params(self):
            if self.feature is None:
                return
            base = self._base()
            if base is not None:
                try:
                    self.feature.Base = (base, list(self._faces))
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not set the shell base (%d faces): %s"
                        % (len(self._faces), exc))
                    return
            try:
                self.feature.Value = float(
                    self.thickness_spin.value())
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the shell thickness (%.3f mm): %s"
                    % (self.thickness_spin.value(), exc))

        def _is_valid(self):
            if self._base() is None:
                return False
            if not self._faces:
                return False
            if self.thickness_spin.value() <= 0.0:
                return False
            # The headline check: the shell must build with this
            # thickness.  Read the GEOMETRIC result, never the
            # feature's validity alone — a too-large thickness
            # leaves the feature Valid with the BASE solid still
            # attached (probes p10a_probe / p10a_probe4: t=6 on the
            # block stays valid, State Up-to-date, vol 1000), so a
            # validity read would let OK commit a shell that did
            # not build.  Gated on live preview: with recompute off
            # the geometry is stale, so OK stays usable and
            # accept() recomputes and refuses (the P2 precedent) —
            # never a silent failure either way.
            if self.recompute_check.isChecked():
                try:
                    if self._removed_volume() is None:
                        return False
                except Exception:
                    return False
            return True

        def _refresh_status(self):
            # Piece 9: no profile sketch here (faces only), so
            # the broken-profile early return is a no-op — kept for
            # the shared shape (a future profiled panel inherits it).
            if self._refresh_status_broken():
                return
            # F4 (D6): a commit-path write failed loudly — the status
            # shows the failure instead of the stale normal status.
            if self._refresh_status_apply_error():
                return
            self.operation_label.setText(
                "Operation: Shell (removes the selected faces; the "
                "rest becomes a wall)")
            self.selection_label.setText(self._selection_text())
            base = self._base()
            thickness = self.thickness_spin.value()
            if base is None:
                msgs = ["No solid to shell yet — extrude a solid "
                        "first; there are no faces to remove."]
            elif not self._faces:
                msgs = ["Pick a face in the canvas — the dialog "
                        "waits here until you do."]
            elif thickness <= 0.0:
                msgs = ["Thickness must be more than 0 mm — the "
                        "shell cannot be built with thickness 0."]
            elif not self.recompute_check.isChecked():
                msgs = ["Live preview is off — the thickness is not "
                        "checked until OK; the preview shows the "
                        "last recompute."]
            else:
                removed = self._removed_volume()
                if removed is None:
                    msgs = ["Thickness %.1f mm is too large for the "
                            "solid — the shell cannot be built. Try "
                            "a smaller thickness."
                            % thickness]
                else:
                    msgs = ["Shell · Thickness %.3g mm · %s — "
                            "removes %.1f mm³ — adjust the thickness, "
                            "the preview updates as you type."
                            % (thickness,
                               self._selection_text()[len("Faces: "):],
                               removed)]
            self.status_label.setText(" ".join(msgs))
            vol = pad_volume(self.feature) if self.feature is not None else None
            if base is None:
                self.volume_label.setText(
                    "Volume: — (no solid to shell yet)")
            elif not self._faces:
                self.volume_label.setText("Volume: —")
            elif not self.recompute_check.isChecked():
                if vol is not None:
                    self.volume_label.setText(
                        "Volume: %.1f mm³ (stale — live preview off)"
                        % vol)
                else:
                    self.volume_label.setText(
                        "Volume: — (live preview off)")
            else:
                removed = self._removed_volume()
                if removed is None:
                    self.volume_label.setText(
                        "Volume: — (shell cannot be built with these "
                        "settings)")
                elif vol is not None:
                    self.volume_label.setText("Volume: %.1f mm³" % vol)
                else:
                    self.volume_label.setText(
                        "Volume: — (shell cannot be built with these "
                        "settings)")
            self._update_profile_button()
            self._update_ok_button()

        def accept(self):
            """OK, with the refusal reason said inline.

            The base accept() recomputes and refuses when the
            feature is invalid (the recompute-off backstop — with
            live preview off, validity is stale, so OK stays
            usable and accept() is what catches a bad thickness).  But a
            too-large Thickness stays VALID (probes p10a_probe /
            p10a_probe4), so the base backstop cannot catch it —
            the check here runs FIRST, geometrically: sync +
            recompute, then refuse with the reason inline when the
            shell did not build.  Without it, OK with live preview
            off would silently commit a shell that kept the base
            solid.
            """
            if self._faces and self.thickness_spin.value() > 0.0:
                try:
                    self._sync_feature()
                except Exception:
                    pass
                try:
                    self.doc.recompute()
                except Exception:
                    pass
                try:
                    builds = self._removed_volume() is not None
                except Exception:
                    builds = True
                if not builds:
                    try:
                        self.status_label.setText(
                            "Thickness %.1f mm is too large for the "
                            "solid — the shell cannot be built. Try "
                            "a smaller thickness."
                            % self.thickness_spin.value())
                    except Exception:
                        pass
                    return False
            ret = super().accept()
            if ret:
                return ret
            if not self._faces:
                return ret
            if self.thickness_spin.value() <= 0.0:
                return ret
            try:
                if self._removed_volume() is None:
                    self.status_label.setText(
                        "Thickness %.1f mm is too large for the "
                        "solid — the shell cannot be built. Try a "
                        "smaller thickness."
                        % self.thickness_spin.value())
            except Exception:
                pass
            return ret

        def _snapshot_params(self):
            return {
                "thickness": self.thickness_spin.value(),
                "faces": list(self._faces),
            }

        def _restore_params(self, params):
            try:
                self.thickness_spin.setValue(
                    float(params.get("thickness", 1.0)))
            except Exception:
                pass
            try:
                self._faces = list(params.get("faces") or [])
            except Exception:
                self._faces = []

        def _focus_param_field(self):
            try:
                self.thickness_spin.setFocus()
            except Exception:
                pass


    class ModernShellCommand:
        """Guided Shell — Modern-style shell driving PartDesign::Thickness."""

        def GetResources(self):
            return {
                "MenuText": "Modern Shell…",
                "Pixmap": "PartDesign_Thickness",
                "ToolTip": "Guided shell: pick faces in the canvas "
                           "to remove — the rest of the solid becomes "
                           "a wall of the given thickness — with the "
                           "thickness live. Drives "
                           "PartDesign::Thickness.",
            }

        def Activated(self):
            global _active_panel
            if not _open_guided_panel("Modern_Shell"):
                return
            doc = ensure_document()
            body = ensure_body(doc)
            # The panel opens EMPTY (recording C-3): no faces — they
            # are picked in-canvas inside the panel. The Thickness
            # is uncomputed until a face is picked; recomputing now
            # would only show the base shape.
            doc.openTransaction("Modern Shell")
            try:
                th = doc.addObject("PartDesign::Thickness", "Thickness")
                body.addObject(th)
                th.Value = 1.0
                # v1 shells inward only (the Modern behaviour):
                # Mode 'Skin', Join 'Arc', Reversed True are the
                # stock defaults (probe p10a_probe4) and are pinned
                # here so the panel never depends on a default —
                # Reversed=False flips to a different 23-face
                # geometry (probe p10a_probe3). Inside/outside is a
                # recorded follow-up, not built here.
                th.Mode = "Skin"
                th.Join = "Arc"
                th.Reversed = True
                # No Base yet, no recompute: the Thickness has no
                # faces to remove until the user picks them.
            except Exception as exc:  # noqa: BLE001 - abort, report
                doc.abortTransaction()
                App.Console.PrintError(
                    "Modern_Shell: could not create the Thickness (%s)\n"
                    % exc)
                raise
            panel = GuidedShellPanel(doc, body, th)
            _active_panel = panel
            Gui.Control.showDialog(panel)
            # The task view builds the OK/Cancel buttons after
            # showDialog returns; grey OK once they exist.
            try:
                QtCore.QTimer.singleShot(0, panel._update_ok_button)
            except Exception:
                pass

        def IsActive(self):
            return True

    class GuidedPatternPanel(GuidedPanelBase):
        """Python TaskDialog driving PartDesign::LinearPattern /
        PartDesign::PolarPattern (Piece 10b).

        The second of the Piece 10 second wave (Shell / Pattern /
        Mirror / Loft / Sweep, one per piece, same shell). ONE panel
        with a mode switch (Rectangular / Circular) driving the two
        stock features through their public properties.

        Behaviour:

        * The dialog opens EMPTY: Feature "Select", Direction
          "Select", OK GREYED until the input is valid. It never
          errors on incomplete input — it waits (recording §4 C-5).
          The feature to pattern and the direction/axis are picked
          INSIDE the panel, in the canvas (recording C-3/C-1: NO
          default direction/axis — the row sits on "Select" until
          picked). The Feature row is armed at open, so the first
          canvas click picks the feature; a successful feature pick
          auto-arms the Direction row.
        * Feature pick: a canvas face/edge click on the solid picks
          the Body feature that owns that solid (normally the Tip);
          a tree click on any Body PartDesign feature picks that
          feature (mid-chain patterning works in stock — probe4:
          patterning the Pocket under a valid Chamfer builds,
          935 mm^3). A sketch pick is refused inline.
        * Direction pick (rectangular) / axis pick (circular): a
          straight model edge or a model face in the canvas (a face
          gives its normal — LinearPattern only; a face is NOT a
          valid PolarPattern axis, probe5, so circular mode refuses
          it inline), an origin axis line, or a standard axis from
          the list (the original feature's sketch H/V axes — plus
          its normal axis in circular mode — and the Body X/Y/Z
          axes; sketch axes are not clickable in the canvas, the
          P2 axis-combo pattern). A curved edge is refused inline.
        * Count + spacing params with live preview from the first
          keystroke; the Occurrences field takes focus when the
          selection becomes valid (P1 QA SF-4). Mode switch
          Rectangular <-> Circular replaces the feature object
          (LinearPattern <-> PolarPattern, the Pad<->Pocket flip
          pattern); the count carries over, the size resets to the
          new mode's default, a face direction is dropped on the
          way to circular (it cannot be an axis).
        * THE headline check is GEOMETRIC, not validity: a pattern
          whose copies all miss the solid (or coincide with the
          original) leaves the volume exactly at the base volume
          while the feature stays valid (probes p10b_probe2/7: no
          Direction / no Originals / Occurrences 0 are all valid
          with the base shape), so the panel reads the volume
          delta (``pattern_delta_volume``) and greys OK with the
          reason inline ("the copies add nothing"). Count < 2 and
          a zero/negative size are refused the same way (stock
          treats Occurrences 1 as a valid no-op and Length/Offset
          0 as Invalid — the panel says so before OK). With live
          preview off the check is stale, so OK stays usable and
          ``accept()`` recomputes and refuses with the reason
          inline (the P2 precedent) — never a silent failure
          either way.
        * Tip handling (probes p10b_probe5/6/7): ``body.addObject``
          does NOT advance the Tip for a Transformed feature
          (unlike DressUp), so the panel keeps the Tip on the base
          solid while open — canvas picks land on the base solid
          directly, no Tip-pick map-back is needed, and the
          pattern shows as the translucent preview — and sets
          ``body.Tip = pattern`` in ``accept()`` before the base
          commit (safe: BaseFeature stays the original across
          recomputes; Cancel aborts the transaction, which
          restores the Tip).
        * No profile section, no region list, no gap section: a
          Pattern picks a feature and a direction, not a sketch.
          The panel never leaves for sketch edit (the Piece 5
          snapshot carries mode + original + direction + params
          anyway, and the kind-map entry "pattern" exists).
        * A second direction (``Direction2``) is NOT offered in
          v1: single-direction only (recorded follow-up).
        * Timeline Edit falls back to the stock panel (no
          ``_GUIDED_EDIT_KIND`` entry — the P10a Shell precedent).
        """

        def __init__(self, doc, body, feature):
            super().__init__(doc, body, feature)
            self._command_name = "Modern Pattern"
            self._panel_kind = "pattern"
            self._feature_kind = feature.TypeId
            # Shared-base profile state (no sketch is ever picked,
            # but the base helpers read these — keep them None/[]).
            self.sketch = None
            self._subs = []
            self._edit_sketch = None  # no sketch edit from this panel
            # The feature to pattern (a Body PartDesign feature) and
            # the direction/axis ref (object, subname-string).
            self._original = None
            self._direction = None
            # Burst guard for the direction row (see _on_canvas_pick):
            # (target Name, subname, monotonic time) of the feature
            # pick that auto-armed the row, or None.
            self._suppress_direction_pick = None
            # Rectangular (LinearPattern) or Circular (PolarPattern).
            self._mode = ("circ" if feature.TypeId
                          == "PartDesign::PolarPattern" else "rect")
            # Size mode: "Spacing" or "Extent" (both stock modes).
            if self._mode == "circ":
                self._size_mode = "Extent"
            else:
                self._size_mode = "Spacing"
            # The base solid, cached at open: the Body Tip before
            # this pattern (the pattern's BaseFeature once it
            # computes — ``body.addObject`` leaves BaseFeature None
            # for a Transformed feature, probe5, so the Tip at open
            # is the source of truth, not the feature property).
            try:
                tip = body.Tip
            except Exception:
                tip = None
            if tip is not None and tip is not feature:
                self._base_obj = tip
            else:
                try:
                    self._base_obj = feature.BaseFeature
                except Exception:
                    self._base_obj = None
            # Sketches hidden while picking (see
            # _apply_pick_visibility): a sketch region would win the
            # pick over a solid face at the same screen point
            # (measured Dec 5, P6b). Sketch axes come from the list,
            # not the canvas, so hiding costs nothing here.
            self._hidden_sketches_for_pick = []
            # Pick rows (architect SF-3): both rows pick ON the
            # solid, so the solid stays VISIBLE for both.
            self._register_pick_row("feature", hide_solid=False)
            self._register_pick_row("direction", hide_solid=False)
            self._build_form()
            self._set_pick_row("feature")
            self._update_ok_button()
            self._refresh_status()
            try:
                self.feature.ViewObject.showPreview(True)
            except Exception:
                pass
            self._apply_pick_visibility()
            # Visibility re-assert timer (see
            # _reassert_base_visible): the timeline strip's 500 ms
            # poll rolls the Tip forward to this panel's fresh
            # pattern and hides the base shortly after open (and
            # again after every mode switch, which creates a new
            # feature); the picks are made on the base, so re-assert
            # it until teardown.
            try:
                self._vis_timer = QtCore.QTimer()
                self._vis_timer.timeout.connect(
                    self._reassert_base_visible)
                self._vis_timer.start(700)
            except Exception:
                self._vis_timer = None

        # -- base solid -------------------------------------------------
        def _base(self):
            """The feature whose solid the pattern transforms (the
            Body Tip before this pattern), cached at open (see
            __init__): the pattern's own BaseFeature is None until
            its first recompute, so the live property cannot be
            the source of truth."""
            if self._base_obj is not None:
                return self._base_obj
            try:
                return self.feature.BaseFeature
            except Exception:
                return None

        def _base_shape(self):
            base = self._base()
            if base is None:
                return None
            try:
                shape = base.Shape
            except Exception:
                return None
            if shape is None or shape.isNull():
                return None
            return shape

        def _base_volume(self):
            shape = self._base_shape()
            if shape is None:
                return None
            try:
                return float(shape.Volume)
            except Exception:
                return None

        # -- pick visibility (sketches hidden, solid shown) ------------
        def _apply_pick_visibility(self):
            """Base solid policy, plus sketch hiding for both rows.

            Both pick rows pick ON the solid (a feature face/edge,
            a direction edge/face), so the body's sketches are
            hidden while either row is current — a sketch region
            would win the pick over a solid face at the same screen
            point (measured Dec 5, P6b). Sketch axes are picked
            from the list, not the canvas, so hiding costs nothing.
            """
            super()._apply_pick_visibility()
            self._hide_body_sketches_for_pick()

        def _hide_body_sketches_for_pick(self):
            for sk in find_sketches(self.doc, self.body):
                try:
                    vobj = sk.ViewObject
                    if vobj is None:
                        continue
                    if any(o is sk for o, _w in
                           self._hidden_sketches_for_pick):
                        continue
                    if vobj.Visibility:
                        self._hidden_sketches_for_pick.append(
                            (sk, True))
                        vobj.Visibility = False
                except Exception:
                    pass

        def _restore_hidden_sketches_for_pick(self):
            for obj, was_visible in self._hidden_sketches_for_pick:
                try:
                    if obj.ViewObject is not None:
                        obj.ViewObject.Visibility = bool(was_visible)
                except Exception:
                    pass
            self._hidden_sketches_for_pick = []

        def _show_solid_for_pick(self):
            """Force the BASE solid visible for a show-row.

            The base implementation reads
            ``feature.BaseFeature`` — None for a pattern until its
            first recompute (probe5), so it is a no-op for this
            panel at open, exactly when the feature pick needs the
            solid. The panel's base is the Body Tip cached at open
            (``self._base()``); show that instead, recording the
            pre-panel state for teardown as the base does. The
            timeline strip's 500 ms poll rolls the Tip forward to
            this panel's fresh pattern and hides every non-Tip
            solid, so visibility is also re-asserted by the
            _vis_timer until teardown.
            """
            if self._pick_rows.get(self._current_pick_row, False):
                return
            try:
                base = self._base()
            except Exception:
                base = None
            if base is None:
                return
            try:
                vobj = base.ViewObject
                if vobj is None:
                    return
                if not any(o is base for o, _w in self._shown_for_pick):
                    self._shown_for_pick.append(
                        (base, bool(vobj.Visibility)))
                    vobj.Visibility = True
                    # P2 dbg5 dance: the set sticks synchronously
                    # but the next Gui.updateGui() flips it back
                    # once (the body view provider enforces "only
                    # the Tip is visible"); flush, then re-assert.
                    try:
                        Gui.updateGui()
                    except Exception:
                        pass
                vobj.Visibility = True
            except Exception:
                pass

        def _stop_vis_timer(self):
            try:
                if getattr(self, "_vis_timer", None) is not None:
                    self._vis_timer.stop()
            except Exception:
                pass

        def _reassert_base_visible(self):
            """Re-assert the base solid's visibility once per tick.

            The timeline strip polls every 500 ms; its
            poll_correct sees this panel's fresh pattern as a new
            post-Tip solid, rolls the Tip forward to it, and
            _apply_tip_visibility then hides every non-Tip solid
            — including the base the picks are made on. The same
            hide fires again after a mode switch (new feature) and
            after any scalar param change. The poll re-seeds after
            each correction, so in steady state this is a no-op
            set; while the panel is open it keeps the pick surface
            visible. Stops itself when the panel closes or is no
            longer the active panel.
            """
            if getattr(self, "_closed", True):
                self._stop_vis_timer()
                return
            try:
                if (_active_panel is not None
                        and _active_panel is not self):
                    self._stop_vis_timer()
                    return
            except Exception:
                pass
            if self._pick_rows.get(self._current_pick_row, False):
                return  # a hide-row is current; never force shown
            try:
                base = self._base()
                if base is None:
                    return
                vobj = base.ViewObject
                if vobj is not None and not vobj.Visibility:
                    vobj.Visibility = True
            except Exception:
                pass

        def _teardown(self, restore_hidden=True):
            # Stop the visibility re-assert timer first: no more
            # forced visibility once the panel is gone.
            self._stop_vis_timer()
            # Never leave the body's sketches hidden after the
            # panel closes (both pick rows hide them while picking).
            self._restore_hidden_sketches_for_pick()
            super()._teardown(restore_hidden=restore_hidden)

        # -- form -------------------------------------------------------
        def _build_form(self):
            form = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(form)

            title = QtWidgets.QLabel("<b>Modern Pattern</b>")
            layout.addWidget(title)

            # Target Body (architect SF-5): the panel shows which Body
            # it targeted — and offers the picker below (Piece 8)
            # when several Bodies exist and none is active.
            self.body_label = QtWidgets.QLabel(
                "Body: %s" % self.body.Label)
            layout.addWidget(self.body_label)
            # Piece 8: the Body picker row (shown only when the
            # target is ambiguous — several Bodies, none active).
            layout.addWidget(self._create_body_picker_section())

            self.status_label = QtWidgets.QLabel()
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # Feature row — Modern: "Feature Select" until picked.
            # A canvas face/edge click picks the feature owning
            # that solid; a tree click picks any Body feature.
            layout.addWidget(QtWidgets.QLabel("Feature to pattern:"))
            pick_row = QtWidgets.QHBoxLayout()
            self.feature_btn = QtWidgets.QPushButton("Select")
            # The shared base calls this widget profile_btn (see
            # _update_profile_button, overridden below) — keep the
            # alias so no base helper ever sees a missing attribute.
            self.profile_btn = self.feature_btn
            self.feature_btn.setToolTip(
                "Click a face in the canvas — the feature that owns "
                "that solid is patterned — or click a feature in the "
                "tree to pattern an earlier feature.")
            self.feature_btn.clicked.connect(self._on_feature_button)
            pick_row.addWidget(self.feature_btn, 1)
            self.feature_clear_btn = QtWidgets.QPushButton("Clear")
            self.feature_clear_btn.setToolTip(
                "Clear the feature selection.")
            self.feature_clear_btn.clicked.connect(
                self._on_clear_feature)
            pick_row.addWidget(self.feature_clear_btn)
            layout.addLayout(pick_row)
            # The shared snapshot code reads operation_combo, and
            # the shared profile helpers read clear_btn — keep the
            # aliases so no base helper ever sees a missing attribute.
            self.clear_btn = self.feature_clear_btn

            # Direction / axis row — "Select" until picked (no
            # default direction, recording C-1).
            self.direction_label_widget = QtWidgets.QLabel(
                "Direction:" if self._mode == "rect" else "Axis:")
            layout.addWidget(self.direction_label_widget)
            dir_row = QtWidgets.QHBoxLayout()
            self.direction_btn = QtWidgets.QPushButton("Select")
            self.direction_btn.setToolTip(
                "Click a straight edge or a face in the canvas — a "
                "face gives its normal (rectangular only) — or pick "
                "a standard axis from the list below.")
            self.direction_btn.clicked.connect(
                self._on_direction_button)
            dir_row.addWidget(self.direction_btn, 1)
            self.direction_clear_btn = QtWidgets.QPushButton("Clear")
            self.direction_clear_btn.setToolTip(
                "Clear the direction selection.")
            self.direction_clear_btn.clicked.connect(
                self._on_clear_direction)
            dir_row.addWidget(self.direction_clear_btn)
            layout.addLayout(dir_row)

            # Standard direction / axis list (P2 axis-combo pattern):
            # sketch axes are not clickable in the canvas.
            std_row = QtWidgets.QHBoxLayout()
            std_row.addWidget(QtWidgets.QLabel("Standard axis:"))
            self.direction_combo = QtWidgets.QComboBox()
            self.direction_combo.setToolTip(
                "The original feature's sketch axes and the Body "
                "X/Y/Z axes — these cannot be clicked in the canvas, "
                "so pick them here.")
            self.direction_combo.currentIndexChanged.connect(
                self._on_direction_combo)
            std_row.addWidget(self.direction_combo, 1)
            layout.addLayout(std_row)

            # Selection readout — what is picked.
            self.selection_label = QtWidgets.QLabel()
            self.selection_label.setWordWrap(True)
            layout.addWidget(self.selection_label)

            # Mode row — one panel, two stock features.
            mode_row = QtWidgets.QHBoxLayout()
            mode_row.addWidget(QtWidgets.QLabel("Mode:"))
            self.mode_combo = QtWidgets.QComboBox()
            self.mode_combo.addItems(["Rectangular", "Circular"])
            self.mode_combo.setCurrentIndex(
                1 if self._mode == "circ" else 0)
            self.mode_combo.setToolTip(
                "Rectangular drives PartDesign::LinearPattern, "
                "Circular drives PartDesign::PolarPattern. Switching "
                "replaces the feature; the count carries over.")
            self.mode_combo.currentIndexChanged.connect(
                self._on_mode_changed)
            mode_row.addWidget(self.mode_combo, 1)
            layout.addLayout(mode_row)

            # Operation row — a Pattern is always a pattern; the
            # combo exists (disabled, single entry) so the shared
            # snapshot code, which reads operation_combo, keeps
            # working.
            op_row = QtWidgets.QHBoxLayout()
            op_row.addWidget(QtWidgets.QLabel("Operation:"))
            self.operation_combo = QtWidgets.QComboBox()
            self.operation_combo.addItems(["Pattern"])
            self.operation_combo.setEnabled(False)
            op_row.addWidget(self.operation_combo, 1)
            layout.addLayout(op_row)
            self.operation_label = QtWidgets.QLabel()
            self.operation_label.setWordWrap(True)
            layout.addWidget(self.operation_label)

            # Parameters — Occurrences 3 pre-filled; size pre-filled
            # from the feature's stock default for the current mode.
            layout.addWidget(QtWidgets.QLabel("Pattern:"))
            grid = QtWidgets.QGridLayout()

            grid.addWidget(QtWidgets.QLabel("Type:"), 0, 0)
            self.type_combo = QtWidgets.QComboBox()
            self.type_combo.addItems(["Spacing", "Extent"])
            self.type_combo.setCurrentIndex(
                0 if self._size_mode == "Spacing" else 1)
            self.type_combo.currentIndexChanged.connect(
                self._on_size_mode_changed)
            grid.addWidget(self.type_combo, 0, 1)

            self.size_label = QtWidgets.QLabel("Spacing:")
            grid.addWidget(self.size_label, 1, 0)
            self.size_spin = QtWidgets.QDoubleSpinBox()
            self.size_spin.setRange(0.0, 100000.0)
            self.size_spin.setDecimals(3)
            self.size_spin.valueChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.size_spin, 1, 1)

            grid.addWidget(QtWidgets.QLabel("Occurrences:"), 2, 0)
            self.occurrences_spin = QtWidgets.QSpinBox()
            self.occurrences_spin.setRange(0, 100)
            self.occurrences_spin.setValue(3)
            self.occurrences_spin.valueChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.occurrences_spin, 2, 1)

            layout.addLayout(grid)

            self.reversed_check = QtWidgets.QCheckBox("Reversed")
            self.reversed_check.setToolTip(
                "Flip the pattern to the other side of the "
                "direction / axis.")
            self.reversed_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.reversed_check)

            self.recompute_check = QtWidgets.QCheckBox(
                "Recompute on change (live preview)")
            self.recompute_check.setChecked(True)
            self.recompute_check.setToolTip(
                "When off, parameter edits do nothing visible until "
                "OK — the stock panel goes dead the same way (S13).")
            self.recompute_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.recompute_check)

            self.volume_label = QtWidgets.QLabel()
            layout.addWidget(self.volume_label)

            layout.addStretch(1)

            self.form = form
            self._plane_entries = []  # (label, (obj, subname))
            self._direction_entries = []  # (label, axis_ref)
            self._update_size_row()
            self._refresh_direction_combo()

        # -- selection text / buttons -----------------------------------
        def _selection_text(self):
            parts = []
            if self._original is not None:
                try:
                    parts.append("Feature: %s"
                                 % self._original.Label)
                except Exception:
                    parts.append("Feature: ?")
            else:
                parts.append("Feature: —")
            if self._direction is not None:
                parts.append("%s: %s"
                             % ("Axis" if self._mode == "circ"
                                else "Direction",
                                self._direction_label(
                                    self._direction)))
            else:
                parts.append("%s: —"
                             % ("Axis" if self._mode == "circ"
                                else "Direction"))
            return " · ".join(parts)

        def _update_profile_button(self):
            """The feature button follows the selection (the shared
            base's version is profile/sketch shaped, so this panel
            overrides it — no region list or gap section exists
            here, and the shared refresh helpers guard on the
            missing widgets)."""
            if self._original is None:
                self.feature_btn.setText("Select")
            else:
                try:
                    self.feature_btn.setText(self._original.Label)
                except Exception:
                    self.feature_btn.setText("1 selected")
            self.feature_clear_btn.setEnabled(
                self._original is not None)

        def _same_obj(self, a, b):
            """True when ``a`` and ``b`` are the same document
            object. FreeCAD returns a fresh Python wrapper per
            fetch, so ``is`` / ``==`` on the wrappers is False for
            the same object (P8) — compare by Name."""
            if a is None or b is None:
                return False
            try:
                return a.Name == b.Name
            except Exception:
                return False

        def _update_direction_button(self):
            if self._direction is None:
                self.direction_btn.setText("Select")
            else:
                self.direction_btn.setText(
                    self._direction_label(self._direction))
            self.direction_clear_btn.setEnabled(
                self._direction is not None)
            # Keep the list in step with a canvas pick: a standard
            # axis shows its entry, a canvas edge/face resets to
            # the placeholder (the P2 axis-combo pattern).
            try:
                idx = 0
                for i, (_label, ref) in enumerate(
                        self._direction_entries):
                    if (ref is not None and self._direction is not None
                            and self._same_obj(ref[0],
                                               self._direction[0])
                            and ref[1] == self._direction[1]):
                        idx = i
                        break
                self._applying = True
                try:
                    self.direction_combo.setCurrentIndex(idx)
                finally:
                    self._applying = False
            except Exception:
                pass

        def _sync_region_selection(self):
            """Mirror the panel's feature selection into the 3D view,
            so the patterned feature highlights exactly like a
            canvas click (and Clear clears the highlight). The
            observer echo is suppressed with ``_applying`` — the
            pick handlers return early on it. (The base version
            mirrors a sketch profile; this panel has none, so it is
            overridden.)"""
            if Gui is None:
                return
            self._applying = True
            try:
                try:
                    Gui.Selection.clearSelection()
                except Exception:
                    pass
                if self._original is not None:
                    try:
                        Gui.Selection.addSelection(self._original)
                    except Exception:
                        pass
            finally:
                self._applying = False

        # -- original feature's sketch (standard-axis candidates) -------
        def _original_sketch(self):
            """The profile sketch of the original feature, if it has
            one (Pad / Pocket / Revolution / Hole) — its H/V axes
            (and normal axis, circular mode) are standard-direction
            candidates. Dress-ups have none."""
            if self._original is None:
                return None
            try:
                sketch, _subs, _binder = _profile_link_parts(
                    self._original)
            except Exception:
                return None
            return sketch

        # -- direction refs ----------------------------------------------
        def _direction_label(self, ref):
            """Display label for a direction/axis ref."""
            if ref is None:
                return "Select"
            try:
                obj, sub = ref
            except Exception:
                return "?"
            if sub == "N_Axis":
                return "Sketch normal axis"
            try:
                return axis_label(ref, self.doc, self.body,
                                  self._original_sketch())
            except Exception:
                pass
            try:
                return "%s of %s" % (sub or "axis", obj.Label)
            except Exception:
                return "?"

        def _direction_ref_ok(self, ref):
            """True when ``ref`` (object, subname-string) is a usable
            direction (rectangular) or axis (circular).

            A face is valid ONLY in rectangular mode (a face is not
            a valid PolarPattern axis — probe5 goes Invalid).
            Sketch H/V/N axes and origin lines are valid in both
            modes; a model/sketch edge must be straight
            (``resolve_axis`` — an arc or curve edge has no single
            direction).
            """
            if ref is None:
                return False
            try:
                obj, sub = ref
            except Exception:
                return False
            if obj is None or not isinstance(sub, str):
                return False
            try:
                if obj.isDerivedFrom("App::Line"):
                    return True
                if obj.isDerivedFrom("Sketcher::SketchObject"):
                    if sub in ("H_Axis", "V_Axis", "N_Axis"):
                        return True
                    if sub.startswith("Edge"):
                        return resolve_axis(ref) is not None
                    return False
                if sub.startswith("Edge"):
                    return resolve_axis(ref) is not None
                if sub.startswith("Face"):
                    if self._mode == "circ":
                        return False
                    try:
                        return obj.getSubObject(sub) is not None
                    except Exception:
                        return False
            except Exception:
                return False
            return False

        def _refresh_direction_combo(self):
            """Rebuild the standard-direction list (the original's
            sketch axes appear once a feature is picked; the normal
            axis only in circular mode)."""
            self._applying = True
            try:
                sketch = self._original_sketch()
                entries = [("Standard axis…", None)]
                # F5: the direction list stays exactly as it was —
                # other sketches' axes are a Revolve-axis listing,
                # not a pattern-direction one.
                entries += axis_candidates(self.doc, self.body, sketch,
                                           include_others=False)
                if self._mode == "circ" and sketch is not None:
                    entries.append(("Sketch normal axis",
                                    (sketch, "N_Axis")))
                self._direction_entries = entries
                self.direction_combo.clear()
                for label, _ref in entries:
                    self.direction_combo.addItem(label)
                self._update_direction_button()
            finally:
                self._applying = False

        def _on_direction_combo(self, index):
            if self._applying:
                return
            if index <= 0 or index >= len(self._direction_entries):
                # Placeholder: arm canvas picking.
                self._on_direction_button()
                return
            self._direction = self._direction_entries[index][1]
            self._set_pick_row("direction")
            self._sync_feature()
            self._update_direction_button()
            self._update_ok_button()
            self._refresh_status()
            self._focus_count_if_valid()

        # -- pick-row buttons --------------------------------------------
        def _on_feature_button(self):
            self._set_pick_row("feature")
            self.status_label.setText(
                "Click a face in the canvas — the feature that owns "
                "that solid is patterned — or click a feature in the "
                "tree to pattern an earlier feature.")

        def _on_direction_button(self):
            self._set_pick_row("direction")
            self.status_label.setText(
                "Click a straight edge or a face in the canvas for "
                "the %s — a face gives its normal%s — or pick a "
                "standard axis from the list below."
                % ("axis" if self._mode == "circ" else "direction",
                   " (rectangular only)" if self._mode == "rect"
                   else "; a face cannot be an axis"))

        def _on_clear_feature(self):
            if self._original is None:
                return
            self._original = None
            self._refresh_direction_combo()
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _on_clear_direction(self):
            if self._direction is None:
                return
            self._direction = None
            self._sync_feature()
            self._update_direction_button()
            self._update_ok_button()
            self._refresh_status()

        def _clear_input_for_body_change(self):
            """Piece 8: the picked feature and direction belonged to
            the old Body's solid — drop them with the profile (the
            feature re-syncs empty in _retarget_body)."""
            super()._clear_input_for_body_change()
            self._original = None
            self._direction = None
            try:
                self._refresh_direction_combo()
            except Exception:
                pass
            try:
                self._update_ok_button()
            except Exception:
                pass

        # -- feature replacement (mode switch) ---------------------------
        def _replace_feature(self, kind, body=None):
            """Replace the panel's feature object for a mode switch:
            ``kind`` "rect" -> LinearPattern, "circ" ->
            PolarPattern. The count carries over; the size resets to
            the new mode's default — including the size MODE
            (Rectangular defaults to Spacing, Circular to Extent;
            leaving Spacing active on a fresh PolarPattern showed
            a 120 deg step instead of the 360 deg angle) —
            ``_update_size_row`` reads the fresh feature's stock
            default for that mode; a face direction is dropped on
            the way to circular — it cannot be an axis (probe5)."""
            old = self.feature
            try:
                if old is not None:
                    try:
                        old.ViewObject.showPreview(False)
                    except Exception:
                        pass
                    self.doc.removeObject(old.Name)
            except Exception:
                pass
            if kind == "circ":
                feat = self.doc.addObject(
                    "PartDesign::PolarPattern", "PolarPattern")
                self._mode = "circ"
            else:
                feat = self.doc.addObject(
                    "PartDesign::LinearPattern", "LinearPattern")
                self._mode = "rect"
            if body is None:
                body = self.body
            body.addObject(feat)
            self._set_feature(feat)  # notifies listeners (SF-4)
            self._feature_kind = feat.TypeId
            # The size mode resets to the new mode's default (see
            # the docstring): _update_size_row reads the fresh
            # feature's stock default for the CURRENT _size_mode,
            # so the mode must move first.
            self._size_mode = ("Extent" if kind == "circ"
                               else "Spacing")
            if (kind == "circ" and self._direction is not None
                    and self._direction[1].startswith("Face")):
                self._direction = None
            try:
                self.direction_label_widget.setText(
                    "Axis:" if self._mode == "circ" else "Direction:")
            except Exception:
                pass
            self._update_size_row()
            self._refresh_direction_combo()
            self._apply_params()
            try:
                feat.ViewObject.showPreview(True)
            except Exception:
                pass

        def _on_mode_changed(self, index):
            if self._applying:
                return
            if not hasattr(self, "mode_combo"):
                return
            kind = "circ" if index == 1 else "rect"
            if kind == self._mode:
                return
            self._replace_feature(kind)
            self._update_direction_button()
            self._update_ok_button()
            self._refresh_status()
            self._focus_count_if_valid()

        # -- size row ------------------------------------------------------
        def _size_value_for_current(self):
            """The feature's stored value for the current mode/size
            mode (the stock default on a fresh feature) — so
            flipping Spacing/Extent or Rectangular/Circular shows
            the value that mode actually uses, instead of carrying
            the other mode's number across."""
            if self.feature is None:
                return None
            try:
                if self._mode == "rect":
                    if self._size_mode == "Spacing":
                        return float(self.feature.Offset)
                    return float(self.feature.Length)
                if self._size_mode == "Spacing":
                    return float(self.feature.Offset)
                return float(self.feature.Angle)
            except Exception:
                return None

        def _update_size_row(self):
            """Size label / unit / range for the current mode and
            size mode, with the spin showing the stored value for
            that combination."""
            if self._mode == "rect":
                if self._size_mode == "Spacing":
                    label, suffix = "Spacing:", " mm"
                else:
                    label, suffix = "Extent:", " mm"
                self.size_spin.setRange(0.0, 100000.0)
            else:
                if self._size_mode == "Spacing":
                    # Stock accepts a negative polar step (probe8:
                    # -90 deg builds, 920 mm^3); the spin allows it
                    # and validity decides.
                    label, suffix = "Step:", " deg"
                    self.size_spin.setRange(-360.0, 360.0)
                else:
                    label, suffix = "Angle:", " deg"
                    self.size_spin.setRange(0.0, 360.0)
            try:
                self.size_label.setText(label)
            except Exception:
                pass
            try:
                self.size_spin.setSuffix(suffix)
            except Exception:
                pass
            value = self._size_value_for_current()
            if value is None:
                if self._mode == "rect":
                    value = 10.0 if self._size_mode == "Spacing" else 100.0
                else:
                    value = 120.0 if self._size_mode == "Spacing" else 360.0
            self._applying = True
            try:
                # Keep the type combo on the size mode (the mode
                # switch resets _size_mode — the combo must follow,
                # or it shows the other mode's name).
                self.type_combo.setCurrentIndex(
                    0 if self._size_mode == "Spacing" else 1)
                self.size_spin.setValue(float(value))
            finally:
                self._applying = False

        def _on_size_mode_changed(self, index):
            if self._applying:
                return
            self._size_mode = "Extent" if index == 1 else "Spacing"
            self._update_size_row()
            self._sync_feature()
            self._update_ok_button()
            self._refresh_status()

        def _size_ok(self):
            """The size param is in range for the current mode: a
            zero/negative linear size cannot build (probe3: Offset
            0 / -3 go Invalid), a zero polar angle cannot build
            (probe2: Angle 0 Invalid), a zero polar step cannot
            build — but a negative polar step CAN (probe8), so only
            zero is refused there."""
            try:
                size = float(self.size_spin.value())
            except Exception:
                return False
            if self._mode == "circ" and self._size_mode == "Spacing":
                return size != 0.0
            return size > 0.0

        # -- picks ---------------------------------------------------------
        def _after_pick_change(self):
            """Sync + status after the selection changed; focus the
            Occurrences field when the panel becomes valid (P1 QA
            SF-4), so typing goes straight there — no extra click
            on the field, and the counted flow is honest."""
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_direction_button()
            self._update_ok_button()
            self._refresh_status()
            self._focus_count_if_valid()

        def _focus_count_if_valid(self):
            if self._is_valid():
                try:
                    self.occurrences_spin.setFocus()
                except Exception:
                    pass

        def _try_feature_pick(self, target, sub):
            """Apply a feature pick; True when the original changed.

            Any Part::Feature in this Body is patternable (a canvas
            face/edge click names the feature owning that solid —
            normally the Tip; a tree click names the feature
            directly). The pattern itself and sketches are refused
            inline by the caller.
            """
            if self._same_obj(target, self.feature):
                self.status_label.setText(
                    "That is the pattern itself — pick the feature "
                    "to pattern.")
                return False
            if not self.body.hasObject(target):
                self.status_label.setText(
                    "That feature belongs to another Body — pick a "
                    "feature in %s." % self.body.Label)
                return False
            if self._same_obj(self._original, target):
                return False  # already the original
            self._original = target
            return True

        def _try_direction_pick(self, target, sub):
            """Apply a direction/axis pick; True when it changed."""
            if target.isDerivedFrom("App::Line"):
                ref = (target, "")
            elif isinstance(sub, str) and sub.startswith("Edge"):
                ref = (target, sub)
            elif isinstance(sub, str) and sub.startswith("Face"):
                ref = (target, sub)
            else:
                return False
            if (self._direction is not None
                    and self._same_obj(self._direction[0], ref[0])
                    and self._direction[1] == ref[1]):
                return False  # already the direction
            if not self._direction_ref_ok(ref):
                if (isinstance(sub, str) and sub.startswith("Face")
                        and self._mode == "circ"):
                    self.status_label.setText(
                        "A face cannot be a circular-pattern axis — "
                        "pick a straight edge or a standard axis.")
                elif isinstance(sub, str) and sub.startswith("Edge"):
                    self.status_label.setText(
                        "That edge cannot be a pattern direction — "
                        "pick a straight edge (a line, not an arc or "
                        "curve).")
                else:
                    self.status_label.setText(
                        "That cannot be a pattern direction — pick a "
                        "straight edge, a face, or a standard axis.")
                return False
            self._direction = ref
            return True

        def _on_canvas_pick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            if self._current_pick_row == "direction":
                # Direction / axis row.
                # Queued selection notifications arrive after a pick
                # (probe p10b_probe_cancel): the panel's own mirror
                # re-selection (the whole original, no subelement)
                # and picks on the pattern's own preview shape (it
                # shows the base shape once the feature recomputes,
                # coincident with the Pocket) both land here as
                # direction picks. Neither is a user direction pick
                # — ignore them silently, so the status the real
                # pick set survives.
                if self._same_obj(target, self.feature):
                    return
                if sub == "" and self._same_obj(target, self._original):
                    return
                # Burst guard (set when a feature pick auto-arms
                # this row): the same click's late notification
                # carries the identical (target, sub) — ignore it
                # for 0.35 s so it does not count as the direction
                # pick; a deliberate re-click is later.
                try:
                    sup = getattr(self, "_suppress_direction_pick",
                                  None)
                    if sup is not None:
                        import time as _time
                        if (target.Name == sup[0] and sub == sup[1]
                                and _time.monotonic() - sup[2] < 0.35):
                            return
                except Exception:
                    pass
                if target.isDerivedFrom("Sketcher::SketchObject"):
                    if sub.startswith("Edge"):
                        if self._try_direction_pick(target, sub):
                            self._after_pick_change()
                        return
                    self.status_label.setText(
                        "Pick an edge of the solid for the %s — a "
                        "sketch region is not a direction. Sketch "
                        "axes are in the list below."
                        % ("axis" if self._mode == "circ"
                           else "direction"))
                    return
                if (sub.startswith("Edge") or sub.startswith("Face")
                        or target.isDerivedFrom("App::Line")):
                    if self._try_direction_pick(target, sub):
                        self._after_pick_change()
                    return
                if sub == "" and target.isDerivedFrom(
                        "Part::Feature"):
                    self.status_label.setText(
                        "Click an edge or a face of the solid for "
                        "the %s — not the whole solid."
                        % ("axis" if self._mode == "circ"
                           else "direction"))
                    return
                self.status_label.setText(
                    "Pick a straight edge or a face for the %s."
                    % ("axis" if self._mode == "circ"
                       else "direction"))
                return
            # Feature row (also the default when no row is armed).
            if target.isDerivedFrom("Sketcher::SketchObject"):
                self.status_label.setText(
                    "Pick a feature of the solid — not a sketch.")
                return
            if target.isDerivedFrom("App::Line"):
                self.status_label.setText(
                    "Pick a feature of the solid — not an axis.")
                return
            if target.isDerivedFrom("Part::Feature"):
                if self._try_feature_pick(target, sub):
                    self._refresh_direction_combo()
                    self._after_pick_change()
                    # Auto-arm the Direction row: the next canvas
                    # click is the direction (Modern's flow: pick
                    # the feature, then it asks for the direction).
                    self._set_pick_row("direction")
                    # Burst guard: one canvas click delivers several
                    # pick notifications (press + release, plus the
                    # pattern's own coincident face once it
                    # recomputes), and the late ones arrive AFTER
                    # this row switch — the same (target, sub)
                    # would then count as the direction pick, so
                    # the row would leave "Select" without a
                    # deliberate direction pick. Suppress that one
                    # identical pick for 0.35 s (the burst lands
                    # within milliseconds; a deliberate re-click
                    # on the same face is later).
                    try:
                        import time as _time
                        self._suppress_direction_pick = (
                            target.Name, sub, _time.monotonic())
                    except Exception:
                        self._suppress_direction_pick = None
                return
            self.status_label.setText(
                "Pick a feature in %s." % self.body.Label)

        def _on_canvas_unpick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            if self._current_pick_row == "direction":
                if (self._direction is not None
                        and self._same_obj(target, self._direction[0])
                        and sub == self._direction[1]):
                    self._direction = None
                    self._sync_feature()
                    self._update_direction_button()
                    self._update_ok_button()
                    self._refresh_status()
                return
            if (self._original is not None
                    and self._same_obj(target, self._original)):
                self._original = None
                self._refresh_direction_combo()
                self._sync_feature()
                self._sync_region_selection()
                self._update_profile_button()
                self._update_ok_button()
                self._refresh_status()

        # -- feature sync --------------------------------------------------
        def _resolved_operation(self):
            """("Pattern", False) — a pattern replicates a feature;
            it is not a Cut, so the preview is the solid colour,
            not red."""
            return ("Pattern", False)

        def _pattern_delta(self):
            """Signed volume change (pattern - base) in mm^3 for the
            current params, or None when there is no base, no
            original/direction, or the pattern does not build (see
            ``pattern_delta_volume`` — the build test is geometric,
            not validity: a pattern with no Direction stays valid
            with the base shape)."""
            base = self._base()
            if base is None:
                return None
            if self._original is None or self._direction is None:
                return None
            return pattern_delta_volume(self.feature, base)

        def _write_direction(self):
            """Write the direction/axis link to the feature (the
            property name differs per mode)."""
            if self.feature is None:
                return
            prop = "Axis" if self._mode == "circ" else "Direction"
            try:
                if self._direction is None:
                    setattr(self.feature, prop, None)
                else:
                    setattr(self.feature, prop,
                            (self._direction[0],
                             [self._direction[1]]))
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the pattern %s: %s" % (prop, exc))

        def _sync_feature(self):
            """Make the feature object match the panel's input.

            Always a LinearPattern / PolarPattern — the panel's
            params ARE the feature's params, so there is no feature
            replacement here (the mode switch is the only
            replacement, in ``_replace_feature``). With no original
            yet there is nothing to compute: write the links and
            return WITHOUT recomputing, so a pattern with no
            Originals does not log a spurious error — and its
            stale shape is never shown as a preview (probe7 G: an
            Originals-less recompute keeps the last patterned
            shape). With an original but no direction yet, the
            recompute is safe (Direction None is valid with the
            base shape, probe7 F) and shows the un-patterned solid.
            """
            if self.feature is None:
                return
            if self._original is None:
                self._clear_apply_error()
                try:
                    self.feature.Originals = []
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not clear the pattern originals: %s"
                        % exc)
                try:
                    self._write_direction()
                except Exception:
                    pass
                self._apply_preview_color()
                return
            self._apply_params()
            self._apply_preview_color()
            if self.recompute_check.isChecked():
                try:
                    self.doc.recompute()
                except Exception:
                    pass

        def _apply_params(self):
            if self.feature is None:
                return
            self._clear_apply_error()
            try:
                self.feature.Originals = (
                    [self._original]
                    if self._original is not None else [])
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the pattern originals: %s" % exc)
                return
            self._write_direction()
            if self._apply_error is not None:
                return
            try:
                size = float(self.size_spin.value())
                if self._mode == "rect":
                    self.feature.Mode = self._size_mode
                    if self._size_mode == "Spacing":
                        self.feature.Offset = size
                    else:
                        self.feature.Length = size
                else:
                    self.feature.Mode = self._size_mode
                    if self._size_mode == "Spacing":
                        self.feature.Offset = size
                    else:
                        self.feature.Angle = size
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not apply Pattern settings (Mode=%r, "
                    "size=%.3f): %s"
                    % (self._size_mode, self.size_spin.value(), exc))
                return
            try:
                self.feature.Occurrences = int(
                    self.occurrences_spin.value())
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the pattern occurrences (%s): %s"
                    % (self.occurrences_spin.value(), exc))
                return
            try:
                self.feature.Reversed = bool(
                    self.reversed_check.isChecked())
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the pattern Reversed flag: %s"
                    % exc)

        def _is_valid(self):
            if self._base() is None:
                return False
            if self._original is None:
                return False
            if self._direction is None:
                return False
            try:
                if int(self.occurrences_spin.value()) < 2:
                    return False
            except Exception:
                return False
            if not self._size_ok():
                return False
            # The headline check: the pattern must build AND change
            # the solid. Read the GEOMETRIC result, never the
            # feature's validity alone — a pattern with no copies
            # in the solid stays valid with the BASE shape still
            # attached (probes p10b_probe2/7), so a validity read
            # would let OK commit a pattern that did nothing.
            # Gated on live preview: with recompute off the
            # geometry is stale, so OK stays usable and accept()
            # recomputes and refuses (the P2 precedent) — never a
            # silent failure either way.
            if self.recompute_check.isChecked():
                try:
                    if self.feature is None:
                        return False
                    if not self.feature.isValid():
                        return False
                except Exception:
                    return False
                try:
                    delta = self._pattern_delta()
                    if delta is None:
                        return False
                    base_vol = self._base_volume()
                    tol = 1e-6 * max(1.0, abs(base_vol or 0.0))
                    if abs(delta) <= tol:
                        return False
                except Exception:
                    return False
            return True

        def _build_failure_reason(self):
            """(builds, reason): the accept-time geometric check.
            ``builds`` False with the reason the panel reports
            inline when the pattern did not build (or built to
            nothing) — the recompute-off backstop, where the
            live-preview check in ``_is_valid`` could not run."""
            try:
                if self.feature is None or not self.feature.isValid():
                    return (False,
                            "The pattern cannot be built with these "
                            "settings — try different values.")
            except Exception:
                return (False,
                        "The pattern cannot be built with these "
                        "settings — try different values.")
            try:
                delta = self._pattern_delta()
            except Exception:
                delta = None
            if delta is None:
                return (False,
                        "The pattern cannot be built with these "
                        "settings — try different values.")
            try:
                base_vol = self._base_volume()
                tol = 1e-6 * max(1.0, abs(base_vol or 0.0))
            except Exception:
                tol = 1e-6
            if abs(delta) <= tol:
                return (False,
                        "The copies add nothing — they fall outside "
                        "the solid (or coincide with the original). "
                        "Change the spacing or direction.")
            return (True, "")

        def _refresh_status(self):
            # Piece 9: no profile sketch here (feature + direction
            # only), so the broken-profile early return is a no-op —
            # kept for the shared shape (a future profiled panel
            # inherits it).
            if self._refresh_status_broken():
                return
            # F4 (D6): a commit-path write failed loudly — the status
            # shows the failure instead of the stale normal status.
            if self._refresh_status_apply_error():
                return
            mode_name = ("Circular" if self._mode == "circ"
                         else "Rectangular")
            dir_name = ("Axis" if self._mode == "circ"
                        else "Direction")
            self.operation_label.setText(
                "Operation: Pattern (%s — replicates the picked "
                "feature)" % mode_name)
            self.selection_label.setText(self._selection_text())
            base = self._base()
            try:
                count = int(self.occurrences_spin.value())
            except Exception:
                count = 0
            size = self.size_spin.value()
            if base is None:
                msgs = ["No solid to pattern yet — extrude a solid "
                        "first; there is no feature to pattern."]
            elif self._original is None:
                msgs = ["Pick a feature in the canvas — the dialog "
                        "waits here until you do."]
            elif self._direction is None:
                article = ("an" if dir_name == "Axis" else "a")
                msgs = ["Pick %s %s — an edge or a face in the canvas, "
                        "or a standard axis from the list below."
                        % (article, dir_name.lower())]
            elif count < 2:
                msgs = ["Occurrences must be at least 2 — one copy "
                        "is no pattern."]
            elif not self._size_ok():
                if self._mode == "circ" and self._size_mode == "Spacing":
                    msgs = ["The polar step must not be 0 — the "
                            "pattern cannot be built with step 0."]
                elif self._mode == "circ":
                    msgs = ["The angle must be more than 0 — the "
                            "pattern cannot be built with angle 0."]
                elif self._size_mode == "Spacing":
                    msgs = ["The spacing must be more than 0 mm — "
                            "the pattern cannot be built with "
                            "spacing 0."]
                else:
                    msgs = ["The extent must be more than 0 mm — "
                            "the pattern cannot be built with "
                            "extent 0."]
            elif not self.recompute_check.isChecked():
                msgs = ["Live preview is off — the pattern is not "
                        "checked until OK; the preview shows the "
                        "last recompute."]
            else:
                delta = self._pattern_delta()
                if delta is None:
                    msgs = ["The pattern cannot be built with these "
                            "settings — try different values."]
                elif abs(delta) <= 1e-6 * max(
                        1.0, abs(self._base_volume() or 0.0)):
                    msgs = ["The copies add nothing — they fall "
                            "outside the solid (or coincide with the "
                            "original). Change the spacing or "
                            "direction."]
                else:
                    if delta < 0:
                        change = "removes %.1f mm³" % (-delta)
                    else:
                        change = "adds %.1f mm³" % delta
                    size_name = {
                        ("rect", "Spacing"): "spacing %.3g mm",
                        ("rect", "Extent"): "extent %.3g mm",
                        ("circ", "Spacing"): "step %.3g deg",
                        ("circ", "Extent"): "angle %.3g deg",
                    }[(self._mode, self._size_mode)] % size
                    msgs = ["Pattern · %s · %d copies · %s — %s — "
                            "adjust the values, the preview updates "
                            "as you type."
                            % (mode_name, count, size_name, change)]
            self.status_label.setText(" ".join(msgs))
            vol = pad_volume(self.feature) if self.feature is not None else None
            if base is None:
                self.volume_label.setText(
                    "Volume: — (no solid to pattern yet)")
            elif self._original is None or self._direction is None:
                self.volume_label.setText("Volume: —")
            elif not self.recompute_check.isChecked():
                if vol is not None:
                    self.volume_label.setText(
                        "Volume: %.1f mm³ (stale — live preview off)"
                        % vol)
                else:
                    self.volume_label.setText(
                        "Volume: — (live preview off)")
            else:
                delta = self._pattern_delta()
                if delta is None:
                    self.volume_label.setText(
                        "Volume: — (pattern cannot be built with "
                        "these settings)")
                elif abs(delta) <= 1e-6 * max(
                        1.0, abs(self._base_volume() or 0.0)):
                    self.volume_label.setText(
                        "Volume: — (the copies add nothing)")
                elif vol is not None:
                    if delta < 0:
                        change = "removes %.1f mm³" % (-delta)
                    else:
                        change = "adds %.1f mm³" % delta
                    self.volume_label.setText(
                        "Volume: %.1f mm³ (%d copies · %s)"
                        % (vol, count, change))
                else:
                    self.volume_label.setText(
                        "Volume: — (pattern cannot be built with "
                        "these settings)")
            self._update_profile_button()
            self._update_direction_button()
            self._update_ok_button()

        def accept(self):
            """OK, with the refusal reason said inline — and the Tip
            advanced to the pattern before the base commit.

            The base accept() recomputes and refuses when the
            feature is invalid (the recompute-off backstop — with
            live preview off, validity is stale, so OK stays usable
            and accept() is what catches a bad pattern). But a
            pattern whose copies add nothing stays VALID (probes
            p10b_probe2/7), so the base backstop cannot catch it —
            the check here runs FIRST, geometrically: sync +
            recompute, then refuse with the reason inline when the
            pattern did not build (or built to nothing). Only then
            is ``body.Tip`` set to the pattern (probe7: safe once
            the pattern is valid — BaseFeature stays the original
            across recomputes — and Cancel aborts the transaction,
            which restores the Tip). If the base commit then
            refuses, the Tip is restored.
            """
            if (self._original is not None
                    and self._direction is not None
                    and self._size_ok()):
                try:
                    self._sync_feature()
                except Exception:
                    pass
                try:
                    self.doc.recompute()
                except Exception:
                    pass
                try:
                    builds, reason = self._build_failure_reason()
                except Exception:
                    builds, reason = True, ""
                if not builds:
                    try:
                        self.status_label.setText(reason)
                    except Exception:
                        pass
                    return False
                try:
                    self.body.Tip = self.feature
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not make the new feature the Tip of "
                        "Body “%s”: %s"
                        % (self.body.Label, exc))
                    return False
            ret = super().accept()
            if not ret:
                try:
                    if self._base_obj is not None:
                        self.body.Tip = self._base_obj
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not restore the Tip to %s after the "
                        "refused OK: %s" % (self._base_obj.Label, exc))
            return ret

        def reject(self):
            """Cancel: the base abort may not remove the feature.

            The timeline strip's 500 ms poll opens+commits its own
            "Tip forward" transaction while this panel's
            transaction is open; FreeCAD then treats the panel's
            transaction as committed (probe p10b_probe_txn: an
            inner open+commit makes a later outer abort a no-op),
            so the base abortTransaction removes nothing and the
            pattern would leak. Verify the feature is gone after
            the base reject and remove it explicitly when it
            survived, restoring the Tip to the base solid. (The
            already-torn-down / sketch-leave paths keep the
            feature deliberately — never remove there.)
            """
            torn_down = bool(getattr(self, "_torn_down", False))
            leaving = bool(getattr(self, "_leaving_for_sketch", False))
            ret = super().reject()
            if torn_down or leaving:
                return ret
            try:
                feat = self.feature
                if (feat is not None
                        and self.doc.getObject(feat.Name) is not None):
                    self.doc.removeObject(feat.Name)
                    try:
                        if self._base_obj is not None:
                            self.body.Tip = self._base_obj
                    except Exception:
                        pass
                    try:
                        self.doc.recompute()
                    except Exception:
                        pass
            except Exception:
                pass
            return ret

        def _snapshot_params(self):
            try:
                direction = None
                if self._direction is not None:
                    direction = [self._direction[0].Name,
                                 self._direction[1]]
            except Exception:
                direction = None
            return {
                "mode": self._mode,
                "size_mode": self._size_mode,
                "size": self.size_spin.value(),
                "occurrences": self.occurrences_spin.value(),
                "reversed": bool(self.reversed_check.isChecked()),
                "original": (self._original.Name
                             if self._original is not None else None),
                "direction": direction,
            }

        def _restore_params(self, params):
            try:
                self.occurrences_spin.setValue(
                    int(params.get("occurrences", 3)))
            except Exception:
                pass
            try:
                self.reversed_check.setChecked(
                    bool(params.get("reversed", False)))
            except Exception:
                pass
            # Mode replace FIRST: it resets the size spin to the
            # fresh feature's stock default, so the restored size
            # below is not overwritten by it.
            mode = params.get("mode", "rect")
            if ((mode == "circ") != (self._mode == "circ")):
                try:
                    self._replace_feature(mode)
                except Exception:
                    pass
            try:
                size_mode = params.get("size_mode", "Spacing")
                idx = self.type_combo.findText(size_mode)
                if idx >= 0:
                    self.type_combo.setCurrentIndex(idx)
                    self._size_mode = size_mode
            except Exception:
                pass
            # Now the size row follows the restored size mode, and
            # only then is the restored size written (it would be
            # reset by _update_size_row, which reads the feature's
            # stored value).
            try:
                self._update_size_row()
            except Exception:
                pass
            try:
                self.size_spin.setValue(float(params.get("size", 10.0)))
            except Exception:
                pass
            try:
                idx = self.mode_combo.findText(
                    "Circular" if self._mode == "circ"
                    else "Rectangular")
                if idx >= 0:
                    self._applying = True
                    try:
                        self.mode_combo.setCurrentIndex(idx)
                    finally:
                        self._applying = False
            except Exception:
                pass
            try:
                orig_name = params.get("original")
                self._original = (self.doc.getObject(orig_name)
                                  if orig_name else None)
            except Exception:
                self._original = None
            try:
                direction = params.get("direction")
                if direction:
                    obj = self.doc.getObject(direction[0])
                    self._direction = (
                        (obj, direction[1]) if obj is not None
                        else None)
                else:
                    self._direction = None
            except Exception:
                self._direction = None
            try:
                self._refresh_direction_combo()
            except Exception:
                pass

        def _focus_param_field(self):
            try:
                self.occurrences_spin.setFocus()
            except Exception:
                pass


    class ModernPatternCommand:
        """Guided Pattern — Modern-style pattern driving
        PartDesign::LinearPattern (rectangular) or
        ::PolarPattern (circular)."""

        def GetResources(self):
            return {
                "MenuText": "Modern Pattern…",
                "Pixmap": "PartDesign_LinearPattern",
                "ToolTip": "Guided pattern: pick a feature in the "
                           "canvas, then a direction or axis, with "
                           "the count and spacing live. Drives "
                           "PartDesign::LinearPattern / "
                           "::PolarPattern.",
            }

        def Activated(self):
            global _active_panel
            if not _open_guided_panel("Modern_Pattern"):
                return
            doc = ensure_document()
            body = ensure_body(doc)
            # The panel opens EMPTY (recording C-3): no feature, no
            # direction — both are picked in-canvas inside the
            # panel. The LinearPattern is uncomputed until both are
            # picked; recomputing now would only show the base
            # shape. The Tip stays on the base solid while the panel
            # is open (probe5: body.addObject does NOT advance the
            # Tip for a Transformed feature) — the panel sets
            # body.Tip = pattern in accept().
            doc.openTransaction("Modern Pattern")
            try:
                lp = doc.addObject("PartDesign::LinearPattern",
                                   "LinearPattern")
                body.addObject(lp)
                lp.Mode = "Spacing"
                lp.Offset = 10.0
                lp.Occurrences = 3
                # No Originals, no Direction yet, no recompute: the
                # pattern is uncomputed until a feature and a
                # direction are picked.
            except Exception as exc:  # noqa: BLE001 - abort, report
                doc.abortTransaction()
                App.Console.PrintError(
                    "Modern_Pattern: could not create the "
                    "LinearPattern (%s)\n" % exc)
                raise
            panel = GuidedPatternPanel(doc, body, lp)
            _active_panel = panel
            Gui.Control.showDialog(panel)
            # The task view builds the OK/Cancel buttons after
            # showDialog returns; grey OK once they exist.
            try:
                QtCore.QTimer.singleShot(0, panel._update_ok_button)
            except Exception:
                pass

        def IsActive(self):
            return True


    class GuidedMirrorPanel(GuidedPanelBase):
        """Python TaskDialog driving PartDesign::Mirrored (Piece 10c).

        The third of the Piece 10 second wave (Shell / Pattern /
        Mirror / Loft / Sweep, one per piece, same shell). ONE panel,
        no mode switch: a mirror has no numeric parameters (only
        Originals / MirrorPlane / TransformMode, and TransformMode
        is pinned to 'Features' in v1 — whole-shape mirroring is a
        recorded follow-up).

        Behaviour:

        * The dialog opens EMPTY: Feature "Select", Mirror plane
          "Select", OK GREYED until the input is valid. It never
          errors on incomplete input — it waits (recording §4 C-5).
          The feature to mirror and the mirror plane are picked
          INSIDE the panel, in the canvas (recording C-3/C-1: NO
          default plane — the row sits on "Select" until picked).
          The Feature row is armed at open, so the first canvas
          click picks the feature; a successful feature pick
          auto-arms the Mirror plane row.
        * Feature pick: a canvas face/edge click picks the feature
          owning that solid (normally the Tip); a tree click picks
          any Body PartDesign feature (mid-chain mirroring works
          in stock — probe4-B: mirroring the Pocket under a valid
          Chamfer builds, 955 mm^3; the mirror is appended at the
          end of the Body, so its BaseFeature is the Tip, and the
          mirrored cut is applied to that solid). A sketch pick is
          refused inline.
        * Mirror-plane pick: a planar face in the canvas (its plane
          is the mirror plane), an origin plane or a datum plane
          from the tree, or a standard plane from the list (the
          Body X/Y/Z origin planes plus the Body's datum planes —
          plane objects are not clickable in the canvas, the P2
          axis-combo pattern). A non-planar (cylindrical) face is
          refused inline, as is an edge or a sketch.
        * Live preview from the first pick (the mirrored copy
          shown); the preview is the SOLID colour (a mirror
          replicates a feature — it is not a Cut — so no red, the
          Pattern precedent, even though mirroring a cut feature
          removes material; the volume label says "removes X").
        * THE headline check is GEOMETRIC, not validity: a mirror
          whose copy falls outside the solid (or coincides with the
          original) leaves the volume exactly at the base volume
          while the feature stays valid (probes p10c_probe §3/§8:
          XY-plane and top-face mirrors are valid at exactly the
          base volume), so the panel reads the volume delta
          (``mirror_delta_volume``) and greys OK with the reason
          inline ("the mirrored copy adds nothing"). With live
          preview off the check is stale, so OK stays usable and
          ``accept()`` recomputes and refuses with the reason
          inline (the P2 precedent) — never a silent failure
          either way.
        * Tip handling (probes p10c_probe §1/§2): ``body.addObject``
          does NOT advance the Tip for a Transformed feature
          (unlike DressUp), so the panel keeps the Tip on the base
          solid while open — canvas picks land on the base solid
          directly, no Tip-pick map-back is needed, and the mirror
          shows as the translucent preview — and sets
          ``body.Tip = mirror`` in ``accept()`` before the base
          commit (safe: BaseFeature stays the original across
          recomputes; Cancel aborts the transaction, which
          restores the Tip).
        * BaseFeature rule (probe4, the piece's central stock
          finding): a Transformed feature's BaseFeature is the
          feature immediately preceding it in the Body's group
          order — the solid state at the mirror's position in the
          chain — NOT the original. The panel creates the mirror
          last (appended at the end), so the cached Tip at open
          IS the BaseFeature, and the delta is read against it.
          (Probe §6's "960" for a mid-chain mirror was the
          insertion-order artifact of creating the Mirrored
          BEFORE the Chamfer; created last — the panel's order —
          the same mirror builds 955, BaseFeature the Chamfer.)
        * No profile section, no region list, no gap section: a
          Mirror picks a feature and a plane, not a sketch. The
          panel never leaves for sketch edit (the Piece 5 snapshot
          carries original + plane anyway, and the kind-map entry
          "mirror" exists).
        * Timeline Edit falls back to the stock panel (no
          ``_GUIDED_EDIT_KIND`` entry — the P10a Shell precedent).
        """

        def __init__(self, doc, body, feature):
            super().__init__(doc, body, feature)
            self._command_name = "Modern Mirror"
            self._panel_kind = "mirror"
            self._feature_kind = feature.TypeId
            # Shared-base profile state (no sketch is ever picked,
            # but the base helpers read these — keep them None/[]).
            self.sketch = None
            self._subs = []
            self._edit_sketch = None  # no sketch edit from this panel
            # The feature to mirror (a Body PartDesign feature) and
            # the mirror plane ref (object, subname-string).
            self._original = None
            self._plane = None
            # Burst guard for the plane row (see _on_canvas_pick):
            # (target Name, subname, monotonic time) of the feature
            # pick that auto-armed the row, or None.
            self._suppress_plane_pick = None
            # The base solid, cached at open: the Body Tip before
            # this mirror (the mirror's BaseFeature once it
            # computes — ``body.addObject`` leaves BaseFeature None
            # for a Transformed feature, probe §1/§2, so the Tip at
            # open is the source of truth, not the feature
            # property). The mirror is created last, so the cached
            # Tip IS the BaseFeature (probe4).
            try:
                tip = body.Tip
            except Exception:
                tip = None
            if tip is not None and tip is not feature:
                self._base_obj = tip
            else:
                try:
                    self._base_obj = feature.BaseFeature
                except Exception:
                    self._base_obj = None
            # Sketches hidden while picking (see
            # _apply_pick_visibility): a sketch region would win the
            # pick over a solid face at the same screen point
            # (measured Dec 5, P6b). Planes come from the list or
            # the tree, not the canvas, so hiding costs nothing
            # here.
            self._hidden_sketches_for_pick = []
            # Pick rows (architect SF-3): both rows pick ON the
            # solid, so the solid stays VISIBLE for both.
            self._register_pick_row("feature", hide_solid=False)
            self._register_pick_row("plane", hide_solid=False)
            self._build_form()
            self._set_pick_row("feature")
            self._update_ok_button()
            self._refresh_status()
            try:
                self.feature.ViewObject.showPreview(True)
            except Exception:
                pass
            self._apply_pick_visibility()
            # Visibility re-assert timer (see
            # _reassert_base_visible): the timeline strip's 500 ms
            # poll rolls the Tip forward to this panel's fresh
            # mirror and hides the base shortly after open; the
            # picks are made on the base, so re-assert it until
            # teardown (the P10b Pattern precedent).
            try:
                self._vis_timer = QtCore.QTimer()
                self._vis_timer.timeout.connect(
                    self._reassert_base_visible)
                self._vis_timer.start(700)
            except Exception:
                self._vis_timer = None

        # -- base solid -------------------------------------------------
        def _base(self):
            """The feature whose solid the mirror transforms (the
            Body Tip before this mirror), cached at open (see
            __init__): the mirror's own BaseFeature is None until
            its first recompute, so the live property cannot be
            the source of truth."""
            if self._base_obj is not None:
                return self._base_obj
            try:
                return self.feature.BaseFeature
            except Exception:
                return None

        def _base_shape(self):
            base = self._base()
            if base is None:
                return None
            try:
                shape = base.Shape
            except Exception:
                return None
            if shape is None or shape.isNull():
                return None
            return shape

        def _base_volume(self):
            shape = self._base_shape()
            if shape is None:
                return None
            try:
                return float(shape.Volume)
            except Exception:
                return None

        # -- pick visibility (sketches hidden, solid shown) ------------
        def _apply_pick_visibility(self):
            """Base solid policy, plus sketch hiding for both rows.

            Both pick rows pick ON the solid (a feature face/edge,
            a plane face), so the body's sketches are hidden while
            either row is current — a sketch region would win the
            pick over a solid face at the same screen point
            (measured Dec 5, P6b). Plane objects are picked from
            the list or the tree, not the canvas, so hiding costs
            nothing.
            """
            super()._apply_pick_visibility()
            self._hide_body_sketches_for_pick()

        def _hide_body_sketches_for_pick(self):
            for sk in find_sketches(self.doc, self.body):
                try:
                    vobj = sk.ViewObject
                    if vobj is None:
                        continue
                    if any(o is sk for o, _w in
                           self._hidden_sketches_for_pick):
                        continue
                    if vobj.Visibility:
                        self._hidden_sketches_for_pick.append(
                            (sk, True))
                        vobj.Visibility = False
                except Exception:
                    pass

        def _restore_hidden_sketches_for_pick(self):
            for obj, was_visible in self._hidden_sketches_for_pick:
                try:
                    if obj.ViewObject is not None:
                        obj.ViewObject.Visibility = bool(was_visible)
                except Exception:
                    pass
            self._hidden_sketches_for_pick = []

        def _show_solid_for_pick(self):
            """Force the BASE solid visible for a show-row.

            The base implementation reads
            ``feature.BaseFeature`` — None for a mirror until its
            first recompute (probe §1/§2), so it is a no-op for
            this panel at open, exactly when the feature pick needs
            the solid. The panel's base is the Body Tip cached at
            open (``self._base()``); show that instead, recording
            the pre-panel state for teardown as the base does. The
            timeline strip's 500 ms poll rolls the Tip forward to
            this panel's fresh mirror and hides every non-Tip
            solid, so visibility is also re-asserted by the
            _vis_timer until teardown.
            """
            if self._pick_rows.get(self._current_pick_row, False):
                return
            try:
                base = self._base()
            except Exception:
                base = None
            if base is None:
                return
            try:
                vobj = base.ViewObject
                if vobj is None:
                    return
                if not any(o is base for o, _w in self._shown_for_pick):
                    self._shown_for_pick.append(
                        (base, bool(vobj.Visibility)))
                    vobj.Visibility = True
                    # P2 dbg5 dance: the set sticks synchronously
                    # but the next Gui.updateGui() flips it back
                    # once (the body view provider enforces "only
                    # the Tip is visible"); flush, then re-assert.
                    try:
                        Gui.updateGui()
                    except Exception:
                        pass
                vobj.Visibility = True
            except Exception:
                pass

        def _stop_vis_timer(self):
            try:
                if getattr(self, "_vis_timer", None) is not None:
                    self._vis_timer.stop()
            except Exception:
                pass

        def _reassert_base_visible(self):
            """Re-assert the base solid's visibility once per tick.

            The timeline strip polls every 500 ms; its
            poll_correct sees this panel's fresh mirror as a new
            post-Tip solid, rolls the Tip forward to it, and
            _apply_tip_visibility then hides every non-Tip solid
            — including the base the picks are made on. The poll
            re-seeds after each correction, so in steady state
            this is a no-op set; while the panel is open it keeps
            the pick surface visible. Stops itself when the panel
            closes or is no longer the active panel.
            """
            if getattr(self, "_closed", True):
                self._stop_vis_timer()
                return
            try:
                if (_active_panel is not None
                        and _active_panel is not self):
                    self._stop_vis_timer()
                    return
            except Exception:
                pass
            if self._pick_rows.get(self._current_pick_row, False):
                return  # a hide-row is current; never force shown
            try:
                base = self._base()
                if base is None:
                    return
                vobj = base.ViewObject
                if vobj is not None and not vobj.Visibility:
                    vobj.Visibility = True
            except Exception:
                pass

        def _teardown(self, restore_hidden=True):
            # Stop the visibility re-assert timer first: no more
            # forced visibility once the panel is gone.
            self._stop_vis_timer()
            # Never leave the body's sketches hidden after the
            # panel closes (both pick rows hide them while picking).
            self._restore_hidden_sketches_for_pick()
            super()._teardown(restore_hidden=restore_hidden)

        # -- form -------------------------------------------------------
        def _build_form(self):
            form = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(form)

            title = QtWidgets.QLabel("<b>Modern Mirror</b>")
            layout.addWidget(title)

            # Target Body (architect SF-5): the panel shows which Body
            # it targeted — and offers the picker below (Piece 8)
            # when several Bodies exist and none is active.
            self.body_label = QtWidgets.QLabel(
                "Body: %s" % self.body.Label)
            layout.addWidget(self.body_label)
            # Piece 8: the Body picker row (shown only when the
            # target is ambiguous — several Bodies, none active).
            layout.addWidget(self._create_body_picker_section())

            self.status_label = QtWidgets.QLabel()
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # Feature row — Modern: "Feature Select" until picked.
            # A canvas face/edge click picks the feature owning
            # that solid; a tree click picks any Body feature.
            layout.addWidget(QtWidgets.QLabel("Feature to mirror:"))
            pick_row = QtWidgets.QHBoxLayout()
            self.feature_btn = QtWidgets.QPushButton("Select")
            # The shared base calls this widget profile_btn (see
            # _update_profile_button, overridden below) — keep the
            # alias so no base helper ever sees a missing attribute.
            self.profile_btn = self.feature_btn
            self.feature_btn.setToolTip(
                "Click a face in the canvas — the feature that owns "
                "that solid is mirrored — or click a feature in the "
                "tree to mirror an earlier feature.")
            self.feature_btn.clicked.connect(self._on_feature_button)
            pick_row.addWidget(self.feature_btn, 1)
            self.feature_clear_btn = QtWidgets.QPushButton("Clear")
            self.feature_clear_btn.setToolTip(
                "Clear the feature selection.")
            self.feature_clear_btn.clicked.connect(
                self._on_clear_feature)
            pick_row.addWidget(self.feature_clear_btn)
            layout.addLayout(pick_row)
            # The shared snapshot code reads operation_combo, and
            # the shared profile helpers read clear_btn — keep the
            # aliases so no base helper ever sees a missing attribute.
            self.clear_btn = self.feature_clear_btn

            # Mirror plane row — "Select" until picked (no default
            # plane, recording C-1).
            layout.addWidget(QtWidgets.QLabel("Mirror plane:"))
            plane_row = QtWidgets.QHBoxLayout()
            self.plane_btn = QtWidgets.QPushButton("Select")
            self.plane_btn.setToolTip(
                "Click a flat face in the canvas for the mirror "
                "plane — or pick an origin or datum plane from the "
                "list below, or click one in the tree.")
            self.plane_btn.clicked.connect(self._on_plane_button)
            plane_row.addWidget(self.plane_btn, 1)
            self.plane_clear_btn = QtWidgets.QPushButton("Clear")
            self.plane_clear_btn.setToolTip(
                "Clear the mirror plane selection.")
            self.plane_clear_btn.clicked.connect(
                self._on_clear_plane)
            plane_row.addWidget(self.plane_clear_btn)
            layout.addLayout(plane_row)

            # Standard plane list (P2 axis-combo pattern): origin
            # planes and datum planes are not clickable in the
            # canvas.
            std_row = QtWidgets.QHBoxLayout()
            std_row.addWidget(QtWidgets.QLabel("Standard plane:"))
            self.plane_combo = QtWidgets.QComboBox()
            self.plane_combo.setToolTip(
                "The Body origin planes and the Body's datum planes "
                "— these cannot be clicked in the canvas, so pick "
                "them here (or click one in the tree).")
            self.plane_combo.currentIndexChanged.connect(
                self._on_plane_combo)
            std_row.addWidget(self.plane_combo, 1)
            layout.addLayout(std_row)

            # Selection readout — what is picked.
            self.selection_label = QtWidgets.QLabel()
            self.selection_label.setWordWrap(True)
            layout.addWidget(self.selection_label)

            # Operation row — a Mirror is always a mirror; the
            # combo exists (disabled, single entry) so the shared
            # snapshot code, which reads operation_combo, keeps
            # working.
            op_row = QtWidgets.QHBoxLayout()
            op_row.addWidget(QtWidgets.QLabel("Operation:"))
            self.operation_combo = QtWidgets.QComboBox()
            self.operation_combo.addItems(["Mirror"])
            self.operation_combo.setEnabled(False)
            op_row.addWidget(self.operation_combo, 1)
            layout.addLayout(op_row)
            self.operation_label = QtWidgets.QLabel()
            self.operation_label.setWordWrap(True)
            layout.addWidget(self.operation_label)

            self.recompute_check = QtWidgets.QCheckBox(
                "Recompute on change (live preview)")
            self.recompute_check.setChecked(True)
            self.recompute_check.setToolTip(
                "When off, parameter edits do nothing visible until "
                "OK — the stock panel goes dead the same way (S13).")
            self.recompute_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.recompute_check)

            self.volume_label = QtWidgets.QLabel()
            layout.addWidget(self.volume_label)

            layout.addStretch(1)

            self.form = form
            self._plane_entries = []  # (label, (obj, subname))
            self._refresh_plane_combo()

        # -- selection text / buttons -----------------------------------
        def _selection_text(self):
            parts = []
            if self._original is not None:
                try:
                    parts.append("Feature: %s"
                                 % self._original.Label)
                except Exception:
                    parts.append("Feature: ?")
            else:
                parts.append("Feature: —")
            if self._plane is not None:
                parts.append("Plane: %s"
                             % self._plane_label(self._plane))
            else:
                parts.append("Plane: —")
            return " · ".join(parts)

        def _update_profile_button(self):
            """The feature button follows the selection (the shared
            base's version is profile/sketch shaped, so this panel
            overrides it — no region list or gap section exists
            here, and the shared refresh helpers guard on the
            missing widgets)."""
            if self._original is None:
                self.feature_btn.setText("Select")
            else:
                try:
                    self.feature_btn.setText(self._original.Label)
                except Exception:
                    self.feature_btn.setText("1 selected")
            self.feature_clear_btn.setEnabled(
                self._original is not None)

        def _same_obj(self, a, b):
            """True when ``a`` and ``b`` are the same document
            object. FreeCAD returns a fresh Python wrapper per
            fetch, so ``is`` / ``==`` on the wrappers is False for
            the same object (P8) — compare by Name."""
            if a is None or b is None:
                return False
            try:
                return a.Name == b.Name
            except Exception:
                return False

        def _update_plane_button(self):
            if self._plane is None:
                self.plane_btn.setText("Select")
            else:
                self.plane_btn.setText(
                    self._plane_label(self._plane))
            self.plane_clear_btn.setEnabled(
                self._plane is not None)
            # Keep the list in step with a canvas/tree pick: a
            # standard plane shows its entry, a canvas face resets
            # to the placeholder (the P2 axis-combo pattern).
            try:
                idx = 0
                for i, (_label, ref) in enumerate(
                        self._plane_entries):
                    if (ref is not None and self._plane is not None
                            and self._same_obj(ref[0],
                                               self._plane[0])
                            and ref[1] == self._plane[1]):
                        idx = i
                        break
                self._applying = True
                try:
                    self.plane_combo.setCurrentIndex(idx)
                finally:
                    self._applying = False
            except Exception:
                pass

        def _sync_region_selection(self):
            """Mirror the panel's feature selection into the 3D view,
            so the mirrored feature highlights exactly like a
            canvas click (and Clear clears the highlight). The
            observer echo is suppressed with ``_applying`` — the
            pick handlers return early on it. (The base version
            mirrors a sketch profile; this panel has none, so it is
            overridden.)"""
            if Gui is None:
                return
            self._applying = True
            try:
                try:
                    Gui.Selection.clearSelection()
                except Exception:
                    pass
                if self._original is not None:
                    try:
                        Gui.Selection.addSelection(self._original)
                    except Exception:
                        pass
            finally:
                self._applying = False

        # -- plane refs ---------------------------------------------------
        def _datum_planes(self):
            """The Body's datum planes (PartDesign::Plane) — the
            mirror-plane candidates that live in the Body beside
            the origin planes."""
            found = []
            try:
                for obj in self.body.Group:
                    if (obj is not None
                            and obj.TypeId == "PartDesign::Plane"):
                        found.append(obj)
            except Exception:
                pass
            if not found:
                # Fall back to a document scan gated on Body
                # membership (the Group read can miss a plane added
                # outside the normal path).
                try:
                    for obj in self.doc.Objects:
                        if (obj is not None
                                and obj.TypeId == "PartDesign::Plane"
                                and self.body.hasObject(obj)):
                            found.append(obj)
                except Exception:
                    pass
            return found

        def _plane_label(self, ref):
            """Display label for a mirror-plane ref."""
            if ref is None:
                return "Select"
            try:
                obj, sub = ref
            except Exception:
                return "?"
            try:
                if obj.isDerivedFrom("App::Plane"):
                    role = getattr(obj, "Role", "") or ""
                    for r, label in (("XY_Plane", "XY plane"),
                                     ("XZ_Plane", "XZ plane"),
                                     ("YZ_Plane", "YZ plane")):
                        if role == r:
                            return label
                    return "Origin plane"
                if obj.TypeId == "PartDesign::Plane":
                    return obj.Label
            except Exception:
                pass
            try:
                return "%s of %s" % (sub or "plane", obj.Label)
            except Exception:
                return "?"

        def _face_is_planar(self, obj, sub):
            """True when ``sub`` names a flat (planar) face of
            ``obj`` — the only faces stock accepts as a mirror
            plane (probe2: a cylindrical face goes Invalid)."""
            try:
                face = obj.getSubObject(sub)
            except Exception:
                return False
            if face is None:
                return False
            try:
                return face.Surface.TypeId == "Part::GeomPlane"
            except Exception:
                return False

        def _plane_ref_ok(self, ref):
            """True when ``ref`` (object, subname-string) is a usable
            mirror plane: an origin plane (``App::Plane``, sub
            ``""``), a datum plane (``PartDesign::Plane``, sub
            ``""``), or a planar face (``FaceN`` on a feature of
            this Body). A tree/canvas pick on a plane object can
            carry sub ``"Face1"`` (the plane's own face) — that is
            the same plane, normalised to ``""`` by the caller.
            Sketch planes, edges, axes and non-planar faces are
            not planes (probe2: a cylindrical face or an edge as
            MirrorPlane goes Invalid).
            """
            if ref is None:
                return False
            try:
                obj, sub = ref
            except Exception:
                return False
            if obj is None or not isinstance(sub, str):
                return False
            try:
                if obj.isDerivedFrom("App::Plane"):
                    return sub in ("", "Face1")
                if obj.TypeId == "PartDesign::Plane":
                    return sub in ("", "Face1")
                if sub.startswith("Face"):
                    if not self.body.hasObject(obj):
                        return False
                    return self._face_is_planar(obj, sub)
            except Exception:
                return False
            return False

        def _norm_plane_ref(self, ref):
            """Normalise a plane ref: a plane object's ``"Face1"``
            sub becomes ``""`` (the LinkSub form the panel writes
            for plane objects); a face ref passes through."""
            if ref is None:
                return None
            try:
                obj, sub = ref
            except Exception:
                return None
            try:
                if (obj.isDerivedFrom("App::Plane")
                        or obj.TypeId == "PartDesign::Plane"):
                    return (obj, "")
            except Exception:
                pass
            return (obj, sub)

        def _refresh_plane_combo(self):
            """Rebuild the standard-plane list: the Body origin
            planes, then the Body's datum planes."""
            self._applying = True
            try:
                entries = [("Standard plane…", None)]
                if self.body is not None:
                    try:
                        origin = self.body.Origin
                        feats = origin.OriginFeatures if origin else []
                    except Exception:
                        feats = []
                    for role, label in (("XY_Plane", "XY plane"),
                                        ("XZ_Plane", "XZ plane"),
                                        ("YZ_Plane", "YZ plane")):
                        for feat in feats:
                            if getattr(feat, "Role", "") == role:
                                entries.append((label, (feat, "")))
                    for dp in self._datum_planes():
                        try:
                            entries.append((dp.Label, (dp, "")))
                        except Exception:
                            pass
                self._plane_entries = entries
                self.plane_combo.clear()
                for label, _ref in entries:
                    self.plane_combo.addItem(label)
                self._update_plane_button()
            finally:
                self._applying = False

        def _on_plane_combo(self, index):
            if self._applying:
                return
            if index <= 0 or index >= len(self._plane_entries):
                # Placeholder: arm canvas picking.
                self._on_plane_button()
                return
            self._plane = self._plane_entries[index][1]
            self._set_pick_row("plane")
            self._sync_feature()
            self._update_plane_button()
            self._update_ok_button()
            self._refresh_status()

        # -- pick-row buttons --------------------------------------------
        def _on_feature_button(self):
            self._set_pick_row("feature")
            self.status_label.setText(
                "Click a face in the canvas — the feature that owns "
                "that solid is mirrored — or click a feature in the "
                "tree to mirror an earlier feature.")

        def _on_plane_button(self):
            self._set_pick_row("plane")
            self.status_label.setText(
                "Click a flat face in the canvas for the mirror "
                "plane — or pick an origin or datum plane from the "
                "list below, or click one in the tree.")

        def _on_clear_feature(self):
            if self._original is None:
                return
            self._original = None
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _on_clear_plane(self):
            if self._plane is None:
                return
            self._plane = None
            self._sync_feature()
            self._update_plane_button()
            self._update_ok_button()
            self._refresh_status()

        def _clear_input_for_body_change(self):
            """Piece 8: the picked feature and plane belonged to
            the old Body's solid — drop them with the profile (the
            feature re-syncs empty in _retarget_body)."""
            super()._clear_input_for_body_change()
            self._original = None
            self._plane = None
            try:
                self._refresh_plane_combo()
            except Exception:
                pass
            try:
                self._update_ok_button()
            except Exception:
                pass

        # -- picks ---------------------------------------------------------
        def _after_pick_change(self):
            """Sync + status after the selection changed. No param
            field takes focus here (a mirror has no numeric
            params) — the counted flow is open, pick, pick, OK."""
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_plane_button()
            self._update_ok_button()
            self._refresh_status()

        def _try_feature_pick(self, target, sub):
            """Apply a feature pick; True when the original changed.

            Any Part::Feature in this Body is mirrorable (a canvas
            face/edge click names the feature owning that solid —
            normally the Tip; a tree click names the feature
            directly). The mirror itself and sketches are refused
            inline by the caller.
            """
            if self._same_obj(target, self.feature):
                self.status_label.setText(
                    "That is the mirror itself — pick the feature "
                    "to mirror.")
                return False
            if not self.body.hasObject(target):
                self.status_label.setText(
                    "That feature belongs to another Body — pick a "
                    "feature in %s." % self.body.Label)
                return False
            if self._same_obj(self._original, target):
                return False  # already the original
            self._original = target
            return True

        def _try_plane_pick(self, target, sub):
            """Apply a mirror-plane pick; True when it changed."""
            if target.isDerivedFrom("App::Plane"):
                ref = (target, "")
            elif (getattr(target, "TypeId", "")
                    == "PartDesign::Plane"):
                ref = (target, "")
            elif isinstance(sub, str) and sub.startswith("Face"):
                ref = (target, sub)
            else:
                return False
            ref = self._norm_plane_ref(ref)
            if (self._plane is not None
                    and self._same_obj(self._plane[0], ref[0])
                    and self._plane[1] == ref[1]):
                return False  # already the plane
            if not self._plane_ref_ok(ref):
                if (isinstance(sub, str) and sub.startswith("Face")
                        and target is not None
                        and not self.body.hasObject(target)):
                    self.status_label.setText(
                        "That face belongs to another Body — pick a "
                        "flat face in %s." % self.body.Label)
                elif isinstance(sub, str) and sub.startswith("Face"):
                    self.status_label.setText(
                        "That face is not flat — pick a flat face, "
                        "an origin plane, or a datum plane for the "
                        "mirror plane.")
                else:
                    self.status_label.setText(
                        "That cannot be a mirror plane — pick a flat "
                        "face, an origin plane, or a datum plane.")
                return False
            self._plane = ref
            return True

        def _on_canvas_pick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            if self._current_pick_row == "plane":
                # Mirror plane row.
                # Queued selection notifications arrive after a pick
                # (probe p10b_probe_cancel): the panel's own mirror
                # re-selection (the whole original, no subelement)
                # and picks on the mirror's own preview shape (it
                # shows the base shape once the feature recomputes,
                # coincident with the Pocket) both land here as
                # plane picks. Neither is a user plane pick — ignore
                # them silently, so the status the real pick set
                # survives.
                if self._same_obj(target, self.feature):
                    return
                if sub == "" and self._same_obj(target, self._original):
                    return
                # Burst guard (set when a feature pick auto-arms
                # this row): the same click's late notification
                # carries the identical (target, sub) — ignore it
                # for 1.5 s so it does not count as the plane
                # pick; a deliberate re-click is later. The
                # delivery is NOT within milliseconds: GUI run 2
                # (P10c) showed the echo arriving 0.44 s after
                # the feature pick — past the original 0.35 s
                # window — because time.sleep() does not pump the
                # event loop, so the queued notification is only
                # delivered at the next qWait/updateGui. 1.5 s
                # covers the observed 0.44 s echo with margin;
                # a deliberate same-face re-click inside the
                # window is swallowed once and works on retry.
                try:
                    sup = getattr(self, "_suppress_plane_pick",
                                  None)
                    if sup is not None:
                        import time as _time
                        if (target.Name == sup[0] and sub == sup[1]
                                and _time.monotonic() - sup[2] < 1.5):
                            return
                except Exception:
                    pass
                if target.isDerivedFrom("Sketcher::SketchObject"):
                    self.status_label.setText(
                        "Pick a flat face of the solid for the "
                        "mirror plane — a sketch is not a plane. "
                        "Origin and datum planes are in the list "
                        "below.")
                    return
                if target.isDerivedFrom("App::Line"):
                    self.status_label.setText(
                        "Pick a plane for the mirror — not an axis.")
                    return
                if (target.isDerivedFrom("App::Plane")
                        or getattr(target, "TypeId", "")
                        == "PartDesign::Plane"):
                    if self._try_plane_pick(target, sub):
                        self._after_pick_change()
                    return
                if sub.startswith("Face"):
                    if self._try_plane_pick(target, sub):
                        self._after_pick_change()
                    return
                if sub.startswith("Edge"):
                    self.status_label.setText(
                        "Pick a flat face or a plane for the mirror "
                        "— not an edge.")
                    return
                if sub == "" and target.isDerivedFrom(
                        "Part::Feature"):
                    self.status_label.setText(
                        "Click a flat face of the solid for the "
                        "mirror plane — not the whole solid.")
                    return
                self.status_label.setText(
                    "Pick a flat face, an origin plane, or a datum "
                    "plane for the mirror plane.")
                return
            # Feature row (also the default when no row is armed).
            if target.isDerivedFrom("Sketcher::SketchObject"):
                self.status_label.setText(
                    "Pick a feature of the solid — not a sketch.")
                return
            if target.isDerivedFrom("App::Line"):
                self.status_label.setText(
                    "Pick a feature of the solid — not an axis.")
                return
            if target.isDerivedFrom("App::Plane"):
                self.status_label.setText(
                    "Pick a feature of the solid — not a plane.")
                return
            if target.isDerivedFrom("Part::Feature"):
                if self._try_feature_pick(target, sub):
                    self._after_pick_change()
                    # Auto-arm the Mirror plane row: the next canvas
                    # click is the plane (Modern's flow: pick the
                    # feature, then it asks for the plane).
                    self._set_pick_row("plane")
                    # Burst guard: one canvas click delivers several
                    # pick notifications (press + release, plus the
                    # mirror's own coincident face once it
                    # recomputes), and the late ones arrive AFTER
                    # this row switch — the same (target, sub)
                    # would then count as the plane pick, so the
                    # row would leave "Select" without a
                    # deliberate plane pick. Suppress that one
                    # identical pick for 1.5 s (GUI run 2 showed
                    # the echo at +0.44 s — the original 0.35 s
                    # window was too short; a deliberate re-click
                    # on the same face is later).
                    try:
                        import time as _time
                        self._suppress_plane_pick = (
                            target.Name, sub, _time.monotonic())
                    except Exception:
                        self._suppress_plane_pick = None
                return
            self.status_label.setText(
                "Pick a feature in %s." % self.body.Label)

        def _on_canvas_unpick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            if self._current_pick_row == "plane":
                if (self._plane is not None
                        and self._same_obj(target, self._plane[0])
                        and sub == self._plane[1]):
                    self._plane = None
                    self._sync_feature()
                    self._update_plane_button()
                    self._update_ok_button()
                    self._refresh_status()
                return
            if (self._original is not None
                    and self._same_obj(target, self._original)):
                self._original = None
                self._sync_feature()
                self._sync_region_selection()
                self._update_profile_button()
                self._update_ok_button()
                self._refresh_status()

        # -- feature sync --------------------------------------------------
        def _resolved_operation(self):
            """("Mirror", False) — a mirror replicates a feature;
            it is not a Cut, so the preview is the solid colour,
            not red (the Pattern precedent — even though mirroring
            a cut feature removes material, the volume label says
            so)."""
            return ("Mirror", False)

        def _mirror_delta(self):
            """Signed volume change (mirror - base) in mm^3 for the
            current picks, or None when there is no base, no
            original/plane, or the mirror does not build (see
            ``mirror_delta_volume`` — the build test is geometric,
            not validity: a mirror whose copy falls outside the
            solid stays valid with the base shape)."""
            base = self._base()
            if base is None:
                return None
            if self._original is None or self._plane is None:
                return None
            return mirror_delta_volume(self.feature, base)

        def _write_plane(self):
            """Write the mirror-plane link to the feature."""
            if self.feature is None:
                return
            try:
                if self._plane is None:
                    self.feature.MirrorPlane = None
                else:
                    self.feature.MirrorPlane = (
                        self._plane[0], [self._plane[1]])
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the mirror plane: %s" % exc)

        def _sync_feature(self):
            """Make the feature object match the panel's input.

            Always a Mirrored — the panel's picks ARE the
            feature's params, so there is no feature replacement
            here. With no original yet there is nothing to
            compute: write the links and return WITHOUT
            recomputing, so a mirror with no Originals does not
            log a spurious error — and its stale shape is never
            shown as a preview. With an original but no plane
            yet, the recompute is NOT safe either (probe §5: a
            Mirrored with Originals but no plane goes Invalid
            with a null shape and logs "No mirror plane reference
            specified") — so that case also returns without
            recomputing. Only with both picks does the recompute
            run and the preview show the mirrored copy.
            """
            if self.feature is None:
                return
            if self._original is None or self._plane is None:
                self._clear_apply_error()
                try:
                    self.feature.Originals = (
                        [self._original]
                        if self._original is not None else [])
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not set the mirror originals: %s" % exc)
                try:
                    self._write_plane()
                except Exception:
                    pass
                self._apply_preview_color()
                return
            self._apply_params()
            self._apply_preview_color()
            if self.recompute_check.isChecked():
                try:
                    self.doc.recompute()
                except Exception:
                    pass

        def _apply_params(self):
            if self.feature is None:
                return
            self._clear_apply_error()
            try:
                self.feature.Originals = (
                    [self._original]
                    if self._original is not None else [])
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the mirror originals: %s" % exc)
                return
            self._write_plane()
            if self._apply_error is not None:
                return

        def _is_valid(self):
            if self._base() is None:
                return False
            if self._original is None:
                return False
            if self._plane is None:
                return False
            # The headline check: the mirror must build AND change
            # the solid. Read the GEOMETRIC result, never the
            # feature's validity alone — a mirror whose copy falls
            # outside the solid stays valid with the BASE shape
            # still attached (probes p10c_probe §3/§8), so a
            # validity read would let OK commit a mirror that did
            # nothing. Gated on live preview: with recompute off
            # the geometry is stale, so OK stays usable and
            # accept() recomputes and refuses (the P2 precedent)
            # — never a silent failure either way.
            if self.recompute_check.isChecked():
                try:
                    if self.feature is None:
                        return False
                    if not self.feature.isValid():
                        return False
                except Exception:
                    return False
                try:
                    delta = self._mirror_delta()
                    if delta is None:
                        return False
                    base_vol = self._base_volume()
                    tol = 1e-6 * max(1.0, abs(base_vol or 0.0))
                    if abs(delta) <= tol:
                        return False
                except Exception:
                    return False
            return True

        def _build_failure_reason(self):
            """(builds, reason): the accept-time geometric check.
            ``builds`` False with the reason the panel reports
            inline when the mirror did not build (or built to
            nothing) — the recompute-off backstop, where the
            live-preview check in ``_is_valid`` could not run."""
            try:
                if self.feature is None or not self.feature.isValid():
                    return (False,
                            "The mirror cannot be built with these "
                            "settings — try a different feature or "
                            "plane.")
            except Exception:
                return (False,
                        "The mirror cannot be built with these "
                        "settings — try a different feature or "
                        "plane.")
            try:
                delta = self._mirror_delta()
            except Exception:
                delta = None
            if delta is None:
                return (False,
                        "The mirror cannot be built with these "
                        "settings — try a different feature or "
                        "plane.")
            try:
                base_vol = self._base_volume()
                tol = 1e-6 * max(1.0, abs(base_vol or 0.0))
            except Exception:
                tol = 1e-6
            if abs(delta) <= tol:
                return (False,
                        "The mirrored copy adds nothing — it falls "
                        "outside the solid (or coincides with the "
                        "original). Change the feature or the plane.")
            return (True, "")

        def _refresh_status(self):
            # Piece 9: no profile sketch here (feature + plane
            # only), so the broken-profile early return is a no-op —
            # kept for the shared shape (a future profiled panel
            # inherits it).
            if self._refresh_status_broken():
                return
            # F4 (D6): a commit-path write failed loudly — the status
            # shows the failure instead of the stale normal status.
            if self._refresh_status_apply_error():
                return
            self.operation_label.setText(
                "Operation: Mirror (replicates the picked feature "
                "across the plane)")
            self.selection_label.setText(self._selection_text())
            base = self._base()
            if base is None:
                msgs = ["No solid to mirror yet — extrude a solid "
                        "first; there is no feature to mirror."]
            elif self._original is None:
                msgs = ["Pick a feature in the canvas — the dialog "
                        "waits here until you do."]
            elif self._plane is None:
                msgs = ["Pick a mirror plane — a flat face in the "
                        "canvas, or an origin or datum plane from "
                        "the list below."]
            elif not self.recompute_check.isChecked():
                msgs = ["Live preview is off — the mirror is not "
                        "checked until OK; the preview shows the "
                        "last recompute."]
            else:
                delta = self._mirror_delta()
                if delta is None:
                    msgs = ["The mirror cannot be built with these "
                            "settings — try a different feature or "
                            "plane."]
                elif abs(delta) <= 1e-6 * max(
                        1.0, abs(self._base_volume() or 0.0)):
                    msgs = ["The mirrored copy adds nothing — it "
                            "falls outside the solid (or coincides "
                            "with the original). Change the feature "
                            "or the plane."]
                else:
                    if delta < 0:
                        change = "removes %.1f mm³" % (-delta)
                    else:
                        change = "adds %.1f mm³" % delta
                    msgs = ["Mirror · %s — %s — pick a different "
                            "feature or plane to change it; the "
                            "preview updates as you pick."
                            % (self._plane_label(self._plane), change)]
            self.status_label.setText(" ".join(msgs))
            vol = pad_volume(self.feature) if self.feature is not None else None
            if base is None:
                self.volume_label.setText(
                    "Volume: — (no solid to mirror yet)")
            elif self._original is None or self._plane is None:
                self.volume_label.setText("Volume: —")
            elif not self.recompute_check.isChecked():
                if vol is not None:
                    self.volume_label.setText(
                        "Volume: %.1f mm³ (stale — live preview off)"
                        % vol)
                else:
                    self.volume_label.setText(
                        "Volume: — (live preview off)")
            else:
                delta = self._mirror_delta()
                if delta is None:
                    self.volume_label.setText(
                        "Volume: — (mirror cannot be built with "
                        "these settings)")
                elif abs(delta) <= 1e-6 * max(
                        1.0, abs(self._base_volume() or 0.0)):
                    self.volume_label.setText(
                        "Volume: — (the mirrored copy adds nothing)")
                elif vol is not None:
                    if delta < 0:
                        change = "removes %.1f mm³" % (-delta)
                    else:
                        change = "adds %.1f mm³" % delta
                    self.volume_label.setText(
                        "Volume: %.1f mm³ (%s)"
                        % (vol, change))
                else:
                    self.volume_label.setText(
                        "Volume: — (mirror cannot be built with "
                        "these settings)")
            self._update_profile_button()
            self._update_plane_button()
            self._update_ok_button()

        def accept(self):
            """OK, with the refusal reason said inline — and the Tip
            advanced to the mirror before the base commit.

            The base accept() recomputes and refuses when the
            feature is invalid (the recompute-off backstop — with
            live preview off, validity is stale, so OK stays usable
            and accept() is what catches a bad mirror). But a
            mirror whose copy adds nothing stays VALID (probes
            p10c_probe §3/§8), so the base backstop cannot catch
            it — the check here runs FIRST, geometrically: sync +
            recompute, then refuse with the reason inline when the
            mirror did not build (or built to nothing). Only then
            is ``body.Tip`` set to the mirror (probe §2: safe once
            the mirror is valid — BaseFeature stays the original
            across recomputes — and Cancel aborts the transaction,
            which restores the Tip). If the base commit then
            refuses, the Tip is restored.
            """
            if (self._original is not None
                    and self._plane is not None):
                try:
                    self._sync_feature()
                except Exception:
                    pass
                try:
                    self.doc.recompute()
                except Exception:
                    pass
                try:
                    builds, reason = self._build_failure_reason()
                except Exception:
                    builds, reason = True, ""
                if not builds:
                    try:
                        self.status_label.setText(reason)
                    except Exception:
                        pass
                    return False
                try:
                    self.body.Tip = self.feature
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not make the new feature the Tip of "
                        "Body “%s”: %s"
                        % (self.body.Label, exc))
                    return False
            ret = super().accept()
            if not ret:
                try:
                    if self._base_obj is not None:
                        self.body.Tip = self._base_obj
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not restore the Tip to %s after the "
                        "refused OK: %s" % (self._base_obj.Label, exc))
            return ret

        def reject(self):
            """Cancel: the base abort may not remove the feature.

            The timeline strip's 500 ms poll opens+commits its own
            "Tip forward" transaction while this panel's
            transaction is open; FreeCAD then treats the panel's
            transaction as committed (probe p10b_probe_txn: an
            inner open+commit makes a later outer abort a no-op),
            so the base abortTransaction removes nothing and the
            mirror would leak. Verify the feature is gone after
            the base reject and remove it explicitly when it
            survived, restoring the Tip to the base solid. (The
            already-torn-down / sketch-leave paths keep the
            feature deliberately — never remove there.)
            """
            torn_down = bool(getattr(self, "_torn_down", False))
            leaving = bool(getattr(self, "_leaving_for_sketch", False))
            ret = super().reject()
            if torn_down or leaving:
                return ret
            try:
                feat = self.feature
                if (feat is not None
                        and self.doc.getObject(feat.Name) is not None):
                    self.doc.removeObject(feat.Name)
                    try:
                        if self._base_obj is not None:
                            self.body.Tip = self._base_obj
                    except Exception:
                        pass
                    try:
                        self.doc.recompute()
                    except Exception:
                        pass
            except Exception:
                pass
            return ret

        def _snapshot_params(self):
            try:
                plane = None
                if self._plane is not None:
                    plane = [self._plane[0].Name,
                             self._plane[1]]
            except Exception:
                plane = None
            return {
                "original": (self._original.Name
                             if self._original is not None else None),
                "plane": plane,
            }

        def _restore_params(self, params):
            try:
                orig_name = params.get("original")
                self._original = (self.doc.getObject(orig_name)
                                  if orig_name else None)
            except Exception:
                self._original = None
            try:
                plane = params.get("plane")
                if plane:
                    obj = self.doc.getObject(plane[0])
                    self._plane = (
                        (obj, plane[1]) if obj is not None
                        else None)
                else:
                    self._plane = None
            except Exception:
                self._plane = None
            try:
                self._refresh_plane_combo()
            except Exception:
                pass


    class GuidedLoftPanel(GuidedPanelBase):
        """Python TaskDialog driving PartDesign::AdditiveLoft (Piece 10d).

        The fourth of the Piece 10 second wave (Shell / Pattern /
        Mirror / Loft / Sweep, one per piece, same shell). ONE panel,
        no mode switch: a loft has no numeric parameters in v1 (only
        Profile / Sections / Ruled / Closed, and Ruled and Closed are
        pinned to their stock defaults — probes show Ruled changes
        nothing on the measured cases).

        Behaviour:

        * The dialog opens EMPTY: Profiles "Select", OK GREYED until
          the input is valid. It never errors on incomplete input —
          it waits (recording §4 C-5). The profiles are picked INSIDE
          the panel, in the canvas (recording C-3): clicks accumulate
          in pick order — profile 1, profile 2, ... — or from the
          tree. At least TWO profiles are required before OK enables.
        * Profile rule (the piece's central stock finding): a Loft
          profiles the WHOLE sketch. Region subs are NOT honored by
          stock (probe5 §2: ``(sk, ["InternalFace1"])`` on a
          2-region sketch lofts 2 solids, 1151.5 mm³, not the
          583.33 mm³ of the one region), and the wire-count check
          reads the whole sketch ('Sections need to have the same
          amount of wires or vertices as the base section' — probe3
          §1–§5), so the P3 region picker does NOT apply to Loft:
          a canvas region click picks the whole sketch, and a
          sketch with anything but exactly one closed region is
          refused inline. A stray open line breaks a profile even
          via ``InternalFace1`` (probe4 §3); construction geometry
          is ignored (probe5 §3/§4). Cross-Body sketches are refused
          inline (no ShapeBinder offer in v1 — recorded follow-up).
          Face profiles are stock-proven (probe §7) but NOT offered
          in v1 — they need a pick-mode switch (recorded follow-up).
        * Live preview from the second profile (the loft solid shown
          as profiles are added); the preview is the SOLID colour (a
          loft blends profiles into a solid — it is not a Cut — so
          no red, the Pattern/Mirror precedent). The solid is hidden
          while picking (the P1/P2 profile-row pattern — a solid
          face would win the pick over a sketch region at the same
          screen point).
        * THE headline check is GEOMETRIC, not validity: a loft
          whose profiles are coplanar, or on perpendicular planes,
          stays VALID with volume exactly 0.0 (probes §4c/§6), so
          the panel reads the volume delta (``loft_delta_volume``)
          and greys OK with the reason inline ("the loft adds
          nothing"). A loft with only a Profile goes Invalid (probe
          §2), so the panel never recomputes until TWO profiles are
          picked; a cleared loft recomputed goes Invalid with the
          STALE shape still attached (probe2 §7/§8), so the panel
          never recomputes below two profiles either (the shared
          stale-preview wart: the last good shape stays displayed
          until the next pick; the panel text is the source of
          truth). With live preview off the check is stale, so OK
          stays usable and ``accept()`` recomputes and refuses with
          the reason inline (the P2 precedent) — never a silent
          failure either way. An invalid loft reports the stock
          status string inline when it has one ('BRep_API: command
          not done', 'Sections need to have the same amount of
          wires...').
        * Tip handling (probes §1/§6): ``body.addObject`` DOES
          advance the Tip for an AdditiveLoft (unlike a Transformed
          feature), so ``BaseFeature`` is set at creation — the
          previous Tip, or None for a first-feature loft in an
          empty body — and the panel caches it at open. A first
          feature loft is the normal case: no base solid is needed,
          and the headline check reads the loft's own volume.
        * No profile section, no region list, no gap section: a Loft
          picks whole sketches, not regions. The panel never leaves
          for sketch edit (no "New sketch" inline in v1 — recorded
          follow-up; the Piece 5 snapshot carries the profile list
          anyway, and the kind-map entry "loft" exists).
        * Timeline Edit falls back to the stock panel (no
          ``_GUIDED_EDIT_KIND`` entry — the P10a Shell precedent).
        """

        def __init__(self, doc, body, feature):
            super().__init__(doc, body, feature)
            self._command_name = "Modern Loft"
            self._panel_kind = "loft"
            self._feature_kind = feature.TypeId
            # Shared-base profile state (no single profile sketch is
            # ever picked — the panel holds a LIST of profiles — but
            # the base helpers read these, so keep them None/[]).
            self.sketch = None
            self._subs = []
            self._edit_sketch = None  # no sketch edit from this panel
            # The profiles, in pick order: [(sketch, subname-string)].
            # Every entry is a whole sketch (sub "" — region subs are
            # not honored by stock, see the class docstring).
            self._profiles = []
            # The base solid, cached at open: the loft's BaseFeature
            # is already set at creation (``body.addObject`` advances
            # the Tip for an AdditiveLoft — probes §1/§6 — so the
            # previous Tip is the BaseFeature), or None for a
            # first-feature loft in an empty body, which is the normal
            # case and needs no base at all.
            try:
                self._base_obj = feature.BaseFeature
            except Exception:
                self._base_obj = None
            # Pick row (architect SF-3): profiles are picked ON
            # sketches, so the solid stays HIDDEN for the row (a
            # solid face would win the pick over a sketch region at
            # the same screen point — measured Dec 5, P6b).
            self._register_pick_row("profiles", hide_solid=True)
            self._build_form()
            self._set_pick_row("profiles")
            self._update_ok_button()
            self._refresh_status()
            try:
                self.feature.ViewObject.showPreview(True)
            except Exception:
                pass
            self._apply_pick_visibility()

        # -- base solid -------------------------------------------------
        def _base(self):
            """The feature whose solid the loft builds onto (the Body
            Tip before this loft), cached at open (see __init__); the
            loft's own BaseFeature is already set at creation, so the
            live property agrees — the cache only guards against a
            link-clearing quirk (the Fillet/Chamfer precedent). None
            for a first-feature loft in an empty body."""
            if self._base_obj is not None:
                return self._base_obj
            try:
                return self.feature.BaseFeature
            except Exception:
                return None

        def _base_shape(self):
            base = self._base()
            if base is None:
                return None
            try:
                shape = base.Shape
            except Exception:
                return None
            if shape is None or shape.isNull():
                return None
            return shape

        def _base_volume(self):
            shape = self._base_shape()
            if shape is None:
                return None
            try:
                return float(shape.Volume)
            except Exception:
                return None

        # -- form -------------------------------------------------------
        def _build_form(self):
            form = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(form)

            title = QtWidgets.QLabel("<b>Modern Loft</b>")
            layout.addWidget(title)

            # Target Body (architect SF-5): the panel shows which Body
            # it targeted — and offers the picker below (Piece 8)
            # when several Bodies exist and none is active.
            self.body_label = QtWidgets.QLabel(
                "Body: %s" % self.body.Label)
            layout.addWidget(self.body_label)
            # Piece 8: the Body picker row (shown only when the
            # target is ambiguous — several Bodies, none active).
            layout.addWidget(self._create_body_picker_section())

            self.status_label = QtWidgets.QLabel()
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # Profiles row — Modern: "Select" until picked. Clicks
            # accumulate in pick order; at least two profiles make
            # the loft.
            layout.addWidget(QtWidgets.QLabel(
                "Profiles (two or more, in pick order):"))
            pick_row = QtWidgets.QHBoxLayout()
            self.profiles_btn = QtWidgets.QPushButton("Select")
            # The shared base calls this widget profile_btn (see
            # _update_profile_button, overridden below) — keep the
            # alias so no base helper ever sees a missing attribute.
            self.profile_btn = self.profiles_btn
            self.profiles_btn.setToolTip(
                "Click a sketch region in the canvas — or click a "
                "sketch in the tree — to add it as a loft profile. "
                "A loft profiles the whole sketch: the sketch needs "
                "exactly one closed region.")
            self.profiles_btn.clicked.connect(self._on_profiles_button)
            pick_row.addWidget(self.profiles_btn, 1)
            self.profiles_clear_btn = QtWidgets.QPushButton("Clear")
            self.profiles_clear_btn.setToolTip(
                "Clear all the loft profiles.")
            self.profiles_clear_btn.clicked.connect(
                self._on_clear_profiles)
            pick_row.addWidget(self.profiles_clear_btn)
            layout.addLayout(pick_row)
            # The shared snapshot code reads operation_combo, and the
            # shared profile helpers read clear_btn — keep the alias
            # so no base helper ever sees a missing attribute.
            self.clear_btn = self.profiles_clear_btn

            # Selection readout — what is picked, in order.
            self.selection_label = QtWidgets.QLabel()
            self.selection_label.setWordWrap(True)
            layout.addWidget(self.selection_label)

            # Operation row — a Loft is always a loft; the combo
            # exists (disabled, single entry) so the shared snapshot
            # code, which reads operation_combo, keeps working.
            op_row = QtWidgets.QHBoxLayout()
            op_row.addWidget(QtWidgets.QLabel("Operation:"))
            self.operation_combo = QtWidgets.QComboBox()
            self.operation_combo.addItems(["Loft"])
            self.operation_combo.setEnabled(False)
            op_row.addWidget(self.operation_combo, 1)
            layout.addLayout(op_row)
            self.operation_label = QtWidgets.QLabel()
            self.operation_label.setWordWrap(True)
            layout.addWidget(self.operation_label)

            self.recompute_check = QtWidgets.QCheckBox(
                "Recompute on change (live preview)")
            self.recompute_check.setChecked(True)
            self.recompute_check.setToolTip(
                "When off, parameter edits do nothing visible until "
                "OK — the stock panel goes dead the same way (S13).")
            self.recompute_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.recompute_check)

            self.volume_label = QtWidgets.QLabel()
            layout.addWidget(self.volume_label)

            layout.addStretch(1)

            self.form = form

        # -- selection text / buttons -----------------------------------
        def _selection_text(self):
            if not self._profiles:
                return "Profiles: —"
            parts = []
            for i, (obj, _sub) in enumerate(self._profiles):
                try:
                    regions = sketch_regions(obj)
                    area = regions[0][1] if regions else None
                except Exception:
                    area = None
                try:
                    label = obj.Label
                except Exception:
                    label = "?"
                if area is not None:
                    parts.append("%d. %s (%.1f mm²)"
                                 % (i + 1, label, area))
                else:
                    parts.append("%d. %s" % (i + 1, label))
            return " · ".join(parts)

        def _update_profile_button(self):
            """The profiles button follows the selection (the shared
            base's version is profile/sketch shaped, so this panel
            overrides it — no region list or gap section exists
            here, and the shared refresh helpers guard on the
            missing widgets)."""
            if not self._profiles:
                self.profiles_btn.setText("Select")
            else:
                self.profiles_btn.setText(
                    "%d profile%s" % (len(self._profiles),
                                      "s" if len(self._profiles) != 1
                                      else ""))
            self.profiles_clear_btn.setEnabled(bool(self._profiles))

        def _same_obj(self, a, b):
            """True when ``a`` and ``b`` are the same document
            object. FreeCAD returns a fresh Python wrapper per
            fetch, so ``is`` / ``==`` on the wrappers is False for
            the same object (P8) — compare by Name."""
            if a is None or b is None:
                return False
            try:
                return a.Name == b.Name
            except Exception:
                return False

        def _sync_region_selection(self):
            """Mirror the panel's profile sketches into the 3D view,
            so the picked profiles highlight exactly like canvas
            clicks (and Clear clears the highlight). The observer
            echo is suppressed with ``_applying`` — the pick handlers
            return early on it. (The base version mirrors a single
            sketch profile; this panel holds a list, so it is
            overridden.)"""
            if Gui is None:
                return
            self._applying = True
            try:
                try:
                    Gui.Selection.clearSelection()
                except Exception:
                    pass
                for obj, _sub in self._profiles:
                    try:
                        Gui.Selection.addSelection(obj)
                    except Exception:
                        pass
            finally:
                self._applying = False

        # -- pick-row buttons --------------------------------------------
        def _on_profiles_button(self):
            self._set_pick_row("profiles")
            self.status_label.setText(
                "Click a sketch region in the canvas — or click a "
                "sketch in the tree — to add it as a loft profile.")

        def _on_clear_profiles(self):
            if not self._profiles:
                return
            self._profiles = []
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _clear_input_for_body_change(self):
            """Piece 8: the picked profiles belonged to the old
            Body — drop them with the profile (the feature re-syncs
            empty in _retarget_body)."""
            super()._clear_input_for_body_change()
            self._profiles = []
            try:
                self._update_ok_button()
            except Exception:
                pass

        # -- picks ---------------------------------------------------------
        def _after_pick_change(self):
            """Sync + status after the selection changed. No param
            field takes focus here (a loft has no numeric params) —
            the counted flow is open, pick, pick, OK."""
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _try_profile_pick(self, target, sub):
            """Apply a profile pick; True when the list changed.

            Any sketch in this Body with exactly one closed region
            and no open (non-construction) geometry is a profile —
            a canvas region click (``InternalFaceN``) or a tree
            click (sub ``""``) both name the WHOLE sketch, since a
            region sub does not restrict a loft (probe5 §2). A
            sketch already in the list is a no-op (and sets no
            message — a late burst echo of the same click must not
            overwrite the status the real pick set, P10b/P10c). A
            sketch failing the rule is refused inline with the
            reason (``loft_profile_reason``).
            """
            if not target.isDerivedFrom("Sketcher::SketchObject"):
                return False
            for obj, _s in self._profiles:
                if self._same_obj(obj, target):
                    return False  # already a profile
            reason = loft_profile_reason(self.body, target)
            if reason is not None:
                self.status_label.setText(reason)
                return False
            self._profiles.append((target, ""))
            return True

        def _on_canvas_pick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            # Silently ignore picks on the panel's own loft: once it
            # recomputes, its preview face is coincident with the
            # base/profile geometry and a late notification of the
            # click can land on it (the P10b burst) — it is not a
            # profile pick and must not overwrite the status the
            # real pick set.
            if self._same_obj(target, self.feature):
                return
            if target.isDerivedFrom("Sketcher::SketchObject"):
                if sub.startswith("Edge") or sub.startswith("Vertex"):
                    self.status_label.setText(
                        "Click inside the sketch region — not on its "
                        "edge — to pick it as a loft profile.")
                    return
                if self._try_profile_pick(target, sub):
                    self._after_pick_change()
                return
            if (target.isDerivedFrom("App::Plane")
                    or getattr(target, "TypeId", "")
                    == "PartDesign::Plane"):
                self.status_label.setText(
                    "Pick a sketch as a loft profile — not a plane.")
                return
            if target.isDerivedFrom("App::Line"):
                self.status_label.setText(
                    "Pick a sketch as a loft profile — not an axis.")
                return
            if sub.startswith("Face"):
                self.status_label.setText(
                    "Face profiles are not in this panel yet — pick "
                    "a sketch (a face loft is stock-proven, recorded "
                    "as a follow-up).")
                return
            if sub.startswith("Edge"):
                self.status_label.setText(
                    "Pick a sketch as a loft profile — not a model "
                    "edge.")
                return
            if sub == "" and target.isDerivedFrom("Part::Feature"):
                self.status_label.setText(
                    "Pick a sketch as a loft profile — click a "
                    "sketch in the canvas or the tree.")
                return
            self.status_label.setText(
                "Pick a sketch in %s as a loft profile."
                % self.body.Label)

        def _on_canvas_unpick(self, target, sub):
            if self._applying or self._closed:
                return
            if not target.isDerivedFrom("Sketcher::SketchObject"):
                return
            before = len(self._profiles)
            self._profiles = [(o, s) for (o, s) in self._profiles
                              if not self._same_obj(o, target)]
            if len(self._profiles) != before:
                self._after_pick_change()

        # -- feature sync --------------------------------------------------
        def _resolved_operation(self):
            """("Loft", False) — a loft blends profiles into a solid;
            it is not a Cut, so the preview is the solid colour,
            not red (the Pattern/Mirror precedent)."""
            return ("Loft", False)

        def _loft_delta(self):
            """Signed volume change (loft - base) in mm^3 for the
            current profiles, or the loft's own volume when there is
            no base (a first-feature loft), or None when there are
            fewer than two profiles or the loft does not build (see
            ``loft_delta_volume`` — the build test is geometric,
            not validity: a loft whose profiles are coplanar stays
            valid with volume exactly 0.0)."""
            if len(self._profiles) < 2:
                return None
            return loft_delta_volume(self.feature, self._base())

        def _sync_feature(self):
            """Make the feature object match the panel's input.

            Always an AdditiveLoft — the panel's picks ARE the
            feature's params, so there is no feature replacement
            here. With fewer than two profiles there is nothing to
            compute: write the links and return WITHOUT recomputing,
            so a loft with only a Profile does not go Invalid (probe
            §2) and a cleared loft does not go Invalid with a stale
            shape (probe2 §7/§8) — its last good shape stays
            displayed until the next pick (the shared stale-preview
            wart; the panel text is the source of truth). Only with
            two or more profiles does the recompute run and the
            preview show the loft solid.
            """
            if self.feature is None:
                return
            self._clear_apply_error()
            # Restore BaseFeature if stock ever cleared it (the
            # Fillet/Chamfer precedent: clearing a link can clear
            # BaseFeature — the panel caches the base at open).
            try:
                if (self._base_obj is not None
                        and self.feature.BaseFeature is None):
                    self.feature.BaseFeature = self._base_obj
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not restore the base solid link: %s" % exc)
            if len(self._profiles) < 2:
                try:
                    if self._profiles:
                        obj, sub = self._profiles[0]
                        self.feature.Profile = (obj, [sub])
                    else:
                        self.feature.Profile = None
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not set the loft profile: %s" % exc)
                    return
                try:
                    self.feature.Sections = []
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not clear the loft sections: %s" % exc)
                    return
                self._apply_preview_color()
                return
            self._apply_params()
            self._apply_preview_color()
            if self.recompute_check.isChecked():
                try:
                    self.doc.recompute()
                except Exception:
                    pass

        def _apply_params(self):
            if self.feature is None:
                return
            self._clear_apply_error()
            try:
                obj, sub = self._profiles[0]
                self.feature.Profile = (obj, [sub])
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the loft profile: %s" % exc)
                return
            try:
                self.feature.Sections = [
                    (o, [s]) for (o, s) in self._profiles[1:]]
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the loft sections (%d): %s"
                    % (len(self._profiles) - 1, exc))

        def _is_valid(self):
            if len(self._profiles) < 2:
                return False
            # The headline check: the loft must build AND change the
            # volume. Read the GEOMETRIC result, never the feature's
            # validity alone — a loft whose profiles are coplanar (or
            # on perpendicular planes) stays valid with volume
            # exactly 0.0 (probes §4c/§6), so a validity read would
            # let OK commit a loft that built nothing. Gated on live
            # preview: with recompute off the geometry is stale, so
            # OK stays usable and accept() recomputes and refuses
            # (the P2 precedent) — never a silent failure either way.
            if self.recompute_check.isChecked():
                try:
                    if self.feature is None:
                        return False
                    if not self.feature.isValid():
                        return False
                except Exception:
                    return False
                try:
                    delta = self._loft_delta()
                    if delta is None:
                        return False
                    base_vol = self._base_volume()
                    tol = 1e-6 * max(1.0, abs(base_vol or 0.0))
                    if abs(delta) <= tol:
                        return False
                except Exception:
                    return False
            return True

        def _build_failure_reason(self):
            """(builds, reason): the accept-time geometric check.
            ``builds`` False with the reason the panel reports
            inline when the loft did not build (or built to
            nothing) — the recompute-off backstop, where the
            live-preview check in ``_is_valid`` could not run."""
            try:
                if self.feature is None or not self.feature.isValid():
                    status = ""
                    try:
                        status = self.feature.getStatusString()
                    except Exception:
                        status = ""
                    if status and status != "Valid":
                        return (False,
                                "The loft cannot be built with these "
                                "profiles — %s." % status)
                    return (False,
                            "The loft cannot be built with these "
                            "profiles — try different sketches.")
            except Exception:
                return (False,
                        "The loft cannot be built with these "
                        "profiles — try different sketches.")
            try:
                delta = self._loft_delta()
            except Exception:
                delta = None
            if delta is None:
                return (False,
                        "The loft cannot be built with these "
                        "profiles — try different sketches.")
            try:
                base_vol = self._base_volume()
                tol = 1e-6 * max(1.0, abs(base_vol or 0.0))
            except Exception:
                tol = 1e-6
            if abs(delta) <= tol:
                return (False,
                        "The loft adds nothing — the profiles produce "
                        "no volume (they may be coplanar, or on "
                        "perpendicular planes). Pick different "
                        "profiles.")
            return (True, "")

        def _refresh_status(self):
            # Piece 9: no single profile sketch here (a list of
            # profiles instead), so the broken-profile early return
            # is a no-op — kept for the shared shape (a future
            # profiled panel inherits it).
            if self._refresh_status_broken():
                return
            # F4 (D6): a commit-path write failed loudly — the status
            # shows the failure instead of the stale normal status.
            if self._refresh_status_apply_error():
                return
            self.operation_label.setText(
                "Operation: Loft (blends the picked profiles into "
                "one solid)")
            self.selection_label.setText(self._selection_text())
            n = len(self._profiles)
            if n == 0:
                msgs = ["Pick a profile in the canvas — two or more "
                        "sketches make the loft. Click a sketch "
                        "region, or click a sketch in the tree."]
            elif n == 1:
                msgs = ["Pick a second profile — one more sketch "
                        "makes the loft."]
            elif not self.recompute_check.isChecked():
                msgs = ["Live preview is off — the loft is not "
                        "checked until OK; the preview shows the "
                        "last recompute."]
            else:
                delta = self._loft_delta()
                if delta is None:
                    _builds, reason = self._build_failure_reason()
                    msgs = [reason]
                elif abs(delta) <= 1e-6 * max(
                        1.0, abs(self._base_volume() or 0.0)):
                    msgs = ["The loft adds nothing — the profiles "
                            "produce no volume (they may be coplanar, "
                            "or on perpendicular planes). Pick "
                            "different profiles."]
                else:
                    if self._base() is None:
                        change = "Volume %.1f mm³" % delta
                    elif delta < 0:
                        change = "removes %.1f mm³" % (-delta)
                    else:
                        change = "adds %.1f mm³" % delta
                    msgs = ["Loft · %s — pick another profile to "
                            "change it; the preview updates as you "
                            "pick." % change]
            self.status_label.setText(" ".join(msgs))
            vol = (pad_volume(self.feature)
                   if self.feature is not None else None)
            if n < 2:
                self.volume_label.setText("Volume: —")
            elif not self.recompute_check.isChecked():
                if vol is not None:
                    self.volume_label.setText(
                        "Volume: %.1f mm³ (stale — live preview off)"
                        % vol)
                else:
                    self.volume_label.setText(
                        "Volume: — (live preview off)")
            else:
                delta = self._loft_delta()
                if delta is None:
                    self.volume_label.setText(
                        "Volume: — (loft cannot be built with these "
                        "profiles)")
                elif abs(delta) <= 1e-6 * max(
                        1.0, abs(self._base_volume() or 0.0)):
                    self.volume_label.setText(
                        "Volume: — (the loft adds nothing)")
                elif vol is not None:
                    if self._base() is None:
                        change = ""
                    elif delta < 0:
                        change = " (removes %.1f mm³)" % (-delta)
                    else:
                        change = " (adds %.1f mm³)" % delta
                    self.volume_label.setText(
                        "Volume: %.1f mm³%s" % (vol, change))
                else:
                    self.volume_label.setText(
                        "Volume: — (loft cannot be built with these "
                        "profiles)")
            self._update_profile_button()
            self._update_ok_button()

        def accept(self):
            """OK, with the refusal reason said inline — and the Tip
            advanced to the loft before the base commit.

            The base accept() recomputes and refuses when the
            feature is invalid (the recompute-off backstop — with
            live preview off, validity is stale, so OK stays usable
            and accept() is what catches a bad loft). But a loft
            whose profiles produce no volume stays VALID (probes
            §4c/§6), so the base backstop cannot catch it — the
            check here runs FIRST, geometrically: sync + recompute,
            then refuse with the reason inline when the loft did not
            build (or built to nothing). Only then is ``body.Tip``
            set to the loft (safe once the loft is valid — and the
            Tip is already the loft, since ``body.addObject``
            advances it for an AdditiveLoft; Cancel aborts the
            transaction, which restores the Tip). If the base commit
            then refuses, the Tip is restored.
            """
            if len(self._profiles) >= 2:
                try:
                    self._sync_feature()
                except Exception:
                    pass
                try:
                    self.doc.recompute()
                except Exception:
                    pass
                try:
                    builds, reason = self._build_failure_reason()
                except Exception:
                    builds, reason = True, ""
                if not builds:
                    try:
                        self.status_label.setText(reason)
                    except Exception:
                        pass
                    return False
                try:
                    self.body.Tip = self.feature
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not make the new feature the Tip of "
                        "Body “%s”: %s"
                        % (self.body.Label, exc))
                    return False
            ret = super().accept()
            if not ret:
                try:
                    if self._base_obj is not None:
                        self.body.Tip = self._base_obj
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not restore the Tip to %s after the "
                        "refused OK: %s" % (self._base_obj.Label, exc))
            return ret

        def reject(self):
            """Cancel: the base abort may not remove the feature.

            The timeline strip's 500 ms poll opens+commits its own
            "Tip forward" transaction while this panel's
            transaction is open; FreeCAD then treats the panel's
            transaction as committed (probe p10b_probe_txn: an
            inner open+commit makes a later outer abort a no-op),
            so the base abortTransaction removes nothing and the
            loft would leak. Verify the feature is gone after
            the base reject and remove it explicitly when it
            survived, restoring the Tip to the base solid (or to
            None for a first-feature loft in an empty body). (The
            already-torn-down / sketch-leave paths keep the
            feature deliberately — never remove there.)
            """
            torn_down = bool(getattr(self, "_torn_down", False))
            leaving = bool(getattr(self, "_leaving_for_sketch", False))
            ret = super().reject()
            if torn_down or leaving:
                return ret
            try:
                feat = self.feature
                if (feat is not None
                        and self.doc.getObject(feat.Name) is not None):
                    self.doc.removeObject(feat.Name)
                    try:
                        if self._base_obj is not None:
                            self.body.Tip = self._base_obj
                        else:
                            self.body.Tip = None
                    except Exception:
                        pass
                    try:
                        self.doc.recompute()
                    except Exception:
                        pass
            except Exception:
                pass
            return ret

        def _snapshot_params(self):
            try:
                return {"profiles": [[o.Name, s]
                                     for (o, s) in self._profiles]}
            except Exception:
                return {"profiles": []}

        def _restore_params(self, params):
            profiles = []
            try:
                for name, sub in params.get("profiles") or []:
                    obj = self.doc.getObject(name)
                    if obj is not None:
                        profiles.append(
                            (obj, sub if isinstance(sub, str) else ""))
            except Exception:
                pass
            self._profiles = profiles


    class GuidedSweepPanel(GuidedPanelBase):
        """Python TaskDialog driving PartDesign::AdditivePipe (Piece 10e).

        The fifth of the Piece 10 second wave (Shell / Pattern /
        Mirror / Loft / Sweep, one per piece, same shell). ONE panel,
        no mode switch: a sweep has no numeric parameters in v1 (only
        Profile / Spine, and Mode / Transition are pinned to their
        stock defaults 'Standard' / 'Transformed' — probes show both
        build the same cylinder on the measured cases).

        Behaviour:

        * The dialog opens EMPTY: Profile "Select", Path "Select",
          OK GREYED until the input is valid. It never errors on
          incomplete input — it waits (recording §4 C-5). The
          profile and the path are picked INSIDE the panel, in the
          canvas (recording C-3): the profile first, then the path
          (the order shown in the panel — a profile pick auto-arms
          the Path row, the Mirror precedent). OK stays greyed until
          BOTH are picked.
        * Profile rule (the Loft finding, by analogy — probe §4):
          a Sweep profiles the WHOLE sketch. Region subs are NOT
          honored by stock (``(sk, ["InternalFace1"])`` on a
          2-region sketch sweeps 2 solids, 502.65 mm³, not the
          251.33 mm³ of the one region), so the P3 region picker
          does NOT apply to Sweep: a canvas region click picks the
          whole sketch, and a sketch with anything but exactly one
          closed region is refused inline. A stray open line breaks
          a profile even via ``InternalFace1`` (probe §6 — open
          profile goes Invalid, 'A fatal error occurred when making
          the pipe'). Cross-Body sketches are refused inline (no
          ShapeBinder offer in v1 — recorded follow-up). Face
          profiles are NOT offered in v1 (recorded follow-up).
        * Path rule (probe §11b): a Sweep path is ONE open edge.
          A multi-edge path sketch is refused inline — stock sweeps
          only the first leg of a 2-edge whole-sketch spine
          (125.66 mm³, not 251.33), so the panel refuses rather
          than silently building half a sweep. A closed loop is
          refused (not a path in v1). A model edge as the path is
          stock-proven (probe §8) but NOT offered in v1 — it needs
          a pick-mode switch (recorded follow-up).
        * The path must MEET the profile (probe2 §5 — the piece's
          central stock finding): stock re-anchors the sweep to the
          profile and ignores where the spine actually is — a path
          starting at z=5 sweeps z=0..20, a path offset to x=10
          still sweeps at x=0 — so a path that does not touch the
          profile face would silently build a tube somewhere the
          user did not ask for. The panel therefore checks the
          spine-to-profile-face distance
          (``sweep_spine_meets_profile_reason``) at pick time and
          in ``_is_valid``: a path that misses the profile is
          refused inline and greys OK. The check is stricter than
          the brief's "intersects the profile plane" wording on
          purpose — a path crossing the plane at x=10 while the
          profile sits at the origin crosses the plane but misses
          the face, and stock would still re-anchor (probe2 §5c).
        * Live preview from the second pick (the swept solid shown
          once profile + path are set); the preview is the SOLID
          colour (a sweep adds a solid — it is not a Cut — so no
          red, the Pattern/Mirror/Loft precedent). The solid is
          hidden while picking (the P1/P2 profile-row pattern — a
          solid face would win the pick over a sketch region at the
          same screen point). When the path misses the profile the
          panel does NOT recompute (the re-anchored tube stock
          would build is not what the user asked for — showing it
          would contradict the refusal), so the preview stays empty
          and the panel text is the source of truth.
        * THE headline check is GEOMETRIC, not validity: a sweep
          along a path in the profile plane stays VALID with volume
          exactly 0.0 (probe2 §5b — a flat degenerate solid), so
          the panel reads the volume delta
          (``sweep_delta_volume``) and greys OK with the reason
          inline ("the sweep adds nothing"). A pipe with only a
          Profile goes Invalid ('No spine linked', probe §2), and
          with only a Spine goes Invalid ('A fatal error occurred
          when making the pipe', probe §3), so the panel never
          recomputes until BOTH are picked; a cleared pipe
          recomputed goes Invalid with the STALE shape still
          attached (probe §12 — read validity, never the shape,
          the Fillet pattern). With live preview off the check is
          stale, so OK stays usable and ``accept()`` recomputes and
          refuses with the reason inline (the P2 precedent) — never
          a silent failure either way. An invalid sweep reports the
          stock status string inline when it has one ('No spine
          linked', 'A fatal error occurred when making the pipe').
        * Tip handling (probes §1/§2/§9): ``body.addObject`` DOES
          advance the Tip for an AdditivePipe (unlike a Transformed
          feature), so ``BaseFeature`` is set at creation — the
          previous Tip, or None for a first-feature sweep in an
          empty body — and the panel caches it at open. A first
          feature sweep is the normal case: no base solid is
          needed, and the headline check reads the sweep's own
          volume.
        * No profile section, no region list, no gap section: a
          Sweep picks whole sketches, not regions. The panel never
          leaves for sketch edit (no "New sketch" inline in v1 —
          recorded follow-up; the Piece 5 snapshot carries the
          profile + path anyway, and the kind-map entry "sweep"
          exists).
        * Timeline Edit falls back to the stock panel (no
          ``_GUIDED_EDIT_KIND`` entry — the P10a Shell precedent).
        """

        def __init__(self, doc, body, feature):
            super().__init__(doc, body, feature)
            self._command_name = "Modern Sweep"
            self._panel_kind = "sweep"
            self._feature_kind = feature.TypeId
            # Shared-base profile state (the profile half of the
            # panel — the base helpers read these, so keep them in
            # sync with _profile).
            self.sketch = None
            self._subs = []
            self._edit_sketch = None  # no sketch edit from this panel
            # The profile: (sketch, subname-string), whole sketch
            # (sub "" — region subs are not honored by stock, see
            # the class docstring). The path: (sketch, "Edge1") —
            # the sketch's single open edge.
            self._profile = None
            self._path = None
            # The base solid, cached at open: the pipe's BaseFeature
            # is already set at creation (``body.addObject`` advances
            # the Tip for an AdditivePipe — probes §1/§2/§9 — so the
            # previous Tip is the BaseFeature), or None for a
            # first-feature sweep in an empty body, which is the
            # normal case and needs no base at all.
            try:
                self._base_obj = feature.BaseFeature
            except Exception:
                self._base_obj = None
            # Pick rows (architect SF-3): both rows pick ON sketches,
            # so the solid stays HIDDEN for both (a solid face would
            # win the pick over a sketch region / path line at the
            # same screen point — measured Dec 5, P6b).
            self._register_pick_row("profile", hide_solid=True)
            self._register_pick_row("path", hide_solid=True)
            self._build_form()
            self._set_pick_row("profile")
            self._update_ok_button()
            self._refresh_status()
            try:
                self.feature.ViewObject.showPreview(True)
            except Exception:
                pass
            self._apply_pick_visibility()

        # -- base solid -------------------------------------------------
        def _base(self):
            """The feature whose solid the sweep builds onto (the Body
            Tip before this sweep), cached at open (see __init__); the
            pipe's own BaseFeature is already set at creation, so the
            live property agrees — the cache only guards against a
            link-clearing quirk (the Fillet/Chamfer precedent). None
            for a first-feature sweep in an empty body."""
            if self._base_obj is not None:
                return self._base_obj
            try:
                return self.feature.BaseFeature
            except Exception:
                return None

        def _base_shape(self):
            base = self._base()
            if base is None:
                return None
            try:
                shape = base.Shape
            except Exception:
                return None
            if shape is None or shape.isNull():
                return None
            return shape

        def _base_volume(self):
            shape = self._base_shape()
            if shape is None:
                return None
            try:
                return float(shape.Volume)
            except Exception:
                return None

        # -- form -------------------------------------------------------
        def _build_form(self):
            form = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(form)

            title = QtWidgets.QLabel("<b>Modern Sweep</b>")
            layout.addWidget(title)

            # Target Body (architect SF-5): the panel shows which Body
            # it targeted — and offers the picker below (Piece 8)
            # when several Bodies exist and none is active.
            self.body_label = QtWidgets.QLabel(
                "Body: %s" % self.body.Label)
            layout.addWidget(self.body_label)
            # Piece 8: the Body picker row (shown only when the
            # target is ambiguous — several Bodies, none active).
            layout.addWidget(self._create_body_picker_section())

            self.status_label = QtWidgets.QLabel()
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # Profile row — Modern: "Select" until picked. The
            # profile is picked first; a pick auto-arms the Path
            # row (the Mirror precedent).
            layout.addWidget(QtWidgets.QLabel("Profile:"))
            pick_row = QtWidgets.QHBoxLayout()
            self.profile_btn = QtWidgets.QPushButton("Select")
            self.profile_btn.setToolTip(
                "Click a sketch region in the canvas — or click a "
                "sketch in the tree — to pick it as the sweep "
                "profile. A sweep profiles the whole sketch: the "
                "sketch needs exactly one closed region.")
            self.profile_btn.clicked.connect(self._on_profile_button)
            pick_row.addWidget(self.profile_btn, 1)
            self.profile_clear_btn = QtWidgets.QPushButton("Clear")
            self.profile_clear_btn.setToolTip(
                "Clear the sweep profile.")
            self.profile_clear_btn.clicked.connect(
                self._on_clear_profile)
            pick_row.addWidget(self.profile_clear_btn)
            layout.addLayout(pick_row)
            # The shared snapshot code reads operation_combo, and the
            # shared profile helpers read clear_btn — keep the alias
            # so no base helper ever sees a missing attribute.
            self.clear_btn = self.profile_clear_btn

            # Path row — picked second, in the canvas (click the
            # path line) or the tree. One open edge only.
            layout.addWidget(QtWidgets.QLabel("Path:"))
            path_row = QtWidgets.QHBoxLayout()
            self.path_btn = QtWidgets.QPushButton("Select")
            self.path_btn.setToolTip(
                "Click the path line in the canvas — or click a "
                "path sketch in the tree — to pick it as the sweep "
                "path. The path is one open line or curve, and it "
                "must touch the profile.")
            self.path_btn.clicked.connect(self._on_path_button)
            path_row.addWidget(self.path_btn, 1)
            self.path_clear_btn = QtWidgets.QPushButton("Clear")
            self.path_clear_btn.setToolTip("Clear the sweep path.")
            self.path_clear_btn.clicked.connect(self._on_clear_path)
            path_row.addWidget(self.path_clear_btn)
            layout.addLayout(path_row)

            # Selection readout — what is picked.
            self.selection_label = QtWidgets.QLabel()
            self.selection_label.setWordWrap(True)
            layout.addWidget(self.selection_label)

            # Operation row — a Sweep is always a sweep; the combo
            # exists (disabled, single entry) so the shared snapshot
            # code, which reads operation_combo, keeps working.
            op_row = QtWidgets.QHBoxLayout()
            op_row.addWidget(QtWidgets.QLabel("Operation:"))
            self.operation_combo = QtWidgets.QComboBox()
            self.operation_combo.addItems(["Sweep"])
            self.operation_combo.setEnabled(False)
            op_row.addWidget(self.operation_combo, 1)
            layout.addLayout(op_row)
            self.operation_label = QtWidgets.QLabel()
            self.operation_label.setWordWrap(True)
            layout.addWidget(self.operation_label)

            self.recompute_check = QtWidgets.QCheckBox(
                "Recompute on change (live preview)")
            self.recompute_check.setChecked(True)
            self.recompute_check.setToolTip(
                "When off, parameter edits do nothing visible until "
                "OK — the stock panel goes dead the same way (S13).")
            self.recompute_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.recompute_check)

            self.volume_label = QtWidgets.QLabel()
            layout.addWidget(self.volume_label)

            layout.addStretch(1)

            self.form = form

        # -- selection text / buttons -----------------------------------
        def _selection_text(self):
            parts = []
            if self._profile is not None:
                obj, _sub = self._profile
                try:
                    regions = sketch_regions(obj)
                    area = regions[0][1] if regions else None
                except Exception:
                    area = None
                try:
                    label = obj.Label
                except Exception:
                    label = "?"
                if area is not None:
                    parts.append("Profile: %s (%.1f mm²)"
                                 % (label, area))
                else:
                    parts.append("Profile: %s" % label)
            else:
                parts.append("Profile: —")
            if self._path is not None:
                obj, _sub = self._path
                try:
                    length = obj.Shape.Edges[0].Length
                except Exception:
                    length = None
                try:
                    label = obj.Label
                except Exception:
                    label = "?"
                if length is not None:
                    parts.append("Path: %s (%.1f mm)"
                                 % (label, length))
                else:
                    parts.append("Path: %s" % label)
            else:
                parts.append("Path: —")
            return " · ".join(parts)

        def _update_profile_button(self):
            """Both pick buttons follow the selection (the shared
            base's version is profile/sketch shaped, so this panel
            overrides it — no region list or gap section exists
            here, and the shared refresh helpers guard on the
            missing widgets)."""
            if self._profile is None:
                self.profile_btn.setText("Select")
            else:
                try:
                    self.profile_btn.setText(self._profile[0].Label)
                except Exception:
                    self.profile_btn.setText("Profile")
            self.profile_clear_btn.setEnabled(
                self._profile is not None)
            if self._path is None:
                self.path_btn.setText("Select")
            else:
                try:
                    self.path_btn.setText(self._path[0].Label)
                except Exception:
                    self.path_btn.setText("Path")
            self.path_clear_btn.setEnabled(self._path is not None)

        def _same_obj(self, a, b):
            """True when ``a`` and ``b`` are the same document
            object. FreeCAD returns a fresh Python wrapper per
            fetch, so ``is`` / ``==`` on the wrappers is False for
            the same object (P8) — compare by Name."""
            if a is None or b is None:
                return False
            try:
                return a.Name == b.Name
            except Exception:
                return False

        def _sync_region_selection(self):
            """Mirror the panel's picks into the 3D view, so the
            picked profile and path highlight exactly like canvas
            clicks (and Clear clears the highlight). The observer
            echo is suppressed with ``_applying`` — the pick handlers
            return early on it. (The base version mirrors a single
            sketch profile; this panel holds a profile AND a path,
            so it is overridden.)"""
            if Gui is None:
                return
            self._applying = True
            try:
                try:
                    Gui.Selection.clearSelection()
                except Exception:
                    pass
                for ref in (self._profile, self._path):
                    if ref is None:
                        continue
                    try:
                        Gui.Selection.addSelection(ref[0])
                    except Exception:
                        pass
            finally:
                self._applying = False

        # -- pick-row buttons --------------------------------------------
        def _on_profile_button(self):
            self._set_pick_row("profile")
            self.status_label.setText(
                "Click a sketch region in the canvas — or click a "
                "sketch in the tree — to pick it as the sweep "
                "profile.")

        def _on_path_button(self):
            self._set_pick_row("path")
            self.status_label.setText(
                "Click the path line in the canvas — or click a "
                "path sketch in the tree — to pick it as the sweep "
                "path.")

        def _on_clear_profile(self):
            if self._profile is None:
                return
            self._profile = None
            self.sketch = None
            self._subs = []
            # Re-arm the Profile row: the next pick is the profile
            # again (without this the cleared pick would land on the
            # still-armed Path row and be refused as a path).
            self._set_pick_row("profile")
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _on_clear_path(self):
            if self._path is None:
                return
            self._path = None
            # Re-arm the Path row (see _on_clear_profile).
            self._set_pick_row("path")
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _clear_input_for_body_change(self):
            """Piece 8: the picked profile and path belonged to the
            old Body — drop them with the profile (the feature
            re-syncs empty in _retarget_body)."""
            super()._clear_input_for_body_change()
            self._profile = None
            self._path = None
            try:
                self._update_ok_button()
            except Exception:
                pass

        # -- picks ---------------------------------------------------------
        def _after_pick_change(self):
            """Sync + status after the selection changed. No param
            field takes focus here (a sweep has no numeric params) —
            the counted flow is open, pick, pick, OK."""
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _meet_reason(self):
            """The pick-time / validity reason the path does not meet
            the profile, or None when the two picks meet (or when
            fewer than two are picked — nothing to check yet). The
            check reads the SKETCHES, not the feature, so it works
            with live preview off too."""
            if self._profile is None or self._path is None:
                return None
            return sweep_spine_meets_profile_reason(
                self._profile[0], self._path[0])

        def _try_profile_pick(self, target, sub):
            """Apply a profile pick; True when the profile changed.

            Any sketch in this Body with exactly one closed region
            and no open (non-construction) geometry is a profile —
            a canvas region click (``InternalFaceN``) or a tree
            click (sub ``""``) both name the WHOLE sketch, since a
            region sub does not restrict a sweep (probe §4). A
            sketch already the profile is a no-op (and sets no
            message — a late burst echo of the same click must not
            overwrite the status the real pick set, P10b/P10c). A
            sketch failing the rule is refused inline with the
            reason (``sweep_profile_reason``). A different sketch
            replaces the profile. When a path is already picked,
            the new profile must meet it, or the pick is refused
            with the meet reason.
            """
            if not target.isDerivedFrom("Sketcher::SketchObject"):
                return False
            if (self._profile is not None
                    and self._same_obj(self._profile[0], target)):
                return False  # already the profile
            reason = sweep_profile_reason(self.body, target)
            if reason is not None:
                self.status_label.setText(reason)
                return False
            if self._path is not None:
                meet = sweep_spine_meets_profile_reason(
                    target, self._path[0])
                if meet is not None:
                    self.status_label.setText(meet)
                    return False
            self._profile = (target, "")
            self.sketch = target
            self._subs = []
            return True

        def _try_path_pick(self, target, sub):
            """Apply a path pick; True when the path changed.

            Any sketch in this Body with exactly one open
            (non-construction) edge is a path — a canvas click on
            the line (``Edge1`` / ``Vertex1``) or a tree click (sub
            ``""``) both name the WHOLE sketch, and the stored sub
            is always "Edge1" (the sketch's single edge — the form
            the probes verify). A sketch already the path is a
            no-op (and sets no message — a late burst echo of the
            same click must not overwrite the status the real pick
            set, P10b/P10c). A sketch failing the rule is refused
            inline with the reason (``sweep_path_reason``). A
            different sketch replaces the path. When a profile is
            already picked, the new path must meet it, or the pick
            is refused with the meet reason.
            """
            if not target.isDerivedFrom("Sketcher::SketchObject"):
                return False
            if (self._path is not None
                    and self._same_obj(self._path[0], target)):
                return False  # already the path
            reason = sweep_path_reason(self.body, target)
            if reason is not None:
                self.status_label.setText(reason)
                return False
            if self._profile is not None:
                meet = sweep_spine_meets_profile_reason(
                    self._profile[0], target)
                if meet is not None:
                    self.status_label.setText(meet)
                    return False
            self._path = (target, "Edge1")
            return True

        def _on_canvas_pick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            # Silently ignore picks on the panel's own sweep: once it
            # recomputes, its preview face is coincident with the
            # base/profile geometry and a late notification of the
            # click can land on it (the P10b burst) — it is not a
            # profile or path pick and must not overwrite the status
            # the real pick set.
            if self._same_obj(target, self.feature):
                return
            if self._current_pick_row == "path":
                # Path row.
                # Silently ignore a pick of the CURRENT PROFILE with
                # no subelement: the panel's own re-selection
                # (``_sync_region_selection`` re-adds the profile
                # whole after every pick change) is delivered as a
                # queued notification AFTER the row switch, so it
                # lands here as a path pick — and the profile circle
                # is a closed loop, so without this guard it would
                # overwrite the status with a "closed loop" refusal
                # for a click the user never made (the P10c Mirror
                # precedent: the same guard for the mirrored
                # original). A deliberate canvas click on the
                # profile carries a subelement (InternalFace1 /
                # Edge1) and still gets its refusal below.
                if (sub == "" and self._profile is not None
                        and self._same_obj(target, self._profile[0])):
                    return
                # Burst guard (set when a profile pick auto-arms
                # this row): the same click's late notification
                # carries the identical (target, sub) — ignore it
                # for 1.5 s so it does not count as the path pick;
                # a deliberate re-click is later. The delivery is
                # NOT within milliseconds: GUI run 2 (P10c) showed
                # the echo arriving 0.44 s after the feature pick
                # — past the original 0.35 s window — because
                # time.sleep() does not pump the event loop, so the
                # queued notification is only delivered at the next
                # qWait/updateGui. 1.5 s covers the observed 0.44 s
                # echo with margin; a deliberate same-sketch
                # re-click inside the window is swallowed once and
                # works on retry.
                try:
                    sup = getattr(self, "_suppress_path_pick",
                                  None)
                    if sup is not None:
                        import time as _time
                        if (target.Name == sup[0] and sub == sup[1]
                                and _time.monotonic() - sup[2] < 1.5):
                            return
                except Exception:
                    pass
                if target.isDerivedFrom("Sketcher::SketchObject"):
                    if self._try_path_pick(target, sub):
                        self._after_pick_change()
                    return
                if (target.isDerivedFrom("App::Plane")
                        or getattr(target, "TypeId", "")
                        == "PartDesign::Plane"):
                    self.status_label.setText(
                        "Pick a path sketch for the sweep — not a "
                        "plane.")
                    return
                if target.isDerivedFrom("App::Line"):
                    self.status_label.setText(
                        "Pick a path sketch for the sweep — not an "
                        "axis.")
                    return
                if sub.startswith("Edge"):
                    self.status_label.setText(
                        "Model edges are not in this panel yet — "
                        "pick a path sketch (a model-edge path is "
                        "stock-proven, recorded as a follow-up).")
                    return
                if sub.startswith("Face"):
                    self.status_label.setText(
                        "Pick a path sketch for the sweep — not a "
                        "model face.")
                    return
                if sub == "" and target.isDerivedFrom("Part::Feature"):
                    self.status_label.setText(
                        "Pick a path sketch in %s — click the path "
                        "line in the canvas or the sketch in the "
                        "tree." % self.body.Label)
                    return
                self.status_label.setText(
                    "Pick a path sketch in %s for the sweep."
                    % self.body.Label)
                return
            # Profile row (also the default when no row is armed).
            if target.isDerivedFrom("Sketcher::SketchObject"):
                if sub.startswith("Edge") or sub.startswith("Vertex"):
                    self.status_label.setText(
                        "Click inside the sketch region — not on its "
                        "edge — to pick it as a sweep profile.")
                    return
                if self._try_profile_pick(target, sub):
                    self._after_pick_change()
                    # Auto-arm the Path row: the next canvas click
                    # is the path (Modern's flow: pick the profile,
                    # then it asks for the path).
                    self._set_pick_row("path")
                    # Burst guard: one canvas click delivers several
                    # pick notifications (press + release, plus the
                    # sweep's own coincident face once it
                    # recomputes), and the late ones arrive AFTER
                    # this row switch — the same (target, sub)
                    # would then count as the path pick, so the
                    # row would leave "Select" without a deliberate
                    # path pick. Suppress that one identical pick
                    # for 1.5 s (the P10c Mirror precedent — the
                    # echo arrives ~0.44 s late; a deliberate
                    # re-click on the same sketch is later).
                    try:
                        import time as _time
                        self._suppress_path_pick = (
                            target.Name, sub, _time.monotonic())
                    except Exception:
                        self._suppress_path_pick = None
                return
            if (target.isDerivedFrom("App::Plane")
                    or getattr(target, "TypeId", "")
                    == "PartDesign::Plane"):
                self.status_label.setText(
                    "Pick a sketch as a sweep profile — not a plane.")
                return
            if target.isDerivedFrom("App::Line"):
                self.status_label.setText(
                    "Pick a sketch as a sweep profile — not an axis.")
                return
            if sub.startswith("Face"):
                self.status_label.setText(
                    "Face profiles are not in this panel yet — pick "
                    "a sketch (a face sweep is stock-proven, "
                    "recorded as a follow-up).")
                return
            if sub.startswith("Edge"):
                self.status_label.setText(
                    "Pick a sketch as a sweep profile — not a model "
                    "edge.")
                return
            if sub == "" and target.isDerivedFrom("Part::Feature"):
                self.status_label.setText(
                    "Pick a sketch as a sweep profile — click a "
                    "sketch in the canvas or the tree.")
                return
            self.status_label.setText(
                "Pick a sketch in %s as a sweep profile."
                % self.body.Label)

        def _on_canvas_unpick(self, target, sub):
            if self._applying or self._closed:
                return
            if not target.isDerivedFrom("Sketcher::SketchObject"):
                return
            changed = False
            if (self._profile is not None
                    and self._same_obj(self._profile[0], target)):
                self._profile = None
                self.sketch = None
                self._subs = []
                changed = True
            if (self._path is not None
                    and self._same_obj(self._path[0], target)):
                self._path = None
                changed = True
            if changed:
                self._after_pick_change()

        # -- feature sync --------------------------------------------------
        def _resolved_operation(self):
            """("Sweep", False) — a sweep adds a solid along the path;
            it is not a Cut, so the preview is the solid colour,
            not red (the Pattern/Mirror/Loft precedent)."""
            return ("Sweep", False)

        def _sweep_delta(self):
            """Signed volume change (sweep - base) in mm^3 for the
            current profile + path, or the sweep's own volume when
            there is no base (a first-feature sweep), or None when
            fewer than both are picked or the sweep does not build
            (see ``sweep_delta_volume`` — the build test is
            geometric, not validity: a sweep along a path in the
            profile plane stays valid with volume exactly 0.0)."""
            if self._profile is None or self._path is None:
                return None
            return sweep_delta_volume(self.feature, self._base())

        def _sync_feature(self):
            """Make the feature object match the panel's input.

            Always an AdditivePipe — the panel's picks ARE the
            feature's params, so there is no feature replacement
            here. With fewer than both inputs there is nothing to
            compute: write the links and return WITHOUT recomputing,
            so a pipe with only a Profile does not go Invalid ('No
            spine linked', probe §2) and a pipe with only a Spine
            does not go Invalid (probe §3) — and a cleared pipe does
            not go Invalid with a stale shape (probe §12 — the
            shared stale-preview wart; the panel text is the source
            of truth). The same no-recompute branch applies when
            the path does not meet the profile: the re-anchored
            tube stock would build is not what the user asked for,
            so the panel shows no preview rather than a misleading
            one. Only with both inputs set AND meeting does the
            recompute run and the preview show the swept solid.
            """
            if self.feature is None:
                return
            self._clear_apply_error()
            # Restore BaseFeature if stock ever cleared it (the
            # Fillet/Chamfer precedent: clearing a link can clear
            # BaseFeature — the panel caches the base at open).
            try:
                if (self._base_obj is not None
                        and self.feature.BaseFeature is None):
                    self.feature.BaseFeature = self._base_obj
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not restore the base solid link: %s" % exc)
            if self._profile is None or self._path is None \
                    or self._meet_reason() is not None:
                try:
                    if self._profile is not None:
                        obj, sub = self._profile
                        self.feature.Profile = (obj, [sub])
                    else:
                        self.feature.Profile = None
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not set the sweep profile: %s" % exc)
                    return
                try:
                    if self._path is not None:
                        obj, sub = self._path
                        self.feature.Spine = (obj, [sub])
                    else:
                        self.feature.Spine = None
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not set the sweep path: %s" % exc)
                    return
                self._apply_preview_color()
                return
            self._apply_params()
            self._apply_preview_color()
            if self.recompute_check.isChecked():
                try:
                    self.doc.recompute()
                except Exception:
                    pass

        def _apply_params(self):
            if self.feature is None:
                return
            self._clear_apply_error()
            try:
                obj, sub = self._profile
                self.feature.Profile = (obj, [sub])
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the sweep profile: %s" % exc)
                return
            try:
                obj, sub = self._path
                self.feature.Spine = (obj, [sub])
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the sweep path: %s" % exc)

        def _is_valid(self):
            if self._profile is None or self._path is None:
                return False
            # The path must meet the profile: stock re-anchors the
            # sweep to the profile when it does not (probe2 §5),
            # so a missed path would silently build in the wrong
            # place. This check reads the sketches, so it holds
            # with live preview off too.
            if self._meet_reason() is not None:
                return False
            # The headline check: the sweep must build AND change the
            # volume. Read the GEOMETRIC result, never the feature's
            # validity alone — a sweep along a path in the profile
            # plane stays valid with volume exactly 0.0 (probe2
            # §5b), so a validity read would let OK commit a sweep
            # that built nothing. Gated on live preview: with
            # recompute off the geometry is stale, so OK stays
            # usable and accept() recomputes and refuses (the P2
            # precedent) — never a silent failure either way.
            if self.recompute_check.isChecked():
                try:
                    if self.feature is None:
                        return False
                    if not self.feature.isValid():
                        return False
                except Exception:
                    return False
                try:
                    delta = self._sweep_delta()
                    if delta is None:
                        return False
                    base_vol = self._base_volume()
                    tol = 1e-6 * max(1.0, abs(base_vol or 0.0))
                    if abs(delta) <= tol:
                        return False
                except Exception:
                    return False
            return True

        def _build_failure_reason(self):
            """(builds, reason): the accept-time geometric check.
            ``builds`` False with the reason the panel reports
            inline when the sweep did not build (or built to
            nothing, or the path misses the profile) — the
            recompute-off backstop, where the live-preview check in
            ``_is_valid`` could not run."""
            try:
                meet = self._meet_reason()
            except Exception:
                meet = None
            if meet is not None:
                return (False, meet)
            try:
                if self.feature is None or not self.feature.isValid():
                    status = ""
                    try:
                        status = self.feature.getStatusString()
                    except Exception:
                        status = ""
                    if status and status != "Valid":
                        return (False,
                                "The sweep cannot be built with these "
                                "inputs — %s." % status)
                    return (False,
                            "The sweep cannot be built with these "
                            "inputs — try different sketches.")
            except Exception:
                return (False,
                        "The sweep cannot be built with these "
                        "inputs — try different sketches.")
            try:
                delta = self._sweep_delta()
            except Exception:
                delta = None
            if delta is None:
                return (False,
                        "The sweep cannot be built with these "
                        "inputs — try different sketches.")
            try:
                base_vol = self._base_volume()
                tol = 1e-6 * max(1.0, abs(base_vol or 0.0))
            except Exception:
                tol = 1e-6
            if abs(delta) <= tol:
                return (False,
                        "The sweep adds nothing — the path may run in "
                        "the profile plane, or the sweep cannot be "
                        "built with these inputs. Pick a different "
                        "path.")
            return (True, "")

        def _refresh_status(self):
            # Piece 9: the broken-profile early return — kept for the
            # shared shape (the profile half of this panel is a
            # single sketch, like the profiled panels).
            if self._refresh_status_broken():
                return
            # F4 (D6): a commit-path write failed loudly — the status
            # shows the failure instead of the stale normal status.
            if self._refresh_status_apply_error():
                return
            self.operation_label.setText(
                "Operation: Sweep (sweeps the profile along the "
                "path)")
            self.selection_label.setText(self._selection_text())
            if self._profile is None:
                msgs = ["Pick a profile in the canvas — a sketch "
                        "with exactly one closed region. Click a "
                        "sketch region, or click a sketch in the "
                        "tree."]
            elif self._path is None:
                msgs = ["Pick a path — a sketch with a single open "
                        "line or curve that touches the profile. "
                        "Click the path line in the canvas, or click "
                        "the sketch in the tree."]
            elif self._meet_reason() is not None:
                msgs = [self._meet_reason()]
            elif not self.recompute_check.isChecked():
                msgs = ["Live preview is off — the sweep is not "
                        "checked until OK; the preview shows the "
                        "last recompute."]
            else:
                delta = self._sweep_delta()
                if delta is None:
                    _builds, reason = self._build_failure_reason()
                    msgs = [reason]
                elif abs(delta) <= 1e-6 * max(
                        1.0, abs(self._base_volume() or 0.0)):
                    msgs = ["The sweep adds nothing — the path may "
                            "run in the profile plane, or the sweep "
                            "cannot be built with these inputs. Pick "
                            "a different path."]
                else:
                    if self._base() is None:
                        change = "Volume %.1f mm³" % delta
                    elif delta < 0:
                        change = "removes %.1f mm³" % (-delta)
                    else:
                        change = "adds %.1f mm³" % delta
                    msgs = ["Sweep · %s — pick another input to "
                            "change it; the preview updates as you "
                            "pick." % change]
            self.status_label.setText(" ".join(msgs))
            vol = (pad_volume(self.feature)
                   if self.feature is not None else None)
            if self._profile is None or self._path is None:
                self.volume_label.setText("Volume: —")
            elif self._meet_reason() is not None:
                self.volume_label.setText(
                    "Volume: — (the path does not meet the profile)")
            elif not self.recompute_check.isChecked():
                if vol is not None:
                    self.volume_label.setText(
                        "Volume: %.1f mm³ (stale — live preview off)"
                        % vol)
                else:
                    self.volume_label.setText(
                        "Volume: — (live preview off)")
            else:
                delta = self._sweep_delta()
                if delta is None:
                    self.volume_label.setText(
                        "Volume: — (sweep cannot be built with these "
                        "inputs)")
                elif abs(delta) <= 1e-6 * max(
                        1.0, abs(self._base_volume() or 0.0)):
                    self.volume_label.setText(
                        "Volume: — (the sweep adds nothing)")
                elif vol is not None:
                    if self._base() is None:
                        change = ""
                    elif delta < 0:
                        change = " (removes %.1f mm³)" % (-delta)
                    else:
                        change = " (adds %.1f mm³)" % delta
                    self.volume_label.setText(
                        "Volume: %.1f mm³%s" % (vol, change))
                else:
                    self.volume_label.setText(
                        "Volume: — (sweep cannot be built with these "
                        "inputs)")
            self._update_profile_button()
            self._update_ok_button()

        def accept(self):
            """OK, with the refusal reason said inline — and the Tip
            advanced to the sweep before the base commit.

            The base accept() recomputes and refuses when the
            feature is invalid (the recompute-off backstop — with
            live preview off, validity is stale, so OK stays usable
            and accept() is what catches a bad sweep). But a sweep
            whose path runs in the profile plane stays VALID with
            volume exactly 0.0 (probe2 §5b), so the base backstop
            cannot catch it — and a path that misses the profile
            builds a valid re-anchored tube in stock (probe2 §5),
            so validity cannot catch that either — the check here
            runs FIRST, geometrically: sync + recompute, then refuse
            with the reason inline when the sweep did not build (or
            built to nothing, or the path misses the profile). Only
            then is ``body.Tip`` set to the sweep (safe once the
            sweep is valid — and the Tip is already the sweep, since
            ``body.addObject`` advances it for an AdditivePipe;
            Cancel aborts the transaction, which restores the Tip).
            If the base commit then refuses, the Tip is restored.
            """
            if self._profile is not None and self._path is not None:
                try:
                    self._sync_feature()
                except Exception:
                    pass
                try:
                    self.doc.recompute()
                except Exception:
                    pass
                try:
                    builds, reason = self._build_failure_reason()
                except Exception:
                    builds, reason = True, ""
                if not builds:
                    try:
                        self.status_label.setText(reason)
                    except Exception:
                        pass
                    return False
                try:
                    self.body.Tip = self.feature
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not make the new feature the Tip of "
                        "Body “%s”: %s"
                        % (self.body.Label, exc))
                    return False
            ret = super().accept()
            if not ret:
                try:
                    if self._base_obj is not None:
                        self.body.Tip = self._base_obj
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not restore the Tip to %s after the "
                        "refused OK: %s" % (self._base_obj.Label, exc))
            return ret

        def reject(self):
            """Cancel: the base abort may not remove the feature.

            The timeline strip's 500 ms poll opens+commits its own
            "Tip forward" transaction while this panel's
            transaction is open; FreeCAD then treats the panel's
            transaction as committed (probe p10b_probe_txn: an
            inner open+commit makes a later outer abort a no-op),
            so the base abortTransaction removes nothing and the
            sweep would leak. Verify the feature is gone after
            the base reject and remove it explicitly when it
            survived, restoring the Tip to the base solid (or to
            None for a first-feature sweep in an empty body). (The
            already-torn-down / sketch-leave paths keep the
            feature deliberately — never remove there.)
            """
            torn_down = bool(getattr(self, "_torn_down", False))
            leaving = bool(getattr(self, "_leaving_for_sketch", False))
            ret = super().reject()
            if torn_down or leaving:
                return ret
            try:
                feat = self.feature
                if (feat is not None
                        and self.doc.getObject(feat.Name) is not None):
                    self.doc.removeObject(feat.Name)
                    try:
                        if self._base_obj is not None:
                            self.body.Tip = self._base_obj
                        else:
                            self.body.Tip = None
                    except Exception:
                        pass
                    try:
                        self.doc.recompute()
                    except Exception:
                        pass
            except Exception:
                pass
            return ret

        def _snapshot_params(self):
            try:
                return {"profile": [self._profile[0].Name,
                                    self._profile[1]]
                        if self._profile is not None else None,
                        "path": [self._path[0].Name, self._path[1]]
                        if self._path is not None else None}
            except Exception:
                return {"profile": None, "path": None}

        def _restore_params(self, params):
            try:
                prof = params.get("profile")
                if prof:
                    obj = self.doc.getObject(prof[0])
                    if obj is not None:
                        self._profile = (
                            obj, prof[1]
                            if isinstance(prof[1], str) else "")
                        self.sketch = obj
                        self._subs = []
            except Exception:
                pass
            try:
                path = params.get("path")
                if path:
                    obj = self.doc.getObject(path[0])
                    if obj is not None:
                        self._path = (
                            obj, path[1]
                            if isinstance(path[1], str) else "Edge1")
            except Exception:
                pass


    class ModernMirrorCommand:
        """Guided Mirror — Modern-style mirror driving
        PartDesign::Mirrored."""

        def GetResources(self):
            return {
                "MenuText": "Modern Mirror…",
                "Pixmap": "PartDesign_Mirrored",
                "ToolTip": "Guided mirror: pick a feature in the "
                           "canvas, then a mirror plane (a flat "
                           "face, an origin plane, or a datum "
                           "plane), with a live preview. Drives "
                           "PartDesign::Mirrored.",
            }

        def Activated(self):
            global _active_panel
            if not _open_guided_panel("Modern_Mirror"):
                return
            doc = ensure_document()
            body = ensure_body(doc)
            # The panel opens EMPTY (recording C-3): no feature, no
            # plane — both are picked in-canvas inside the panel.
            # The Mirrored is uncomputed until both are picked; a
            # recompute now would only log "No mirror plane
            # reference specified" (probe §5: Originals with no
            # plane goes Invalid). The Tip stays on the base solid
            # while the panel is open (probe §1/§2: body.addObject
            # does NOT advance the Tip for a Transformed feature)
            # — the panel sets body.Tip = mirror in accept().
            doc.openTransaction("Modern Mirror")
            try:
                mir = doc.addObject("PartDesign::Mirrored",
                                    "Mirrored")
                body.addObject(mir)
                mir.TransformMode = "Features"
                # No Originals, no MirrorPlane yet, no recompute:
                # the mirror is uncomputed until a feature and a
                # plane are picked.
            except Exception as exc:  # noqa: BLE001 - abort, report
                doc.abortTransaction()
                App.Console.PrintError(
                    "Modern_Mirror: could not create the "
                    "Mirrored (%s)\n" % exc)
                raise
            panel = GuidedMirrorPanel(doc, body, mir)
            _active_panel = panel
            Gui.Control.showDialog(panel)
            # The task view builds the OK/Cancel buttons after
            # showDialog returns; grey OK once they exist.
            try:
                QtCore.QTimer.singleShot(0, panel._update_ok_button)
            except Exception:
                pass

        def IsActive(self):
            return True
    class ModernLoftCommand:
        """Guided Loft — Modern-style loft driving
        PartDesign::AdditiveLoft."""

        def GetResources(self):
            return {
                "MenuText": "Modern Loft\u2026",
                "Pixmap": "PartDesign_AdditiveLoft",
                "ToolTip": "Guided loft: pick two or more sketch "
                           "profiles in the canvas, with a live "
                           "preview. Drives PartDesign::AdditiveLoft.",
            }

        def Activated(self):
            global _active_panel
            if not _open_guided_panel("Modern_Loft"):
                return
            doc = ensure_document()
            body = ensure_body(doc)
            # The panel opens EMPTY (recording C-3): no profiles —
            # they are picked in-canvas inside the panel. The
            # AdditiveLoft is uncomputed until two profiles are
            # picked; a recompute now would only log errors (probe
            # §2: a Loft with only a Profile goes Invalid). Unlike
            # a Transformed feature, body.addObject DOES advance
            # the Tip for an AdditiveLoft (probes §1/§6), so the Tip
            # is the loft while the panel is open and BaseFeature is
            # the previous Tip (or None for a first-feature loft) —
            # the panel caches it at open.
            doc.openTransaction("Modern Loft")
            try:
                loft = doc.addObject("PartDesign::AdditiveLoft",
                                     "Loft")
                body.addObject(loft)
                # No Profile, no Sections yet, no recompute: the
                # loft is uncomputed until two profiles are picked.
            except Exception as exc:  # noqa: BLE001 - abort, report
                doc.abortTransaction()
                App.Console.PrintError(
                    "Modern_Loft: could not create the "
                    "AdditiveLoft (%s)\n" % exc)
                raise
            panel = GuidedLoftPanel(doc, body, loft)
            _active_panel = panel
            Gui.Control.showDialog(panel)
            # The task view builds the OK/Cancel buttons after
            # showDialog returns; grey OK once they exist.
            try:
                QtCore.QTimer.singleShot(0, panel._update_ok_button)
            except Exception:
                pass

        def IsActive(self):
            return True

    class GuidedOffsetPlanePanel(GuidedPanelBase):
        """Python TaskDialog driving PartDesign::Plane (Piece 11).

        The CONSTRUCT offset plane from the Modern usage recording
        (§2 Offset plane, ~128-139 s, 5 clicks): CONSTRUCT menu →
        Offset Plane → pick the block's end face (2x2 face
        highlights blue; status bar "1 Profile | Area: 4.00 in^2")
        → CONSTRUCTION GEOMETRY panel: Type Offset Plane, Method
        Offset, Plane "1 selected", Extent Distance, Distance
        0.00 in → drag/type to 0.50 in; the blue plane preview
        moves live → OK. The plane stays visible (yellow).

        Behaviour:

        * The dialog opens EMPTY: Plane "Select", Distance 0.00 in,
          OK GREYED until a planar face is picked (recording §4
          C-3/C-5). It never errors on incomplete input — it waits.
          The face is picked INSIDE the panel, in the canvas.
        * Face rule: exactly one planar face of a solid feature in
          this Body (``offset_plane_face_reason``). A non-planar
          face (cylinder side, sphere), an edge/vertex pick, a
          sketch, a datum plane, an origin plane/axis, a
          whole-object pick, or a cross-Body face is refused inline
          with the reason — never a recompute error. The panel's
          own plane is silently ignored as a pick target: once it
          recomputes, its preview face is coincident with the
          picked face and a late notification of the click can land
          on it (the P10b burst).
        * Sign rule (scope §1.1, measured): FlatFace orients local
          +Z along the picked face's outward normal, so a Modern
          offset INTO the solid is a NEGATIVE local-Z offset. The
          panel takes the distance as a positive number in inches
          and applies -distance; the Flip checkbox reverses it. A
          naive +distance would put the plane outside the solid
          and the P12 split would then remove nothing.
        * Distance: inches in the panel (Neal's model is in
          inches), stored as mm (the P1/P2 convention). The field
          auto-focuses on the face pick (P1 QA SF-4), so typing
          moves the plane preview live per keystroke with no extra
          click — the v1 answer to recording §4 gap 7 (in-canvas
          input at the cursor); no floating input widget is built.
        * Live preview from the face pick: the datum plane moves
          per keystroke — the stock Attacher updates its Placement
          synchronously on the property write, with no recompute
          (measured, P11 probe), so the plane moves even with live
          preview off; the recompute checkbox gates dependent
          features only. The solid stays VISIBLE while picking
          (hide_solid=False — a face pick needs the solid, the
          opposite of the sketch panels).
        * OK commits the PartDesign::Plane into the active Body;
          the Body Tip stays the solid feature (``body.addObject``
          does NOT advance the Tip for a datum plane, probe §2 —
          unlike AdditivePipe/Loft). After OK the plane stays
          visible and the flow stays open for the next command (P7
          flow return — the next likely command is P12 Split Body).
          Cancel removes the transient plane object and deletes
          nothing the user had (the P10b reject-verification
          pattern: the strip poll's inner transaction can make the
          abort a no-op, so reject() verifies the removal).
        * No profile section, no region list, no gap section, no
          sketch edit from this panel: an offset plane picks a
          model face, not a sketch. Timeline Edit falls back to
          the stock panel (no ``_GUIDED_EDIT_KIND`` entry — the
          P10a Shell precedent); the kind-map entry "offsetplane"
          exists for the snapshot round-trip.
        """

        def __init__(self, doc, body, feature):
            super().__init__(doc, body, feature)
            self._command_name = "Modern Offset Plane"
            self._panel_kind = "offsetplane"
            # Shared-base profile state (no sketch is ever picked
            # here, but the base helpers read these — keep them
            # None/empty so no profile section ever fires).
            self.sketch = None
            self._subs = []
            self._edit_sketch = None  # no sketch edit from this panel
            # The picked face: (object, subname-string), or None.
            self._face = None
            # The solid under edit, cached at open: the datum plane
            # never becomes the Tip (probe §2), so the Tip at open
            # is the solid the face belongs to — and the Tip reject()
            # restores to.
            try:
                self._tip_obj = body.Tip
            except Exception:
                self._tip_obj = None
            # The face pick needs the solid VISIBLE (hide_solid=
            # False — the opposite of the sketch panels, where a
            # solid face would win the pick over a sketch region).
            self._register_pick_row("face", hide_solid=False)
            self._build_form()
            self._set_pick_row("face")
            self._update_ok_button()
            self._refresh_status()
            try:
                self.feature.ViewObject.showPreview(True)
            except Exception:
                pass
            self._apply_pick_visibility()

        # -- base solid -------------------------------------------------
        def _base(self):
            """The solid the face belongs to (the Body Tip cached at
            open — the datum plane never becomes the Tip, probe §2,
            so the live Tip agrees; the cache only guards against a
            link-clearing quirk). None in an empty Body, where there
            is no face to pick yet."""
            if self._tip_obj is not None:
                return self._tip_obj
            try:
                return self.body.Tip
            except Exception:
                return None

        def _signed_offset_mm(self):
            """The AttachmentOffset.z the panel writes for the
            current distance + Flip (``offset_plane_offset_mm`` —
            negative into the solid, Flip reverses it)."""
            try:
                dist = float(self.distance_spin.value())
            except Exception:
                dist = 0.0
            try:
                flip = bool(self.flip_check.isChecked())
            except Exception:
                flip = False
            return offset_plane_offset_mm(dist, flip)

        def _plane_z(self):
            """The plane's current Placement z in mm, or None when
            no face is picked yet (nothing placed)."""
            if self._face is None or self.feature is None:
                return None
            try:
                return float(self.feature.Placement.Base.z)
            except Exception:
                return None

        # -- form -------------------------------------------------------
        def _build_form(self):
            form = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(form)

            title = QtWidgets.QLabel("<b>Modern Offset Plane</b>")
            layout.addWidget(title)

            # Target Body (architect SF-5): the panel shows which Body
            # it targeted — and offers the picker below (Piece 8)
            # when several Bodies exist and none is active.
            self.body_label = QtWidgets.QLabel(
                "Body: %s" % self.body.Label)
            layout.addWidget(self.body_label)
            # Piece 8: the Body picker row (shown only when the
            # target is ambiguous — several Bodies, none active).
            layout.addWidget(self._create_body_picker_section())

            self.status_label = QtWidgets.QLabel()
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # Plane row — Modern: "Select" until a planar face is
            # picked in-canvas.
            layout.addWidget(QtWidgets.QLabel("Plane:"))
            pick_row = QtWidgets.QHBoxLayout()
            self.plane_btn = QtWidgets.QPushButton("Select")
            self.plane_btn.setToolTip(
                "Click a flat face in the canvas to offset the "
                "plane from it. The face highlights blue; the "
                "status bar reports its area.")
            self.plane_btn.clicked.connect(self._on_plane_button)
            pick_row.addWidget(self.plane_btn, 1)
            self.plane_clear_btn = QtWidgets.QPushButton("Clear")
            self.plane_clear_btn.setToolTip(
                "Clear the picked face.")
            self.plane_clear_btn.clicked.connect(
                self._on_clear_plane)
            pick_row.addWidget(self.plane_clear_btn)
            layout.addLayout(pick_row)
            # The shared snapshot code reads operation_combo, and the
            # shared profile helpers read clear_btn / profile_btn —
            # keep the aliases so no base helper ever sees a missing
            # attribute.
            self.clear_btn = self.plane_clear_btn
            self.profile_btn = self.plane_btn

            # Distance row — inches in, mm stored (the P1/P2
            # convention). Default 0.00 in: the plane sits on the
            # picked face until a distance is typed.
            dist_row = QtWidgets.QHBoxLayout()
            dist_row.addWidget(QtWidgets.QLabel("Distance:"))
            self.distance_spin = QtWidgets.QDoubleSpinBox()
            self.distance_spin.setRange(0.0, 1000.0)
            self.distance_spin.setValue(0.0)
            self.distance_spin.setDecimals(2)
            self.distance_spin.setSingleStep(0.1)
            self.distance_spin.setSuffix(" in")
            self.distance_spin.setToolTip(
                "Offset from the picked face, into the solid. "
                "Type to move the plane preview live; Flip "
                "reverses the direction.")
            self.distance_spin.valueChanged.connect(
                self._on_params_changed)
            dist_row.addWidget(self.distance_spin, 1)
            layout.addLayout(dist_row)

            # Flip — reverses the sign (out of the solid instead of
            # into it). The sign rule is in the class docstring.
            self.flip_check = QtWidgets.QCheckBox(
                "Flip direction (offset out of the solid)")
            self.flip_check.setToolTip(
                "Unchecked, the distance goes INTO the solid from "
                "the picked face (the Modern offset). Checked, it "
                "goes out of the solid instead.")
            self.flip_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.flip_check)

            # Selection readout — what is picked.
            self.selection_label = QtWidgets.QLabel()
            self.selection_label.setWordWrap(True)
            layout.addWidget(self.selection_label)

            # Operation row — an Offset Plane is always an offset
            # plane; the combo exists (disabled, single entry) so
            # the shared snapshot code, which reads operation_combo,
            # keeps working.
            op_row = QtWidgets.QHBoxLayout()
            op_row.addWidget(QtWidgets.QLabel("Operation:"))
            self.operation_combo = QtWidgets.QComboBox()
            self.operation_combo.addItems(["Offset Plane"])
            self.operation_combo.setEnabled(False)
            op_row.addWidget(self.operation_combo, 1)
            layout.addLayout(op_row)
            self.operation_label = QtWidgets.QLabel()
            self.operation_label.setWordWrap(True)
            layout.addWidget(self.operation_label)

            self.recompute_check = QtWidgets.QCheckBox(
                "Recompute on change (live preview)")
            self.recompute_check.setChecked(True)
            self.recompute_check.setToolTip(
                "When off, parameter edits do nothing visible until "
                "OK — the stock panel goes dead the same way (S13).")
            self.recompute_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.recompute_check)

            # Plane position readout (a datum plane has no volume —
            # the P1 volume label is repurposed: it shows where the
            # plane sits, not how big a solid is).
            self.volume_label = QtWidgets.QLabel()
            layout.addWidget(self.volume_label)

            layout.addStretch(1)

            self.form = form

        # -- selection text / buttons -----------------------------------
        def _selection_text(self):
            if self._face is None:
                return "Plane: —"
            obj, sub = self._face
            try:
                idx = int(sub[4:])
                area = float(obj.Shape.Faces[idx - 1].Area)
            except Exception:
                area = None
            try:
                label = obj.Label
            except Exception:
                label = "?"
            if area is not None:
                return ("Plane: %s %s (%.1f mm² · %.2f in²)"
                        % (label, sub, area, area / 645.16))
            return "Plane: %s %s" % (label, sub)

        def _update_profile_button(self):
            """The Plane button follows the pick (the shared base's
            version is profile/sketch shaped, so this panel
            overrides it — no region list or gap section exists
            here)."""
            if self._face is None:
                self.plane_btn.setText("Select")
            else:
                try:
                    self.plane_btn.setText(
                        "%s %s" % (self._face[0].Label, self._face[1]))
                except Exception:
                    self.plane_btn.setText("Face")
            self.plane_clear_btn.setEnabled(self._face is not None)

        def _same_obj(self, a, b):
            """True when ``a`` and ``b`` are the same document
            object. FreeCAD returns a fresh Python wrapper per
            fetch, so ``is`` / ``==`` on the wrappers is False for
            the same object (P8) — compare by Name."""
            if a is None or b is None:
                return False
            try:
                return a.Name == b.Name
            except Exception:
                return False

        def _sync_region_selection(self):
            """Mirror the panel's pick into the 3D view, so the
            picked face highlights blue exactly like a canvas click
            (and Clear clears the highlight). The observer echo is
            suppressed with ``_applying`` — and a late echo of the
            same face is a no-op in ``_try_face_pick`` anyway (the
            P10b/P10c burst)."""
            if Gui is None:
                return
            self._applying = True
            try:
                try:
                    Gui.Selection.clearSelection()
                except Exception:
                    pass
                if self._face is not None:
                    try:
                        Gui.Selection.addSelection(
                            self._face[0], self._face[1])
                    except Exception:
                        pass
            finally:
                self._applying = False

        # -- pick-row buttons --------------------------------------------
        def _on_plane_button(self):
            self._set_pick_row("face")
            self.status_label.setText(
                "Click a flat face in the canvas to offset the "
                "plane from it.")

        def _on_clear_plane(self):
            if self._face is None:
                return
            self._face = None
            self._set_pick_row("face")
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _clear_input_for_body_change(self):
            """Piece 8: the picked face belonged to the old Body —
            drop it with the profile (the feature re-syncs empty in
            _retarget_body)."""
            super()._clear_input_for_body_change()
            self._face = None
            try:
                self._update_ok_button()
            except Exception:
                pass

        # -- picks ---------------------------------------------------------
        def _after_pick_change(self):
            """Sync + status after the selection changed. The
            Distance field takes focus (P1 QA SF-4: typing goes
            straight there, no click on the field) — the counted
            flow is open, face click, type, OK."""
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()
            self._focus_param_field()

        def _try_face_pick(self, target, sub):
            """Apply a face pick; True when the face changed.

            Any planar face of a solid feature in this Body is a
            support (``offset_plane_face_reason``). A face already
            the support is a no-op (and sets no message — a late
            burst echo of the same click must not overwrite the
            status the real pick set, P10b/P10c). A face failing
            the rule is refused inline with the reason. A different
            face replaces the support.
            """
            if (self._face is not None
                    and self._same_obj(self._face[0], target)
                    and self._face[1] == sub):
                return False  # already the face
            reason = offset_plane_face_reason(self.body, target, sub)
            if reason is not None:
                self.status_label.setText(reason)
                return False
            self._face = (target, sub)
            return True

        def _on_canvas_pick(self, target, sub):
            if self._applying or self._closed:
                return
            sub = sub if isinstance(sub, str) else ""
            # Silently ignore picks on the panel's own plane: once
            # it recomputes, its preview face is coincident with the
            # picked face and a late notification of the click can
            # land on it (the P10b burst) — it is not a face pick
            # and must not overwrite the status the real pick set.
            if self._same_obj(target, self.feature):
                return
            if target.isDerivedFrom("Sketcher::SketchObject"):
                self.status_label.setText(
                    "Pick a model face — not a sketch.")
                return
            if getattr(target, "TypeId", "") == "PartDesign::Plane":
                self.status_label.setText(
                    "Pick a model face — not a datum plane.")
                return
            if (target.isDerivedFrom("App::Plane")
                    or target.isDerivedFrom("App::Line")):
                self.status_label.setText(
                    "Pick a model face on the solid — not an origin "
                    "plane or axis.")
                return
            if sub.startswith("Face"):
                if self._try_face_pick(target, sub):
                    self._after_pick_change()
                return
            if sub.startswith("Edge") or sub.startswith("Vertex"):
                self.status_label.setText(
                    "Click on a flat face — not an edge or a vertex.")
                return
            if sub == "" and target.isDerivedFrom("Part::Feature"):
                self.status_label.setText(
                    "Click a flat face on the solid — not the whole "
                    "object.")
                return
            self.status_label.setText(
                "Pick a planar face in %s." % self.body.Label)

        def _on_canvas_unpick(self, target, sub):
            if self._applying or self._closed:
                return
            if (self._face is not None
                    and self._same_obj(self._face[0], target)):
                self._face = None
                self._after_pick_change()

        # -- feature sync --------------------------------------------------
        def _resolved_operation(self):
            """("OffsetPlane", False) — an offset plane adds no solid
            and removes none, so the preview is the solid colour,
            not red (the Pattern/Mirror/Loft precedent)."""
            return ("OffsetPlane", False)

        def _sync_feature(self):
            """Make the feature object match the panel's input.

            With a face picked: AttachmentSupport = the face,
            MapMode = "FlatFace", AttachmentOffset.z = the signed
            distance (negative into the solid — the scope §1.1 sign
            rule), then recompute when live preview is on. The plane
            itself moves per keystroke either way: the stock Attacher
            updates its Placement synchronously on the property
            write, with no recompute (measured, P11 probe) — the
            recompute only updates dependent features, so "live
            preview off" never leaves the plane stale, only its
            dependents. With no face: clear the
            support (MapMode "Deactivated", offset zero) and do NOT
            recompute — the plane sits unattached at the origin,
            valid, waiting (an unattached plane is Valid, probe §2,
            so there is no error to surface). The Tip guard is
            cheap insurance: stock never advances the Tip to a datum
            plane (probe §2), but if it ever did, the solid Tip is
            restored here.
            """
            if self.feature is None:
                return
            if self._face is None:
                self._clear_apply_error()
                try:
                    self.feature.AttachmentSupport = []
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not clear the plane attachment: %s"
                        % exc)
                    return
                try:
                    self.feature.MapMode = "Deactivated"
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not set the plane MapMode to "
                        "Deactivated: %s" % exc)
                    return
                try:
                    self.feature.AttachmentOffset = App.Placement(
                        App.Vector(0, 0, 0), App.Rotation())
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not reset the plane offset: %s" % exc)
                    return
                self._apply_preview_color()
                return
            self._clear_apply_error()
            try:
                obj, sub = self._face
                self.feature.AttachmentSupport = [(obj, [sub])]
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not attach the plane (%s): %s"
                    % (self._face, exc))
                return
            try:
                self.feature.MapMode = "FlatFace"
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the plane MapMode to FlatFace: %s"
                    % exc)
                return
            try:
                self.feature.AttachmentOffset = App.Placement(
                    App.Vector(0, 0, self._signed_offset_mm()),
                    App.Rotation())
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the plane offset: %s" % exc)
                return
            self._apply_preview_color()
            try:
                if (self.body.Tip is not None
                        and self._same_obj(self.body.Tip, self.feature)
                        and self._tip_obj is not None):
                    self.body.Tip = self._tip_obj
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not restore the Tip to the solid: %s"
                    % exc)
                return
            if self.recompute_check.isChecked():
                try:
                    self.doc.recompute()
                except Exception:
                    pass

        def _is_valid(self):
            # Any planar face + any distance builds a valid plane
            # (distance 0 puts it on the face); the check is panel
            # state only — an unattached plane is Valid too (probe
            # §2), so feature validity cannot gate this panel.
            return self._face is not None

        def _build_failure_reason(self):
            """(builds, reason): the accept-time check. A face
            picked always builds (any planar face + any distance is
            a valid plane); without a face the panel refuses with
            the reason inline — the recompute-off backstop, where
            the live-preview check in ``_is_valid`` could not run
            (here it is panel state, so the backstop is trivial)."""
            if self._face is None:
                return (False, "Select a planar face in the canvas.")
            return (True, "")

        def _refresh_status(self):
            # Piece 9: the broken-profile early return — kept for
            # the shared shape (this panel has no profile sketch,
            # so the check always returns None here).
            if self._refresh_status_broken():
                return
            # F4 (D6): a commit-path write failed loudly — the status
            # shows the failure instead of the stale normal status.
            if self._refresh_status_apply_error():
                return
            self.operation_label.setText(
                "Operation: Offset Plane (a datum plane offset from "
                "a flat face)")
            self.selection_label.setText(self._selection_text())
            if self._face is None:
                msgs = ["Select a planar face in the canvas — the "
                        "plane is offset from that face."]
            elif not self.recompute_check.isChecked():
                # Measured (P11 probe): the Attacher moves the
                # plane's Placement synchronously on the property
                # write, with no recompute — so the plane DOES move
                # with live preview off; only dependent features
                # wait until OK. Say so, or the status lies.
                msgs = ["Live preview is off — the plane still "
                        "follows the distance (stock attachment), "
                        "but dependent features do not update "
                        "until OK."]
            else:
                dist = self.distance_spin.value()
                z = self._plane_z()
                direction = ("into the solid"
                             if not self.flip_check.isChecked()
                             else "out of the solid")
                if z is None:
                    msgs = ["Plane offset %.2f in from the face — "
                            "type a distance to move it live."
                            % dist]
                else:
                    msgs = ["Plane %.2f in %s — at z = %.1f mm. "
                            "Type a distance to move it live; Flip "
                            "reverses the direction."
                            % (dist, direction, z)]
            self.status_label.setText(" ".join(msgs))
            z = self._plane_z()
            if self._face is None:
                self.volume_label.setText("Plane: —")
            elif z is None:
                self.volume_label.setText(
                    "Plane: — (not placed yet)")
            elif not self.recompute_check.isChecked():
                self.volume_label.setText(
                    "Plane: z = %.1f mm (live preview off — "
                    "dependents stale)" % z)
            else:
                self.volume_label.setText("Plane: z = %.1f mm" % z)
            self._update_profile_button()
            self._update_ok_button()

        def accept(self):
            """OK, with the refusal reason said inline — and the Tip
            left on the solid.

            The base accept() recomputes and refuses when the
            feature is invalid (the recompute-off backstop — with
            live preview off, validity is stale, so OK stays usable
            and accept() is what catches a bad plane). A datum plane
            is Valid even unattached (probe §2), so validity alone
            cannot catch a missing face — the check here runs FIRST,
            on panel state: sync + recompute, then refuse with the
            reason inline when no face is picked. Only then does the
            base commit run. The Tip is already the solid (a datum
            plane never becomes the Tip, probe §2); if the base
            commit then refuses, the Tip is restored to the cached
            solid.
            """
            if self._face is not None:
                try:
                    self._sync_feature()
                except Exception:
                    pass
                try:
                    self.doc.recompute()
                except Exception:
                    pass
                try:
                    builds, reason = self._build_failure_reason()
                except Exception:
                    builds, reason = True, ""
                if not builds:
                    try:
                        self.status_label.setText(reason)
                    except Exception:
                        pass
                    return False
            ret = super().accept()
            if not ret:
                try:
                    if self._tip_obj is not None:
                        self.body.Tip = self._tip_obj
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not restore the Tip to the solid after "
                        "the refused OK: %s" % exc)
            return ret

        def reject(self):
            """Cancel: the base abort may not remove the feature.

            The timeline strip's 500 ms poll opens+commits its own
            "Tip forward" transaction while this panel's
            transaction is open; FreeCAD then treats the panel's
            transaction as committed (probe p10b_probe_txn: an
            inner open+commit makes a later outer abort a no-op),
            so the base abortTransaction removes nothing and the
            plane would leak. Verify the feature is gone after
            the base reject and remove it explicitly when it
            survived, restoring the Tip to the cached solid. (The
            already-torn-down / sketch-leave paths keep the
            feature deliberately — never remove there; this panel
            never leaves for sketch edit, so the leave branch is
            dead by construction.)
            """
            torn_down = bool(getattr(self, "_torn_down", False))
            leaving = bool(getattr(self, "_leaving_for_sketch", False))
            ret = super().reject()
            if torn_down or leaving:
                return ret
            try:
                feat = self.feature
                if (feat is not None
                        and self.doc.getObject(feat.Name) is not None):
                    self.doc.removeObject(feat.Name)
                    try:
                        if self._tip_obj is not None:
                            self.body.Tip = self._tip_obj
                    except Exception:
                        pass
                    try:
                        self.doc.recompute()
                    except Exception:
                        pass
            except Exception:
                pass
            return ret

        def _snapshot_params(self):
            try:
                return {"face": [self._face[0].Name, self._face[1]]
                        if self._face is not None else None,
                        "distance_in": float(
                            self.distance_spin.value()),
                        "flip": bool(self.flip_check.isChecked())}
            except Exception:
                return {"face": None, "distance_in": 0.0,
                        "flip": False}

        def _restore_params(self, params):
            try:
                face = params.get("face")
                if face:
                    obj = self.doc.getObject(face[0])
                    if obj is not None:
                        self._face = (
                            obj, face[1]
                            if isinstance(face[1], str) else "")
            except Exception:
                pass
            try:
                self.distance_spin.setValue(
                    float(params.get("distance_in", 0.0)))
            except Exception:
                pass
            try:
                self.flip_check.setChecked(bool(params.get("flip", False)))
            except Exception:
                pass

        def _focus_param_field(self):
            """Focus the Distance field (P1 QA SF-4: typing goes
            straight there once the face is picked)."""
            try:
                self.distance_spin.setFocus()
                self.distance_spin.selectAll()
            except Exception:
                pass


    # -- Piece 12: guided Split Body return preset -----------------------
    # Set by _reopen_split_body_after_offset_plane when the P11 panel
    # opened from this panel's inline "create offset plane" offer
    # closes: {"body": <name>, "tool": <new plane name or None>}.
    # The command consumes "body"; the panel consumes "tool" in
    # __init__ and clears the preset. _SPLIT_BODY_RETURN is the
    # request the offer records before closing this panel.
    _SPLIT_BODY_PRESET = None
    _SPLIT_BODY_RETURN = None
    _split_plane_watcher = None

    class GuidedSplitBodyPanel(GuidedPanelBase):
        """Python TaskDialog driving PartDesign::Pocket (Piece 12).

        The MODIFY Split Body from the Modern usage recording (§2
        Split Body, ~145-152 s, ~7 s, ~6-7 clicks): MODIFY → Split
        Body. Panel: "Body to Split" (Body1 clicked — the whole
        model highlights blue), "Splitting Tool(s)" (the offset
        plane clicked), "Extend Splitting Tool(s)" checkbox. Preview
        colours the two sides: blue = keep, red = split off. OK.
        The cap is gone — the shell becomes a flat annulus face —
        and Body2 (the small sphere) is untouched.

        Behaviour:

        * The dialog opens EMPTY: Body defaults to the active Body
          (shown explicitly, changeable by clicking another body
          in-canvas), Splitting Tool "Select", OK GREYED until a
          tool is picked (recording §4 C-3/C-5). It never errors on
          incomplete input — it waits. The tool is picked INSIDE
          the panel, in the canvas.
        * Tool rule: a datum plane (normally the P11 plane) in this
          Body, or a planar face of a solid feature in this Body
          (``split_tool_reason``). A non-planar face, an edge /
          vertex / whole-object pick, a sketch, an origin plane /
          axis, a cross-Body plane/face, or a plane in another Body
          is refused inline with the reason — never a recompute
          error. The panel's own Pocket / profile sketch are
          silently ignored as pick targets (the P10b burst).
        * The split is a Pocket UpToFace, not a true split (scope
          §2.1-2.2): there is no PartDesign::Split feature. The
          committed feature carries Label "Split Body" while its
          TypeId stays PartDesign::Pocket (architect condition 1;
          Neal's option-(a) decision, Dec 5). The profile is a
          sketch covering the FULL cross-section (Q-P12b): the face
          profile is valid for block-like models only — on the P0
          corpus model it removes only 500 mm^3 and leaves the
          cylinder's wings above the plane (kept 2856.1945, zmax
          10.0), while the full-cross-section sketch achieves the
          true flat split (kept 2549.1021, zmax 5.0). The sketch is
          panel-internal scaffolding: created by the panel, rebuilt
          when the tool changes, removed on Cancel / Body change,
          kept (as the Pocket's Profile) on OK.
        * Cap side / keep side: the tool plane's normal points at
          the cap (the support face's outward normal for a FlatFace
          datum plane, the face's outward normal for a face). The
          Pocket removes the material on the +normal side; the keep
          side is -normal. The profile sketch sits on a plane
          parallel to the tool plane beyond the Body's extreme
          extent on the cap side.
        * Extend Splitting Tool(s): shown for Modern parity, but
          DISABLED with the reason stated (architect condition 2):
          for a datum-plane tool it is a no-op — the plane's shape
          is already infinite, so there is nothing to extend. Never
          shown as a working control when it is a no-op.
        * Preview — blue = keep, red = split off (Q-P12a): the
          kept solid is the Pocket's own preview with PreviewColor
          blue; the split-off cap is a transient red transparent
          Coin overlay (tessellated SoIndexedFaceSet under the
          active view's scene-graph root — the P4 gap-marker
          pattern, no document object, nothing pickable), computed
          by a transient SplitAPI.slice. The status text carries
          the keep / split-off volumes. If pivy or the scene graph
          is unavailable the overlay is skipped silently and the
          Pocket preview + volumes are the preview (the Q-P12a
          fallback).
        * A tool plane that does not intersect the target Body gives
          the inline warning "The plane misses the body — nothing
          would be removed" and OK stays greyed (same rule as the
          P6 Pocket direction warning) instead of a silently
          succeeding Pocket that removes nothing.
        * No datum plane in the document → the Splitting Tool row
          offers "Create offset plane…" inline: it closes this
          panel (clean Cancel), opens the P11 panel, and re-opens
          this panel with the new plane already the tool (the P5
          return-watcher pattern).
        * OK commits the Pocket as a feature of the target Body;
          Cancel aborts cleanly, deleting nothing (the transient
          Pocket, the profile sketch and the overlay are removed;
          the Tip is restored to the solid). After OK the flow stays
          open (P7): the cap is already gone — there is no separate
          cap-delete step in v1, and the panel says so rather than
          leaving the user hunting for a cap object that does not
          exist.
        * No profile section, no region list, no gap section, no
          sketch edit from this panel: the profile sketch is
          internal. Timeline Edit falls back to the guided Pocket
          panel (PartDesign::Pocket maps to "pocket" — the P10a
          Shell precedent); the kind-map entry "splitbody" exists
          for the snapshot round-trip.
        """

        def __init__(self, doc, body, feature):
            super().__init__(doc, body, feature)
            self._command_name = "Modern Split Body"
            self._panel_kind = "splitbody"
            # Shared-base profile state (no sketch is ever picked
            # here, but the base helpers read these — keep them
            # None/empty so no profile section ever fires).
            self.sketch = None
            self._subs = []
            self._edit_sketch = None  # no sketch edit from this panel
            # The splitting tool: None, ("plane", obj), or
            # ("face", (obj, subname-string)).
            self._tool = None
            # Panel-internal scaffolding: the full-cross-section
            # profile sketch (the Pocket's Profile) and the transient
            # preview (keep_mm3, off_mm3) + off-solid shape.
            self._profile_sketch = None
            self._preview = (None, None)
            self._preview_off_shape = None
            # No per-panel pick queue: the base observer defers
            # canvas picks out of the pick traversal (see
            # _GuidedPickObserver) — P12's own singleShot queue was
            # removed (SF-1 correction: a second hop made the panel
            # land one gate-step behind).
            # Burst guard (P10b/P10c precedent): the (object Name,
            # subelement, monotonic time) of the last PROCESSED pick.
            # One click can deliver a burst of notifications — the
            # echo can arrive 0.44 s later (delivered at the next
            # qWait/updateGui, past the original 0.35 s window), so
            # an identical pick inside 1.5 s is an echo, not a new
            # pick, and is dropped. It matters here because a body
            # pick auto-advances the armed row to "tool": a late echo
            # of the body click, processed after the user re-arms the
            # body row, would re-pick on the wrong row (GUI gate:
            # the sphere click landed as a "not flat" tool refusal).
            # A deliberate re-click of the same pick inside the
            # window is swallowed once and works on retry; a pick of
            # a DIFFERENT object always passes through.
            self._suppress_pick = None
            # The red-cap Coin overlay (Q-P12a): node + the root it
            # was added to, so teardown removes exactly it.
            self._preview_overlay_node = None
            self._preview_overlay_root = None
            # Which pick the selection mirror last showed ("body" /
            # "tool"); the mirror highlights the body or the tool.
            self._last_pick = "tool"
            # Both pick rows need the solid VISIBLE (hide_solid=
            # False — a body pick and a face pick both need it, the
            # opposite of the sketch panels).
            self._register_pick_row("body", hide_solid=False)
            self._register_pick_row("tool", hide_solid=False)
            self._build_form()
            self._set_pick_row("tool")
            # P12 return preset (inline "create offset plane"): a
            # plane created by the P11 panel just now arrives
            # pre-picked as the tool; the Body was restored by the
            # command. The preset is cleared on read.
            global _SPLIT_BODY_PRESET
            preset = _SPLIT_BODY_PRESET
            _SPLIT_BODY_PRESET = None
            if preset:
                try:
                    tool_name = preset.get("tool")
                    if tool_name:
                        plane = self.doc.getObject(tool_name)
                        if (plane is not None
                                and plane.TypeId == "PartDesign::Plane"):
                            self._tool = ("plane", plane)
                except Exception:
                    pass
            if self._tool is not None:
                self._last_pick = "tool"
                self._sync_feature()
                self._sync_region_selection()
            self._update_ok_button()
            self._refresh_status()
            try:
                self.feature.ViewObject.showPreview(True)
            except Exception:
                pass
            self._apply_pick_visibility()
            # Seed the timeline poll with the open state (unprofiled
            # Pocket, Tip on the solid) so its next tick does not
            # treat the panel's own feature as an out-of-strip edit
            # (see _seed_poll_snapshot).
            self._seed_poll_snapshot()

        # -- base solid -------------------------------------------------
        def _base_shape(self):
            """The solid under edit: the Pocket's BaseFeature shape
            (the solid before this feature — the Pocket is the Tip,
            so the Tip's shape is the Pocket's own, not the solid's).
            None in an empty Body, where there is no solid to
            split."""
            if self.feature is None:
                return None
            try:
                base = self.feature.BaseFeature
            except Exception:
                base = None
            if base is None:
                return None
            try:
                shape = base.Shape
            except Exception:
                return None
            if shape is None or shape.isNull():
                return None
            return shape

        def _base_volume(self):
            """The base solid's volume, or None."""
            try:
                shape = self._base_shape()
                if shape is None:
                    return None
                return float(shape.Volume)
            except Exception:
                return None

        def _seed_poll_snapshot(self):
            """Re-seed the timeline poll's per-solid snapshot for this
            Body (ModernDisplayTimeline.seed_poll_snapshot) so the
            poll never treats the panel's own in-progress Pocket as
            an out-of-strip edit. The panel edits the Pocket's scalar
            properties as the tool is picked — without a fresh seed
            after each edit the poll's next tick treats it as an
            out-of-strip edit and rolls the Tip forward in a separate
            transaction, racing the panel's recompute/overlay and
            (GUI probe 5) segfaulting FreeCAD. The seed is the timeline's own
            designed entry point ('call it before any out-of-strip
            edit is expected'); it is cheap and synchronous, and it
            runs inside the panel's own call stack, so the poll
            timer cannot interleave between the property sets and
            the seed. Guarded: headless (no timeline dock) is a
            no-op."""
            try:
                import ModernDisplayTimeline as Timeline
                Timeline.seed_poll_snapshot(self.body)
            except Exception:
                pass

        def _doc_has_plane(self):
            """True when the document has any PartDesign::Plane
            (the inline "create offset plane" offer shows only
            when there is none)."""
            try:
                return any(o.TypeId == "PartDesign::Plane"
                           for o in self.doc.Objects)
            except Exception:
                return False

        # -- form -------------------------------------------------------
        def _build_form(self):
            form = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(form)

            title = QtWidgets.QLabel("<b>Modern Split Body</b>")
            layout.addWidget(title)

            # Target Body (architect SF-5): the panel shows which
            # Body it targets — and offers the picker below (Piece
            # 8) when several Bodies exist and none is active.
            self.body_label = QtWidgets.QLabel(
                "Body: %s" % self.body.Label)
            layout.addWidget(self.body_label)
            # Piece 8: the Body picker row (shown only when the
            # target is ambiguous — several Bodies, none active).
            layout.addWidget(self._create_body_picker_section())

            self.status_label = QtWidgets.QLabel()
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # Body to Split — Modern: "Select" until a Body is
            # picked in-canvas; defaults to the active Body, shown
            # explicitly, changeable by clicking another body.
            layout.addWidget(QtWidgets.QLabel("Body to Split:"))
            body_row = QtWidgets.QHBoxLayout()
            self.body_btn = QtWidgets.QPushButton(self.body.Label)
            self.body_btn.setToolTip(
                "The Body this split targets. Click to arm body "
                "picking, then click a body in the canvas — the "
                "whole model highlights blue. Other bodies are "
                "untouched by construction.")
            self.body_btn.clicked.connect(self._on_body_button)
            body_row.addWidget(self.body_btn, 1)
            layout.addLayout(body_row)

            # Splitting Tool(s) — Modern: "Select" until a datum
            # plane or a planar face is picked in-canvas.
            layout.addWidget(QtWidgets.QLabel("Splitting Tool(s):"))
            tool_row = QtWidgets.QHBoxLayout()
            self.tool_btn = QtWidgets.QPushButton("Select")
            self.tool_btn.setToolTip(
                "Click a datum plane (normally the offset plane) "
                "or a planar face in the canvas. The tool is what "
                "the split cuts up to.")
            self.tool_btn.clicked.connect(self._on_tool_button)
            tool_row.addWidget(self.tool_btn, 1)
            self.tool_clear_btn = QtWidgets.QPushButton("Clear")
            self.tool_clear_btn.setToolTip(
                "Clear the picked splitting tool.")
            self.tool_clear_btn.clicked.connect(
                self._on_clear_tool)
            tool_row.addWidget(self.tool_clear_btn)
            layout.addLayout(tool_row)
            # The shared snapshot code reads operation_combo, and
            # the shared profile helpers read clear_btn /
            # profile_btn — keep the aliases so no base helper ever
            # sees a missing attribute.
            self.clear_btn = self.tool_clear_btn
            self.profile_btn = self.tool_btn
            # Inline "create offset plane" offer — shown only when
            # the document has no datum plane yet.
            self.create_plane_btn = QtWidgets.QPushButton(
                "Create offset plane…")
            self.create_plane_btn.setToolTip(
                "No datum plane in this document yet — open the "
                "guided Offset Plane panel; when it closes, this "
                "Split Body panel re-opens with the new plane "
                "already the tool.")
            self.create_plane_btn.clicked.connect(
                self._on_create_offset_plane)
            layout.addWidget(self.create_plane_btn)

            # Extend Splitting Tool(s) — shown for Modern parity,
            # DISABLED with the reason stated (architect condition
            # 2): for a datum-plane tool it is a no-op, and v1 does
            # not implement it for face tools either. Never shown
            # as a working control when it is a no-op.
            self.extend_check = QtWidgets.QCheckBox(
                "Extend Splitting Tool(s)")
            self.extend_check.setEnabled(False)
            self.extend_check.setToolTip(
                "Shown for Modern parity. In this version Extend "
                "is a no-op — see the reason below.")
            layout.addWidget(self.extend_check)
            self.extend_reason_label = QtWidgets.QLabel()
            self.extend_reason_label.setWordWrap(True)
            layout.addWidget(self.extend_reason_label)

            # Preview readout — blue = keep, red = split off.
            self.preview_label = QtWidgets.QLabel()
            self.preview_label.setWordWrap(True)
            layout.addWidget(self.preview_label)

            # Selection readout — what is picked.
            self.selection_label = QtWidgets.QLabel()
            self.selection_label.setWordWrap(True)
            layout.addWidget(self.selection_label)

            # Operation row — a Split Body is always a split; the
            # combo exists (disabled, single entry) so the shared
            # snapshot code, which reads operation_combo, keeps
            # working.
            op_row = QtWidgets.QHBoxLayout()
            op_row.addWidget(QtWidgets.QLabel("Operation:"))
            self.operation_combo = QtWidgets.QComboBox()
            self.operation_combo.addItems(["Split Body"])
            self.operation_combo.setEnabled(False)
            op_row.addWidget(self.operation_combo, 1)
            layout.addLayout(op_row)
            self.operation_label = QtWidgets.QLabel()
            self.operation_label.setWordWrap(True)
            layout.addWidget(self.operation_label)

            self.recompute_check = QtWidgets.QCheckBox(
                "Recompute on change (live preview)")
            self.recompute_check.setChecked(True)
            self.recompute_check.setToolTip(
                "When off, parameter edits do nothing visible until "
                "OK — the stock panel goes dead the same way (S13).")
            self.recompute_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.recompute_check)

            # Kept-volume readout (the P1 volume label: what the
            # Body holds after the split).
            self.volume_label = QtWidgets.QLabel()
            layout.addWidget(self.volume_label)

            # The cap note (scope §2.3 step 5): after OK the cap is
            # already gone — there is no separate cap-delete step
            # in v1, and the panel says so.
            cap_note = QtWidgets.QLabel(
                "After OK the cap is already gone — there is no "
                "separate cap-delete step.")
            cap_note.setWordWrap(True)
            layout.addWidget(cap_note)

            layout.addStretch(1)

            self.form = form

        # -- selection text / buttons -----------------------------------
        def _selection_text(self):
            return ("Body: %s · Tool: %s"
                    % (self.body.Label, split_tool_label(self._tool)))

        def _update_profile_button(self):
            """Both pick buttons follow the picks (the shared base's
            version is profile/sketch shaped, so this panel
            overrides it — no region list or gap section exists
            here)."""
            try:
                self.body_btn.setText(self.body.Label)
            except Exception:
                pass
            if self._tool is None:
                self.tool_btn.setText("Select")
            else:
                try:
                    self.tool_btn.setText(
                        split_tool_label(self._tool))
                except Exception:
                    self.tool_btn.setText("Tool")
            try:
                self.tool_clear_btn.setEnabled(self._tool is not None)
            except Exception:
                pass

        def _same_obj(self, a, b):
            """True when ``a`` and ``b`` are the same document
            object. FreeCAD returns a fresh Python wrapper per
            fetch, so ``is`` / ``==`` on the wrappers is False for
            the same object (P8) — compare by Name."""
            if a is None or b is None:
                return False
            try:
                return a.Name == b.Name
            except Exception:
                return False

        def _sync_region_selection(self):
            """Mirror the panel's pick into the 3D view, so the
            picked body / tool highlights blue exactly like a canvas
            click (and Clear clears the highlight). The observer
            echo is suppressed with ``_applying`` — and a late echo
            of the same pick is a no-op in the ``_try_*_pick``
            handlers anyway (the P10b/P10c burst)."""
            if Gui is None:
                return
            self._applying = True
            try:
                try:
                    Gui.Selection.clearSelection()
                except Exception:
                    pass
                if self._last_pick == "body":
                    try:
                        Gui.Selection.addSelection(self.body)
                    except Exception:
                        pass
                elif self._tool is not None:
                    try:
                        if self._tool[0] == "plane":
                            Gui.Selection.addSelection(
                                self._tool[1], "Face1")
                        else:
                            Gui.Selection.addSelection(
                                self._tool[1][0], self._tool[1][1])
                    except Exception:
                        pass
            finally:
                self._applying = False

        # -- scaffolding --------------------------------------------------
        def _remove_profile_sketch(self):
            """Remove the panel-internal profile sketch, if it is
            still in the document. Never called on the OK path —
            the sketch is the committed Pocket's Profile there."""
            sk = self._profile_sketch
            self._profile_sketch = None
            if sk is None:
                return
            try:
                if self.doc.getObject(sk.Name) is not None:
                    self.doc.removeObject(sk.Name)
            except Exception:
                pass

        def _remove_preview_overlay(self):
            """Remove the red-cap Coin overlay node, if it is still
            attached. No document object is involved (Q-P12a)."""
            node = getattr(self, "_preview_overlay_node", None)
            root = getattr(self, "_preview_overlay_root", None)
            self._preview_overlay_node = None
            self._preview_overlay_root = None
            if node is None or root is None:
                return
            try:
                root.removeChild(node)
            except Exception:
                pass

        def _sync_preview_overlay(self):
            """Red transparent cap overlay (Q-P12a): the split-off
            solid tessellated into a Coin SoIndexedFaceSet under the
            active view's scene-graph root — the P4 gap-marker
            pattern, no document object, nothing pickable. The kept
            solid is the Pocket's own preview in blue (see
            ``_apply_preview_color``). Falls back silently to the
            Pocket preview + volumes when pivy or the scene graph
            is unavailable."""
            self._remove_preview_overlay()
            if Gui is None or self._preview_off_shape is None:
                return
            coin = _coin_module()
            if coin is None:
                return
            try:
                verts, tris = self._preview_off_shape.tessellate(0.1)
            except Exception:
                return
            if not verts or not tris:
                return
            root = None
            try:
                root = Gui.ActiveDocument.ActiveView.getSceneGraph()
            except Exception:
                root = None
            if root is None:
                # Fallback: the feature's own view root (the P4
                # gap-marker attachment point).
                try:
                    root = self.feature.ViewObject.RootNode
                except Exception:
                    root = None
            if root is None:
                return
            try:
                group = coin.SoGroup()
                # The overlay must never eat canvas picks: the cap
                # sits on top of the solid, and a pick swallowed by
                # it would leave a body/tool click selecting nothing
                # (GUI probe — the body click selected [] with the
                # overlay up). UNPICKABLE lets the pick ray pass
                # through to the solid behind it.
                pick = coin.SoPickStyle()
                try:
                    pick.style = coin.SoPickStyle.UNPICKABLE
                except Exception:
                    pass
                group.addChild(pick)
                mat = coin.SoMaterial()
                mat.diffuseColor.setValue(1.0, 0.0, 0.0)
                mat.transparency.setValue(0.5)
                coords = coin.SoCoordinate3()
                coords.point.setValues(
                    [(float(v.x), float(v.y), float(v.z))
                     for v in verts])
                faces = coin.SoIndexedFaceSet()
                idx = []
                for tri in tris:
                    idx.extend((int(tri[0]), int(tri[1]),
                                int(tri[2]), -1))
                faces.coordIndex.setValues(idx)
                group.addChild(mat)
                group.addChild(coords)
                group.addChild(faces)
                root.addChild(group)
                self._preview_overlay_node = group
                self._preview_overlay_root = root
            except Exception:
                self._preview_overlay_node = None
                self._preview_overlay_root = None

        # -- pick-row buttons --------------------------------------------
        def _on_body_button(self):
            self._set_pick_row("body")
            self.status_label.setText(
                "Click a body in the canvas — the whole solid "
                "highlights blue. Click another body to change the "
                "target.")

        def _on_tool_button(self):
            self._set_pick_row("tool")
            self.status_label.setText(
                "Click a datum plane or a planar face in the "
                "canvas.")

        def _on_clear_tool(self):
            if self._tool is None:
                return
            self._tool = None
            self._set_pick_row("tool")
            self._after_pick_change()

        def _on_create_offset_plane(self):
            """Inline "create offset plane" offer: close this panel
            (clean Cancel — the transient Pocket is removed), open
            the P11 panel, and return with the new plane already
            the tool (the P5 return-watcher pattern). The request
            is recorded in _SPLIT_BODY_RETURN before the close;
            _launch_offset_plane_for_split retries the P11 open
            until this panel's close has landed."""
            global _SPLIT_BODY_PRESET, _SPLIT_BODY_RETURN
            try:
                planes_before = [o.Name for o in self.doc.Objects
                                 if o.TypeId == "PartDesign::Plane"]
            except Exception:
                planes_before = []
            _SPLIT_BODY_RETURN = {"body": self.body.Name,
                                  "planes_before": planes_before,
                                  "doc": self.doc.Name}
            _SPLIT_BODY_PRESET = None
            self.reject()
            # The dialog does NOT close itself on a programmatic
            # reject() (P1/P5 pattern) — close it explicitly, or the
            # P11 showDialog fails with "Active task dialog found".
            try:
                Gui.Control.closeDialog()
            except Exception:
                pass
            QtCore.QTimer.singleShot(
                100, _launch_offset_plane_for_split)

        def _clear_input_for_body_change(self):
            """Piece 8: the picked tool belonged to the old Body —
            drop it with the profile sketch and the overlay (the
            feature re-syncs empty in _retarget_body)."""
            super()._clear_input_for_body_change()
            self._tool = None
            self._preview = (None, None)
            self._preview_off_shape = None
            self._remove_profile_sketch()
            self._remove_preview_overlay()
            try:
                self._update_ok_button()
            except Exception:
                pass

        # -- picks ---------------------------------------------------------
        def _after_pick_change(self, pick=None):
            """Sync + status after the selection changed. After a
            body pick the armed row moves on to the tool (the next
            input needed — the P1 auto-focus pattern); after a tool
            pick the row stays on the tool (re-picking replaces
            it)."""
            self._sync_feature()
            self._sync_region_selection()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()
            if pick == "body":
                self._set_pick_row("tool")

        def _try_body_pick(self, target, sub):
            """Apply a body pick; ("retargeted" | "confirmed" |
            "refused"). A click on any solid feature of a Body picks
            that Body; a click on the Body itself (tree) picks it
            directly. A click on the panel's own Pocket resolves to
            this Body (the Pocket IS the Tip — the visible solid)."""
            new_body = None
            if getattr(target, "TypeId", "") == "PartDesign::Body":
                new_body = target
            elif self._same_obj(target, self.feature):
                new_body = self.body
            else:
                try:
                    new_body = feature_parent_body(target)
                except Exception:
                    new_body = None
            if new_body is None:
                self.status_label.setText(
                    "Click a solid in the canvas to pick its Body — "
                    "not a datum plane, a sketch, or an origin "
                    "feature.")
                return "refused"
            if self._same_obj(new_body, self.body):
                self._last_pick = "body"
                return "confirmed"
            old_body = self.body
            if not self._retarget_body(new_body):
                return "refused"
            # _retarget_body synced + refreshed itself with the
            # shared "pick a profile" wording — say the P12 version.
            self._set_pick_row("tool")
            try:
                self.status_label.setText(
                    "Target Body is now %s — pick a splitting tool "
                    "(the previous tool belonged to %s)."
                    % (new_body.Label, old_body.Label))
            except Exception:
                pass
            self._last_pick = "body"
            return "retargeted"

        def _try_tool_pick(self, tool):
            """Apply a tool pick; True when the tool changed.

            A tool already the tool is a no-op (and sets no message
            — a late burst echo of the same click must not overwrite
            the status the real pick set, P10b/P10c). A tool failing
            the rule is refused inline with the reason. A different
            tool replaces the tool.
            """
            if self._tool is not None and self._tool[0] == tool[0]:
                if tool[0] == "plane" and self._same_obj(
                        self._tool[1], tool[1]):
                    return False
                if tool[0] == "face" and self._same_obj(
                        self._tool[1][0], tool[1][0]) \
                        and self._tool[1][1] == tool[1][1]:
                    return False
            if tool[0] == "plane":
                reason = split_tool_reason(self.body, tool[1], "Face1")
            else:
                reason = split_tool_reason(self.body, tool[1][0],
                                           tool[1][1])
            if reason is not None:
                self.status_label.setText(reason)
                return False
            self._tool = tool
            return True

        def _on_canvas_pick(self, target, sub):
            if self._applying or self._closed:
                return
            # No deferral here: the base observer already defers the
            # pick out of the pick traversal (singleShot(0) — see
            # _GuidedPickObserver), so this handler runs outside any
            # traversal and may do scene-graph work directly. A
            # second singleShot hop here made the panel land one
            # gate-step behind (the refusal statuses lagged one pick
            # — P12 GUI gate, Dec 6, SF-1) — so P12's own queue is
            # gone; the observer's is the only deferral.
            # Burst guard: an identical pick inside 1.5 s of the last
            # PROCESSED pick is the same click's late echo — drop it.
            try:
                sup = self._suppress_pick
                if sup is not None:
                    import time as _time
                    if (target.Name == sup[0]
                            and (sub if isinstance(sub, str) else "")
                            == sup[1]
                            and _time.monotonic() - sup[2] < 1.5):
                        return
            except Exception:
                pass
            self._handle_canvas_pick(target,
                                     sub if isinstance(sub, str) else "")
            try:
                import time as _time
                self._suppress_pick = (target.Name,
                                       sub if isinstance(sub, str) else "",
                                       _time.monotonic())
            except Exception:
                pass

        def _handle_canvas_pick(self, target, sub):
            if self._current_pick_row == "body":
                # Silently ignore picks on the panel's own profile
                # sketch (it is hidden, but a late notification of
                # a click can land on it — the P10b burst).
                if (self._profile_sketch is not None
                        and self._same_obj(target, self._profile_sketch)):
                    return
                result = self._try_body_pick(target, sub)
                if result == "confirmed":
                    self._after_pick_change(pick="body")
                elif result == "retargeted":
                    # _retarget_body synced + refreshed itself (status
                    # text included) — only the 3D selection mirror
                    # still shows the old tool. Re-mirror it onto the
                    # new Body (_last_pick is "body" by now, so the
                    # mirror selects the new Body, not the old tool).
                    self._sync_region_selection()
                return
            # Row "tool".
            # Silently ignore picks on the panel's own Pocket and
            # profile sketch: once the Pocket recomputes, a late
            # notification of the click can land on it (the P10b
            # burst) — it is not a tool pick and must not overwrite
            # the status the real pick set.
            if self._same_obj(target, self.feature):
                return
            if (self._profile_sketch is not None
                    and self._same_obj(target, self._profile_sketch)):
                return
            if getattr(target, "TypeId", "") == "PartDesign::Body":
                self.status_label.setText(
                    "Click a datum plane or a planar face — not the "
                    "Body itself. (Use the Body row to change the "
                    "target.)")
                return
            if target.isDerivedFrom("Sketcher::SketchObject"):
                self.status_label.setText(
                    "Pick a datum plane or a planar face — not a "
                    "sketch.")
                return
            if getattr(target, "TypeId", "") == "PartDesign::Plane":
                if self._try_tool_pick(("plane", target)):
                    self._last_pick = "tool"
                    self._after_pick_change()
                return
            if (target.isDerivedFrom("App::Plane")
                    or target.isDerivedFrom("App::Line")):
                self.status_label.setText(
                    "Pick a datum plane or a planar face — not an "
                    "origin plane or axis.")
                return
            if sub.startswith("Face"):
                if self._try_tool_pick(("face", (target, sub))):
                    self._last_pick = "tool"
                    self._after_pick_change()
                return
            if sub.startswith("Edge") or sub.startswith("Vertex"):
                self.status_label.setText(
                    "Click on a datum plane or a flat face — not an "
                    "edge or a vertex.")
                return
            if sub == "" and target.isDerivedFrom("Part::Feature"):
                self.status_label.setText(
                    "Click a flat face on the solid — not the whole "
                    "object.")
                return
            self.status_label.setText(
                "Pick a datum plane or a planar face in %s."
                % self.body.Label)

        def _on_canvas_unpick(self, target, sub):
            if self._applying or self._closed:
                return
            # Same as _on_canvas_pick: no deferral here — the base
            # observer already defers unpicks out of the traversal.
            self._handle_canvas_unpick(
                target, sub if isinstance(sub, str) else "")

        def _handle_canvas_unpick(self, target, sub):
            if self._tool is None:
                return
            if self._tool[0] == "plane" and self._same_obj(
                    target, self._tool[1]):
                self._tool = None
                self._after_pick_change()
            elif self._tool[0] == "face" and self._same_obj(
                    target, self._tool[1][0]):
                self._tool = None
                self._after_pick_change()

        # -- feature sync --------------------------------------------------
        def _resolved_operation(self):
            """("Cut", False) — a split removes material (the cap),
            so the preview is the Cut colour family; the blue is
            applied by _apply_preview_color (Modern: blue = keep)."""
            return ("Cut", False)

        def _apply_preview_color(self):
            """Blue = keep (Modern): once the tool is picked and the
            plane cuts, the Pocket preview shows the kept solid in
            blue; the split-off cap is the red Coin overlay. Before
            that, the base behaviour (solid colour)."""
            if self.feature is None:
                return
            if (self._tool is not None
                    and self._preview[0] is not None):
                try:
                    vobj = self.feature.ViewObject
                    if vobj is not None:
                        vobj.PreviewColor = (0.25, 0.45, 1.0)
                        return
                except Exception:
                    pass
            super()._apply_preview_color()

        def _apply_pick_visibility(self):
            """Sync-state-aware show-row visibility (overrides the
            base). The BaseFeature (the solid) is forced visible ONLY
            while the Pocket is unsynced — no tool picked, or the
            plane misses — because then there is no preview to show
            the solid (an unprofiled Pocket left as the Tip hides it
            behind it; PartDesign shows only the Tip). Once synced,
            the Pocket's preview shows the cut and the forcing is
            released, so the full block does not double-display over
            the cut. The base one-shot hide fires once and then the
            set sticks (P2 dbg4); the poll is seeded so it never
            re-hides the solid (see _seed_poll_snapshot). Called on
            every row change (base) and at the end of every
            _sync_feature branch."""
            if self._tool is not None and self._preview[0] is not None:
                self._restore_shown_for_pick()
                return
            super()._apply_pick_visibility()

        def _sync_feature(self):
            """Make the feature object match the panel's input.

            With a tool picked: the transient slice (the preview)
            decides whether the plane cuts. When it does, the
            profile sketch is rebuilt covering the full
            cross-section (Q-P12b) and the Pocket is set Profile /
            Type UpToFace / UpToFace = the tool, Label "Split Body"
            — then recompute when live preview is on. When the plane
            misses, the Pocket is NOT synced (a profile beyond the
            Body's far extent would cut the whole Body, which is not
            a split) — it stays unprofiled and the warning + greyed
            OK speak instead. The profile link is cleared BEFORE the
            old sketch is removed, so the intermediate recompute
            inside the sketch creation never sees the Pocket
            pointing at a deleted object. The profile sketch is
            hidden (it is scaffolding, not user geometry). With no
            tool (or no solid): clear the profile link and drop the
            scaffolding, and do NOT recompute — the Pocket sits
            unprofiled and invalid, waiting (an unprofiled Pocket
            is invalid, so there is no silent success to surface).
            The Tip stays the Pocket throughout — there is NO Tip
            dance here: an explicit Tip move inside the panel's
            transaction segfaults FreeCAD on abort (GUI probe 8),
            so the panel never moves the Tip. The solid stays
            visible while the Pocket is unsynced through the
            show-row forcing (_apply_pick_visibility override: the
            BaseFeature is forced visible while there is no preview
            to show the solid, and released once the synced preview
            shows the cut — else the full block would double-display
            over it). An unprofiled Pocket left as the Tip hides the
            solid behind it (PartDesign shows only the Tip) unless
            the forcing holds it visible; the forcing sticks once the
            one-shot hide has fired (P2 dbg4) and the poll is seeded
            so it never re-hides it (see _seed_poll_snapshot).
            """
            if self.feature is None:
                return
            # F4 (D6): a fresh sync starts clean — a fixed input
            # must not stay refused by a stale failure.
            self._clear_apply_error()
            base = self._base_shape()
            if self._tool is None or base is None:
                # Clear the links: a stale UpToFace to the old
                # body's tool would be a cross-Body link after a
                # retarget (Body2 linking to Body1's Pad — GUI
                # probe 5), and a stale Type="UpToFace" with no
                # UpToFace is a dangling state.
                try:
                    self.feature.Profile = None
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not clear the split Profile link: %s"
                        % exc)
                    return
                try:
                    self.feature.UpToFace = None
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not clear the split UpToFace link: %s"
                        % exc)
                    return
                try:
                    self.feature.Type = "Length"
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not reset the split Type: %s" % exc)
                    return
                self._remove_profile_sketch()
                self._remove_preview_overlay()
                self._preview = (None, None)
                self._preview_off_shape = None
                # No preview to show the solid: force the
                # BaseFeature visible (see _apply_pick_visibility).
                self._apply_pick_visibility()
                self._apply_preview_color()
                self._seed_poll_snapshot()
                return
            # Preview (transient slice) first: it gates the commit.
            # A plane that misses the Body MUST NOT sync the Pocket:
            # a profile sketch beyond the Body's far extent would
            # cut the whole Body, which is not a split — the Pocket
            # stays unprofiled (invalid, Body unchanged) and the
            # warning + greyed OK speak instead.
            keep, off = split_preview_pieces(base, self._tool)
            if keep is None or off is None:
                # Same link hygiene as the no-tool branch above:
                # clear the links before moving the Tip back onto
                # the solid (a stale UpToFace would be a cross-Body
                # link after a retarget).
                try:
                    self.feature.Profile = None
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not clear the split Profile link: %s"
                        % exc)
                    return
                try:
                    self.feature.UpToFace = None
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not clear the split UpToFace link: %s"
                        % exc)
                    return
                try:
                    self.feature.Type = "Length"
                except Exception as exc:  # noqa: BLE001 - loud (F4)
                    self._report_apply_error(
                        "Could not reset the split Type: %s" % exc)
                    return
                self._remove_profile_sketch()
                self._remove_preview_overlay()
                self._preview = (None, None)
                self._preview_off_shape = None
                self._apply_pick_visibility()
                self._apply_preview_color()
                self._seed_poll_snapshot()
                return
            try:
                self._preview = (float(keep.Volume),
                                 float(off.Volume))
            except Exception:
                self._preview = (None, None)
            self._preview_off_shape = off
            # Profile sketch covering the full cross-section (Q-P12b).
            # It is created (and the old one removed) BEFORE the Tip
            # moves — the sketch itself is not a link yet.
            try:
                self.feature.Profile = None
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not clear the split Profile link: %s" % exc)
                return
            self._remove_profile_sketch()
            sk = None
            try:
                sk, _maxd = create_split_profile(
                    self.doc, self.body, self._tool, base)
                self._profile_sketch = sk
                try:
                    if sk.ViewObject is not None:
                        sk.ViewObject.Visibility = False
                except Exception:
                    pass
            except Exception:
                self._profile_sketch = None
            # The Tip stays the Pocket throughout (an explicit Tip
            # move inside the panel's transaction segfaults FreeCAD
            # on abort — GUI probe 8 — so there is no Tip dance
            # here at all). The links are set with the Tip already
            # the Pocket, so they precede it in the chain and the
            # set is clean (no 'links are out of scope' warning).
            try:
                self.feature.Label = "Split Body"
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not label the split feature: %s" % exc)
                return
            try:
                self.feature.Profile = sk
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the split profile: %s" % exc)
                return
            try:
                self.feature.Type = "UpToFace"
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the split Type to UpToFace: %s"
                    % exc)
                return
            try:
                if self._tool[0] == "plane":
                    self.feature.UpToFace = (self._tool[1], ["Face1"])
                else:
                    self.feature.UpToFace = (
                        self._tool[1][0], [self._tool[1][1]])
            except Exception as exc:  # noqa: BLE001 - loud (F4)
                self._report_apply_error(
                    "Could not set the split plane link: %s" % exc)
                return
            self._apply_preview_color()
            self._sync_preview_overlay()
            if self.recompute_check.isChecked():
                try:
                    self.doc.recompute()
                except Exception:
                    pass
            # The preview now shows the cut: release the forced Pad
            # (see _apply_pick_visibility) so the full block does not
            # double-display over it.
            self._apply_pick_visibility()
            self._seed_poll_snapshot()

        def _is_valid(self):
            # A tool picked, a solid to split, and the plane cutting
            # it (the cached transient slice — _sync_feature runs
            # before every _update_ok_button that matters, so the
            # cache is fresh; the slice itself is not re-run here).
            if self._tool is None:
                return False
            if self._base_shape() is None:
                return False
            return self._preview[0] is not None

        def _build_failure_reason(self):
            """(builds, reason): the accept-time check. A tool that
            does not cut refuses with the misses warning inline —
            the recompute-off backstop, where the live-preview check
            in ``_is_valid`` could not run (here it is panel state
            + the cached slice, so the backstop is the same check
            re-run after a final sync)."""
            if self._tool is None:
                return (False, "Select a splitting tool in the canvas.")
            if self._base_shape() is None:
                return (False, "The target Body has no solid to split.")
            if self._preview[0] is None:
                return (False, split_misses_reason())
            return (True, "")

        def _refresh_status(self):
            # Piece 9: the broken-profile early return — kept for
            # the shared shape (this panel has no profile sketch
            # pick, so the check always returns None here).
            if self._refresh_status_broken():
                return
            # F4 (D6): a commit-path write failed loudly — the status
            # shows the failure instead of the stale normal status.
            if self._refresh_status_apply_error():
                return
            self.operation_label.setText(
                "Operation: Split Body (Pocket UpToFace to the "
                "splitting tool — split-via-cut; the cap is gone "
                "after OK, no separate delete step)")
            self.selection_label.setText(self._selection_text())
            if self._base_shape() is None:
                msgs = ["The target Body has no solid yet — nothing "
                        "to split. Pick a body with a solid (Body "
                        "row)."]
            elif self._tool is None:
                msgs = ["Select a splitting tool in the canvas — a "
                        "datum plane or a planar face."]
                if not self._doc_has_plane():
                    msgs.append("No datum plane in the document — "
                                "use “Create offset plane” below.")
            elif self._preview[0] is None:
                msgs = [split_misses_reason() + " Pick another tool."]
            else:
                msgs = ["Keep %.1f mm³ (blue) · Split off %.1f mm³ "
                        "(red). The cap is already gone after OK — "
                        "no separate cap-delete step."
                        % (self._preview[0], self._preview[1])]
                if not self.recompute_check.isChecked():
                    msgs.append("Live preview is off — the preview "
                                "does not update until OK.")
            self.status_label.setText(" ".join(msgs))
            if self._tool is None:
                self.preview_label.setText(
                    "Preview: — (pick a splitting tool)")
            elif self._preview[0] is None:
                self.preview_label.setText(
                    "Preview: the plane misses the body — nothing "
                    "would be removed.")
            else:
                self.preview_label.setText(
                    "Preview: keep %.1f mm³ (blue) · split off "
                    "%.1f mm³ (red)"
                    % (self._preview[0], self._preview[1]))
            try:
                self.extend_reason_label.setText(
                    split_extend_reason(self._tool))
            except Exception:
                pass
            try:
                self.create_plane_btn.setVisible(
                    not self._doc_has_plane())
            except Exception:
                pass
            try:
                vol = None
                if (self.feature is not None
                        and self._tool is not None
                        and self._preview[0] is not None):
                    try:
                        if (self.feature.Shape is not None
                                and not self.feature.Shape.isNull()):
                            vol = float(self.feature.Shape.Volume)
                    except Exception:
                        vol = None
                if vol is None and self._preview[0] is not None:
                    vol = self._preview[0]
                if vol is None:
                    vol = self._base_volume()
                if vol is None:
                    self.volume_label.setText("Volume: —")
                else:
                    self.volume_label.setText(
                        "Volume: %.1f mm³" % vol)
            except Exception:
                pass
            self._update_profile_button()
            self._update_ok_button()

        def _teardown(self, restore_hidden=True):
            """Remove the red-cap overlay on every close path (the
            profile sketch is NOT removed here — on OK it is the
            committed Pocket's Profile)."""
            self._remove_preview_overlay()
            self._seed_poll_snapshot()
            super()._teardown(restore_hidden)

        def accept(self):
            """OK, with the refusal reason said inline — and the
            overlay removed before the commit.

            The base accept() recomputes and refuses when the
            feature is invalid (the recompute-off backstop). A
            Pocket that removes nothing IS valid, so validity alone
            cannot catch a missing plane — the check here runs
            FIRST, on panel state + the cached slice: sync +
            recompute, then refuse with the reason inline when no
            tool is picked or the plane misses. Only then does the
            base commit run. The red-cap overlay is a transient
            Coin node (no document object), but it is removed here
            anyway so no stale node survives the close; the profile
            sketch stays — it is the Pocket's Profile.
            """
            # Flush a still-queued canvas pick first (a pick that
            # arrived a moment before the OK click): the pick is
            # processed synchronously here — safe, because OK comes
            # from a button click, not from inside a pick traversal
            # — so OK never commits a stale (pre-pick) state. The
            # queue lives on the base observer now (SF-1), not on
            # this panel.
            try:
                observer = getattr(self, "_observer", None)
                if observer is not None:
                    observer.flush_queued()
            except Exception:
                pass
            if self._tool is not None:
                try:
                    self._sync_feature()
                except Exception:
                    pass
                try:
                    self.doc.recompute()
                except Exception:
                    pass
                try:
                    builds, reason = self._build_failure_reason()
                except Exception:
                    builds, reason = True, ""
                if not builds:
                    try:
                        self.status_label.setText(reason)
                    except Exception:
                        pass
                    return False
            self._remove_preview_overlay()
            return super().accept()

        def reject(self):
            """Cancel: the base abort may not remove the feature.

            The timeline strip's 500 ms poll opens+commits its own
            "Tip forward" transaction while this panel's
            transaction is open; FreeCAD then treats the panel's
            transaction as committed (probe p10b_probe_txn: an
            inner open+commit makes a later outer abort a no-op),
            so the base abortTransaction removes nothing and the
            Pocket would leak. Verify the feature is gone after
            the base reject and remove it explicitly when it
            survived — and the profile sketch with it (it is panel
            scaffolding, not user work) — restoring the Tip to the
            cached solid. (The already-torn-down / sketch-leave
            paths keep the feature deliberately — never remove
            there; this panel never leaves for sketch edit, so the
            leave branch is dead by construction.)
            """
            torn_down = bool(getattr(self, "_torn_down", False))
            leaving = bool(getattr(self, "_leaving_for_sketch", False))
            ret = super().reject()
            if torn_down or leaving:
                return ret
            # The abort above already removed the feature and restored
            # both Bodies' Tips (the retarget included) when it
            # worked — in that case there is NOTHING left to restore:
            # the overlay is a Coin node (not transactional) and is
            # removed by _teardown, and the profile sketch was created
            # inside the transaction so the abort removed it. Only
            # when the abort was a no-op (the P10b poll quirk — the
            # feature survived) remove the feature + sketch explicitly
            # and restore the Tip. The Tip then goes to the feature's
            # BaseFeature — the solid under the Pocket in its CURRENT
            # body (after a retarget that is the NEW body's solid, not
            # the original body's Tip — assigning the old Tip to the
            # new body would be a cross-Body Tip, GUI probe 5).
            try:
                feat = self.feature
                if (feat is not None
                        and self.doc.getObject(feat.Name) is not None):
                    try:
                        base = feat.BaseFeature
                    except Exception:
                        base = None
                    self.doc.removeObject(feat.Name)
                    self._remove_profile_sketch()
                    try:
                        if base is not None:
                            self.body.Tip = base
                    except Exception:
                        pass
                    try:
                        self.doc.recompute()
                    except Exception:
                        pass
            except Exception:
                pass
            self._remove_preview_overlay()
            return ret

        def _snapshot_params(self):
            try:
                if self._tool is None:
                    tool = None
                elif self._tool[0] == "plane":
                    tool = ["plane", self._tool[1].Name]
                else:
                    tool = ["face", self._tool[1][0].Name,
                            self._tool[1][1]]
                return {"body": self.body.Name, "tool": tool}
            except Exception:
                return {"body": None, "tool": None}

        def _restore_params(self, params):
            try:
                tool = params.get("tool")
                if tool and tool[0] == "plane":
                    obj = self.doc.getObject(tool[1])
                    if obj is not None:
                        self._tool = ("plane", obj)
                elif tool and tool[0] == "face":
                    obj = self.doc.getObject(tool[1])
                    if obj is not None:
                        self._tool = ("face", (obj, tool[2]))
            except Exception:
                pass

        def _focus_param_field(self):
            """No numeric field in this panel — after a pick the
            next step is OK, so there is nothing to focus (the P1
            QA SF-4 pattern has no target here)."""
            pass
    class ModernSweepCommand:
        """Guided Sweep — Modern-style sweep driving
        PartDesign::AdditivePipe."""

        def GetResources(self):
            return {
                "MenuText": "Modern Sweep\u2026",
                "Pixmap": "PartDesign_AdditivePipe",
                "ToolTip": "Guided sweep: pick a profile sketch in "
                           "the canvas, then a path sketch (one open "
                           "line or curve that touches the profile), "
                           "with a live preview. Drives "
                           "PartDesign::AdditivePipe.",
            }

        def Activated(self):
            global _active_panel
            if not _open_guided_panel("Modern_Sweep"):
                return
            doc = ensure_document()
            body = ensure_body(doc)
            # The panel opens EMPTY (recording C-3): no profile, no
            # path — both are picked in-canvas inside the panel, the
            # profile first (it auto-arms the Path row). The
            # AdditivePipe is uncomputed until both are picked; a
            # recompute now would only log errors (probe §2: a Pipe
            # with only a Profile goes Invalid, 'No spine linked';
            # probe §3: with only a Spine it goes Invalid too).
            # Unlike a Transformed feature, body.addObject DOES
            # advance the Tip for an AdditivePipe (probes §1/§2/§9),
            # so the Tip is the pipe while the panel is open and
            # BaseFeature is the previous Tip (or None for a
            # first-feature sweep) — the panel caches it at open.
            doc.openTransaction("Modern Sweep")
            try:
                pipe = doc.addObject("PartDesign::AdditivePipe",
                                     "Pipe")
                body.addObject(pipe)
                # No Profile, no Spine yet, no recompute: the pipe
                # is uncomputed until a profile and a path are
                # picked.
            except Exception as exc:  # noqa: BLE001 - abort, report
                doc.abortTransaction()
                App.Console.PrintError(
                    "Modern_Sweep: could not create the "
                    "AdditivePipe (%s)\n" % exc)
                raise
            panel = GuidedSweepPanel(doc, body, pipe)
            _active_panel = panel
            Gui.Control.showDialog(panel)
            # The task view builds the OK/Cancel buttons after
            # showDialog returns; grey OK once they exist.
            try:
                QtCore.QTimer.singleShot(0, panel._update_ok_button)
            except Exception:
                pass

        def IsActive(self):
            return True

    class ModernOffsetPlaneCommand:
        """Guided Offset Plane — Modern-style offset plane driving
        PartDesign::Plane."""

        def GetResources(self):
            return {
                "MenuText": "Modern Offset Plane…",
                "Pixmap": "PartDesign_Plane",
                "ToolTip": "Guided offset plane: pick a flat face in "
                           "the canvas, type the distance into the "
                           "solid, with a live preview. Drives "
                           "PartDesign::Plane.",
            }

        def Activated(self):
            global _active_panel
            if not _open_guided_panel("Modern_OffsetPlane"):
                return
            doc = ensure_document()
            body = ensure_body(doc)
            # The panel opens EMPTY (recording C-3): no face picked
            # — it is picked in-canvas inside the panel. The
            # PartDesign::Plane is unattached until a face is picked;
            # a recompute now would only place it at the origin (an
            # unattached plane is Valid, probe §2 — no error, just a
            # meaningless position). The Body Tip stays the solid
            # feature: body.addObject does NOT advance the Tip for a
            # datum plane (probe §2 — unlike AdditivePipe/Loft,
            # whose addObject does).
            doc.openTransaction("Modern Offset Plane")
            try:
                plane = doc.addObject("PartDesign::Plane", "Plane")
                body.addObject(plane)
                # No AttachmentSupport, no MapMode yet, no recompute:
                # the plane is unattached until a face is picked.
            except Exception as exc:  # noqa: BLE001 - abort, report
                doc.abortTransaction()
                App.Console.PrintError(
                    "Modern_OffsetPlane: could not create the "
                    "PartDesign::Plane (%s)\n" % exc)
                raise
            panel = GuidedOffsetPlanePanel(doc, body, plane)
            _active_panel = panel
            Gui.Control.showDialog(panel)
            # The task view builds the OK/Cancel buttons after
            # showDialog returns; grey OK once they exist.
            try:
                QtCore.QTimer.singleShot(0, panel._update_ok_button)
            except Exception:
                pass

        def IsActive(self):
            return True

    class _SplitPlaneReturnWatcher:
        """QTimer poll for the end of the P11 panel opened from the
        P12 panel's inline "create offset plane" offer (Piece 12).
        Armed only after the P11 panel is verified open (the arm
        site type-checks the active panel), so the watcher starts
        with the panel already seen open and fires when it closes —
        a 250 ms poll can otherwise miss a short session entirely
        (architect final SF-2, same race as the P5 sketch-return
        watcher). On fire it re-opens Modern_SplitBody with the new
        plane (if one was created) already the tool, via
        _SPLIT_BODY_PRESET. Gives up with a warning after 60 s (the
        P11 panel never opened, or the document closed)."""

        def __init__(self):
            self._timer = QtCore.QTimer()
            self._timer.setInterval(250)
            self._timer.timeout.connect(self._tick)
            self._ticks = 0

        def start(self):
            self._timer.start()

        def stop(self):
            try:
                self._timer.stop()
            except Exception:
                pass
            global _split_plane_watcher
            _split_plane_watcher = None

        def _tick(self):
            self._ticks += 1
            if self._ticks > 240:  # 60 s: give up with a warning
                App.Console.PrintWarning(
                    "Modern_SplitBody: offset-plane return timed out "
                    "— re-run Modern_SplitBody to continue the split\n")
                self.stop()
                return
            try:
                dlg = Gui.Control.activeTaskDialog()
            except Exception:
                dlg = None
            if dlg is not None:
                return
            # The P11 panel closed (it was verified open at arm time
            # — see _launch_offset_plane_for_split).
            self.stop()
            _reopen_split_body_after_offset_plane()

    def _launch_offset_plane_for_split(attempt=0):
        """Open the P11 panel from the P12 panel's inline offer,
        then arm the return watcher. The P12 dialog closes
        asynchronously after reject(), so the first attempts can
        hit the re-entry guard ("a guided panel is already open")
        — retry for up to ~5 s before giving up with a warning."""
        global _split_plane_watcher
        try:
            Gui.runCommand("Modern_OffsetPlane")
        except Exception:
            pass
        # Opened means the P11 panel itself is showing — NOT merely
        # that some dialog is active: after a failed runCommand the
        # stale P12 dialog is still the active one, and the old
        # check misread that as the P11 panel having opened (arming
        # the watcher on a panel that never opened, and stopping the
        # retry). The type check is the signal: a stale P12 panel is
        # GuidedSplitBodyPanel, not GuidedOffsetPlanePanel. Do NOT
        # use isVisible() here — the TaskDialog Python panel has no
        # such attribute (AttributeError, so the check was always
        # False and the watcher never armed — GUI gate phase 6,
        # Dec 6), and the form's isVisible() is False even with the
        # dialog open (probe p12_probe_vis).
        try:
            opened = (Gui.Control.activeTaskDialog() is not None
                      and _active_panel is not None
                      and type(_active_panel).__name__
                      == "GuidedOffsetPlanePanel"
                      and not _active_panel._closed)
        except Exception:
            opened = False
        if opened:
            _split_plane_watcher = _SplitPlaneReturnWatcher()
            _split_plane_watcher.start()
        elif attempt < 10:
            QtCore.QTimer.singleShot(
                500,
                lambda: _launch_offset_plane_for_split(attempt + 1))
        else:
            App.Console.PrintWarning(
                "Modern_SplitBody: could not open the offset plane "
                "panel\n")

    def _reopen_split_body_after_offset_plane():
        """The P11 panel closed: re-open Modern_SplitBody with the
        plane created in between (if any) already the tool. The
        request recorded by the P12 panel names the Body and the
        planes that already existed; a plane not in that set is the
        new one. No new plane (P11 Cancelled) re-opens with the
        Body preset and no tool — the panel is back where it
        started, offering "create offset plane" again."""
        global _SPLIT_BODY_PRESET
        ret = _SPLIT_BODY_RETURN or {}
        doc_name = ret.get("doc")
        body_name = ret.get("body")
        before = set(ret.get("planes_before") or [])
        new_plane = None
        try:
            doc = (App.getDocument(doc_name) if doc_name
                   else App.ActiveDocument)
            if doc is not None:
                for o in doc.Objects:
                    if (o.TypeId == "PartDesign::Plane"
                            and o.Name not in before):
                        new_plane = o.Name
                        break
        except Exception:
            new_plane = None
        _SPLIT_BODY_PRESET = {"body": body_name, "tool": new_plane}
        try:
            Gui.runCommand("Modern_SplitBody")
        except Exception as exc:  # noqa: BLE001 - warn, keep going
            App.Console.PrintWarning(
                "Modern_SplitBody: could not reopen after offset "
                "plane (%s)\n" % exc)

    class ModernSplitBodyCommand:
        """Guided Split Body — Modern-style split driving
        PartDesign::Pocket (Type UpToFace, Label "Split Body")."""

        def GetResources(self):
            return {
                "MenuText": "Modern Split Body…",
                "Pixmap": "PartDesign_Boolean",
                "ToolTip": "Guided split body: pick the body to "
                           "split in the canvas, then a datum plane "
                           "or a planar face, with a blue-keep / "
                           "red-off preview. Drives "
                           "PartDesign::Pocket (UpToFace).",
            }

        def Activated(self):
            global _active_panel
            if not _open_guided_panel("Modern_SplitBody"):
                return
            doc = ensure_document()
            # P12 return preset (inline "create offset plane"): the
            # Body recorded before the P11 detour wins over the
            # active Body; a stale/missing name falls back to the
            # normal ensure_body.
            preset = _SPLIT_BODY_PRESET or {}
            preset_body = None
            if preset.get("body"):
                try:
                    cand = doc.getObject(preset["body"])
                    if (cand is not None
                            and cand.TypeId == "PartDesign::Body"):
                        preset_body = cand
                except Exception:
                    preset_body = None
            if preset_body is not None:
                body = preset_body
                try:
                    Gui.ActiveDocument.ActiveView.setActiveObject(
                        "Body", body)
                except Exception:
                    pass
            else:
                body = ensure_body(doc)
            # The panel opens EMPTY (recording C-3): no tool picked
            # — it is picked in-canvas inside the panel. The Pocket
            # is unprofiled until a tool is picked; a recompute now
            # would only mark it invalid (an unprofiled Pocket is
            # invalid — no error, just no cut yet). The Tip STAYS
            # the Pocket throughout. An earlier version reset the Tip onto the
            # solid so the solid stayed visible for picking, but
            # aborting a transaction that contains an explicit Tip
            # move segfaults FreeCAD (GUI probe 8: Tip-reset + abort
            # = SIGSEGV, no reset + abort = clean) — so the panel
            # keeps the solid visible with the show-row forcing
            # instead (_apply_pick_visibility override: the
            # BaseFeature is forced visible while the Pocket is
            # unsynced, released once the preview shows the cut).
            # The Body shape falls back to the BaseFeature while the
            # Tip is an unprofiled Pocket (probe), so the model data
            # is intact throughout.
            doc.openTransaction("Modern Split Body")
            try:
                poc = doc.addObject("PartDesign::Pocket", "SplitPocket")
                body.addObject(poc)
                poc.Label = "Split Body"
                # Seed the timeline poll with the open state
                # (unprofiled Pocket, Tip the Pocket): the panel
                # edits the Pocket's scalar properties as the tool is
                # picked — without this seed the poll's next tick
                # treats it as an out-of-strip edit and rolls the Tip
                # forward in a separate transaction, racing the panel
                # (GUI probe 5 segfault). Guarded: headless (no
                # timeline dock) is a no-op.
                try:
                    import ModernDisplayTimeline as Timeline
                    Timeline.seed_poll_snapshot(body)
                except Exception:
                    pass
                # No Profile, no Type, no UpToFace yet: the panel
                # syncs them once a tool is picked.
            except Exception as exc:  # noqa: BLE001 - abort, report
                doc.abortTransaction()
                App.Console.PrintError(
                    "Modern_SplitBody: could not create the "
                    "PartDesign::Pocket (%s)\n" % exc)
                raise
            panel = GuidedSplitBodyPanel(doc, body, poc)
            _active_panel = panel
            Gui.Control.showDialog(panel)
            # The task view builds the OK/Cancel buttons after
            # showDialog returns; grey OK once they exist.
            try:
                QtCore.QTimer.singleShot(0, panel._update_ok_button)
            except Exception:
                pass

        def IsActive(self):
            return True
    class ModernRevolveCommand:
        """Guided Revolve — Modern-style revolve driving
        PartDesign::Revolution (Join / New Body) or ::Groove (Cut)."""

        def GetResources(self):
            return {
                "MenuText": "Modern Revolve…",
                "Pixmap": "PartDesign_Revolution",
                "ToolTip": "Guided revolve: creates the Body and sketch "
                           "if needed, then revolves a region you click "
                           "in the canvas about an axis you pick, with "
                           "a live preview. Drives PartDesign::"
                           "Revolution / ::Groove.",
            }

        def Activated(self):
            global _active_panel
            if not _open_guided_panel("Modern_Revolve"):
                return
            doc = ensure_document()
            body = ensure_body(doc)
            # The panel opens EMPTY (recording C-3/C-1): no profile,
            # no axis — both are picked in-canvas inside the panel.
            doc.openTransaction("Modern Revolve")
            try:
                rev = doc.addObject("PartDesign::Revolution", "Revolution")
                body.addObject(rev)
                rev.Angle = 360.0
                # No Profile, no ReferenceAxis yet, no recompute: the
                # Revolution is invalid until both are picked;
                # recomputing now would only log spurious errors.
            except Exception as exc:  # noqa: BLE001 - abort, report
                doc.abortTransaction()
                App.Console.PrintError(
                    "Modern_Revolve: could not create the Revolution "
                    "(%s)\n" % exc)
                raise
            panel = GuidedRevolvePanel(doc, body, rev)
            _active_panel = panel
            Gui.Control.showDialog(panel)
            # The task view builds the OK/Cancel buttons after
            # showDialog returns; grey OK once they exist.
            try:
                QtCore.QTimer.singleShot(0, panel._update_ok_button)
            except Exception:
                pass

        def IsActive(self):
            return True

else:
    # FreeCADCmd: no Gui, so no panel and no command class.  The core
    # helpers above are still importable for the headless corpus.
    ModernExtrudeCommand = None
    GuidedExtrudePanel = None
    ModernRevolveCommand = None
    GuidedRevolvePanel = None
    ModernPocketCommand = None
    GuidedPocketPanel = None
    ModernHoleCommand = None
    GuidedHolePanel = None
    ModernFilletCommand = None
    GuidedFilletPanel = None
    ModernChamferCommand = None
    GuidedChamferPanel = None
    ModernShellCommand = None
    GuidedShellPanel = None
    ModernPatternCommand = None
    GuidedPatternPanel = None
    ModernMirrorCommand = None
    GuidedMirrorPanel = None
    ModernLoftCommand = None
    GuidedLoftPanel = None
    ModernSweepCommand = None
    GuidedSweepPanel = None
    ModernOffsetPlaneCommand = None
    GuidedOffsetPlanePanel = None
    ModernSplitBodyCommand = None
    GuidedSplitBodyPanel = None
