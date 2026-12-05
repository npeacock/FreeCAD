/***************************************************************************
 *   Copyright (c) 2026 Neal Peacock <neal@pengpod.com>                    *
 *                                                                         *
 *   This file is part of the FreeCAD CAx development system.              *
 *                                                                         *
 *   This library is free software; you can redistribute it and/or         *
 *   modify it under the terms of the GNU Library General Public           *
 *   License as published by the Free Software Foundation; either          *
 *   version 2 of the License, or (at your option) any later version.      *
 *                                                                         *
 *   This library  is distributed in the hope that it will be useful,      *
 *   but WITHOUT ANY WARRANTY; without even the implied warranty of        *
 *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the         *
 *   GNU Library General Public License for more details.                  *
 *                                                                         *
 *   You should have received a copy of the GNU Library General Public     *
 *   License along with this library; see the file COPYING.LIB. If not,    *
 *   write to the Free Software Foundation, Inc., 59 Temple Place,         *
 *   Suite 330, Boston, MA  02111-1307, USA                                *
 *                                                                         *
 ***************************************************************************/

#include <algorithm>
#include <cmath>
#include <sstream>

#include <BRepAdaptor_Curve.hxx>
#include <BRepAdaptor_Surface.hxx>
#include <BRepBuilderAPI_MakeEdge.hxx>
#include <BRepBuilderAPI_MakeFace.hxx>
#include <BRepBuilderAPI_MakeSolid.hxx>
#include <BRepBuilderAPI_MakeWire.hxx>
#include <BRepBuilderAPI_Sewing.hxx>
#include <BRepCheck_Analyzer.hxx>
#include <BRepGProp.hxx>
#include <BRepOffsetAPI_ThruSections.hxx>
#include <BRepPrimAPI_MakePrism.hxx>
#include <BRepTools.hxx>
#include <BRep_Tool.hxx>
#include <Geom2d_Curve.hxx>
#include <GeomAPI_ProjectPointOnSurf.hxx>
#include <Geom_Curve.hxx>
#include <GProp_GProps.hxx>
#include <Precision.hxx>
#include <TopoDS.hxx>
#include <TopExp.hxx>
#include <TopExp_Explorer.hxx>
#include <gp_Pln.hxx>

#include <App/DocumentObject.h>
#include <App/PropertyGeo.h>
#include <App/PropertyStandard.h>
#include <App/PropertyUnits.h>
#include <Base/BaseClass.h>
#include <Base/Exception.h>
#include <Mod/Part/App/TopoShape.h>

#include "DirectEdit.h"

using namespace PartDesign::DirectEdit;

namespace
{

bool shapeIsValid(const TopoDS_Shape& shape)
{
    if (shape.IsNull()) {
        return false;
    }
    BRepCheck_Analyzer checker(shape);
    return checker.IsValid();
}

bool shapeIsClosed(const TopoDS_Shape& shape)
{
    // Same rule as Part::TopoShape::isClosed for solids and shells.
    if (shape.IsNull()) {
        return false;
    }
    if (shape.ShapeType() == TopAbs_SOLID || shape.ShapeType() == TopAbs_COMPSOLID) {
        TopExp_Explorer xp(shape, TopAbs_SHELL);
        bool closed = true;
        for (; xp.More(); xp.Next()) {
            closed = closed && BRep_Tool::IsClosed(xp.Current());
        }
        return closed;
    }
    return BRep_Tool::IsClosed(shape);
}

std::vector<TopoDS_Shape> subShapes(const TopoDS_Shape& shape, TopAbs_ShapeEnum type)
{
    std::vector<TopoDS_Shape> out;
    TopExp_Explorer xp(shape, type);
    for (; xp.More(); xp.Next()) {
        out.push_back(xp.Current());
    }
    return out;
}

double shapeVolume(const TopoDS_Shape& shape)
{
    GProp_GProps props;
    BRepGProp::VolumeProperties(shape, props);
    return props.Mass();
}

/// Base::Vector3d has no operator<< — format it for error messages.
std::string vecStr(const Base::Vector3d& v)
{
    std::stringstream ss;
    ss << "(" << v.x << ", " << v.y << ", " << v.z << ")";
    return ss.str();
}

void midUV(const TopoDS_Face& face, double& u, double& v)
{
    double u0 = 0.0, u1 = 0.0, v0 = 0.0, v1 = 0.0;
    faceParameterRange(face, u0, u1, v0, v1);
    u = (u0 + u1) / 2.0;
    v = (v0 + v1) / 2.0;
}

/// Return the face oriented so its mid-UV normal points AWAY from
/// the prism interior (`interiorDir` points from the cap into the
/// prism).
TopoDS_Face orientCap(const TopoDS_Face& face, const Base::Vector3d& interiorDir)
{
    double u = 0.0, v = 0.0;
    midUV(face, u, v);
    if (faceNormalAt(face, u, v) * interiorDir > 0.0) {
        return TopoDS::Face(face.Reversed());
    }
    return face;
}

/// Return the wall oriented so its mid-UV normal points away from
/// `interiorPoint` (a point inside the prism, on the pushed face).
TopoDS_Face orientWall(const TopoDS_Face& wall, const Base::Vector3d& interiorPoint)
{
    double u = 0.0, v = 0.0;
    midUV(wall, u, v);
    Base::Vector3d com = faceCenterOfMass(wall);
    if (faceNormalAt(wall, u, v) * (interiorPoint - com) > 0.0) {
        return TopoDS::Face(wall.Reversed());
    }
    return wall;
}

/// Face indices (1-based) of `baseShape` containing `edge`. An edge
/// owned only by the pushed face itself is a seam edge (e.g. a full
/// cylinder's longitudinal seam): a parametrisation artifact, not a
/// solid boundary, and it gets no side wall.
///
/// NOTE: this must compare with IsSame (orientation-blind), exactly
/// as the Python prototype's `_edge_owners` does. A
/// MapShapesAndAncestors lookup does NOT work here: its keys include
/// the edge orientation, so a rim edge shared by two faces — stored
/// once per orientation — looks like it has a single owner and would
/// be wrongly skipped as a seam, leaving the prism shell open.
size_t edgeOwnerCount(const TopoDS_Shape& baseShape, const TopoDS_Edge& edge)
{
    size_t owners = 0;
    TopExp_Explorer faceXp(baseShape, TopAbs_FACE);
    for (; faceXp.More(); faceXp.Next()) {
        TopExp_Explorer edgeXp(faceXp.Current(), TopAbs_EDGE);
        for (; edgeXp.More(); edgeXp.Next()) {
            if (edge.IsSame(edgeXp.Current())) {
                ++owners;
                break;
            }
        }
    }
    return owners;
}

/// Side wall between a boundary edge and its offset counterpart.
/// Closed circle pairs (full-cylinder / cone top and bottom rims)
/// get a planar annulus face (larger circle as the outer wire, the
/// smaller reversed as the hole) so the refine step can merge it with
/// the neighbouring planar face after the boolean — a ruled BSpline
/// annulus survives as a spurious extra face (measured 2026-11-29:
/// boss +2 mm fused to 9 faces with ruled walls, 8 with planar
/// annuli). Open edges get a planar wire face when it is valid and
/// matches the ruled surface's area, else the ruled surface as the
/// fallback. Throws Base::ValueError if no wall can be built.
TopoDS_Face sideWall(const TopoDS_Edge& e1, const TopoDS_Edge& e2)
{
    BRepAdaptor_Curve c1(e1);
    BRepAdaptor_Curve c2(e2);
    if (c1.GetType() == GeomAbs_Circle && c2.GetType() == GeomAbs_Circle
        && BRep_Tool::IsClosed(e1) && BRep_Tool::IsClosed(e2)) {
        try {
            const TopoDS_Edge& outer = c1.Circle().Radius() >= c2.Circle().Radius() ? e1 : e2;
            const TopoDS_Edge& inner = c1.Circle().Radius() >= c2.Circle().Radius() ? e2 : e1;
            BRepBuilderAPI_MakeWire outerWire(outer);
            BRepBuilderAPI_MakeWire innerWire(TopoDS::Edge(inner.Reversed()));
            BRepBuilderAPI_MakeFace mkFace(outerWire.Wire(), Standard_True);
            mkFace.Add(innerWire.Wire());
            TopoDS_Face annulus = mkFace.Face();
            double expected = std::abs(
                M_PI
                * (std::pow(BRepAdaptor_Curve(outer).Circle().Radius(), 2)
                   - std::pow(BRepAdaptor_Curve(inner).Circle().Radius(), 2)));
            if (shapeIsValid(annulus) && std::abs(std::abs(faceArea(annulus)) - expected) < 0.01) {
                return annulus;
            }
        }
        catch (const Standard_Failure&) {
            // fall through to the wire face / ruled surface
        }
    }
    // Ruled surface first: the planar wire face is accepted only if
    // it matches the ruled surface's area.
    Part::TopoShape ruled;
    try {
        ruled = Part::TopoShape().makeElementRuledSurface(
            {Part::TopoShape(e1), Part::TopoShape(e2)}
        );
    }
    catch (const Standard_Failure& e) {
        throw Base::ValueError(
            std::string("PushFace: cannot build a side wall: ") + e.GetMessageString()
        );
    }
    try {
        std::vector<TopoDS_Shape> ruledFaces = subShapes(ruled.getShape(), TopAbs_FACE);
        if (!ruledFaces.empty()) {
            double ruledArea = std::abs(faceArea(TopoDS::Face(ruledFaces.front())));
            TopoDS_Vertex v1first = TopExp::FirstVertex(e1, Standard_True);
            TopoDS_Vertex v1last = TopExp::LastVertex(e1, Standard_True);
            TopoDS_Vertex v2first = TopExp::FirstVertex(e2, Standard_True);
            TopoDS_Vertex v2last = TopExp::LastVertex(e2, Standard_True);
            BRepBuilderAPI_MakeEdge connEnd(
                BRep_Tool::Pnt(v1last), BRep_Tool::Pnt(v2last)
            );
            BRepBuilderAPI_MakeEdge connStart(
                BRep_Tool::Pnt(v2first), BRep_Tool::Pnt(v1first)
            );
            BRepBuilderAPI_MakeWire mkWire;
            mkWire.Add(e1);
            mkWire.Add(connEnd.Edge());
            mkWire.Add(TopoDS::Edge(e2.Reversed()));
            mkWire.Add(connStart.Edge());
            BRepBuilderAPI_MakeFace mkFace(mkWire.Wire(), Standard_True);
            TopoDS_Face planar = mkFace.Face();
            if (shapeIsValid(planar) && faceArea(planar) > 0.0
                && std::abs(std::abs(faceArea(planar)) - ruledArea)
                    < 0.01 * std::max(1.0, ruledArea)) {
                return planar;
            }
        }
    }
    catch (const Standard_Failure&) {
        // fall through to the ruled surface
    }
    std::vector<TopoDS_Shape> ruledFaces = subShapes(ruled.getShape(), TopAbs_FACE);
    if (ruledFaces.empty()) {
        throw Base::ValueError("PushFace: cannot build a side wall: ruled surface is empty");
    }
    return TopoDS::Face(ruledFaces.front());
}

/// Fail loudly ONLY on a BOP self-intersection of the offset face.
/// `TopoShape::analyze(true, ...)` raises nothing — it returns false
/// and writes the findings to the stream. Only `SelfIntersect` fails
/// here; any other BOP complaint (e.g. `InvalidCurveOnSurface`) fires
/// on known-good geometry too and is ignored (see Piece 2 results
/// §6). `isValid()` remains the validity gate.
void bopSelfIntersectCheck(const Part::TopoShape& shape, const std::string& what)
{
    std::stringstream str;
    if (!shape.analyze(true, str)) {
        if (str.str().find("SelfIntersect") != std::string::npos) {
            throw Base::ValueError(
                "PushFace: " + what + " self-intersects (BOP check): " + str.str()
            );
        }
    }
}

}  // namespace

namespace PartDesign
{
namespace DirectEdit
{

std::string surfaceTypeName(const TopoDS_Face& face)
{
    BRepAdaptor_Surface adaptor(face);
    switch (adaptor.GetType()) {
        case GeomAbs_Plane:
            return "Part::GeomPlane";
        case GeomAbs_Cylinder:
            return "Part::GeomCylinder";
        case GeomAbs_Cone:
            return "Part::GeomCone";
        case GeomAbs_Sphere:
            return "Part::GeomSphere";
        case GeomAbs_Torus:
            return "Part::GeomTorus";
        case GeomAbs_BSplineSurface:
            return "Part::GeomBSplineSurface";
        case GeomAbs_BezierSurface:
            return "Part::GeomBezierSurface";
        case GeomAbs_SurfaceOfRevolution:
            return "Part::GeomSurfaceOfRevolution";
        case GeomAbs_SurfaceOfExtrusion:
            return "Part::GeomSurfaceOfExtrusion";
        case GeomAbs_OffsetSurface:
            return "Part::GeomOffsetSurface";
        default:
            return "Part::GeomOtherSurface";
    }
}

double faceArea(const TopoDS_Face& face)
{
    GProp_GProps props;
    BRepGProp::SurfaceProperties(face, props);
    return props.Mass();
}

Base::Vector3d faceCenterOfMass(const TopoDS_Face& face)
{
    GProp_GProps props;
    BRepGProp::SurfaceProperties(face, props);
    gp_Pnt p = props.CentreOfMass();
    return Base::Vector3d(p.X(), p.Y(), p.Z());
}

Base::Vector3d faceNormalAt(const TopoDS_Face& face, double u, double v)
{
    // Surface normal is dU x dV of the underlying surface (location
    // aware via the adaptor); the face orientation flips it. This is
    // the explicit form of what Python's face.normalAt returns.
    BRepAdaptor_Surface adaptor(face);
    gp_Pnt p;
    gp_Vec dU, dV;
    adaptor.D1(u, v, p, dU, dV);
    gp_Vec n = dU.Crossed(dV);
    if (n.Magnitude() < Precision::Confusion()) {
        throw Base::ValueError("PushFace: cannot compute a face normal (degenerate parameters)");
    }
    n.Normalize();
    if (face.Orientation() == TopAbs_REVERSED) {
        n.Reverse();
    }
    return Base::Vector3d(n.X(), n.Y(), n.Z());
}

void faceParameterRange(
    const TopoDS_Face& face,
    double& u0,
    double& u1,
    double& v0,
    double& v1
)
{
    BRepTools::UVBounds(face, u0, u1, v0, v1);
}

Base::Vector3d faceMidPoint(const TopoDS_Face& face)
{
    double u = 0.0, v = 0.0;
    midUV(face, u, v);
    BRepAdaptor_Surface adaptor(face);
    gp_Pnt p = adaptor.Value(u, v);
    return Base::Vector3d(p.X(), p.Y(), p.Z());
}

Fingerprint fingerprintOf(const TopoDS_Face& face)
{
    Fingerprint fp;
    fp.surfaceType = surfaceTypeName(face);
    fp.area = faceArea(face);
    fp.com = faceCenterOfMass(face);
    fp.normal = faceNormalAt(face, 0.0, 0.0);
    if (fp.surfaceType == "Part::GeomCylinder" || fp.surfaceType == "Part::GeomCone") {
        BRepAdaptor_Surface adaptor(face);
        try {
            if (fp.surfaceType == "Part::GeomCylinder") {
                gp_Cylinder cyl = adaptor.Cylinder();
                gp_Ax1 axis = cyl.Axis();
                gp_Pnt loc = axis.Location();
                fp.axis = Base::Vector3d(
                    axis.Direction().X(), axis.Direction().Y(), axis.Direction().Z()
                );
                fp.axisCenter = Base::Vector3d(loc.X(), loc.Y(), loc.Z());
                fp.radius = cyl.Radius();
            }
            else {
                gp_Cone cone = adaptor.Cone();
                gp_Ax1 axis = cone.Axis();
                gp_Pnt loc = axis.Location();
                fp.axis = Base::Vector3d(
                    axis.Direction().X(), axis.Direction().Y(), axis.Direction().Z()
                );
                fp.axisCenter = Base::Vector3d(loc.X(), loc.Y(), loc.Z());
                fp.radius = cone.RefRadius();
                fp.semiAngle = cone.SemiAngle();
            }
        }
        catch (const Standard_Failure&) {
            // Axis unreadable: leave the zero axis; the mismatch check
            // skips the axis test when the stored axis is near-zero.
        }
    }
    return fp;
}

std::string fingerprintMismatch(const Fingerprint& stored, const TopoDS_Face& face)
{
    std::string type = surfaceTypeName(face);
    if (stored.surfaceType != type) {
        return "surface type changed: recorded " + stored.surfaceType + ", resolved " + type;
    }
    if (stored.surfaceType == "Part::GeomCylinder" || stored.surfaceType == "Part::GeomCone") {
        if (stored.axis.Length() > 0.5) {
            BRepAdaptor_Surface adaptor(face);
            Base::Vector3d raxis;
            Base::Vector3d rcenter;
            try {
                if (stored.surfaceType == "Part::GeomCylinder") {
                    gp_Ax1 axis = adaptor.Cylinder().Axis();
                    raxis = Base::Vector3d(
                        axis.Direction().X(), axis.Direction().Y(), axis.Direction().Z()
                    );
                    gp_Pnt loc = axis.Location();
                    rcenter = Base::Vector3d(loc.X(), loc.Y(), loc.Z());
                }
                else {
                    gp_Ax1 axis = adaptor.Cone().Axis();
                    raxis = Base::Vector3d(
                        axis.Direction().X(), axis.Direction().Y(), axis.Direction().Z()
                    );
                    gp_Pnt loc = axis.Location();
                    rcenter = Base::Vector3d(loc.X(), loc.Y(), loc.Z());
                }
            }
            catch (const Standard_Failure& e) {
                return std::string("cannot read resolved axis: ") + e.GetMessageString();
            }
            if (std::abs(stored.axis * raxis) < axisDotMin) {
                std::stringstream ss;
                ss << "axis changed: recorded " << vecStr(stored.axis) << ", resolved " << vecStr(raxis);
                return ss.str();
            }
            Base::Vector3d drift = stored.axisCenter - rcenter;
            Base::Vector3d perp = drift - raxis * (drift * raxis);
            if (perp.Length() > axisLineTol) {
                std::stringstream ss;
                ss << "axis line moved " << perp.Length() << " mm (recorded centre "
                   << vecStr(stored.axisCenter) << ", resolved centre " << vecStr(rcenter) << ")";
                return ss.str();
            }
        }
        if (stored.surfaceType == "Part::GeomCone") {
            double rsemi = 0.0;
            try {
                rsemi = BRepAdaptor_Surface(face).Cone().SemiAngle();
            }
            catch (const Standard_Failure& e) {
                return std::string("cannot read resolved semi-angle: ") + e.GetMessageString();
            }
            if (std::abs(rsemi - stored.semiAngle) > semiAngleTol) {
                std::stringstream ss;
                ss << "semi-angle changed: recorded " << stored.semiAngle << ", resolved "
                   << rsemi;
                return ss.str();
            }
        }
        return std::string();
    }
    double areaTol = std::max(0.01, areaRelTol * std::abs(stored.area));
    double area = faceArea(face);
    if (std::abs(area - stored.area) > areaTol) {
        std::stringstream ss;
        ss << "area changed: recorded " << stored.area << ", resolved " << area;
        return ss.str();
    }
    Base::Vector3d normal = faceNormalAt(face, 0.0, 0.0);
    if (stored.normal * normal < normalDotMin) {
        std::stringstream ss;
        ss << "normal changed: recorded " << vecStr(stored.normal) << ", resolved " << vecStr(normal);
        return ss.str();
    }
    Base::Vector3d drift = faceCenterOfMass(face) - stored.com;
    double parallel = drift * stored.normal;
    Base::Vector3d perp = drift - stored.normal * parallel;
    if (perp.Length() > comPerpTol) {
        std::stringstream ss;
        ss << "centre of mass moved " << perp.Length()
           << " mm perpendicular to the recorded normal (recorded " << vecStr(stored.com)
           << ", resolved " << vecStr(faceCenterOfMass(face)) << ")";
        return ss.str();
    }
    return std::string();
}

namespace
{

template<typename PropType>
PropType* getProp(App::DocumentObject* obj, const char* name)
{
    App::Property* prop = obj->getPropertyByName(name);
    if (!prop) {
        return nullptr;
    }
    return freecad_cast<PropType*>(prop);
}

template<typename PropType>
const PropType* getProp(const App::DocumentObject* obj, const char* name)
{
    const App::Property* prop = obj->getPropertyByName(name);
    if (!prop) {
        return nullptr;
    }
    return freecad_cast<const PropType*>(prop);
}

}  // namespace

Fingerprint readFingerprint(const App::DocumentObject* obj)
{
    Fingerprint fp;
    if (const auto* p = getProp<App::PropertyString>(obj, "FaceSurfaceType")) {
        fp.surfaceType = p->getValue();
    }
    if (const auto* p = getProp<App::PropertyFloat>(obj, "FaceArea")) {
        fp.area = p->getValue();
    }
    if (const auto* p = getProp<App::PropertyVector>(obj, "FaceCenter")) {
        fp.com = p->getValue();
    }
    if (const auto* p = getProp<App::PropertyVector>(obj, "FaceNormal")) {
        fp.normal = p->getValue();
    }
    if (const auto* p = getProp<App::PropertyVector>(obj, "FaceAxis")) {
        fp.axis = p->getValue();
    }
    if (const auto* p = getProp<App::PropertyVector>(obj, "FaceAxisCenter")) {
        fp.axisCenter = p->getValue();
    }
    if (const auto* p = getProp<App::PropertyFloat>(obj, "FaceRadius")) {
        fp.radius = p->getValue();
    }
    if (const auto* p = getProp<App::PropertyFloat>(obj, "FaceSemiAngle")) {
        fp.semiAngle = p->getValue();
    }
    return fp;
}

bool hasFingerprint(const App::DocumentObject* obj)
{
    Fingerprint fp = readFingerprint(obj);
    return !fp.surfaceType.empty() && fp.area > 0.0;
}

void writeFingerprint(App::DocumentObject* obj, const Fingerprint& fp)
{
    if (auto* p = getProp<App::PropertyString>(obj, "FaceSurfaceType")) {
        p->setValue(fp.surfaceType);
    }
    if (auto* p = getProp<App::PropertyFloat>(obj, "FaceArea")) {
        p->setValue(fp.area);
    }
    if (auto* p = getProp<App::PropertyVector>(obj, "FaceCenter")) {
        p->setValue(fp.com);
    }
    if (auto* p = getProp<App::PropertyVector>(obj, "FaceNormal")) {
        p->setValue(fp.normal);
    }
    if (auto* p = getProp<App::PropertyVector>(obj, "FaceAxis")) {
        p->setValue(fp.axis);
    }
    if (auto* p = getProp<App::PropertyVector>(obj, "FaceAxisCenter")) {
        p->setValue(fp.axisCenter);
    }
    if (auto* p = getProp<App::PropertyFloat>(obj, "FaceRadius")) {
        p->setValue(fp.radius);
    }
    if (auto* p = getProp<App::PropertyFloat>(obj, "FaceSemiAngle")) {
        p->setValue(fp.semiAngle);
    }
}

TopoDS_Shape buildPrism(
    const TopoDS_Shape& baseShape,
    const TopoDS_Face& face,
    double distance
)
{
    if (surfaceTypeName(face) == "Part::GeomPlane") {
        Base::Vector3d n = faceNormalAt(face, 0.0, 0.0);
        gp_Vec vec(n.x * distance, n.y * distance, n.z * distance);
        BRepPrimAPI_MakePrism mkPrism(face, vec);
        if (!mkPrism.IsDone()) {
            throw Base::ValueError("PushFace: could not build the prism");
        }
        TopoDS_Shape prism = mkPrism.Shape();
        if (prism.IsNull() || subShapes(prism, TopAbs_SOLID).empty()) {
            throw Base::ValueError("PushFace: could not build the prism");
        }
        return prism;
    }

    // Piece 2 offset-surface prism.
    Part::TopoShape faceTopo(face);
    TopoDS_Shape offsetShape;
    try {
        offsetShape = faceTopo.makeOffsetShape(distance, offsetTol);
    }
    catch (const Standard_Failure& e) {
        std::stringstream ss;
        ss << "PushFace: cannot offset " << surfaceTypeName(face) << " by " << distance
           << " mm: " << e.GetMessageString();
        throw Base::ValueError(ss.str());
    }
    if (offsetShape.IsNull()) {
        std::stringstream ss;
        ss << "PushFace: offset of " << surfaceTypeName(face) << " by " << distance
           << " mm produced a null shape — expected exactly one offset face";
        throw Base::ValueError(ss.str());
    }
    std::vector<TopoDS_Shape> offsetFaces = subShapes(offsetShape, TopAbs_FACE);
    if (offsetFaces.size() != 1) {
        std::stringstream ss;
        ss << "PushFace: offset of " << surfaceTypeName(face) << " by " << distance
           << " mm produced " << offsetFaces.size() << " faces — expected exactly one offset face";
        throw Base::ValueError(ss.str());
    }
    TopoDS_Face offsetFace = TopoDS::Face(offsetFaces.front());
    if (!shapeIsValid(offsetFace)) {
        std::stringstream ss;
        ss << "PushFace: offset face of " << surfaceTypeName(face) << " by " << distance
           << " mm is invalid";
        throw Base::ValueError(ss.str());
    }
    // Self-intersection: isValid() does not catch it (sharp spline
    // case), the BOP SelfIntersect signal does — fail loudly, never
    // build on it.
    bopSelfIntersectCheck(Part::TopoShape(offsetFace), "offset face");
    std::vector<TopoDS_Shape> origEdges = subShapes(face, TopAbs_EDGE);
    std::vector<TopoDS_Shape> offEdges = subShapes(offsetFace, TopAbs_EDGE);
    if (origEdges.size() != offEdges.size()) {
        std::stringstream ss;
        ss << "PushFace: offset face has " << offEdges.size() << " edges, the original has "
           << origEdges.size() << " — cannot pair boundary edges";
        throw Base::ValueError(ss.str());
    }
    Base::Vector3d pOrig = faceMidPoint(face);
    Base::Vector3d pOff = faceMidPoint(offsetFace);
    std::vector<TopoDS_Face> faces;
    faces.push_back(orientCap(face, pOff - pOrig));
    faces.push_back(orientCap(offsetFace, pOrig - pOff));
    for (size_t i = 0; i < origEdges.size(); ++i) {
        TopoDS_Edge e1 = TopoDS::Edge(origEdges[i]);
        TopoDS_Edge e2 = TopoDS::Edge(offEdges[i]);
        if (edgeOwnerCount(baseShape, e1) <= 1) {
            continue;  // seam edge: no wall
        }
        TopoDS_Face wall = sideWall(e1, e2);
        faces.push_back(orientWall(wall, pOrig));
    }
    BRepBuilderAPI_Sewing sewer(1e-6);
    for (const TopoDS_Face& f : faces) {
        sewer.Add(f);
    }
    try {
        sewer.Perform();
    }
    catch (const Standard_Failure& e) {
        throw Base::ValueError(
            std::string("PushFace: cannot sew the offset prism shell: ") + e.GetMessageString()
        );
    }
    TopoDS_Shape shell = sewer.SewedShape();
    if (shell.IsNull() || !shapeIsValid(shell) || !shapeIsClosed(shell)) {
        throw Base::ValueError("PushFace: offset prism shell is not a valid closed shell");
    }
    BRepBuilderAPI_MakeSolid mkSolid(TopoDS::Shell(shell));
    TopoDS_Shape solid = mkSolid.Solid();
    if (solid.IsNull() || !shapeIsValid(solid) || !shapeIsClosed(solid)
        || shapeVolume(solid) <= 0.0) {
        throw Base::ValueError(
            "PushFace: offset prism is not a valid closed solid with positive volume"
        );
    }
    // No BOP check on the prism: probe14 showed check(True) raising
    // InvalidCurveOnSurface on a valid + closed prism (and on the
    // exact Piece 1 planar result) — a false positive. isValid() +
    // isClosed() + positive volume is the prism gate.
    return solid;
}

std::string deleteFaceStillPresent(
    const Part::TopoShape& result,
    const Fingerprint& stored
)
{
    std::vector<TopoDS_Shape> faces = result.getSubShapes(TopAbs_FACE);
    for (size_t i = 0; i < faces.size(); ++i) {
        TopoDS_Face face = TopoDS::Face(faces[i]);
        if (!fingerprintMismatch(stored, face).empty()) {
            continue;
        }
        Base::Vector3d com = faceCenterOfMass(face);
        if ((com - stored.com).Length() > deleteComTol) {
            continue;
        }
        if (stored.surfaceType == "Part::GeomCylinder"
            || stored.surfaceType == "Part::GeomCone") {
            double radius = 0.0;
            try {
                BRepAdaptor_Surface adaptor(face);
                radius = stored.surfaceType == "Part::GeomCylinder"
                    ? adaptor.Cylinder().Radius()
                    : adaptor.Cone().RefRadius();
            }
            catch (const Standard_Failure&) {
                continue;
            }
            if (std::abs(radius - stored.radius) > deleteRadiusTol) {
                continue;
            }
        }
        return "Face" + std::to_string(i + 1);
    }
    return std::string();
}

// ---------------------------------------------------------------------------
// Piece 6 — neighbour trim (plan §8 Piece 6). The prism ± boolean is
// exact when every neighbour of the pushed face is parallel to the
// push direction. When a neighbour is ANGLED to the push, the boolean
// leaves a step: the neighbour does not extend and the result is a
// valid solid with the WRONG volume (measured DE-08: chamfer block,
// end face +3 mm: boolean 8050 mm^3, trim 7960 mm^3). The v1 code
// returned that boolean answer silently; Piece 6 detects the case
// and either trims it or refuses it, never silently.
//
// Experiment (a) — BRepTools_Modifier surgery — FAILED (probes6):
// a NewSurface-only modification moves the face's surface and keeps
// every edge/vertex exactly as before, so the result is an invalid,
// unclosed shell (DE-08 +3 mm: BRepCheck invalid, closed-flag
// false, garbage volume 7850). The modifier does NOT re-trim
// neighbours on its own. Experiment (b) — ThruSections rebuild —
// ships for the clean case below.
// ---------------------------------------------------------------------------

namespace
{

/// (point, plane) of a planar face: centre of mass (in the plane) +
/// the underlying gp_Pln.
void planeOfFace(const TopoDS_Face& face, gp_Pnt& point, gp_Pln& plane)
{
    Base::Vector3d com = faceCenterOfMass(face);
    point = gp_Pnt(com.x, com.y, com.z);
    BRepAdaptor_Surface adaptor(face);
    plane = adaptor.Plane();
}

/// Intersection point of three planes. Throws Base::ValueError if the
/// planes are (near-)parallel — the vertex cannot be re-trimmed.
gp_Pnt triplePlanePoint(const gp_Pln& p1, const gp_Pln& p2, const gp_Pln& p3)
{
    gp_Vec n1(p1.Axis().Direction());
    gp_Vec n2(p2.Axis().Direction());
    gp_Vec n3(p3.Axis().Direction());
    gp_Vec o1(p1.Location().X(), p1.Location().Y(), p1.Location().Z());
    gp_Vec o2(p2.Location().X(), p2.Location().Y(), p2.Location().Z());
    gp_Vec o3(p3.Location().X(), p3.Location().Y(), p3.Location().Z());
    double d1 = n1.Dot(o1);
    double d2 = n2.Dot(o2);
    double d3 = n3.Dot(o3);
    gp_Vec c23 = n2.Crossed(n3);
    gp_Vec c31 = n3.Crossed(n1);
    gp_Vec c12 = n1.Crossed(n2);
    double det = n1.Dot(c23);
    if (std::abs(det) < trimDetTol) {
        std::stringstream ss;
        ss << "PushFace: trim: triple plane intersection degenerate (det="
           << det << ") — the trim cannot place a wire vertex";
        throw Base::ValueError(ss.str());
    }
    gp_Vec p = c23.Multiplied(d1)
        .Added(c31.Multiplied(d2))
        .Added(c12.Multiplied(d3))
        .Divided(det);
    return gp_Pnt(p.X(), p.Y(), p.Z());
}

/// The single other face of `baseShape` sharing `edge`, or throw (a
/// wire edge with 0 or 2+ other owners cannot be re-trimmed).
TopoDS_Face neighbourAcross(
    const TopoDS_Shape& baseShape,
    const TopoDS_Face& face,
    const TopoDS_Edge& edge
)
{
    std::vector<TopoDS_Face> others;
    TopExp_Explorer faceXp(baseShape, TopAbs_FACE);
    for (; faceXp.More(); faceXp.Next()) {
        TopoDS_Face f = TopoDS::Face(faceXp.Current());
        if (f.IsSame(face)) {
            continue;
        }
        TopExp_Explorer edgeXp(f, TopAbs_EDGE);
        for (; edgeXp.More(); edgeXp.Next()) {
            if (edge.IsSame(edgeXp.Current())) {
                others.push_back(f);
                break;
            }
        }
    }
    if (others.size() != 1) {
        std::stringstream ss;
        ss << "PushFace: trim: a wire edge has " << others.size()
           << " other owners, expected 1";
        throw Base::ValueError(ss.str());
    }
    return others.front();
}

/// Rebuild coplanar loft walls as true plane faces (see
/// _replanarize_loft in the Python prototype). ThruSections emits
/// ruled walls as BSpline surfaces even when geometrically planar;
/// the refine step cannot merge those with the planar neighbour
/// faces, so the fuse leaves a spurious seam. A wall whose boundary
/// vertices are coplanar is rebuilt as a true plane from a wire of
/// straight-line edges between the same vertices (the loft's
/// connector edges are BSpline/Bezier curves that are geometrically
/// straight — building a face on the original wire returns a BSpline
/// face again — so the wire itself must be straightened). Returns
/// the rebuilt solid; throws Base::ValueError if a wall is genuinely
/// warped or the rebuilt shell is not a valid closed solid with the
/// loft's volume.
TopoDS_Shape replanarizeLoft(const TopoDS_Shape& loft)
{
    std::vector<TopoDS_Face> faces;
    std::vector<TopoDS_Shape> loftFaces = subShapes(loft, TopAbs_FACE);
    for (const TopoDS_Shape& wallShape : loftFaces) {
        TopoDS_Face wall = TopoDS::Face(wallShape);
        BRepAdaptor_Surface adaptor(wall);
        if (adaptor.GetType() == GeomAbs_Plane) {
            faces.push_back(wall);
            continue;
        }
        TopoDS_Wire wire = BRepTools::OuterWire(wall);
        std::vector<gp_Pnt> pts;
        TopExp_Explorer vXp(wire, TopAbs_VERTEX);
        for (; vXp.More(); vXp.Next()) {
            pts.push_back(BRep_Tool::Pnt(TopoDS::Vertex(vXp.Current())));
        }
        if (pts.size() < 3) {
            std::stringstream ss;
            ss << "PushFace: trim: loft wall has " << pts.size()
               << " vertices, cannot fit a plane";
            throw Base::ValueError(ss.str());
        }
        gp_Pnt p0 = pts.front();
        gp_Vec normal(0.0, 0.0, 0.0);
        bool haveNormal = false;
        for (size_t i = 1; i < pts.size() && !haveNormal; ++i) {
            for (size_t j = 2; j < pts.size() && !haveNormal; ++j) {
                gp_Vec c = gp_Vec(pts[i].XYZ().Subtracted(p0.XYZ()))
                    .Crossed(gp_Vec(pts[j].XYZ().Subtracted(p0.XYZ())));
                if (c.Magnitude() > 1e-12) {
                    normal = c;
                    haveNormal = true;
                }
            }
        }
        if (!haveNormal) {
            throw Base::ValueError(
                "PushFace: trim: loft wall vertices are collinear, cannot fit a plane"
            );
        }
        normal.Normalize();
        for (const gp_Pnt& p : pts) {
            double off = std::abs(gp_Vec(p.XYZ().Subtracted(p0.XYZ())).Dot(normal));
            if (off > 1e-6) {
                std::stringstream ss;
                ss << "PushFace: trim: loft wall is genuinely warped (vertex " << off
                   << " mm off the fitted plane) — trim refused";
                throw Base::ValueError(ss.str());
            }
        }
        BRepBuilderAPI_MakeWire mkWire;
        TopExp_Explorer eXp(wire, TopAbs_EDGE);
        for (; eXp.More(); eXp.Next()) {
            TopoDS_Edge e = TopoDS::Edge(eXp.Current());
            TopoDS_Vertex vFirst = TopExp::FirstVertex(e, Standard_True);
            TopoDS_Vertex vLast = TopExp::LastVertex(e, Standard_True);
            BRepBuilderAPI_MakeEdge mkEdge(
                BRep_Tool::Pnt(vFirst), BRep_Tool::Pnt(vLast)
            );
            if (!mkEdge.IsDone()) {
                throw Base::ValueError(
                    "PushFace: trim: cannot straighten a loft wall edge"
                );
            }
            mkWire.Add(mkEdge.Edge());
        }
        if (!mkWire.IsDone()) {
            throw Base::ValueError(
                "PushFace: trim: cannot build the straightened loft-wall wire"
            );
        }
        TopoDS_Wire straightWire = mkWire.Wire();
        if (!BRep_Tool::IsClosed(straightWire)) {
            throw Base::ValueError(
                "PushFace: trim: straightened loft-wall wire is not closed"
            );
        }
        BRepBuilderAPI_MakeFace mkFace(straightWire, Standard_True);
        if (!mkFace.IsDone()) {
            throw Base::ValueError(
                "PushFace: trim: planar rebuild of a loft wall failed"
            );
        }
        TopoDS_Face planar = mkFace.Face();
        BRepAdaptor_Surface pAdaptor(planar);
        GProp_GProps wallProps, planarProps;
        BRepGProp::SurfaceProperties(wall, wallProps);
        BRepGProp::SurfaceProperties(planar, planarProps);
        if (pAdaptor.GetType() != GeomAbs_Plane || !shapeIsValid(planar)
            || std::abs(planarProps.Mass() - wallProps.Mass())
                > std::max(0.01, 0.001 * wallProps.Mass())) {
            std::stringstream ss;
            ss << "PushFace: trim: planar rebuild of a loft wall failed (area "
               << planarProps.Mass() << " vs " << wallProps.Mass() << ")";
            throw Base::ValueError(ss.str());
        }
        faces.push_back(planar);
    }
    BRepBuilderAPI_Sewing sewer(1e-6);
    for (const TopoDS_Face& f : faces) {
        sewer.Add(f);
    }
    try {
        sewer.Perform();
    }
    catch (const Standard_Failure& e) {
        throw Base::ValueError(
            std::string("PushFace: trim: cannot sew the re-planarized loft shell: ")
            + e.GetMessageString()
        );
    }
    TopoDS_Shape shell = sewer.SewedShape();
    if (shell.IsNull() || !shapeIsValid(shell) || !shapeIsClosed(shell)) {
        throw Base::ValueError(
            "PushFace: trim: re-planarized loft shell is not a valid closed shell"
        );
    }
    BRepBuilderAPI_MakeSolid mkSolid(TopoDS::Shell(shell));
    TopoDS_Shape solid = mkSolid.Solid();
    if (solid.IsNull() || !shapeIsValid(solid) || !shapeIsClosed(solid)
        || shapeVolume(solid) <= 0.0) {
        throw Base::ValueError(
            "PushFace: trim: re-planarized loft is not a valid closed solid "
            "with positive volume"
        );
    }
    if (std::abs(shapeVolume(solid) - shapeVolume(loft))
        > std::max(0.01, 0.001 * shapeVolume(loft))) {
        std::stringstream ss;
        ss << "PushFace: trim: re-planarized loft volume " << shapeVolume(solid)
           << " != loft volume " << shapeVolume(loft)
           << " — the repair changed the geometry";
        throw Base::ValueError(ss.str());
    }
    return solid;
}

}  // namespace

bool trimRequired(
    const TopoDS_Shape& baseShape,
    const TopoDS_Face& face,
    std::string& detail
)
{
    if (surfaceTypeName(face) != "Part::GeomPlane") {
        detail = "non-planar pushed face — detector not applied";
        return false;
    }
    Base::Vector3d push = faceNormalAt(face, 0.0, 0.0);
    double worst = 0.0;
    std::string worstDesc;
    std::vector<TopoDS_Shape> faceEdges = subShapes(face, TopAbs_EDGE);
    TopExp_Explorer nbXp(baseShape, TopAbs_FACE);
    for (; nbXp.More(); nbXp.Next()) {
        TopoDS_Face nb = TopoDS::Face(nbXp.Current());
        if (nb.IsSame(face)) {
            continue;
        }
        for (const TopoDS_Shape& edgeShape : faceEdges) {
            TopoDS_Edge edge = TopoDS::Edge(edgeShape);
            bool shared = false;
            TopExp_Explorer eXp(nb, TopAbs_EDGE);
            for (; eXp.More(); eXp.Next()) {
                if (edge.IsSame(eXp.Current())) {
                    shared = true;
                    break;
                }
            }
            if (!shared) {
                continue;
            }
            // Sample the neighbour's normal at points ON the shared
            // edge: the pcurve gives the (u, v) on the neighbour
            // face; if the edge has no pcurve there, project the
            // edge point onto the neighbour surface instead.
            double pFirst = 0.0, pLast = 0.0;
            Handle(Geom2d_Curve) pcurve;
            try {
                pcurve = BRep_Tool::CurveOnSurface(edge, nb, pFirst, pLast);
            }
            catch (const Standard_Failure&) {
                pcurve.Nullify();
            }
            for (double t : {0.25, 0.5, 0.75}) {
                try {
                    double u = 0.0, v = 0.0;
                    if (!pcurve.IsNull()) {
                        gp_Pnt2d p2 = pcurve->Value(
                            pFirst + t * (pLast - pFirst)
                        );
                        u = p2.X();
                        v = p2.Y();
                    }
                    else {
                        double cFirst = 0.0, cLast = 0.0;
                        Handle(Geom_Curve) curve =
                            BRep_Tool::Curve(edge, cFirst, cLast);
                        if (curve.IsNull()) {
                            detail = "cannot sample neighbour normal: "
                                     "shared edge has no 3D curve";
                            return true;
                        }
                        gp_Pnt pnt = curve->Value(
                            cFirst + t * (cLast - cFirst)
                        );
                        GeomAPI_ProjectPointOnSurf proj(
                            pnt, BRep_Tool::Surface(nb)
                        );
                        if (proj.NbPoints() < 1) {
                            detail = "cannot sample neighbour normal: "
                                     "projection onto the neighbour surface failed";
                            return true;
                        }
                        proj.Parameters(1, u, v);
                    }
                    Base::Vector3d nn = faceNormalAt(nb, u, v);
                    double d = std::abs(nn * push);
                    if (d > worst) {
                        worst = d;
                        std::stringstream ss;
                        ss << surfaceTypeName(nb) << " dot=" << d
                           << " at t=" << t;
                        worstDesc = ss.str();
                    }
                }
                catch (const Base::Exception& e) {
                    detail = std::string("cannot sample neighbour normal: ")
                        + e.what();
                    return true;
                }
                catch (const Standard_Failure& e) {
                    detail = std::string("cannot sample neighbour normal: ")
                        + e.GetMessageString();
                    return true;
                }
            }
        }
    }
    if (worst > trimDotTol) {
        std::stringstream ss;
        ss << "angled neighbour: " << worstDesc << " (tol " << trimDotTol << ")";
        detail = ss.str();
        return true;
    }
    std::stringstream ss;
    ss << "max |dot|=" << worst;
    detail = ss.str();
    return false;
}

TrimResult buildTrimLoft(
    const TopoDS_Shape& baseShape,
    const TopoDS_Face& face,
    double distance
)
{
    if (surfaceTypeName(face) != "Part::GeomPlane") {
        std::stringstream ss;
        ss << "PushFace: trim: pushed face is " << surfaceTypeName(face)
           << ", not planar";
        throw Base::ValueError(ss.str());
    }
    if (subShapes(face, TopAbs_WIRE).size() != 1) {
        std::stringstream ss;
        ss << "PushFace: trim: pushed face has "
           << subShapes(face, TopAbs_WIRE).size()
           << " wires (holes unsupported)";
        throw Base::ValueError(ss.str());
    }
    gp_Pnt p0;
    gp_Pln plane;
    planeOfFace(face, p0, plane);
    Base::Vector3d n = faceNormalAt(face, 0.0, 0.0);
    gp_Pnt pNew = p0.Translated(gp_Vec(n.x * distance, n.y * distance, n.z * distance));
    gp_Pln newPlane(pNew, gp_Dir(n.x, n.y, n.z));
    TopoDS_Wire wire = BRepTools::OuterWire(face);
    std::vector<TopoDS_Edge> edges;
    TopExp_Explorer wXp(wire, TopAbs_EDGE);
    for (; wXp.More(); wXp.Next()) {
        edges.push_back(TopoDS::Edge(wXp.Current()));
    }
    if (edges.size() < 3) {
        std::stringstream ss;
        ss << "PushFace: trim: wire has " << edges.size() << " edges";
        throw Base::ValueError(ss.str());
    }
    std::vector<gp_Pln> nbPlanes;
    for (const TopoDS_Edge& e : edges) {
        TopoDS_Face nb = neighbourAcross(baseShape, face, e);
        if (surfaceTypeName(nb) != "Part::GeomPlane") {
            std::stringstream ss;
            ss << "PushFace: trim: neighbour across a wire edge is "
               << surfaceTypeName(nb) << ", not planar";
            throw Base::ValueError(ss.str());
        }
        gp_Pnt q;
        gp_Pln pln;
        planeOfFace(nb, q, pln);
        nbPlanes.push_back(pln);
    }
    std::vector<gp_Pnt> newVerts;
    for (size_t i = 0; i < edges.size(); ++i) {
        size_t j = (i + 1) % edges.size();
        std::vector<TopoDS_Vertex> v1;
        TopExp_Explorer vXp1(edges[i], TopAbs_VERTEX);
        for (; vXp1.More(); vXp1.Next()) {
            v1.push_back(TopoDS::Vertex(vXp1.Current()));
        }
        std::vector<TopoDS_Vertex> v2;
        TopExp_Explorer vXp2(edges[j], TopAbs_VERTEX);
        for (; vXp2.More(); vXp2.Next()) {
            v2.push_back(TopoDS::Vertex(vXp2.Current()));
        }
        size_t shared = 0;
        for (const TopoDS_Vertex& a : v1) {
            for (const TopoDS_Vertex& b : v2) {
                if (a.IsSame(b)) {
                    ++shared;
                }
            }
        }
        if (shared != 1) {
            std::stringstream ss;
            ss << "PushFace: trim: wire edges " << i << "/" << j << " share "
               << shared << " vertices";
            throw Base::ValueError(ss.str());
        }
        newVerts.push_back(triplePlanePoint(newPlane, nbPlanes[i], nbPlanes[j]));
    }
    for (size_t i = 0; i < newVerts.size(); ++i) {
        size_t j = (i + 1) % newVerts.size();
        if (newVerts[i].Distance(newVerts[j]) < trimCoincideTol) {
            std::stringstream ss;
            ss << "PushFace: trim: new wire vertices " << i << " and " << j
               << " coincide (" << newVerts[i].Distance(newVerts[j])
               << " mm apart) — the trim changes topology (a neighbour "
                  "vanishes) and is refused";
            throw Base::ValueError(ss.str());
        }
    }
    BRepBuilderAPI_MakeWire mkWire;
    for (size_t i = 0; i < newVerts.size(); ++i) {
        size_t j = (i + 1) % newVerts.size();
        BRepBuilderAPI_MakeEdge mkEdge(newVerts[i], newVerts[j]);
        if (!mkEdge.IsDone()) {
            throw Base::ValueError("PushFace: trim: cannot build a new wire edge");
        }
        mkWire.Add(mkEdge.Edge());
    }
    if (!mkWire.IsDone()) {
        throw Base::ValueError("PushFace: trim: cannot build the new wire");
    }
    TopoDS_Wire newWire = mkWire.Wire();
    if (!BRep_Tool::IsClosed(newWire)) {
        throw Base::ValueError("PushFace: trim: new wire is not closed");
    }
    BRepBuilderAPI_MakeFace mkFace(newWire, Standard_True);
    if (!mkFace.IsDone()) {
        throw Base::ValueError("PushFace: trim: cannot build the new face");
    }
    TopoDS_Face newFace = mkFace.Face();
    GProp_GProps newFaceProps;
    BRepGProp::SurfaceProperties(newFace, newFaceProps);
    if (!shapeIsValid(newFace) || newFaceProps.Mass() <= 0.0) {
        throw Base::ValueError(
            "PushFace: trim: new face is not a valid face with positive area"
        );
    }
    BRepOffsetAPI_ThruSections loft(Standard_True, Standard_True);
    loft.AddWire(wire);
    loft.AddWire(newWire);
    loft.Build();
    if (!loft.IsDone()) {
        throw Base::ValueError("PushFace: trim: ThruSections loft failed");
    }
    TopoDS_Shape loftShape = loft.Shape();
    if (loftShape.IsNull()) {
        throw Base::ValueError("PushFace: trim: loft returned a null shape");
    }
    TopoDS_Shape loftSolid = replanarizeLoft(loftShape);
    std::vector<TopoDS_Shape> solids = subShapes(loftSolid, TopAbs_SOLID);
    if (solids.size() != 1) {
        std::vector<TopoDS_Shape> shells = subShapes(loftSolid, TopAbs_SHELL);
        if (shells.size() == 1 && shapeIsClosed(loftSolid)) {
            BRepBuilderAPI_MakeSolid mkSolid(TopoDS::Shell(shells.front()));
            TopoDS_Shape solid = mkSolid.Solid();
            if (solid.IsNull()) {
                throw Base::ValueError(
                    "PushFace: trim: cannot make a solid from the loft shell"
                );
            }
            solids = {solid};
        }
        else {
            std::stringstream ss;
            ss << "PushFace: trim: loft has " << solids.size() << " solids, "
               << shells.size() << " shells (expected 1 solid)";
            throw Base::ValueError(ss.str());
        }
    }
    TopoDS_Shape solid = solids.front();
    if (!shapeIsValid(solid) || !shapeIsClosed(solid)
        || shapeVolume(solid) <= 0.0) {
        std::stringstream ss;
        ss << "PushFace: trim: loft is not a valid closed solid with positive "
              "volume (vol=" << shapeVolume(solid) << ")";
        throw Base::ValueError(ss.str());
    }
    TrimResult out;
    out.solid = solid;
    out.newFaceArea = newFaceProps.Mass();
    out.newPlanePoint = Base::Vector3d(pNew.X(), pNew.Y(), pNew.Z());
    out.newNormal = n;
    return out;
}

double movedFaceAreaIn(
    const Part::TopoShape& result,
    const Base::Vector3d& planePoint,
    const Base::Vector3d& normal
)
{
    gp_Dir n(normal.x, normal.y, normal.z);
    gp_Vec pp(planePoint.x, planePoint.y, planePoint.z);
    double total = 0.0;
    std::vector<TopoDS_Shape> faces = result.getSubShapes(TopAbs_FACE);
    for (const TopoDS_Shape& fShape : faces) {
        TopoDS_Face f = TopoDS::Face(fShape);
        BRepAdaptor_Surface adaptor(f);
        if (adaptor.GetType() != GeomAbs_Plane) {
            continue;
        }
        gp_Pln pln = adaptor.Plane();
        gp_Vec fn(pln.Axis().Direction());
        if (std::abs(std::abs(n.Dot(fn)) - 1.0) > 1e-6) {
            continue;
        }
        gp_Vec loc(pln.Location().X(), pln.Location().Y(), pln.Location().Z());
        if (std::abs(n.Dot(loc.Subtracted(pp))) > 1e-4) {
            continue;
        }
        GProp_GProps props;
        BRepGProp::SurfaceProperties(f, props);
        total += props.Mass();
    }
    return total;
}

}  // namespace DirectEdit
}  // namespace PartDesign
