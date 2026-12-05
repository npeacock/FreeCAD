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
 *   This library  is distributed in the hope that it is useful,           *
 *   but WITHOUT ANY WARRANTY; without even the implied warranty of        *
 *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the         *
 *   GNU Library General Public License for more details.                  *
 *                                                                         *
 *   You should have received a copy of the GNU Library General Public     *
 *   License along with the FreeCAD source code.                           *
 *                                                                         *
 ***************************************************************************/

#include "PreCompiled.h"

#include "DrawViewDatum.h"

#include <string>
#include <vector>

#include <App/Document.h>
#include <Base/Console.h>
#include <Base/Exception.h>

#include "DrawPage.h"


using namespace TechDraw;

PROPERTY_SOURCE(TechDraw::DrawViewDatum, TechDraw::DrawViewAnchor)

namespace
{

// Fail loud: console error + exception, so the object goes Invalid and
// a duplicate letter is never silently stored. Throws.
[[noreturn]] void datumFail(const DrawViewDatum* self, const std::string& message)
{
    Base::Console().error("DrawViewDatum '%s': %s\n", self->getNameInDocument(),
                          message.c_str());
    throw Base::RuntimeError(message);
}

}  // namespace

DrawViewDatum::DrawViewDatum()
{
    ADD_PROPERTY_TYPE(DatumLetter, (""), "Datum", App::Prop_None,
                      "Datum letter (A, B, C, ...). Empty at creation: auto-assigned "
                      "to the next free letter on the page. A letter already used by "
                      "another datum on the same page is refused.");
    // A datum face is identified by its plane, not its size (a datum on
    // the base face must survive a 60 -> 70 size edit), so the anchor
    // runs in Plane fingerprint mode: kind + type + plane normal +
    // plane offset, ignoring area and extents.
    AnchorFingerprintMode.setValue("Plane");
}

DrawViewDatum::~DrawViewDatum() = default;

App::DocumentObjectExecReturn* DrawViewDatum::execute()
{
    // --- anchor resolution first (base class): fail-loud on anchor loss ---
    App::DocumentObjectExecReturn* ret = DrawViewAnchor::execute();

    // --- sibling datums on the same page (whole document if not on a page yet) ---
    std::vector<DrawViewDatum*> siblings;
    if (DrawPage* page = findParentPage()) {
        for (App::DocumentObject* obj : page->getViews()) {
            auto* datum = freecad_cast<DrawViewDatum*>(obj);
            if (datum && datum != this) {
                siblings.push_back(datum);
            }
        }
    }
    else if (App::Document* doc = getDocument()) {
        for (App::DocumentObject* obj : doc->getObjects()) {
            auto* datum = freecad_cast<DrawViewDatum*>(obj);
            if (datum && datum != this) {
                siblings.push_back(datum);
            }
        }
    }

    std::string letter = DatumLetter.getValue();
    if (letter.empty()) {
        // Auto-assign the next free letter, A then B then C...
        // (Setting a property inside execute() is the proven pattern:
        // DrawViewAnchor adopts AnchorFingerprint the same way.)
        std::string used;
        for (DrawViewDatum* sibling : siblings) {
            used += sibling->DatumLetter.getValue();
        }
        char next = '\0';
        for (char c = 'A'; c <= 'Z'; ++c) {
            if (used.find(c) == std::string::npos) {
                next = c;
                break;
            }
        }
        if (!next) {
            datumFail(this, "no free datum letter on this page (A-Z exhausted)");
        }
        letter = std::string(1, next);
        DatumLetter.setValue(letter);
    }
    else {
        if (letter.size() != 1 || letter[0] < 'A' || letter[0] > 'Z') {
            datumFail(this,
                      "DatumLetter '" + letter + "' is invalid (a single capital letter A-Z)");
        }
        for (DrawViewDatum* sibling : siblings) {
            if (sibling->DatumLetter.getValue() == letter) {
                datumFail(this,
                          "datum letter '" + letter + "' is already used by '"
                              + std::string(sibling->getNameInDocument())
                              + "' on this page - a letter cannot be assigned twice on one page");
            }
        }
    }

    return ret;
}
