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

#include "GdtAnchor.h"

#include <BRepAdaptor_Surface.hxx>
#include <TopoDS.hxx>

#include <App/Application.h>
#include <App/Document.h>
#include <App/DocumentObject.h>
#include <App/PropertyLinks.h>
#include <Base/Console.h>
#include <Gui/Selection/Selection.h>
#include <Gui/Selection/SelectionObject.h>
#include <Mod/Part/App/PartFeature.h>
#include <Mod/Part/App/TopoShape.h>
#include <Mod/TechDraw/App/DrawPage.h>
#include <Mod/TechDraw/App/DrawUtil.h>
#include <Mod/TechDraw/App/DrawView.h>
#include <Mod/TechDraw/App/DrawViewPart.h>

using namespace TechDrawGui;

namespace
{

// A PartDesign Body carries its shape on the Tip feature; the Tip
// owns the element map the anchor resolves against. Resolved without
// a PartDesign include: a Body is the object with a "Tip" link.
App::DocumentObject* owningFeature(App::DocumentObject* obj)
{
    if (!obj) {
        return nullptr;
    }
    if (auto* tipProp = freecad_cast<App::PropertyLink*>(obj->getPropertyByName("Tip"))) {
        if (App::DocumentObject* tip = tipProp->getValue()) {
            return tip;
        }
    }
    return obj;
}

std::string elementKeyFor(App::DocumentObject* feature, const std::string& subName)
{
    Part::TopoShape shape = Part::Feature::getTopoShape(
        feature, Part::ShapeOption::ResolveLink | Part::ShapeOption::Transform);
    if (shape.isNull()) {
        return {};
    }
    // Reverse lookup: the element map is key -> indexed name; find
    // the key whose indexed name is this subelement.
    for (const auto& mapped : shape.getElementMap()) {
        if (mapped.index.toString() == subName) {
            return mapped.name.toString();
        }
    }
    return {};
}

// A selection subname can arrive in mapped form, e.g.
// "Pad.;#d:1;FAC;:H3a:4,F.Face5": the first component names the
// feature that generated the element, a '#' component IS the
// element-map key, and the last component is the indexed name.
// (The raw stored form, ResolveMode::NoResolve, looks like this;
// the resolved form is a plain "Face5".) Parse it when present so
// the anchor can use the key the selection already carries instead
// of re-deriving it.
bool parseMappedSubName(const std::string& sub, std::string& featureName,
                        std::string& key, std::string& indexed)
{
    std::vector<std::string> parts;
    std::string cur;
    for (char c : sub) {
        if (c == '.') {
            parts.push_back(cur);
            cur.clear();
        }
        else {
            cur.push_back(c);
        }
    }
    parts.push_back(cur);
    if (parts.size() < 3) {
        return false;
    }
    std::string foundKey;
    for (const auto& part : parts) {
        if (!part.empty() && part.front() == '#') {
            foundKey = part;
            break;
        }
    }
    if (foundKey.empty() || parts.front().empty() || parts.front().front() == '#') {
        return false;
    }
    featureName = parts.front();
    key = foundKey;
    indexed = parts.back();
    return !indexed.empty();
}

// Verify a parsed (feature, key, indexed) triple against the
// feature's element map, exactly the way the anchor's direct
// resolution does it.
bool verifyMappedKey(App::DocumentObject* feature, const std::string& key,
                     const std::string& indexed)
{
    if (!feature) {
        return false;
    }
    Part::TopoShape shape = Part::Feature::getTopoShape(
        feature, Part::ShapeOption::ResolveLink | Part::ShapeOption::Transform);
    if (shape.isNull()) {
        return false;
    }
    Data::MappedElement direct = shape.getElementName(key.c_str());
    return direct.name && direct.index && direct.index.toString() == indexed;
}

}  // namespace

bool TechDrawGui::resolveGdtAnchorFromSelection(GdtAnchorSelection& out,
                                                bool datumOnly,
                                                std::string& error)
{
    out = GdtAnchorSelection{};
    // OldStyleElement: the selection comes back with the indexed
    // subname ("Face5") on the object it was picked from, the form
    // the anchor lookup expects. (NoResolve returns the raw stored
    // mapped path "Pad.;#key.Face5" on the Tip — parseMappedSubName
    // below handles that form too, so a raw pick still resolves.)
    auto selection = Gui::Selection().getSelectionEx(
        nullptr, App::DocumentObject::getClassTypeId(), Gui::ResolveMode::OldStyleElement);
    if (selection.empty()) {
        error = datumOnly
            ? "Select a face of the model feature to attach the datum to, "
              "and the part view to display it on."
            : "Select a face or edge of the model feature to attach the frame to, "
              "and the part view to display it on.";
        return false;
    }

    App::DocumentObject* anchorObj = nullptr;
    std::string anchorSub;
    std::string anchorFeatureName;
    std::string anchorKeyFromSelection;
    TechDraw::DrawViewPart* view = nullptr;
    bool sawProjectedSub = false;
    for (auto& sel : selection) {
        App::DocumentObject* obj = sel.getObject();
        if (!obj) {
            continue;
        }
        if (auto* dvp = freecad_cast<TechDraw::DrawViewPart*>(obj)) {
            if (!view) {
                view = dvp;
            }
            if (!sel.getSubNames().empty()) {
                sawProjectedSub = true;
            }
            continue;
        }
        if (obj->isDerivedFrom<TechDraw::DrawView>()) {
            continue;
        }
        // A model object: take the first Face/Edge(/Vertex) subname.
        for (const auto& sub : sel.getSubNames()) {
            // A mapped subname carries its own key + indexed name;
            // the geometry type comes from the indexed tail.
            std::string featName, subKey, indexed;
            std::string geomSub = sub;
            if (parseMappedSubName(sub, featName, subKey, indexed)) {
                geomSub = indexed;
            }
            std::string geomType = TechDraw::DrawUtil::getGeomTypeFromName(geomSub);
            if (geomType == "Face" || geomType == "Edge" || geomType == "Vertex") {
                if (!anchorObj) {
                    anchorObj = obj;
                    anchorSub = geomSub;
                    anchorFeatureName = featName;
                    anchorKeyFromSelection = subKey;
                }
                break;
            }
        }
    }

    if (!anchorObj) {
        if (sawProjectedSub) {
            error = "The selection is a projected edge on the drawing view, which "
                    "carries no 3D element identity. Select the face or edge on "
                    "the 3D model feature instead.";
        }
        else {
            error = datumOnly
                ? "Select a face of the model feature to attach the datum to."
                : "Select a face or edge of the model feature to attach the frame to.";
        }
        return false;
    }

    std::string geomType = TechDraw::DrawUtil::getGeomTypeFromName(anchorSub);
    if (datumOnly && geomType != "Face") {
        error = "A datum attaches to a face — '" + anchorSub + "' is a " + geomType
            + ". Select a face of the model feature.";
        return false;
    }
    if (geomType != "Face" && geomType != "Edge" && geomType != "Vertex") {
        error = "Cannot anchor to '" + anchorSub + "' — only faces, edges and vertices can "
                "carry a feature control frame.";
        return false;
    }

    App::DocumentObject* feature = owningFeature(anchorObj);
    std::string key;
    // 1. The selection may already carry the key (mapped subname):
    //    trust it only after verifying it against that feature's map.
    if (!anchorKeyFromSelection.empty() && !anchorFeatureName.empty()
        && anchorObj->getDocument()) {
        App::DocumentObject* named =
            anchorObj->getDocument()->getObject(anchorFeatureName.c_str());
        if (named && verifyMappedKey(named, anchorKeyFromSelection, anchorSub)) {
            feature = owningFeature(named);
            key = anchorKeyFromSelection;
        }
    }
    // 2. Otherwise reverse-lookup the key in the selected feature's map.
    if (key.empty()) {
        if (!freecad_cast<Part::Feature*>(feature)) {
            error = "Cannot anchor to '" + std::string(feature->getNameInDocument())
                + "' — it is not a Part feature with a shape.";
            return false;
        }
        key = elementKeyFor(feature, anchorSub);
    }
    if (key.empty()) {
        error = "Cannot anchor to '" + anchorSub + "' on '"
            + std::string(feature->getNameInDocument())
            + "' — the element has no element-map key, so the frame could not "
              "survive a model edit. Refusing to create an unanchored frame.";
        return false;
    }
    // The key must resolve back to a real sub-shape now.
    auto [elemType, elemIndex] = Part::TopoShape::shapeTypeAndIndex(anchorSub.c_str());
    Part::TopoShape shape = Part::Feature::getTopoShape(
        feature, Part::ShapeOption::ResolveLink | Part::ShapeOption::Transform);
    if (elemIndex < 1 || shape.getSubTopoShape(elemType, elemIndex, true).isNull()) {
        error = "Cannot anchor to '" + anchorSub + "' on '"
            + std::string(feature->getNameInDocument())
            + "' — the element is not in the feature's current shape.";
        return false;
    }

    if (!view) {
        // No view selected: exactly one DrawViewPart in the document is
        // unambiguous; anything else must be chosen by the user.
        App::Document* doc = App::GetApplication().getActiveDocument();
        if (doc) {
            auto views = doc->getObjectsOfType(TechDraw::DrawViewPart::getClassTypeId());
            if (views.size() == 1) {
                view = freecad_cast<TechDraw::DrawViewPart*>(views.front());
            }
        }
        if (!view) {
            error = "Select the part view the frame is displayed on "
                    "(or keep only one part view in the document).";
            return false;
        }
    }
    TechDraw::DrawPage* page = view->findParentPage();
    if (!page) {
        error = "The selected part view is not on a drawing page.";
        return false;
    }

    out.feature = feature;
    out.subName = anchorSub;
    out.elementKey = key;
    out.view = view;
    out.page = page;
    return true;
}

bool TechDrawGui::gdtSubElementIsPlanarFace(App::DocumentObject* feature,
                                            const std::string& subName)
{
    if (!feature || subName.empty()) {
        return false;
    }
    // Part::Feature::getShape with NeedSubElement returns the raw OCC
    // sub-shape for the named element.
    TopoDS_Shape ts = Part::Feature::getShape(
        feature,
        Part::ShapeOption::NeedSubElement | Part::ShapeOption::ResolveLink
            | Part::ShapeOption::Transform,
        subName.c_str());
    if (ts.IsNull() || ts.ShapeType() != TopAbs_FACE) {
        return false;
    }
    BRepAdaptor_Surface adapt(TopoDS::Face(ts));
    return adapt.GetType() == GeomAbs_Plane;
}
