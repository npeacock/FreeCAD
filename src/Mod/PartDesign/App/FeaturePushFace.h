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

#ifndef PARTDESIGN_FEATUREPUSHFACE_H
#define PARTDESIGN_FEATUREPUSHFACE_H

#include <App/PropertyGeo.h>
#include <App/PropertyStandard.h>
#include <App/PropertyUnits.h>
#include "FeatureDressUp.h"

namespace PartDesign
{

/// PushFace — parametric direct editing: push/pull one face of a
/// solid along its normal by a signed distance. C++ port of the
/// Python prototype (`DirectEdit::PushFace`, Pieces 1-2).
///
/// A DressUp: `Base` (PropertyLinkSub) is the face reference,
/// `BaseFeature` the solid it belongs to (set by the Body, or by hand
/// for standalone use). Recompute builds the face prism (Piece 1
/// extrusion for planar faces, Piece 2 offset-surface prism otherwise)
/// and fuses it (Distance > 0, outward) or cuts it (Distance < 0,
/// inward) with the element-map-aware boolean, then refines
/// (removeSplitter equivalent). No UnifySameDomain step — it strips
/// the boolean's element map to 0 entries (Piece 1 §6.2).
///
/// Fail-loud contract (plan §6.1/§7): execute() returns an error —
/// never a stale or wrong solid — on a face re-resolution mismatch
/// (geometric fingerprint check), Distance = 0, an unbuildable prism,
/// an offset surface that self-intersects, an empty boolean result,
/// a non-single-solid result, or an invalid / non-closed result.
class PartDesignExport PushFace: public DressUp
{
    PROPERTY_HEADER_WITH_OVERRIDE(PartDesign::PushFace);

public:
    PushFace();

    /// Signed push distance along the face normal (+ outward, - inward).
    App::PropertyQuantity Distance;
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
    short mustExecute() const override;
    /// returns the type name of the view provider
    const char* getViewProviderName() const override
    {
        return "PartDesignGui::ViewProviderDressUp";
    }
    //@}
};

}  // namespace PartDesign

#endif  // PARTDESIGN_FEATUREPUSHFACE_H
