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
 * DrawViewFeatureControlFrame — TechDraw GD&T item 5, piece 2 (App data
 * model). Subclasses the piece-1 DrawViewAnchor, so the leader attaches
 * through the anchor scheme (AnchorFeature + AnchorElementKey +
 * AnchorFingerprint, fail-loud on mismatch) and never through positional
 * EdgeN names.
 *
 * Semantic data lives here, never in pixels, so a future PMI workbench
 * can consume it (plan §5, approach D deferred, not rejected):
 *
 *   Symbol            — one of all 14 ISO 1101 characteristics.
 *   ToleranceValue    — tolerance-zone width, a length in mm (> 0).
 *   DiameterSymbol    — None | Diameter (⌀) | SphericalDiameter (S⌀).
 *   MaterialModifier  — None | MaximumMaterial (Ⓜ) | LeastMaterial (Ⓛ)
 *                       | ProjectedToleranceZone (Ⓟ), on the tolerance.
 *   DatumReferences   — LIST of datum references, up to 3 datum letters
 *                       in total, each entry "A", "A:M", "A-B" or
 *                       "A-B:M". A list, not a fixed A/B/C triple, so
 *                       full ISO 5459 common datums (A–B) and datum
 *                       targets stay representable later. Datum
 *                       modifiers are Ⓜ/Ⓛ only — a projected zone (Ⓟ)
 *                       is not a datum modifier and is refused there.
 *   ExtraRows         — rows 2..3 of a multi-row frame (up to 3 rows
 *                       total, per LiberoDraft's dialog), one encoded
 *                       string per row:
 *                       "Symbol|Tolerance|DiameterSymbol|MaterialModifier|DatumRefs"
 *                       with DatumRefs comma-separated ("A:M,B").
 *                       v1 rendering verifies single-row only.
 *   RowCount, FrameText — outputs: row count and a canonical text form
 *                       ("⌖ ⌀0.10 Ⓜ | A | B") for diagnosis / export
 *                       checks. The real rendering (piece 3) draws
 *                       compartments from the properties above.
 *
 * Validation (v1 subset only — position, flatness, perpendicularity,
 * parallelism, profile of a surface): the tolerance must be > 0;
 * position / perpendicularity / parallelism require at least one datum
 * reference; flatness (a form tolerance) takes none. Any other symbol
 * is stored with generic checks only (known symbol, tolerance > 0,
 * at most 3 datum letters, valid modifiers) — its tolerance-zone
 * validation is out of v1, recorded in TechDraw-Piece2-Results.md.
 * A failed validation logs a console error and throws, so the object
 * goes Invalid with an error, never silently stored wrong.
 */

#ifndef TechDraw_DrawViewFeatureControlFrame_h_
#define TechDraw_DrawViewFeatureControlFrame_h_

#include <App/PropertyLinks.h>
#include <App/PropertyStandard.h>
#include <App/PropertyUnits.h>
#include <Mod/TechDraw/TechDrawGlobal.h>

#include "DrawViewAnchor.h"


namespace TechDraw
{

class TechDrawExport DrawViewFeatureControlFrame: public TechDraw::DrawViewAnchor
{
    PROPERTY_HEADER_WITH_OVERRIDE(TechDraw::DrawViewFeatureControlFrame);

public:
    DrawViewFeatureControlFrame();
    ~DrawViewFeatureControlFrame() override;

    // -- primary row (row 1) --
    App::PropertyEnumeration Symbol;           // all 14 ISO 1101 characteristics
    App::PropertyDistance ToleranceValue;      // tolerance-zone width, mm, must be > 0
    App::PropertyEnumeration DiameterSymbol;   // None | Diameter | SphericalDiameter
    App::PropertyEnumeration MaterialModifier; // None | MaximumMaterial | LeastMaterial | ProjectedToleranceZone
    App::PropertyStringList DatumReferences;   // up to 3 datum letters, e.g. "A", "A:M", "A-B"

    // -- multi-row frames: rows 2..3, encoded, one entry per row --
    App::PropertyStringList ExtraRows; // "Symbol|Tolerance|DiameterSymbol|MaterialModifier|DatumRefs"

    // -- outputs (written by execute()) --
    App::PropertyInteger RowCount;   // 1 + ExtraRows.size()
    App::PropertyString FrameText;   // canonical text form, e.g. "⌖ ⌀0.10 Ⓜ | A | B"

    App::DocumentObjectExecReturn* execute() override;

    // Piece 4: without this, live-created frames get the generic
    // DrawView view provider (inherited from DrawView) and the Gui
    // command cannot reach ViewProviderFeatureControlFrame to open
    // the task panel. Same one-line pattern as DrawViewBalloon.
    const char* getViewProviderName() const override
    {
        return "TechDrawGui::ViewProviderFeatureControlFrame";
    }

    static const char* SymbolEnums[];
    static const char* DiameterSymbolEnums[];
    static const char* MaterialModifierEnums[];
};

}  // namespace TechDraw

#endif  // TechDraw_DrawViewFeatureControlFrame_h_
