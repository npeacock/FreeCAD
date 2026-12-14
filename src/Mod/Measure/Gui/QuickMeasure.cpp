// SPDX-License-Identifier: LGPL-2.1-or-later

/***************************************************************************
 *   Copyright (c) 2023 Pierre-Louis Boyer <development@Ondsel.com>        *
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


#include <cmath>
#include <cstdint>
#include <sstream>
#include <vector>
#include <QTimer>

#include <TopExp.hxx>
#include <TopTools_IndexedMapOfShape.hxx>



#include <App/Document.h>
#include <App/DocumentObject.h>
#include <App/Link.h>
#include <App/Part.h>
#include <Base/UnitsApi.h>
#include <Gui/Application.h>
#include <Gui/MainWindow.h>
#include <Gui/Selection/Selection.h>
#include <Gui/Control.h>

#include <Mod/Part/App/PartFeature.h>
#include <Mod/Part/App/TopoShape.h>
#include <Mod/Part/App/DatumFeature.h>

#include <Mod/Measure/App/Measurement.h>

#include "QuickMeasure.h"

using namespace Measure;
using namespace MeasureGui;

FC_LOG_LEVEL_INIT("QuickMeasure", true, true)

QuickMeasure::QuickMeasure(QObject* parent)
    : QObject(parent)
    , measurement {new Measure::Measurement()}
{
    selectionTimer = new QTimer(this);
    // R-17: single-shot. The timer is a 100 ms debounce for one
    // selection change; as a repeating timer it fired every
    // 100 ms for the whole session (pendingProcessing made each
    // extra firing a no-op, but the wakeups never stopped).
    selectionTimer->setSingleShot(true);
    pendingProcessing = false;
    connect(selectionTimer, &QTimer::timeout, this, &QuickMeasure::processSelection);
}

QuickMeasure::~QuickMeasure()
{
    delete selectionTimer;
    delete measurement;
}

void QuickMeasure::onSelectionChanged(const Gui::SelectionChanges& msg)
{
    if (shouldMeasure(msg)) {
        if (!pendingProcessing) {
            selectionTimer->start(100);
        }
        pendingProcessing = true;
    }
}

void QuickMeasure::processSelection()
{
    if (pendingProcessing) {
        pendingProcessing = false;
        try {
            tryMeasureSelection();
        }
        catch (const Base::IndexError&) {
            // ignore this exception because it can be caused by trying to access a non-existing
            // sub-element e.g. when selecting a construction geometry in sketcher
            print(QStringLiteral(""));  // R-17: clear the stale readout
        }
        catch (const Base::ValueError&) {
            // ignore this exception because it can be caused by trying to access a non-existing
            // sub-element e.g. when selecting a constraint in sketcher
            print(QStringLiteral(""));  // R-17: clear the stale readout
        }
        catch (const Base::Exception& e) {
            // R-17: the previous measurement no longer describes
            // the selection -- clear it instead of leaving a stale
            // readout that looks current.
            print(QStringLiteral(""));
            e.reportException();
        }
        catch (const Standard_Failure& e) {
            print(QStringLiteral(""));
            FC_ERR(e);
        }
        catch (...) {
            print(QStringLiteral(""));
            FC_ERR("Unhandled unknown exception");
        }
    }
}

void QuickMeasure::tryMeasureSelection()
{
    Gui::Document* doc = Gui::Application::Instance->activeDocument();
    measurement->clear();
    if (doc && Gui::Control().activeDialog(nullptr) == nullptr) {
        // we (still) have a doc and are not in a tool dialog where the user needs to click on stuff
        addSelectionToMeasurement();
    }
    printResult();
}

bool QuickMeasure::shouldMeasure(const Gui::SelectionChanges& msg) const
{
    if (!Gui::getMainWindow()->isRightSideMessageVisible()) {
        // don't measure if there's no where to show the result
        return false;
    }

    Gui::Document* doc = Gui::Application::Instance->activeDocument();
    if (!doc) {
        // no active document
        return false;
    }

    if (msg.Type == Gui::SelectionChanges::AddSelection
        || msg.Type == Gui::SelectionChanges::RmvSelection
        || msg.Type == Gui::SelectionChanges::SetSelection
        || msg.Type == Gui::SelectionChanges::ClrSelection) {
        // the event is about a change in selected objects
        return true;
    }
    return false;
}

bool QuickMeasure::isObjAcceptable(App::DocumentObject* obj)
{
    // only measure shapes. Exclude datums that derive from Part::Feature
    if (obj && obj->isDerivedFrom<Part::Feature>() && !obj->isDerivedFrom<Part::Datum>()) {
        return true;
    }

    return false;
}

void QuickMeasure::addSelectionToMeasurement()
{
    int count = 0;
    int limit = 100;

    auto selObjs = Gui::Selection().getSelectionEx(
        nullptr,
        App::DocumentObject::getClassTypeId(),
        Gui::ResolveMode::NoResolve
    );

    for (auto& selObj : selObjs) {
        App::DocumentObject* rootObj = selObj.getObject();
        const std::vector<std::string> subNames = selObj.getSubNames();

        // Check that there's not too many selection
        count += subNames.empty() ? 1 : subNames.size();
        if (count > limit) {
            measurement->clear();
            return;
        }

        if (subNames.empty()) {
            if (isObjAcceptable(rootObj)) {
                measurement->addReference3D(rootObj, "");
            }
            continue;
        }

        for (auto& subName : subNames) {
            App::DocumentObject* obj = rootObj->getSubObject(subName.c_str());

            if (!isObjAcceptable(obj)) {
                continue;
            }
            measurement->addReference3D(rootObj, subName);
        }
    }
}

static QString areaStr(double value)
{
    Base::Quantity area(value, Base::Unit::Area);
    return QString::fromStdString(Base::UnitsApi::toUnicodeSuperscript(area.getUserString()));
}

static QString lengthStr(double value)
{
    Base::Quantity dist(value, Base::Unit::Length);
    return QString::fromStdString(dist.getUserString());
}

static QString angleStr(double value)
{
    Base::Quantity dist(value, Base::Unit::Angle);
    return QString::fromStdString(dist.getUserString());
}

namespace {
// True when the two shape lists hold the same TShapes in order. The
// cache key already carries the TShape pointers; this is the explicit
// check that the stored shapes are the ones the key names, so a future
// key change cannot silently reintroduce aliasing.
bool sameTShapeSet(const std::vector<TopoDS_Shape>& a, const std::vector<TopoDS_Shape>& b)
{
    if (a.size() != b.size()) {
        return false;
    }
    for (size_t i = 0; i < a.size(); ++i) {
        if (a[i].TShape().get() != b[i].TShape().get()) {
            return false;
        }
    }
    return true;
}
}  // namespace

void QuickMeasure::printResult()
{
    MeasureType mtype = measurement->getType();
    if (mtype == MeasureType::Surfaces) {
        print(tr("Total area: %1").arg(areaStr(measurement->area())));
    }
    // A3: volumes re-enabled behind the perf guard below. The branch was
    // commented out because computing the volumes/area of solids makes a
    // significant slow down in selection of complex solids; the guard keeps
    // that cost bounded (MaxVolumeFaces) and the cache keeps repeated
    // selections free. Single-line format: the status-bar label is one line,
    // and the ModernDisplay selection observer composes on this text.
    else if (mtype == MeasureType::Volumes) {
        int faces = countReferencedFaces();
        if (faces > MaxVolumeFaces) {
            print(tr("Volume: too complex (%1 faces)").arg(faces));
        }
        else {
            std::vector<TopoDS_Shape> shapes;
            std::string key = volumeCacheKey(faces, shapes);
            double vol;
            double area;
            auto it = volumeCache.find(key);
            if (it != volumeCache.end() && sameTShapeSet(it->second.shapes, shapes)) {
                vol = it->second.volume;
                area = it->second.area;
            }
            else {
                vol = measurement->volume();
                area = measurement->area();
                if (volumeCache.size() >= MaxVolumeCacheEntries) {
                    volumeCache.clear();
                }
                volumeCache.emplace(key, VolumeCacheEntry{shapes, vol, area});
            }
            Base::Quantity volQ(vol, Base::Unit::Volume);
            Base::Quantity areaQ(area, Base::Unit::Area);
            print(tr("Volume: %1, Area: %2")
                      .arg(QString::fromStdString(volQ.getSafeUserString()))
                      .arg(QString::fromStdString(areaQ.getSafeUserString())));
        }
    }
    else if (mtype == MeasureType::TwoPlanes) {
        print(tr("Nominal distance: %1").arg(lengthStr(measurement->planePlaneDistance())));
    }
    else if (mtype == MeasureType::TwoDiscs) {
        print(tr("Nominal distance: %1, Axis distance: %2")
                  .arg(
                      lengthStr(measurement->planePlaneDistance()),
                      lengthStr(measurement->discAxisDistance())
                  ));
    }
    else if (mtype == MeasureType::Cone || mtype == MeasureType::Plane) {
        print(tr("Area: %1").arg(areaStr(measurement->area())));
    }
    else if (
        mtype == MeasureType::CylinderSection || mtype == MeasureType::Sphere
        || mtype == MeasureType::Torus
    ) {
        print(tr("Area: %1, Radius: %2")
                  .arg(areaStr(measurement->area()), lengthStr(measurement->radius())));
    }
    else if (mtype == MeasureType::Cylinder || mtype == MeasureType::Disc) {
        print(tr("Area: %1, Diameter: %2")
                  .arg(areaStr(measurement->area()), lengthStr(measurement->diameter())));
    }
    else if (mtype == MeasureType::TwoCylinders) {

        double angle = measurement->angle();

        if (angle <= Precision::Confusion()) {
            print(
                tr("Total area: %1, Axis distance: %2")
                    .arg(areaStr(measurement->area()), lengthStr(measurement->cylinderAxisDistance()))
            );
        }
        else {
            print(tr("Total area: %1, Axis distance: %2, Axis angle: %3")
                      .arg(
                          areaStr(measurement->area()),
                          lengthStr(measurement->cylinderAxisDistance()),
                          angleStr(angle)
                      ));
        }
    }
    else if (mtype == MeasureType::Edges) {
        print(tr("Total length: %1").arg(lengthStr(measurement->length())));
    }
    else if (mtype == MeasureType::TwoParallelLines) {
        print(tr("Nominal distance: %1").arg(lengthStr(measurement->lineLineDistance())));
    }
    else if (mtype == MeasureType::TwoLines) {
        print(tr("Angle: %1, Total length: %2")
                  .arg(angleStr(measurement->angle()), lengthStr(measurement->length())));
    }
    else if (mtype == MeasureType::Line) {
        print(tr("Length: %1").arg(lengthStr(measurement->length())));
    }
    else if (mtype == MeasureType::CircleArc) {
        print(tr("Radius: %1").arg(lengthStr(measurement->radius())));
    }
    else if (mtype == MeasureType::Circle) {
        print(tr("Diameter: %1").arg(lengthStr(measurement->diameter())));
    }
    else if (mtype == MeasureType::PointToPoint) {
        print(tr("Distance: %1").arg(lengthStr(measurement->length())));
    }
    else if (mtype == MeasureType::PointToEdge || mtype == MeasureType::PointToSurface) {
        print(tr("Minimum distance: %1").arg(lengthStr(measurement->length())));
    }
    else if (mtype == MeasureType::PointToCylinder) {
        print(
            tr("Minimum distance: %1, Axis distance: %2")
                .arg(lengthStr(measurement->length()), lengthStr(measurement->cylinderAxisDistance()))
        );
    }
    else if (mtype == MeasureType::PointToCircle) {
        print(
            tr("Minimum distance: %1, Center distance: %2")
                .arg(lengthStr(measurement->length()), lengthStr(measurement->circleCenterDistance()))
        );
    }
    else if (mtype == MeasureType::TwoCircles) {
        double angle = measurement->angle();
        if (angle <= Precision::Confusion()) {
            print(tr("Total length: %1, Center distance: %2")
                      .arg(
                          lengthStr(measurement->length()),
                          lengthStr(measurement->circleCenterDistance())
                      ));
        }
        else {
            print(tr("Total length: %1, Center distance: %2, Axis angle: %3")
                      .arg(
                          lengthStr(measurement->length()),
                          lengthStr(measurement->circleCenterDistance()),
                          angleStr(angle)
                      ));
        }
    }
    else if (mtype == MeasureType::CircleToEdge) {
        print(
            tr("Total length: %1, Center distance: %2")
                .arg(lengthStr(measurement->length()), lengthStr(measurement->circleCenterDistance()))
        );
    }
    else if (mtype == MeasureType::CircleToSurface) {
        print(tr("Center surface distance: %1").arg(lengthStr(measurement->circleCenterDistance())));
    }
    else if (mtype == MeasureType::CircleToCylinder) {
        double angle = measurement->angle();
        if (angle <= Precision::Confusion()) {
            print(tr("Center axis distance: %1").arg(lengthStr(measurement->cylinderAxisDistance())));
        }
        else {
            print(tr("Center axis distance: %1, Axis angle: %2")
                      .arg(lengthStr(measurement->cylinderAxisDistance()), angleStr(angle)));
        }
    }
    else {
        print(QStringLiteral(""));
    }
}

std::vector<TopoDS_Shape> QuickMeasure::referencedShapes() const
{
    std::vector<TopoDS_Shape> shapes;
    const std::vector<App::DocumentObject*>& objects = measurement->References3D.getValues();
    const std::vector<std::string>& subElements = measurement->References3D.getSubValues();
    for (size_t i = 0; i < objects.size(); ++i) {
        TopoDS_Shape shape = Part::Feature::getShape(
            objects[i],
            Part::ShapeOption::NeedSubElement | Part::ShapeOption::ResolveLink
                | Part::ShapeOption::Transform,
            subElements[i].c_str()
        );
        if (!shape.IsNull() && !shape.Infinite()) {
            shapes.push_back(shape);
        }
    }
    return shapes;
}

int QuickMeasure::countReferencedFaces() const
{
    int faces = 0;
    for (const auto& shape : referencedShapes()) {
        TopTools_IndexedMapOfShape faceMap;
        TopExp::MapShapes(shape, TopAbs_FACE, faceMap);
        faces += static_cast<int>(faceMap.Extent());
    }
    return faces;
}

std::string QuickMeasure::volumeCacheKey(int faceCount, std::vector<TopoDS_Shape>& shapesOut) const
{
    // Volume and area are invariant under rigid motion, so the cache
    // identity is the underlying TShape, not the located shape:
    // std::hash<TopoDS_Shape> mixes in the TopLoc_Location datum, and
    // Part::Feature::getShape materialises a fresh location datum on
    // every call, so that hash differs between two selections of the
    // same object (measured: consecutive keys differed) and the cache
    // never hit. The key therefore carries the TShape pointer itself,
    // plus the owning DocumentObject* (same-named objects in different
    // documents must not collide), the location scale factor, and the
    // subelement.
    //
    // A raw TShape pointer alone is NOT a sound key: a recompute frees
    // the old TShape, and the new one can be allocated at the same
    // address, which would return a stale volume. That is why the
    // shapes derived here are returned in shapesOut and stored in the
    // cache entry — while an entry lives, its TShapes stay alive and
    // their addresses cannot be reused. The pointer in the key is then
    // exact identity, and the lookup additionally verifies the stored
    // shapes match (sameTShapeSet).
    shapesOut.clear();
    std::ostringstream key;
    key << faceCount << ':';
    const std::vector<App::DocumentObject*>& objects = measurement->References3D.getValues();
    const std::vector<std::string>& subElements = measurement->References3D.getSubValues();
    for (size_t i = 0; i < objects.size(); ++i) {
        TopoDS_Shape shape = Part::Feature::getShape(
            objects[i],
            Part::ShapeOption::NeedSubElement | Part::ShapeOption::ResolveLink
                | Part::ShapeOption::Transform,
            subElements[i].c_str()
        );
        if (shape.IsNull() || shape.Infinite()) {
            continue;
        }
        shapesOut.push_back(shape);
        key << reinterpret_cast<std::uintptr_t>(objects[i]) << ':';
        key << reinterpret_cast<std::uintptr_t>(shape.TShape().get()) << ':';
        key << shape.Location().Transformation().ScaleFactor() << ':';
        key << subElements[i] << ';';
    }
    return key.str();
}

void QuickMeasure::print(const QString& message)
{
    Gui::getMainWindow()->setRightSideMessage(message);
}


#include "moc_QuickMeasure.cpp"
