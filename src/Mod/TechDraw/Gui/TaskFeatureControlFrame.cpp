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

#include "TaskFeatureControlFrame.h"

#include <algorithm>

#include <QComboBox>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QVBoxLayout>

#include <App/Document.h>
#include <App/DocumentObject.h>
#include <Base/Console.h>
#include <Gui/Command.h>
#include <Gui/Control.h>
#include <Gui/Document.h>
#include <Gui/QuantitySpinBox.h>
#include <Mod/TechDraw/App/DrawPage.h>
#include <Mod/TechDraw/App/DrawViewDatum.h>
#include <Mod/TechDraw/App/DrawViewFeatureControlFrame.h>

#include "ViewProviderFeatureControlFrame.h"

using namespace TechDrawGui;

namespace
{

// Symbol picker entries: display glyph + name, item data = the App
// enum string. Glyphs are the same Unicode text the App writes into
// FrameText and piece 3 renders (font text, not copied artwork).
struct SymbolEntry
{
    const char* glyph;
    const char* name;
};
const SymbolEntry symbolEntries[] = {
    {"\xE2\x80\x94", "Straightness"},      // —
    {"\xE2\x8F\xA5", "Flatness"},          // ⏥
    {"\xE2\x97\x8B", "Circularity"},       // ○
    {"\xE2\x8C\xAD", "Cylindricity"},      // ⌭
    {"\xE2\x8C\x92", "ProfileOfLine"},     // ⌒
    {"\xE2\x8C\x93", "ProfileOfSurface"},  // ⌓
    {"\xE2\x88\xA0", "Angularity"},        // ∠
    {"\xE2\x8A\xA5", "Perpendicularity"},  // ⊥
    {"\xE2\x88\xA5", "Parallelism"},       // ∥
    {"\xE2\x8C\x96", "Position"},          // ⌖
    {"\xE2\x97\x8E", "Concentricity"},     // ◎
    {"\xE2\x89\xA1", "Symmetry"},          // ≡
    {"\xE2\x86\x97", "CircularRunout"},    // ↗
    {"\xE2\x86\x97\xE2\x86\x97", "TotalRunout"},  // ↗↗ (no single glyph)
};

void fillEnumCombo(QComboBox* combo, const std::vector<std::pair<QString, QString>>& items)
{
    for (const auto& item : items) {
        combo->addItem(item.first, item.second);
    }
}

QString datumEntryLetter(const QString& entry)
{
    // An entry is "A", "A:M", "A-B" or "A-B:M" — the letter part is
    // everything before any ':'.
    return entry.split(QStringLiteral(":")).front();
}

QString datumEntryModifier(const QString& entry)
{
    // "" / "M" / "L" (a ":P" entry is refused by the App and can only
    // arrive from a stored value, never from these pickers).
    QStringList parts = entry.split(QStringLiteral(":"));
    return parts.size() > 1 ? parts.back() : QString();
}

int countDatumLetters(const QStringList& entries)
{
    int count = 0;
    for (const QString& entry : entries) {
        count += datumEntryLetter(entry).split(QStringLiteral("-")).size();
    }
    return count;
}

}  // namespace

TaskFeatureControlFrame::TaskFeatureControlFrame(
    TechDraw::DrawViewFeatureControlFrame* frame,
    ViewProviderFeatureControlFrame* frameVP)
    : m_frameName(frame->getNameInDocument())
    , m_appDocument(frame->getDocument())
    , m_guiDocument(frameVP->getDocument())
{
    setWindowTitle(tr("Feature control frame"));
    auto* layout = new QVBoxLayout(this);

    auto* anchorInfo = new QLabel(this);
    anchorInfo->setObjectName(QStringLiteral("GdtAnchorInfo"));
    anchorInfo->setWordWrap(true);
    std::string anchorText = "Anchor: ";
    if (App::DocumentObject* feat = frame->AnchorFeature.getValue()) {
        anchorText += feat->getNameInDocument();
    }
    else {
        anchorText += "(none — this frame is unanchored)";
    }
    anchorText += " · resolves to ";
    anchorText += frame->ResolvedElement.getValue();
    anchorInfo->setText(QString::fromStdString(anchorText));
    layout->addWidget(anchorInfo);

    auto* form = new QFormLayout();
    layout->addLayout(form);

    m_symbol = new QComboBox(this);
    m_symbol->setObjectName(QStringLiteral("GdtSymbol"));
    for (const auto& entry : symbolEntries) {
        m_symbol->addItem(QString::fromUtf8(entry.glyph) + QStringLiteral(" ")
                              + QString::fromUtf8(entry.name),
                          QString::fromUtf8(entry.name));
    }
    m_symbol->setCurrentIndex(
        m_symbol->findData(QString::fromUtf8(frame->Symbol.getValueAsString())));
    form->addRow(tr("Characteristic:"), m_symbol);

    m_tolerance = new Gui::QuantitySpinBox(this);
    m_tolerance->setObjectName(QStringLiteral("GdtTolerance"));
    m_tolerance->setUnit(Base::Unit::Length);
    // No unit auto-normalisation: without this a sub-mm value displays
    // in um/nm and unit-less typed input is parsed in that display unit
    // ("0.10" typed while showing um becomes 0.10 um = 0.0001 mm).
    m_tolerance->setAutoNormalize(false);
    m_tolerance->setMinimum(0.0);
    // Quantity(double, "mm") stores SI-normalised (metres); read back
    // with getValueAs(MilliMetre). setValue(double) stores the raw
    // number, which getValueAs would then misread by 1000x.
    m_tolerance->setValue(Base::Quantity(frame->ToleranceValue.getValue(), "mm"));
    form->addRow(tr("Tolerance:"), m_tolerance);

    m_diameter = new QComboBox(this);
    m_diameter->setObjectName(QStringLiteral("GdtDiameter"));
    fillEnumCombo(m_diameter,
                  {{tr("None"), QStringLiteral("None")},
                   {QString::fromUtf8("\xE2\x8C\x80 Diameter"), QStringLiteral("Diameter")},
                   {QString::fromUtf8("S\xE2\x8C\x80 Spherical diameter"),
                    QStringLiteral("SphericalDiameter")}});
    m_diameter->setCurrentIndex(
        m_diameter->findData(QString::fromUtf8(frame->DiameterSymbol.getValueAsString())));
    form->addRow(tr("Diameter symbol:"), m_diameter);

    m_modifier = new QComboBox(this);
    m_modifier->setObjectName(QStringLiteral("GdtModifier"));
    fillEnumCombo(m_modifier,
                  {{tr("None"), QStringLiteral("None")},
                   {QString::fromUtf8("\xE2\x93\x82 Maximum material"),
                    QStringLiteral("MaximumMaterial")},
                   {QString::fromUtf8("\xE2\x93\x81 Least material"),
                    QStringLiteral("LeastMaterial")},
                   {QString::fromUtf8("\xE2\x93\x85 Projected zone"),
                    QStringLiteral("ProjectedToleranceZone")}});
    m_modifier->setCurrentIndex(
        m_modifier->findData(QString::fromUtf8(frame->MaterialModifier.getValueAsString())));
    form->addRow(tr("Material modifier:"), m_modifier);

    // Datum letters on this page (the pickers' source), plus any
    // entry the frame already stores (so a stored common datum
    // "A-B" is not silently dropped by opening the panel).
    QStringList pageLetters;
    TechDraw::DrawPage* page = frame->findParentPage();
    if (page && m_appDocument) {
        for (App::DocumentObject* obj :
             m_appDocument->getObjectsOfType(TechDraw::DrawViewDatum::getClassTypeId())) {
            auto* datum = freecad_cast<TechDraw::DrawViewDatum*>(obj);
            if (!datum || datum->findParentPage() != page) {
                continue;
            }
            QString letter = QString::fromUtf8(datum->DatumLetter.getValue());
            if (!letter.isEmpty() && !pageLetters.contains(letter)) {
                pageLetters.push_back(letter);
            }
        }
    }
    std::sort(pageLetters.begin(), pageLetters.end());
    std::vector<std::string> storedRefs = frame->DatumReferences.getValues();
    QStringList storedEntries;
    for (const auto& ref : storedRefs) {
        storedEntries.push_back(QString::fromStdString(ref));
    }

    for (int row = 0; row < 3; ++row) {
        auto* letterCombo = new QComboBox(this);
        letterCombo->setObjectName(QStringLiteral("GdtDatumLetter%1").arg(row));
        letterCombo->addItem(tr("(none)"), QString());
        for (const QString& letter : pageLetters) {
            letterCombo->addItem(letter, letter);
        }
        auto* modCombo = new QComboBox(this);
        modCombo->setObjectName(QStringLiteral("GdtDatumModifier%1").arg(row));
        fillEnumCombo(modCombo,
                      {{tr("None"), QStringLiteral("None")},
                       {QString::fromUtf8("\xE2\x93\x82 Maximum material"),
                        QStringLiteral("MaximumMaterial")},
                       {QString::fromUtf8("\xE2\x93\x81 Least material"),
                        QStringLiteral("LeastMaterial")}});
        if (row < storedEntries.size()) {
            QString entry = storedEntries.at(row);
            QString letter = datumEntryLetter(entry);
            if (letterCombo->findData(letter) < 0) {
                letterCombo->addItem(letter, letter);  // e.g. a stored common datum "A-B"
            }
            letterCombo->setCurrentIndex(letterCombo->findData(letter));
            QString mod = datumEntryModifier(entry);
            if (mod == QStringLiteral("M")) {
                modCombo->setCurrentIndex(modCombo->findData(QStringLiteral("MaximumMaterial")));
            }
            else if (mod == QStringLiteral("L")) {
                modCombo->setCurrentIndex(modCombo->findData(QStringLiteral("LeastMaterial")));
            }
        }
        m_datumLetter[row] = letterCombo;
        m_datumModifier[row] = modCombo;
        auto* rowLayout = new QHBoxLayout();
        rowLayout->addWidget(letterCombo);
        rowLayout->addWidget(modCombo);
        form->addRow(tr("Datum %1:").arg(row + 1), rowLayout);
    }

    m_posX = new Gui::QuantitySpinBox(this);
    m_posX->setObjectName(QStringLiteral("GdtX"));
    m_posX->setUnit(Base::Unit::Length);
    m_posX->setAutoNormalize(false);
    m_posX->setValue(Base::Quantity(frame->X.getValue(), "mm"));
    form->addRow(tr("Position X:"), m_posX);

    m_posY = new Gui::QuantitySpinBox(this);
    m_posY->setObjectName(QStringLiteral("GdtY"));
    m_posY->setUnit(Base::Unit::Length);
    m_posY->setAutoNormalize(false);
    m_posY->setValue(Base::Quantity(frame->Y.getValue(), "mm"));
    form->addRow(tr("Position Y:"), m_posY);

    m_error = new QLabel(this);
    m_error->setObjectName(QStringLiteral("GdtError"));
    m_error->setWordWrap(true);
    m_error->setStyleSheet(QStringLiteral("QLabel { color: red; }"));
    layout->addWidget(m_error);

    auto* hint = new QLabel(tr("Position, perpendicularity and parallelism need a datum; "
                               "flatness takes none. Datum modifiers are M/L only."),
                            this);
    hint->setWordWrap(true);
    layout->addWidget(hint);

    connect(m_symbol, qOverload<int>(&QComboBox::currentIndexChanged),
            this, &TaskFeatureControlFrame::onInputsChanged);
    connect(m_tolerance, qOverload<double>(&Gui::QuantitySpinBox::valueChanged),
            this, &TaskFeatureControlFrame::onInputsChanged);
    connect(m_diameter, qOverload<int>(&QComboBox::currentIndexChanged),
            this, &TaskFeatureControlFrame::onInputsChanged);
    connect(m_modifier, qOverload<int>(&QComboBox::currentIndexChanged),
            this, &TaskFeatureControlFrame::onInputsChanged);
    for (int row = 0; row < 3; ++row) {
        connect(m_datumLetter[row], qOverload<int>(&QComboBox::currentIndexChanged),
                this, &TaskFeatureControlFrame::onInputsChanged);
        connect(m_datumModifier[row], qOverload<int>(&QComboBox::currentIndexChanged),
                this, &TaskFeatureControlFrame::onInputsChanged);
    }
    connect(m_posX, qOverload<double>(&Gui::QuantitySpinBox::valueChanged),
            this, &TaskFeatureControlFrame::onInputsChanged);
    connect(m_posY, qOverload<double>(&Gui::QuantitySpinBox::valueChanged),
            this, &TaskFeatureControlFrame::onInputsChanged);

    onInputsChanged();
}

TaskFeatureControlFrame::~TaskFeatureControlFrame() = default;

QStringList TaskFeatureControlFrame::currentDatumReferences() const
{
    QStringList refs;
    for (int row = 0; row < 3; ++row) {
        QString letter = m_datumLetter[row]->currentData().toString();
        if (letter.isEmpty()) {
            continue;
        }
        QString mod = m_datumModifier[row]->currentData().toString();
        if (mod == QStringLiteral("MaximumMaterial")) {
            refs.push_back(letter + QStringLiteral(":M"));
        }
        else if (mod == QStringLiteral("LeastMaterial")) {
            refs.push_back(letter + QStringLiteral(":L"));
        }
        else {
            refs.push_back(letter);
        }
    }
    return refs;
}

QString TaskFeatureControlFrame::currentError() const
{
    if (m_tolerance->value().getValueAs(Base::Quantity::MilliMetre) <= 0.0) {
        return tr("Tolerance must be greater than 0.");
    }
    QStringList refs = currentDatumReferences();
    if (countDatumLetters(refs) > 3) {
        return tr("At most 3 datum references are allowed.");
    }
    QStringList seen;
    for (const QString& ref : refs) {
        for (const QString& letter : datumEntryLetter(ref).split(QStringLiteral("-"))) {
            if (seen.contains(letter)) {
                return tr("Datum letter %1 is used twice in one frame.").arg(letter);
            }
            seen.push_back(letter);
        }
        if (datumEntryModifier(ref) == QStringLiteral("P")) {
            return tr("A projected tolerance zone (P) is a tolerance modifier, "
                      "not a datum modifier.");
        }
    }
    QString symbol = m_symbol->currentData().toString();
    if ((symbol == QStringLiteral("Position")
         || symbol == QStringLiteral("Perpendicularity")
         || symbol == QStringLiteral("Parallelism"))
        && refs.isEmpty()) {
        return tr("%1 requires at least one datum reference.").arg(symbol);
    }
    if (symbol == QStringLiteral("Flatness") && !refs.isEmpty()) {
        return tr("Flatness is a form tolerance and takes no datum reference.");
    }
    return {};
}

void TaskFeatureControlFrame::showError(const QString& message)
{
    m_error->setText(message);
}

void TaskFeatureControlFrame::onInputsChanged()
{
    showError(currentError());
}

bool TaskFeatureControlFrame::accept()
{
    QString error = currentError();
    if (!error.isEmpty()) {
        showError(error);
        Base::Console().error("TechDraw GD&T: refusing frame: %s\n",
                              error.toUtf8().constData());
        return false;
    }
    TechDraw::DrawViewFeatureControlFrame* frame =
        freecad_cast<TechDraw::DrawViewFeatureControlFrame*>(
            m_appDocument->getObject(m_frameName.c_str()));
    if (!frame) {
        showError(tr("The frame object is gone — cannot apply."));
        return false;
    }
    frame->Symbol.setValue(m_symbol->currentData().toString().toUtf8().constData());
    frame->ToleranceValue.setValue(
        m_tolerance->value().getValueAs(Base::Quantity::MilliMetre));
    frame->DiameterSymbol.setValue(m_diameter->currentData().toString().toUtf8().constData());
    frame->MaterialModifier.setValue(m_modifier->currentData().toString().toUtf8().constData());
    std::vector<std::string> refs;
    for (const QString& ref : currentDatumReferences()) {
        refs.push_back(ref.toStdString());
    }
    frame->DatumReferences.setValues(refs);
    frame->X.setValue(m_posX->value().getValueAs(Base::Quantity::MilliMetre));
    frame->Y.setValue(m_posY->value().getValueAs(Base::Quantity::MilliMetre));
    frame->recomputeFeature();
    if (!frame->isValid()) {
        QString message = tr("The frame was refused by the data model "
                             "(see the console for the App error) — fix the "
                             "values and try again.");
        showError(message);
        Base::Console().error("TechDraw GD&T: frame '%s' Invalid after apply\n",
                              m_frameName.c_str());
        return false;
    }
    Base::Console().message("TechDraw GD&T: frame '%s' is %s\n", m_frameName.c_str(),
                            frame->FrameText.getValue());
    m_guiDocument->commitCommand();
    m_guiDocument->resetEdit();
    return true;
}

bool TaskFeatureControlFrame::reject()
{
    m_guiDocument->abortCommand();
    if (App::DocumentObject* frame = m_appDocument->getObject(m_frameName.c_str())) {
        frame->recomputeFeature();
        frame->purgeTouched();
    }
    m_guiDocument->resetEdit();
    Gui::Command::updateActive();
    return true;
}

TaskDlgFeatureControlFrame::TaskDlgFeatureControlFrame(
    TechDraw::DrawViewFeatureControlFrame* frame,
    ViewProviderFeatureControlFrame* frameVP)
    : TaskDialog()
{
    widget = new TaskFeatureControlFrame(frame, frameVP);
    taskbox = new Gui::TaskView::TaskBox(QPixmap(), widget->windowTitle(), true, nullptr);
    taskbox->groupLayout()->addWidget(widget);
    Content.push_back(taskbox);
}

TaskDlgFeatureControlFrame::~TaskDlgFeatureControlFrame() = default;

void TaskDlgFeatureControlFrame::open()
{
}

void TaskDlgFeatureControlFrame::clicked(int)
{
}

bool TaskDlgFeatureControlFrame::accept()
{
    return widget->accept();
}

bool TaskDlgFeatureControlFrame::reject()
{
    return widget->reject();
}
