// SPDX-License-Identifier: LGPL-2.1-or-later

/***************************************************************************
 *   Copyright (c) 2010 Juergen Riegel <FreeCAD@juergen-riegel.net>        *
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

#include <charconv>
#include <utility>

#include <BRep_Builder.hxx>
#include <BRep_Tool.hxx>
#include <BRepBuilderAPI_MakeVertex.hxx>
#include <BRepExtrema_DistShapeShape.hxx>
#include <BRepGProp.hxx>
#include <GProp_GProps.hxx>
#include <algorithm>
#include <cmath>
#include <BRepTools.hxx>
#include <GeomAdaptor_Curve.hxx>
#include <GeomAdaptor_Surface.hxx>
#include <Precision.hxx>
#include <TopExp.hxx>
#include <TopoDS.hxx>
#include <TopoDS_Edge.hxx>
#include <TopTools_IndexedMapOfShape.hxx>
#include <TopTools_IndexedDataMapOfShapeListOfShape.hxx>
#include <TopExp_Explorer.hxx>

#include <Mod/Part/App/PartFeature.h>


#include <boost/algorithm/string/predicate.hpp>

#include "FeatureDressUp.h"
#include <Base/Console.h>
#include <App/Document.h>
#include <Base/Exception.h>
#include "Mod/Part/App/TopoShapeMapper.h"

FC_LOG_LEVEL_INIT("PartDesign", true, true)

using namespace PartDesign;

namespace PartDesign
{


PROPERTY_SOURCE(PartDesign::DressUp, PartDesign::FeatureAddSub)

DressUp::DressUp()
{
    ADD_PROPERTY(Base, (nullptr));
    Placement.setStatus(App::Property::ReadOnly, true);

    ADD_PROPERTY_TYPE(
        SupportTransform,
        (false),
        "Base",
        App::Prop_None,
        "Include the base additive/subtractive shape when used in pattern features.\n"
        "If disabled, only the dressed part of the shape is used for patterning."
    );

    AddSubShape.setStatus(App::Property::Output, true);
    Operation.setStatus(App::Property::Hidden, true);
}

short DressUp::mustExecute() const
{
    if (Base.getValue() && Base.getValue()->isTouched()) {
        return 1;
    }
    return PartDesign::FeatureAddSub::mustExecute();
}

void DressUp::positionByBaseFeature()
{
    Part::Feature* base = static_cast<Part::Feature*>(BaseFeature.getValue());
    if (base && base->isDerivedFrom<Part::Feature>()) {
        this->Placement.setValue(base->Placement.getValue());
    }
}

Part::Feature* DressUp::getBaseObject(bool silent) const
{
    Part::Feature* rv = Feature::getBaseObject(/* silent = */ true);
    if (rv) {
        return rv;
    }

    const char* err = nullptr;
    App::DocumentObject* base = Base.getValue();
    if (base) {
        if (base->isDerivedFrom<Part::Feature>()) {
            rv = static_cast<Part::Feature*>(base);
        }
        else {
            err = "Linked object is not a Part object";
        }
    }
    else {
        err = "No Base object linked";
    }

    if (!silent && err) {
        throw Base::RuntimeError(err);
    }

    return rv;
}

void DressUp::getContinuousEdges(Part::TopoShape TopShape, std::vector<std::string>& SubNames)
{

    std::vector<std::string> FaceNames;

    getContinuousEdges(TopShape, SubNames, FaceNames);
}

void DressUp::getContinuousEdges(
    Part::TopoShape TopShape,
    std::vector<std::string>& SubNames,
    std::vector<std::string>& FaceNames
)
{
    using namespace std::string_view_literals;

    TopTools_IndexedMapOfShape mapOfEdges;
    TopTools_IndexedDataMapOfShapeListOfShape mapEdgeFace;

    TopExp::MapShapesAndAncestors(TopShape.getShape(), TopAbs_EDGE, TopAbs_FACE, mapEdgeFace);
    TopExp::MapShapes(TopShape.getShape(), TopAbs_EDGE, mapOfEdges);

    const auto parseIndex = [](std::string_view value) -> int {
        int index = 0;

        const auto [ptr, ec] = std::from_chars(value.data(), value.data() + value.size(), index);

        if (ec != std::errc {} || ptr != value.data() + value.size()) {
            return 0;
        }

        return index;
    };

    unsigned int i = 0;
    while (i < SubNames.size()) {
        const std::string_view subName {SubNames[i]};

        if (subName.starts_with("Edge"sv)) {
            const int edgeIndex = parseIndex(subName.substr(4));

            if (edgeIndex < 1 || edgeIndex > mapOfEdges.Extent()) {
                SubNames.erase(SubNames.begin() + i);
                continue;
            }

            const TopoDS_Edge edge = TopoDS::Edge(mapOfEdges.FindKey(edgeIndex));

            const TopTools_ListOfShape& faces = mapEdgeFace.FindFromKey(edge);

            if (faces.Extent() != 2) {
                SubNames.erase(SubNames.begin() + i);
                continue;
            }

            const GeomAbs_Shape cont
                = BRep_Tool::Continuity(edge, TopoDS::Face(faces.First()), TopoDS::Face(faces.Last()));

            if (cont != GeomAbs_C0) {
                SubNames.erase(SubNames.begin() + i);
                continue;
            }

            ++i;
        }
        else if (subName.starts_with("Face"sv)) {
            const int faceIndex = parseIndex(subName.substr(4));

            if (faceIndex < 1) {
                SubNames.erase(SubNames.begin() + i);
                continue;
            }

            const TopoDS_Shape face = TopShape.getSubShape(SubNames[i].c_str(), true);

            if (face.IsNull()) {
                SubNames.erase(SubNames.begin() + i);
                continue;
            }

            TopTools_IndexedMapOfShape mapOfFaceEdges;
            TopExp::MapShapes(face, TopAbs_EDGE, mapOfFaceEdges);

            for (int j = 1; j <= mapOfFaceEdges.Extent(); ++j) {
                const int edgeIndex = mapOfEdges.FindIndex(mapOfFaceEdges.FindKey(j));

                if (edgeIndex <= 0) {
                    continue;
                }

                const std::string edgeName = "Edge" + std::to_string(edgeIndex);

                if (std::ranges::find(SubNames, edgeName) == SubNames.end()) {
                    SubNames.push_back(edgeName);
                }
            }

            FaceNames.emplace_back(subName);
            SubNames.erase(SubNames.begin() + i);
        }
        else if (subName.starts_with("Solid"sv)) {
            const int solidIndex = parseIndex(subName.substr(5));

            if (solidIndex < 1) {
                SubNames.erase(SubNames.begin() + i);
                continue;
            }

            const TopoDS_Shape solid = TopShape.getSubShape(SubNames[i].c_str(), true);

            if (solid.IsNull()) {
                SubNames.erase(SubNames.begin() + i);
                continue;
            }

            TopTools_IndexedMapOfShape mapOfSolidEdges;
            TopExp::MapShapes(solid, TopAbs_EDGE, mapOfSolidEdges);

            for (int j = 1; j <= mapOfSolidEdges.Extent(); ++j) {
                const int edgeIndex = mapOfEdges.FindIndex(mapOfSolidEdges.FindKey(j));

                if (edgeIndex <= 0) {
                    continue;
                }

                const std::string edgeName = "Edge" + std::to_string(edgeIndex);

                if (std::ranges::find(SubNames, edgeName) == SubNames.end()) {
                    SubNames.push_back(edgeName);
                }
            }

            SubNames.erase(SubNames.begin() + i);
        }
        else {
            SubNames.erase(SubNames.begin() + i);
        }
    }
}

std::vector<TopoShape> DressUp::getContinuousEdges(const TopoShape& shape)
{
    std::vector<TopoShape> ret;
    std::unordered_set<TopoDS_Shape, Part::ShapeHasher, Part::ShapeHasher> shapeSet;

    auto addEdge = [&](const TopoDS_Shape& subshape, const std::string& ref) {
        if (!shapeSet.insert(subshape).second) {
            return;
        }

        const auto faces = shape.findAncestorsShapes(subshape, TopAbs_FACE);

        if (faces.size() != 2) {
            FC_WARN(getFullName() << ": skip edge " << ref << " with less two attaching faces");
            return;
        }

        const TopoDS_Shape& face1 = faces.front();
        const TopoDS_Shape& face2 = faces.back();

        const GeomAbs_Shape cont
            = BRep_Tool::Continuity(TopoDS::Edge(subshape), TopoDS::Face(face1), TopoDS::Face(face2));

        if (cont != GeomAbs_C0) {
            FC_WARN(getFullName() << ": skip edge " << ref << " that is not C0 continuous");
            return;
        }

        ret.push_back(subshape);
    };

    for (const auto& v : Base.getShadowSubs()) {
        const auto& ref = v.newName.size() ? v.newName : v.oldName;

        const TopoDS_Shape subshape = shape.getSubShape(ref.c_str(), true);

        if (subshape.IsNull()) {
            FC_THROWM(Base::CADKernelError, "Invalid edge link: " << ref);
        }

        switch (subshape.ShapeType()) {
            case TopAbs_EDGE:
                addEdge(subshape, ref);
                break;

            case TopAbs_FACE:
            case TopAbs_WIRE:
            case TopAbs_SOLID:
                for (TopExp_Explorer exp(subshape, TopAbs_EDGE); exp.More(); exp.Next()) {
                    addEdge(exp.Current(), ref);
                }
                break;

            default:
                FC_WARN(
                    getFullName() << ": skip invalid shape '" << ref << "' with type "
                                  << TopoShape::shapeName(subshape.ShapeType())
                );
                break;
        }
    }

    return ret;
}

std::vector<TopoShape> DressUp::getFaces(const TopoShape& shape)
{
    std::vector<TopoShape> ret;
    const auto& vals = Base.getSubValues();
    const auto& subs = Base.getShadowSubs();
    size_t i = 0;
    for (auto& val : vals) {
        if (!boost::starts_with(val, "Face")) {
            continue;
        }
        auto& sub = subs[i++];
        auto& ref = sub.newName.size() ? sub.newName : val;
        TopoShape subshape;
        try {
            subshape = shape.getSubTopoShape(ref.c_str());
        }
        catch (...) {
        }

        if (subshape.isNull()) {
            FC_ERR(getFullName() << ": invalid face reference '" << ref << "'");
            throw Part::NullShapeException("Invalid Invalid face link");
        }

        if (subshape.shapeType() != TopAbs_FACE) {
            FC_WARN(
                getFullName() << ": skip invalid shape '" << ref << "' with type "
                              << subshape.shapeName()
            );
            continue;
        }
        ret.push_back(subshape);
    }
    return ret;
}

namespace
{

// Tolerance for the geometric fallback: restored shapes carry the exact
// saved coordinates, so 1e-6 mm is far above float noise and far below any
// real feature size.
constexpr double TNP_GEOM_TOL = 1e-6;

// Extent of one element (edge length, face area) for the history
// re-route check below. Returns a negative value when the type has no
// comparable extent (vertex, ...) or the element cannot be measured, in
// which case the check is skipped.
static double elementExtent(const Part::TopoShape& shape, TopAbs_ShapeEnum type, int idx)
{
    try {
        Part::TopoShape sub = shape.getSubTopoShape(type, idx, true);
        if (sub.isNull()) {
            return -1.0;
        }
        if (type == TopAbs_EDGE) {
            GProp_GProps props;
            BRepGProp::LinearProperties(TopoDS::Edge(sub.getShape()), props);
            return props.Mass();
        }
        if (type == TopAbs_FACE) {
            GProp_GProps props;
            BRepGProp::SurfaceProperties(TopoDS::Face(sub.getShape()), props);
            return props.Mass();
        }
    }
    catch (...) {
    }
    return -1.0;
}

// Re-resolve one stored DressUp subname from the old base feature's shape
// to the new base feature's shape through the mapped-name history
// (TNP-01, #14643). Returns the new indexed subname (e.g. "Edge10"), or an
// empty string when the history yields no element of the same type in the
// new base shape.
//
// Two guards keep this from silently re-pointing a reference at a
// different element (TestFillet: deleting the previous fillet must leave
// the follow-up's Base unmatched, '?'):
//  * Extent: the traced candidate must have (approximately) the same
//    extent as the stored element. A fillet edge shortened by the deleted
//    fillet traces to the full box edge, which is a different element
//    that merely contains it -- the length differs, so the history match
//    is rejected and the reference fails loud.
//  * Provenance: historyHasProvenance reports whether the stored
//    element has any decodable history at all (the trace leaves the
//    starting feature), and historyRejectedCandidate reports whether
//    the trace reached a same-type candidate for the new base and
//    rejected it on extent. The two are different: a trace that
//    reached nothing at all (a reorder/rename broke the chain, the
//    element intact) may still be rescued by geometry, while a trace
//    that reached a candidate and rejected it has spoken -- geometry
//    must not override that verdict (TestFillet). When there is no
//    decodable history at all (e.g. a file saved under a pre-1.0
//    naming scheme, as in TNP-01), the caller may fall back to
//    geometry.
std::string translateSubByHistory(App::DocumentObject* oldBase,
                                  const std::string& sub,
                                  App::DocumentObject* newBase,
                                  bool* historyHasProvenance = nullptr,
                                  bool* historyRejectedCandidate = nullptr)
{
    try {
        auto [oldType, oldIdx] = Part::TopoShape::shapeTypeAndIndex(sub.c_str());
        if (oldIdx <= 0) {
            return {};
        }
        auto history = Part::Feature::getElementHistory(oldBase, sub.c_str(), true, false);
        if (historyHasProvenance) {
            *historyHasProvenance = history.size() > 1;
        }
        if (historyRejectedCandidate) {
            *historyRejectedCandidate = false;
        }
        Part::TopoShape oldShape = Part::Feature::getTopoShape(
            oldBase, Part::ShapeOption::ResolveLink | Part::ShapeOption::Transform);
        Part::TopoShape newShape = Part::Feature::getTopoShape(
            newBase, Part::ShapeOption::ResolveLink | Part::ShapeOption::Transform);
        double oldExt = -1.0;
        if (!oldShape.isNull()) {
            oldExt = elementExtent(oldShape, oldType, oldIdx);
        }
        for (const auto& item : history) {
            if (item.obj != newBase || !item.index) {
                continue;
            }
            // Same element type only: an edge must stay an edge, never
            // silently become a face/vertex through a type-changing step.
            auto [newType, newIdx] = Part::TopoShape::shapeTypeAndIndex(item.index.toString().c_str());
            if (newType != oldType || newIdx <= 0) {
                continue;
            }
            // Same extent only: see the header comment. A candidate whose
            // length/area differs from the stored element is a different
            // element (e.g. the un-shortened container of a fillet edge),
            // not the stored element under a new name.
            if (oldExt >= 0.0 && !newShape.isNull()) {
                double newExt = elementExtent(newShape, newType, newIdx);
                if (newExt >= 0.0
                    && std::fabs(oldExt - newExt)
                           > 1e-6 + 1e-9 * std::max(oldExt, newExt)) {
                    FC_LOG("TNP-01: history re-route rejected " << sub << " -> "
                           << item.index.toString() << " (extent " << oldExt << " vs " << newExt
                           << ")");
                    if (historyRejectedCandidate) {
                        *historyRejectedCandidate = true;
                    }
                    continue;
                }
            }
            FC_LOG("TNP-01: history re-route " << sub << " -> " << item.index.toString());
            return item.index.toString();
        }
    }
    catch (...) {
    }
    return {};
}

bool pointsOnShape(const std::vector<gp_Pnt>& points, const TopoDS_Shape& shape)
{
    for (const auto& p : points) {
        BRepExtrema_DistShapeShape dist(BRepBuilderAPI_MakeVertex(p).Vertex(), shape);
        if (!dist.IsDone() || dist.Value() > TNP_GEOM_TOL) {
            return false;
        }
    }
    return true;
}

// Same underlying curve (line: parallel + collinear; circle: same centre,
// radius and axis). Any other curve type: no match, fail loud.
bool sameCurve(const TopoDS_Edge& e1, const TopoDS_Edge& e2)
{
    double f1, l1, f2, l2;
    Handle(Geom_Curve) c1 = BRep_Tool::Curve(e1, f1, l1);
    Handle(Geom_Curve) c2 = BRep_Tool::Curve(e2, f2, l2);
    if (c1.IsNull() || c2.IsNull()) {
        return false;
    }
    GeomAdaptor_Curve a1(c1);
    GeomAdaptor_Curve a2(c2);
    if (a1.GetType() != a2.GetType()) {
        return false;
    }
    if (a1.GetType() == GeomAbs_Line) {
        gp_Dir d1 = a1.Line().Direction();
        gp_Dir d2 = a2.Line().Direction();
        if (std::abs(d1.Dot(d2)) < 1.0 - 1e-9) {
            return false;
        }
        return a2.Line().Distance(a1.Line().Location()) <= TNP_GEOM_TOL;
    }
    if (a1.GetType() == GeomAbs_Circle) {
        gp_Circ circ1 = a1.Circle();
        gp_Circ circ2 = a2.Circle();
        if (std::abs(circ1.Radius() - circ2.Radius()) > TNP_GEOM_TOL) {
            return false;
        }
        if (circ1.Location().Distance(circ2.Location()) > TNP_GEOM_TOL) {
            return false;
        }
        gp_Dir ax1 = circ1.Axis().Direction();
        gp_Dir ax2 = circ2.Axis().Direction();
        return std::abs(ax1.Dot(ax2)) >= 1.0 - 1e-9;
    }
    return false;
}

// Same underlying surface (plane: parallel + coplanar; cylinder: same
// radius, collinear axes). Any other surface type: no match, fail loud.
bool sameSurface(const TopoDS_Face& f1, const TopoDS_Face& f2)
{
    Handle(Geom_Surface) s1 = BRep_Tool::Surface(f1);
    Handle(Geom_Surface) s2 = BRep_Tool::Surface(f2);
    if (s1.IsNull() || s2.IsNull()) {
        return false;
    }
    GeomAdaptor_Surface a1(s1);
    GeomAdaptor_Surface a2(s2);
    if (a1.GetType() != a2.GetType()) {
        return false;
    }
    if (a1.GetType() == GeomAbs_Plane) {
        gp_Dir n1 = a1.Plane().Axis().Direction();
        gp_Dir n2 = a2.Plane().Axis().Direction();
        if (std::abs(n1.Dot(n2)) < 1.0 - 1e-9) {
            return false;
        }
        return std::abs(a1.Plane().Distance(a2.Plane().Location())) <= TNP_GEOM_TOL;
    }
    if (a1.GetType() == GeomAbs_Cylinder) {
        gp_Cylinder c1 = a1.Cylinder();
        gp_Cylinder c2 = a2.Cylinder();
        if (std::abs(c1.Radius() - c2.Radius()) > TNP_GEOM_TOL) {
            return false;
        }
        gp_Dir ax1 = c1.Axis().Direction();
        gp_Dir ax2 = c2.Axis().Direction();
        if (std::abs(ax1.Dot(ax2)) < 1.0 - 1e-9) {
            return false;
        }
        gp_Lin axis2(c2.Axis());
        return axis2.Distance(c1.Location()) <= TNP_GEOM_TOL;
    }
    return false;
}

std::vector<gp_Pnt> samplePoints(const Part::TopoShape& sub, TopAbs_ShapeEnum type)
{
    std::vector<gp_Pnt> points;
    TopoDS_Shape shape = sub.getShape();
    if (type == TopAbs_EDGE) {
        TopoDS_Edge edge = TopoDS::Edge(shape);
        double first, last;
        Handle(Geom_Curve) curve = BRep_Tool::Curve(edge, first, last);
        // Edge vertices (explorer order is irrelevant here: they are only
        // sample points that must lie on the candidate edge).
        TopExp_Explorer xp(edge, TopAbs_VERTEX);
        for (; xp.More(); xp.Next()) {
            gp_Pnt p = BRep_Tool::Pnt(TopoDS::Vertex(xp.Current()));
            bool dup = false;
            for (const auto& q : points) {
                if (p.Distance(q) <= TNP_GEOM_TOL) {
                    dup = true;
                    break;
                }
            }
            if (!dup) {
                points.push_back(p);
            }
        }
        if (!curve.IsNull()) {
            // Parameter samples always lie on the edge, unlike a centre of
            // mass (which leaves the curve for circular edges).
            points.push_back(curve->Value((first + last) * 0.5));
            points.push_back(curve->Value(first + (last - first) * 0.25));
            points.push_back(curve->Value(first + (last - first) * 0.75));
        }
    }
    else if (type == TopAbs_FACE) {
        TopExp_Explorer xp(shape, TopAbs_VERTEX);
        for (; xp.More(); xp.Next()) {
            points.push_back(BRep_Tool::Pnt(TopoDS::Vertex(xp.Current())));
        }
        TopoDS_Face face = TopoDS::Face(shape);
        double umin, umax, vmin, vmax;
        BRepTools::UVBounds(face, umin, umax, vmin, vmax);
        Handle(Geom_Surface) surf = BRep_Tool::Surface(face);
        if (!surf.IsNull()) {
            points.push_back(surf->Value((umin + umax) * 0.5, (vmin + vmax) * 0.5));
        }
    }
    else if (type == TopAbs_VERTEX) {
        points.push_back(BRep_Tool::Pnt(TopoDS::Vertex(shape)));
    }
    return points;
}

bool matchesGeometrically(const Part::TopoShape& oldSub, const Part::TopoShape& cand,
                          TopAbs_ShapeEnum type)
{
    TopoDS_Shape oldShape = oldSub.getShape();
    TopoDS_Shape candShape = cand.getShape();
    if (type == TopAbs_EDGE) {
        if (!sameCurve(TopoDS::Edge(oldShape), TopoDS::Edge(candShape))) {
            return false;
        }
    }
    else if (type == TopAbs_FACE) {
        if (!sameSurface(TopoDS::Face(oldShape), TopoDS::Face(candShape))) {
            return false;
        }
    }
    else if (type == TopAbs_VERTEX) {
        gp_Pnt p1 = BRep_Tool::Pnt(TopoDS::Vertex(oldShape));
        gp_Pnt p2 = BRep_Tool::Pnt(TopoDS::Vertex(candShape));
        return p1.Distance(p2) <= TNP_GEOM_TOL;
    }
    else {
        return false;
    }
    // The old element's sample points must all lie on the candidate: for
    // the TNP-01 case the old edge is a sub-segment of the new edge (the
    // first chamfer shortened it), so containment in either direction is
    // not required -- only that the old element is covered by the candidate.
    return pointsOnShape(samplePoints(oldSub, type), candShape);
}

// Geometric fallback for translateSubByHistory: when the old base shape has
// no decodable element map (e.g. a file saved under a pre-1.0 naming scheme,
// as in TNP-01), history tracing yields nothing. Match by geometry instead:
// the old element must be covered by exactly one candidate element of the
// same type in the new base shape. Unique match or nothing -- never guess.
std::string translateSubByGeometry(App::DocumentObject* oldBase,
                                   const std::string& sub,
                                   App::DocumentObject* newBase)
{
    try {
        auto [type, idx] = Part::TopoShape::shapeTypeAndIndex(sub.c_str());
        if (idx <= 0) {
            return {};
        }
        Part::TopoShape oldShape = Part::Feature::getTopoShape(
            oldBase, Part::ShapeOption::ResolveLink | Part::ShapeOption::Transform);
        Part::TopoShape newShape = Part::Feature::getTopoShape(
            newBase, Part::ShapeOption::ResolveLink | Part::ShapeOption::Transform);
        if (oldShape.isNull() || newShape.isNull()) {
            return {};
        }
        Part::TopoShape oldSub = oldShape.getSubTopoShape(type, idx, true);
        if (oldSub.isNull()) {
            return {};
        }
        std::string found;
        auto count = newShape.countSubShapes(type);
        for (unsigned long i = 1; i <= count; ++i) {
            Part::TopoShape cand = newShape.getSubTopoShape(type, static_cast<int>(i), true);
            if (cand.isNull() || !matchesGeometrically(oldSub, cand, type)) {
                continue;
            }
            if (!found.empty()) {
                return {};  // ambiguous: fail loud, never guess
            }
            found = Part::TopoShape::shapeName(type) + std::to_string(i);
        }
        if (!found.empty()) {
            FC_LOG("TNP-01: geometric re-route " << sub << " -> " << found);
        }
        return found;
    }
    catch (...) {
        return {};
    }
}

// Resolve one stored DressUp Base subname from oldBase to newBase (TNP-01).
// History first; if the old base shape has no decodable element map, or
// its trace reached no candidate for the new base, fall back to a strict
// unique geometric match. Returns the new indexed subname,
// or "?<old>" (explicit failure) when neither route finds exactly one
// element -- a loud failure beats a silently wrong face/edge.
std::string resolveBaseSub(App::DocumentObject* oldBase, const std::string& sub,
                           App::DocumentObject* newBase)
{
    std::string plain = sub;
    if (!plain.empty() && plain[0] == '?') {
        plain.erase(0, 1);  // already marked missing: retry from the bare name
    }
    if (!oldBase || !newBase || plain.empty()) {
        return "?" + plain;
    }
    bool historyHasProvenance = false;
    bool historyRejectedCandidate = false;
    std::string translated = translateSubByHistory(oldBase, plain, newBase, &historyHasProvenance,
                                                   &historyRejectedCandidate);
    if (translated.empty() && (!historyHasProvenance || !historyRejectedCandidate)) {
        // Geometric fallback when history has nothing to say about the
        // element: either no decodable history at all (TNP-01), or a
        // decodable trace that reached no candidate for the new base
        // (a reorder/rename broke the chain). When history traced to a
        // candidate and rejected it on extent, that verdict stands:
        // the element is gone, and a unique infinite-geometry match
        // would only re-point the reference at a different element
        // that contains it (TestFillet).
        translated = translateSubByGeometry(oldBase, plain, newBase);
    }
    if (translated.empty()) {
        FC_WARN("TNP-01: cannot re-route Base subname '" << plain << "' from "
                                                          << oldBase->getFullName() << " to "
                                                          << newBase->getFullName());
        return "?" + plain;
    }
    return translated;
}

}  // namespace

void DressUp::onChanged(const App::Property* prop)
{
    if (prop == &Base) {
        if (BaseFeature.getValue() && Base.getValue() != BaseFeature.getValue()) {
            BaseFeature.setValue(Base.getValue());
        }
    }
    else if (prop == &Shape || prop == &SupportTransform) {
        if (!getDocument()->testStatus(App::Document::Restoring)
            && !getDocument()->isPerformingTransaction()) {
            // AddSubShape acts as a shape cache; invalidate so Transformed
            // can rebuild it lazily via getAddSubShape().
            AddSubShape.setValue(Part::TopoShape());
        }
    }

    Feature::onChanged(prop);
}

void DressUp::onBaseFeatureRerouted(
    App::DocumentObject* oldBase,
    App::DocumentObject* newBase,
    BaseFeatureChange change
)
{
    if (change == BaseFeatureChange::Removal && relinkToMatchingSubelements(Base, oldBase, newBase)) {
        return;
    }
    if (newBase && Base.getValue() && Base.getValue() != newBase) {
        // The inserted feature may not have a shape yet. Preserve the element references
        // so they can be resolved against its shape after recompute.
        auto subs = Base.getSubValues(false);
        auto shadows = Base.getShadowSubs();
        auto* newFeature = freecad_cast<Part::Feature*>(newBase);
        if (change == BaseFeatureChange::Removal
            && !getDocument()->testStatus(App::Document::Restoring)
            && newFeature && !newFeature->Shape.getShape().isNull()) {
            // TNP-01 (#14643): upstream's geometric relink above already
            // failed (ambiguous or no match). Re-resolve each stored Base
            // subname against the new base shape (history first, strict
            // unique geometric fallback) instead of copying them verbatim,
            // which leaves dangling '?Edge' links. Unresolvable subnames
            // keep an explicit '?' marker: fail loud, never guess.
            // No shadows: PropertyLinkSub regenerates them from the new
            // base's live element map.
            std::vector<std::string> newSubs;
            newSubs.reserve(subs.size());
            for (const auto& sub : subs) {
                newSubs.push_back(resolveBaseSub(oldBase, sub, newBase));
            }
            Base.setValue(newBase, std::move(newSubs));
        }
        else {
            Base.setValue(newBase, std::move(subs), std::move(shadows));
        }
        if (newFeature && !newFeature->Shape.getShape().isNull()) {
            Base.updateElementReference(newBase, false, true);
        }
    }
}

void DressUp::getAddSubShape(Part::TopoShape& addShape, Part::TopoShape& subShape)
{
    Part::TopoShape res = AddSubShape.getShape();

    if (res.isNull()) {
        try {
            std::vector<Part::TopoShape> shapes;
            Part::TopoShape shape = Shape.getShape();
            shape.setPlacement(Base::Placement());

            FeatureAddSub* base = nullptr;
            if (SupportTransform.getValue()) {
                // SupportTransform means transform the support together with
                // the dressing. So we need to find the previous support
                // feature (which must be of type FeatureAddSub), and skipping
                // any consecutive DressUp in-between.
                for (Feature* current = this;; current = static_cast<DressUp*>(base)) {
                    base = freecad_cast<FeatureAddSub*>(current->getBaseObject(true));
                    if (!base) {
                        FC_THROWM(
                            Base::CADKernelError,
                            "Cannot find additive or subtractive support for " << getFullName()
                        );
                    }
                    if (!base->isDerivedFrom<DressUp>()) {
                        break;
                    }
                }
            }

            Part::TopoShape baseShape;
            if (base) {
                baseShape = base->getBaseTopoShape(true);
                baseShape.move(base->getLocation().Inverted());
                if (base->getAddSubType() == Type::Additive) {
                    if (!baseShape.isNull() && baseShape.hasSubShape(TopAbs_SOLID)) {
                        shapes.emplace_back(shape.makeElementCut(baseShape.getShape()));
                    }
                    else {
                        shapes.push_back(shape);
                    }
                }
                else {
                    BRep_Builder builder;
                    TopoDS_Compound comp;
                    builder.MakeCompound(comp);
                    // push an empty compound to indicate null additive shape
                    shapes.emplace_back(comp);
                    if (!baseShape.isNull() && baseShape.hasSubShape(TopAbs_SOLID)) {
                        shapes.emplace_back(baseShape.makeElementCut(shape.getShape()));
                    }
                    else {
                        shapes.push_back(shape);
                    }
                }
            }
            else {
                baseShape = getBaseTopoShape();
                baseShape.move(getLocation().Inverted());
                shapes.emplace_back(shape.makeElementCut(baseShape.getShape()));
                shapes.emplace_back(baseShape.makeElementCut(shape.getShape()));
            }

            // Make a compound to contain both additive and subtractive shape,
            // bceause a dressing (e.g. a fillet) can either be additive or
            // subtractive. And the dressup feature can contain mixture of both.
            AddSubShape.setValue(Part::TopoShape().makeElementCompound(shapes));
        }
        catch (Standard_Failure& e) {
            FC_THROWM(
                Base::CADKernelError,
                "Failed to calculate AddSub shape: " << e.GetMessageString()
            );
        }
        res = AddSubShape.getShape();
    }

    if (res.isNull()) {
        throw Part::NullShapeException("Null AddSub shape");
    }

    if (res.getShape().ShapeType() != TopAbs_COMPOUND) {
        addShape = res;
    }
    else {
        int count = res.countSubShapes(TopAbs_SHAPE);
        if (!count) {
            throw Part::NullShapeException("Null AddSub shape");
        }
        if (count) {
            Part::TopoShape s = res.getSubTopoShape(TopAbs_SHAPE, 1);
            if (!s.isNull() && s.hasSubShape(TopAbs_SOLID)) {
                addShape = s;
            }
        }
        if (count > 1) {
            Part::TopoShape s = res.getSubTopoShape(TopAbs_SHAPE, 2);
            if (!s.isNull() && s.hasSubShape(TopAbs_SOLID)) {
                subShape = s;
            }
        }
    }
}

void DressUp::updatePreviewShape()
{
    auto shape = Shape.getShape();
    auto baseFeature = freecad_cast<Feature*>(BaseFeature.getValue());

    if (!baseFeature || baseFeature->Shape.getShape().isNull()) {
        PreviewShape.setValue(Shape.getShape());
        return;
    }

    std::vector<int> faces, edges, vertices;
    getGeneratedShapes(faces, edges, vertices);

    if (faces.empty()) {
        PreviewShape.setValue(TopoDS_Shape());
        return;
    }

    shape.setPlacement(Base::Placement());

    BRep_Builder builder;
    TopoDS_Compound comp;
    builder.MakeCompound(comp);

    for (int faceId : faces) {
        builder.Add(comp, shape.getSubShape(TopAbs_FACE, faceId));
    }

    Part::TopoShape preview(comp);
    preview.mapSubElement(shape);

    PreviewShape.setValue(preview);
}

}  // namespace PartDesign
