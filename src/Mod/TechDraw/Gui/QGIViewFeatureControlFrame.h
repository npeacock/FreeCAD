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
 * QGIViewFeatureControlFrame — TechDraw GD&T item 5, piece 3 (rendering).
 *
 * Scene item for TechDraw::DrawViewFeatureControlFrame: one row (or up
 * to three rows) of compartments — symbol cell, tolerance cell, one
 * datum cell per datum reference — plus a leader from the frame to the
 * projected position of the anchored 3D feature.
 *
 * Structure follows the DrawTileWeld tile pattern (one item per
 * compartment, assembled into a frame), but the "fragments" are NOT
 * SVG files: the ISO 1101 symbol glyphs are Unicode text (the same
 * glyphs the App object writes into FrameText), rendered through the
 * TechDraw text font with Qt per-character fallback. An SVG fragment
 * item exports as paths, not <text>, so it could not satisfy the
 * piece-3 gate (exported SVG must contain the frame text as <text>);
 * the font probe in TechDraw-Piece3-Results.md shows all 14 glyphs
 * legible through this pipeline, including the three osifont lacks
 * (perpendicularity, parallelism, cylindricity — covered by Qt
 * fallback to DejaVu). No glyph is copied from SOLIDSO / LiberoDraft
 * or any proprietary source: the glyphs are font text (osifont, LGPL,
 * shipped in-tree; DejaVu, system font).
 *
 * Rendering is display only: symbol, tolerance, modifiers and datum
 * references are read from the App object's properties every draw;
 * nothing semantic is stored here. The leader is display only too —
 * the anchor identity stays in the App object (AnchorFeature +
 * AnchorElementKey + AnchorFingerprint); the leader end is the
 * App-computed ProjectedPoint of the resolved element in the anchor
 * view.
 *
 * Position convention (same as dimensions): DrawView X/Y are the
 * frame's top-left corner in the anchor view's local millimetres
 * (y-up, unscaled — the view scale is applied to the projected
 * anchor point only). The leader attaches at the midpoint of the
 * frame's left edge.
 */

#ifndef DRAWINGGUI_QGIVIEWFEATURECONTROLFRAME_H
#define DRAWINGGUI_QGIVIEWFEATURECONTROLFRAME_H

#include <Mod/TechDraw/TechDrawGlobal.h>

#include <QFont>
#include <QGraphicsItem>
#include <QPainterPath>
#include <QPointF>

#include "QGIUserTypes.h"
#include "QGIView.h"

namespace TechDraw
{
class DrawViewFeatureControlFrame;
}

namespace TechDrawGui
{
class QGIArrow;
class QGIPrimPath;
class QGCustomText;
class ViewProviderFeatureControlFrame;

class TechDrawGuiExport QGIViewFeatureControlFrame: public QGIView
{
    Q_OBJECT

public:
    enum {Type = UserType::QGIViewFeatureControlFrame};

    explicit QGIViewFeatureControlFrame();
    ~QGIViewFeatureControlFrame() override = default;

    int type() const override { return Type; }
    void updateView(bool update = false) override;
    void draw() override;
    void drawBorder() override {}  // frames have no border/label decorations

    TechDraw::DrawViewFeatureControlFrame* getFeature();

    // ISO 1101 symbol glyph (Unicode text), same mapping as the App
    // object's FrameText. Total runout has no single Unicode glyph;
    // the text approximation is two runout arrows.
    static QString symbolGlyph(const std::string& symbol);
    static QString modifierGlyph(const std::string& modifier);
    // Tolerance formatting, same rule as App (%.4f, trailing zeros
    // stripped but at least two decimals kept, so 0.10 stays "0.10").
    static std::string formatTolerance(double value);

protected:
    struct RowCells
    {
        std::string symbol;       // e.g. "Position"
        double tolerance = 0.0;   // mm
        std::string diameter;     // "None" | "Diameter" | "SphericalDiameter"
        std::string modifier;     // "None" | "MaximumMaterial" | ...
        std::vector<std::string> datums;  // display texts, e.g. "A", "A-B", "A" + modifier glyph
    };
    std::vector<RowCells> getRows(TechDraw::DrawViewFeatureControlFrame* frame);

    void clearTexts();
    QGCustomText* makeText(const QString& text, const QFont& font, const QColor& color);

    double getCellHeight() const { return m_cellHeight; }

private:
    QGIPrimPath* m_framePath;   // compartment boxes + dividers
    QGIPrimPath* m_leaderPath;  // leader line frame -> anchored feature
    QGIArrow* m_arrow;          // arrowhead at the anchored end of the leader
    std::vector<QGCustomText*> m_texts;  // compartment texts, rebuilt each draw

    QFont m_font;        // tolerance / datum text font
    QFont m_symbolFont;  // symbol-glyph font (larger)
    double m_lineWidth = 0.0;  // scene units
    double m_cellHeight = 0.0; // scene units
    double m_pad = 0.0;        // scene units, cell text padding
};

}  // namespace TechDrawGui

#endif  // DRAWINGGUI_QGIVIEWFEATURECONTROLFRAME_H
