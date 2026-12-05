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

#include <BRepGProp.hxx>
#include <GProp_GProps.hxx>
#include <Standard_Failure.hxx>
#include <TopExp_Explorer.hxx>
#include <TopoDS.hxx>

#include <Base/Exception.h>
#include <Mod/Part/App/TopoShape.h>

#include "DirectEdit.h"
#include "FeatureDeleteFace.h"

using namespace PartDesign;

namespace PartDesign
{

PROPERTY_SOURCE(PartDesign::DeleteFace, PartDesign::DressUp)

DeleteFace::DeleteFace()
{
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

App::DocumentObjectExecReturn* DeleteFace::execute()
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
            "DeleteFace: no face selected (Base is empty)"
        );
    }
    std::string faceName = subNames.front();
    Part::TopoShape faceTopo;
    try {
        faceTopo = baseShape.getSubTopoShape(faceName.c_str());
    }
    catch (Base::Exception& e) {
        return new App::DocumentObjectExecReturn(
            std::string("DeleteFace: cannot resolve ") + faceName + ": " + e.what()
        );
    }
    if (faceTopo.isNull() || faceTopo.getShape().ShapeType() != TopAbs_FACE) {
        return new App::DocumentObjectExecReturn(
            std::string("DeleteFace: ") + faceName + " did not resolve to a face"
        );
    }
    TopoDS_Face face = TopoDS::Face(faceTopo.getShape());

    // Fingerprint check (plan §6.1): refuse to delete a different
    // face. First execute with no recorded fingerprint records it.
    DirectEdit::Fingerprint stored = DirectEdit::readFingerprint(this);
    if (!DirectEdit::hasFingerprint(this)) {
        stored = DirectEdit::fingerprintOf(face);
        DirectEdit::writeFingerprint(this, stored);
    }
    std::string reason = DirectEdit::fingerprintMismatch(stored, face);
    if (!reason.empty()) {
        return new App::DocumentObjectExecReturn(
            "DeleteFace: face re-resolution mismatch on " + faceName + ": " + reason
            + " — refusing to delete a different face"
        );
    }

    try {
#if defined(__GNUC__) && defined(FC_OS_LINUX)
        Base::SignalException se;
#endif
        TopoDS_Shape resultShape;
        try {
            resultShape = baseShape.defeaturing({faceTopo.getShape()});
        }
        catch (Base::Exception& e) {
            return new App::DocumentObjectExecReturn(
                std::string("DeleteFace: defeaturing ") + faceName + " failed: " + e.what()
            );
        }
        catch (Standard_Failure& e) {
            return new App::DocumentObjectExecReturn(
                std::string("DeleteFace: defeaturing ") + faceName
                + " failed: " + e.GetMessageString()
            );
        }
        if (resultShape.IsNull()) {
            return new App::DocumentObjectExecReturn(
                std::string("DeleteFace: defeaturing ") + faceName + " returned a null shape"
            );
        }
        Part::TopoShape result(resultShape);
        if (result.getSubShapes(TopAbs_SOLID).size() < 1) {
            return new App::DocumentObjectExecReturn(
                std::string("DeleteFace: defeaturing ") + faceName
                + " removed the solid (empty result)"
            );
        }
        // store shape before refinement
        this->rawShape = result;
        // NOTE (Piece 1, §6.2 measurement): NO UnifySameDomain step.
        // refineShapeIfActive is the element-map-aware removeSplitter
        // equivalent. (The defeaturing result itself already carries
        // a 0-entry element map — Piece 3 §4 — so downstream
        // references off a DeleteFace result fall back to bare indices
        // and the fingerprint check is the guard.)
        Part::TopoShape shape = refineShapeIfActive(result);
        size_t solids = shape.getSubShapes(TopAbs_SOLID).size();
        if (solids != 1) {
            std::stringstream ss;
            ss << "DeleteFace: result has " << solids << " solids, expected 1";
            return new App::DocumentObjectExecReturn(ss.str());
        }
        if (!shape.isValid()) {
            return new App::DocumentObjectExecReturn("DeleteFace: result is not a valid solid");
        }
        if (!shape.isClosed()) {
            return new App::DocumentObjectExecReturn("DeleteFace: result is not a closed solid");
        }
        // Silent-no-op detection (the D5 anti-pattern): the deleted
        // face rebuilt identically, or the result geometrically
        // identical to the input. Either is a failed delete, not a
        // success — return an error, never store the input shape.
        std::string still =
            DirectEdit::deleteFaceStillPresent(shape, stored);
        if (!still.empty()) {
            // Volume via properties (TopoDS_Shape has no Volume
            // member); recompute the message with measured volumes.
            GProp_GProps baseProps, resProps;
            BRepGProp::VolumeProperties(baseShape.getShape(), baseProps);
            BRepGProp::VolumeProperties(shape.getShape(), resProps);
            std::stringstream msg;
            msg << "DeleteFace: defeaturing " << faceName
                << " did not delete the face — it is still present as " << still
                << " in the result (volume " << baseProps.Mass() << " -> " << resProps.Mass()
                << ", faces " << baseShape.getSubShapes(TopAbs_FACE).size() << " -> "
                << shape.getSubShapes(TopAbs_FACE).size()
                << "); the delete cannot heal and is refused instead of returning a no-op";
            return new App::DocumentObjectExecReturn(msg.str());
        }
        GProp_GProps baseProps, resProps;
        BRepGProp::VolumeProperties(baseShape.getShape(), baseProps);
        BRepGProp::VolumeProperties(shape.getShape(), resProps);
        if (std::abs(resProps.Mass() - baseProps.Mass()) <= DirectEdit::noopVolTol
            && shape.getSubShapes(TopAbs_FACE).size()
                == baseShape.getSubShapes(TopAbs_FACE).size()) {
            std::stringstream msg;
            msg << "DeleteFace: defeaturing " << faceName << " produced no change (volume "
                << baseProps.Mass() << " -> " << resProps.Mass() << ", faces "
                << baseShape.getSubShapes(TopAbs_FACE).size() << " -> "
                << shape.getSubShapes(TopAbs_FACE).size()
                << ") — the delete cannot heal and is refused instead of returning a no-op";
            return new App::DocumentObjectExecReturn(msg.str());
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
            "DeleteFace operation failed. The selected face may not be deletable."
        );
    }
}

}  // namespace PartDesign
