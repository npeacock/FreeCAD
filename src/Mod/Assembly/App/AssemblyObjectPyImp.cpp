// SPDX-License-Identifier: LGPL-2.1-or-later
/****************************************************************************
 *                                                                          *
 *   Copyright (c) 2024 Ondsel <development@ondsel.com>                     *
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


// inclusion of the generated files (generated out of AssemblyObject.xml)
#include "AssemblyObjectPy.h"
#include "AssemblyObjectPy.cpp"

// 26.3: the generated preDrag() declaration takes (args, kwd); parse the
// named drag_parts argument with the keyword-aware helper.
#include <Base/PyWrapParseTupleAndKeywords.h>

// Assembly piece 2: getSubAssemblies() returns AssemblyLink* -- the type
// is only forward-declared by AssemblyObject.h, so include the full type.
#include "AssemblyLink.h"

using namespace Assembly;

// returns a string which represents the object e.g. when printed in python
std::string AssemblyObjectPy::representation() const
{
    return {"<Assembly object>"};
}

PyObject* AssemblyObjectPy::getCustomAttributes(const char* /*attr*/) const
{
    return nullptr;
}

int AssemblyObjectPy::setCustomAttributes(const char* /*attr*/, PyObject* /*obj*/)
{
    return 0;
}

PyObject* AssemblyObjectPy::solve(PyObject* args) const
{
    PyObject* enableUndoPy;
    bool enableUndo;

    if (!PyArg_ParseTuple(args, "O!", &PyBool_Type, &enableUndoPy)) {
        PyErr_Clear();
        if (!PyArg_ParseTuple(args, "")) {
            return nullptr;
        }
        else {
            enableUndo = false;
        }
    }
    else {
        enableUndo = Base::asBoolean(enableUndoPy);
    }

    int ret = this->getAssemblyObjectPtr()->solve(enableUndo);
    return Py_BuildValue("i", ret);
}

PyObject* AssemblyObjectPy::generateSimulation(PyObject* args) const
{
    PyObject* pyobj;

    if (!PyArg_ParseTuple(args, "O", &pyobj)) {
        return nullptr;
    }
    auto* obj = static_cast<App::DocumentObjectPy*>(pyobj)->getDocumentObjectPtr();
    int ret = this->getAssemblyObjectPtr()->generateSimulation(obj);
    return Py_BuildValue("i", ret);
}

PyObject* AssemblyObjectPy::ensureIdentityPlacements(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    this->getAssemblyObjectPtr()->ensureIdentityPlacements();
    Py_Return;
}

PyObject* AssemblyObjectPy::updateForFrame(PyObject* args) const
{
    unsigned long index {};

    if (!PyArg_ParseTuple(args, "k", &index)) {
        throw Py::RuntimeError("updateForFrame requires an integer index");
    }
    PY_TRY
    {
        this->getAssemblyObjectPtr()->updateForFrame(index);
    }
    PY_CATCH;

    Py_Return;
}

PyObject* AssemblyObjectPy::numberOfFrames(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    size_t ret = this->getAssemblyObjectPtr()->numberOfFrames();
    return Py_BuildValue("k", ret);
}

PyObject* AssemblyObjectPy::updateSolveStatus(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }

    this->getAssemblyObjectPtr()->updateSolveStatus();
    Py_Return;
}

PyObject* AssemblyObjectPy::undoSolve(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    this->getAssemblyObjectPtr()->undoSolve();
    Py_Return;
}

PyObject* AssemblyObjectPy::clearUndo(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    this->getAssemblyObjectPtr()->clearUndo();
    Py_Return;
}

PyObject* AssemblyObjectPy::isPartConnected(PyObject* args) const
{
    PyObject* pyobj;

    if (!PyArg_ParseTuple(args, "O!", &(App::DocumentObjectPy::Type), &pyobj)) {
        return nullptr;
    }
    auto* obj = static_cast<App::DocumentObjectPy*>(pyobj)->getDocumentObjectPtr();
    bool ok = this->getAssemblyObjectPtr()->isPartConnected(obj);
    return Py_BuildValue("O", (ok ? Py_True : Py_False));
}

PyObject* AssemblyObjectPy::isPartGrounded(PyObject* args) const
{
    PyObject* pyobj;

    if (!PyArg_ParseTuple(args, "O!", &(App::DocumentObjectPy::Type), &pyobj)) {
        return nullptr;
    }
    auto* obj = static_cast<App::DocumentObjectPy*>(pyobj)->getDocumentObjectPtr();
    bool ok = this->getAssemblyObjectPtr()->isPartGrounded(obj);
    return Py_BuildValue("O", (ok ? Py_True : Py_False));
}

PyObject* AssemblyObjectPy::isJointConnectingPartToGround(PyObject* args) const
{
    PyObject* pyobj;
    char* pname;

    if (!PyArg_ParseTuple(args, "O!s", &(App::DocumentObjectPy::Type), &pyobj, &pname)) {
        return nullptr;
    }
    auto* obj = static_cast<App::DocumentObjectPy*>(pyobj)->getDocumentObjectPtr();
    bool ok = this->getAssemblyObjectPtr()->isJointConnectingPartToGround(obj, pname);
    return Py_BuildValue("O", (ok ? Py_True : Py_False));
}

PyObject* AssemblyObjectPy::exportAsASMT(PyObject* args) const
{
    char* utf8Name;
    if (!PyArg_ParseTuple(args, "et", "utf-8", &utf8Name)) {
        return nullptr;
    }

    std::string fileName = utf8Name;
    PyMem_Free(utf8Name);

    if (fileName.empty()) {
        PyErr_SetString(PyExc_ValueError, "Passed string is empty");
        return nullptr;
    }

    this->getAssemblyObjectPtr()->exportAsASMT(fileName);

    Py_Return;
}

Py::List AssemblyObjectPy::getJoints() const
{
    Py::List ret;
    std::vector<App::DocumentObject*> list = getAssemblyObjectPtr()->getJoints();

    for (auto It : list) {
        ret.append(Py::Object(It->getPyObject(), true));
    }

    return ret;
}

PyObject* AssemblyObjectPy::getDownstreamParts(PyObject* args) const
{
    PyObject* pyPart;
    PyObject* pyJoint;

    // Parse the two arguments: a part object and a joint object
    if (!PyArg_ParseTuple(
            args,
            "O!O!",
            &(App::DocumentObjectPy::Type),
            &pyPart,
            &(App::DocumentObjectPy::Type),
            &pyJoint
        )) {
        return nullptr;
    }

    auto* part = static_cast<App::DocumentObjectPy*>(pyPart)->getDocumentObjectPtr();
    auto* joint = static_cast<App::DocumentObjectPy*>(pyJoint)->getDocumentObjectPtr();

    // Call the C++ method
    std::vector<Assembly::ObjRef> downstreamParts
        = this->getAssemblyObjectPtr()->getDownstreamParts(part, joint);

    // Convert the result into a Python list of DocumentObjects
    Py::List ret;
    for (const auto& objRef : downstreamParts) {
        if (objRef.obj) {
            ret.append(Py::Object(objRef.obj->getPyObject(), true));
        }
    }

    return Py::new_reference_to(ret);
}

PyObject* AssemblyObjectPy::getLastDoF(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    int ret = this->getAssemblyObjectPtr()->getLastDoF();
    return Py_BuildValue("i", ret);
}

PyObject* AssemblyObjectPy::getLastSolverStatus(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    int ret = this->getAssemblyObjectPtr()->getLastSolverStatus();
    return Py_BuildValue("i", ret);
}

PyObject* AssemblyObjectPy::getLastHasConflicts(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    bool ok = this->getAssemblyObjectPtr()->getLastHasConflicts();
    return Py_BuildValue("O", (ok ? Py_True : Py_False));
}

PyObject* AssemblyObjectPy::getLastHasRedundancies(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    bool ok = this->getAssemblyObjectPtr()->getLastHasRedundancies();
    return Py_BuildValue("O", (ok ? Py_True : Py_False));
}

PyObject* AssemblyObjectPy::getLastHasPartialRedundancies(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    bool ok = this->getAssemblyObjectPtr()->getLastHasPartialRedundancies();
    return Py_BuildValue("O", (ok ? Py_True : Py_False));
}

PyObject* AssemblyObjectPy::getLastHasMalformedConstraints(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    bool ok = this->getAssemblyObjectPtr()->getLastHasMalformedConstraints();
    return Py_BuildValue("O", (ok ? Py_True : Py_False));
}

PyObject* AssemblyObjectPy::getLastConflicting(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    Py::List ret;
    for (const std::string& jointName : this->getAssemblyObjectPtr()->getLastConflicting()) {
        ret.append(Py::String(jointName));
    }
    return Py::new_reference_to(ret);
}

PyObject* AssemblyObjectPy::getLastRedundant(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    Py::List ret;
    for (const std::string& jointName : this->getAssemblyObjectPtr()->getLastRedundant()) {
        ret.append(Py::String(jointName));
    }
    return Py::new_reference_to(ret);
}

PyObject* AssemblyObjectPy::getLastPartiallyRedundant(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    Py::List ret;
    for (const std::string& jointName : this->getAssemblyObjectPtr()->getLastPartiallyRedundant()) {
        ret.append(Py::String(jointName));
    }
    return Py::new_reference_to(ret);
}

PyObject* AssemblyObjectPy::getLastMalformedConstraints(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    Py::List ret;
    for (int index : this->getAssemblyObjectPtr()->getLastMalformedConstraints()) {
        ret.append(Py::Long(index));
    }
    return Py::new_reference_to(ret);
}

PyObject* AssemblyObjectPy::getLastLimitClamps(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    Py::List ret;
    for (int index : this->getAssemblyObjectPtr()->getLastLimitClamps()) {
        ret.append(Py::Long(index));
    }
    return Py::new_reference_to(ret);
}

PyObject* AssemblyObjectPy::getLastCouplingMoves(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    Py::List ret;
    for (int index : this->getAssemblyObjectPtr()->getLastCouplingMoves()) {
        ret.append(Py::Long(index));
    }
    return Py::new_reference_to(ret);
}

namespace
{
// (part1 internal name, part2 internal name, overlap volume in mm^3)
// per overlapping pair.
Py::List interferencesToList(const std::vector<Assembly::Interference>& items)
{
    Py::List ret;
    for (const auto& item : items) {
        Py::Tuple tup(3);
        tup.setItem(0, Py::String(item.part1 ? item.part1->getNameInDocument() : ""));
        tup.setItem(1, Py::String(item.part2 ? item.part2->getNameInDocument() : ""));
        tup.setItem(2, Py::Float(item.volume));
        ret.append(tup);
    }
    return ret;
}
}  // namespace

PyObject* AssemblyObjectPy::checkInterference(PyObject* args)
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    return Py::new_reference_to(
        interferencesToList(this->getAssemblyObjectPtr()->checkInterference())
    );
}

PyObject* AssemblyObjectPy::getLastInterferences(PyObject* args) const
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    return Py::new_reference_to(
        interferencesToList(this->getAssemblyObjectPtr()->getLastInterferences())
    );
}

PyObject* AssemblyObjectPy::preDrag(PyObject* args, PyObject* kwd)
{
    PyObject* pyParts;
    static const std::array<const char*, 2> keywords {"drag_parts", nullptr};
    if (!Base::Wrapped_ParseTupleAndKeywords(args, kwd, "O", keywords, &pyParts)) {
        return nullptr;
    }
    PyObject* seq = PySequence_Fast(pyParts, "preDrag() requires a sequence of objects");
    if (!seq) {
        return nullptr;
    }
    std::vector<App::DocumentObject*> dragParts;
    Py_ssize_t size = PySequence_Fast_GET_SIZE(seq);
    for (Py_ssize_t i = 0; i < size; ++i) {
        PyObject* item = PySequence_Fast_GET_ITEM(seq, i);
        if (!PyObject_TypeCheck(item, &App::DocumentObjectPy::Type)) {
            Py_DECREF(seq);
            PyErr_SetString(PyExc_TypeError, "preDrag() requires a list of document objects");
            return nullptr;
        }
        auto* obj = static_cast<App::DocumentObjectPy*>(item)->getDocumentObjectPtr();
        dragParts.push_back(obj);
    }
    Py_DECREF(seq);
    this->getAssemblyObjectPtr()->preDrag(dragParts);
    Py_Return;
}

PyObject* AssemblyObjectPy::doDragStep(PyObject* args)
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    this->getAssemblyObjectPtr()->doDragStep();
    Py_Return;
}

PyObject* AssemblyObjectPy::postDrag(PyObject* args)
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    this->getAssemblyObjectPtr()->postDrag();
    Py_Return;
}

PyObject* AssemblyObjectPy::getSubAssemblies(PyObject* args)
{
    if (!PyArg_ParseTuple(args, "")) {
        return nullptr;
    }
    Py::List ret;
    for (auto* link : this->getAssemblyObjectPtr()->getSubAssemblies()) {
        if (link) {
            ret.append(Py::Object(link->getPyObject(), true));
        }
    }
    return Py::new_reference_to(ret);
}
