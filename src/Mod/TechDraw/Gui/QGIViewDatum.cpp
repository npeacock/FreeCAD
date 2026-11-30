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

#include <QFontMetricsF>
#include <QGraphicsScene>
#include <QTextDocument>

#include <Base/Console.h>
#include <Mod/TechDraw/App/DrawViewDatum.h>
#include <Mod/TechDraw/App/LineGroup.h>
#include <Mod/TechDraw/App/Preferences.h>

#include "QGIPrimPath.h"
#include "QGCustomText.h"
#include "QGIViewDatum.h"
#include "Rez.h"
#include "ViewProviderDatum.h"
#include "ZVALUE.h"


using namespace TechDraw;
using namespace TechDrawGui;

QGIViewDatum::QGIViewDatum()
{
    setCacheMode(QGraphicsItem::NoCache);
    setFlag(ItemIsSelectable, true);
    setAcceptHoverEvents(true);
    // Paint above the anchor view's faces (ZVALUE::FACE), like a
    // dimension does; at the default Z 0 the symbol was hidden under
    // the bracket face wherever the two overlapped.
    setZValue(ZVALUE::DIMENSION);

    m_trianglePath = new QGIPrimPath();
    m_trianglePath->setParentItem(this);
    m_trianglePath->setZValue(ZVALUE::DIMENSION);
    m_boxPath = new QGIPrimPath();
    m_boxPath->setParentItem(this);
    m_boxPath->setZValue(ZVALUE::DIMENSION);
    m_leaderPath = new QGIPrimPath();
    m_leaderPath->setParentItem(this);
    m_leaderPath->setZValue(ZVALUE::DIMENSION);
    m_letterText = new QGCustomText(this);
    m_letterText->setTightBounding(true);
    m_letterText->setZValue(ZVALUE::DIMENSION);
}

TechDraw::DrawViewDatum* QGIViewDatum::getFeature()
{
    return dynamic_cast<TechDraw::DrawViewDatum*>(getViewObject());
}

namespace
{

// Centre a text item on its ink, not its layout rect -- same note as
// QGIViewFeatureControlFrame::centreOnInk (duplicated here; the two
// items share no base).
void centreOnInk(QGCustomText* item, const QFont& font, const QPointF& centre)
{
    QFontMetricsF fm(font);
    QRectF tight = fm.tightBoundingRect(item->toPlainText());
    if (tight.isNull()) {
        item->centerAt(centre);
        return;
    }
    double margin = item->document()->documentMargin();
    QPointF inkCentre(margin + tight.x() + tight.width() / 2.0,
                      margin + fm.ascent() + tight.y() + tight.height() / 2.0);
    item->setPos(centre - inkCentre);
}

}  // namespace

void QGIViewDatum::updateView(bool update)
{
    Q_UNUSED(update);
    draw();
}

void QGIViewDatum::draw()
{
    prepareGeometryChange();

    auto* datum = getFeature();
    if (!datum || datum->isRestoring()) {
        hide();
        return;
    }

    auto* vp = dynamic_cast<ViewProviderDatum*>(getViewProvider(getViewObject()));

    std::string fontName = vp ? vp->Font.getValue() : Preferences::labelFont();
    double fontSizeMm = vp ? vp->Fontsize.getValue() : Preferences::dimFontSizeMM();
    double lineWidthMm = vp ? vp->LineWidth.getValue()
                            : TechDraw::LineGroup::getDefaultWidth("Thin");
    QColor color = prefNormalColor();
    if (vp) {
        Base::Color fcColor = Preferences::getAccessibleColor(vp->Color.getValue());
        color = fcColor.asValue<QColor>();
        setNormalColor(color);
    }

    m_font.setFamily(QString::fromUtf8(fontName.c_str()));
    m_font.setPixelSize(exactFontSize(fontName, fontSizeMm));
    // Triangle height == letter-box side; both scale with the font.
    m_cellSize = Rez::guiX(fontSizeMm * 2.0);
    m_lineWidth = Rez::guiX(lineWidthMm);
    double s = m_cellSize;

    // --- filled triangle: tip at the local origin (the DrawView X/Y),
    // base above it. Per ISO 5459 the triangle itself is the pointer,
    // so there is no arrowhead on the leader. ---
    QPainterPath triangle;
    triangle.moveTo(0.0, 0.0);
    triangle.lineTo(-s / 2.0, -s);
    triangle.lineTo(s / 2.0, -s);
    triangle.closeSubpath();
    m_trianglePath->setPath(triangle);
    m_trianglePath->setNormalColor(color);
    m_trianglePath->setWidth(m_lineWidth);
    m_trianglePath->setFill(color, Qt::SolidPattern);
    m_trianglePath->show();

    // --- letter box on the triangle base ---
    QPainterPath box;
    box.addRect(-s / 2.0, -2.0 * s, s, s);
    m_boxPath->setPath(box);
    m_boxPath->setNormalColor(color);
    m_boxPath->setWidth(m_lineWidth);
    m_boxPath->show();

    m_letterText->setFont(m_font);
    m_letterText->setPlainText(QString::fromStdString(datum->DatumLetter.getValue()));
    m_letterText->setColor(color);
    centreOnInk(m_letterText, m_font, QPointF(0.0, -1.5 * s));
    m_letterText->show();

    // --- leader: triangle tip -> projected anchor point (display only;
    // identity stays in the App anchor). ProjectedPoint is already in
    // view-local mm (centred, scaled, y inverted to scene orientation),
    // so it converts straight to scene units. ---
    bool anchored = (datum->ResolvedSlot.getValue() >= 0);
    auto* anchorView = dynamic_cast<TechDraw::DrawView*>(datum->AnchorView.getValue());
    if (anchored && anchorView) {
        Base::Vector3d pp = datum->ProjectedPoint.getValue();
        QPointF anchorGui(Rez::guiX(pp.x), Rez::guiX(pp.y));
        QPointF anchorLocal = anchorGui - pos();
        QPainterPath leaderPath;
        leaderPath.moveTo(QPointF(0.0, 0.0));
        leaderPath.lineTo(anchorLocal);
        m_leaderPath->setPath(leaderPath);
        m_leaderPath->setNormalColor(color);
        m_leaderPath->setWidth(m_lineWidth);
        m_leaderPath->show();
    }
    else {
        // Anchor unresolved (App object is Invalid / fail-loud): draw
        // the symbol with no leader rather than pointing at nothing.
        m_leaderPath->setPath(QPainterPath());
        m_leaderPath->hide();
    }

    show();
    update();
    if (parentItem()) {
        parentItem()->update();
    }
}
