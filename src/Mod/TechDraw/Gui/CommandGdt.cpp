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
 * CommandGdt — TechDraw GD&T item 5, piece 4 (placement UX).
 *
 *   TechDraw_FeatureControlFrame — select a face/edge/cylinder of a
 *     model feature (and the part view to display on) → attach a
 *     feature control frame. The frame is created with a valid neutral
 *     default (Flatness 0.05, no datum) and the task panel opens for
 *     the real values.
 *   TechDraw_DatumFeature — select a face of a model feature → attach
 *     a datum feature symbol; the letter auto-assigns (next free
 *     letter on the page, piece 2).
 *
 * Both commands wire the piece-1 anchor (AnchorFeature +
 * AnchorElementKey + AnchorFingerprint, fail-loud) through
 * GdtAnchor::resolveGdtAnchorFromSelection — never positional EdgeN
 * names. A command that cannot resolve the anchor refuses with a
 * console error and a warning dialog and creates nothing. The
 * fingerprint itself is adopted by the App object's first execute;
 * the GUI computes no fingerprint.
 *
 * Placement: after the anchor resolves, the frame/datum is placed
 * near the App ProjectedPoint of the resolved element (view-local
 * mm, y-up), so its leader has somewhere real to point at; the user
 * drags it from there.
 */

#include <QMessageBox>

#include <App/Document.h>
#include <App/DocumentObject.h>
#include <Base/Console.h>
#include <Gui/Application.h>
#include <Gui/Command.h>
#include <Gui/Control.h>
#include <Gui/Document.h>
#include <Gui/MainWindow.h>
#include <Mod/TechDraw/App/DrawPage.h>
#include <Mod/TechDraw/App/DrawViewAnchor.h>
#include <Mod/TechDraw/App/DrawViewDatum.h>
#include <Mod/TechDraw/App/DrawViewFeatureControlFrame.h>
#include <Mod/TechDraw/App/DrawViewPart.h>

#include "DrawGuiUtil.h"
#include "GdtAnchor.h"
#include "ViewProviderFeatureControlFrame.h"

using namespace TechDrawGui;

namespace
{

void refuse(const std::string& error)
{
    Base::Console().error("TechDraw GD&T: %s\n", error.c_str());
    QMessageBox::warning(Gui::getMainWindow(), QObject::tr("Feature control frame"),
                         QString::fromStdString(error));
}

// Place an anchored view near the projected position of its resolved
// element (view-local mm, y-up: the App ProjectedPoint is scene
// oriented, so its y is inverted here — same convention as the
// piece-3 prep placements).
void placeNearProjected(TechDraw::DrawViewAnchor* anchored, double dx, double dy)
{
    Base::Vector3d pp = anchored->ProjectedPoint.getValue();
    anchored->X.setValue(pp.x + dx);
    anchored->Y.setValue(-pp.y + dy);
}

}  // namespace

//===========================================================================
// TechDraw_FeatureControlFrame
//===========================================================================

DEF_STD_CMD_A(CmdTechDrawFeatureControlFrame)

CmdTechDrawFeatureControlFrame::CmdTechDrawFeatureControlFrame()
    : Command("TechDraw_FeatureControlFrame")
{
    sAppModule = "TechDraw";
    sGroup = QT_TR_NOOP("TechDraw");
    sMenuText = QT_TR_NOOP("Feature Control Frame");
    sToolTipText = QT_TR_NOOP("Attaches a feature control frame to the selected feature");
    sWhatsThis = "TechDraw_FeatureControlFrame";
    sStatusTip = sToolTipText;
    sPixmap = "TechDraw_Balloon";
}

void CmdTechDrawFeatureControlFrame::activated(int iMsg)
{
    Q_UNUSED(iMsg);
    GdtAnchorSelection anchor;
    std::string error;
    if (!resolveGdtAnchorFromSelection(anchor, false, error)) {
        refuse(error);
        return;
    }

    App::Document* doc = getDocument();
    std::string featName = doc->getUniqueObjectName("FeatureControlFrame");
    openCommand(QT_TRANSLATE_NOOP("Command", "Create feature control frame"));
    auto* frame = doc->addObject<TechDraw::DrawViewFeatureControlFrame>(featName.c_str());
    frame->AnchorFeature.setValue(anchor.feature);
    frame->AnchorElementKey.setValue(anchor.elementKey);
    frame->AnchorView.setValue(anchor.view);
    // Valid neutral default (a form tolerance takes no datum); the
    // task panel sets the real values.
    frame->Symbol.setValue("Flatness");
    frame->ToleranceValue.setValue(0.05);
    anchor.page->addView(frame);
    doc->recompute();
    if (!frame->isValid() || frame->ResolvedSlot.getValue() < 0) {
        abortCommand();
        refuse("The frame's anchor could not be resolved on '"
               + std::string(anchor.feature->getNameInDocument())
               + "' — refusing to create an unanchored frame. "
                 "See the console for the App error.");
        return;
    }
    placeNearProjected(frame, 25.0, 14.0);
    frame->recomputeFeature();
    commitCommand();

    Base::Console().message("TechDraw GD&T: frame '%s' anchored to %s %s (key %s)\n",
                            featName.c_str(), anchor.feature->getNameInDocument(),
                            anchor.subName.c_str(), anchor.elementKey.c_str());

    // Open the task panel for the real values (the balloon pattern:
    // creation is committed; the edit runs in its own transaction).
    Gui::Document* guiDoc = Gui::Application::Instance->getDocument(doc);
    if (guiDoc) {
        if (auto* vp = freecad_cast<ViewProviderFeatureControlFrame*>(
                guiDoc->getViewProvider(frame))) {
            vp->startDefaultEditMode();
        }
        else {
            Base::Console().error("TechDraw GD&T: no view provider for frame '%s' — "
                                  "cannot open the task panel\n",
                                  featName.c_str());
        }
    }
    updateActive();
    Gui::Selection().clearSelection();
}

bool CmdTechDrawFeatureControlFrame::isActive()
{
    bool havePage = DrawGuiUtil::needPage(this);
    bool haveView = DrawGuiUtil::needView(this, true);
    bool taskInProgress = Gui::Control().activeDialog();
    return (havePage && haveView && !taskInProgress);
}

//===========================================================================
// TechDraw_DatumFeature
//===========================================================================

DEF_STD_CMD_A(CmdTechDrawDatumFeature)

CmdTechDrawDatumFeature::CmdTechDrawDatumFeature() : Command("TechDraw_DatumFeature")
{
    sAppModule = "TechDraw";
    sGroup = QT_TR_NOOP("TechDraw");
    sMenuText = QT_TR_NOOP("Datum Feature");
    sToolTipText = QT_TR_NOOP("Attaches a datum feature symbol to the selected face");
    sWhatsThis = "TechDraw_DatumFeature";
    sStatusTip = sToolTipText;
    sPixmap = "TechDraw_Balloon";
}

void CmdTechDrawDatumFeature::activated(int iMsg)
{
    Q_UNUSED(iMsg);
    GdtAnchorSelection anchor;
    std::string error;
    if (!resolveGdtAnchorFromSelection(anchor, true, error)) {
        refuse(error);
        return;
    }
    if (!gdtSubElementIsPlanarFace(anchor.feature, anchor.subName)) {
        refuse("A datum attaches to a planar face — '" + anchor.subName + "' on '"
               + std::string(anchor.feature->getNameInDocument())
               + "' is not planar. Select a planar face.");
        return;
    }

    App::Document* doc = getDocument();
    std::string featName = doc->getUniqueObjectName("Datum");
    openCommand(QT_TRANSLATE_NOOP("Command", "Create datum feature"));
    auto* datum = doc->addObject<TechDraw::DrawViewDatum>(featName.c_str());
    datum->AnchorFeature.setValue(anchor.feature);
    datum->AnchorElementKey.setValue(anchor.elementKey);
    datum->AnchorView.setValue(anchor.view);
    anchor.page->addView(datum);
    doc->recompute();
    if (!datum->isValid() || datum->ResolvedSlot.getValue() < 0) {
        abortCommand();
        refuse("The datum's anchor could not be resolved on '"
               + std::string(anchor.feature->getNameInDocument())
               + "' — refusing to create an unanchored datum. "
                 "See the console for the App error.");
        return;
    }
    placeNearProjected(datum, -30.0, -28.0);
    datum->recomputeFeature();
    commitCommand();

    Base::Console().message("TechDraw GD&T: datum '%s' (letter %s) anchored to %s %s\n",
                            featName.c_str(), datum->DatumLetter.getValue(),
                            anchor.feature->getNameInDocument(), anchor.subName.c_str());
    updateActive();
    Gui::Selection().clearSelection();
}

bool CmdTechDrawDatumFeature::isActive()
{
    bool havePage = DrawGuiUtil::needPage(this);
    bool haveView = DrawGuiUtil::needView(this, true);
    bool taskInProgress = Gui::Control().activeDialog();
    return (havePage && haveView && !taskInProgress);
}

void CreateTechDrawCommandsGdt()
{
    Gui::CommandManager& rcCmdMgr = Gui::Application::Instance->commandManager();
    rcCmdMgr.addCommand(new CmdTechDrawFeatureControlFrame());
    rcCmdMgr.addCommand(new CmdTechDrawDatumFeature());
}
