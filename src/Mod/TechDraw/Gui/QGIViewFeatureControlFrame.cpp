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

#include <cmath>
#include <numbers>
#include <sstream>

#include <QFontMetricsF>
#include <QGraphicsScene>
#include <QTextDocument>

#include <App/Application.h>
#include <Base/Console.h>
#include <Mod/TechDraw/App/DrawViewFeatureControlFrame.h>
#include <Mod/TechDraw/App/DrawViewPart.h>
#include <Mod/TechDraw/App/LineGroup.h>
#include <Mod/TechDraw/App/Preferences.h>

#include "PreferencesGui.h"
#include "QGIArrow.h"
#include "QGIPrimPath.h"
#include "QGCustomText.h"
#include "QGIViewFeatureControlFrame.h"
#include "Rez.h"
#include "ViewProviderFeatureControlFrame.h"
#include "ZVALUE.h"


using namespace TechDraw;
using namespace TechDrawGui;

QGIViewFeatureControlFrame::QGIViewFeatureControlFrame()
{
    setCacheMode(QGraphicsItem::NoCache);
    setFlag(ItemIsSelectable, true);
    setAcceptHoverEvents(true);
    // Paint above the anchor view's faces (ZVALUE::FACE), like a
    // dimension does; at the default Z 0 the frame was hidden under
    // the bracket face wherever the two overlapped.
    setZValue(ZVALUE::DIMENSION);

    m_framePath = new QGIPrimPath();
    m_framePath->setParentItem(this);
    m_framePath->setZValue(ZVALUE::DIMENSION);
    m_leaderPath = new QGIPrimPath();
    m_leaderPath->setParentItem(this);
    m_leaderPath->setZValue(ZVALUE::DIMENSION);
    m_arrow = new QGIArrow();
    m_arrow->setParentItem(this);
    m_arrow->setZValue(ZVALUE::DIMENSION);
}

TechDraw::DrawViewFeatureControlFrame* QGIViewFeatureControlFrame::getFeature()
{
    return dynamic_cast<TechDraw::DrawViewFeatureControlFrame*>(getViewObject());
}

QString QGIViewFeatureControlFrame::symbolGlyph(const std::string& symbol)
{
    // Same mapping as the App object's FrameText (DrawViewFeatureControlFrame.cpp).
    if (symbol == "Straightness") { return QStringLiteral("—"); }
    if (symbol == "Flatness") { return QStringLiteral("⏥"); }
    if (symbol == "Circularity") { return QStringLiteral("○"); }
    if (symbol == "Cylindricity") { return QStringLiteral("⌭"); }
    if (symbol == "ProfileOfLine") { return QStringLiteral("⌒"); }
    if (symbol == "ProfileOfSurface") { return QStringLiteral("⌓"); }
    if (symbol == "Angularity") { return QStringLiteral("∠"); }
    if (symbol == "Perpendicularity") { return QStringLiteral("⊥"); }
    if (symbol == "Parallelism") { return QStringLiteral("∥"); }
    if (symbol == "Position") { return QStringLiteral("⌖"); }
    if (symbol == "Concentricity") { return QStringLiteral("◎"); }
    if (symbol == "Symmetry") { return QStringLiteral("≡"); }
    if (symbol == "CircularRunout") { return QStringLiteral("↗"); }
    if (symbol == "TotalRunout") { return QStringLiteral("↗↗"); }
    return QStringLiteral("?");
}

QString QGIViewFeatureControlFrame::modifierGlyph(const std::string& modifier)
{
    if (modifier == "MaximumMaterial") { return QStringLiteral("Ⓜ"); }
    if (modifier == "LeastMaterial") { return QStringLiteral("Ⓛ"); }
    if (modifier == "ProjectedToleranceZone") { return QStringLiteral("Ⓟ"); }
    return QString();
}

std::string QGIViewFeatureControlFrame::formatTolerance(double value)
{
    // Same rule as App (DrawViewFeatureControlFrame.cpp): %.4f, trailing
    // zeros stripped but at least two decimals kept, so 0.10 stays "0.10".
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.4f", value);
    std::string text(buf);
    auto dot = text.find('.');
    if (dot != std::string::npos) {
        while (text.size() - dot - 1 > 2 && text.back() == '0') {
            text.pop_back();
        }
    }
    return text;
}

namespace
{

// "A", "A:M", "A-B", "A-B:M" -> display text "A", "A" + modifier glyph, ...
std::string datumDisplayText(const std::string& entry)
{
    auto colon = entry.find(':');
    std::string letters = (colon == std::string::npos) ? entry : entry.substr(0, colon);
    std::string text = letters;
    if (colon != std::string::npos) {
        std::string mod = entry.substr(colon + 1);
        if (mod == "M") {
            text += QGIViewFeatureControlFrame::modifierGlyph("MaximumMaterial").toStdString();
        }
        else if (mod == "L") {
            text += QGIViewFeatureControlFrame::modifierGlyph("LeastMaterial").toStdString();
        }
    }
    return text;
}

std::vector<std::string> splitChar(const std::string& text, char sep)
{
    std::vector<std::string> out;
    std::stringstream ss(text);
    std::string part;
    while (std::getline(ss, part, sep)) {
        out.push_back(part);
    }
    // std::getline drops a trailing empty field ("a|" -> ["a"], not
    // ["a", ""]); the ExtraRows encoding uses one ("...|None|").
    if (!text.empty() && text.back() == sep) {
        out.push_back(std::string());
    }
    return out;
}

}  // namespace

std::vector<QGIViewFeatureControlFrame::RowCells>
QGIViewFeatureControlFrame::getRows(TechDraw::DrawViewFeatureControlFrame* frame)
{
    std::vector<RowCells> rows;
    RowCells row0;
    row0.symbol = frame->Symbol.getValueAsString();
    row0.tolerance = frame->ToleranceValue.getValue();
    row0.diameter = frame->DiameterSymbol.getValueAsString();
    row0.modifier = frame->MaterialModifier.getValueAsString();
    for (const auto& entry : frame->DatumReferences.getValues()) {
        row0.datums.push_back(datumDisplayText(entry));
    }
    rows.push_back(row0);

    // Rows 2..3: the App object's documented ExtraRows encoding
    // "Symbol|Tolerance|DiameterSymbol|MaterialModifier|DatumRefs"
    // with DatumRefs comma-separated. Malformed rows are skipped with
    // a console warning (the App object already validated them).
    for (const auto& encoded : frame->ExtraRows.getValues()) {
        std::vector<std::string> fields = splitChar(encoded, '|');
        if (fields.size() != 5) {
            Base::Console().warning(
                "QGIViewFeatureControlFrame: skipping malformed extra row '%s'\n",
                encoded.c_str());
            continue;
        }
        RowCells row;
        row.symbol = fields[0];
        try {
            row.tolerance = std::stod(fields[1]);
        }
        catch (...) {
            Base::Console().warning(
                "QGIViewFeatureControlFrame: skipping extra row with bad tolerance '%s'\n",
                encoded.c_str());
            continue;
        }
        row.diameter = fields[2];
        row.modifier = fields[3];
        if (!fields[4].empty()) {
            for (const auto& entry : splitChar(fields[4], ',')) {
                row.datums.push_back(datumDisplayText(entry));
            }
        }
        rows.push_back(row);
    }
    return rows;
}

void QGIViewFeatureControlFrame::clearTexts()
{
    qDeleteAll(m_texts);
    m_texts.clear();
}

QGCustomText* QGIViewFeatureControlFrame::makeText(const QString& text,
                                                   const QFont& font,
                                                   const QColor& color)
{
    auto* item = new QGCustomText(this);
    item->setFont(font);
    item->setPlainText(text);
    item->setTightBounding(true);
    item->setColor(color);
    item->setZValue(ZVALUE::DIMENSION);
    m_texts.push_back(item);
    return item;
}

namespace
{

// Centre a text item on its ink, not its layout rect. centerAt()
// centres QGraphicsTextItem::boundingRect(), the full document rect
// (line height + a 4-unit document margin each side), so the ink
// lands ~1 mm low and ~0.5 mm left of the cell centre -- worst for
// glyphs whose ink sits low in the em (flatness, profile). The ink
// rect comes from QFontMetricsF; in item coords the text starts at
// the document margin and the baseline sits ascent() below the item
// origin (verified by rendering glyphs to an image and measuring
// the dark-pixel bbox: margin 4, baseline ascent + margin).
// (Duplicated in QGIViewDatum.cpp; the two items share no base.)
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

void QGIViewFeatureControlFrame::updateView(bool update)
{
    Q_UNUSED(update);
    draw();
}

void QGIViewFeatureControlFrame::draw()
{
    prepareGeometryChange();

    auto* frame = getFeature();
    if (!frame || frame->isRestoring()) {
        hide();
        return;
    }

    auto* vp = dynamic_cast<ViewProviderFeatureControlFrame*>(getViewProvider(getViewObject()));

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
    m_symbolFont.setFamily(QString::fromUtf8(fontName.c_str()));
    m_symbolFont.setPixelSize(exactFontSize(fontName, fontSizeMm * 1.5));
    m_cellHeight = Rez::guiX(fontSizeMm * 2.0);
    m_pad = Rez::guiX(fontSizeMm * 0.35);
    m_lineWidth = Rez::guiX(lineWidthMm);

    std::vector<RowCells> rows = getRows(frame);
    if (rows.empty()) {
        hide();
        return;
    }

    // --- measure cells (QFontMetricsF advance is in scene units here,
    // because the pixel size was set in scene units) ---
    QFontMetricsF fmText(m_font);
    struct RowLayout
    {
        double tolWidth = 0.0;
        std::vector<double> datumWidths;
        double width = 0.0;
    };
    std::vector<RowLayout> layouts;
    for (const auto& row : rows) {
        RowLayout layout;
        QString tolText;
        if (row.diameter == "Diameter") {
            tolText += QStringLiteral("⌀");
        }
        else if (row.diameter == "SphericalDiameter") {
            tolText += QStringLiteral("S⌀");
        }
        tolText += QString::fromStdString(formatTolerance(row.tolerance));
        QString mod = modifierGlyph(row.modifier);
        if (!mod.isEmpty()) {
            tolText += QStringLiteral(" ") + mod;
        }
        layout.tolWidth = fmText.horizontalAdvance(tolText) + 2.0 * m_pad;
        for (const auto& datum : row.datums) {
            double w = fmText.horizontalAdvance(QString::fromStdString(datum)) + 2.0 * m_pad;
            layout.datumWidths.push_back(w);
        }
        layout.width = m_cellHeight + layout.tolWidth;
        for (double w : layout.datumWidths) {
            layout.width += w;
        }
        layouts.push_back(layout);
    }
    double totalHeight = m_cellHeight * static_cast<double>(rows.size());

    // --- compartment boxes + dividers (one rect per row, so rows of
    // different widths get a stepped outline, not empty cells) ---
    QPainterPath framePath;
    for (size_t r = 0; r < rows.size(); ++r) {
        double y0 = m_cellHeight * static_cast<double>(r);
        double w = layouts[r].width;
        framePath.addRect(0.0, y0, w, m_cellHeight);
        double x = m_cellHeight;  // symbol | tolerance divider
        framePath.moveTo(x, y0);
        framePath.lineTo(x, y0 + m_cellHeight);
        x += layouts[r].tolWidth;
        for (double dw : layouts[r].datumWidths) {
            framePath.moveTo(x, y0);
            framePath.lineTo(x, y0 + m_cellHeight);
            x += dw;
        }
    }
    m_framePath->setPath(framePath);
    m_framePath->setNormalColor(color);
    m_framePath->setWidth(m_lineWidth);
    m_framePath->show();

    // --- compartment texts, centred in their cells ---
    clearTexts();
    for (size_t r = 0; r < rows.size(); ++r) {
        const RowCells& row = rows[r];
        double y0 = m_cellHeight * static_cast<double>(r);
        double cy = y0 + m_cellHeight / 2.0;

        auto* symText = makeText(symbolGlyph(row.symbol), m_symbolFont, color);
        centreOnInk(symText, m_symbolFont, QPointF(m_cellHeight / 2.0, cy));

        QString tolText;
        if (row.diameter == "Diameter") {
            tolText += QStringLiteral("⌀");
        }
        else if (row.diameter == "SphericalDiameter") {
            tolText += QStringLiteral("S⌀");
        }
        tolText += QString::fromStdString(formatTolerance(row.tolerance));
        QString mod = modifierGlyph(row.modifier);
        if (!mod.isEmpty()) {
            tolText += QStringLiteral(" ") + mod;
        }
        auto* tolItem = makeText(tolText, m_font, color);
        centreOnInk(tolItem, m_font, QPointF(m_cellHeight + layouts[r].tolWidth / 2.0, cy));

        double x = m_cellHeight + layouts[r].tolWidth;
        for (size_t d = 0; d < row.datums.size(); ++d) {
            auto* datumItem = makeText(QString::fromStdString(row.datums[d]), m_font, color);
            centreOnInk(datumItem, m_font, QPointF(x + layouts[r].datumWidths[d] / 2.0, cy));
            x += layouts[r].datumWidths[d];
        }
    }

    // --- leader: frame left-edge midpoint -> projected anchor point ---
    // The anchor point is the App-computed ProjectedPoint of the
    // resolved 3D element in the anchor view (display only; identity
    // stays in the App anchor). ProjectedPoint is already in
    // view-local mm (centred on the shape centroid, scaled, y
    // inverted to scene orientation), so it converts straight to
    // scene units. Item-local coords are parent coords minus this
    // item's position.
    QPointF attachLocal(0.0, totalHeight / 2.0);
    bool anchored = (frame->ResolvedSlot.getValue() >= 0);
    auto* anchorView = dynamic_cast<TechDraw::DrawView*>(frame->AnchorView.getValue());
    if (anchored && anchorView) {
        Base::Vector3d pp = frame->ProjectedPoint.getValue();
        QPointF anchorGui(Rez::guiX(pp.x), Rez::guiX(pp.y));
        QPointF anchorLocal = anchorGui - pos();
        QPainterPath leaderPath;
        leaderPath.moveTo(attachLocal);
        leaderPath.lineTo(anchorLocal);
        m_leaderPath->setPath(leaderPath);
        m_leaderPath->setNormalColor(color);
        m_leaderPath->setWidth(m_lineWidth);
        m_leaderPath->show();

        // Arrowhead at the anchored end, pointing along the leader
        // from the frame toward the feature.
        QPointF dir = anchorLocal - attachLocal;
        double angleDeg = std::atan2(dir.y(), dir.x()) * 180.0 / std::numbers::pi;
        m_arrow->setPos(anchorLocal);
        m_arrow->setRotation(angleDeg);
        m_arrow->setSize(fontSizeMm);
        m_arrow->setStyle(TechDraw::ArrowType::FILLED_ARROW);
        m_arrow->setFlipped(false);
        m_arrow->setNormalColor(color);
        m_arrow->setFillColor(color);
        m_arrow->draw();
        m_arrow->show();
    }
    else {
        // Anchor unresolved (App object is Invalid / fail-loud): draw
        // the frame with no leader rather than pointing at nothing.
        m_leaderPath->setPath(QPainterPath());
        m_leaderPath->hide();
        m_arrow->hide();
    }

    show();
    update();
    if (parentItem()) {
        parentItem()->update();
    }
}
