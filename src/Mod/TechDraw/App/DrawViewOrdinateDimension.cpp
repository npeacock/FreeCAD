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

#include "PreCompiled.h"

#include "DrawViewOrdinateDimension.h"

#include <cmath>
#include <string>
#include <vector>

#include <Base/Console.h>
#include <Base/Exception.h>
#include <Base/Vector3D.h>

#include "DrawViewAnchor.h"
#include "DrawViewPart.h"

using namespace TechDraw;

PROPERTY_SOURCE(TechDraw::DrawViewOrdinateDimension, TechDraw::DrawViewDimension)

const char* DrawViewOrdinateDimension::DirectionEnums[] = {"X", "Y", nullptr};

namespace
{

// Fail loud: console error + exception, so the object goes Invalid and
// a stale resolution is never silently kept. Throws.
[[noreturn]] void ordinateFail(const DrawViewOrdinateDimension* self,
                               const std::string& message)
{
    Base::Console().error("DrawViewOrdinateDimension '%s': %s\n",
                          self->getNameInDocument(), message.c_str());
    throw Base::RuntimeError(message);
}

bool linkSubListEquals(const App::PropertyLinkSubList& prop,
                       const std::vector<App::DocumentObject*>& objects,
                       const std::vector<std::string>& subs)
{
    return prop.getValues() == objects && prop.getSubValues() == subs;
}

}  // namespace

DrawViewOrdinateDimension::DrawViewOrdinateDimension()
{
    ADD_PROPERTY_TYPE(OriginFeature, (nullptr), "Ordinate", App::Prop_None,
                      "Model feature holding the zero origin vertex");
    ADD_PROPERTY_TYPE(OriginElementKey, (""), "Ordinate", App::Prop_None,
                      "Element-map key of the origin vertex within OriginFeature's shape");
    ADD_PROPERTY_TYPE(OriginFingerprint, (""), "Ordinate", App::Prop_None,
                      "Geometric fingerprint of the origin vertex (guard: mismatch fails loud). "
                      "Empty on first execute: the current fingerprint is adopted.");
    ADD_PROPERTY_TYPE(TargetFeature, (nullptr), "Ordinate", App::Prop_None,
                      "Model feature holding the measured feature");
    ADD_PROPERTY_TYPE(TargetElementKey, (""), "Ordinate", App::Prop_None,
                      "Element-map key of the measured feature within TargetFeature's shape");
    ADD_PROPERTY_TYPE(TargetFingerprint, (""), "Ordinate", App::Prop_None,
                      "Geometric fingerprint of the measured feature (guard: mismatch fails loud). "
                      "Empty on first execute: the current fingerprint is adopted.");
    ADD_PROPERTY_TYPE(AnchorView, (nullptr), "Ordinate", App::Prop_None,
                      "DrawViewPart the ordinate is displayed on");
    Direction.setEnums(DirectionEnums);
    ADD_PROPERTY_TYPE(Direction, ((long)0), "Ordinate", App::Prop_None,
                      "Measured direction from the origin: X (DistanceX) or Y (DistanceY)");

    ADD_PROPERTY_TYPE(ResolvedOrigin, (""), "Ordinate", App::Prop_Output,
                      "Indexed name the origin currently resolves to (e.g. Vertex1)");
    ADD_PROPERTY_TYPE(ResolvedOriginSlot, (-1), "Ordinate", App::Prop_Output,
                      "0-based vector slot the origin currently resolves to (-1 = unresolved)");
    ADD_PROPERTY_TYPE(ResolvedTarget, (""), "Ordinate", App::Prop_Output,
                      "Indexed name the target currently resolves to (e.g. Edge3)");
    ADD_PROPERTY_TYPE(ResolvedTargetSlot, (-1), "Ordinate", App::Prop_Output,
                      "0-based vector slot the target currently resolves to (-1 = unresolved)");
    ADD_PROPERTY_TYPE(OrdinateValue, (0.0), "Ordinate", App::Prop_Output,
                      "Measured offset of the target from the origin, in mm");

    OriginFeature.setScope(App::LinkScope::Global);
    TargetFeature.setScope(App::LinkScope::Global);
    AnchorView.setScope(App::LinkScope::Global);
}

DrawViewOrdinateDimension::~DrawViewOrdinateDimension() = default;

App::DocumentObjectExecReturn* DrawViewOrdinateDimension::execute()
{
    // Clear stale outputs first: a failed recompute must never leave
    // a previous successful resolution standing as if it were current.
    ResolvedOrigin.setValue("");
    ResolvedOriginSlot.setValue(-1);
    ResolvedTarget.setValue("");
    ResolvedTargetSlot.setValue(-1);
    OrdinateValue.setValue(0.0);

    App::DocumentObject* viewObj = AnchorView.getValue();
    if (!viewObj) {
        ordinateFail(this, "AnchorView is empty - no DrawViewPart to display on");
    }
    auto* dvp = freecad_cast<TechDraw::DrawViewPart*>(viewObj);
    if (!dvp) {
        ordinateFail(this, "AnchorView is not a DrawViewPart");
    }
    App::DocumentObject* originFeature = OriginFeature.getValue();
    if (!originFeature) {
        ordinateFail(this,
                     "OriginFeature is empty - the origin feature was deleted or never set");
    }
    std::string originKey = OriginElementKey.getValue();
    if (originKey.empty()) {
        ordinateFail(this, "OriginElementKey is empty - no element-map key to resolve");
    }
    App::DocumentObject* targetFeature = TargetFeature.getValue();
    if (!targetFeature) {
        ordinateFail(this,
                     "TargetFeature is empty - the target feature was deleted or never set");
    }
    std::string targetKey = TargetElementKey.getValue();
    if (targetKey.empty()) {
        ordinateFail(this, "TargetElementKey is empty - no element-map key to resolve");
    }

    // Resolve both anchors through the shared piece-1 machinery
    // (element-map key + fingerprint, fail loud). Strict mode: an
    // ordinate target's size/length is part of its identity.
    std::string context = std::string(getNameInDocument());
    std::string originFp = OriginFingerprint.getValue();
    DrawViewAnchor::ResolvedAnchor origin = DrawViewAnchor::resolveAnchor(
        originFeature, originKey, originFp, false, context + " origin");
    if (originFp.empty()) {
        OriginFingerprint.setValue(origin.fingerprint);
    }
    std::string targetFp = TargetFingerprint.getValue();
    DrawViewAnchor::ResolvedAnchor target = DrawViewAnchor::resolveAnchor(
        targetFeature, targetKey, targetFp, false, context + " target");
    if (targetFp.empty()) {
        TargetFingerprint.setValue(target.fingerprint);
    }
    ResolvedOrigin.setValue(origin.indexed);
    ResolvedOriginSlot.setValue(origin.slot);
    ResolvedTarget.setValue(target.indexed);
    ResolvedTargetSlot.setValue(target.slot);

    // Project the resolved representative points (vertex: its point;
    // edge/face: centre of gravity) into the anchor view's local space,
    // exactly as DrawViewAnchor projects ResolvedCentre: centre on the
    // shape centroid and scale first, then project (projectPoint works
    // on raw model coords, unscaled).
    double scale = dvp->getScale();
    Base::Vector3d p0 =
        dvp->projectPoint((origin.centre - dvp->getOriginalCentroid()) * scale);
    Base::Vector3d p1 =
        dvp->projectPoint((target.centre - dvp->getOriginalCentroid()) * scale);
    setLinearPoints(p0, p1);

    // The value is the base class's projected DistanceX/Y of those two
    // points, computed here so OrdinateValue is a single definition
    // shared with getDimValue() (which reads the same linear points).
    bool isX = std::string(Direction.getValueAsString()) == "X";
    double value = isX ? std::fabs(p1.x - p0.x) / scale : std::fabs(p1.y - p0.y) / scale;
    OrdinateValue.setValue(value);

    // Keep Type in step with Direction (creator sets Direction only).
    const char* wantType = isX ? "DistanceX" : "DistanceY";
    if (!Type.isValue(wantType)) {
        Type.setValue(wantType);
    }

    // Sync the base-class references to the resolved identity, so the
    // value/text/rendering paths all see the current elements:
    // References3D carries the resolved indexed names (the identity),
    // References2D holds the empty view-only companion entry (piece-1
    // outcome 1: the companion is what lets getViewPart() and
    // checkReferences2D() pass for a 3D dimension). Only write when
    // different, so a recompute does not keep re-touching the object.
    std::vector<App::DocumentObject*> objs3d{originFeature, targetFeature};
    std::vector<std::string> subs3d{origin.indexed, target.indexed};
    if (!linkSubListEquals(References3D, objs3d, subs3d)) {
        References3D.setValues(objs3d, subs3d);
    }
    std::vector<App::DocumentObject*> objs2d{viewObj};
    std::vector<std::string> subs2d{""};
    if (!linkSubListEquals(References2D, objs2d, subs2d)) {
        References2D.setValue(viewObj, "");
    }

    overrideKeepUpdated(false);
    return DrawView::execute();
}
