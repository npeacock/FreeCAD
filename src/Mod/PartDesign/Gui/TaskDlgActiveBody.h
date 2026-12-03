/**************************************************************************
 *   Copyright (c) 2026 FreeCAD contributors                               *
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
 *   You should have received a copy of the GNU Library General Public    *
 *   License along with this library; see the file COPYING.LIB. If not,    *
 *   write to the Free Software Foundation, Inc., 59 Temple Place,         *
 *   Suite 330, Boston, MA  02111-1307, USA                                *
 *                                                                         *
 ***************************************************************************/

#ifndef PARTDESIGNGUI_TASKDLGACTIVEBODY_H
#define PARTDESIGNGUI_TASKDLGACTIVEBODY_H

#include <functional>

#include <QDialogButtonBox>
#include <QListWidget>
#include <QTimer>

#include <Gui/Control.h>
#include <Gui/TaskView/TaskDialog.h>


#include <Mod/PartDesign/App/Body.h>

#include "DlgActiveBody.h"

namespace PartDesignGui
{

// Task panel replacing the modal DlgActiveBody (UIUX A5b.1, reused by
// SketchWorkflow for the body picker). The DlgActiveBody widget is
// embedded as a headerless task box; its own button box is hidden and the
// TaskDialog's Ok/Cancel drive it. accept() runs the dialog's accept()
// (pick a body, or create and activate a new one) and, on success,
// invokes the continuation supplied by the caller. Returning false keeps
// the panel open, matching the modal dialog staying open when OK is
// pressed with nothing selected.
class TaskDlgActiveBody: public Gui::TaskView::TaskDialog
{
public:
    TaskDlgActiveBody(App::Document* doc, std::function<void(PartDesign::Body*)> onChosen)
        : _doc(doc)
        , _onChosen(std::move(onChosen))
    {
        auto* dia = new DlgActiveBody(nullptr, _doc);
        dia->setWindowFlags(Qt::Widget);
        if (auto* box = dia->findChild<QDialogButtonBox*>()) {
            box->hide();
        }
        // Double-click used to accept the modal dialog; accept the task
        // panel instead — accepting the embedded widget alone would only
        // hide it and leave an empty panel behind.
        if (auto* list = dia->findChild<QListWidget*>("bodySelect")) {
            QObject::disconnect(
                list, &QListWidget::itemDoubleClicked, dia, &DlgActiveBody::accept
            );
            QObject::connect(list, &QListWidget::itemDoubleClicked, this, [](QListWidgetItem*) {
                Gui::Control().accept();
            });
        }
        _dia = dia;
        addTaskBoxWithoutHeader(dia);
    }

    bool accept() override
    {
        _dia->accept();
        PartDesign::Body* body = _dia->getActiveBody();
        if (!body) {
            return false;
        }
        // Defer the continuation: the TaskView removes this panel only
        // after accept() returns, and a continuation that opens another
        // task panel would be refused while this one is still active.
        // The callback is copied so it survives this dialog's deletion.
        auto onChosen = _onChosen;
        QTimer::singleShot(0, [onChosen, body] {
            onChosen(body);
        });
        return true;
    }

    bool isAllowedAlterDocument() const override
    {
        // accept() may create a body (makeBody runs its own transaction).
        return true;
    }

private:
    App::Document* _doc;
    DlgActiveBody* _dia = nullptr;
    std::function<void(PartDesign::Body*)> _onChosen;
};

}  // namespace PartDesignGui

#endif  // PARTDESIGNGUI_TASKDLGACTIVEBODY_H
