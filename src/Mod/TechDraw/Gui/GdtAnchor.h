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
 *   This library  is distributed in the hope that it will be useful,     *
 *   but WITHOUT ANY WARRANTY; without even the implied warranty of        *
 *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the         *
 *   GNU Library General Public License for more details.                  *
 *                                                                         *
 *   You should have received a copy of the GNU Library General Public     *
 *   License along with the FreeCAD source code.                           *
 *                                                                         *
 ***************************************************************************/

/*
 * GdtAnchor — TechDraw GD&T item 5, piece 4 (placement UX).
 *
 * Resolves a GD&T anchor from the user's selection: a model-feature
 * subelement (Face/Edge/Vertex on a Part feature, or on a PartDesign
 * Body — in which case the Body's Tip owns the element map) plus the
 * DrawViewPart the frame/datum is displayed on. The anchor identity
 * is the piece-1 scheme (AnchorFeature + AnchorElementKey +
 * AnchorFingerprint, fail-loud) — the element-map key is looked up
 * here, the fingerprint is adopted by the App object's first execute
 * (piece 1: an empty stored fingerprint is adopted, never invented
 * by the GUI). Positional EdgeN names are never stored as identity:
 * the indexed subname is only the lookup key into the element map.
 *
 * What this refuses (fail loud, no object is created):
 *   - no model subelement selected, or the selection is a projected
 *     2D edge on a DrawViewPart (a 2D edge carries no 3D element-map
 *     identity — select the face/edge on the 3D feature instead);
 *   - the selected subelement has no element-map key in the feature;
 *   - a datum asked for a non-face (datums attach to faces);
 *   - no DrawViewPart to display on (none selected and not exactly
 *     one in the document).
 */

#ifndef TECHDRAWGUI_GDTANCHOR_H
#define TECHDRAWGUI_GDTANCHOR_H

#include <string>

#include <Mod/TechDraw/TechDrawGlobal.h>

namespace App
{
class DocumentObject;
}

namespace TechDraw
{
class DrawPage;
class DrawViewPart;
}

namespace TechDrawGui
{

struct GdtAnchorSelection
{
    App::DocumentObject* feature = nullptr;  // model feature owning the element map
    std::string subName;                     // indexed subelement name, e.g. "Face7"
    std::string elementKey;                  // element-map key for subName
    TechDraw::DrawViewPart* view = nullptr;  // anchor view (display only)
    TechDraw::DrawPage* page = nullptr;      // page owning the view
};

// Resolve the anchor from the current GUI selection. Returns false
// (with a human-readable reason in `error`) when the anchor cannot
// be resolved — the caller must refuse, never create an unanchored
// frame/datum. `datumOnly` restricts the subelement to faces.
TechDrawGuiExport bool resolveGdtAnchorFromSelection(GdtAnchorSelection& out,
                                                     bool datumOnly,
                                                     std::string& error);

// True when the named subelement of the feature is a planar face
// (the datum anchor runs in Plane fingerprint mode, piece 2, and
// refuses non-planar elements at recompute — pre-check here so the
// datum command refuses before creating anything).
TechDrawGuiExport bool gdtSubElementIsPlanarFace(App::DocumentObject* feature,
                                                 const std::string& subName);

}  // namespace TechDrawGui

#endif  // TECHDRAWGUI_GDTANCHOR_H
