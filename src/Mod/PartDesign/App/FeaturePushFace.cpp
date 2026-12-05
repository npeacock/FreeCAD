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

#include <Standard_Failure.hxx>
#include <TopExp_Explorer.hxx>
#include <TopoDS.hxx>

#include <Base/Exception.h>
#include <Mod/Part/App/TopoShape.h>
#include <Mod/Part/App/TopoShapeOpCode.h>

#include "DirectEdit.h"
#include "FeaturePushFace.h"

using namespace PartDesign;

namespace PartDesign
{

PROPERTY_SOURCE(PartDesign::PushFace, PartDesign::DressUp)

PushFace::PushFace()
{
    ADD_PROPERTY_TYPE(
        Distance,
        (0.0),
        "PushFace",
        App::Prop_None,
        "Signed push distance along the face normal (+ outward, - inward)"
    );
    ADD_PROPERTY_TYPE(
        FaceSurfaceType,
        (""),
        "Fingerprint",
        App::Prop_None,
        "Surface type of the face at record time"
    );
    ADD_PROPERTY_TYPE(
        FaceArea,
        (0.0),
        "Fingerprint",
        App::Prop_None,
        "Area of the face at record time (mm^2)"
    );
    ADD_PROPERTY_TYPE(
        FaceCenter,
        (Base::Vector3d()),
        "Fingerprint",
        App::Prop_None,
        "Centre of mass of the face at record time"
    );
    ADD_PROPERTY_TYPE(
        FaceNormal,
        (Base::Vector3d()),
        "Fingerprint",
        App::Prop_None,
        "Normal of the face at record time"
    );
    ADD_PROPERTY_TYPE(
        FaceAxis,
        (Base::Vector3d()),
        "Fingerprint",
        App::Prop_None,
        "Axis direction of a cylindrical/conical face at record time"
    );
    ADD_PROPERTY_TYPE(
        FaceAxisCenter,
        (Base::Vector3d()),
        "Fingerprint",
        App::Prop_None,
        "Point on the axis of a cylindrical/conical face at record time (Surface.Center)"
    );
    ADD_PROPERTY_TYPE(
        FaceRadius,
        (0.0),
        "Fingerprint",
        App::Prop_None,
        "Radius of a cylindrical/conical face at record time"
    );
    ADD_PROPERTY_TYPE(
        FaceSemiAngle,
        (0.0),
        "Fingerprint",
        App::Prop_None,
        "Semi-angle of a conical face at record time (rad)"
    );
}

short PushFace::mustExecute() const
{
    if (Distance.isTouched()) {
        return 1;
    }
    return DressUp::mustExecute();
}

App::DocumentObjectExecReturn* PushFace::execute()
{
    if (onlyHaveRefined()) {
        return App::DocumentObject::StdReturn;
    }

    Part::TopoShape baseShape;
    try {
        baseShape = getBaseTopoShape();
    }
    catch (Base::Exception& e) {
        return new App::DocumentObjectExecReturn(e.what());
    }

    this->positionByBaseFeature();

    // Resolve the referenced face (Base is the DressUp LinkSub).
    std::vector<std::string> subNames = Base.getSubValues();
    if (subNames.empty()) {
        return new App::DocumentObjectExecReturn(
            "PushFace: no face selected (Base is empty)"
        );
    }
    std::string faceName = subNames.front();
    Part::TopoShape faceTopo;
    try {
        faceTopo = baseShape.getSubTopoShape(faceName.c_str());
    }
    catch (Base::Exception& e) {
        return new App::DocumentObjectExecReturn(
            std::string("PushFace: cannot resolve ") + faceName + ": " + e.what()
        );
    }
    if (faceTopo.isNull() || faceTopo.getShape().ShapeType() != TopAbs_FACE) {
        return new App::DocumentObjectExecReturn(
            std::string("PushFace: ") + faceName + " did not resolve to a face"
        );
    }
    TopoDS_Face face = TopoDS::Face(faceTopo.getShape());

    // Fingerprint check (plan §6.1): refuse to edit a different face.
    // First execute with no recorded fingerprint records it, exactly
    // as the Python prototype did.
    DirectEdit::Fingerprint stored = DirectEdit::readFingerprint(this);
    if (!DirectEdit::hasFingerprint(this)) {
        stored = DirectEdit::fingerprintOf(face);
        DirectEdit::writeFingerprint(this, stored);
    }
    std::string reason = DirectEdit::fingerprintMismatch(stored, face);
    if (!reason.empty()) {
        return new App::DocumentObjectExecReturn(
            "PushFace: face re-resolution mismatch on " + faceName + ": " + reason
            + " — refusing to edit a different face"
        );
    }

    double distance = Distance.getValue();
    if (distance == 0.0) {
        return new App::DocumentObjectExecReturn(
            "PushFace: Distance is 0 — nothing to push"
        );
    }

    // Direction from the face normal at recompute time. For a valid
    // closed solid the face normal points outward, so +Distance is
    // outward (fuse) and -Distance is inward (cut). For a
    // cylindrical/conical face the offset is taken along the same
    // normal, so the sign rule is unchanged. Piece 6: when a
    // neighbour is angled to the push, the ThruSections trim path
    // runs instead of the prism path (or refuses loudly if the trim
    // cannot be built) — the prism boolean would leave a step and
    // return the wrong volume.
    TopoDS_Shape tool;
    bool trim = false;
    DirectEdit::TrimResult trimInfo;
    try {
        std::string detail;
        if (DirectEdit::trimRequired(baseShape.getShape(), face, detail)) {
            trim = true;
            trimInfo = DirectEdit::buildTrimLoft(
                baseShape.getShape(), face, distance
            );
            tool = trimInfo.solid;
        }
        else {
            tool = DirectEdit::buildPrism(baseShape.getShape(), face, distance);
        }
    }
    catch (Base::Exception& e) {
        return new App::DocumentObjectExecReturn(e.what());
    }
    catch (Standard_Failure& e) {
        return new App::DocumentObjectExecReturn(e.GetMessageString());
    }

    AddSubShape.setValue(Part::TopoShape(tool));
    addSubType = distance > 0.0 ? Type::Additive : Type::Subtractive;

    try {
#if defined(__GNUC__) && defined(FC_OS_LINUX)
        Base::SignalException se;
#endif
        Part::TopoShape result;
        const char* op = distance > 0.0 ? Part::OpCodes::Fuse : Part::OpCodes::Cut;
        result.makeElementBoolean(
            op, {baseShape, Part::TopoShape(tool)}, nullptr, FuzzyTolerance.getValue()
        );
        if (result.isNull()) {
            return new App::DocumentObjectExecReturn(
                "PushFace: boolean returned a null shape"
            );
        }
        if (result.getSubShapes(TopAbs_SOLID).size() < 1) {
            std::stringstream ss;
            ss << "PushFace: boolean result is empty (no solid) — push of " << distance
               << " mm on " << faceName << " removed the solid";
            return new App::DocumentObjectExecReturn(ss.str());
        }
        // store shape before refinement
        this->rawShape = result;
        // NOTE (Piece 1, §6.2 measurement): NO UnifySameDomain step.
        // refineShapeIfActive is the element-map-aware removeSplitter
        // equivalent (what the Python `removeSplitter()` call maps
        // to); UnifySameDomain would strip the element map to 0
        // entries in the stored shape.
        Part::TopoShape shape = refineShapeIfActive(result);
        size_t solids = shape.getSubShapes(TopAbs_SOLID).size();
        if (solids != 1) {
            std::stringstream ss;
            ss << "PushFace: result has " << solids << " solids, expected 1";
            return new App::DocumentObjectExecReturn(ss.str());
        }
        if (!shape.isValid()) {
            return new App::DocumentObjectExecReturn("PushFace: result is not a valid solid");
        }
        if (!shape.isClosed()) {
            return new App::DocumentObjectExecReturn("PushFace: result is not a closed solid");
        }
        if (trim) {
            // Piece 6 topology contract: a topology-preserving trim
            // keeps the face count, and the moved face must be present
            // in its new plane with the re-trimmed area. A fin below
            // the solid (DE-08 +8 mm) or any other topology change
            // trips the face count instead of shipping a wrong solid.
            size_t baseFaces = baseShape.getSubShapes(TopAbs_FACE).size();
            size_t resFaces = shape.getSubShapes(TopAbs_FACE).size();
            if (resFaces != baseFaces) {
                std::stringstream ss;
                ss << "PushFace: trim: result has " << resFaces << " faces, base has "
                   << baseFaces << " — the trim changed topology and is refused";
                return new App::DocumentObjectExecReturn(ss.str());
            }
            double got = DirectEdit::movedFaceAreaIn(
                shape, trimInfo.newPlanePoint, trimInfo.newNormal
            );
            if (std::fabs(got - trimInfo.newFaceArea)
                > std::max(0.01, 0.001 * trimInfo.newFaceArea)) {
                std::stringstream ss;
                ss << "PushFace: trim: moved face in result has area " << got
                   << ", expected " << trimInfo.newFaceArea;
                return new App::DocumentObjectExecReturn(ss.str());
            }
        }

        shape = getSolid(shape);
        this->Shape.setValue(shape);
        return App::DocumentObject::StdReturn;
    }
    catch (Base::Exception& e) {
        return new App::DocumentObjectExecReturn(e.what());
    }
    catch (Standard_Failure& e) {
        return new App::DocumentObjectExecReturn(e.GetMessageString());
    }
    catch (...) {
        return new App::DocumentObjectExecReturn(
            "PushFace operation failed. The selected face may have geometry that cannot be "
            "pushed with the given distance."
        );
    }
}

}  // namespace PartDesign
