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
 * QGIViewDatum — TechDraw GD&T item 5, piece 3 (rendering).
 *
 * Scene item for TechDraw::DrawViewDatum: the ISO 5459 datum feature
 * symbol — a filled triangle whose tip touches the datum feature,
 * with a lettered box sitting on the triangle's base — plus a leader
 * from the triangle tip to the projected position of the anchored
 * 3D feature (the App-computed ProjectedPoint in the anchor view).
 *
 * Rendering is display only: the letter comes from the App object's
 * DatumLetter property; the triangle/box/leader geometry is drawn
 * here from that letter and the anchor point. No arrowhead: per
 * ISO 5459 the triangle itself is the pointer.
 *
 * Position convention (same as dimensions): DrawView X/Y are the
 * triangle tip in the anchor view's local millimetres (y-up,
 * unscaled). The triangle points down onto the feature (tip at
 * X/Y, base above it); the letter box sits on the base.
 */

#ifndef DRAWINGGUI_QGIVIEWDATUM_H
#define DRAWINGGUI_QGIVIEWDATUM_H

#include <Mod/TechDraw/TechDrawGlobal.h>

#include <QFont>
#include <QGraphicsItem>
#include <QPainterPath>
#include <QPointF>

#include "QGIUserTypes.h"
#include "QGIView.h"

namespace TechDraw
{
class DrawViewDatum;
}

namespace TechDrawGui
{
class QGIPrimPath;
class QGCustomText;
class ViewProviderDatum;

class TechDrawGuiExport QGIViewDatum: public QGIView
{
    Q_OBJECT

public:
    enum {Type = UserType::QGIViewDatum};

    explicit QGIViewDatum();
    ~QGIViewDatum() override = default;

    int type() const override { return Type; }
    void updateView(bool update = false) override;
    void draw() override;
    void drawBorder() override {}  // datum symbols have no border/label decorations

    TechDraw::DrawViewDatum* getFeature();

private:
    QGIPrimPath* m_trianglePath;  // filled triangle, tip on the feature
    QGIPrimPath* m_boxPath;       // lettered box on the triangle base
    QGIPrimPath* m_leaderPath;    // leader line tip -> anchored feature
    QGCustomText* m_letterText;   // datum letter, centred in the box

    QFont m_font;
    double m_lineWidth = 0.0;  // scene units
    double m_cellSize = 0.0;   // scene units (triangle height == box side)
};

}  // namespace TechDrawGui

#endif  // DRAWINGGUI_QGIVIEWDATUM_H
