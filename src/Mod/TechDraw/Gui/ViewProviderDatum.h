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
 * ViewProviderDatum — TechDraw GD&T item 5, piece 3.
 * Minimal ViewProvider for DrawViewDatum: font / size / line width /
 * colour, mirroring ViewProviderBalloon. No task dialog yet —
 * placement UX is piece 4.
 */

#ifndef DRAWINGGUI_VIEWPROVIDERDATUM_H
#define DRAWINGGUI_VIEWPROVIDERDATUM_H

#include <Mod/TechDraw/TechDrawGlobal.h>

#include <App/PropertyStandard.h>
#include <App/PropertyUnits.h>
#include <Mod/TechDraw/App/DrawViewDatum.h>

#include "ViewProviderDrawingView.h"


namespace TechDrawGui
{

class TechDrawGuiExport ViewProviderDatum: public ViewProviderDrawingView
{
    PROPERTY_HEADER_WITH_OVERRIDE(TechDrawGui::ViewProviderDatum);

public:
    ViewProviderDatum();
    ~ViewProviderDatum() override = default;

    App::PropertyFont Font;
    App::PropertyLength Fontsize;
    App::PropertyLength LineWidth;
    App::PropertyColor Color;

    bool useNewSelectionModel() const override { return false; }
    void updateData(const App::Property* prop) override;
    void onChanged(const App::Property* prop) override;

    TechDraw::DrawViewDatum* getViewObject() const override;
};

}  // namespace TechDrawGui

#endif  // DRAWINGGUI_VIEWPROVIDERDATUM_H
