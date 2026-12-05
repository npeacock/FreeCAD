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
 * DrawViewDatum — TechDraw GD&T item 5, piece 2 (App data model).
 * Subclasses the piece-1 DrawViewAnchor, so the datum attaches through
 * the anchor scheme (AnchorFeature + AnchorElementKey +
 * AnchorFingerprint, fail-loud on mismatch) and never through
 * positional FaceN/EdgeN names.
 *
 *   DatumLetter — the datum's letter (A, B, C, ...). Empty at creation:
 *                 execute() auto-assigns the next free letter on the
 *                 datum's page (A then B then C...). A letter already
 *                 used by another datum on the same page is refused
 *                 with an error at recompute time — the object goes
 *                 Invalid, never silently stored wrong.
 *
 * The triangle + lettered box geometry is rendering (piece 3); the
 * data here is the letter + the anchor. The anchor runs in Plane
 * fingerprint mode (kind + type + plane normal + offset, area ignored),
 * because a datum face's identity is its plane, not its size.
 * Full ISO 5459 datum-system
 * rules (common datums A–B, datum targets, datum shift) are out of
 * v1 — the frame's DatumReferences list already holds common datums,
 * and this object must not make them impossible later.
 */

#ifndef TechDraw_DrawViewDatum_h_
#define TechDraw_DrawViewDatum_h_

#include <App/PropertyStandard.h>
#include <Mod/TechDraw/TechDrawGlobal.h>

#include "DrawViewAnchor.h"


namespace TechDraw
{

class TechDrawExport DrawViewDatum: public TechDraw::DrawViewAnchor
{
    PROPERTY_HEADER_WITH_OVERRIDE(TechDraw::DrawViewDatum);

public:
    DrawViewDatum();
    ~DrawViewDatum() override;

    // Empty at creation: auto-assigned (next free letter on the page)
    // by execute(). A duplicate letter on one page is refused.
    App::PropertyString DatumLetter;

    App::DocumentObjectExecReturn* execute() override;

    // Piece 4: without this, live-created datums get the generic
    // DrawView view provider (inherited from DrawView) instead of
    // ViewProviderDatum. Same one-line pattern as DrawViewBalloon.
    const char* getViewProviderName() const override
    {
        return "TechDrawGui::ViewProviderDatum";
    }
};

}  // namespace TechDraw

#endif  // TechDraw_DrawViewDatum_h_
