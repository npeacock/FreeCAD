// SPDX-License-Identifier: LGPL-2.1-or-later

/***************************************************************************
 *   Copyright (c) 2013 Jan Rheinländer                                    *
 *                                   <jrheinlaender@users.sourceforge.net> *
 *                                                                         *
 *   This file is part of the FreeCAD CAx development system.              *
 *                                                                         *
 *   This library is free software; you can redistribute it and/or         *
 *   modify it under the terms of the GNU Library General Public           *
 *   License as published by the Free Software Foundation; either          *
 *   version 2 of the License, or (at your option) any later version.      *
 *                                                                         *
 *   This library  is distributed in the hope that it will be useful,      *
 *   but WITHOUT ANY WARRANTY; without even the implied warranty of        *
 *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the         *
 *   GNU Library General Public License for more details.                  *
 *                                                                         *
 *   You should have received a copy of the GNU Library General Public     *
 *   License along with this library; see the file COPYING.LIB. If not,    *
 *   write to the Free Software Foundation, Inc., 59 Temple Place,         *
 *   Suite 330, Boston, MA  02111-1307, USA                                *
 *                                                                         *
 ***************************************************************************/


#include <QCoreApplication>
#include <QMessageBox>
#include <QTimer>
#include <Standard_Failure.hxx>


#include <App/DocumentObject.h>
#include <App/Origin.h>
#include <App/Part.h>
#include <Gui/CommandT.h>
#include <Gui/Control.h>
#include <Gui/Document.h>
#include <Gui/MainWindow.h>
#include <Gui/ViewProvider.h>
#include <Gui/Selection/Selection.h>
#include <Mod/Part/App/AttachExtension.h>
#include <Mod/Part/App/Attacher.h>
#include <Mod/Part/App/DatumFeature.h>
#include <Mod/PartDesign/App/Body.h>


#include "TaskDatumParameters.h"
#include "ReferenceSelection.h"
#include "TaskDlgReference.h"
#include "TaskFeaturePick.h"
#include "Utils.h"

using namespace PartDesignGui;
using namespace Gui;
using namespace Attacher;

/* TRANSLATOR PartDesignGui::TaskDatumParameters */

TaskDatumParameters::TaskDatumParameters(ViewProviderDatum* ViewProvider, QWidget* parent)
    : PartGui::TaskAttacher(
          ViewProvider,
          parent,
          QStringLiteral("PartDesign_") + ViewProvider->datumType,
          ViewProvider->datumMenuText
      )
{
    Gui::Selection().addSelectionGate(new NoDependentsSelection(ViewProvider->getObject()));
    ViewProvider->setPickable(false);
}

TaskDatumParameters::~TaskDatumParameters()
{
    if (this->ViewProvider && this->ViewProvider->isDerivedFrom<ViewProviderDatum>()) {
        static_cast<ViewProviderDatum*>(this->ViewProvider)->setPickable(true);
    }
    Gui::Selection().rmvSelectionGate();
}


//**************************************************************************
//**************************************************************************
// TaskDialog
//++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++

TaskDlgDatumParameters::TaskDlgDatumParameters(ViewProviderDatum* ViewProvider)
    : TaskDlgAttacher(ViewProvider, false)
{
    assert(ViewProvider);
    parameter = new TaskDatumParameters(ViewProvider);
    Content.push_back(parameter);
}

TaskDlgDatumParameters::~TaskDlgDatumParameters() = default;

bool TaskDlgDatumParameters::reject()
{

    return PartGui::TaskDlgAttacher::reject();
}


namespace {
// Mirror of PartGui::TaskDlgAttacher::accept()
// (src/Mod/Part/Gui/TaskAttacher.cpp). The dialog is gone when the
// reference panel's continuation runs, so the attacher steps are
// repeated here with the datum and its view provider passed by value.
// The attacher accept reads the LIVE AttachmentSupport, so it must run
// after the copies are applied (as in the original order).
bool applyAttacherAccept(
    Part::Datum* pcDatum,
    Gui::ViewProviderDocumentObject* vp,
    const std::string& docName
)
{
    try {
        Gui::DocumentT doc(docName);
        Gui::Document* document = doc.getDocument();
        if (!document || !vp) {
            return true;
        }

        Part::AttachExtension* pcAttach
            = vp->getObject()->getExtensionByType<Part::AttachExtension>();
        auto obj = vp->getObject();

        // DeepSOIC: changed this to heavily rely on dialog constantly updating feature properties
        Base::Placement plm = pcAttach->AttachmentOffset.getValue();
        double yaw, pitch, roll;
        plm.getRotation().getYawPitchRoll(yaw, pitch, roll);
        Gui::cmdAppObjectArgs(
            obj,
            "AttachmentOffset = App.Placement(App.Vector(%.10f, %.10f, %.10f),  "
            "App.Rotation(%.10f, %.10f, %.10f))",
            plm.getPosition().x,
            plm.getPosition().y,
            plm.getPosition().z,
            yaw,
            pitch,
            roll
        );

        Gui::cmdAppObjectArgs(
            obj,
            "MapReversed = %s",
            pcAttach->MapReversed.getValue() ? "True" : "False"
        );

        Gui::cmdAppObjectArgs(
            obj,
            "AttachmentSupport = %s",
            pcAttach->AttachmentSupport.getPyReprString().c_str()
        );

        Gui::cmdAppObjectArgs(obj, "MapPathParameter = %f", pcAttach->MapPathParameter.getValue());

        Gui::cmdAppObjectArgs(
            obj,
            "MapMode = '%s'",
            AttachEngine::getModeName(eMapMode(pcAttach->MapMode.getValue())).c_str()
        );
        Gui::cmdAppObject(obj, "recompute()");

        document->commitCommand();
    }
    catch (const Base::Exception& e) {
        QMessageBox::warning(
            Gui::getMainWindow(),
            QCoreApplication::translate("PartGui::TaskDlgAttacher", "Datum dialog: input error"),
            QCoreApplication::translate("Exception", e.what())
        );
        return false;
    }

    return true;
}

// The tail of TaskDlgDatumParameters::accept(): make the copies (if asked),
// run the attacher accept, then add the copies to the body/part. Runs
// synchronously when there is no external reference, and from the
// reference panel's continuation otherwise (the dialog is gone by then,
// so everything it needs is passed by value).
bool finishDatumAccept(
    Part::Datum* pcDatum,
    PartDesign::Body* pcActiveBody,
    App::Part* pcActivePart,
    Gui::ViewProviderDocumentObject* vp,
    const std::string& docName,
    bool useCopy,
    bool independent
)
{
    std::vector<App::DocumentObject*> copies;

    if (useCopy) {
        std::vector<App::DocumentObject*> copyObjects;
        std::vector<std::string> copySubValues;
        std::vector<std::string> subs = pcDatum->AttachmentSupport.getSubValues();
        int index = 0;
        for (App::DocumentObject* obj : pcDatum->AttachmentSupport.getValues()) {
            if (pcActiveBody && !pcActiveBody->hasObject(obj)
                && !pcActiveBody->getOrigin()->hasObject(obj)) {
                auto* copy = PartDesignGui::TaskFeaturePick::makeCopy(obj, subs[index], independent);
                if (copy) {
                    copyObjects.push_back(copy);
                    copies.push_back(copyObjects.back());
                    copySubValues.emplace_back();
                }
            }
            else {
                copyObjects.push_back(obj);
                copySubValues.push_back(subs[index]);
            }

            index++;
        }

        pcDatum->AttachmentSupport.setValues(copyObjects, copySubValues);
    }

    if (!applyAttacherAccept(pcDatum, vp, docName)) {
        return false;
    }

    // we need to add the copied features to the body after the command action, as otherwise FreeCAD
    // crashes unexplainably
    for (auto obj : copies) {
        if (pcActiveBody) {
            pcActiveBody->addObject(obj);
        }
        else if (pcActivePart) {
            pcActivePart->addObject(obj);
        }
    }

    return true;
}

}  // namespace

bool TaskDlgDatumParameters::accept()
{
    if (!ViewProvider) {
        return reject();
    }

    Part::Datum* pcDatum = ViewProvider->getObject<Part::Datum>();
    auto pcActiveBody = PartDesignGui::getBodyFor(pcDatum, false);
    auto pcActivePart = PartDesignGui::getPartFor(pcActiveBody, false);

    // see if we are able to assign a mode
    if (parameter->getActiveMapMode() == mmDeactivated) {
        QMessageBox msg(Gui::getMainWindow());
        msg.setWindowTitle(tr("Incompatible Reference Set"));
        msg.setText(
            tr("There is no attachment mode that fits the current set"
               " of references. If you choose to continue, the feature will remain where"
               " it is now, and will not be moved as the references change."
               " Continue?")
        );
        msg.addButton(QMessageBox::Yes);
        auto btNo = msg.addButton(QMessageBox::No);
        msg.setDefaultButton(btNo);
        msg.setIcon(QMessageBox::Warning);
        msg.exec();
        if (msg.buttonRole(msg.clickedButton()) == QMessageBox::NoRole) {
            return false;
        }
    }

    // see what to do with external references
    // check the prerequisites for the selected objects
    // the user has to decide which option we should take if external references are used
    bool extReference = false;
    for (App::DocumentObject* obj : pcDatum->AttachmentSupport.getValues()) {
        if (pcActiveBody && !pcActiveBody->hasObject(obj)
            && !pcActiveBody->getOrigin()->hasObject(obj)) {
            extReference = true;
        }
    }

    if (extReference) {
        // The choice is a task panel now (was modal Ui_DlgReference).
        // This dialog closes when accept() returns true, so the panel is
        // shown deferred, after the TaskView removes this dialog; its
        // continuation finishes the accept (copies + attacher accept).
        // On cancel the editor reopens: the command is still open and
        // the feature keeps its live edits, matching the modal Cancel
        // returning to the dialog. (The panel only opens when a body
        // exists, so setEdit always has a body here.)
        std::string docName = pcDatum->getDocument()->getName();
        Gui::ViewProviderDocumentObject* vp = ViewProvider;
        QTimer::singleShot(0, [pcDatum, pcActiveBody, pcActivePart, vp, docName] {
            Gui::Control().showDialog(new PartDesignGui::TaskDlgReference(
                [pcDatum, pcActiveBody, pcActivePart, vp, docName](bool useCopy, bool independent) {
                    finishDatumAccept(
                        pcDatum, pcActiveBody, pcActivePart, vp, docName, useCopy, independent
                    );
                },
                [pcDatum, pcActiveBody] {
                    PartDesignGui::setEdit(pcDatum, pcActiveBody);
                }
            ));
        });
        return true;
    }

    return finishDatumAccept(
        pcDatum, pcActiveBody, pcActivePart, ViewProvider,
        pcDatum->getDocument()->getName(), false, false
    );
}

#include "moc_TaskDatumParameters.cpp"
