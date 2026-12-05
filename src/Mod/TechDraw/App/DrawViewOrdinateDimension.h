/***************************************************************************
 *   Copyright (c) 2026 Neal Peacock                                       *
 *                                                                         *
 *   This file is part of the FreeCAD CAx development system.              *
 *                                                                         *
 *   This library is free software; you can redistribute it and/or         *
 *   modify it under the terms of the GNU Library General Public           *
 *   License as published by the Free Software Foundation; either          *
 *   version 2 of the License, or (at your option) any later version.      *
 *                                                                         *
 *   This library  is distributed in the hope that it is useful,           *
 *   but WITHOUT ANY WARRANTY; without even the implied warranty of        *
 *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the         *
 *   GNU Library General Public License for more details.                  *
 *                                                                         *
 *   You should have received a copy of the GNU Library General Public     *
 *   License along with the FreeCAD source code.                           *
 *                                                                         *
 ***************************************************************************/

/*
 * DrawViewOrdinateDimension — TechDraw GD&T item 5, piece 5.
 *
 * A real ordinate dimension object (issue #6587, open since 2022):
 * one measured offset of a model feature from a single zero origin
 * vertex, in X or Y. An ordinate SET is N such objects sharing one
 * origin anchor (same OriginFeature + OriginElementKey). This replaces
 * the old label convention (Gui/CommandExtensionDims.cpp: a series of
 * ordinary DistanceX/Y dimensions sharing one origin vertex, with the
 * origin held only by convention) with real objects whose identity is
 * the piece-1 anchor scheme.
 *
 * Design (decided on evidence, see TechDraw-Piece5-Results.md):
 * - SUBCLASS of DrawViewDimension, not a standalone object. One
 *   ordinate member is one measured value, exactly the base class's
 *   single-value model (Type DistanceX/DistanceY, getDimValue,
 *   formatting, tolerances, ViewProviderDimension rendering). A
 *   standalone object would duplicate the whole dimension value
 *   computation and rendering path for no benefit. The set-ness lives
 *   in the shared origin anchor, not in a container object.
 * - The anchor bookkeeping does NOT fit the base class (it needs TWO
 *   anchors, origin + target, while DrawViewDimension holds only
 *   positional References2D/3D), so the subclass carries its own
 *   Origin and Target properties and resolves them through the shared
 *   DrawViewAnchor::resolveAnchor() (piece 1 discipline: element-map
 *   key + geometric fingerprint + fail loud, never positional EdgeN
 *   names, never a silent re-point).
 * - Value path (LandmarkDimension pattern, not the base execute()):
 *   execute() resolves both anchors, projects the two resolved
 *   elements' representative points (vertex: its point; edge/face:
 *   centre of gravity) into the anchor view, and sets the linear
 *   points directly. The displayed value is then the base class's
 *   projected DistanceX/Y of those points. References3D is synced to
 *   the resolved indexed names and References2D holds the empty
 *   view-only companion entry (piece-1 outcome 1: the companion is
 *   what lets getViewPart()/checkReferences2D() pass for a 3D
 *   dimension), so getDimValue()/getText() work in both MeasureTypes
 *   and the object renders through ViewProviderDimension.
 * - Ordinate style (piece 5 decision): ASME Y14.5 rectangular
 *   coordinate dimensioning without dimension lines (leader + value,
 *   zero at the origin) — the #6587 thread's only cited standard is
 *   ASME Y14.5-2018 and its reference image is the ASME-style
 *   ordinate. ISO 129-1:2018 "running dimensioning" is the ISO
 *   analogue (same tolerance meaning, different presentation). v1
 *   ships the App object + values; the ASME leader-only rendering
 *   (QGIViewOrdinateDimension + zero marker) and a Gui command to
 *   create a set are a follow-on, recorded in the results doc.
 * - Representative point: the ordinate of an edge/face is defined by
 *   its centre of gravity. For the gate's right edge (parallel to Y)
 *   every point on the edge has the same X, so the definition is
 *   exact there; for a general slanted edge it is a documented
 *   convention, not a silently different quantity.
 */

#ifndef TechDraw_DrawViewOrdinateDimension_h_
#define TechDraw_DrawViewOrdinateDimension_h_

#include <App/DocumentObject.h>
#include <App/PropertyLinks.h>
#include <App/PropertyStandard.h>
#include <App/PropertyGeo.h>
#include <Mod/TechDraw/TechDrawGlobal.h>

#include <string>

#include "DrawViewDimension.h"

namespace TechDraw
{

class TechDrawExport DrawViewOrdinateDimension: public TechDraw::DrawViewDimension
{
    PROPERTY_HEADER_WITH_OVERRIDE(TechDraw::DrawViewOrdinateDimension);

public:
    DrawViewOrdinateDimension();
    ~DrawViewOrdinateDimension() override;

    // -- ordinate identity (inputs, set at creation) --
    // Origin: the single zero vertex the set is measured from.
    App::PropertyLink OriginFeature;
    App::PropertyString OriginElementKey;
    App::PropertyString OriginFingerprint;
    // Target: the feature whose offset from the origin is measured.
    App::PropertyLink TargetFeature;
    App::PropertyString TargetElementKey;
    App::PropertyString TargetFingerprint;
    // The DrawViewPart the ordinate is displayed on.
    App::PropertyLink AnchorView;
    // Measured direction: X (Type DistanceX) or Y (Type DistanceY).
    App::PropertyEnumeration Direction;

    // -- resolution outputs (written by execute()) --
    App::PropertyString ResolvedOrigin;   // indexed name, e.g. "Vertex1"
    App::PropertyInteger ResolvedOriginSlot;  // 0-based slot (-1 = unresolved)
    App::PropertyString ResolvedTarget;   // indexed name, e.g. "Edge3"
    App::PropertyInteger ResolvedTargetSlot;  // 0-based slot (-1 = unresolved)
    App::PropertyFloat OrdinateValue;  // measured offset from the origin, mm

    App::DocumentObjectExecReturn* execute() override;

    static const char* DirectionEnums[];
};

}  // namespace TechDraw
#endif  // TechDraw_DrawViewOrdinateDimension_h_
