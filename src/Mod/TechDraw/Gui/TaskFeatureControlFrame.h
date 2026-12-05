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
 * TaskFeatureControlFrame — TechDraw GD&T item 5, piece 4 (placement UX).
 *
 * Task panel for TechDraw::DrawViewFeatureControlFrame: symbol picker
 * (all 14 ISO 1101 characteristics), tolerance value, diameter symbol
 * (None / ⌀ / S⌀), material modifier (None / Ⓜ / Ⓛ / Ⓟ), up to three
 * datum references each with its own modifier (Ⓜ/Ⓛ only — a projected
 * zone Ⓟ is a tolerance modifier, never a datum modifier), and the
 * frame position on its view.
 *
 * The panel is STAGED: widget edits change nothing in the document
 * until OK. OK validates against the piece-2 v1 rules (position /
 * perpendicularity / parallelism require a datum; flatness takes
 * none; at most 3 datum letters; no repeated letter) and, after
 * writing the properties and recomputing, checks the App object is
 * still valid — an App refusal (e.g. a datum modifier the panel
 * cannot express, or a stale anchor) is shown in the error label and
 * the dialog stays open. A refusal is never a silent no-op.
 *
 * Datum pickers list the datum letters already on the frame's page.
 * A common datum (A–B) stored on the frame is offered verbatim as a
 * picker entry; the pickers cannot create one — that stays an
 * App-level (scripted) edit in v1.
 */

#ifndef GUI_TASKVIEW_TASKFEATURECONTROLFRAME_H
#define GUI_TASKVIEW_TASKFEATURECONTROLFRAME_H

#include <Gui/TaskView/TaskDialog.h>
#include <Gui/TaskView/TaskView.h>
#include <Mod/TechDraw/TechDrawGlobal.h>

class QComboBox;
class QLabel;

namespace Gui
{
class QuantitySpinBox;
class Document;
}

namespace App
{
class Document;
}

namespace TechDraw
{
class DrawViewFeatureControlFrame;
}

namespace TechDrawGui
{

class ViewProviderFeatureControlFrame;

class TaskFeatureControlFrame : public QWidget
{
    Q_OBJECT

public:
    TaskFeatureControlFrame(TechDraw::DrawViewFeatureControlFrame* frame,
                            ViewProviderFeatureControlFrame* frameVP);
    ~TaskFeatureControlFrame() override;

    virtual bool accept();
    virtual bool reject();

private Q_SLOTS:
    void onInputsChanged();

private:
    // The piece-2 v1 validation rules, over the current widget
    // values. Empty string = valid.
    QString currentError() const;
    QStringList currentDatumReferences() const;
    void showError(const QString& message);

    QComboBox* m_symbol{nullptr};
    Gui::QuantitySpinBox* m_tolerance{nullptr};
    QComboBox* m_diameter{nullptr};
    QComboBox* m_modifier{nullptr};
    QComboBox* m_datumLetter[3]{nullptr, nullptr, nullptr};
    QComboBox* m_datumModifier[3]{nullptr, nullptr, nullptr};
    Gui::QuantitySpinBox* m_posX{nullptr};
    Gui::QuantitySpinBox* m_posY{nullptr};
    QLabel* m_error{nullptr};

    std::string m_frameName;
    App::Document* m_appDocument{nullptr};
    Gui::Document* m_guiDocument{nullptr};
};

class TaskDlgFeatureControlFrame : public Gui::TaskView::TaskDialog
{
    Q_OBJECT

public:
    TaskDlgFeatureControlFrame(TechDraw::DrawViewFeatureControlFrame* frame,
                               ViewProviderFeatureControlFrame* frameVP);
    ~TaskDlgFeatureControlFrame() override;

    void open() override;
    void clicked(int) override;
    bool accept() override;
    bool reject() override;
    void helpRequested() override { return; }
    bool isAllowedAlterDocument() const override { return false; }

private:
    TaskFeatureControlFrame* widget{nullptr};
    Gui::TaskView::TaskBox* taskbox{nullptr};
};

}  // namespace TechDrawGui

#endif  // GUI_TASKVIEW_TASKFEATURECONTROLFRAME_H
