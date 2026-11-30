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

#ifndef PARTDESIGN_DIRECTEDIT_H
#define PARTDESIGN_DIRECTEDIT_H

#include <string>

#include <TopoDS_Face.hxx>
#include <TopoDS_Shape.hxx>

#include <Base/Vector3D.h>

namespace Part
{
class TopoShape;
}

namespace App
{
class DocumentObject;
}

namespace PartDesign
{

/// Shared helpers for the direct-editing features (PushFace,
/// DeleteFace). C++ port of the Python prototype in
/// `direct-editing/DirectEdit/DirectEdit.py` (Pieces 1-3 + 6); the
/// behaviour contracts are identical — same fingerprint tolerances,
/// same fail-loud rules, same prism construction, same trim
/// construction — so the Piece 1-3 gate numbers must reproduce
/// exactly and the Piece 6 trim numbers must match the Python
/// prototype's.
///
/// Nothing here touches the GUI. This module links only Part +
/// FreeCADApp (see src/Mod/PartDesign/App/CMakeLists.txt).
namespace DirectEdit
{

/// Geometric fingerprint of a face at record time (plan §6.1
/// mitigation). Stored on the feature as plain properties
/// (FaceSurfaceType, FaceArea, FaceCenter, FaceNormal, FaceAxis,
/// FaceAxisCenter, FaceRadius, FaceSemiAngle) so recompute can verify
/// the referenced face re-resolved to the same face and fail loudly
/// instead of editing a different one.
struct Fingerprint
{
    std::string surfaceType;  // e.g. "Part::GeomPlane"
    double area = 0.0;
    Base::Vector3d com;        // centre of mass
    Base::Vector3d normal;     // normal at UV (0, 0)
    Base::Vector3d axis;       // cylinder/cone axis direction
    Base::Vector3d axisCenter; // a point on the axis (Surface.Center)
    double radius = 0.0;       // cylinder/cone radius
    double semiAngle = 0.0;    // cone semi-angle (rad)
};

/// Tolerances — identical to the Python prototype.
inline constexpr double areaRelTol = 0.001;  // 0.1% of recorded area
inline constexpr double comPerpTol = 0.01;   // mm, CoM drift perpendicular to normal
inline constexpr double normalDotMin = 0.999;
inline constexpr double axisDotMin = 0.999;
inline constexpr double axisLineTol = 0.05;  // mm, axis-line perpendicular drift
inline constexpr double semiAngleTol = 0.001;  // rad
inline constexpr double offsetTol = 1e-6;      // mm, makeOffsetShape tolerance
inline constexpr double noopVolTol = 0.01;     // mm^3, DeleteFace identical-result tripwire
inline constexpr double deleteComTol = 0.05;   // mm, DeleteFace still-present CoM match
inline constexpr double deleteRadiusTol = 0.001;  // mm, DeleteFace still-present radius match
inline constexpr double trimDotTol = 1e-4;     // |neighbour normal . push normal| above
                                               // this means the neighbour needs trim
inline constexpr double trimDetTol = 1e-9;     // triple-plane intersection degeneracy
inline constexpr double trimCoincideTol = 1e-6;  // mm, two new wire vertices this close
                                               // means a neighbour vanishes

/// Surface-type string in the Python prototype's vocabulary
/// ("Part::GeomPlane", ...). Used for the stored fingerprint and for
/// the planar / cylindrical / conical dispatch.
std::string surfaceTypeName(const TopoDS_Face& face);

/// Fingerprint of a face, read from the geometry.
Fingerprint fingerprintOf(const TopoDS_Face& face);

/// Compare a stored fingerprint against a resolved face. Returns an
/// empty string if it is the same face, else a human-readable reason.
/// Planar / other faces: surface type, area (0.1%), normal, and CoM
/// perpendicular to the recorded normal must match; drift ALONG the
/// normal is the same face moved by an upstream push and must NOT
/// trip the check. Cylindrical / conical faces: identity is the axis
/// (direction, axis line, cone semi-angle); area and CoM are NOT
/// checked — the radius IS the pushed dimension.
std::string fingerprintMismatch(const Fingerprint& stored, const TopoDS_Face& face);

/// Read the fingerprint properties off a feature object.
Fingerprint readFingerprint(const App::DocumentObject* obj);
/// True if the feature already carries a recorded fingerprint.
bool hasFingerprint(const App::DocumentObject* obj);
/// Write a fingerprint to the feature's properties.
void writeFingerprint(App::DocumentObject* obj, const Fingerprint& fp);

/// Face helpers (mirrors of the Python prototype's small functions).
double faceArea(const TopoDS_Face& face);
Base::Vector3d faceCenterOfMass(const TopoDS_Face& face);
/// Outward normal at (u, v).
Base::Vector3d faceNormalAt(const TopoDS_Face& face, double u, double v);
/// Point on the face at the middle of its parameter range.
Base::Vector3d faceMidPoint(const TopoDS_Face& face);
void faceParameterRange(
    const TopoDS_Face& face,
    double& u0,
    double& u1,
    double& v0,
    double& v1
);

/// Build the push prism for `face` moved by `distance` along its
/// normal: the Piece 1 extrusion for planar faces, the Piece 2
/// offset-surface prism (offset surface + side walls) for every other
/// face type. `baseShape` is the solid the face belongs to (used only
/// to tell seam edges from real boundaries). Throws Base::ValueError
/// with a "PushFace: ..." message on anything unbuildable — never
/// returns a wrong prism.
TopoDS_Shape buildPrism(
    const TopoDS_Shape& baseShape,
    const TopoDS_Face& face,
    double distance
);

/// DeleteFace silent-no-op detector: the name of a face in
/// `result` that is still the face described by `stored` (strict
/// fingerprint match: full centre of mass within deleteComTol and,
/// for cylinder/cone faces, radius within deleteRadiusTol — a delete
/// does not move the face, so no along-normal drift is allowed), or
/// an empty string if the face is genuinely gone.
std::string deleteFaceStillPresent(
    const Part::TopoShape& result,
    const Fingerprint& stored
);

/// Piece 6 trim: does pushing `face` need neighbour trim? Planar
/// pushed faces only; any other face type returns false (the trim
/// path does not apply to it and the prism path is used unchanged).
/// For a planar face, each neighbour sharing an edge is sampled AT
/// points on the shared edge (never at the neighbour's mid-UV: a
/// cylindrical neighbour's mid-UV normal is an arbitrary radial
/// direction, while the normal at the shared edge is what the trim
/// actually sees). If any sample has |n_neighbour . n_push| >
/// trimDotTol, the neighbour is angled to the push and the boolean
/// would leave a step — trim is required. `detail` describes the
/// worst sample (or why the detector could not sample). An
/// unsampleable neighbour is reported as trim-required: fail loud,
/// never silently take the prism path.
bool trimRequired(
    const TopoDS_Shape& baseShape,
    const TopoDS_Face& face,
    std::string& detail
);

/// Result of the Piece 6 trim-loft construction (ThruSections
/// rebuild): the gap solid between the pushed face and its
/// re-trimmed position, plus the re-trimmed face's area and moved
/// plane, for the topology contract in FeaturePushFace::execute.
struct TrimResult
{
    TopoDS_Shape solid;            // gap solid (old wire -> new wire)
    double newFaceArea = 0.0;      // area of the re-trimmed moved face
    Base::Vector3d newPlanePoint;  // a point on the moved plane P'
    Base::Vector3d newNormal;      // push normal (= moved plane normal)
};

/// Build the Piece 6 trim gap solid for `face` moved by `distance`
/// along its normal: the moved face's wire is re-trimmed by triple
/// plane intersection (moved plane + the two neighbour planes
/// meeting at each wire vertex), the gap between the old and new
/// wires is lofted with BRepOffsetAPI_ThruSections (ruled), and
/// coplanar loft walls are rebuilt as true planes so the refine
/// step can merge them with the neighbour faces. Scope: planar
/// pushed face, planar neighbours, single (outer) wire, topology
/// preserved. Throws Base::ValueError with a "PushFace: trim: ..."
/// message on anything unbuildable — a trim that changes topology
/// (a neighbour vanishing, a fin below the solid) is refused loudly,
/// never approximated.
TrimResult buildTrimLoft(
    const TopoDS_Shape& baseShape,
    const TopoDS_Face& face,
    double distance
);

/// Total area of `result` faces lying in the moved plane P' (normal
/// parallel to `normal`, plane offset within 1e-4 mm) — the moved-face
/// half of the Piece 6 topology contract.
double movedFaceAreaIn(
    const Part::TopoShape& result,
    const Base::Vector3d& planePoint,
    const Base::Vector3d& normal
);

}  // namespace DirectEdit
}  // namespace PartDesign

#endif  // PARTDESIGN_DIRECTEDIT_H
