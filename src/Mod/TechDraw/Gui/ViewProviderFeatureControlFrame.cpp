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

#include <QMenu>

#include <Gui/ActionFunction.h>
#include <Gui/Control.h>
#include <Gui/Selection/Selection.h>
#include <Gui/ViewProviderDocumentObject.h>

#include <Mod/TechDraw/App/LineGroup.h>
#include <Mod/TechDraw/App/Preferences.h>

#include "PreferencesGui.h"
#include "QGIView.h"
#include "QGIViewFeatureControlFrame.h"
#include "TaskFeatureControlFrame.h"
#include "ViewProviderFeatureControlFrame.h"
#include "ViewProviderPage.h"
#include "ZVALUE.h"


using namespace TechDrawGui;

PROPERTY_SOURCE(TechDrawGui::ViewProviderFeatureControlFrame,
                TechDrawGui::ViewProviderDrawingView)

ViewProviderFeatureControlFrame::ViewProviderFeatureControlFrame()
{
    sPixmap = "TechDraw_TreeView";

    static const char* group = "Feature Control Frame Format";

    ADD_PROPERTY_TYPE(Font, (TechDraw::Preferences::labelFont().c_str()), group, App::Prop_None,
                      "The name of the font to use");
    ADD_PROPERTY_TYPE(Fontsize, (TechDraw::Preferences::dimFontSizeMM()), group, App::Prop_None,
                      "Frame text size in units");
    double weight = TechDraw::LineGroup::getDefaultWidth("Thin");
    ADD_PROPERTY_TYPE(LineWidth, (weight), group, App::Prop_None, "Frame line width");
    ADD_PROPERTY_TYPE(Color, (PreferencesGui::dimColor()), group, App::Prop_None,
                      "Color of the frame");

    StackOrder.setValue(ZVALUE::DIMENSION);
}

void ViewProviderFeatureControlFrame::updateData(const App::Property* prop)
{
    // Frame handles X, Y updates differently than other QGIView
    // (call QGIViewFeatureControlFrame::updateView) — same pattern
    // as ViewProviderBalloon.
    if (prop == &(getViewObject()->X) || prop == &(getViewObject()->Y)) {
        QGIView* qgiv = getQView();
        if (qgiv) {
            qgiv->updateView(true);
        }
    }
    if (prop == &(getViewObject()->AnchorView)) {
        // Ensure the QGraphicsItems hierarchy matches the DocumentObject's
        if (ViewProviderPage* vpp = getViewProviderPage()) {
            vpp->fixSceneDependencies();
        }
    }

    // Skip QGIView X, Y processing - do not call ViewProviderDrawingView
    Gui::ViewProviderDocumentObject::updateData(prop);
}

void ViewProviderFeatureControlFrame::onChanged(const App::Property* prop)
{
    if ((prop == &Font) || (prop == &Fontsize) || (prop == &Color)
        || (prop == &LineWidth)) {
        QGIView* qgiv = getQView();
        if (qgiv) {
            qgiv->updateView(true);
        }
    }
    Gui::ViewProviderDocumentObject::onChanged(prop);
}

TechDraw::DrawViewFeatureControlFrame* ViewProviderFeatureControlFrame::getViewObject() const
{
    return dynamic_cast<TechDraw::DrawViewFeatureControlFrame*>(pcObject);
}

bool ViewProviderFeatureControlFrame::doubleClicked()
{
    startDefaultEditMode();
    return true;
}

void ViewProviderFeatureControlFrame::setupContextMenu(QMenu* menu, QObject* receiver,
                                                      const char* member)
{
    auto* func = new Gui::ActionFunction(menu);
    QAction* act = menu->addAction(QObject::tr("Edit %1").arg(QString::fromUtf8(getObject()->Label.getValue())));
    act->setData(QVariant((int)ViewProvider::Default));
    func->trigger(act, [this]() {
        this->startDefaultEditMode();
    });

    ViewProviderDrawingView::setupContextMenu(menu, receiver, member);
}

bool ViewProviderFeatureControlFrame::setEdit(int ModNum)
{
    if (ModNum != ViewProvider::Default) {
        return ViewProviderDrawingView::setEdit(ModNum);
    }
    if (Gui::Control().activeDialog()) {
        return false;
    }
    Gui::Selection().clearSelection();
    Gui::Control().showDialog(new TaskDlgFeatureControlFrame(getViewObject(), this));
    return true;
}
