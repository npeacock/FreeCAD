/***************************************************************************
 *   Copyright (c) 2026 Neal Peacock                                       *
 *                                                                         *
 *   This file is part of the FreeCAD CAx development system.              *
 *                                                                         *
 *   This library is free software; you can redistribute it and/or         *
 *   modify it under the terms of the GNU Library General Public           *
 *   License as published by the Free Software Foundation; either          *
 *   version 2 of the License, or (at your option) any later version.      *
 *                                                                         *
 *   This library  is distributed in the hope that it is useful,           *
 *   but WITHOUT ANY WARRANTY; without even the implied warranty of        *
 *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the         *
 *   GNU Library General Public License for more details.                  *
 *                                                                         *
 *   You should have received a copy of the GNU Library General Public     *
 *   License along with the FreeCAD source code.                           *
 *                                                                         *
 ***************************************************************************/

/*
 * DrawViewAnchor — TechDraw GD&T item 5, piece 1 (prototype anchor).
 *
 * The anchor is the stable-identity primitive the feature control frame
 * (piece 2) will attach to. It stores, as properties:
 *   AnchorFeature     — link to the model feature (e.g. the Pocket that
 *                       cut the hole, or the Tip/Fillet whose shape holds
 *                       the face). A feature, never a positional name.
 *   AnchorElementKey  — the element-map key of the anchored face/edge/
 *                       vertex within that feature's shape (the item-1
 *                       element maps; resolved via
 *                       Part::Feature::getRelatedElements /
 *                       getRelatedElementsList, i.e. history-chain
 *                       resolution, never a positional EdgeN lookup).
 *   AnchorFingerprint — geometric fingerprint of the anchored element
 *                       (kind + surface/curve type + area/length +
 *                       bounding-box extents; for a vertex, its point).
 *                       For a planar face it also carries the plane
 *                       normal + offset (see AnchorFingerprintMode).
 *                       The fingerprint is the guard, same discipline as
 *                       DirectEdit (item 3): mismatch -> fail loud, never
 *                       silently re-point. Absolute position is
 *                       deliberately NOT part of the compared fingerprint:
 *                       the hole centre moves 30 -> 35 mm in X on the
 *                       60 -> 70 edit the anchor must survive, so an
 *                       absolute-centre guard would fail the very edit
 *                       the anchor exists to survive. The resolved
 *                       centre is recorded in ResolvedCentre for
 *                       diagnosis, not compared.
 *   AnchorView        — link to the DrawViewPart the anchor is displayed
 *                       on. The 2D projected point (ProjectedPoint) is
 *                       derived at view recompute, display only, never
 *                       identity.
 *   AnchorFingerprintMode — "Strict" (default, piece 1): the guard
 *                       compares kind + type + area/length + bbox
 *                       extents. "Plane" (piece 2, datum faces): the
 *                       guard compares kind + type + plane normal +
 *                       plane offset, IGNORING area and extents — a
 *                       datum face's identity is its plane, not its
 *                       size, so a size edit (60 -> 70) survives while
 *                       a different plane still fails loud. Plane mode
 *                       refuses non-planar elements.
 *
 * Resolution on recompute: key -> element-map lookup in the anchor
 * feature's current shape (direct, then history unique, then history
 * tie-set disambiguated by fingerprint) -> fingerprint check -> if
 * both pass the anchor resolves (ResolvedElement / ResolvedSlot /
 * ResolvedFingerprint). If the key is gone or the fingerprint
 * mismatches, execute() logs a console error and throws, so the
 * object goes Invalid with a console error and NEVER silently
 * re-points.
 *
 * Indexing convention: all referencing code uses 0-based vector slots
 * internally (ResolvedSlot); conversion to "FaceN"/"EdgeN"/"VertexN"
 * names happens explicitly at the boundary (slot + 1). Slot 0 is a
 * first-class addressable slot (Vertex1 == slot 0); the Edge0/
 * Vertex0-unreachable trap of DrawViewPart is not inherited.
 *
 * Outcome 1 (see TechDraw-Piece1-Results.md): the References3D 0.0
 * measured headless is NOT a broken Measurement path. The Measurement
 * object computes 60.0/20.0 correctly; the zeros came from
 * DrawViewDimension::getViewPart(), which returns nullptr when
 * References2D is empty, so okToProceed()/getDimValue() bail out
 * before any 3D work in BOTH MeasureTypes. The GUI always sets
 * References2D (even if only [(view, [""])], CommandCreateDims.cpp
 * "always have References2D, even if only for the parent DVP").
 * The anchor therefore rides on References3D-style 3D identity
 * (feature link + element-map key) and never touches References3D
 * itself; its own AnchorView link plays the role the empty 2D
 * companion entry plays for dimensions.
 */

#ifndef TechDraw_DrawViewAnchor_h_
#define TechDraw_DrawViewAnchor_h_

#include <App/DocumentObject.h>

#include <string>
#include <App/PropertyLinks.h>
#include <App/PropertyStandard.h>
#include <App/PropertyGeo.h>
#include <Mod/TechDraw/TechDrawGlobal.h>

#include "DrawView.h"


namespace TechDraw
{

class TechDrawExport DrawViewAnchor: public TechDraw::DrawView
{
    PROPERTY_HEADER_WITH_OVERRIDE(TechDraw::DrawViewAnchor);

public:
    DrawViewAnchor();
    ~DrawViewAnchor() override;

    // -- anchor identity (inputs, set at creation) --
    App::PropertyLink AnchorFeature;
    App::PropertyString AnchorElementKey;
    App::PropertyString AnchorFingerprint;
    App::PropertyEnumeration AnchorFingerprintMode;
    App::PropertyLink AnchorView;

    // -- resolution outputs (written by execute(), display/diagnosis) --
    App::PropertyString ResolvedElement;     // indexed name, e.g. "Face10"
    App::PropertyInteger ResolvedSlot;       // 0-based vector slot (-1 = unresolved)
    App::PropertyString ResolvedFingerprint; // freshly computed fingerprint
    App::PropertyVector ResolvedCentre;      // centre of mass (diagnosis only, NOT compared)
    App::PropertyVector ProjectedPoint;      // 2D projected point (display only, NOT identity)

    // One resolved anchor element: the current indexed name + 0-based
    // slot, the fingerprint freshly computed from it, and its centre of
    // gravity (for a vertex, the point itself). Returned by
    // resolveAnchor().
    struct ResolvedAnchor
    {
        std::string indexed;  // e.g. "Face7" / "Edge3" / "Vertex1"
        int slot = -1;        // 0-based vector slot
        std::string fingerprint;  // freshly computed fingerprint
        Base::Vector3d centre;    // centre of gravity (diagnosis / projection)
    };

    // Resolve (feature, key) to the current indexed element, verifying
    // the stored fingerprint (when storedFingerprint is empty the fresh
    // fingerprint is adopted: it is returned and the caller writes it
    // back into its property). Throws Base::RuntimeError (fail loud,
    // never a silent re-point) when the feature has no shape, the key
    // is gone, unresolvable or ambiguous, or the fingerprint mismatches.
    // planeMode selects the Plane fingerprint comparison (piece 2).
    // context names the caller in the console error.
    // Shared by DrawViewAnchor::execute() and the piece-5 ordinate
    // dimension, so both resolve with identical discipline.
    static ResolvedAnchor resolveAnchor(App::DocumentObject* feature,
                                        const std::string& key,
                                        const std::string& storedFingerprint,
                                        bool planeMode,
                                        const std::string& context);

    App::DocumentObjectExecReturn* execute() override;

    // Piece 3 (rendering): the anchor view owns this view in the scene
    // graph (same pattern as DrawViewBalloon::SourceView), so
    // DrawView::claimParent() returns it and QGSPage parents the frame /
    // datum QGI under the anchor view's QGI.
    App::PropertyLink* getOwnerProperty() override { return &AnchorView; }

    static const char* FingerprintModeEnums[];

    // No dedicated ViewProvider yet (prototype): inherit DrawView's.
    // Headless use does not need one.
};

}  // namespace TechDraw

#endif  // TechDraw_DrawViewAnchor_h_
