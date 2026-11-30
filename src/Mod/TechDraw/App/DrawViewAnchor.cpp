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

#include "DrawViewAnchor.h"

#include <BRepAdaptor_Curve.hxx>
#include <BRepAdaptor_Surface.hxx>
#include <gp_Pln.hxx>
#include <BRepBndLib.hxx>
#include <BRepGProp.hxx>
#include <BRep_Tool.hxx>
#include <Bnd_Box.hxx>
#include <GProp_GProps.hxx>
#include <TopExp.hxx>
#include <TopoDS.hxx>

#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

#include <Base/Console.h>
#include <Base/Exception.h>
#include <Base/Vector3D.h>
#include <Mod/Part/App/PartFeature.h>
#include <Mod/Part/App/TopoShape.h>

#include "DrawViewPart.h"


using namespace TechDraw;

PROPERTY_SOURCE(TechDraw::DrawViewAnchor, TechDraw::DrawView)

const char* DrawViewAnchor::FingerprintModeEnums[] = {"Strict", "Plane", nullptr};

namespace
{

// Tolerances for the fingerprint comparison. Lengths/areas are compared
// with an absolute floor (OCC recompute noise) plus a relative term;
// a vertex point is compared absolutely.
constexpr double fpAbsTol = 1e-4;   // mm (lengths, bbox extents)
constexpr double fpRelTol = 1e-6;   // relative (area / length)
constexpr double fpPointTol = 1e-6; // mm (vertex point)

struct Fingerprint
{
    std::string kind;      // "Face" | "Edge" | "Vertex"
    std::string geomType;  // e.g. "Cylinder", "Plane", "Line", "Circle", "Vertex"
    double measure = 0.0;  // face area (mm^2) or edge length (mm); 0 for a vertex
    Base::Vector3d bboxSize = Base::Vector3d(0.0, 0.0, 0.0);  // bounding-box extents (dx, dy, dz); 0 for a vertex
    Base::Vector3d point = Base::Vector3d(0.0, 0.0, 0.0);     // vertex point; 0 for face/edge
    // Plane data (planar faces only): unit normal + signed plane offset
    // (normal . a point on the plane). Compared only in Plane mode.
    Base::Vector3d planeNormal = Base::Vector3d(0.0, 0.0, 0.0);
    double planeOffset = 0.0;
    bool hasPlane = false;
};

std::string surfaceTypeName(GeomAbs_SurfaceType t)
{
    switch (t) {
        case GeomAbs_Plane: return "Plane";
        case GeomAbs_Cylinder: return "Cylinder";
        case GeomAbs_Cone: return "Cone";
        case GeomAbs_Sphere: return "Sphere";
        case GeomAbs_Torus: return "Torus";
        case GeomAbs_BSplineSurface: return "BSpline";
        case GeomAbs_BezierSurface: return "Bezier";
        case GeomAbs_SurfaceOfRevolution: return "Revolution";
        case GeomAbs_SurfaceOfExtrusion: return "Extrusion";
        case GeomAbs_OffsetSurface: return "Offset";
        default: return "Other";
    }
}

std::string curveTypeName(GeomAbs_CurveType t)
{
    switch (t) {
        case GeomAbs_Line: return "Line";
        case GeomAbs_Circle: return "Circle";
        case GeomAbs_Ellipse: return "Ellipse";
        case GeomAbs_Hyperbola: return "Hyperbola";
        case GeomAbs_Parabola: return "Parabola";
        case GeomAbs_BezierCurve: return "Bezier";
        case GeomAbs_BSplineCurve: return "BSpline";
        case GeomAbs_OffsetCurve: return "Offset";
        default: return "Other";
    }
}

Base::Vector3d bboxExtents(const TopoDS_Shape& shape)
{
    Bnd_Box box;
    BRepBndLib::Add(shape, box, Standard_False);
    double xmin, ymin, zmin, xmax, ymax, zmax;
    box.Get(xmin, ymin, zmin, xmax, ymax, zmax);
    return Base::Vector3d(xmax - xmin, ymax - ymin, zmax - zmin);
}

bool computeFingerprint(const Part::TopoShape& sub, Fingerprint& fp)
{
    TopoDS_Shape shape = sub.getShape();
    if (shape.IsNull()) {
        return false;
    }
    fp = Fingerprint{};
    if (shape.ShapeType() == TopAbs_FACE) {
        fp.kind = "Face";
        BRepAdaptor_Surface adapt(TopoDS::Face(shape));
        fp.geomType = surfaceTypeName(adapt.GetType());
        GProp_GProps props;
        BRepGProp::SurfaceProperties(shape, props);
        fp.measure = props.Mass();
        fp.bboxSize = bboxExtents(shape);
        if (adapt.GetType() == GeomAbs_Plane) {
            // A planar face's identity is its plane, not its size:
            // record normal + offset for Plane fingerprint mode.
            gp_Pln pln = adapt.Plane();
            gp_Dir n = pln.Axis().Direction();
            gp_Pnt loc = pln.Location();
            fp.planeNormal = Base::Vector3d(n.X(), n.Y(), n.Z());
            fp.planeOffset = n.X() * loc.X() + n.Y() * loc.Y() + n.Z() * loc.Z();
            fp.hasPlane = true;
        }
        return true;
    }
    if (shape.ShapeType() == TopAbs_EDGE) {
        fp.kind = "Edge";
        BRepAdaptor_Curve adapt(TopoDS::Edge(shape));
        fp.geomType = curveTypeName(adapt.GetType());
        GProp_GProps props;
        BRepGProp::LinearProperties(shape, props);
        fp.measure = props.Mass();
        fp.bboxSize = bboxExtents(shape);
        return true;
    }
    if (shape.ShapeType() == TopAbs_VERTEX) {
        fp.kind = "Vertex";
        fp.geomType = "Vertex";
        gp_Pnt p = BRep_Tool::Pnt(TopoDS::Vertex(shape));
        fp.point = Base::Vector3d(p.X(), p.Y(), p.Z());
        return true;
    }
    return false;
}

// Compared fingerprint: invariant quantities only. Absolute position
// (centre of mass / bbox min) is deliberately excluded: the anchored
// feature legitimately moves on a model edit (the hole centre moves
// 30 -> 35 mm in X on the 60 -> 70 edit), so it cannot be part of the
// guard. Format: "Face|Cylinder|628.318531|20.000000,20.000000,10.000000"
// or "Vertex|Vertex|0.000000,0.000000,8.000000". A planar face appends
// its plane normal + offset:
// "Face|Plane|2400.000000|60.000000,40.000000,0.000000|0.000000,0.000000,-1.000000|0.000000".
// The appended fields are recorded in every mode but compared only in
// Plane mode, so Strict behaviour is unchanged.
std::string formatFingerprint(const Fingerprint& fp)
{
    char buf[512];
    if (fp.kind == "Vertex") {
        std::snprintf(buf, sizeof(buf), "Vertex|Vertex|%.6f,%.6f,%.6f",
                      fp.point.x, fp.point.y, fp.point.z);
    }
    else if (fp.kind == "Face" && fp.hasPlane) {
        std::snprintf(buf, sizeof(buf), "%s|%s|%.6f|%.6f,%.6f,%.6f|%.6f,%.6f,%.6f|%.6f",
                      fp.kind.c_str(), fp.geomType.c_str(), fp.measure,
                      fp.bboxSize.x, fp.bboxSize.y, fp.bboxSize.z,
                      fp.planeNormal.x, fp.planeNormal.y, fp.planeNormal.z,
                      fp.planeOffset);
    }
    else {
        std::snprintf(buf, sizeof(buf), "%s|%s|%.6f|%.6f,%.6f,%.6f",
                      fp.kind.c_str(), fp.geomType.c_str(), fp.measure,
                      fp.bboxSize.x, fp.bboxSize.y, fp.bboxSize.z);
    }
    return {buf};
}

bool parseFingerprint(const std::string& text, Fingerprint& fp)
{
    fp = Fingerprint{};
    std::vector<std::string> parts;
    std::string cur;
    for (char c : text) {
        if (c == '|') {
            parts.push_back(cur);
            cur.clear();
        }
        else {
            cur.push_back(c);
        }
    }
    parts.push_back(cur);
    auto parseVec = [](const std::string& s, Base::Vector3d& v) -> bool {
        try {
            size_t p1 = s.find(',');
            size_t p2 = s.find(',', p1 + 1);
            if (p1 == std::string::npos || p2 == std::string::npos) {
                return false;
            }
            v.x = std::stod(s.substr(0, p1));
            v.y = std::stod(s.substr(p1 + 1, p2 - p1 - 1));
            v.z = std::stod(s.substr(p2 + 1));
            return true;
        }
        catch (...) {
            return false;
        }
    };
    if (parts.size() == 3 && parts[0] == "Vertex" && parts[1] == "Vertex") {
        fp.kind = "Vertex";
        fp.geomType = "Vertex";
        return parseVec(parts[2], fp.point);
    }
    if (parts.size() == 6 && parts[0] == "Face" && parts[1] == "Plane") {
        // Planar face with plane data (new form; old 4-field planar
        // fingerprints still parse below, with hasPlane == false).
        fp.kind = parts[0];
        fp.geomType = parts[1];
        try {
            fp.measure = std::stod(parts[2]);
            fp.planeOffset = std::stod(parts[5]);
        }
        catch (...) {
            return false;
        }
        if (!parseVec(parts[3], fp.bboxSize) || !parseVec(parts[4], fp.planeNormal)) {
            return false;
        }
        fp.hasPlane = true;
        return true;
    }
    if (parts.size() == 4) {
        fp.kind = parts[0];
        fp.geomType = parts[1];
        try {
            fp.measure = std::stod(parts[2]);
        }
        catch (...) {
            return false;
        }
        return parseVec(parts[3], fp.bboxSize);
    }
    return false;
}

// planeMode == false: Strict (piece 1) — kind + type + measure + bbox
// extents. planeMode == true: Plane — kind + type + plane normal +
// plane offset, IGNORING measure and extents (a datum face's size may
// legitimately change on edit; its plane is its identity). Plane mode
// refuses anything without plane data on either side.
bool fingerprintMatches(const Fingerprint& stored, const Fingerprint& fresh, bool planeMode)
{
    if (stored.kind != fresh.kind || stored.geomType != fresh.geomType) {
        return false;
    }
    if (planeMode) {
        if (!stored.hasPlane || !fresh.hasPlane) {
            return false;
        }
        // Align the normals: a plane's normal sign may flip if the face
        // orientation flips, so compare with the sign folded out.
        Base::Vector3d fn = fresh.planeNormal;
        double foff = fresh.planeOffset;
        double dot = stored.planeNormal.x * fn.x + stored.planeNormal.y * fn.y
            + stored.planeNormal.z * fn.z;
        if (dot < 0.0) {
            fn = Base::Vector3d(-fn.x, -fn.y, -fn.z);
            foff = -foff;
            dot = -dot;
        }
        if (dot < 1.0 - 1e-6) {
            return false;
        }
        return std::fabs(stored.planeOffset - foff) <= fpAbsTol;
    }
    if (stored.kind == "Vertex") {
        return std::fabs(stored.point.x - fresh.point.x) <= fpPointTol
            && std::fabs(stored.point.y - fresh.point.y) <= fpPointTol
            && std::fabs(stored.point.z - fresh.point.z) <= fpPointTol;
    }
    if (std::fabs(stored.measure - fresh.measure)
        > fpAbsTol + fpRelTol * std::fabs(stored.measure)) {
        return false;
    }
    return std::fabs(stored.bboxSize.x - fresh.bboxSize.x) <= fpAbsTol
        && std::fabs(stored.bboxSize.y - fresh.bboxSize.y) <= fpAbsTol
        && std::fabs(stored.bboxSize.z - fresh.bboxSize.z) <= fpAbsTol;
}

// 0-based slot <-> indexed name boundary conversion. Slot 0 is a
// first-class slot: "Vertex1" == slot 0, "Face1" == slot 0.
int slotFromIndexedName(const std::string& indexed)
{
    auto [type, index] = Part::TopoShape::shapeTypeAndIndex(indexed.c_str());
    (void)type;
    return index - 1;
}

std::string indexedNameFor(TopAbs_ShapeEnum type, int slot)
{
    const char* prefix = (type == TopAbs_FACE)    ? "Face"
                       : (type == TopAbs_EDGE)    ? "Edge"
                       : (type == TopAbs_VERTEX)  ? "Vertex"
                                                  : "Shape";
    return prefix + std::to_string(slot + 1);
}

}  // namespace

DrawViewAnchor::DrawViewAnchor()
{
    ADD_PROPERTY_TYPE(AnchorFeature, (nullptr), "Anchor", App::Prop_None,
                      "Model feature the anchor attaches to (e.g. the Pocket cutting the hole)");
    ADD_PROPERTY_TYPE(AnchorElementKey, (""), "Anchor", App::Prop_None,
                      "Element-map key of the anchored face/edge/vertex within AnchorFeature's shape");
    ADD_PROPERTY_TYPE(AnchorFingerprint, (""), "Anchor", App::Prop_None,
                      "Geometric fingerprint of the anchored element (guard: mismatch fails loud). "
                      "Empty on first execute: the current fingerprint is adopted.");
    AnchorFingerprintMode.setEnums(FingerprintModeEnums);
    ADD_PROPERTY(AnchorFingerprintMode, ((long)0));  // Strict (piece-1 behaviour)
    ADD_PROPERTY_TYPE(AnchorView, (nullptr), "Anchor", App::Prop_None,
                      "DrawViewPart the anchor is displayed on (2D projection is display only)");

    ADD_PROPERTY_TYPE(ResolvedElement, (""), "Anchor", App::Prop_Output,
                      "Indexed name the anchor currently resolves to (e.g. Face10)");
    ADD_PROPERTY_TYPE(ResolvedSlot, (-1), "Anchor", App::Prop_Output,
                      "0-based vector slot the anchor currently resolves to (-1 = unresolved)");
    ADD_PROPERTY_TYPE(ResolvedFingerprint, (""), "Anchor", App::Prop_Output,
                      "Fingerprint freshly computed from the resolved element");
    ADD_PROPERTY_TYPE(ResolvedCentre, (Base::Vector3d(0, 0, 0)), "Anchor", App::Prop_Output,
                      "Centre of mass of the resolved element (diagnosis only, NOT compared)");
    ADD_PROPERTY_TYPE(ProjectedPoint, (Base::Vector3d(0, 0, 0)), "Anchor", App::Prop_Output,
                      "2D projected point of the resolved element in AnchorView (display only)");

    AnchorFeature.setScope(App::LinkScope::Global);
    AnchorView.setScope(App::LinkScope::Global);
    // Hide the DrawView properties that don't apply to an anchor.
    ScaleType.setStatus(App::Property::ReadOnly, true);
    ScaleType.setStatus(App::Property::Hidden, true);
    Scale.setStatus(App::Property::ReadOnly, true);
    Scale.setStatus(App::Property::Hidden, true);
    Rotation.setStatus(App::Property::ReadOnly, true);
    Rotation.setStatus(App::Property::Hidden, true);
    Caption.setStatus(App::Property::Hidden, true);
}

DrawViewAnchor::~DrawViewAnchor() = default;

namespace
{

// Fail loud: console error + exception, so the object goes Invalid
// and a stale resolution is never silently kept. Throws.
[[noreturn]] void anchorFailCtx(const std::string& context, const std::string& message)
{
    Base::Console().error("DrawViewAnchor '%s': %s\n", context.c_str(),
                          message.c_str());
    throw Base::RuntimeError(message);
}

[[noreturn]] void anchorFail(const DrawViewAnchor* self, const std::string& message)
{
    anchorFailCtx(self->getNameInDocument(), message);
}

}  // namespace

// Shared anchor resolution (piece 5): (feature, key) -> current indexed
// element, with the fingerprint guard. DrawViewAnchor::execute() and the
// piece-5 ordinate dimension both resolve through here, so the fail-loud
// discipline is identical in both places: a gone key, an ambiguous
// history tie-set, or a fingerprint mismatch throws (the caller goes
// Invalid) and never silently re-points. An empty storedFingerprint
// adopts the fresh fingerprint (returned; the caller writes it back).
DrawViewAnchor::ResolvedAnchor DrawViewAnchor::resolveAnchor(
    App::DocumentObject* feature,
    const std::string& key,
    const std::string& storedFingerprint,
    bool planeMode,
    const std::string& context)
{
    Part::TopoShape shape = Part::Feature::getTopoShape(
        feature, Part::ShapeOption::ResolveLink | Part::ShapeOption::Transform);
    if (shape.isNull()) {
        anchorFailCtx(context,
                      "AnchorFeature '" + std::string(feature->getNameInDocument())
                          + "' has no shape - cannot resolve element-map key '" + key + "'");
    }

    // --- resolve the key to a current indexed element -------------------
    // 1. Direct: the element still carries this mapped name.
    // 2. History (unique): getRelatedElements, item-1 machinery.
    // 3. History tie-set: getRelatedElementsList, disambiguated by
    //    fingerprint (same pattern as AttachEngine's placement tie-break:
    //    geometry only ever disambiguates history-tied candidates, it
    //    never invents a resolution on its own).
    Data::MappedElement resolved;
    bool haveResolved = false;
    {
        Data::MappedElement direct = shape.getElementName(key.c_str());
        if (direct.name && direct.index) {
            resolved = direct;
            haveResolved = true;
        }
    }
    if (!haveResolved) {
        QVector<Data::MappedElement> related =
            Part::Feature::getRelatedElements(feature, key.c_str());
        if (related.size() == 1) {
            resolved = related.front();
            haveResolved = true;
        }
        else if (related.empty()) {
            QVector<Data::MappedElement> tied =
                Part::Feature::getRelatedElementsList(feature, key.c_str());
            if (!tied.empty()) {
                // Fingerprint-disambiguate the tie set. Exactly one
                // fingerprint match wins; zero or several fail loud.
                Fingerprint stored;
                if (!storedFingerprint.empty() && parseFingerprint(storedFingerprint, stored)) {
                    int matches = 0;
                    Data::MappedElement match;
                    for (auto& cand : tied) {
                        auto [ctype, cidx] = Part::TopoShape::shapeTypeAndIndex(
                            cand.index.toString().c_str());
                        Part::TopoShape sub =
                            shape.getSubTopoShape(ctype, cidx, true);
                        Fingerprint candFp;
                        if (!sub.isNull() && computeFingerprint(sub, candFp)
                            && fingerprintMatches(stored, candFp, planeMode)) {
                            matches++;
                            match = cand;
                        }
                    }
                    if (matches == 1) {
                        resolved = match;
                        haveResolved = true;
                    }
                }
                if (!haveResolved) {
                    anchorFailCtx(context,
                                  "element-map key '" + key + "' has "
                                      + std::to_string(tied.size())
                                      + " history-tied candidates in '"
                                      + feature->getNameInDocument()
                                      + "' and no unique fingerprint match - refusing to guess");
                }
            }
        }
        // related.size() > 1 cannot happen: getRelatedElements returns
        // unique-or-empty by contract; anything else falls through to
        // the failure below.
    }
    if (!haveResolved) {
        anchorFailCtx(context,
                      "element-map key '" + key + "' cannot be resolved in '"
                          + std::string(feature->getNameInDocument())
                          + "' - the anchored element is gone; refusing to re-point");
    }

    std::string indexed = resolved.index.toString();
    auto [elemType, elemIndex] = Part::TopoShape::shapeTypeAndIndex(indexed.c_str());
    if (elemIndex < 1) {
        anchorFailCtx(context,
                      "resolved element '" + indexed + "' has no valid index for key '" + key
                          + "'");
    }
    int slot = elemIndex - 1;  // 0-based slot; slot 0 is addressable

    Part::TopoShape sub = shape.getSubTopoShape(elemType, elemIndex, true);
    if (sub.isNull()) {
        anchorFailCtx(context,
                      "resolved element '" + indexed + "' has no sub-shape in '"
                          + std::string(feature->getNameInDocument()) + "'");
    }
    Fingerprint fresh;
    if (!computeFingerprint(sub, fresh)) {
        anchorFailCtx(context,
                      "cannot fingerprint resolved element '" + indexed + "' for key '" + key
                          + "'");
    }

    // --- fingerprint guard ------------------------------------------------
    // First execute with an empty stored fingerprint adopts it (anchor
    // creation: the GUI command / test computes nothing itself). Every
    // later execute verifies; a mismatch fails loud, never re-points.
    if (!storedFingerprint.empty()) {
        Fingerprint stored;
        if (!parseFingerprint(storedFingerprint, stored)) {
            anchorFailCtx(context,
                          "stored fingerprint '" + storedFingerprint + "' is unparseable");
        }
        if (planeMode && !stored.hasPlane) {
            anchorFailCtx(context,
                          "fingerprint mode is 'Plane' but the stored fingerprint '"
                              + storedFingerprint
                              + "' carries no plane data (adopted in Strict mode or for a "
                                "non-planar element) - re-create the anchor");
        }
        if (!fingerprintMatches(stored, fresh, planeMode)) {
            anchorFailCtx(context,
                          "fingerprint mismatch for key '" + key + "': resolved '" + indexed
                              + "' is " + formatFingerprint(fresh)
                              + " but the anchor was created for " + storedFingerprint
                              + " - refusing to re-point");
        }
    }

    // --- resolved: publish -----------------------------------------------
    // Sanity: the indexed name from the map must agree with the
    // slot-derived name (boundary conversion check).
    std::string derived = indexedNameFor(elemType, slot);
    if (derived != indexed) {
        anchorFailCtx(context,
                      "index boundary mismatch for key '" + key + "': map says '" + indexed
                          + "' but slot " + std::to_string(slot) + " derives '" + derived + "'");
    }
    ResolvedAnchor result;
    result.indexed = indexed;
    result.slot = slot;
    result.fingerprint = formatFingerprint(fresh);
    Base::Vector3d centre;
    if (sub.getCenterOfGravity(centre)) {
        result.centre = centre;
    }
    else {
        result.centre = fresh.point;
    }
    return result;
}

App::DocumentObjectExecReturn* DrawViewAnchor::execute()
{
    // Clear stale outputs first: a failed recompute must never leave
    // a previous successful resolution standing as if it were current.
    ResolvedElement.setValue("");
    ResolvedSlot.setValue(-1);
    ResolvedFingerprint.setValue("");
    ResolvedCentre.setValue(Base::Vector3d(0, 0, 0));
    ProjectedPoint.setValue(Base::Vector3d(0, 0, 0));

    App::DocumentObject* feature = AnchorFeature.getValue();
    if (!feature) {
        anchorFail(this,
                   "AnchorFeature is empty - the anchored feature was deleted or never set");
    }
    std::string key = AnchorElementKey.getValue();
    if (key.empty()) {
        anchorFail(this, "AnchorElementKey is empty - no element-map key to resolve");
    }

    // Resolution + fingerprint guard live in resolveAnchor() (piece 5):
    // the ordinate dimension resolves through the same code.
    std::string storedText = AnchorFingerprint.getValue();
    bool planeMode = std::string(AnchorFingerprintMode.getValueAsString()) == "Plane";
    ResolvedAnchor resolved =
        resolveAnchor(feature, key, storedText, planeMode, getNameInDocument());
    if (storedText.empty()) {
        AnchorFingerprint.setValue(resolved.fingerprint);
    }
    ResolvedElement.setValue(resolved.indexed);
    ResolvedSlot.setValue(resolved.slot);
    ResolvedFingerprint.setValue(resolved.fingerprint);
    ResolvedCentre.setValue(resolved.centre);

    // 2D projection: display only, never identity. AnchorView plays the
    // role the empty References2D companion entry plays for a 3D
    // dimension (the view link the value path needs); the anchor's
    // identity never depends on it.
    if (App::DocumentObject* viewObj = AnchorView.getValue()) {
        if (auto* dvp = freecad_cast<TechDraw::DrawViewPart*>(viewObj)) {
            // projectPoint() projects raw model coords (origin = model
            // origin, unscaled), but the view's HLR geometry is centred
            // on the shape centroid and scaled (DrawViewPart::execute,
            // addPoints). Centre + scale first so the point lands in
            // the same view-local space the scene geometry lives in.
            Base::Vector3d local =
                (ResolvedCentre.getValue() - dvp->getOriginalCentroid())
                * dvp->getScale();
            ProjectedPoint.setValue(dvp->projectPoint(local));
        }
    }

    return DrawView::execute();
}
