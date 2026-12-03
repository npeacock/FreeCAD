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

#ifndef PARTDESIGNGUI_TASKDLGREFERENCE_H
#define PARTDESIGNGUI_TASKDLGREFERENCE_H

#include <functional>

#include <QDialog>
#include <QDialogButtonBox>
#include <QTimer>

#include <Gui/TaskView/TaskDialog.h>


#include "ui_DlgReference.h"

namespace PartDesignGui
{

// Task panel replacing the modal Ui_DlgReference dialog (UIUX A5b.3,
// reused by SketchWorkflow for the out-of-body support choice). The
// reference choice (independent copy / dependent copy / cross-reference)
// is embedded as a headerless task box; its own button box is hidden and
// the TaskDialog's Ok/Cancel drive it. accept() invokes the continuation
// with the user's choice: (useCopy, independent) — useCopy is false when
// the cross-reference radio is checked.
class TaskDlgReference: public Gui::TaskView::TaskDialog
{
public:
    explicit TaskDlgReference(
        std::function<void(bool, bool)> onAccepted,
        std::function<void()> onRejected = {}
    )
        : _onAccepted(std::move(onAccepted))
        , _onRejected(std::move(onRejected))
    {
        auto* dia = new QDialog(nullptr, Qt::Widget);
        _ui.setupUi(dia);
        if (auto* box = dia->findChild<QDialogButtonBox*>()) {
            box->hide();
        }
        _dia = dia;
        addTaskBoxWithoutHeader(dia);
    }

    // Optional: run when the panel is cancelled (rejected). Like the
    // accept continuation it is deferred past the panel close, so it may
    // open another task panel (e.g. reopen the editor that asked).
    bool reject() override
    {
        if (_onRejected) {
            auto onRejected = _onRejected;
            QTimer::singleShot(0, [onRejected] { onRejected(); });
        }
        return true;
    }

    bool accept() override
    {
        bool useCopy = !_ui.radioXRef->isChecked();
        bool independent = _ui.radioIndependent->isChecked();
        // Defer the continuation: the TaskView removes this panel only
        // after accept() returns, and a continuation that opens another
        // task panel (or puts the new sketch in edit mode) would be
        // refused while this one is still active. The callback is copied
        // so it survives this dialog's deletion.
        auto onAccepted = _onAccepted;
        QTimer::singleShot(0, [onAccepted, useCopy, independent] {
            onAccepted(useCopy, independent);
        });
        return true;
    }

    bool isAllowedAlterDocument() const override
    {
        // accept() may create a copy of the sketch.
        return true;
    }

private:
    QDialog* _dia = nullptr;
    Ui_DlgReference _ui;
    std::function<void(bool, bool)> _onAccepted;
    std::function<void()> _onRejected;
};

}  // namespace PartDesignGui

#endif  // PARTDESIGNGUI_TASKDLGREFERENCE_H
