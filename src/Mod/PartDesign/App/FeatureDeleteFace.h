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

#ifndef PARTDESIGN_FEATUREDELETEFACE_H
#define PARTDESIGN_FEATUREDELETEFACE_H

#include <App/PropertyGeo.h>
#include <App/PropertyStandard.h>
#include "FeatureDressUp.h"

namespace PartDesign
{

/// DeleteFace — parametric face removal with healing. C++ port of the
/// Python prototype (`DirectEdit::DeleteFace`, Piece 3), on the same
/// DressUp shape as upstream's `PartDesign::Defeaturing` (PR #29616,
/// 26.3) — `Base` (PropertyLinkSub) is the face reference,
/// `BaseFeature` the solid it belongs to.
///
/// Recompute is `BRepAlgoAPI_Defeaturing` on the base shape
/// (`TopoShape::defeaturing`), then refine (removeSplitter
/// equivalent). No UnifySameDomain step (Piece 1 §6.2).
///
/// Fail-loud contract, stricter than upstream's Defeaturing (which
/// returns the unchanged solid on a silent no-op): execute() returns
/// an error — never a stale or wrong solid — on an unresolvable face
/// link, a fingerprint mismatch, defeaturing failing or returning a
/// null / empty / non-single-solid result, an invalid or non-closed
/// result, the deleted face still present in the result, or the
/// result geometrically identical to the input.
class PartDesignExport DeleteFace: public DressUp
{
    PROPERTY_HEADER_WITH_OVERRIDE(PartDesign::DeleteFace);

public:
    DeleteFace();

    /// Geometric fingerprint of the face at record time (plan §6.1).
    App::PropertyString FaceSurfaceType;
    App::PropertyFloat FaceArea;
    App::PropertyVector FaceCenter;
    App::PropertyVector FaceNormal;
    App::PropertyVector FaceAxis;
    App::PropertyVector FaceAxisCenter;
    App::PropertyFloat FaceRadius;
    App::PropertyFloat FaceSemiAngle;

    /** @name methods override feature */
    //@{
    /// recalculate the feature
    App::DocumentObjectExecReturn* execute() override;
    /// returns the type name of the view provider
    const char* getViewProviderName() const override
    {
        return "PartDesignGui::ViewProviderDressUp";
    }
    //@}
};

}  // namespace PartDesign

#endif  // PARTDESIGN_FEATUREDELETEFACE_H
