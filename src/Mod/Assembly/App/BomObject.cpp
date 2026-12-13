// SPDX-License-Identifier: LGPL-2.1-or-later
/****************************************************************************
 *                                                                          *
 *   Copyright (c) 2023 Ondsel <development@ondsel.com>                     *
 *                                                                          *
 *   This file is part of FreeCAD.                                          *
 *                                                                          *
 *   FreeCAD is free software: you can redistribute it and/or modify it     *
 *   under the terms of the GNU Lesser General Public License as            *
 *   published by the Free Software Foundation, either version 2.1 of the   *
 *   License, or (at your option) any later version.                        *
 *                                                                          *
 *   FreeCAD is distributed in the hope that it will be useful, but         *
 *   WITHOUT ANY WARRANTY; without even the implied warranty of             *
 *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU       *
 *   Lesser General Public License for more details.                        *
 *                                                                          *
 *   You should have received a copy of the GNU Lesser General Public       *
 *   License along with FreeCAD. If not, see                                *
 *   <https://www.gnu.org/licenses/>.                                       *
 *                                                                          *
 ***************************************************************************/

#include <cmath>
#include <set>
#include <vector>

#include <App/Application.h>
#include <App/Document.h>
#include <App/DocumentObjectGroup.h>
#include <App/FeaturePythonPyImp.h>
#include <App/Link.h>
#include <App/PropertyPythonObject.h>
#include <App/Range.h>
#include <Base/Console.h>
#include <Base/Parameter.h>
#include <Base/Placement.h>
#include <Base/Rotation.h>
#include <Base/Tools.h>
#include <Base/Interpreter.h>
#include <QObject>

#include <Mod/Part/App/FeatureCompound.h>
#include <Mod/Part/App/FeatureMirroring.h>
#include <Mod/Part/App/LinkArray.h>
#include <Mod/Part/App/PartFeature.h>
#include <Mod/PartDesign/App/Body.h>
#include <Mod/Spreadsheet/App/Cell.h>

#include "AssemblyObject.h"
#include "AssemblyLink.h"
#include "BomObject.h"
#include "BomObjectPy.h"


using namespace Assembly;

// ================================ Assembly Object ============================

PROPERTY_SOURCE(Assembly::BomObject, Spreadsheet::Sheet)

BomObject::BomObject()
    : Spreadsheet::Sheet()
{
    ADD_PROPERTY_TYPE(
        columnsNames,
        ("Index"),
        "Bom",
        (App::PropertyType)(App::Prop_None),
        "List of the columns of the Bill of Materials."
    );

    ADD_PROPERTY_TYPE(
        detailSubAssemblies,
        (true),
        "Bom",
        (App::PropertyType)(App::Prop_None),
        "Detail sub-assemblies components."
    );

    ADD_PROPERTY_TYPE(
        detailParts,
        (true),
        "Bom",
        (App::PropertyType)(App::Prop_None),
        "Detail Parts sub-components."
    );

    ADD_PROPERTY_TYPE(
        onlyParts,
        (false),
        "Bom",
        (App::PropertyType)(App::Prop_None),
        "Only Part containers will be added. Solids like PartDesign Bodies will be ignored."
    );
}
BomObject::~BomObject() = default;

PyObject* BomObject::getPyObject()
{
    if (PythonObject.is(Py::_None())) {
        // ref counter is set to 1
        PythonObject = Py::Object(new BomObjectPy(this), true);
    }
    return Py::new_reference_to(PythonObject);
}

App::DocumentObjectExecReturn* BomObject::execute()
{
    generateBOM();

    return Spreadsheet::Sheet::execute();
}

void BomObject::saveCustomColumnData()
{
    // This function saves data that is not automatically generated.
    dataElements.clear();
    std::tuple<App::CellAddress, App::CellAddress> res = getUsedRange();
    int maxRow = std::get<1>(res).row();
    int nameColIndex = getColumnIndex("Name");

    for (int row = 1; row <= maxRow; ++row) {

        size_t col = 0;
        // Here we do not iterate columnName : columnsNames.getValues() because they may have
        // changed
        for (size_t i = 0; i < columnsNames.getValues().size(); ++i) {
            std::string columnName = getText(0, i);
            if (columnName != "Index" && columnName != "Name" && columnName != "Quantity"
                && columnName != "File Name") {
                // Base::Console().warning("row col {} {}\n", row, col);
                //  save custom data if any.
                std::string text = getText(row, col);
                if (text != "") {
                    std::string objName = getText(row, nameColIndex);
                    BomDataElement el(objName, columnName, text);
                    dataElements.push_back(el);
                }
            }

            ++col;
        }
    }
}

void BomObject::generateBOM()
{
    saveCustomColumnData();
    clearAll();
    size_t row = 0;
    size_t col = 0;

    auto hGrp = App::GetApplication().GetParameterGroupByPath(
        "User parameter:BaseApp/Preferences/Mod/Assembly"
    );
    mirroredSuffix = hGrp->GetASCII("BomMirroredSuffix", " (mirrored)");

    // Populate headers
    for (auto& columnName : columnsNames.getValues()) {
        setCell(App::CellAddress(row, col), columnName.c_str());
        ++col;
    }
    ++row;

    auto* assembly = getAssembly();
    if (assembly) {
        addObjectChildrenToBom(assembly->getOutList(), row, "");
    }
    else {
        addObjectChildrenToBom(getDocument()->getRootObjectsIgnoreLinks(), row, "");
    }
}

namespace
{

// String-TypeId casts for the Part types below: the class-TypeId
// cast does not resolve for these Mod types from this library
// (measured: freecad_cast<Part::LinkArray*> returned null for a
// live Part::LinkArrayPolar while isDerivedFrom(Base::Type::fromName("Part::LinkArray"))
// was true), so check the registered type name, then cast.
Part::LinkArray* bomLinkArray(App::DocumentObject* obj)
{
    return (obj && obj->isDerivedFrom(Base::Type::fromName("Part::LinkArray")))
        ? static_cast<Part::LinkArray*>(obj)
        : nullptr;
}

Part::Compound* bomCompound(App::DocumentObject* obj)
{
    return (obj && obj->isDerivedFrom(Base::Type::fromName("Part::Compound")))
        ? static_cast<Part::Compound*>(obj)
        : nullptr;
}

Part::Mirroring* bomMirroring(App::DocumentObject* obj)
{
    return (obj && obj->isDerivedFrom(Base::Type::fromName("Part::Mirroring")))
        ? static_cast<Part::Mirroring*>(obj)
        : nullptr;
}

// The object a BOM row counts for ``obj``: assembly links and plain
// links resolve to their linked object; everything else is itself.
// Link arrays are handled by the caller (their elements carry the
// quantity), so they never reach this helper as a row.
App::DocumentObject* bomCountedObject(App::DocumentObject* obj)
{
    if (!obj) {
        return nullptr;
    }
    if (auto* asmLink = freecad_cast<AssemblyLink*>(obj)) {
        return asmLink->getLinkedAssembly();
    }
    if (obj->isDerivedFrom<App::Link>()
        && !obj->isDerivedFrom(Base::Type::fromName("Part::LinkArray"))) {
        return static_cast<App::Link*>(obj)->getLinkedObject();
    }
    return obj;
}

// The components one pattern element stands for.  A pattern over a
// compound (the guided component pattern wraps the placed component
// in a hidden compound so element 1 sits exactly on it) counts each
// compound member once per element; a pattern directly over a
// component counts that component.
std::vector<App::DocumentObject*> patternTargets(Part::LinkArray* array)
{
    // LinkedObject property, not getLinkedObject(): a link array
    // is a link group, so getLinkedObject() returns the array
    // itself (measured), never the patterned component.
    std::vector<App::DocumentObject*> targets;
    App::DocumentObject* linked = array->LinkedObject.getValue();
    if (auto* compound = bomCompound(linked)) {
        for (auto* member : compound->Links.getValues()) {
            if (auto* counted = bomCountedObject(member)) {
                targets.push_back(counted);
            }
        }
    }
    else if (auto* counted = bomCountedObject(linked)) {
        targets.push_back(counted);
    }
    return targets;
}

bool bomElementSuppressed(App::DocumentObject* element)
{
    if (auto* prop = freecad_cast<App::PropertyBool*>(
            element->getPropertyByName("Suppressed"))) {
        return prop->getValue();
    }
    return false;
}

// Unsuppressed pattern elements: the quantity a pattern contributes.
// Suppressed elements are excluded, never counted.  When the array
// shows no element objects, the occurrence counts carry the total.
int patternElementCount(Part::LinkArray* array)
{
    const auto elements = array->ElementList.getValues();
    if (!elements.empty()) {
        int count = 0;
        for (auto* element : elements) {
            if (element && !bomElementSuppressed(element)) {
                ++count;
            }
        }
        return count;
    }
    int count = 1;
    bool any = false;
    for (const char* name : {"Occurrences", "Occurrences2"}) {
        if (auto* prop = freecad_cast<App::PropertyIntegerConstraint*>(
                array->getPropertyByName(name))) {
            count *= static_cast<int>(prop->getValue());
            any = true;
        }
        else if (auto* prop = freecad_cast<App::PropertyInteger*>(
                     array->getPropertyByName(name))) {
            count *= static_cast<int>(prop->getValue());
            any = true;
        }
    }
    return any ? count : 0;
}

}  // namespace

void BomObject::addObjectChildrenToBom(
    std::vector<App::DocumentObject*> objs,
    size_t& row,
    std::string index
)
{
    int quantityColIndex = getColumnIndex("Quantity");
    bool hasQuantityCol = hasQuantityColumn();

    struct SiblingBomEntry
    {
        App::DocumentObject* object;
        bool isMirrored;
        size_t row;
    };
    std::vector<SiblingBomEntry> siblings;

    if (index != "") {
        index = index + ".";
    }

    // Pattern bookkeeping for this sibling list: the hidden pattern
    // source compound is not a physical part, and the seed component
    // it wraps is represented by the pattern elements (element 1
    // sits on the seed), so neither gets its own row -- the pattern
    // row below carries the unsuppressed element count instead.
    // A seed patterned directly (no compound) is likewise carried
    // by its elements.  Other instances of the same component
    // (separate links) still count normally.
    std::set<App::DocumentObject*> patternSources;
    std::set<App::DocumentObject*> patternSeeds;
    for (auto* child : objs) {
        auto* array = bomLinkArray(child);
        if (!array) {
            continue;
        }
        App::DocumentObject* linked = array->LinkedObject.getValue();
        if (auto* compound = bomCompound(linked)) {
            patternSources.insert(compound);
            for (auto* member : compound->Links.getValues()) {
                patternSeeds.insert(member);
            }
        }
        else if (linked) {
            patternSeeds.insert(linked);
        }
    }

    size_t sub_i = 1;

    // Add (or aggregate into) one BOM row for ``counted``.
    auto addRow = [&](App::DocumentObject* counted, bool isMirrored,
                      int quantity, const std::string& displayName) {
        if (!counted || quantity <= 0) {
            return;
        }
        if (!counted->isDerivedFrom<AssemblyObject>()
            && !counted->isDerivedFrom<App::Part>()
            && !(counted->isDerivedFrom<Part::Feature>()
                 && !onlyParts.getValue())) {
            return;
        }
        if (hasQuantityCol) {
            // Aggregate identical components (links, pattern
            // elements, separate instances) into one row.  Note:
            // an object can be used in several parts, in which
            // case we do not want to blindly increment across
            // sibling lists.  Mirrored parts never group with
            // non-mirrored parts.
            for (auto& sibling : siblings) {
                if (counted == sibling.object
                    && isMirrored == sibling.isMirrored) {
                    int qty = std::stoi(
                                  getText(sibling.row, quantityColIndex))
                        + quantity;
                    setCell(
                        App::CellAddress(sibling.row, quantityColIndex),
                        std::to_string(qty).c_str()
                    );
                    return;
                }
            }
        }
        std::string sub_index = index + std::to_string(sub_i);
        ++sub_i;
        size_t childRow = row;
        addObjectToBom(counted, childRow, sub_index, isMirrored,
                       quantity, displayName);
        siblings.push_back({counted, isMirrored, childRow});
        ++row;
        if ((counted->isDerivedFrom<AssemblyObject>()
             && detailSubAssemblies.getValue())
            || (!counted->isDerivedFrom<AssemblyObject>()
                && counted->isDerivedFrom<App::Part>()
                && detailParts.getValue())) {
            addObjectChildrenToBom(counted->getOutList(), row,
                                   sub_index);
        }
    };

    for (auto* child : objs) {
        if (!child) {
            continue;
        }
        if (patternSources.count(child) || patternSeeds.count(child)) {
            continue;
        }

        bool isMirrored = isObjMirrored(child);

        if (auto* array = bomLinkArray(child)) {
            int quantity = patternElementCount(array);
            for (auto* target : patternTargets(array)) {
                addRow(target, isMirrored, quantity, "");
            }
            continue;
        }

        if (auto* mirror = bomMirroring(child)) {
            // A true mirrored copy counts as its source component,
            // mirrored: it aggregates with other mirrors of the
            // same source, never with the original.
            App::DocumentObject* source = mirror->Source.getValue();
            if (auto* compound = bomCompound(source)) {
                for (auto* member : compound->Links.getValues()) {
                    addRow(bomCountedObject(member), true, 1, "");
                }
            }
            else {
                addRow(bomCountedObject(source), true, 1,
                       mirror->Label.getValue());
            }
            continue;
        }

        addRow(bomCountedObject(child), isMirrored, 1, "");
    }
}

bool BomObject::isObjMirrored(App::DocumentObject* obj)
{
    // Determine mirror state based on Scale properties.
    // We multiply scales to handle nested mirroring (e.g., Mirrored LinkElement inside Mirrored
    // LinkGroup = Normal).
    double accumulatedScale = 1.0;
    if (auto* element = freecad_cast<App::LinkElement*>(obj)) {
        accumulatedScale *= element->Scale.getValue();

        if (auto* group = element->getLinkGroup()) {
            accumulatedScale *= group->Scale.getValue();
        }
    }
    else if (auto* link = freecad_cast<App::Link*>(obj)) {
        accumulatedScale *= link->Scale.getValue();
    }
    return accumulatedScale < 0.0;
}

void BomObject::addObjectToBom(
    App::DocumentObject* obj,
    size_t row,
    std::string index,
    bool isMirrored,
    int quantity,
    const std::string& displayName
)
{
    size_t col = 0;
    for (auto& columnName : columnsNames.getValues()) {
        if (columnName == "Index") {
            setCell(App::CellAddress(row, col), (std::string("'") + index).c_str());
        }
        else if (columnName == "Name") {
            std::string name = displayName.empty()
                ? std::string(obj->Label.getValue())
                : displayName;
            // Distinctly label mirrored parts so they are identifiable in the BOM
            if (isMirrored && name == obj->Label.getValue()) {
                name += mirroredSuffix;
            }
            setCell(App::CellAddress(row, col), name.c_str());
        }
        else if (columnName == "File Name") {
            setCell(App::CellAddress(row, col), obj->getDocument()->getFileName());
        }
        else if (columnName == "Quantity") {
            setCell(App::CellAddress(row, col), std::to_string(quantity).c_str());
        }
        else if (columnName.starts_with(".")) {
            // Column names that start with a dot are considered property names
            // Extract the property name
            std::string baseName = columnName.substr(1);

            auto propertyValue = getBomPropertyValue(obj, baseName);
            if (!propertyValue.empty()) {
                setCell(App::CellAddress(row, col), propertyValue.c_str());
            }
        }
        else {
            // load custom data if any.
            for (auto& el : dataElements) {
                if (el.objName == obj->Label.getValue() && el.columnName == columnName) {
                    setCell(App::CellAddress(row, col), el.value.c_str());
                    break;
                }
            }
        }
        ++col;
    }
}

std::string BomObject::getBomPropertyValue(App::DocumentObject* obj, const std::string& baseName)
{
    App::Property* prop = obj->getPropertyByName(baseName.c_str());

    if (!prop) {
        Base::Console().warning("Property not found: {}\n", baseName);
        return QObject::tr("N/A").toStdString();
    }

    // Only support a subset of property types for BOM
    if (auto propStr = freecad_cast<App::PropertyString*>(prop)) {
        return propStr->getValue();
    }
    if (auto propQuantity = freecad_cast<App::PropertyQuantity*>(prop)) {
        return propQuantity->getQuantityValue().getUserString();
    }
    if (auto propEnum = freecad_cast<App::PropertyEnumeration*>(prop)) {
        return propEnum->getValueAsString();
    }
    if (auto propFloat = freecad_cast<App::PropertyFloat*>(prop)) {
        return std::to_string(propFloat->getValue());
    }
    if (auto propInt = freecad_cast<App::PropertyInteger*>(prop)) {
        return std::to_string(propInt->getValue());
    }
    if (auto propBool = freecad_cast<App::PropertyBool*>(prop)) {
        return propBool->getValue() ? "True" : "False";
    }

    Base::Console().warning("Property type not supported for: {}\n", prop->getName());
    return QObject::tr("Not supported").toStdString();
}

AssemblyObject* BomObject::getAssembly() const
{
    for (auto& obj : getInList()) {
        if (obj->isDerivedFrom<AssemblyObject>()) {
            return static_cast<AssemblyObject*>(obj);
        }
    }
    return nullptr;
}

bool BomObject::hasQuantityColumn() const
{
    for (auto& columnName : columnsNames.getValues()) {
        if (columnName == "Quantity") {
            return true;
        }
    }
    return false;
}

std::string Assembly::BomObject::getText(size_t row, size_t col) const
{
    const Spreadsheet::Cell* cell = getCell(App::CellAddress(row, col));
    std::string cellName;
    if (cell) {
        cell->getStringContent(cellName);

        // getStringContent is adding a ' before the string for whatever reason.
        if (!cellName.empty() && cellName.front() == '\'') {
            cellName.erase(0, 1);  // Remove the first character if it's a '
        }
    }

    return cellName;
}

int BomObject::getColumnIndex(std::string name) const
{
    int col = 0;
    for (auto& columnName : columnsNames.getValues()) {
        if (columnName == name) {
            return col;
        }
        ++col;
    }
    return -1;
}
