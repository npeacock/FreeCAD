// SPDX-License-Identifier: LGPL-2.1-or-later
/****************************************************************************
 *                                                                          *
 *   Copyright (c) 2023 Ondsel <development@ondsel.com>                     *
 *                                                                          *
 *   This file is part of FreeCAD.                                          *
 *                                                                          *
 *   FreeCAD is free software: you can redistribute it and/or modify it     *
 *   under the terms of the GNU Lesser General Public License as            *
 *   published by the Free Software Foundation, either version 2.1 of the   *
 *   License, or (at your option) any later version.                        *
 *                                                                          *
 *   FreeCAD is distributed in the hope that it will be useful, but         *
 *   WITHOUT ANY WARRANTY; without even the implied warranty of             *
 *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU       *
 *   Lesser General Public License for more details.                        *
 *                                                                          *
 *   You should have received a copy of the GNU Lesser General Public       *
 *   License along with FreeCAD. If not, see                                *
 *   <https://www.gnu.org/licenses/>.                                       *
 *                                                                          *
 ***************************************************************************/

#include <boost/core/ignore_unused.hpp>
#include <algorithm>
#include <cmath>
#include <algorithm>
#include <vector>
#include <unordered_map>
#include <unordered_set>
#include <ranges>


#include <App/Application.h>
#include <App/Datums.h>
#include <App/Document.h>
#include <App/DocumentObjectGroup.h>
#include <App/FeaturePythonPyImp.h>
#include <App/Link.h>
#include <App/PropertyPythonObject.h>
#include <Base/Console.h>
#include <Base/Placement.h>
#include <Base/Rotation.h>
#include <Base/Tools.h>
#include <Base/Interpreter.h>

#include <BRepGProp.hxx>
#include <GProp_GProps.hxx>
#include <Standard_Failure.hxx>
#include <TopExp_Explorer.hxx>

#include <Mod/Part/App/PartFeature.h>

#include <Mod/Part/App/TopoShape.h>
#include <Mod/Part/App/AttachExtension.h>

#include <OndselSolver/CREATE.h>
#include <OndselSolver/ASMTSimulationParameters.h>
#include <OndselSolver/ASMTAssembly.h>
#include <OndselSolver/ASMTMarker.h>
#include <OndselSolver/ASMTPart.h>
#include <OndselSolver/ASMTJoint.h>
#include <OndselSolver/ASMTAngleJoint.h>
#include <OndselSolver/ASMTFixedJoint.h>
#include <OndselSolver/ASMTGearJoint.h>
#include <OndselSolver/ASMTRevoluteJoint.h>
#include <OndselSolver/ASMTCylindricalJoint.h>
#include <OndselSolver/ASMTTranslationalJoint.h>
#include <OndselSolver/ASMTSphericalJoint.h>
#include <OndselSolver/ASMTParallelAxesJoint.h>
#include <OndselSolver/ASMTPerpendicularJoint.h>
#include <OndselSolver/ASMTPointInPlaneJoint.h>
#include <OndselSolver/ASMTPointInLineJoint.h>
#include <OndselSolver/ASMTLineInPlaneJoint.h>
#include <OndselSolver/ASMTPlanarJoint.h>
#include <OndselSolver/ASMTRevCylJoint.h>
#include <OndselSolver/ASMTCylSphJoint.h>
#include <OndselSolver/ASMTRackPinionJoint.h>
#include <OndselSolver/ASMTRotationLimit.h>
#include <OndselSolver/ASMTTranslationLimit.h>
#include <OndselSolver/ASMTRotationalMotion.h>
#include <OndselSolver/ASMTTranslationalMotion.h>
#include <OndselSolver/ASMTGeneralMotion.h>
#include <OndselSolver/ASMTScrewJoint.h>
#include <OndselSolver/ASMTSphSphJoint.h>
#include <OndselSolver/ASMTTime.h>
#include <OndselSolver/ASMTConstantGravity.h>
#include <OndselSolver/ExternalSystem.h>
#include <OndselSolver/enum.h>

#include "AssemblyLink.h"
#include "AssemblyObject.h"
#include "AssemblyObjectPy.h"
#include "AssemblyUtils.h"
#include "Groups.h"

FC_LOG_LEVEL_INIT("Assembly", true, true, true)

using namespace Assembly;
using namespace MbD;


namespace PartApp = Part;

namespace
{

struct RotationJointSide
{
    App::DocumentObject* joint = nullptr;
    const char* carrierRefName = nullptr;
    const char* carrierPlcName = nullptr;
};

Base::Placement getJointSideGlobalPlacement(
    App::DocumentObject* joint,
    const char* refName,
    const char* plcName
)
{
    if (!joint) {
        return {};
    }

    auto* ref = joint->getPropertyByName<App::PropertyXLinkSub>(refName);
    if (!ref) {
        return {};
    }

    return App::GeoFeature::getGlobalPlacement(nullptr, ref)
        * App::GeoFeature::getPlacementFromProp(joint, plcName);
}

bool axesAreCoaxial(const Base::Placement& plc1, const Base::Placement& plc2)
{
    Base::Vector3d axis1 = plc1.getRotation().multVec(Base::Vector3d::UnitZ);
    Base::Vector3d axis2 = plc2.getRotation().multVec(Base::Vector3d::UnitZ);
    if (axis1.Length() <= Precision::Confusion() || axis2.Length() <= Precision::Confusion()) {
        return false;
    }
    axis1.Normalize();
    axis2.Normalize();

    if (1.0 - std::abs(axis1 * axis2) > Precision::Confusion()) {
        return false;
    }

    const Base::Vector3d delta = plc2.getPosition() - plc1.getPosition();
    return delta.Cross(axis1).Length() <= Precision::Confusion();
}

bool gearJointNeedsCarrierMarker(App::DocumentObject* joint)
{
    const auto plc1 = getJointSideGlobalPlacement(joint, "Reference1", "Placement1");
    const auto plc2 = getJointSideGlobalPlacement(joint, "Reference2", "Placement2");
    return axesAreCoaxial(plc1, plc2);
}

bool isRotationCarrierJoint(JointType type)
{
    return type == JointType::Revolute || type == JointType::Cylindrical;
}

bool findRotationCarrierForGearSide(
    AssemblyObject* assembly,
    App::DocumentObject* gearJoint,
    const char* gearRefName,
    const char* gearPlcName,
    RotationJointSide& carrierSide
)
{
    auto* gearPart = getMovingPartFromRef(gearJoint, gearRefName);
    if (!gearPart) {
        return false;
    }

    const auto gearPlc = getJointSideGlobalPlacement(gearJoint, gearRefName, gearPlcName);
    bool foundCarrier = false;
    bool ambiguousCarrier = false;

    for (auto* joint : assembly->getJoints(false, true)) {
        if (!joint || joint == gearJoint || !getJointActivated(joint)) {
            continue;
        }
        if (!isRotationCarrierJoint(getJointType(joint))) {
            continue;
        }

        auto matchesSide = [&](const char* movingRefName,
                               const char* movingPlcName,
                               const char* carrierRefName,
                               const char* carrierPlcName) {
            if (getMovingPartFromRef(joint, movingRefName) != gearPart) {
                return false;
            }

            const auto rotationPlc = getJointSideGlobalPlacement(joint, movingRefName, movingPlcName);
            if (!axesAreCoaxial(gearPlc, rotationPlc)) {
                return false;
            }

            if (foundCarrier) {
                ambiguousCarrier = true;
                return false;
            }
            foundCarrier = true;
            carrierSide.joint = joint;
            carrierSide.carrierRefName = carrierRefName;
            carrierSide.carrierPlcName = carrierPlcName;
            return true;
        };

        matchesSide("Reference1", "Placement1", "Reference2", "Placement2");
        matchesSide("Reference2", "Placement2", "Reference1", "Placement1");
    }

    return foundCarrier && !ambiguousCarrier;
}

void setGearJointCarrierMarkerIfAvailable(
    AssemblyObject* assembly,
    App::DocumentObject* joint,
    const std::shared_ptr<ASMTJoint>& mbdJoint
)
{
    auto gearJoint = std::dynamic_pointer_cast<ASMTGearJoint>(mbdJoint);
    if (!gearJoint) {
        return;
    }

    RotationJointSide side1;
    RotationJointSide side2;
    const bool hasCarrier1
        = findRotationCarrierForGearSide(assembly, joint, "Reference1", "Placement1", side1);
    const bool hasCarrier2
        = findRotationCarrierForGearSide(assembly, joint, "Reference2", "Placement2", side2);
    if (!hasCarrier1 || !hasCarrier2) {
        return;
    }

    auto* carrierPart1 = getMovingPartFromRef(side1.joint, side1.carrierRefName);
    auto* carrierPart2 = getMovingPartFromRef(side2.joint, side2.carrierRefName);
    if (!carrierPart1 || !carrierPart2
        || assembly->getMbDPart(carrierPart1) != assembly->getMbDPart(carrierPart2)) {
        return;
    }

    const std::string carrierMarkerName = joint->getFullName() + "-Carrier";
    std::string fullMarkerNameK = assembly->handleOneSideOfJoint(
        side1.joint,
        side1.carrierRefName,
        side1.carrierPlcName,
        carrierMarkerName
    );
    if (!fullMarkerNameK.empty()) {
        gearJoint->setMarkerK(fullMarkerNameK);
    }
}

}  // namespace


// ================================ Assembly Object ============================

PROPERTY_SOURCE(Assembly::AssemblyObject, App::Part)

AssemblyObject::AssemblyObject()
    : mbdAssembly(std::make_shared<ASMTAssembly>())
    , bundleFixed(false)
    , lastDoF(0)
    , lastHasConflict(false)
    , lastHasRedundancies(false)
    , lastHasPartialRedundancies(false)
    , lastHasMalformedConstraints(false)
    , lastSolverStatus(0)
{
    ADD_PROPERTY_TYPE(
        CheckInterference,
        (false),
        "General",
        (App::PropertyType)(App::Prop_None),
        "Run the interference check after each solve() and report "
        "overlapping part pairs. Off by default: the OCCT boolean "
        "check is expensive on large assemblies — call "
        "checkInterference() on demand instead."
    );

    mbdAssembly->externalSystem->freecadAssemblyObject = this;

    lastDoF = numberOfComponents() * 6;
    signalSolverUpdate();
}

AssemblyObject::~AssemblyObject() = default;

PyObject* AssemblyObject::getPyObject()
{
    if (PythonObject.is(Py::_None())) {
        // ref counter is set to 1
        PythonObject = Py::Object(new AssemblyObjectPy(this), true);
    }
    return Py::new_reference_to(PythonObject);
}

App::DocumentObjectExecReturn* AssemblyObject::execute()
{
    App::DocumentObjectExecReturn* ret = App::Part::execute();

    ParameterGrp::handle hGrp = App::GetApplication().GetParameterGroupByPath(
        "User parameter:BaseApp/Preferences/Mod/Assembly"
    );
    if (hGrp->GetBool("SolveOnRecompute", true)) {
        solve(false);
    }
    return ret;
}

void AssemblyObject::onChanged(const App::Property* prop)
{
    if (prop == &Group) {
        for (auto* obj : getInList()) {
            if (auto* assemblyLink = freecad_cast<AssemblyLink*>(obj)) {
                assemblyLink->updateContents();
            }
        }
        updateSolveStatus();
    }
    App::Part::onChanged(prop);
}

namespace
{
// Assembly piece 2 (honest solve codes): helpers for the dropped-joint
// and free-part diagnostics in solve(). All file-local; no header change.

// Leaf components of an assembly: its Group members, recursing into nested
// AssemblyObjects (the sub-assembly itself is not a part). Reference
// geometry (datums / coordinate systems), joint/view/BOM groups and plain
// App::Links are not parts: a Link is judged through its linked object by
// the caller, and a link copy of a jointed part is not a free part.
void collectLeafComponents(const std::vector<App::DocumentObject*>& objs,
                           std::vector<App::DocumentObject*>& out)
{
    for (auto* obj : objs) {
        if (!obj) {
            continue;
        }
        if (auto* sub = freecad_cast<Assembly::AssemblyObject*>(obj)) {
            collectLeafComponents(sub->Group.getValues(), out);
            continue;
        }
        if (obj->isDerivedFrom(App::LocalCoordinateSystem::getClassTypeId())
            || obj->isDerivedFrom(App::DatumElement::getClassTypeId())) {
            continue;
        }
        if (!obj->isDerivedFrom(App::GeoFeature::getClassTypeId())) {
            continue;
        }
        out.push_back(obj);
    }
}

// Is `obj` a leaf component of `assembly` (directly, or inside a nested
// AssemblyObject)? Scopes the dropped-joint diagnostic to local joints: a
// joint dropped by a sub-assembly's own solve() because its other side
// lives outside the sub-assembly is the outer solve's business, not a
// malformed joint.
bool isLocalComponent(Assembly::AssemblyObject* assembly, App::DocumentObject* obj)
{
    std::vector<App::DocumentObject*> leaves;
    collectLeafComponents(assembly->Group.getValues(), leaves);
    return std::ranges::find(leaves, obj) != leaves.end();
}

// Parts accounted for in an assembly tree: everything grounded in the
// assembly, plus every moving part of every (non-suppressed, complete)
// joint in the assembly, recursing into nested AssemblyObjects. This is
// the free-part check's notion of "has a place in the assembly": a nested
// sub-assembly's joints live in the sub-assembly's own JointGroup and are
// invisible to the outer solve's getJoints() (which only aggregates
// AssemblyLink sub-assemblies), so judging the outer tree by the outer
// joint list alone would wrongly flag a jointed inner part as free.
void collectAccountedParts(Assembly::AssemblyObject* assembly,
                           std::vector<App::DocumentObject*>& out)
{
    auto addPart = [&out](App::DocumentObject* part) {
        if (part && std::ranges::find(out, part) == out.end()) {
            out.push_back(part);
        }
    };
    for (auto* grounded : assembly->getGroundedParts()) {
        addPart(grounded);
    }
    for (auto* joint : assembly->getJoints(false)) {
        for (const char* propName : {"Reference1", "Reference2"}) {
            addPart(getMovingPartFromRef(joint, propName));
        }
    }
    for (auto* obj : assembly->Group.getValues()) {
        if (auto* sub = freecad_cast<Assembly::AssemblyObject*>(obj)) {
            collectAccountedParts(sub, out);
        }
    }
}

// Index of `joint` in the assembly's own JointGroup, or -1 when the joint
// lives in a sub-assembly. This is the index space reported by
// getLastMalformedConstraints().
int jointGroupIndex(Assembly::AssemblyObject* assembly, App::DocumentObject* joint)
{
    auto* jointGroup = assembly->getJointGroup();
    if (!jointGroup) {
        return -1;
    }
    auto objects = jointGroup->getObjects();
    auto it = std::ranges::find(objects, joint);
    return it == objects.end() ? -1 : static_cast<int>(it - objects.begin());
}

// Assembly piece 4 (limits enforced by solve): measurement + clamp
// helpers. The solver enforces limits only while dragging — a LimitIJ
// starts inactive and only PosICDragLimitNewtonRaphson (the drag-step
// solver) activates violated limits — so a static solve() never clamps.
// This pass runs after setNewPlacements() and clamps any solved joint
// angle/distance back inside its enabled limits by moving the joint's
// moving part (plus downstream parts) about/along the joint axis, the
// same transform piece 3's applyDrivenPosition uses. Measurement
// replicates UtilsAssembly.getJointXYAngle / getJointDistance: the angle
// between the two JCS X axes about JCS1's Z, and the signed Z separation.

// Global placement of one JCS: the reference object's global placement
// times the joint's stored JCS placement (UtilsAssembly.getJcsGlobalPlc).
Base::Placement getJointJcsGlobalPlc(
    App::DocumentObject* joint,
    const char* propPlcName,
    const char* propRefName
)
{
    App::DocumentObject* obj = getObjFromJointRef(joint, propRefName);
    auto* ref = dynamic_cast<App::PropertyXLinkSub*>(joint->getPropertyByName(propRefName));
    if (!obj || !ref) {
        return Base::Placement();
    }
    return App::GeoFeature::getGlobalPlacement(obj, ref)
        * App::GeoFeature::getPlacementFromProp(joint, propPlcName);
}

double getJointAngleDeg(App::DocumentObject* joint)
{
    Base::Placement plc1 = getJointJcsGlobalPlc(joint, "Placement1", "Reference1");
    Base::Placement plc2 = getJointJcsGlobalPlc(joint, "Placement2", "Reference2");
    Base::Placement plc3 = plc1.inverse() * plc2;  // plc2 relative to plc1
    Base::Vector3d xAxis = plc3.getRotation().multVec(Base::Vector3d(1, 0, 0));
    return Base::toDegrees(std::atan2(xAxis.y, xAxis.x));
}

double getJointDistanceMm(App::DocumentObject* joint)
{
    Base::Placement plc1 = getJointJcsGlobalPlc(joint, "Placement1", "Reference1");
    Base::Placement plc2 = getJointJcsGlobalPlc(joint, "Placement2", "Reference2");
    Base::Placement plc3 = plc1.inverse() * plc2;  // plc2 relative to plc1
    double sign = plc3.getPosition().z < 0 ? -1.0 : 1.0;
    return sign * (plc1.getPosition() - plc2.getPosition()).Length();
}

bool readLimitProp(
    App::DocumentObject* joint,
    const char* enableName,
    const char* valueName,
    bool& enabled,
    double& value
)
{
    auto* enableProp = dynamic_cast<App::PropertyBool*>(joint->getPropertyByName(enableName));
    auto* valueProp = dynamic_cast<App::PropertyFloat*>(joint->getPropertyByName(valueName));
    if (!enableProp || !valueProp) {
        return false;
    }
    enabled = enableProp->getValue();
    value = valueProp->getValue();
    return true;
}


// Moving part of a joint: the one not connected to ground through other
// joints, as in matchJCS / applyDrivenPosition; if both are anchored,
// Reference2's part moves.
bool getJointMovingPart(
    Assembly::AssemblyObject* assembly,
    App::DocumentObject* joint,
    App::DocumentObject*& movingPart,
    bool& movingIsPart2
)
{
    App::DocumentObject* part1 = getMovingPartFromRef(joint, "Reference1");
    App::DocumentObject* part2 = getMovingPartFromRef(joint, "Reference2");
    if (!part1 || !part2) {
        return false;
    }
    if (!assembly->isPartConnected(part1)) {
        movingPart = part1;
        movingIsPart2 = false;
    }
    else {
        movingPart = part2;
        movingIsPart2 = true;
    }
    return true;
}

// Fixed JCS axis / pivot / sign factor for moving a joint's moving part,
// in the getJointAngleDeg / getJointDistanceMm measurement sense (the
// measured angle/distance are relative to JCS1). Returns false when the
// fixed axis is not parallel to JCS1's Z (degenerate geometry).
bool getJointMoveFrame(
    App::DocumentObject* joint,
    bool movingIsPart2,
    Base::Vector3d& axis,
    Base::Vector3d& pivot,
    double& factor
)
{
    Base::Placement jcs1 = getJointJcsGlobalPlc(joint, "Placement1", "Reference1");
    Base::Placement jcs2 = getJointJcsGlobalPlc(joint, "Placement2", "Reference2");
    Base::Placement fixedJcs = movingIsPart2 ? jcs1 : jcs2;
    axis = fixedJcs.getRotation().multVec(Base::Vector3d(0, 0, 1));
    pivot = fixedJcs.getPosition();
    Base::Vector3d z1 = jcs1.getRotation().multVec(Base::Vector3d(0, 0, 1));
    double sign = axis.Dot(z1);
    if (std::fabs(sign) < 0.5) {
        return false;
    }
    factor = movingIsPart2 ? 1.0 : -sign;
    return true;
}

// Parts moved with `movingPart`: itself plus its downstream parts.
std::vector<App::DocumentObject*> getJointPartsToMove(
    Assembly::AssemblyObject* assembly,
    App::DocumentObject* joint,
    App::DocumentObject* movingPart
)
{
    std::vector<App::DocumentObject*> partsToMove;
    partsToMove.push_back(movingPart);
    for (auto& downstream : assembly->getDownstreamParts(movingPart, joint)) {
        if (downstream.obj && downstream.obj != movingPart) {
            partsToMove.push_back(downstream.obj);
        }
    }
    return partsToMove;
}

// Rotate a joint's moving part (+ downstream parts) about the fixed JCS's
// Z axis through the fixed JCS origin, by `deltaDeg` in the
// getJointAngleDeg sense: applying +delta increases the measured joint
// angle by delta. Returns false when the move frame is degenerate.
bool rotateJointMovingPart(
    Assembly::AssemblyObject* assembly,
    App::DocumentObject* joint,
    double deltaDeg
)
{
    App::DocumentObject* movingPart = nullptr;
    bool movingIsPart2 = true;
    if (!getJointMovingPart(assembly, joint, movingPart, movingIsPart2)) {
        return false;
    }
    Base::Vector3d axis;
    Base::Vector3d pivot;
    double factor = 1.0;
    if (!getJointMoveFrame(joint, movingIsPart2, axis, pivot, factor)) {
        return false;
    }
    Base::Rotation rot(axis, Base::toRadians(factor * deltaDeg));
    Base::Placement aboutPivot = Base::Placement(pivot, Base::Rotation())
        * Base::Placement(Base::Vector3d(0, 0, 0), rot)
        * Base::Placement(-pivot, Base::Rotation());
    for (auto* part : getJointPartsToMove(assembly, joint, movingPart)) {
        auto* prop = dynamic_cast<App::PropertyPlacement*>(part->getPropertyByName("Placement"));
        if (prop) {
            prop->setValue(aboutPivot * prop->getValue());
        }
    }
    return true;
}

// Translate a joint's moving part (+ downstream parts) along the fixed
// JCS's Z axis by `deltaMm` in the getJointDistanceMm sense. Returns
// false when the move frame is degenerate.
bool translateJointMovingPart(
    Assembly::AssemblyObject* assembly,
    App::DocumentObject* joint,
    double deltaMm
)
{
    App::DocumentObject* movingPart = nullptr;
    bool movingIsPart2 = true;
    if (!getJointMovingPart(assembly, joint, movingPart, movingIsPart2)) {
        return false;
    }
    Base::Vector3d axis;
    Base::Vector3d pivot;
    double factor = 1.0;
    if (!getJointMoveFrame(joint, movingIsPart2, axis, pivot, factor)) {
        return false;
    }
    Base::Vector3d shift = axis * (factor * deltaMm);
    for (auto* part : getJointPartsToMove(assembly, joint, movingPart)) {
        auto* prop = dynamic_cast<App::PropertyPlacement*>(part->getPropertyByName("Placement"));
        if (prop) {
            Base::Placement oldPlc = prop->getValue();
            prop->setValue(
                Base::Placement(oldPlc.getPosition() + shift, oldPlc.getRotation()));
        }
    }
    return true;
}

// Find the joint that controls `part`'s rotation (Revolute/Cylindrical)
// or translation (Slider) among `joints`. The moving part of the joint
// must be `part` itself (not the grounded side). Suppressed joints and
// joints without JCS placements do not control anything.
App::DocumentObject* findControllingJoint(
    const std::vector<App::DocumentObject*>& joints,
    App::DocumentObject* part,
    bool wantRotation
)
{
    for (auto* joint : joints) {
        if (!joint) {
            continue;
        }
        auto* suppressed = dynamic_cast<App::PropertyBool*>(joint->getPropertyByName("Suppressed"));
        if (suppressed && suppressed->getValue()) {
            continue;
        }
        if (!joint->getPropertyByName("Placement1")
            || !joint->getPropertyByName("Placement2")) {
            continue;
        }
        JointType type = getJointType(joint);
        if (wantRotation) {
            if (type != JointType::Revolute && type != JointType::Cylindrical) {
                continue;
            }
        }
        else if (type != JointType::Slider) {
            continue;
        }
        if (getMovingPartFromRef(joint, "Reference1") == part
            || getMovingPartFromRef(joint, "Reference2") == part) {
            return joint;
        }
    }
    return nullptr;
}

// Clamp one solved joint back inside its enabled limits, if it is
// outside. Rotation limits apply to Revolute/Cylindrical, translation
// limits to Slider/Cylindrical — the same gating makeMbdAssembly uses
// when it builds the solver's limit objects. Joints with a driven
// position (piece 3) are never clamped here: their pose is owned by
// Joint.applyDrivenPosition, and a driven value outside the limits is
// rejected by solve() before this pass runs. Returns the joint's
// JointGroup index when it was clamped, else -1.
int clampJointToLimits(Assembly::AssemblyObject* assembly, App::DocumentObject* joint)
{
    if (!assembly || !joint) {
        return -1;
    }
    auto* suppressed = dynamic_cast<App::PropertyBool*>(joint->getPropertyByName("Suppressed"));
    if (suppressed && suppressed->getValue()) {
        return -1;
    }
    auto* positionEnabled
        = dynamic_cast<App::PropertyBool*>(joint->getPropertyByName("EnablePosition"));
    if (positionEnabled && positionEnabled->getValue()) {
        return -1;
    }
    if (!joint->getPropertyByName("Placement1") || !joint->getPropertyByName("Placement2")) {
        return -1;
    }

    JointType jointType = getJointType(joint);
    bool useAngle = jointType == JointType::Revolute || jointType == JointType::Cylindrical;
    bool useLength = jointType == JointType::Slider || jointType == JointType::Cylindrical;
    if (!useAngle && !useLength) {
        return -1;
    }

    // 1e-7 deg/mm: far below any physical meaning, above the
    // re-measurement noise of a clamped pose, so a clamped joint does not
    // re-clamp on the next recompute.
    const double eps = 1e-7;
    bool clamped = false;

    if (useAngle) {
        bool minEnabled = false, maxEnabled = false;
        double minAngle = 0.0, maxAngle = 0.0;
        bool haveProps = readLimitProp(joint, "EnableAngleMin", "AngleMin", minEnabled, minAngle)
            && readLimitProp(joint, "EnableAngleMax", "AngleMax", maxEnabled, maxAngle);
        if (haveProps && (minEnabled || maxEnabled)) {
            double lo = minAngle, hi = maxAngle;
            if (minEnabled && maxEnabled && lo > hi) {
                double tmp = lo;
                lo = hi;
                hi = tmp;  // same normalisation as makeMbdAssembly
            }
            double current = getJointAngleDeg(joint);
            double target = current;
            if (minEnabled && current < lo - eps) {
                target = lo;
            }
            else if (maxEnabled && current > hi + eps) {
                target = hi;
            }
            if (target != current) {
                double delta = std::remainder(target - current, 360.0);
                if (std::fabs(delta) > eps && rotateJointMovingPart(assembly, joint, delta)) {
                    FC_WARN("Assembly: joint " << joint->getFullName() << " angle " << current
                            << " deg is outside the limits; clamped to " << target << " deg");
                    clamped = true;
                }
            }
        }
    }

    if (useLength) {
        bool minEnabled = false, maxEnabled = false;
        double minLength = 0.0, maxLength = 0.0;
        bool haveProps
            = readLimitProp(joint, "EnableLengthMin", "LengthMin", minEnabled, minLength)
            && readLimitProp(joint, "EnableLengthMax", "LengthMax", maxEnabled, maxLength);
        if (haveProps && (minEnabled || maxEnabled)) {
            double lo = minLength, hi = maxLength;
            if (minEnabled && maxEnabled && lo > hi) {
                double tmp = lo;
                lo = hi;
                hi = tmp;  // same normalisation as makeMbdAssembly
            }
            // Re-measure after any angle clamp: the rotation is about the
            // joint axis so it preserves the axial distance, but measuring
            // fresh costs nothing and stays correct if that ever changes.
            double current = getJointDistanceMm(joint);
            double target = current;
            if (minEnabled && current < lo - eps) {
                target = lo;
            }
            else if (maxEnabled && current > hi + eps) {
                target = hi;
            }
            if (target != current) {
                double delta = target - current;
                if (std::fabs(delta) > eps && translateJointMovingPart(assembly, joint, delta)) {
                    FC_WARN("Assembly: joint " << joint->getFullName() << " distance " << current
                            << " mm is outside the limits; clamped to " << target << " mm");
                    clamped = true;
                }
            }
        }
    }

    return clamped ? jointGroupIndex(assembly, joint) : -1;
}

// Assembly piece 7 (interference check, report-only): OCCT boolean-
// common over the solved solids. Report-only by design — it never
// blocks solve() and never moves parts, it only fills
// lastInterferences. One BOP per part pair (bbox-rejected first), so it
// runs on demand (checkInterference()) or from solve() only when the
// CheckInterference property is true (default false).

// Global shape of one leaf component, links resolved and the global
// placement applied — the same shape the Python `Shape` property
// returns. An empty shape when the component has no solid geometry.
PartApp::TopoShape getComponentShape(App::DocumentObject* obj)
{
    try {
        PartApp::TopoShape shape = PartApp::Feature::getTopoShape(
            obj,
            PartApp::ShapeOption::ResolveLink | PartApp::ShapeOption::Transform
        );
        if (shape.isNull() || shape.isEmpty()) {
            return PartApp::TopoShape();
        }
        return shape;
    }
    catch (...) {
        return PartApp::TopoShape();
    }
}

// Volume of the solid part of `shape`; 0 when it holds no solids (two
// solids merely touching share a face, not a volume).
double solidVolume(const TopoDS_Shape& shape)
{
    TopExp_Explorer xp(shape, TopAbs_SOLID);
    if (!xp.More()) {
        return 0.0;
    }
    GProp_GProps props;
    BRepGProp::VolumeProperties(shape, props);
    return props.Mass();
}

}  // namespace

// Assembly piece 5 (coupling joints in static solve). The MbD gear /
// rack-pinion / screw constraints are position-level in form (aG =
// orbitJ + ratio * orbitI - aConstant; aG = x + pitchRadius * thez -
// aConstant; aG = 2*pi*z - pitch * thez - aConstant) but solve()
// rebuilds the MbD system on every call, and postInput() re-anchors
// aConstant at the current pose — so the constraint is trivially
// satisfied and a static solve never moves the coupled part. Verified
// live: during a drag, where the MbD system persists across doDragStep,
// the same constraint DOES couple the gears. A solver-side fix
// (persisting aConstant across solve() calls) would still fail D6:
// PosIC Newton distributes the correction across both gears' free DoFs
// (measured drag split: a 30 deg drag becomes 15 deg / -15 deg), so
// gear1 would end at 15 deg, not 30 deg. This App-layer pass therefore
// enforces the ratio after setNewPlacements(), with the driving part's
// angle as truth: the coupled part is posed from the ratio and a fixed
// reference pose (the pose at the first solve where the joint appears —
// the same anchor semantics as the solver's aConstant). It runs before
// the piece-4 clamp pass, so limits still hold on a coupled part.
int AssemblyObject::applyCouplingJoint(
    const std::vector<App::DocumentObject*>& joints,
    App::DocumentObject* joint
)
{
    if (!joint) {
        return -1;
    }
    auto* suppressed = dynamic_cast<App::PropertyBool*>(joint->getPropertyByName("Suppressed"));
    if (suppressed && suppressed->getValue()) {
        return -1;
    }
    JointType type = getJointType(joint);
    bool isRotationFollower
        = type == JointType::Gears || type == JointType::Belt;
    if (!isRotationFollower && type != JointType::RackPinion && type != JointType::Screw) {
        return -1;
    }

    App::DocumentObject* part1 = getMovingPartFromRef(joint, "Reference1");
    App::DocumentObject* part2 = getMovingPartFromRef(joint, "Reference2");
    if (!part1 || !part2 || part1 == part2) {
        return -1;
    }

    // Driver / follower parts. Gears/Belt: Reference1 drives Reference2
    // (the MbD I -> J direction; simulation prescribes motion on the I
    // side). RackPinion/Screw: the rotating part (Revolute) drives the
    // sliding part (Slider), whichever reference each is on.
    App::DocumentObject* driverPart = nullptr;
    App::DocumentObject* followerPart = nullptr;
    if (isRotationFollower) {
        driverPart = part1;
        followerPart = part2;
    }
    else {
        bool rev1 = findControllingJoint(joints, part1, true) != nullptr;
        bool rev2 = findControllingJoint(joints, part2, true) != nullptr;
        bool sli1 = findControllingJoint(joints, part1, false) != nullptr;
        bool sli2 = findControllingJoint(joints, part2, false) != nullptr;
        if (rev1 && sli2) {
            driverPart = part1;
            followerPart = part2;
        }
        else if (rev2 && sli1) {
            driverPart = part2;
            followerPart = part1;
        }
        else {
            return -1;
        }
    }

    App::DocumentObject* driverJoint = findControllingJoint(joints, driverPart, true);
    App::DocumentObject* followerJoint
        = findControllingJoint(joints, followerPart, isRotationFollower);
    if (!driverJoint || !followerJoint) {
        return -1;
    }

    // A driven follower is owned by its driven position (pieces 3/4):
    // never move it here; the ratio is violated by explicit user choice,
    // and the piece-4 driven-error-wins rule is untouched.
    auto* followerDriven
        = dynamic_cast<App::PropertyBool*>(followerJoint->getPropertyByName("EnablePosition"));
    if (followerDriven && followerDriven->getValue()) {
        return -1;
    }

    // Ratio inputs — the same properties makeMbdAssembly uses for the
    // MbD joint. Sim-measured FreeCAD-side relations (driver angle via
    // getJointXYAngle, follower distance via getJointDistance):
    //   Gears:      dFollowerDeg = -(r1/r2) * dDriverDeg
    //   Belt:       dFollowerDeg = +(r1/r2) * dDriverDeg
    //   RackPinion: dFollowerMm  = +pitchRadius * dDriverRad
    //   Screw:      dFollowerMm  = -(pitch / 2pi) * dDriverRad
    double ratio = 0.0;  // follower deg per driver deg (Gears/Belt)
    double coeff = 0.0;  // follower mm per driver radian (RackPinion/Screw)
    if (isRotationFollower) {
        double r1 = getJointDistance(joint);
        double r2 = getJointDistance2(joint);
        if (std::fabs(r2) < 1e-12) {
            return -1;
        }
        ratio = r1 / r2;
        if (type == JointType::Gears) {
            ratio = -ratio;
        }
    }
    else if (type == JointType::RackPinion) {
        coeff = getJointDistance(joint);
    }
    else {  // Screw
        coeff = -getJointDistance(joint) / (2.0 * std::numbers::pi);
    }

    if (!std::isfinite(ratio) || !std::isfinite(coeff)) {
        return -1;
    }

    const double eps = 1e-7;
    double driverAngle = getJointAngleDeg(driverJoint);
    double followerVal = isRotationFollower ? getJointAngleDeg(followerJoint)
                                            : getJointDistanceMm(followerJoint);

    std::string key = joint->getNameInDocument();
    auto anchorIt = couplingAnchors.find(key);
    if (anchorIt == couplingAnchors.end()) {
        // First sight: record the current pose as the reference (phase).
        // No move — the ratio is defined against this pose.
        couplingAnchors.emplace(key, std::make_pair(driverAngle, followerVal));
        return -1;
    }
    double driverRef = anchorIt->second.first;
    double followerRef = anchorIt->second.second;
    // Wrapped driver delta: a single-step move past +-180 deg must read
    // as the short way round (same modulo-360 measurement limit as
    // pieces 3/4 — a pose is only defined mod 360 deg here).
    double dDriverDeg = std::remainder(driverAngle - driverRef, 360.0);
    double target = 0.0;
    if (isRotationFollower) {
        target = std::remainder(followerRef + ratio * dDriverDeg, 360.0);
    }
    else {
        target = followerRef + coeff * Base::toRadians(dDriverDeg);
    }

    // The coupled part's own limits still hold: clamp the target into
    // them here, so the pass never poses the follower out of limits and
    // the clamp pass below stays quiet (no per-recompute fight between
    // the two passes).
    bool targetClamped = false;
    if (isRotationFollower) {
        bool minEnabled = false, maxEnabled = false;
        double minAngle = 0.0, maxAngle = 0.0;
        if (readLimitProp(followerJoint, "EnableAngleMin", "AngleMin", minEnabled, minAngle)
            && readLimitProp(followerJoint, "EnableAngleMax", "AngleMax", maxEnabled, maxAngle)
            && (minEnabled || maxEnabled)) {
            double lo = minAngle, hi = maxAngle;
            if (minEnabled && maxEnabled && lo > hi) {
                std::swap(lo, hi);
            }
            double clampedTarget = target;
            if (minEnabled && clampedTarget < lo) {
                clampedTarget = lo;
            }
            else if (maxEnabled && clampedTarget > hi) {
                clampedTarget = hi;
            }
            targetClamped = clampedTarget != target;
            target = clampedTarget;
        }
    }
    else {
        bool minEnabled = false, maxEnabled = false;
        double minLength = 0.0, maxLength = 0.0;
        if (readLimitProp(followerJoint, "EnableLengthMin", "LengthMin", minEnabled, minLength)
            && readLimitProp(followerJoint, "EnableLengthMax", "LengthMax", maxEnabled, maxLength)
            && (minEnabled || maxEnabled)) {
            double lo = minLength, hi = maxLength;
            if (minEnabled && maxEnabled && lo > hi) {
                std::swap(lo, hi);
            }
            double clampedTarget = target;
            if (minEnabled && clampedTarget < lo) {
                clampedTarget = lo;
            }
            else if (maxEnabled && clampedTarget > hi) {
                clampedTarget = hi;
            }
            targetClamped = clampedTarget != target;
            target = clampedTarget;
        }
    }

    double delta = 0.0;
    if (isRotationFollower) {
        delta = std::remainder(target - followerVal, 360.0);
    }
    else {
        delta = target - followerVal;
    }
    if (std::fabs(delta) <= eps) {
        return -1;
    }
    bool moved = isRotationFollower ? rotateJointMovingPart(this, followerJoint, delta)
                                    : translateJointMovingPart(this, followerJoint, delta);
    if (!moved) {
        return -1;
    }
    FC_WARN("Assembly: coupling joint "
            << joint->getFullName() << " moved " << followerPart->getFullName() << " by "
            << delta << (isRotationFollower ? " deg" : " mm") << " (ratio"
            << (targetClamped ? ", clamped to follower limits" : "") << ")");
    return jointGroupIndex(this, joint);
}

void AssemblyObject::applyCouplingPass(const std::vector<App::DocumentObject*>& joints)
{
    // Drop anchors for joints that no longer exist (deleted / renamed
    // joints re-anchor at their current pose on first sight).
    if (auto* jointGroup = getJointGroup()) {
        std::vector<std::string> live;
        for (auto* obj : jointGroup->getObjects()) {
            if (obj) {
                live.push_back(obj->getNameInDocument());
            }
        }
        for (auto it = couplingAnchors.begin(); it != couplingAnchors.end();) {
            if (std::ranges::find(live, it->first) == live.end()) {
                it = couplingAnchors.erase(it);
            }
            else {
                ++it;
            }
        }
    }
    // Fixed-point loop so a chain (gear1 -> gear2 -> gear3) settles
    // regardless of JointGroup order; bounded — a coupling cycle (two
    // coupling joints constraining the same parts in a loop) is a
    // malformed assembly and must not spin the solve.
    for (int iter = 0; iter < 8; ++iter) {
        bool movedAny = false;
        for (auto* joint : joints) {
            int movedIndex = applyCouplingJoint(joints, joint);
            if (movedIndex >= 0) {
                if (std::ranges::find(lastCouplingMoves, movedIndex) == lastCouplingMoves.end()) {
                    lastCouplingMoves.push_back(movedIndex);
                }
                movedAny = true;
            }
        }
        if (!movedAny) {
            return;
        }
    }
    FC_WARN("Assembly: coupling pass did not settle after 8 iterations; "
            "check for a coupling cycle (two coupling joints constraining "
            "the same parts in a loop)");
}

std::vector<Assembly::Interference> AssemblyObject::checkInterference()
{
    lastInterferences.clear();

    // Leaf components of the assembly tree (piece-2 helper, recursing
    // into nested AssemblyObjects). A link leaf resolves through
    // getComponentShape to its linked object's shape, so a rigid
    // sub-assembly is checked as one compound against the other parts;
    // interferences inside the sub-assembly itself are that
    // sub-assembly's own check, not this one.
    std::vector<App::DocumentObject*> leaves;
    collectLeafComponents(Group.getValues(), leaves);

    // Shapes once, pairs after: one BOP per pair, bbox-rejected first.
    std::vector<PartApp::TopoShape> shapes;
    std::vector<Base::BoundBox3d> boxes;
    for (auto* leaf : leaves) {
        PartApp::TopoShape shape = getComponentShape(leaf);
        shapes.push_back(shape);
        boxes.push_back(shape.isNull() ? Base::BoundBox3d() : shape.getBoundBox());
    }
    for (size_t i = 0; i < leaves.size(); ++i) {
        if (shapes[i].isNull()) {
            continue;
        }
        for (size_t j = i + 1; j < leaves.size(); ++j) {
            if (shapes[j].isNull() || !boxes[i].Intersect(boxes[j])) {
                continue;
            }
            double volume = 0.0;
            try {
                TopoDS_Shape overlap = shapes[i].common(shapes[j].getShape());
                volume = solidVolume(overlap);
            }
            catch (const Standard_Failure& e) {
                FC_WARN("Assembly: interference check skipped pair "
                        << leaves[i]->getFullName() << " / "
                        << leaves[j]->getFullName() << ": " << e.GetMessageString());
                continue;
            }
            catch (...) {
                FC_WARN("Assembly: interference check skipped pair "
                        << leaves[i]->getFullName() << " / "
                        << leaves[j]->getFullName() << ": unknown error");
                continue;
            }
            // 1e-7 mm^3 floor: a genuine overlap is orders of magnitude
            // larger; touching faces share no volume.
            if (volume > 1e-7) {
                lastInterferences.push_back({leaves[i], leaves[j], volume});
                FC_WARN("Assembly: interference: "
                        << leaves[i]->getFullName() << " overlaps "
                        << leaves[j]->getFullName() << " by " << volume << " mm^3");
            }
        }
    }
    return lastInterferences;
}

int AssemblyObject::solve(bool enableRedo)
{
    // updateSolveStatus() solves on demand; suppress that while a solve is running.
    Base::StateLocker lock(solveInProgress);

    // Assembly piece 2: the MbD solver never writes the last* diagnostics
    // back (redundancy / conflict state stays inside the solver), so the
    // fields are reset here and only the ones this layer can know are set:
    // lastSolverStatus tracks this solve's return code, and
    // lastHasMalformedConstraints / lastMalformedConstraints record the
    // -5 (malformed) exits. getLastDoF() stays the 6 * components upper
    // bound set above, NOT the residual DoF after constraining; the
    // conflict / redundancy flags stay false until the solver reports
    // them. See Assembly-Piece2-Results.md.
    lastHasConflict = false;
    lastHasRedundancies = false;
    lastHasPartialRedundancies = false;
    lastHasMalformedConstraints = false;
    lastSolverStatus = 0;
    lastConflictingJoints.clear();
    lastRedundantJoints.clear();
    lastPartialRedundantJoints.clear();
    lastMalformedJoints.clear();
    lastMalformedConstraints.clear();
    lastLimitClamps.clear();
    lastCouplingMoves.clear();
    lastInterferences.clear();

    ensureIdentityPlacements();

    syncGroundedJoints();

    mbdAssembly = makeMbdAssembly();
    objectPartMap.clear();
    rebuildRigidClusters();
    syncActiveRigidGroupPlacements();
    motions.clear();

    auto groundedObjs = fixGroundedParts();
    if (groundedObjs.empty()) {
        // If no part fixed we can't solve.
        lastSolverStatus = -6;
        return -6;
    }

    std::vector<App::DocumentObject*> joints = getJoints();

    // Assembly piece 1 (Approach B): a joint whose reference cannot be
    // resolved is filtered out by getJoints() above (isError joints and
    // joints with no moving part are dropped) and by
    // removeUnconnectedJoints() below, so solve() used to return 0 for a
    // dead joint. Fail loud: any joint in the JointGroup that is in error,
    // or whose Reference subnames carry a '?' missing marker, makes the
    // solve malformed (-5). Joints without Reference properties
    // (GroundedJoint) and suppressed joints are skipped.
    if (auto* jointGroup = getJointGroup()) {
        int jointIndex = -1;
        for (auto* joint : jointGroup->getObjects()) {
            ++jointIndex;
            if (!joint) {
                continue;
            }
            auto* ref1Prop = dynamic_cast<App::PropertyXLink*>(
                joint->getPropertyByName("Reference1"));
            if (!ref1Prop) {
                continue;
            }
            auto* suppressed
                = dynamic_cast<App::PropertyBool*>(joint->getPropertyByName("Suppressed"));
            if (suppressed && suppressed->getValue()) {
                continue;
            }
            if (joint->isError()) {
                FC_ERR("Solve failed: joint " << joint->getFullName()
                                               << " is in error (broken reference)");
                lastHasMalformedConstraints = true;
                lastMalformedConstraints.push_back(jointIndex);
                lastSolverStatus = -5;
                return -5;
            }
            for (const char* propName : {"Reference1", "Reference2"}) {
                auto* prop = dynamic_cast<App::PropertyXLink*>(
                    joint->getPropertyByName(propName));
                if (!prop) {
                    continue;
                }
                for (auto& sub : prop->getSubValues()) {
                    if (sub.find('?') != std::string::npos) {
                        FC_ERR("Solve failed: joint " << joint->getFullName() << " has missing "
                                                      << "element reference " << propName << " "
                                                      << sub);
                        lastHasMalformedConstraints = true;
                        lastMalformedConstraints.push_back(jointIndex);
                        lastSolverStatus = -5;
                        return -5;
                    }
                }
            }
        }
    }

    // Assembly piece 4 (driven-position precedence): a driven position
    // outside the enabled limits is an error, never a silent clamp
    // (piece 3). The recompute path already fails this way — Joint.execute
    // raises, the joint goes into error, and the piece-1 check above
    // returns -5 — but a direct solve() call skips Joint.execute, so the
    // same validation runs here before any solving or clamping: a driven
    // value outside the limits makes the solve malformed (-5) and the
    // clamp pass below never touches that joint's pose. Driven error wins
    // over clamp.
    if (auto* jointGroup = getJointGroup()) {
        int jointIndex = -1;
        for (auto* joint : jointGroup->getObjects()) {
            ++jointIndex;
            if (!joint) {
                continue;
            }
            auto* positionEnabled
                = dynamic_cast<App::PropertyBool*>(joint->getPropertyByName("EnablePosition"));
            if (!positionEnabled || !positionEnabled->getValue()) {
                continue;
            }
            auto* suppressed
                = dynamic_cast<App::PropertyBool*>(joint->getPropertyByName("Suppressed"));
            if (suppressed && suppressed->getValue()) {
                continue;
            }
            JointType jointType = getJointType(joint);
            bool useAngle = jointType == JointType::Revolute
                || jointType == JointType::Cylindrical;
            bool useLength = jointType == JointType::Slider
                || jointType == JointType::Cylindrical;
            if (useAngle) {
                auto* target = dynamic_cast<App::PropertyFloat*>(
                    joint->getPropertyByName("PositionAngle"));
                auto* minEnabled = dynamic_cast<App::PropertyBool*>(
                    joint->getPropertyByName("EnableAngleMin"));
                auto* maxEnabled = dynamic_cast<App::PropertyBool*>(
                    joint->getPropertyByName("EnableAngleMax"));
                auto* minVal = dynamic_cast<App::PropertyFloat*>(
                    joint->getPropertyByName("AngleMin"));
                auto* maxVal = dynamic_cast<App::PropertyFloat*>(
                    joint->getPropertyByName("AngleMax"));
                if (target && minEnabled && maxEnabled && minVal && maxVal
                    && ((minEnabled->getValue() && target->getValue() < minVal->getValue())
                        || (maxEnabled->getValue() && target->getValue() > maxVal->getValue()))) {
                    FC_ERR("Solve failed: joint " << joint->getFullName()
                           << " driven PositionAngle " << target->getValue()
                           << " deg is outside the enabled angle limits");
                    lastHasMalformedConstraints = true;
                    lastMalformedConstraints.push_back(jointIndex);
                    lastSolverStatus = -5;
                    return -5;
                }
            }
            if (useLength) {
                auto* target = dynamic_cast<App::PropertyFloat*>(
                    joint->getPropertyByName("PositionLength"));
                auto* minEnabled = dynamic_cast<App::PropertyBool*>(
                    joint->getPropertyByName("EnableLengthMin"));
                auto* maxEnabled = dynamic_cast<App::PropertyBool*>(
                    joint->getPropertyByName("EnableLengthMax"));
                auto* minVal = dynamic_cast<App::PropertyFloat*>(
                    joint->getPropertyByName("LengthMin"));
                auto* maxVal = dynamic_cast<App::PropertyFloat*>(
                    joint->getPropertyByName("LengthMax"));
                if (target && minEnabled && maxEnabled && minVal && maxVal
                    && ((minEnabled->getValue() && target->getValue() < minVal->getValue())
                        || (maxEnabled->getValue() && target->getValue() > maxVal->getValue()))) {
                    FC_ERR("Solve failed: joint " << joint->getFullName()
                           << " driven PositionLength " << target->getValue()
                           << " mm is outside the enabled length limits");
                    lastHasMalformedConstraints = true;
                    lastMalformedConstraints.push_back(jointIndex);
                    lastSolverStatus = -5;
                    return -5;
                }
            }
        }
    }

    // Assembly piece 2: joints dropped by removeUnconnectedJoints() used
    // to vanish silently and solve() still returned 0. A dropped coupling
    // joint (Gears / Belt / RackPinion / Screw) means the joint can never
    // act: coupling joints are not connecting joints, so on their own they
    // constrain nothing. A dropped connecting joint whose parts are both
    // local means the jointed parts form an island with no path to ground.
    // Both are malformed assemblies (-5). Cross-assembly joints are
    // skipped here: the outer solve judges them, not a sub-assembly's own
    // solve() (its other side lives outside it).
    std::vector<App::DocumentObject*> jointsBefore = joints;
    removeUnconnectedJoints(joints, groundedObjs);
    for (auto* dropped : jointsBefore) {
        if (std::ranges::find(joints, dropped) != joints.end()) {
            continue;
        }
        auto* part1 = getMovingPartFromRef(dropped, "Reference1");
        auto* part2 = getMovingPartFromRef(dropped, "Reference2");
        if (!part1 || !part2 || !isLocalComponent(this, part1)
            || !isLocalComponent(this, part2)) {
            continue;
        }
        if (!isJointTypeConnecting(dropped)) {
            FC_ERR("Solve failed: coupling joint " << dropped->getFullName()
                   << " is not connected to ground through a connecting joint;"
                   << " a coupling joint (Gears, Belt, RackPinion, Screw) cannot"
                   << " constrain parts on its own");
        }
        else {
            FC_ERR("Solve failed: joint " << dropped->getFullName()
                   << " connects parts that are not connected to ground;"
                   << " the jointed parts form an unconnected island");
        }
        lastHasMalformedConstraints = true;
        lastMalformedConstraints.push_back(jointGroupIndex(this, dropped));
        lastSolverStatus = -5;
        return -5;
    }

    // Assembly piece 2: a component with no joint at all (and not
    // grounded) is ignored by the solver, so a solve that leaves one
    // untouched must not report success. This is deliberately narrower
    // than "under-constrained": a jointed part with a free DoF (e.g. the
    // pin on a Revolute hinge) still solves rc 0. Accounted-ness is judged
    // over the whole assembly tree (grounded or jointed anywhere in it,
    // including inside nested sub-assemblies), since the outer joint list
    // alone does not see a nested sub-assembly's joints. A plain App::Link
    // copy (e.g. a BOM instance) is judged by its linked object, so a link
    // of a jointed part is not a free part.
    {
        std::vector<App::DocumentObject*> components;
        collectLeafComponents(Group.getValues(), components);
        std::vector<App::DocumentObject*> accountedParts;
        collectAccountedParts(this, accountedParts);
        for (auto* comp : components) {
            App::DocumentObject* judged = comp;
            if (auto* link = freecad_cast<App::Link*>(comp)) {
                if (auto* linked = link->getLinkedObject()) {
                    judged = linked;
                }
            }
            if (std::ranges::find(accountedParts, comp) != accountedParts.end()
                || std::ranges::find(accountedParts, judged) != accountedParts.end()) {
                continue;
            }
            FC_ERR("Solve failed: part " << comp->getFullName()
                   << " is not grounded and has no joint connecting it to ground;"
                   << " free-floating parts are ignored by the solver");
            lastHasMalformedConstraints = true;
            lastSolverStatus = -5;
            return -5;
        }
    }

    // Assembly piece 6: a joint that builds no MbD joint (a Tangent joint
    // on an unsupported element pair, a Screw with no Slider on the pair,
    // ...) must not vanish silently. It is malformed (-5), before
    // runPreDrag moves anything.
    for (auto* failedJoint : jointParts(joints)) {
        FC_ERR("Solve failed: joint " << failedJoint->getFullName()
               << " builds no solver joint for its element pair;"
               << " the joint type does not support these elements");
        lastHasMalformedConstraints = true;
        lastMalformedConstraints.push_back(jointGroupIndex(this, failedJoint));
        lastSolverStatus = -5;
        return -5;
    }

    if (enableRedo) {
        savePlacementsForUndo();
    }

    try {
        mbdAssembly->runPreDrag();
        lastSolverStatus = 0;
    }
    catch (const std::exception& e) {
        FC_ERR("Solve failed: " << e.what());
        lastSolverStatus = -1;
        updateSolveStatus();
        return -1;
    }
    catch (...) {
        FC_ERR("Solve failed: unhandled exception");
        lastSolverStatus = -1;
        updateSolveStatus();
        return -1;
    }

    setNewPlacements();
    updateRigidPlacementCache();

    // Assembly piece 5: coupling joints in static solve. The ratio pass
    // poses each coupled part from its driving part's angle and the
    // joint's fixed reference pose (see applyCouplingPass). It runs
    // before the clamp pass so a coupled pose outside the follower's
    // limits is still clamped by piece 4.
    applyCouplingPass(joints);

    // Assembly piece 4: limits enforced by solve. The solver enforces
    // limits only while dragging (a LimitIJ starts inactive and only the
    // drag-step solver activates violated limits), so a static solve
    // leaves a joint outside its limits untouched. Clamp any solved joint
    // back inside its enabled limits and report it; the clamped state is
    // stable across recompute because the solver preserves the posed
    // angle/distance of a free DoF.
    for (auto* joint : joints) {
        int clampedIndex = clampJointToLimits(this, joint);
        if (clampedIndex >= 0) {
            lastLimitClamps.push_back(clampedIndex);
        }
    }

    // Assembly piece 7: interference check, report-only, opt-in. Runs
    // only when the CheckInterference property is true (default false);
    // never blocks the solve and never moves parts.
    if (CheckInterference.getValue()) {
        checkInterference();
    }

    redrawJointPlacements(joints);

    updateSolveStatus();

    return 0;
}

void AssemblyObject::updateSolveStatus()
{
    lastRedundantJoints.clear();
    lastHasRedundancies = false;

    int numberOfSolverBodies = numberOfComponents();
    if (!objectPartMap.empty()) {
        std::unordered_set<MbD::ASMTPart*> uniqueParts;
        for (const auto& entry : objectPartMap) {
            if (entry.second.part) {
                uniqueParts.insert(entry.second.part.get());
            }
        }

        const int bundledParts = static_cast<int>(objectPartMap.size() - uniqueParts.size());
        numberOfSolverBodies -= bundledParts;
    }

    // +1 because the assembly origin is also represented by a solver body.
    lastDoF = (1 + numberOfSolverBodies) * 6;

    // Solve on demand when queried before the system is solved, but not from within
    // a solve: solve() calls this, so a failed solve would recurse indefinitely.
    if (!solveInProgress && (!mbdAssembly || !mbdAssembly->mbdSystem)) {
        solve();
    }

    if (!mbdAssembly || !mbdAssembly->mbdSystem) {
        return;
    }

    // Helper lambda to clean up the joint name from the solver
    auto cleanJointName = [](const std::string& rawName) -> std::string {
        // rawName is like : /OndselAssembly/ground_moves#Joint001
        size_t hashPos = rawName.find_last_of('#');
        if (hashPos != std::string::npos) {
            // Return the substring after the '#'
            return rawName.substr(hashPos + 1);
        }
        return rawName;
    };


    // Iterate through all joints and motions in the MBD system
    mbdAssembly->mbdSystem->jointsMotionsDo([&](std::shared_ptr<MbD::Joint> jm) {
        if (!jm) {
            return;
        }
        // Base::Console().warning("jm->name {}\n", jm->name);
        bool isJointRedundant = false;

        jm->constraintsDo([&](std::shared_ptr<MbD::Constraint> con) {
            if (!con) {
                return;
            }

            std::string spec = con->constraintSpec();
            // A constraint is redundant if its spec starts with "Redundant"
            if (spec.rfind("Redundant", 0) == 0) {
                isJointRedundant = true;
            }
            // Base::Console().warning("    - {}\n", spec);
            --lastDoF;
        });

        const std::string fullName = cleanJointName(jm->name);
        App::DocumentObject* docObj = getDocument()->getObject(fullName.c_str());

        // We only care about objects that are actual joints in the FreeCAD document.
        // This effectively filters out the grounding joints, which are named after parts.
        if (!docObj || !docObj->getPropertyByName("Reference1")) {
            return;
        }

        if (isJointRedundant) {
            // Check if this joint is already in the list to avoid duplicates
            std::string objName = docObj->getNameInDocument();
            if (std::find(lastRedundantJoints.begin(), lastRedundantJoints.end(), objName)
                == lastRedundantJoints.end()) {
                lastRedundantJoints.push_back(objName);
            }
        }
    });

    // Update the summary boolean flag
    if (!lastRedundantJoints.empty()) {
        lastHasRedundancies = true;
    }

    signalSolverUpdate();
}

int AssemblyObject::generateSimulation(App::DocumentObject* sim)
{
    mbdAssembly = makeMbdAssembly();
    objectPartMap.clear();

    motions = getMotionsFromSimulation(sim);

    auto groundedObjs = fixGroundedParts();
    if (groundedObjs.empty()) {
        // If no part fixed we can't solve.
        return -6;
    }

    std::vector<App::DocumentObject*> joints = getJoints();

    removeUnconnectedJoints(joints, groundedObjs);

    jointParts(joints);

    create_mbdSimulationParameters(sim);

    try {
        mbdAssembly->runKINEMATIC();
    }
    catch (...) {
        Base::Console().error("Generation of simulation failed\n");
        motions.clear();
        return -1;
    }

    motions.clear();

    return 0;
}

std::vector<App::DocumentObject*> AssemblyObject::getMotionsFromSimulation(App::DocumentObject* sim)
{
    if (!sim) {
        return {};
    }

    auto* prop = dynamic_cast<App::PropertyLinkList*>(sim->getPropertyByName("Group"));
    if (!prop) {
        return {};
    }

    return prop->getValue();
}

int Assembly::AssemblyObject::updateForFrame(size_t index)
{
    if (!mbdAssembly) {
        return -1;
    }

    auto nfrms = mbdAssembly->numberOfFrames();
    if (index >= nfrms) {
        return -1;
    }

    mbdAssembly->updateForFrame(index);
    setNewPlacements();
    auto jointDocs = getJoints();
    redrawJointPlacements(jointDocs);
    return 0;
}

size_t Assembly::AssemblyObject::numberOfFrames()
{
    return mbdAssembly->numberOfFrames();
}

bool AssemblyObject::requiresRigidSolveForMove(const std::vector<App::DocumentObject*>& movedParts)
{
    rebuildRigidClusters();

    return std::ranges::any_of(movedParts, [&](App::DocumentObject* part) {
        return getRigidRepresentative(part) != nullptr;
    });
}

void AssemblyObject::preDrag(std::vector<App::DocumentObject*> dragParts)
{
    bundleFixed = true;
    bool hasUnconnectedDragPart = std::ranges::any_of(dragParts, [this](App::DocumentObject* part) {
        return part && !isPartConnected(part);
    });

    if (hasUnconnectedDragPart) {
        prepareMbdForIslandDrag(dragParts);
    }
    else {
        solve();
    }
    bundleFixed = false;

    draggedParts.clear();

    for (auto part : dragParts) {
        const bool isRigidClustered = getRigidRepresentative(part) != nullptr;

        // make sure no duplicate
        if (std::ranges::find(draggedParts, part) != draggedParts.end()) {
            continue;
        }

        // - Free-floating parts should not be added since they are ignored by the solver.
        // During ungrounded island dragging, prepareMbdForIslandDrag seeds the MBD system from
        // the dragged parts, so objectPartMap is the source of truth instead.
        // - Active rigid-cluster members are solver-connected through the shared MbD part.
        if (!isPartConnected(part) && (!objectPartMap.contains(part) || !isRigidClustered)) {
            continue;
        }

        // Rigid-cluster members stay draggable because they share one MbD part.
        if (isRigidClustered) {
            draggedParts.push_back(part);
        }

        Base::Placement plc;
        for (auto& pair : objectPartMap) {
            App::DocumentObject* parti = pair.first;
            if (parti != part) {
                continue;
            }
            plc = pair.second.offsetPlc;
        }
        if (!plc.isIdentity()) {
            // If not identity, then it's a bundled object. Some bundled objects may
            // have identity placement if they have the same position as the main object of
            // the bundle. But they're not going to be a problem.
            continue;
        }

        draggedParts.push_back(part);
    }
}

void AssemblyObject::prepareMbdForIslandDrag(std::vector<App::DocumentObject*> dragParts)
{
    ensureIdentityPlacements();
    syncGroundedJoints();

    mbdAssembly = makeMbdAssembly();
    objectPartMap.clear();
    motions.clear();

    auto seededParts = fixGroundedParts();
    for (auto* part : dragParts) {
        if (part) {
            seededParts.insert(part);
        }
    }

    std::vector<App::DocumentObject*> joints = getJoints();
    removeUnconnectedJoints(joints, seededParts);
    if (joints.empty()) {
        objectPartMap.clear();
        mbdAssembly.reset();
        return;
    }

    jointParts(joints);

    try {
        mbdAssembly->runPreDrag();
    }
    catch (const std::exception& e) {
        FC_ERR("Drag setup failed: " << e.what());
        objectPartMap.clear();
        mbdAssembly.reset();
        return;
    }
    catch (...) {
        FC_ERR("Drag setup failed: unhandled exception");
        objectPartMap.clear();
        mbdAssembly.reset();
        return;
    }
}

void AssemblyObject::doDragStep()
{
    if (!mbdAssembly || draggedParts.empty()) {
        return;
    }

    try {
        std::vector<std::shared_ptr<MbD::ASMTPart>> dragMbdParts;
        std::unordered_set<ASMTPart*> seenMbdParts;

        for (auto& part : draggedParts) {
            if (!part) {
                continue;
            }

            auto mbdPart = getMbDPart(part);
            if (!mbdPart) {
                continue;
            }

            if (!seenMbdParts.insert(mbdPart.get()).second) {
                continue;
            }

            dragMbdParts.push_back(mbdPart);

            Base::Placement plc = getPlacementFromProp(part, "Placement");
            if (auto it = objectPartMap.find(part);
                it != objectPartMap.end() && !it->second.offsetPlc.isIdentity()) {
                plc = plc * it->second.offsetPlc.inverse();
            }
            Base::Vector3d pos = plc.getPosition();
            mbdPart->updateMbDFromPosition3D(
                std::make_shared<FullColumn<double>>(ListD {pos.x, pos.y, pos.z})
            );

            Base::Rotation rot = plc.getRotation();
            Base::Matrix4D mat;
            rot.getValue(mat);
            Base::Vector3d r0 = mat.getRow(0);
            Base::Vector3d r1 = mat.getRow(1);
            Base::Vector3d r2 = mat.getRow(2);
            mbdPart->updateMbDFromRotationMatrix(r0.x, r0.y, r0.z, r1.x, r1.y, r1.z, r2.x, r2.y, r2.z);
        }

        // Timing mbdAssembly->runDragStep()
        auto dragPartsVec = std::make_shared<std::vector<std::shared_ptr<ASMTPart>>>(dragMbdParts);
        mbdAssembly->runDragStep(dragPartsVec);

        // Timing the validation and placement setting
        if (validateNewPlacements()) {
            setNewPlacements();
            updateRigidPlacementCache();

            auto joints = getJoints();
            for (auto* joint : joints) {
                if (joint->Visibility.getValue()) {
                    // redraw only the moving joint as its quite slow as its python code.
                    redrawJointPlacement(joint);
                }
            }
        }
    }
    catch (...) {
        // We do nothing if a solve step fails.
    }
}

Base::Placement AssemblyObject::getMbdPlacement(std::shared_ptr<ASMTPart> mbdPart)
{
    if (!mbdPart) {
        return Base::Placement();
    }

    double x, y, z;
    mbdPart->getPosition3D(x, y, z);
    Base::Vector3d pos = Base::Vector3d(x, y, z);

    double q0, q1, q2, q3;
    mbdPart->getQuarternions(q3, q0, q1, q2);
    Base::Rotation rot = Base::Rotation(q0, q1, q2, q3);

    return Base::Placement(pos, rot);
}

bool AssemblyObject::validateNewPlacements()
{
    // First we check if a grounded object has moved. It can happen that they flip.
    auto groundedParts = getGroundedParts();
    for (auto* obj : groundedParts) {
        auto* propPlacement = obj->getPlacementProperty();
        if (propPlacement) {
            Base::Placement oldPlc = propPlacement->getValue();

            auto it = objectPartMap.find(obj);
            if (it != objectPartMap.end()) {
                std::shared_ptr<MbD::ASMTPart> mbdPart = it->second.part;
                Base::Placement newPlacement = getMbdPlacement(mbdPart);
                if (!it->second.offsetPlc.isIdentity()) {
                    newPlacement = newPlacement * it->second.offsetPlc;
                }

                if (!oldPlc.isSame(newPlacement, Precision::Confusion())) {
                    Base::Console().warning(
                        "Assembly : Ignoring bad solve, a grounded object ({}) moved.\n",
                        obj->getFullLabel()
                    );
                    return false;
                }
            }
        }
    }

    // TODO: We could do further tests
    // For example check if the joints connectors are correctly aligned.
    return true;
}

void AssemblyObject::postDrag()
{
    if (!mbdAssembly) {
        return;
    }

    mbdAssembly->runPostDrag();  // Do this after last drag
    purgeTouched();
}

void AssemblyObject::savePlacementsForUndo()
{
    previousPositions.clear();

    for (auto& pair : objectPartMap) {
        App::DocumentObject* obj = pair.first;
        if (!obj) {
            continue;
        }

        std::pair<App::DocumentObject*, Base::Placement> savePair;
        savePair.first = obj;

        // Check if the object has a "Placement" property
        auto* propPlc = obj->getPlacementProperty();
        if (!propPlc) {
            continue;
        }
        savePair.second = propPlc->getValue();

        previousPositions.push_back(savePair);
    }
}

void AssemblyObject::undoSolve()
{
    if (previousPositions.size() == 0) {
        return;
    }

    for (auto& pair : previousPositions) {
        App::DocumentObject* obj = pair.first;
        if (!obj) {
            continue;
        }

        // Check if the object has a "Placement" property
        auto* propPlacement = obj->getPlacementProperty();
        if (!propPlacement) {
            continue;
        }

        propPlacement->setValue(pair.second);
    }
    previousPositions.clear();

    // update joint placements:
    getJoints();
}

void AssemblyObject::clearUndo()
{
    previousPositions.clear();
}

void AssemblyObject::exportAsASMT(std::string fileName)
{
    mbdAssembly = makeMbdAssembly();
    objectPartMap.clear();
    rebuildRigidClusters();
    fixGroundedParts();

    std::vector<App::DocumentObject*> joints = getJoints();

    jointParts(joints);

    mbdAssembly->outputFile(fileName);
}

void AssemblyObject::rebuildRigidClusters()
{
    rigidRepByPart.clear();
    rigidMembersByRep.clear();

    std::unordered_map<App::DocumentObject*, App::DocumentObject*> parent;

    auto findRoot = [&](App::DocumentObject* node, auto& self) -> App::DocumentObject* {
        auto [it, inserted] = parent.emplace(node, node);
        if (inserted || it->second == node) {
            return it->second;
        }

        it->second = self(it->second, self);
        return it->second;
    };

    auto unite = [&](App::DocumentObject* a, App::DocumentObject* b) {
        if (!a || !b) {
            return;
        }

        auto* const rootA = findRoot(a, findRoot);
        auto* const rootB = findRoot(b, findRoot);

        if (rootA != rootB) {
            parent[rootB] = rootA;
        }
    };

    for (auto* const rigidGroup : getRigidGroups()) {
        if (!rigidGroup) {
            continue;
        }

        auto* const prop = dynamic_cast<App::PropertyLinkList*>(
            rigidGroup->getPropertyByName("ObjectsToRigidGroup")
        );
        if (!prop) {
            continue;
        }

        const auto members = prop->getValues();
        if (members.size() < 2) {
            continue;
        }

        auto* const first = members.front();
        for (auto* const member : members | std::views::drop(1)) {
            unite(first, member);
        }
    }

    std::unordered_map<App::DocumentObject*, std::vector<App::DocumentObject*>> clusters;

    for (const auto& [node, _] : parent) {
        boost::ignore_unused(_);
        const auto root = findRoot(node, findRoot);
        clusters[root].push_back(node);
    }

    for (auto& [_, members] : clusters) {
        boost::ignore_unused(_);

        if (members.size() < 2) {
            continue;
        }

        const auto repIt = std::ranges::min_element(members, {}, [](App::DocumentObject* obj) {
            return obj ? std::string(obj->getNameInDocument()) : std::string();
        });

        if (repIt == members.end() || !*repIt) {
            continue;
        }

        auto* const rep = *repIt;

        for (auto* const member : members) {
            rigidRepByPart[member] = rep;
        }

        rigidMembersByRep[rep] = std::move(members);
    }
}

App::DocumentObject* AssemblyObject::getRigidRepresentative(App::DocumentObject* part) const
{
    if (!part) {
        return nullptr;
    }

    if (auto it = rigidRepByPart.find(part); it != rigidRepByPart.end()) {
        return it->second;
    }

    return nullptr;
}

const std::vector<App::DocumentObject*>* AssemblyObject::getRigidMembers(App::DocumentObject* part) const
{
    if (auto* rep = getRigidRepresentative(part); rep) {
        if (auto it = rigidMembersByRep.find(rep); it != rigidMembersByRep.end()) {
            return &it->second;
        }
    }

    return nullptr;
}

void AssemblyObject::syncActiveRigidGroupPlacements()
{
    for (const auto& [rep, members] : rigidMembersByRep) {
        if (!rep || members.size() < 2) {
            continue;
        }

        bool hasCompleteCache = true;
        std::vector<App::DocumentObject*> movedMembers;

        for (auto* member : members) {
            if (!member) {
                hasCompleteCache = false;
                break;
            }

            auto cacheIt = rigidPlacementCache.find(member);
            if (cacheIt == rigidPlacementCache.end()) {
                hasCompleteCache = false;
                break;
            }

            Base::Placement currentPlc = getPlacementFromProp(member, "Placement");
            if (!cacheIt->second.isSame(currentPlc)) {
                movedMembers.push_back(member);
            }
        }

        if (!hasCompleteCache) {
            for (auto* member : members) {
                if (!member) {
                    continue;
                }
                rigidPlacementCache[member] = getPlacementFromProp(member, "Placement");
            }
            continue;
        }

        if (movedMembers.empty()) {
            continue;
        }

        App::DocumentObject* driver = movedMembers.front();
        const Base::Placement oldDriverPlc = rigidPlacementCache.at(driver);
        const Base::Placement newDriverPlc = getPlacementFromProp(driver, "Placement");
        const Base::Placement delta = newDriverPlc * oldDriverPlc.inverse();

        for (auto* member : members) {
            if (!member || member == driver) {
                continue;
            }

            if (auto cacheIt = rigidPlacementCache.find(member);
                cacheIt != rigidPlacementCache.end()) {
                Base::Placement targetPlc = delta * cacheIt->second;
                auto* propPlacement = member->getPlacementProperty();
                if (propPlacement && !propPlacement->getValue().isSame(targetPlc)) {
                    propPlacement->setValue(targetPlc);
                    member->purgeTouched();
                }
            }
        }

        for (auto* member : members) {
            if (!member) {
                continue;
            }
            rigidPlacementCache[member] = getPlacementFromProp(member, "Placement");
        }
    }
}

void AssemblyObject::updateRigidPlacementCache()
{
    std::unordered_set<App::DocumentObject*> activeMembers;

    for (const auto& [rep, members] : rigidMembersByRep) {
        boost::ignore_unused(rep);
        for (auto* member : members) {
            if (!member) {
                continue;
            }
            activeMembers.insert(member);
            rigidPlacementCache[member] = getPlacementFromProp(member, "Placement");
        }
    }

    std::erase_if(rigidPlacementCache, [&](const auto& entry) {
        return !activeMembers.contains(entry.first);
    });
}

namespace
{
// A singular solve can return NaN or infinite placements. NaN coordinates defeat
// the bounding-box rejection in SoRayPickAction, so writing one into the document
// makes every ray pick hit everything; reject them at the solver/document boundary.
bool isFinitePlacement(const Base::Placement& plc)
{
    const Base::Vector3d& pos = plc.getPosition();
    double q0 {};
    double q1 {};
    double q2 {};
    double q3 {};
    plc.getRotation().getValue(q0, q1, q2, q3);
    return std::isfinite(pos.x) && std::isfinite(pos.y) && std::isfinite(pos.z) && std::isfinite(q0)
        && std::isfinite(q1) && std::isfinite(q2) && std::isfinite(q3);
}
}  // namespace

void AssemblyObject::setNewPlacements()
{
    for (auto& pair : objectPartMap) {
        App::DocumentObject* obj = pair.first;
        std::shared_ptr<ASMTPart> mbdPart = pair.second.part;

        if (!obj || !mbdPart) {
            continue;
        }

        // Check if the object has a "Placement" property
        auto* propPlacement = obj->getPlacementProperty();
        if (!propPlacement) {
            continue;
        }


        Base::Placement newPlacement = getMbdPlacement(mbdPart);
        if (!pair.second.offsetPlc.isIdentity()) {
            newPlacement = newPlacement * pair.second.offsetPlc;
        }
        if (!isFinitePlacement(newPlacement)) {
            Base::Console().warning(
                "Assembly: solver returned a non-finite placement for '{}'; keeping its "
                "previous position.\n",
                obj->getFullName()
            );
            continue;
        }
        if (!propPlacement->getValue().isSame(newPlacement)) {
            propPlacement->setValue(newPlacement);
            obj->purgeTouched();
        }
    }
}

void AssemblyObject::redrawJointPlacements(std::vector<App::DocumentObject*> joints)
{
    // Notify the joint objects that the transform of the coin object changed.
    for (auto* joint : joints) {
        if (!joint) {
            continue;
        }
        redrawJointPlacement(joint);
    }
}

void AssemblyObject::redrawJointPlacement(App::DocumentObject* joint)
{
    if (!joint) {
        return;
    }

    Base::PyGILStateLocker lock;

    try {
        auto* proxy = dynamic_cast<App::PropertyPythonObject*>(joint->getPropertyByName("Proxy"));

        if (!proxy) {
            return;
        }

        Py::Object jointPy = proxy->getValue();

        if (!jointPy.hasAttr("redrawJointPlacements")) {
            return;
        }

        Py::Object attr = jointPy.getAttr("redrawJointPlacements");
        if (attr.ptr() && attr.isCallable()) {
            Py::Tuple args(1);
            args.setItem(0, Py::asObject(joint->getPyObject()));
            Py::Callable(attr).apply(args);
        }
    }
    catch (Py::Exception&) {
        // Callers run inside Qt event handlers, which cannot propagate C++ exceptions
        // out of the joint's Python callback. Report the error and keep redrawing the
        // remaining joints.
        Base::PyException e;
        e.reportException();
    }
}

std::shared_ptr<ASMTAssembly> AssemblyObject::makeMbdAssembly()
{
    auto assembly = CREATE<ASMTAssembly>::With();
    assembly->externalSystem->freecadAssemblyObject = this;
    assembly->setName("OndselAssembly");

    ParameterGrp::handle hPgr = App::GetApplication().GetParameterGroupByPath(
        "User parameter:BaseApp/Preferences/Mod/Assembly"
    );

    assembly->setDebug(hPgr->GetBool("LogSolverDebug", false));
    return assembly;
}

App::DocumentObject* AssemblyObject::getJointOfPartConnectingToGround(
    App::DocumentObject* part,
    std::string& name,
    const std::vector<App::DocumentObject*>& excludeJoints
)
{
    if (!part) {
        return nullptr;
    }

    std::vector<App::DocumentObject*> joints = getJointsOfPart(part);

    for (auto joint : joints) {
        if (!joint) {
            continue;
        }

        if (std::ranges::find(excludeJoints, joint) != excludeJoints.end()) {
            continue;
        }

        App::DocumentObject* part1 = getMovingPartFromRef(joint, "Reference1");
        App::DocumentObject* part2 = getMovingPartFromRef(joint, "Reference2");
        if (!part1 || !part2) {
            continue;
        }

        if (part == part1 && isJointConnectingPartToGround(joint, "Reference1")) {
            name = "Reference1";
            return joint;
        }
        if (part == part2 && isJointConnectingPartToGround(joint, "Reference2")) {
            name = "Reference2";
            return joint;
        }
    }
    return nullptr;
}

App::DocumentObject* AssemblyObject::getJointOfPartForUngroundedDrag(
    App::DocumentObject* part,
    std::string& name
)
{
    if (!part) {
        return nullptr;
    }

    std::vector<App::DocumentObject*> joints = getJointsOfPart(part);
    for (auto* joint : joints) {
        if (!joint || !isJointTypeConnecting(joint)) {
            continue;
        }
        if (getJointType(joint) == JointType::Fixed) {
            continue;
        }

        App::DocumentObject* part1 = getMovingPartFromRef(joint, "Reference1");
        App::DocumentObject* part2 = getMovingPartFromRef(joint, "Reference2");
        if (!part1 || !part2) {
            continue;
        }

        std::string refName;
        if (part == part1) {
            refName = "Reference1";
        }
        else if (part == part2) {
            refName = "Reference2";
        }
        else {
            continue;
        }

        name = refName;
        return joint;
    }

    return nullptr;
}

template<typename T>
T* AssemblyObject::getGroup()
{
    App::Document* doc = getDocument();

    std::vector<DocumentObject*> groups = doc->getObjectsOfType(T::getClassTypeId());
    if (groups.empty()) {
        return nullptr;
    }
    for (auto group : groups) {
        if (hasObject(group)) {
            return freecad_cast<T*>(group);
        }
    }
    return nullptr;
}

JointGroup* AssemblyObject::getJointGroup() const
{
    return Assembly::getJointGroup(this);
}

ViewGroup* AssemblyObject::getExplodedViewGroup() const
{
    App::Document* doc = getDocument();

    std::vector<DocumentObject*> viewGroups = doc->getObjectsOfType(ViewGroup::getClassTypeId());
    if (viewGroups.empty()) {
        return nullptr;
    }
    for (auto viewGroup : viewGroups) {
        if (hasObject(viewGroup)) {
            return freecad_cast<ViewGroup*>(viewGroup);
        }
    }
    return nullptr;
}

std::vector<App::DocumentObject*> AssemblyObject::getJoints(bool delBadJoints, bool subJoints)
{
    std::vector<App::DocumentObject*> joints = {};

    JointGroup* jointGroup = getJointGroup();
    if (!jointGroup) {
        return {};
    }

    Base::PyGILStateLocker lock;
    for (auto joint : jointGroup->getObjects()) {
        if (!joint) {
            continue;
        }

        auto* prop = dynamic_cast<App::PropertyBool*>(joint->getPropertyByName("Suppressed"));
        if (joint->isError() || !prop || prop->getValue()) {
            // Filter grounded joints and deactivated joints.
            continue;
        }

        auto* part1 = getMovingPartFromRef(joint, "Reference1");
        auto* part2 = getMovingPartFromRef(joint, "Reference2");
        if (!part1 || !part2 || part1->getFullName() == part2->getFullName()) {
            // Remove incomplete joints. Left-over when the user deletes a part.
            // Remove incoherent joints (self-pointing joints)
            if (delBadJoints) {
                getDocument()->removeObject(joint->getNameInDocument());
            }
            continue;
        }

        auto proxy = dynamic_cast<App::PropertyPythonObject*>(joint->getPropertyByName("Proxy"));
        if (proxy) {
            if (proxy->getValue().hasAttr("setJointConnectors")) {
                joints.push_back(joint);
            }
        }
    }

    // add sub assemblies joints.
    if (subJoints) {
        for (auto& assembly : getSubAssemblies()) {
            auto subJoints = assembly->getJoints();
            joints.insert(joints.end(), subJoints.begin(), subJoints.end());
        }
    }

    return joints;
}

std::vector<App::DocumentObject*> AssemblyObject::getGroundedJoints()
{
    std::vector<App::DocumentObject*> joints = {};

    JointGroup* jointGroup = getJointGroup();
    if (!jointGroup) {
        return {};
    }

    Base::PyGILStateLocker lock;
    for (auto obj : jointGroup->getObjects()) {
        if (!obj) {
            continue;
        }

        auto* propObj = dynamic_cast<App::PropertyLink*>(obj->getPropertyByName("ObjectToGround"));

        if (propObj) {
            joints.push_back(obj);
        }
    }

    return joints;
}

std::vector<App::DocumentObject*> AssemblyObject::getRigidGroups()
{
    std::vector<App::DocumentObject*> rigid_groups {};

    JointGroup* jointGroup = getJointGroup();
    if (!jointGroup) {
        return {};
    }

    Base::PyGILStateLocker lock;
    for (auto const obj : jointGroup->getObjects()) {
        if (!obj || obj->isError()) {
            continue;
        }

        if (auto* prop = dynamic_cast<App::PropertyBool*>(obj->getPropertyByName("Suppressed"));
            prop == nullptr || prop->getValue()) {
            continue;
        }

        if (auto* prop
            = dynamic_cast<App::PropertyLinkList*>(obj->getPropertyByName("ObjectsToRigidGroup"));
            prop) {
            const std::vector<App::DocumentObject*> rawMembers = prop->getValues();
            std::vector<App::DocumentObject*> validMembers;
            validMembers.reserve(rawMembers.size());
            std::unordered_set<App::DocumentObject*> seen;

            for (auto* const member : rawMembers) {
                if (!member || member->isError()) {
                    continue;
                }

                // Keep only parts that belong to this assembly and have placement.
                if (!hasObject(member) || member->getPropertyByName("Placement") == nullptr) {
                    continue;
                }

                // Ignore duplicates.
                if (!seen.insert(member).second) {
                    continue;
                }

                validMembers.push_back(member);
            }

            // Ignore entire rigid group if it has less than 2 members remaining.
            if (validMembers.size() < 2) {
                continue;
            }

            if (validMembers.size() != rawMembers.size()) {
                prop->setValue(validMembers);
            }

            rigid_groups.emplace_back(obj);
        }
    }

    return rigid_groups;
}

std::vector<App::DocumentObject*> AssemblyObject::getJointsOfObj(App::DocumentObject* obj)
{
    if (!obj) {
        return {};
    }

    std::vector<App::DocumentObject*> joints = getJoints();
    std::vector<App::DocumentObject*> jointsOf;

    for (auto joint : joints) {
        App::DocumentObject* obj1 = getObjFromJointRef(joint, "Reference1");
        App::DocumentObject* obj2 = getObjFromJointRef(joint, "Reference2");
        if (obj == obj1 || obj == obj2) {
            jointsOf.push_back(joint);
        }
    }

    return jointsOf;
}

std::vector<App::DocumentObject*> AssemblyObject::getJointsOfPart(App::DocumentObject* part)
{
    if (!part) {
        return {};
    }

    std::vector<App::DocumentObject*> joints = getJoints();
    std::vector<App::DocumentObject*> jointsOf;

    for (auto joint : joints) {
        App::DocumentObject* part1 = getMovingPartFromRef(joint, "Reference1");
        App::DocumentObject* part2 = getMovingPartFromRef(joint, "Reference2");
        if (part == part1 || part == part2) {
            jointsOf.push_back(joint);
        }
    }
    return jointsOf;
}

std::unordered_set<App::DocumentObject*> AssemblyObject::getGroundedParts()
{
    std::unordered_set<App::DocumentObject*> groundedSet;
    std::vector<App::DocumentObject*> allParts = getAssemblyComponents(this);
    for (auto part : allParts) {
        if (part) {
            auto propPlc = part->getPlacementProperty();
            if (propPlc && propPlc->isReadOnly()) {
                groundedSet.insert(part);
            }
        }
    }

    // We also need to add all the root-level datums objects that are not attached.
    std::vector<App::DocumentObject*> objs = Group.getValues();
    for (auto* obj : objs) {
        if (obj->isDerivedFrom<App::LocalCoordinateSystem>()
            || obj->isDerivedFrom<App::DatumElement>()) {
            auto* pcAttach = obj->getExtensionByType<PartApp::AttachExtension>();
            if (pcAttach) {
                // If it's a Part datums, we check if it's attached. If yes then we ignore it.
                std::string mode = pcAttach->MapMode.getValueAsString();
                if (mode != "Deactivated") {
                    continue;
                }
            }
            groundedSet.insert(obj);
        }
    }

    // Origin is not in Group so we add it separately
    groundedSet.insert(Origin.getValue());

    // Propagate grounding through active rigid clusters.
    std::vector<App::DocumentObject*> groundedSnapshot(groundedSet.begin(), groundedSet.end());
    for (auto* groundedObj : groundedSnapshot) {
        if (!groundedObj) {
            continue;
        }

        if (const auto* members = getRigidMembers(groundedObj)) {
            for (auto* member : *members) {
                if (member) {
                    groundedSet.insert(member);
                }
            }
        }
    }

    return groundedSet;
}

std::unordered_set<App::DocumentObject*> AssemblyObject::fixGroundedParts()
{
    auto groundedParts = getGroundedParts();

    for (auto obj : groundedParts) {
        if (!obj) {
            continue;
        }

        Base::Placement plc = getPlacementFromProp(obj, "Placement");
        std::string str = obj->getFullName();
        fixGroundedPart(obj, plc, str);
    }
    return groundedParts;
}

void AssemblyObject::fixGroundedPart(App::DocumentObject* obj, Base::Placement& plc, std::string& name)
{
    if (!obj) {
        return;
    }

    std::string markerName1 = "marker-" + obj->getFullName();
    auto mbdMarker1 = makeMbdMarker(markerName1, plc);
    mbdAssembly->addMarker(mbdMarker1);

    std::shared_ptr<ASMTPart> mbdPart = getMbDPart(obj);

    std::string markerName2 = "FixingMarker";
    Base::Placement basePlc = Base::Placement();
    auto mbdMarker2 = makeMbdMarker(markerName2, basePlc);
    mbdPart->addMarker(mbdMarker2);

    markerName1 = "/OndselAssembly/" + mbdMarker1->name;
    markerName2 = "/OndselAssembly/" + mbdPart->name + "/" + mbdMarker2->name;

    auto mbdJoint = CREATE<ASMTFixedJoint>::With();
    mbdJoint->setName(name);
    mbdJoint->setMarkerI(markerName1);
    mbdJoint->setMarkerJ(markerName2);

    mbdAssembly->addJoint(mbdJoint);
}

bool AssemblyObject::isJointConnectingPartToGround(App::DocumentObject* joint, const char* propname)
{
    if (!joint || !isJointTypeConnecting(joint)) {
        return false;
    }

    App::DocumentObject* part = getMovingPartFromRef(joint, propname);
    if (!part) {
        return false;
    }

    // Check if the part is grounded.
    bool isGrounded = isPartGrounded(part);
    if (isGrounded) {
        return false;
    }

    // Check if the part is disconnected even with the joint
    bool isConnected = isPartConnected(part);
    if (!isConnected) {
        return false;
    }

    // to know if a joint is connecting to ground we disable all the other joints
    std::vector<App::DocumentObject*> jointsOfPart = getJointsOfPart(part);
    std::vector<bool> activatedStates;

    for (auto jointi : jointsOfPart) {
        if (jointi->getFullName() == joint->getFullName()) {
            continue;
        }

        activatedStates.push_back(getJointActivated(jointi));
        setJointActivated(jointi, false);
    }

    isConnected = isPartConnected(part);

    // restore activation states
    for (auto jointi : jointsOfPart) {
        if (jointi->getFullName() == joint->getFullName() || activatedStates.empty()) {
            continue;
        }

        setJointActivated(jointi, activatedStates[0]);
        activatedStates.erase(activatedStates.begin());
    }

    return isConnected;
}

bool AssemblyObject::isJointTypeConnecting(App::DocumentObject* joint)
{
    if (!joint) {
        return false;
    }

    JointType jointType = getJointType(joint);
    return jointType != JointType::RackPinion && jointType != JointType::Screw
        && jointType != JointType::Gears && jointType != JointType::Belt;
}


bool AssemblyObject::isObjInSetOfObjRefs(App::DocumentObject* obj, const std::vector<ObjRef>& set)
{
    if (!obj) {
        return false;
    }

    for (const auto& pair : set) {
        if (pair.obj == obj) {
            return true;
        }
    }
    return false;
}

void AssemblyObject::removeUnconnectedJoints(
    std::vector<App::DocumentObject*>& joints,
    std::unordered_set<App::DocumentObject*> groundedObjs
)
{
    std::vector<ObjRef> connectedParts;

    // Initialize connectedParts with groundedObjs
    for (auto* groundedObj : groundedObjs) {
        connectedParts.push_back({groundedObj, nullptr});
    }

    // Perform a traversal from each grounded object
    for (auto* groundedObj : groundedObjs) {
        traverseAndMarkConnectedParts(groundedObj, connectedParts, joints);
    }

    // Filter out unconnected joints
    joints.erase(
        std::remove_if(
            joints.begin(),
            joints.end(),
            [&](App::DocumentObject* joint) {
                App::DocumentObject* obj1 = getMovingPartFromRef(joint, "Reference1");
                App::DocumentObject* obj2 = getMovingPartFromRef(joint, "Reference2");
                return (
                    !isObjInSetOfObjRefs(obj1, connectedParts)
                    || !isObjInSetOfObjRefs(obj2, connectedParts)
                );
            }
        ),
        joints.end()
    );
}

void AssemblyObject::traverseAndMarkConnectedParts(
    App::DocumentObject* currentObj,
    std::vector<ObjRef>& connectedParts,
    const std::vector<App::DocumentObject*>& joints
)
{
    // getConnectedParts returns the objs connected to the currentObj by any joint
    auto connectedObjs = getConnectedParts(currentObj, joints);
    for (auto& nextObjRef : connectedObjs) {
        if (!isObjInSetOfObjRefs(nextObjRef.obj, connectedParts)) {
            // Create a new ObjRef with the nextObj and a nullptr for PropertyXLinkSub*
            connectedParts.push_back(nextObjRef);
            traverseAndMarkConnectedParts(nextObjRef.obj, connectedParts, joints);
        }
    }
}

std::vector<ObjRef> AssemblyObject::getConnectedParts(
    App::DocumentObject* part,
    const std::vector<App::DocumentObject*>& joints
)
{
    if (!part) {
        return {};
    }

    std::vector<ObjRef> connectedParts;

    for (auto joint : joints) {
        if (!isJointTypeConnecting(joint)) {
            continue;
        }

        App::DocumentObject* obj1 = getMovingPartFromRef(joint, "Reference1");
        App::DocumentObject* obj2 = getMovingPartFromRef(joint, "Reference2");

        if (!obj1 || !obj2) {
            continue;
        }

        if (obj1 == part) {
            auto* ref = dynamic_cast<App::PropertyXLinkSub*>(joint->getPropertyByName("Reference2"));
            if (!ref) {
                continue;
            }
            connectedParts.push_back({obj2, ref});
        }
        else if (obj2 == part) {
            auto* ref = dynamic_cast<App::PropertyXLinkSub*>(joint->getPropertyByName("Reference1"));
            if (!ref) {
                continue;
            }
            connectedParts.push_back({obj1, ref});
        }
    }

    // Add rigid-cluster neighbors as fixed-like connectivity edges.
    if (const auto* members = getRigidMembers(part)) {
        for (auto* member : *members) {
            if (!member || member == part || isObjInSetOfObjRefs(member, connectedParts)) {
                continue;
            }
            connectedParts.push_back({member, nullptr});
        }
    }

    return connectedParts;
}

bool AssemblyObject::isPartGrounded(App::DocumentObject* obj)
{
    if (!obj) {
        return false;
    }

    auto groundedObjs = getGroundedParts();

    for (auto* groundedObj : groundedObjs) {
        if (groundedObj->getFullName() == obj->getFullName()) {
            return true;
        }
    }

    return false;
}

bool AssemblyObject::isPartConnected(App::DocumentObject* obj)
{
    if (!obj) {
        return false;
    }

    auto groundedObjs = getGroundedParts();
    std::vector<App::DocumentObject*> joints = getJoints();

    std::vector<ObjRef> connectedParts;

    // Initialize connectedParts with groundedObjs
    for (auto* groundedObj : groundedObjs) {
        connectedParts.push_back({groundedObj, nullptr});
    }

    // Perform a traversal from each grounded object
    for (auto* groundedObj : groundedObjs) {
        traverseAndMarkConnectedParts(groundedObj, connectedParts, joints);
    }

    for (auto& objRef : connectedParts) {
        if (obj == objRef.obj) {
            return true;
        }
    }

    return false;
}

// Assembly piece 6: returns the joints that produced no MbD joint at all.
// A joint that builds no solver joint used to vanish silently and solve()
// still returned 0. Callers that do not care (simulation, ASMT export)
// ignore the return; solve() reports it as malformed (-5). A Fixed joint
// is excluded: with bundleFixed it deliberately returns nullptr (its parts
// are bundled into one MbD part instead).
std::vector<App::DocumentObject*> AssemblyObject::jointParts(std::vector<App::DocumentObject*> joints)
{
    std::vector<App::DocumentObject*> failed;
    for (auto* joint : joints) {
        if (!joint) {
            continue;
        }

        std::vector<std::shared_ptr<MbD::ASMTJoint>> mbdJoints = makeMbdJoint(joint);
        if (mbdJoints.empty() && getJointType(joint) != JointType::Fixed) {
            failed.push_back(joint);
        }
        for (auto& mbdJoint : mbdJoints) {
            mbdAssembly->addJoint(mbdJoint);
        }
    }
    return failed;
}

void Assembly::AssemblyObject::create_mbdSimulationParameters(App::DocumentObject* sim)
{
    auto mbdSim = mbdAssembly->simulationParameters;
    if (!sim) {
        return;
    }
    auto valueOf = [](DocumentObject* docObj, const char* propName) {
        auto* prop = dynamic_cast<App::PropertyFloat*>(docObj->getPropertyByName(propName));
        if (!prop) {
            return 0.0;
        }
        return prop->getValue();
    };
    mbdSim->settstart(valueOf(sim, "aTimeStart"));
    mbdSim->settend(valueOf(sim, "bTimeEnd"));
    mbdSim->sethout(valueOf(sim, "cTimeStepOutput"));
    mbdSim->sethmin(1.0e-9);
    mbdSim->sethmax(1.0);
    mbdSim->seterrorTol(valueOf(sim, "fGlobalErrorTolerance"));
}

std::shared_ptr<ASMTJoint> AssemblyObject::makeMbdJointOfType(App::DocumentObject* joint, JointType type)
{
    switch (type) {
        case JointType::Fixed:
            if (bundleFixed) {
                return nullptr;
            }
            return CREATE<ASMTFixedJoint>::With();

        case JointType::Revolute:
            return CREATE<ASMTRevoluteJoint>::With();

        case JointType::Cylindrical:
            return CREATE<ASMTCylindricalJoint>::With();

        case JointType::Slider:
            return CREATE<ASMTTranslationalJoint>::With();

        case JointType::Ball:
            return CREATE<ASMTSphericalJoint>::With();

        case JointType::Distance:
            // Non-finite scalar values never reach the solver
            // (NaN/inf coupling radii segfault solve; ASM-15).
            // nullptr here is reported malformed (-5) by
            // solve() before runPreDrag.
            if (!std::isfinite(getJointDistance(joint))) {
                return nullptr;
            }
            return makeMbdJointDistance(joint);

        case JointType::Parallel:
            return CREATE<ASMTParallelAxesJoint>::With();

        case JointType::Perpendicular:
            return CREATE<ASMTPerpendicularJoint>::With();

        case JointType::Angle: {
            if (!std::isfinite(getJointAngle(joint))) {
                return nullptr;
            }
            double angle = fabs(Base::toRadians(getJointAngle(joint)));
            if (fmod(angle, 2 * std::numbers::pi) < Precision::Confusion()) {
                return CREATE<ASMTParallelAxesJoint>::With();
            }
            auto mbdJoint = CREATE<ASMTAngleJoint>::With();
            mbdJoint->theIzJz = angle;
            return mbdJoint;
        }

        case JointType::RackPinion: {
            if (!std::isfinite(getJointDistance(joint))) {
                return nullptr;
            }
            auto mbdJoint = CREATE<ASMTRackPinionJoint>::With();
            mbdJoint->pitchRadius = getJointDistance(joint);
            return mbdJoint;
        }

        case JointType::Screw: {
            if (!std::isfinite(getJointDistance(joint))) {
                return nullptr;
            }
            int slidingIndex = slidingPartIndex(joint);
            if (slidingIndex == 0) {  // invalid this joint needs a slider
                return nullptr;
            }

            if (slidingIndex != 1) {
                swapJCS(joint);  // make sure that sliding is first.
            }

            auto mbdJoint = CREATE<ASMTScrewJoint>::With();
            mbdJoint->pitch = getJointDistance(joint);
            return mbdJoint;
        }

        case JointType::Gears: {
            if (!std::isfinite(getJointDistance(joint))
                || !std::isfinite(getJointDistance2(joint))) {
                return nullptr;
            }
            auto mbdJoint = CREATE<ASMTGearJoint>::With();
            mbdJoint->radiusI = getJointDistance(joint);
            mbdJoint->radiusJ = getJointDistance2(joint);
            return mbdJoint;
        }

        case JointType::Belt: {
            if (!std::isfinite(getJointDistance(joint))
                || !std::isfinite(getJointDistance2(joint))) {
                return nullptr;
            }
            auto mbdJoint = CREATE<ASMTGearJoint>::With();
            mbdJoint->radiusI = getJointDistance(joint);
            mbdJoint->radiusJ = -getJointDistance2(joint);
            return mbdJoint;
        }

        case JointType::Tangent:
            return makeMbdJointTangent(joint);

        default:
            return nullptr;
    }
}

std::shared_ptr<ASMTJoint> AssemblyObject::makeMbdJointDistance(App::DocumentObject* joint)
{
    DistanceType type = getDistanceType(joint);

    std::string elt1 = getElementFromProp(joint, "Reference1");
    std::string elt2 = getElementFromProp(joint, "Reference2");
    auto* obj1 = getLinkedObjFromRef(joint, "Reference1");
    auto* obj2 = getLinkedObjFromRef(joint, "Reference2");

    switch (type) {
        case DistanceType::PointPoint: {
            // Point to point distance, or ball joint if distance=0.
            double distance = getJointDistance(joint);
            if (distance < Precision::Confusion()) {
                return CREATE<ASMTSphericalJoint>::With();
            }
            auto mbdJoint = CREATE<ASMTSphSphJoint>::With();
            mbdJoint->distanceIJ = distance;
            return mbdJoint;
        }

        // Edge - edge cases
        case DistanceType::LineLine: {
            auto mbdJoint = CREATE<ASMTRevCylJoint>::With();
            mbdJoint->distanceIJ = getJointDistance(joint);
            return mbdJoint;
        }

        case DistanceType::LineCircle: {
            auto mbdJoint = CREATE<ASMTRevCylJoint>::With();
            mbdJoint->distanceIJ = getJointDistance(joint) + getEdgeRadius(obj2, elt2);
            return mbdJoint;
        }

        case DistanceType::CircleCircle: {
            auto mbdJoint = CREATE<ASMTRevCylJoint>::With();
            mbdJoint->distanceIJ = getJointDistance(joint) + getEdgeRadius(obj1, elt1)
                + getEdgeRadius(obj2, elt2);
            return mbdJoint;
        }

        // Face - Face cases
        case DistanceType::PlanePlane: {
            auto mbdJoint = CREATE<ASMTPlanarJoint>::With();
            mbdJoint->offset = getJointDistance(joint);
            return mbdJoint;
        }

        case DistanceType::PlaneCylinder: {
            auto mbdJoint = CREATE<ASMTLineInPlaneJoint>::With();
            mbdJoint->offset = getJointDistance(joint) + getFaceRadius(obj2, elt2);
            return mbdJoint;
        }

        case DistanceType::PlaneSphere: {
            auto mbdJoint = CREATE<ASMTPointInPlaneJoint>::With();
            mbdJoint->offset = getJointDistance(joint) + getFaceRadius(obj2, elt2);
            return mbdJoint;
        }

        case DistanceType::PlaneTorus: {
            auto mbdJoint = CREATE<ASMTPlanarJoint>::With();
            mbdJoint->offset = getJointDistance(joint);
            return mbdJoint;
        }

        case DistanceType::CylinderCylinder: {
            auto mbdJoint = CREATE<ASMTRevCylJoint>::With();
            mbdJoint->distanceIJ = getJointDistance(joint) + getFaceRadius(obj1, elt1)
                + getFaceRadius(obj2, elt2);
            return mbdJoint;
        }

        case DistanceType::CylinderSphere: {
            auto mbdJoint = CREATE<ASMTCylSphJoint>::With();
            mbdJoint->distanceIJ = getJointDistance(joint) + getFaceRadius(obj1, elt1)
                + getFaceRadius(obj2, elt2);
            return mbdJoint;
        }

        case DistanceType::CylinderTorus: {
            auto mbdJoint = CREATE<ASMTRevCylJoint>::With();
            mbdJoint->distanceIJ = getJointDistance(joint) + getFaceRadius(obj1, elt1)
                + getFaceRadius(obj2, elt2);
            return mbdJoint;
        }

        case DistanceType::TorusTorus: {
            auto mbdJoint = CREATE<ASMTPlanarJoint>::With();
            mbdJoint->offset = getJointDistance(joint);
            return mbdJoint;
        }

        case DistanceType::TorusSphere: {
            auto mbdJoint = CREATE<ASMTCylSphJoint>::With();
            mbdJoint->distanceIJ = getJointDistance(joint) + getFaceRadius(obj1, elt1)
                + getFaceRadius(obj2, elt2);
            return mbdJoint;
        }

        case DistanceType::SphereSphere: {
            auto mbdJoint = CREATE<ASMTSphSphJoint>::With();
            mbdJoint->distanceIJ = getJointDistance(joint) + getFaceRadius(obj1, elt1)
                + getFaceRadius(obj2, elt2);
            return mbdJoint;
        }

        // Point - Face cases
        case DistanceType::PointPlane: {
            auto mbdJoint = CREATE<ASMTPointInPlaneJoint>::With();
            mbdJoint->offset = getJointDistance(joint);
            return mbdJoint;
        }

        case DistanceType::PointCylinder: {
            auto mbdJoint = CREATE<ASMTCylSphJoint>::With();
            mbdJoint->distanceIJ = getJointDistance(joint) + getFaceRadius(obj1, elt1);
            return mbdJoint;
        }

        case DistanceType::PointSphere: {
            auto mbdJoint = CREATE<ASMTSphSphJoint>::With();
            mbdJoint->distanceIJ = getJointDistance(joint) + getFaceRadius(obj1, elt1);
            return mbdJoint;
        }

        // Edge - Face cases
        case DistanceType::LinePlane: {
            auto mbdJoint = CREATE<ASMTLineInPlaneJoint>::With();
            mbdJoint->offset = getJointDistance(joint);
            return mbdJoint;
        }

        // Point - Edge cases
        case DistanceType::PointLine: {
            auto mbdJoint = CREATE<ASMTCylSphJoint>::With();
            mbdJoint->distanceIJ = getJointDistance(joint);
            return mbdJoint;
        }

        case DistanceType::PointCurve: {
            // For other curves we do a point in plane-of-the-curve.
            // Maybe it would be best tangent / distance to the conic?
            // For arcs and circles we could use ASMTRevSphJoint. But is it better than
            // pointInPlane?
            auto mbdJoint = CREATE<ASMTPointInPlaneJoint>::With();
            mbdJoint->offset = getJointDistance(joint);
            return mbdJoint;
        }

        default: {
            // by default we make a planar joint.
            auto mbdJoint = CREATE<ASMTPlanarJoint>::With();
            mbdJoint->offset = getJointDistance(joint);
            return mbdJoint;
        }
    }
}

// Assembly piece 6 (tangent joint, #15871): a Tangent joint constrains two
// faces to touch, i.e. the Distance-0 case of the matching Distance mapping,
// with the radius baked in instead of a user distance. The MbD class
// carrying tangency is the same one the Distance joint already uses for that
// element pair (probe-verified: Distance PlaneCylinder 0 solves a roller
// axis to exactly plane + r; CylinderCylinder 0 to r1 + r2; PlaneSphere 0 to
// the sphere centre at plane + r). Only external tangency is mapped; an
// inner tangency (distance |r1 - r2|) is not. Anything else (plane-plane,
// cone/torus/BSpline faces, edges, vertices) has no MbD tangent class and
// returns nullptr; solve() reports that as malformed (-5) instead of
// silently dropping the joint.
std::shared_ptr<ASMTJoint> AssemblyObject::makeMbdJointTangent(App::DocumentObject* joint)
{
    DistanceType type = getDistanceType(joint);

    std::string elt1 = getElementFromProp(joint, "Reference1");
    std::string elt2 = getElementFromProp(joint, "Reference2");
    auto* obj1 = getLinkedObjFromRef(joint, "Reference1");
    auto* obj2 = getLinkedObjFromRef(joint, "Reference2");

    switch (type) {
        case DistanceType::PlaneCylinder: {
            // The cylinder axis line lies in a plane parallel to the
            // reference plane, offset by the cylinder radius: tangency.
            auto mbdJoint = CREATE<ASMTLineInPlaneJoint>::With();
            mbdJoint->offset = getFaceRadius(obj2, elt2);
            return mbdJoint;
        }

        case DistanceType::PlaneSphere: {
            auto mbdJoint = CREATE<ASMTPointInPlaneJoint>::With();
            mbdJoint->offset = getFaceRadius(obj2, elt2);
            return mbdJoint;
        }

        case DistanceType::CylinderCylinder: {
            auto mbdJoint = CREATE<ASMTRevCylJoint>::With();
            mbdJoint->distanceIJ = getFaceRadius(obj1, elt1) + getFaceRadius(obj2, elt2);
            return mbdJoint;
        }

        case DistanceType::CylinderSphere: {
            auto mbdJoint = CREATE<ASMTCylSphJoint>::With();
            mbdJoint->distanceIJ = getFaceRadius(obj1, elt1) + getFaceRadius(obj2, elt2);
            return mbdJoint;
        }

        case DistanceType::SphereSphere: {
            auto mbdJoint = CREATE<ASMTSphSphJoint>::With();
            mbdJoint->distanceIJ = getFaceRadius(obj1, elt1) + getFaceRadius(obj2, elt2);
            return mbdJoint;
        }

        default:
            return nullptr;
    }
}

std::vector<std::shared_ptr<MbD::ASMTJoint>> AssemblyObject::makeMbdJoint(App::DocumentObject* joint)
{
    if (!joint) {
        return {};
    }

    JointType jointType = getJointType(joint);

    std::shared_ptr<ASMTJoint> mbdJoint = makeMbdJointOfType(joint, jointType);
    if (!mbdJoint || !isMbDJointValid(joint)) {
        return {};
    }
    if ((jointType == JointType::Gears || jointType == JointType::Belt)
        && gearJointNeedsCarrierMarker(joint)) {
        setGearJointCarrierMarkerIfAvailable(this, joint, mbdJoint);
    }

    std::string fullMarkerNameI, fullMarkerNameJ;
    if (jointType == JointType::RackPinion) {
        getRackPinionMarkers(joint, fullMarkerNameI, fullMarkerNameJ);
    }
    else {
        fullMarkerNameI = handleOneSideOfJoint(joint, "Reference1", "Placement1");
        fullMarkerNameJ = handleOneSideOfJoint(joint, "Reference2", "Placement2");
    }
    if (fullMarkerNameI == "" || fullMarkerNameJ == "") {
        return {};
    }

    mbdJoint->setName(joint->getFullName());
    mbdJoint->setMarkerI(fullMarkerNameI);
    mbdJoint->setMarkerJ(fullMarkerNameJ);

    // Add limits if needed. We do not add if this is a simulation or their might clash.
    if (motions.empty()) {
        if (jointType == JointType::Slider || jointType == JointType::Cylindrical) {
            auto* pLenMin = dynamic_cast<App::PropertyFloat*>(joint->getPropertyByName("LengthMin"));
            auto* pLenMax = dynamic_cast<App::PropertyFloat*>(joint->getPropertyByName("LengthMax"));
            auto* pMinEnabled = dynamic_cast<App::PropertyBool*>(
                joint->getPropertyByName("EnableLengthMin")
            );
            auto* pMaxEnabled = dynamic_cast<App::PropertyBool*>(
                joint->getPropertyByName("EnableLengthMax")
            );

            if (pLenMin && pLenMax && pMinEnabled && pMaxEnabled) {  // Make sure properties do exist
                // Swap the values if necessary.
                bool minEnabled = pMinEnabled->getValue();
                bool maxEnabled = pMaxEnabled->getValue();
                double minLength = pLenMin->getValue();
                double maxLength = pLenMax->getValue();

                if ((minLength > maxLength) && minEnabled && maxEnabled) {
                    pLenMin->setValue(maxLength);
                    pLenMax->setValue(minLength);
                    minLength = maxLength;
                    maxLength = pLenMax->getValue();

                    pMinEnabled->setValue(maxEnabled);
                    pMaxEnabled->setValue(minEnabled);
                    minEnabled = maxEnabled;
                    maxEnabled = pMaxEnabled->getValue();
                }

                if (minEnabled) {
                    auto limit = ASMTTranslationLimit::With();
                    limit->setName(joint->getFullName() + "-LimitLenMin");
                    limit->setMarkerI(fullMarkerNameI);
                    limit->setMarkerJ(fullMarkerNameJ);
                    limit->settype("=>");
                    limit->setlimit(std::to_string(minLength));
                    limit->settol("1.0e-9");
                    mbdAssembly->addLimit(limit);
                }

                if (maxEnabled) {
                    auto limit2 = ASMTTranslationLimit::With();
                    limit2->setName(joint->getFullName() + "-LimitLenMax");
                    limit2->setMarkerI(fullMarkerNameI);
                    limit2->setMarkerJ(fullMarkerNameJ);
                    limit2->settype("=<");
                    limit2->setlimit(std::to_string(maxLength));
                    limit2->settol("1.0e-9");
                    mbdAssembly->addLimit(limit2);
                }
            }
        }
        if (jointType == JointType::Revolute || jointType == JointType::Cylindrical) {
            auto* pRotMin = dynamic_cast<App::PropertyFloat*>(joint->getPropertyByName("AngleMin"));
            auto* pRotMax = dynamic_cast<App::PropertyFloat*>(joint->getPropertyByName("AngleMax"));
            auto* pMinEnabled = dynamic_cast<App::PropertyBool*>(
                joint->getPropertyByName("EnableAngleMin")
            );
            auto* pMaxEnabled = dynamic_cast<App::PropertyBool*>(
                joint->getPropertyByName("EnableAngleMax")
            );

            if (pRotMin && pRotMax && pMinEnabled && pMaxEnabled) {  // Make sure properties do exist
                // Swap the values if necessary.
                bool minEnabled = pMinEnabled->getValue();
                bool maxEnabled = pMaxEnabled->getValue();
                double minAngle = pRotMin->getValue();
                double maxAngle = pRotMax->getValue();
                if ((minAngle > maxAngle) && minEnabled && maxEnabled) {
                    pRotMin->setValue(maxAngle);
                    pRotMax->setValue(minAngle);
                    minAngle = maxAngle;
                    maxAngle = pRotMax->getValue();

                    pMinEnabled->setValue(maxEnabled);
                    pMaxEnabled->setValue(minEnabled);
                    minEnabled = maxEnabled;
                    maxEnabled = pMaxEnabled->getValue();
                }

                if (minEnabled) {
                    auto limit = ASMTRotationLimit::With();
                    limit->setName(joint->getFullName() + "-LimitRotMin");
                    limit->setMarkerI(fullMarkerNameI);
                    limit->setMarkerJ(fullMarkerNameJ);
                    limit->settype("=>");
                    limit->setlimit(std::to_string(minAngle) + "*pi/180.0");
                    limit->settol("1.0e-9");
                    mbdAssembly->addLimit(limit);
                }

                if (maxEnabled) {
                    auto limit2 = ASMTRotationLimit::With();
                    limit2->setName(joint->getFullName() + "-LimitRotMax");
                    limit2->setMarkerI(fullMarkerNameI);
                    limit2->setMarkerJ(fullMarkerNameJ);
                    limit2->settype("=<");
                    limit2->setlimit(std::to_string(maxAngle) + "*pi/180.0");
                    limit2->settol("1.0e-9");
                    mbdAssembly->addLimit(limit2);
                }
            }
        }
    }
    std::vector<App::DocumentObject*> done;

    auto replaceInitialValue =
        [](std::string& form, App::DocumentObject* jnt, const std::string& mType) {
            if (form.find("initialValue") != std::string::npos) {
                double val = getJointCurrentValue(jnt, mType == "Angular");

                std::ostringstream out;
                out.precision(10);
                out << val;
                std::string valStr = out.str();

                size_t pos;
                while ((pos = form.find("initialValue")) != std::string::npos) {
                    form.replace(pos, 12, valStr);
                }
            }
        };

    // Add motions if needed
    for (auto* motion : motions) {
        if (std::ranges::find(done, motion) != done.end()) {
            continue;  // don't process twice (can happen in case of cylindrical)
        }

        auto* pJoint = dynamic_cast<App::PropertyXLinkSub*>(motion->getPropertyByName("Joint"));
        if (!pJoint) {
            continue;
        }
        App::DocumentObject* motionJoint = pJoint->getValue();
        if (joint != motionJoint) {
            continue;
        }

        auto* pType = dynamic_cast<App::PropertyEnumeration*>(motion->getPropertyByName("MotionType"));
        auto* pFormula = dynamic_cast<App::PropertyString*>(motion->getPropertyByName("Formula"));
        if (!pType || !pFormula) {
            continue;
        }
        std::string formula = pFormula->getValue();
        if (formula == "") {
            continue;
        }
        std::string motionType = pType->getValueAsString();

        replaceInitialValue(formula, joint, motionType);

        // check if there is a second motion as cylindrical can have both,
        // in which case the solver needs a general motion.
        for (auto* motion2 : motions) {
            pJoint = dynamic_cast<App::PropertyXLinkSub*>(motion2->getPropertyByName("Joint"));
            if (!pJoint) {
                continue;
            }
            motionJoint = pJoint->getValue();
            if (joint != motionJoint || motion2 == motion) {
                continue;
            }

            auto* pType2 = dynamic_cast<App::PropertyEnumeration*>(
                motion2->getPropertyByName("MotionType")
            );
            auto* pFormula2 = dynamic_cast<App::PropertyString*>(motion2->getPropertyByName("Formula"));
            if (!pType2 || !pFormula2) {
                continue;
            }
            std::string formula2 = pFormula2->getValue();
            if (formula2 == "") {
                continue;
            }
            std::string motionType2 = pType2->getValueAsString();
            if (motionType2 == motionType) {
                continue;  // only if both motions are different. ie one angular and one linear.
            }

            replaceInitialValue(formula2, joint, motionType2);

            auto ASMTmotion = CREATE<ASMTGeneralMotion>::With();
            ASMTmotion->setName(joint->getFullName() + "-ScrewMotion");
            ASMTmotion->setMarkerI(fullMarkerNameI);
            ASMTmotion->setMarkerJ(fullMarkerNameJ);
            ASMTmotion->rIJI->atiput(2, motionType == "Angular" ? formula2 : formula);
            ASMTmotion->angIJJ->atiput(2, motionType == "Angular" ? formula : formula2);
            mbdAssembly->addMotion(ASMTmotion);

            done.push_back(motion2);
        }

        if (motionType == "Angular") {
            auto ASMTmotion = CREATE<ASMTRotationalMotion>::With();
            ASMTmotion->setName(joint->getFullName() + "-AngularMotion");
            ASMTmotion->setMarkerI(fullMarkerNameI);
            ASMTmotion->setMarkerJ(fullMarkerNameJ);
            ASMTmotion->setRotationZ(formula);
            mbdAssembly->addMotion(ASMTmotion);
        }
        else if (motionType == "Linear") {
            auto ASMTmotion = CREATE<ASMTTranslationalMotion>::With();
            ASMTmotion->setName(joint->getFullName() + "-LinearMotion");
            ASMTmotion->setMarkerI(fullMarkerNameI);
            ASMTmotion->setMarkerJ(fullMarkerNameJ);
            ASMTmotion->setTranslationZ(formula);
            mbdAssembly->addMotion(ASMTmotion);
        }
    }

    return {mbdJoint};
}

std::string AssemblyObject::handleOneSideOfJoint(
    App::DocumentObject* joint,
    const char* propRefName,
    const char* propPlcName,
    const std::string& markerName
)
{
    App::DocumentObject* part = getMovingPartFromRef(joint, propRefName);
    App::DocumentObject* obj = getObjFromJointRef(joint, propRefName);

    if (!part || !obj) {
        Base::Console()
            .warning("The property {} of Joint {} is bad.\n", propRefName, joint->getFullName());
        return "";
    }

    MbDPartData data = getMbDData(part);
    std::shared_ptr<ASMTPart> mbdPart = data.part;
    Base::Placement plc = getPlacementFromProp(joint, propPlcName);
    // Now we have plc which is the JCS placement, but its relative to the Object, not to the
    // containing Part.
    auto* ref = dynamic_cast<App::PropertyXLinkSub*>(joint->getPropertyByName(propRefName));
    if (!ref) {
        return "";
    }

    // This plc adjustment should be necessary only if obj != part. But for some objects like
    // draft links, we can have obj == part and still need to get global placement to adjust
    // by the element placement.
    Base::Placement obj_global_plc = getGlobalPlacement(nullptr, ref);
    plc = obj_global_plc * plc;
    // Note part is supposed to be root of ref, so we could use part.Placement directly.
    Base::Placement part_global_plc = getGlobalPlacement(part, ref);
    plc = part_global_plc.inverse() * plc;

    // check if we need to add an offset in case of bundled parts.
    if (!data.offsetPlc.isIdentity()) {
        plc = data.offsetPlc * plc;
    }

    std::string markerNameCopy = markerName.empty() ? joint->getFullName() : markerName;
    auto mbdMarker = makeMbdMarker(markerNameCopy, plc);
    mbdPart->addMarker(mbdMarker);

    return "/OndselAssembly/" + mbdPart->name + "/" + markerNameCopy;
}

void AssemblyObject::getRackPinionMarkers(
    App::DocumentObject* joint,
    std::string& markerNameI,
    std::string& markerNameJ
)
{
    // ASMT rack pinion joint must get the rack as I and pinion as J.
    // - rack marker has to have Z axis parallel to pinion Z axis.
    // - rack marker has to have X axis parallel to the sliding axis.
    // The user will have selected the sliding marker so we need to transform it.
    // And we need to detect which marker is the rack.

    int slidingIndex = slidingPartIndex(joint);
    if (slidingIndex == 0) {
        return;
    }

    if (slidingIndex != 1) {
        swapJCS(joint);  // make sure that rack is first.
    }

    App::DocumentObject* part1 = getMovingPartFromRef(joint, "Reference1");
    App::DocumentObject* obj1 = getObjFromJointRef(joint, "Reference1");
    Base::Placement plc1 = getPlacementFromProp(joint, "Placement1");

    App::DocumentObject* obj2 = getObjFromJointRef(joint, "Reference2");
    Base::Placement plc2 = getPlacementFromProp(joint, "Placement2");

    if (!part1 || !obj1) {
        Base::Console().warning("Reference1 of Joint {} is bad.\n", joint->getFullName());
        return;
    }

    // For the pinion nothing special needed :
    markerNameJ = handleOneSideOfJoint(joint, "Reference2", "Placement2");

    // For the rack we need to change the placement :
    // make the pinion plc relative to the rack placement.
    auto* ref1 = dynamic_cast<App::PropertyXLinkSub*>(joint->getPropertyByName("Reference1"));
    auto* ref2 = dynamic_cast<App::PropertyXLinkSub*>(joint->getPropertyByName("Reference2"));
    if (!ref1 || !ref2) {
        return;
    }
    Base::Placement pinion_global_plc = getGlobalPlacement(obj2, ref2);
    plc2 = pinion_global_plc * plc2;
    Base::Placement rack_global_plc = getGlobalPlacement(obj1, ref1);
    plc2 = rack_global_plc.inverse() * plc2;

    // The rot of the rack placement should be the same as the pinion, but with X axis along the
    // slider axis.
    Base::Rotation rot = plc2.getRotation();
    // the yaw of rot has to be the same as plc1
    Base::Vector3d currentZAxis = rot.multVec(Base::Vector3d(0, 0, 1));
    Base::Vector3d currentXAxis = rot.multVec(Base::Vector3d(1, 0, 0));
    Base::Vector3d targetXAxis = plc1.getRotation().multVec(Base::Vector3d(0, 0, 1));

    // Calculate the angle between the current X axis and the target X axis
    double yawAdjustment = currentXAxis.GetAngle(targetXAxis);

    // Determine the direction of the yaw adjustment using cross product
    Base::Vector3d crossProd = currentXAxis.Cross(targetXAxis);
    if (currentZAxis * crossProd < 0) {  // If cross product is in opposite direction to Z axis
        yawAdjustment = -yawAdjustment;
    }

    // Create a yaw rotation around the Z axis
    Base::Rotation yawRotation(currentZAxis, yawAdjustment);

    // Combine the initial rotation with the yaw adjustment
    Base::Rotation adjustedRotation = yawRotation * rot;
    plc1.setRotation(adjustedRotation);

    // Then end of processing similar to handleOneSideOfJoint :
    MbDPartData data1 = getMbDData(part1);
    std::shared_ptr<ASMTPart> mbdPart = data1.part;
    if (obj1->getNameInDocument() != part1->getNameInDocument()) {
        plc1 = rack_global_plc * plc1;

        Base::Placement part_global_plc = getGlobalPlacement(part1, ref1);
        plc1 = part_global_plc.inverse() * plc1;
    }
    // check if we need to add an offset in case of bundled parts.
    if (!data1.offsetPlc.isIdentity()) {
        plc1 = data1.offsetPlc * plc1;
    }

    std::string markerName = joint->getFullName();
    auto mbdMarker = makeMbdMarker(markerName, plc1);
    mbdPart->addMarker(mbdMarker);

    markerNameI = "/OndselAssembly/" + mbdPart->name + "/" + markerName;
}

int AssemblyObject::slidingPartIndex(App::DocumentObject* joint)
{
    App::DocumentObject* part1 = getMovingPartFromRef(joint, "Reference1");
    App::DocumentObject* part2 = getMovingPartFromRef(joint, "Reference2");

    // Compare the JCS in global coordinates: the slider and this joint may reference
    // different sub-objects of the same part.
    Base::Placement plc1 = getJointSideGlobalPlacement(joint, "Reference1", "Placement1");
    Base::Placement plc2 = getJointSideGlobalPlacement(joint, "Reference2", "Placement2");

    int slidingFound = 0;
    for (auto* jt : getJoints()) {
        if (getJointType(jt) == JointType::Slider) {
            App::DocumentObject* jpart1 = getMovingPartFromRef(jt, "Reference1");
            App::DocumentObject* jpart2 = getMovingPartFromRef(jt, "Reference2");
            int found = 0;
            Base::Placement plcjt, plci;
            if (jpart1 == part1 || jpart1 == part2) {
                found = (jpart1 == part1) ? 1 : 2;
                plci = (jpart1 == part1) ? plc1 : plc2;
                plcjt = getJointSideGlobalPlacement(jt, "Reference1", "Placement1");
            }
            else if (jpart2 == part1 || jpart2 == part2) {
                found = (jpart2 == part1) ? 1 : 2;
                plci = (jpart2 == part1) ? plc1 : plc2;
                plcjt = getJointSideGlobalPlacement(jt, "Reference2", "Placement2");
            }

            if (found != 0) {
                // Check that the Z axes of plcjt and plci are parallel. Do not compare
                // pitch/roll: a yaw offset on the slider JCS (e.g. to align the rack) rotates
                // about its local Z axis, which keeps the axis but changes pitch and roll
                // whenever that axis is not the global Z.
                Base::Vector3d axisjt = plcjt.getRotation().multVec(Base::Vector3d(0, 0, 1));
                Base::Vector3d axisi = plci.getRotation().multVec(Base::Vector3d(0, 0, 1));
                if (axisjt.Cross(axisi).Length() < Precision::Confusion()) {
                    slidingFound = found;
                }
            }
        }
    }
    return slidingFound;
}

bool AssemblyObject::isMbDJointValid(App::DocumentObject* joint)
{
    // When dragging a part, we are bundling fixed parts together.
    // This may lead to a conflicting joint that is self referencing a MbD part.
    // The solver crash when fed such a bad joint. So we make sure it does not happen.
    App::DocumentObject* part1 = getMovingPartFromRef(joint, "Reference1");
    App::DocumentObject* part2 = getMovingPartFromRef(joint, "Reference2");
    if (!part1 || !part2) {
        return false;
    }

    // If this joint is self-referential it must be ignored.
    if (getMbDPart(part1) == getMbDPart(part2)) {
        Base::Console().warning(
            "Assembly: Ignoring joint ({}) because its parts are connected by a fixed "
            "joint bundle. This joint is a conflicting or redundant constraint.\n",
            joint->getFullLabel()
        );
        return false;
    }
    return true;
}

AssemblyObject::MbDPartData AssemblyObject::getMbDData(App::DocumentObject* part)
{
    auto it = objectPartMap.find(part);
    if (it != objectPartMap.end()) {
        // part has been associated with an ASMTPart before
        return it->second;
    }

    // Associate objects that belong to an active rigid cluster.
    if (auto* rep = getRigidRepresentative(part)) {
        Base::Placement repPlc = getPlacementFromProp(rep, "Placement");

        std::shared_ptr<ASMTPart> mbdPart;
        const auto repMapped = objectPartMap.find(rep);
        if (repMapped != objectPartMap.end()) {
            mbdPart = repMapped->second.part;
        }
        else {
            std::string repName = rep->getFullName();
            mbdPart = makeMbdPart(repName, repPlc);
            mbdAssembly->addPart(mbdPart);
            objectPartMap[rep] = {mbdPart, Base::Placement()};
        }

        if (const auto* members = getRigidMembers(rep)) {
            for (auto* member : *members) {
                if (!member || objectPartMap.find(member) != objectPartMap.end()) {
                    continue;
                }

                Base::Placement memberPlc = getPlacementFromProp(member, "Placement");
                objectPartMap[member] = {mbdPart, repPlc.inverse() * memberPlc};
            }
        }

        auto mapped = objectPartMap.find(part);
        if (mapped != objectPartMap.end()) {
            return mapped->second;
        }
    }

    // part has not been associated with an ASMTPart before
    std::string str = part->getFullName();
    Base::Placement plc = getPlacementFromProp(part, "Placement");
    std::shared_ptr<ASMTPart> mbdPart = makeMbdPart(str, plc);
    mbdAssembly->addPart(mbdPart);
    MbDPartData data = {mbdPart, Base::Placement()};
    objectPartMap[part] = data;  // Store the association

    // Associate other objects connected with fixed joints
    if (bundleFixed) {
        auto addConnectedFixedParts = [&](App::DocumentObject* currentPart, auto& self) -> void {
            std::vector<App::DocumentObject*> joints = getJointsOfPart(currentPart);
            for (auto* joint : joints) {
                JointType jointType = getJointType(joint);
                if (jointType == JointType::Fixed) {
                    App::DocumentObject* part1 = getMovingPartFromRef(joint, "Reference1");
                    App::DocumentObject* part2 = getMovingPartFromRef(joint, "Reference2");
                    App::DocumentObject* partToAdd = currentPart == part1 ? part2 : part1;

                    if (objectPartMap.find(partToAdd) != objectPartMap.end()) {
                        // already added
                        continue;
                    }

                    Base::Placement plci = getPlacementFromProp(partToAdd, "Placement");
                    MbDPartData partData = {mbdPart, plc.inverse() * plci};
                    objectPartMap[partToAdd] = partData;  // Store the association

                    // Recursively call for partToAdd
                    self(partToAdd, self);
                }
            }
        };

        addConnectedFixedParts(part, addConnectedFixedParts);
    }
    return data;
}

std::shared_ptr<ASMTPart> AssemblyObject::getMbDPart(App::DocumentObject* part)
{
    if (!part) {
        return nullptr;
    }
    return getMbDData(part).part;
}

std::shared_ptr<ASMTPart> AssemblyObject::makeMbdPart(std::string& name, Base::Placement plc, double mass)
{
    auto mbdPart = CREATE<ASMTPart>::With();
    mbdPart->setName(name);

    auto massMarker = CREATE<ASMTPrincipalMassMarker>::With();
    massMarker->setMass(mass);
    massMarker->setDensity(1.0);
    massMarker->setMomentOfInertias(1.0, 1.0, 1.0);
    mbdPart->setPrincipalMassMarker(massMarker);

    Base::Vector3d pos = plc.getPosition();
    mbdPart->setPosition3D(pos.x, pos.y, pos.z);

    // TODO : replace with quaternion to simplify
    Base::Rotation rot = plc.getRotation();
    Base::Matrix4D mat;
    rot.getValue(mat);
    Base::Vector3d r0 = mat.getRow(0);
    Base::Vector3d r1 = mat.getRow(1);
    Base::Vector3d r2 = mat.getRow(2);
    mbdPart->setRotationMatrix(r0.x, r0.y, r0.z, r1.x, r1.y, r1.z, r2.x, r2.y, r2.z);

    return mbdPart;
}

std::shared_ptr<ASMTMarker> AssemblyObject::makeMbdMarker(std::string& name, Base::Placement& plc)
{
    auto mbdMarker = CREATE<ASMTMarker>::With();
    mbdMarker->setName(name);

    Base::Vector3d pos = plc.getPosition();
    mbdMarker->setPosition3D(pos.x, pos.y, pos.z);

    // TODO : replace with quaternion to simplify
    Base::Rotation rot = plc.getRotation();
    Base::Matrix4D mat;
    rot.getValue(mat);
    Base::Vector3d r0 = mat.getRow(0);
    Base::Vector3d r1 = mat.getRow(1);
    Base::Vector3d r2 = mat.getRow(2);
    mbdMarker->setRotationMatrix(r0.x, r0.y, r0.z, r1.x, r1.y, r1.z, r2.x, r2.y, r2.z);

    return mbdMarker;
}

std::vector<ObjRef> AssemblyObject::getDownstreamParts(
    App::DocumentObject* part,
    App::DocumentObject* joint
)
{
    if (!part) {
        return {};
    }

    // First we deactivate the joint
    bool state = false;
    if (joint) {
        state = getJointActivated(joint);
        setJointActivated(joint, false);
    }

    std::vector<App::DocumentObject*> joints = getJoints();

    std::vector<ObjRef> connectedParts = {{part, nullptr}};
    traverseAndMarkConnectedParts(part, connectedParts, joints);

    std::vector<ObjRef> downstreamParts;
    for (auto& parti : connectedParts) {
        if (!isPartConnected(parti.obj) && (parti.obj != part)) {
            downstreamParts.push_back(parti);
        }
    }

    if (joint) {
        setJointActivated(joint, state);
    }

    return downstreamParts;
}

App::DocumentObject* AssemblyObject::getUpstreamMovingPart(
    App::DocumentObject* part,
    App::DocumentObject*& joint,
    std::string& name,
    std::vector<App::DocumentObject*> excludeJoints
)
{
    if (!part || isPartGrounded(part)) {
        return nullptr;
    }

    excludeJoints.push_back(joint);

    joint = getJointOfPartConnectingToGround(part, name, excludeJoints);
    JointType jointType = getJointType(joint);
    if (jointType != JointType::Fixed) {
        return part;
    }

    part = getMovingPartFromRef(joint, name == "Reference1" ? "Reference2" : "Reference1");

    return getUpstreamMovingPart(part, joint, name);
}

double AssemblyObject::getObjMass(App::DocumentObject* obj)
{
    if (!obj) {
        return 0.0;
    }

    for (auto& pair : objMasses) {
        if (pair.first == obj) {
            return pair.second;
        }
    }
    return 1.0;
}

void AssemblyObject::setObjMasses(std::vector<std::pair<App::DocumentObject*, double>> objectMasses)
{
    objMasses = objectMasses;
}

std::vector<AssemblyLink*> AssemblyObject::getSubAssemblies()
{
    std::vector<AssemblyLink*> subAssemblies = {};

    App::Document* doc = getDocument();

    std::vector<DocumentObject*> assemblies = doc->getObjectsOfType(
        Assembly::AssemblyLink::getClassTypeId()
    );
    for (auto assembly : assemblies) {
        if (hasObject(assembly)) {
            subAssemblies.push_back(freecad_cast<AssemblyLink*>(assembly));
        }
    }

    return subAssemblies;
}

void AssemblyObject::ensureIdentityPlacements()
{
    std::vector<App::DocumentObject*> group = Group.getValues();
    for (auto* obj : group) {
        // When used in assembly, link groups must have identity placements.
        if (obj->isLinkGroup()) {
            auto* link = dynamic_cast<App::Link*>(obj);
            auto* pPlc = obj->getPlacementProperty();
            if (!pPlc || !link) {
                continue;
            }

            Base::Placement plc = pPlc->getValue();
            if (plc.isIdentity()) {
                continue;
            }

            pPlc->setValue(Base::Placement());
            obj->purgeTouched();

            // To keep the LinkElement positions, we apply plc to their placements
            std::vector<App::DocumentObject*> elts = link->ElementList.getValues();
            for (auto* elt : elts) {
                pPlc = elt->getPlacementProperty();
                pPlc->setValue(plc * pPlc->getValue());
                elt->purgeTouched();
            }
        }
    }
}

void AssemblyObject::syncGroundedJoints()
{
    if (App::GetApplication().isRestoring()) {
        return;
    }

    std::vector<App::DocumentObject*> groundedJoints = getGroundedJoints();
    std::map<App::DocumentObject*, App::DocumentObject*> groundedMap;
    for (auto gJoint : groundedJoints) {
        auto propObj = dynamic_cast<App::PropertyLink*>(gJoint->getPropertyByName("ObjectToGround"));
        if (propObj && propObj->getValue()) {
            groundedMap[propObj->getValue()] = gJoint;
        }
    }

    std::vector<App::DocumentObject*> allParts = getAssemblyComponents(this);

    for (auto part : allParts) {
        if (!part) {
            continue;
        }
        auto propPlc = part->getPlacementProperty();
        if (!propPlc) {
            continue;
        }

        bool isReadOnly = propPlc->isReadOnly();
        auto it = groundedMap.find(part);
        bool hasJoint = (it != groundedMap.end());

        // Create grounding joint if placement is locked but no joint exists
        if (isReadOnly && !hasJoint) {
            Base::PyGILStateLocker lock;
            try {
                std::string docName = getDocument()->getName();
                std::string asmName = getNameInDocument();
                std::string partName = part->getNameInDocument();
                std::string code = "import FreeCAD\n"
                                   "try:\n"
                                   "    import JointObject\n"
                                   "    import UtilsAssembly\n"
                                   "    doc = FreeCAD.getDocument('"
                    + docName
                    + "')\n"
                      "    asm = doc.getObject('"
                    + asmName
                    + "')\n"
                      "    part = doc.getObject('"
                    + partName
                    + "')\n"
                      "    jg = UtilsAssembly.getJointGroup(asm)\n"
                      "    if jg:\n"
                      "        j = jg.newObject('App::FeaturePython', 'GroundedJoint')\n"
                      "        JointObject.GroundedJoint(j, part)\n"
                      "        if hasattr(JointObject, 'ViewProviderGroundedJoint') and getattr(j, "
                      "'ViewObject', None):\n"
                      "            JointObject.ViewProviderGroundedJoint(j.ViewObject)\n"
                      "        j.recompute()\n"
                      "except Exception as e:\n"
                      "    FreeCAD.Console.PrintError(str(e) + '\\n')\n";
                Base::Interpreter().runString(code.c_str());
            }
            catch (...) {
            }
        }
        // Delete grounding joint if placement lock was lifted
        else if (!isReadOnly && hasJoint) {
            getDocument()->removeObject(it->second->getNameInDocument());
        }
    }
}

int AssemblyObject::numberOfComponents() const
{
    return getAssemblyComponents(this).size();
}

bool AssemblyObject::isEmpty() const
{
    return numberOfComponents() == 0;
}
