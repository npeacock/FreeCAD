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
#include <BRepPrimAPI_MakePrism.hxx>
#include <BRepTools.hxx>
#include <BRep_Tool.hxx>
#include <GProp_GProps.hxx>
#include <Precision.hxx>
#include <TopoDS.hxx>
#include <TopExp.hxx>
#include <TopExp_Explorer.hxx>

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

}  // namespace DirectEdit
}  // namespace PartDesign
