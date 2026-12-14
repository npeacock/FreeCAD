// SPDX-License-Identifier: LGPL-2.1-or-later

/***************************************************************************
 *   Copyright (c) 2015 Stefan Tröger <stefantroeger@gmx.net>              *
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
#include <map>
#include <string>
#include <vector>

#include <BRepOffset_Mode.hxx>
#include <Precision.hxx>
#include <TopExp_Explorer.hxx>
#include <TopoDS.hxx>


#include <App/Application.h>
#include <Base/Exception.h>
#include <Base/Parameter.h>
#include "FeatureThickness.h"

FC_LOG_LEVEL_INIT("PartDesign", true, true)

using namespace PartDesign;

namespace
{
void ensureValidWall(const Part::TopoShape& wall, const char* message)
{
    if (wall.isNull() || !wall.isValid() || wall.countSubShapes(TopAbs_SOLID) != 1) {
        throw Base::CADKernelError(message);
    }
}

/** Build a wall centered on the retained shell of a solid.
 *
 * The closing faces are removed by the ordinary skin-thickness operation.
 * Two exact one-sided walls are built at half the requested thickness in
 * each direction and regular-fused across their shared source shell.
 */
Part::TopoShape makeRectoVersoThickness(
    const Part::TopoShape& solid,
    const std::vector<Part::TopoShape>& closingFaces,
    double thickness,
    double tolerance,
    bool intersection,
    Part::JoinType join,
    long tag
)
{
    const double distance = std::abs(thickness) / 2.0;
    if (distance <= tolerance) {
        throw Base::CADKernelError("Recto-verso half-thickness must exceed the modeling tolerance");
    }

    // Signed offsets are only meaningful for consistently oriented solids.
    // Imported and programmatically constructed solids are not guaranteed to
    // have that orientation, so normalize it without resetting element names.
    Part::TopoShape orientedSolid = solid;
    orientedSolid.fixSolidOrientation();

    constexpr auto skinMode = static_cast<short>(BRepOffset_Skin);
    Part::TopoShape recto = orientedSolid.makeElementThickSolid(
        closingFaces,
        distance,
        tolerance,
        intersection,
        false,
        skinMode,
        join,
        "RectoVersoRecto"
    );
    Part::TopoShape verso = orientedSolid.makeElementThickSolid(
        closingFaces,
        -distance,
        tolerance,
        intersection,
        false,
        skinMode,
        join,
        "RectoVersoVerso"
    );
    ensureValidWall(recto, "Recto-verso positive-side wall is invalid");
    ensureValidWall(verso, "Recto-verso negative-side wall is invalid");

    Part::TopoShape result(tag);
    result.makeElementFuse({recto, verso}, "RectoVerso", tolerance);
    if (result.isNull() || !result.isValid() || result.countSubShapes(TopAbs_SOLID) != 1) {
        throw Base::CADKernelError("Recto-verso thickness produced an invalid solid");
    }
    return result;
}

/** Build one one-sided wall with a different thickness per face.
 *
 * ``faceOffsets`` carries the unsigned wall thickness of every
 * non-closing face of ``solid``; closing faces are never listed —
 * the offset builder leaves them at zero, so the offset solid
 * stays shut at the openings. The wall is the base solid minus
 * the offset solid (``outward`` false) or the offset solid minus
 * the base solid (``outward`` true). A null or invalid offset
 * solid — a face offset past the far side of the solid — throws,
 * so the feature fails loud instead of silently keeping the base
 * solid.
 */
Part::TopoShape makePerFaceWall(
    const Part::TopoShape& solid,
    const std::vector<Part::TopoShape>& closingFaces,
    const std::vector<std::pair<TopoDS_Shape, double>>& faceOffsets,
    double tolerance,
    bool intersection,
    long tag,
    bool outward
)
{
    std::vector<std::pair<TopoDS_Shape, double>> signedOffsets;
    signedOffsets.reserve(faceOffsets.size());
    for (const auto& entry : faceOffsets) {
        signedOffsets.emplace_back(entry.first, outward ? entry.second : -entry.second);
    }
    Part::TopoShape cavityTopo;
    {
        TopoDS_Shape cavity = solid.makeFaceOffsetSolid(
            signedOffsets, tolerance, intersection);
        if (cavity.IsNull()) {
            throw Base::CADKernelError("Per-face thickness produced no offset solid");
        }
        cavityTopo.setShape(cavity);
    }
    if (!cavityTopo.isValid() || cavityTopo.countSubShapes(TopAbs_SOLID) != 1) {
        throw Base::CADKernelError("Per-face thickness produced an invalid offset solid");
    }
    Part::TopoShape wall(tag);
    if (outward) {
        wall.makeElementCut({cavityTopo, solid}, "Thickness", tolerance);
    }
    else {
        wall.makeElementCut({solid, cavityTopo}, "Thickness", tolerance);
    }
    ensureValidWall(wall, "Per-face thickness produced an invalid wall");
    return wall;
}

/** Build a both-sided wall with a different thickness per face:
 * the table value is the TOTAL wall thickness, split half each
 * side — the same split the stock RectoVerso mode applies to the
 * single Value. Two one-sided walls are built at half thickness
 * in each direction and fused across their shared source shell.
 */
Part::TopoShape makePerFaceRectoVerso(
    const Part::TopoShape& solid,
    const std::vector<Part::TopoShape>& closingFaces,
    const std::vector<std::pair<TopoDS_Shape, double>>& faceOffsets,
    double tolerance,
    bool intersection,
    long tag
)
{
    std::vector<std::pair<TopoDS_Shape, double>> inOffsets;
    std::vector<std::pair<TopoDS_Shape, double>> outOffsets;
    inOffsets.reserve(faceOffsets.size());
    outOffsets.reserve(faceOffsets.size());
    for (const auto& entry : faceOffsets) {
        inOffsets.emplace_back(entry.first, entry.second / 2.0);
        outOffsets.emplace_back(entry.first, entry.second / 2.0);
    }
    Part::TopoShape inWall = makePerFaceWall(
        solid, closingFaces, inOffsets, tolerance, intersection, tag, false);
    Part::TopoShape outWall = makePerFaceWall(
        solid, closingFaces, outOffsets, tolerance, intersection, tag, true);
    Part::TopoShape result(tag);
    result.makeElementFuse({inWall, outWall}, "RectoVerso", tolerance);
    ensureValidWall(result, "Per-face both-sided thickness produced an invalid solid");
    return result;
}
}  // namespace

const char* PartDesign::Thickness::ModeEnums[] = {"Skin", "Pipe", "RectoVerso", nullptr};
const char* PartDesign::Thickness::JoinEnums[] = {"Arc", "Intersection", nullptr};

PROPERTY_SOURCE(PartDesign::Thickness, PartDesign::DressUp)

Thickness::Thickness()
{
    ADD_PROPERTY_TYPE(Value, (1.0), "Thickness", App::Prop_None, "Thickness value");
    ADD_PROPERTY_TYPE(Mode, (0L), "Thickness", App::Prop_None, "Mode");
    Mode.setEnums(ModeEnums);
    ADD_PROPERTY_TYPE(Join, (0L), "Thickness", App::Prop_None, "Join type");
    Join.setEnums(JoinEnums);
    ADD_PROPERTY_TYPE(
        Reversed,
        (true),
        "Thickness",
        App::Prop_None,
        "Apply the thickness towards the solids interior"
    );
    ADD_PROPERTY_TYPE(Intersection, (false), "Thickness", App::Prop_None, "Enable intersection-handling");
    ADD_PROPERTY_TYPE(
        ThicknessFaces,
        (nullptr),
        "Thickness",
        App::Prop_None,
        "Faces with their own wall thickness (with ThicknessValues)"
    );
    ADD_PROPERTY_TYPE(
        ThicknessValues,
        (),
        "Thickness",
        App::Prop_None,
        "Wall thickness per face in ThicknessFaces, in the same order"
    );
}

int16_t Thickness::mustExecute() const
{
    if (Placement.isTouched() || Value.isTouched() || Mode.isTouched() || Join.isTouched()
        || ThicknessFaces.isTouched() || ThicknessValues.isTouched()) {
        return 1;
    }
    return DressUp::mustExecute();
}

App::DocumentObjectExecReturn* Thickness::execute()
{
    if (onlyHaveRefined()) {
        return App::DocumentObject::StdReturn;
    }

    // Base shape
    Part::TopoShape TopShape;
    try {
        TopShape = getBaseTopoShape();
    }
    catch (Base::Exception& e) {
        return new App::DocumentObjectExecReturn(e.what());
    }

    // Set transform to identity so occ will perform this operation
    // in local coordinates
    TopShape.setTransform(Base::Matrix4D());
    if (auto* base = getBaseObject(/* silent = */ true)) {
        Placement.setValue(base->Placement.getValue());
    }

    // Per-face thickness table (validated before the
    // no-closing-faces early return below, so a table set
    // without closing faces cannot slip past the check): ThicknessFaces + ThicknessValues are
    // parallel lists. An empty table is the stock single-thickness
    // path below, behaviour unchanged. Every refusal here is loud
    // (an exec error, never a silently single-thickness shell).
    const std::vector<std::string> thickSubs = ThicknessFaces.getSubValues(true);
    const std::vector<double>& thickVals = ThicknessValues.getValues();
    const bool usePerFace = !thickSubs.empty();
    // R-17 table validation (D8 switch, default ON; the Settings
    // home owns it as "Shell thickness table check", parameter
    // Mod/ModernDisplay/ShellTableValidation, read live here the
    // same way the guided-edit routing reads its switch). On: a
    // malformed table refuses in plain words instead of silently
    // doing something else -- a duplicated face used to keep the
    // first row and drop the rest, the link half of ThicknessFaces
    // was ignored (faces resolved against the base whatever object
    // the link named), values with no faces were dropped, and a
    // table on a multi-solid base failed deep in the offset code
    // with a kernel message. Off restores that prior behaviour
    // exactly, including the older refusals below staying as they
    // were (they predate this switch and are not gated by it).
    bool validateTable = true;
    try {
        Base::Reference<ParameterGrp> hGrp =
            App::GetApplication().GetParameterGroupByPath(
                "User parameter:BaseApp/Preferences/Mod/ModernDisplay"
            );
        validateTable = hGrp->GetBool("ShellTableValidation", true);
    }
    catch (...) {
        validateTable = true;
    }
    if (validateTable && (usePerFace || !thickVals.empty())) {
        if (thickSubs.size() != thickVals.size()) {
            return new App::DocumentObjectExecReturn(
                "The shell thickness table lists a different number of "
                "faces and thickness values -- give every listed face "
                "exactly one thickness, or clear the table");
        }
        if (ThicknessFaces.getValue() != Base.getValue()) {
            return new App::DocumentObjectExecReturn(
                "The shell thickness table points at a different "
                "feature than the shell itself -- its faces must "
                "belong to the solid being shelled");
        }
        for (std::size_t i = 0; i < thickSubs.size(); ++i) {
            for (std::size_t j = i + 1; j < thickSubs.size(); ++j) {
                if (thickSubs[i] == thickSubs[j]) {
                    return new App::DocumentObjectExecReturn(
                        "The shell thickness table lists face "
                        + thickSubs[i]
                        + " more than once -- keep one row per face");
                }
            }
        }
        if (TopShape.countSubShapes(TopAbs_SOLID) > 1) {
            return new App::DocumentObjectExecReturn(
                "Per-face shell thickness works on one solid at a "
                "time, and this base has more than one -- shell "
                "each solid separately, or clear the table and use "
                "one thickness for every face");
        }
    }
    if (usePerFace && thickSubs.size() != thickVals.size()) {
        return new App::DocumentObjectExecReturn(
            "Per-face thickness table has a different number of faces and values");
    }

    const std::vector<std::string>& subStrings = Base.getSubValues(true);

    // If the base has no sub elements listed just return a copy of the base.
    if (subStrings.empty()) {
        this->Shape.setValue(TopShape);
        return App::DocumentObject::StdReturn;
    }

    std::map<int, std::vector<TopoShape>> closeFaces;
    for (const auto& it : subStrings) {
        TopoDS_Shape face;
        try {
            face = TopShape.getSubShape(it.c_str());
        }
        catch (...) {
        }
        if (face.IsNull()) {
            return new App::DocumentObjectExecReturn(
                QT_TRANSLATE_NOOP("Exception", "Invalid face reference")
            );
        }
        // We found the sub element (face) so let's get its history index in our shape
        int index = TopShape.findAncestor(face, TopAbs_SOLID);
        if (!index) {
            FC_WARN(getFullName() << ": Ignore non-solid face  " << it);
            continue;
        }
        closeFaces[index].emplace_back(face);
    }

    if (usePerFace) {
        for (std::size_t i = 0; i < thickVals.size(); ++i) {
            if (!(thickVals[i] > 0.0)) {
                return new App::DocumentObjectExecReturn(
                    "Per-face thickness must be positive");
            }
        }
        if (!(Value.getValue() > 0.0)) {
            return new App::DocumentObjectExecReturn(
                "Default thickness must be positive when a per-face table is set");
        }
        if (Mode.getValue() == BRepOffset_Pipe) {
            return new App::DocumentObjectExecReturn(
                "Per-face thickness is not supported in Pipe mode");
        }
        for (const auto& sub : thickSubs) {
            if (std::find(subStrings.begin(), subStrings.end(), sub) != subStrings.end()) {
                return new App::DocumentObjectExecReturn(
                    "A face removed by the shell cannot also carry its own thickness");
            }
        }
    }

    // Resolve the per-face table onto the base solids, the same way
    // the closing faces are resolved (a face names the solid it
    // belongs to via its ancestor).
    std::map<int, std::vector<std::pair<TopoDS_Shape, double>>> thickFaces;
    if (usePerFace) {
        for (std::size_t i = 0; i < thickSubs.size(); ++i) {
            TopoDS_Shape face;
            try {
                face = TopShape.getSubShape(thickSubs[i].c_str());
            }
            catch (...) {
            }
            if (face.IsNull()) {
                return new App::DocumentObjectExecReturn("Invalid face reference");
            }
            int index = TopShape.findAncestor(face, TopAbs_SOLID);
            if (!index) {
                return new App::DocumentObjectExecReturn("Invalid face reference");
            }
            if (validateTable) {
                // Two different names can still name the same face;
                // the offset loop below would keep the first row
                // and silently drop the other.
                for (const auto& seen : thickFaces[index]) {
                    if (seen.first.IsSame(face)) {
                        return new App::DocumentObjectExecReturn(
                            "The shell thickness table lists face "
                            + thickSubs[i]
                            + " more than once -- keep one row per face");
                    }
                }
            }
            thickFaces[index].emplace_back(face, thickVals[i]);
        }
    }

    bool reversed = Reversed.getValue();
    bool intersection = Intersection.getValue();
    double thickness = (reversed ? -1. : 1.) * Value.getValue();
    double tol = Precision::Confusion();
    auto mode = static_cast<int16_t>(Mode.getValue());
    auto join = Join.getValue();

    std::vector<TopoShape> shapes;
    auto count = static_cast<int>(TopShape.countSubShapes(TopAbs_SOLID));
    if (!count) {
        return new App::DocumentObjectExecReturn("No solid");
    }
    // we do not offer tangent join type
    if (join == 1) {
        join = 2;
    }

    if (fabs(thickness) > 2 * tol || usePerFace) {
        auto mapIterator = closeFaces.begin();
        for (auto loopIndex = 1; loopIndex <= count; ++loopIndex) {
            std::vector<TopoShape> dummy;
            const auto* faces = &dummy;
            TopoShape solid = TopShape;
            // expect the sub element indexes in the map to be in order and matching our loop index,
            // and effectively ignore them if they are not.
            if (mapIterator != closeFaces.end() && loopIndex >= mapIterator->first) {
                faces = &mapIterator->second;
                solid = TopShape.getSubTopoShape(TopAbs_SOLID, mapIterator->first);
            }
            // Per-face offsets for this solid: every non-closing face
            // carries its table value, or the default Value when it
            // has no row. Closing faces are never listed — the
            // offset builder leaves them at zero, so the offset
            // solid stays shut at the openings.
            std::vector<std::pair<TopoDS_Shape, double>> faceOffsets;
            auto thickIt = thickFaces.find(loopIndex);
            if (usePerFace && thickIt != thickFaces.end()) {
                for (TopExp_Explorer xp(solid.getShape(), TopAbs_FACE); xp.More(); xp.Next()) {
                    TopoDS_Shape f = xp.Current();
                    bool closing = false;
                    for (const auto& cf : *faces) {
                        if (cf.getShape().IsSame(f)) {
                            closing = true;
                            break;
                        }
                    }
                    if (closing) {
                        continue;
                    }
                    double t = Value.getValue();
                    for (const auto& entry : thickIt->second) {
                        if (entry.first.IsSame(f)) {
                            t = entry.second;
                            break;
                        }
                    }
                    faceOffsets.emplace_back(f, t);
                }
            }
            TopoShape res(0);
            try {
                const auto joinType = static_cast<Part::JoinType>(join);
                if (usePerFace && thickIt != thickFaces.end()) {
                    if (mode == BRepOffset_RectoVerso) {
                        res = makePerFaceRectoVerso(
                            solid,
                            *faces,
                            faceOffsets,
                            tol,
                            intersection,
                            getID()
                        );
                    }
                    else {
                        res = makePerFaceWall(
                            solid,
                            *faces,
                            faceOffsets,
                            tol,
                            intersection,
                            getID(),
                            !reversed
                        );
                    }
                }
                else if (mode == BRepOffset_RectoVerso) {
                    res = makeRectoVersoThickness(
                        solid,
                        *faces,
                        thickness,
                        tol,
                        intersection,
                        joinType,
                        getID()
                    );
                }
                else {
                    res = solid.makeElementThickSolid(
                        *faces,
                        thickness,
                        tol,
                        intersection,
                        false,
                        mode,
                        joinType
                    );
                }
                shapes.push_back(res);
            }
            catch (Standard_Failure& e) {
                FC_ERR("Exception on making thick solid: " << e.GetMessageString());
                return new App::DocumentObjectExecReturn("Failed to make thick solid");
            }
            if (mapIterator != closeFaces.end()) {
                ++mapIterator;
            }
        }
    }

    TopoShape result(0);
    if (shapes.size() > 1) {
        result.makeElementFuse(shapes);
    }
    else if (shapes.empty()) {
        result = TopShape;
    }
    else {
        result = shapes.front();
    }
    // store shape before refinement
    this->rawShape = result;
    result = refineShapeIfActive(result);
    this->Shape.setValue(getSolid(result));
    return App::DocumentObject::StdReturn;
}
