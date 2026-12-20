# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay guided assembly entry + joint panel -- Gui Python.

One guided panel, in the shapes pattern, for the assembly entry
flows: create or activate an assembly, insert components
(in-document or external, with a quantity field), and create a new
component.  The panel opens on the requested action, choices are
made inside the panel, OK stays greyed until the action is valid,
and save friction is stated in the status line with explicit Save
buttons -- never a modal prompt in the middle of a pick.

File model (Q-ASM1, Neal's call 2026-12-19): a new component
defaults to a separate file -- it is created in its own file
and links into the assembly, so it stays usable outside the
original assembly.  "Create in a new file" in the panel is a
persisted preference (``AssemblyNewComponentInNewFile``,
default ON for a fresh profile); an explicit earlier choice
either way is stored and respected, and unticking the box
still creates the component in the assembly document.
External insertion is equally available from the same source
list.

D8 off-switches: the strip "Show Assembly tools" toggle
(persisted ``AssemblyTools``, default ON) hides the whole
assembly surface and closes the panels -- Modern Display mode
looks exactly as before ASM-1.  ASM-2 adds the "Guided joint
panel" toggle (default ON): off hides only the guided Joint
entry; the stock Assembly workbench is untouched either way.
ASM-6 adds the "Assembly status banner" toggle (default ON:
off hides only the diagnostics panel's banner) and "Check
interference on solve" (the one default-OFF switch: the
overlap check is expensive, so it runs on demand from the
panel unless this is turned on).  ASM-7 adds guided component
pattern + mirror panels behind the same Assembly tools
toggle (no new switch).  ASM-8 adds guided exploded-view
and named-snapshot panels behind the same toggle: the
exploded pose is a stored recipe (accept restores the
un-exploded placements exactly, verified), and a snapshot
restore is verified against the captured placements before
it is ever reported restored.  ASM-9 adds the guided bill
of materials (in-panel preview of the real sheet, column
chooser; pattern elements counted, suppressed excluded)
and component isolate (Show all in the same panel is the
way back), behind the same toggle; the S-key quick bar
gains the assembly set while an assembly is in edit.
ASM-10 adds the guided simulation panel behind the same
toggle: motions list, joint + formula fields with
plain-words help, generate, player (play backward works),
export, and the sim-honesty limits (limits, coupling and
interference are not applied while simulating) stated in
the panel, naming this assembly's limits/coupling joints
when it has them.  Accept saves the simulation and
restores the initial placements exactly, verified.
Contact sets (owner's pick 2026-12-19) add groups of
components that stop against each other: a guided panel
defines the sets, an Enable Contact Sets toggle stored in
the document (default OFF) turns enforcement on, and the
two guided motion paths -- drive by number and drag
component in the joint panel -- stop at contact instead
of interpenetrating.  Behind the Assembly tools toggle
and the D8 "Contact sets" switch (default ON); off
restores the earlier window exactly, with no enforcement.

Nothing mutates the document before OK.  Accept runs the action
inside the panel transaction, verifies the result, then commits;
a failure aborts and re-opens the transaction with the reason in
the status line (D6), and Cancel / X / external close reap the
transaction through the thin panel base (R-6).  Every delete here
scrubs the rollback set first (F11/R-7).

Headless-safe core: only ``FreeCAD as App`` plus the registry and
panel-base leaves at module level; Qt, FreeCADGui and the stock
Assembly helpers are imported lazily, so the corpus can import
this module under FreeCADCmd.
"""

import json
import math
import os
import re

import FreeCAD as App

import ModernDisplayPanelBase as _PanelBase
import ModernDisplayParameters as _Parameters
import ModernDisplayRegistry as _Registry

try:
    import FreeCADGui as Gui
except Exception:  # noqa: BLE001 - FreeCADCmd has no Gui
    Gui = None

try:
    from PySide import QtCore, QtWidgets
except Exception:  # noqa: BLE001 - headless
    QtCore = None
    QtWidgets = None

PARAM_GROUP = _Registry.PARAM_GROUP
ENABLED_KEY = _Registry.toggle("assembly_tools")["param"]
NEW_FILE_KEY = "AssemblyNewComponentInNewFile"
STOCK_ASSEMBLY_PARAM_GROUP = (
    "User parameter:BaseApp/Preferences/Mod/Assembly")

ACTIONS = ("assembly", "insert", "new", "suppress")
ACTION_LABELS = {
    "assembly": "Assembly",
    "insert": "Insert component",
    "new": "New component",
    "suppress": "Suppress joints",
}
MAX_QUANTITY = 999


class AssemblyToolsError(Exception):
    """An assembly-tools failure with a plain-words message."""


# ---------------------------------------------------------------------------
# D8 toggle + Q-ASM1 preference
# ---------------------------------------------------------------------------

def _param_group():
    return App.ParamGet(PARAM_GROUP)


def assembly_tools_enabled():
    """ASM-1: are the Assembly tools on? (D8, default ON)."""
    try:
        return _param_group().GetBool(ENABLED_KEY, True)
    except Exception:
        return True


def _close_guided_panel(panel):
    """Reject a guided panel AND close its task dialog.

    ``reject()`` alone reaps/tears down but does not tell
    Gui.Control to drop the dialog (the framework does that
    only for its own Cancel button), so a programmatic close
    -- D8 toggle off, the panel's own checkbox -- would leave
    a dead dialog registered and stock commands inactive.
    Deferred one event-loop turn so a widget whose signal is
    currently emitting (the checkbox) is not destroyed inside
    its own handler."""
    try:
        panel.reject()
    except Exception:
        pass
    if Gui is None:
        return

    def _close():
        try:
            if Gui.Control.activeDialog():
                Gui.Control.closeDialog()
        except Exception:
            pass

    try:
        from PySide import QtCore
        QtCore.QTimer.singleShot(0, _close)
    except Exception:
        _close()


def set_assembly_tools(enabled):
    """Set the Assembly tools toggle and persist it (D8).  Off
    closes the guided panel; the strip section/task, palette and
    classification follow the same parameter, restoring the
    pre-ASM-1 modern mode exactly."""
    _param_group().SetBool(ENABLED_KEY, bool(enabled))
    App.saveParameter()
    if not enabled:
        panel = _PanelBase.get_active_panel()
        if isinstance(panel, (GuidedAssemblyPanel,
                              GuidedJointPanel,
                              GuidedGroundPanel,
                              GuidedRigidGroupPanel,
                              GuidedDiagnosticsPanel,
                              GuidedPatternPanel,
                              GuidedMirrorPanel,
                              GuidedExplodedPanel,
                              GuidedSnapshotPanel,
                              GuidedBomPanel,
                              GuidedIsolatePanel,
                              GuidedSimulationPanel,
                              GuidedContactSetsPanel)):
            _close_guided_panel(panel)
    App.Console.PrintMessage(
        "ModernDisplay: assembly tools %s.\n"
        % ("ON" if enabled else "OFF"))
    return bool(enabled)


def new_component_in_new_file():
    """Q-ASM1 guided default: True = a new component is created
    in its own file and links in.  The preference is absent
    until the panel choice is first toggled, so a fresh
    profile takes this default while an explicit earlier OFF
    (stored as a false value) still reads back OFF."""
    try:
        return _param_group().GetBool(NEW_FILE_KEY, True)
    except Exception:
        return True


def set_new_component_in_new_file(enabled):
    _param_group().SetBool(NEW_FILE_KEY, bool(enabled))
    App.saveParameter()
    return bool(enabled)


# ---------------------------------------------------------------------------
# Core helpers (headless-safe)
# ---------------------------------------------------------------------------

def is_assembly(obj):
    return bool(obj is not None
                and obj.isDerivedFrom("Assembly::AssemblyObject"))


def assemblies(doc):
    if doc is None:
        return []
    return [obj for obj in doc.Objects if is_assembly(obj)]


def root_assemblies(doc):
    """Assemblies not nested inside another assembly/part group."""
    roots = []
    for asm in assemblies(doc):
        parent = None
        try:
            parent = asm.getParentGeoFeatureGroup()
        except Exception:
            parent = None
        if parent is None:
            roots.append(asm)
    return roots


def enforce_one_root_assembly():
    try:
        return App.ParamGet(STOCK_ASSEMBLY_PARAM_GROUP).GetBool(
            "EnforceOneAssemblyRule", True)
    except Exception:
        return True


def active_assembly(doc=None):
    """The assembly in edit in the active view, or None.  Same
    read the stock commands use, without importing their Gui
    helpers."""
    if Gui is None:
        return None
    try:
        gui_doc = Gui.ActiveDocument
        if gui_doc is None or gui_doc.ActiveView is None:
            return None
        obj = gui_doc.ActiveView.getActiveObject("assembly")
    except Exception:
        return None
    if not is_assembly(obj):
        return None
    if doc is not None and obj.Document is not doc:
        return None
    try:
        if not obj.ViewObject.isInEditMode():
            return None
    except Exception:
        pass
    return obj


def _clean_name(name, fallback):
    text = (name or "").strip()
    return text or fallback


def create_assembly(doc, name="Assembly", parent=None):
    """Create an assembly (nested in ``parent`` when given, else
    at the document root) with its Joints group.  Refuses a second
    root assembly while the stock one-root rule is on -- plain
    words, nothing created."""
    if doc is None:
        raise AssemblyToolsError(
            "no document -- open or create one first")
    if parent is not None and not is_assembly(parent):
        raise AssemblyToolsError(
            "parent %r is not an assembly"
            % getattr(parent, "Name", parent))
    if parent is None and enforce_one_root_assembly() \
            and root_assemblies(doc):
        raise AssemblyToolsError(
            "this document already has a root assembly -- "
            "activate it, or create the new assembly inside it")
    label = _clean_name(name, "Assembly")
    if parent is not None:
        asm = parent.newObject("Assembly::AssemblyObject", label)
    else:
        asm = doc.addObject("Assembly::AssemblyObject", label)
    asm.Label = label
    asm.Type = "Assembly"
    asm.newObject("Assembly::JointGroup", "Joints")
    doc.recompute()
    if doc.getObject(asm.Name) is None:
        raise AssemblyToolsError(
            "assembly %s was not created" % label)
    return asm


def component_candidates(target_assembly=None):
    """Insertable sources across open documents: parts, bodies and
    solid features (the stock insert list's model), current
    document first.  The target assembly and anything that would
    create a dependency loop are excluded."""
    docs = list(App.listDocuments().values())
    if target_assembly is not None:
        owner = target_assembly.Document
        docs.sort(key=lambda d: 0 if d is owner else 1)
    out = []
    for doc in docs:
        for obj in doc.Objects:
            if target_assembly is not None and obj is target_assembly:
                continue
            if not (obj.isDerivedFrom("Part::Feature")
                    or obj.isDerivedFrom("App::Part")):
                continue
            if obj.TypeId.startswith("PartDesign::Plane") \
                    or obj.TypeId.startswith("PartDesign::Line") \
                    or obj.TypeId.startswith("PartDesign::Point") \
                    or obj.TypeId.startswith("Sketcher::"):
                continue
            # Nested definition internals (a Part's Body/sketch, a
            # Body's features) are not insertable components; the
            # Part/Body itself is.  Direct assembly children (a
            # placed Box) stay candidates, as in the stock list.
            try:
                parent = obj.getParentGeoFeatureGroup()
            except Exception:
                parent = None
            if parent is not None and parent.TypeId in (
                    "App::Part", "PartDesign::Body"):
                continue
            if target_assembly is not None:
                try:
                    if obj in target_assembly.InListRecursive:
                        continue
                except Exception:
                    pass
            out.append(obj)
    return out


def save_friction(assembly, source):
    """Plain-words reasons an insert cannot proceed yet because a
    document is unsaved.  Empty list = no friction.  In-document
    inserts never need a save."""
    reasons = []
    if assembly is None or source is None:
        return reasons
    if source.Document is assembly.Document:
        return reasons
    if not assembly.Document.FileName:
        reasons.append(
            "Save the assembly document first -- external "
            "components can only link into a saved document.")
    if not source.Document.FileName:
        reasons.append(
            "Save %s first -- an external component must live in "
            "a saved document." % source.Document.Label)
    return reasons


def stagger_spacing(source):
    """Stated placement stagger between quantity instances: the
    source's Y size plus 10 mm, at least 10 mm, along +Y."""
    try:
        shape = source.Shape
        if shape is not None and not shape.isNull():
            return max(10.0, float(shape.BoundBox.YLength) + 10.0)
    except Exception:
        pass
    return 10.0


def instance_placement(source, index):
    """Placement of quantity instance ``index`` (0-based): the
    source placement, staggered +Y by the stated spacing."""
    base = App.Placement(source.Placement)
    offset = App.Vector(0.0, index * stagger_spacing(source), 0.0)
    base.Base = base.Base.add(offset)
    return base


def _validate_quantity(quantity):
    try:
        quantity = int(quantity)
    except Exception:
        raise AssemblyToolsError(
            "quantity %r is not a whole number" % (quantity,))
    if quantity < 1 or quantity > MAX_QUANTITY:
        raise AssemblyToolsError(
            "quantity must be between 1 and %d" % MAX_QUANTITY)
    return quantity


def insert_components(assembly, source, quantity=1, rigid=True):
    """Insert ``quantity`` instances of ``source`` into
    ``assembly`` as links at the stated stagger placements.
    Returns the created links.  Raises AssemblyToolsError with
    plain words; the caller owns transaction rollback."""
    if not is_assembly(assembly):
        raise AssemblyToolsError(
            "choose an assembly to insert into first")
    if source is None:
        raise AssemblyToolsError("choose a component to insert")
    if source is assembly:
        raise AssemblyToolsError(
            "an assembly cannot insert itself")
    try:
        if source in assembly.InListRecursive:
            raise AssemblyToolsError(
                "%s contains this assembly -- inserting it would "
                "create a loop" % source.Label)
    except AssemblyToolsError:
        raise
    except Exception:
        pass
    quantity = _validate_quantity(quantity)
    friction = save_friction(assembly, source)
    if friction:
        raise AssemblyToolsError(" ".join(friction))
    obj_type = ("Assembly::AssemblyLink" if is_assembly(source)
                else "App::Link")
    links = []
    for index in range(quantity):
        link = assembly.newObject(obj_type, source.Label)
        link.LinkedObject = source
        link.Label = source.Label
        link.Placement = instance_placement(source, index)
        if obj_type == "Assembly::AssemblyLink":
            link.Rigid = bool(rigid)
        links.append(link)
    assembly.Document.recompute()
    for index, link in enumerate(links):
        if assembly.Document.getObject(link.Name) is None \
                or link.LinkedObject is not source:
            raise AssemblyToolsError(
                "instance %d of %s was not inserted"
                % (index + 1, source.Label))
        expected = instance_placement(source, index).Base
        actual = link.Placement.Base
        if (actual.sub(expected)).Length > 1e-6:
            raise AssemblyToolsError(
                "instance %d of %s landed at %s, expected %s"
                % (index + 1, source.Label, actual, expected))
    return links


def create_component_definition(doc, name):
    """A new component definition in ``doc``: an App::Part with a
    Body and starter sketch (the stock new-part model)."""
    if doc is None:
        raise AssemblyToolsError(
            "no document -- open or create one first")
    label = _clean_name(name, "Component")
    import UtilsAssembly

    part, _body = UtilsAssembly.createPart(label, doc)
    part.Label = label
    doc.recompute()
    return part


def _external_doc_name(name, path):
    stem = os.path.splitext(os.path.basename(path or ""))[0]
    raw = stem or _clean_name(name, "Component")
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", raw)
    if not cleaned or cleaned[0].isdigit():
        cleaned = "Component_" + cleaned
    if cleaned not in App.listDocuments():
        return cleaned
    index = 2
    while "%s%d" % (cleaned, index) in App.listDocuments():
        index += 1
    return "%s%d" % (cleaned, index)


def new_component(assembly, name="Component", quantity=1,
                  in_new_file=False, file_path=None):
    """Create a component definition and insert ``quantity``
    instances into ``assembly``.  In-document by default
    (Q-ASM1); with ``in_new_file`` the definition is created in a
    new document saved to ``file_path`` first, so the link is
    external.  Returns a dict: definition, links, external_doc
    (or None), file_path.  On failure after the external document
    exists it is closed and its file removed -- no orphan."""
    if not is_assembly(assembly):
        raise AssemblyToolsError(
            "choose an assembly for the new component first")
    quantity = _validate_quantity(quantity)
    label = _clean_name(name, "Component")
    external_doc = None
    created_file = None
    try:
        if in_new_file:
            if not assembly.Document.FileName:
                raise AssemblyToolsError(
                    "Save the assembly document first -- a "
                    "component in a new file can only link into "
                    "a saved document.")
            path = (file_path or "").strip()
            if not path:
                raise AssemblyToolsError(
                    "choose the new component's file first")
            if not path.lower().endswith(".fcstd"):
                path += ".FCStd"
            if os.path.exists(path):
                raise AssemblyToolsError(
                    "%s already exists -- choose a new file" % path)
            external_doc = App.newDocument(
                _external_doc_name(label, path))
            definition = create_component_definition(
                external_doc, label)
            external_doc.saveAs(path)
            created_file = path
            App.setActiveDocument(assembly.Document.Name)
        else:
            definition = create_component_definition(
                assembly.Document, label)
        links = insert_components(assembly, definition, quantity)
    except Exception:
        if external_doc is not None:
            try:
                App.closeDocument(external_doc.Name)
            except Exception:
                pass
            if created_file and os.path.exists(created_file):
                try:
                    os.remove(created_file)
                except Exception:
                    pass
            try:
                App.setActiveDocument(assembly.Document.Name)
            except Exception:
                pass
        raise
    return {
        "definition": definition,
        "links": links,
        "external_doc": external_doc,
        "file_path": created_file,
    }


def activate_object(obj):
    """Activate an assembly (edit mode) or a component (active
    part/body + selection).  Gui only; returns the object."""
    if obj is None:
        raise AssemblyToolsError("choose what to activate first")
    if Gui is None:
        raise AssemblyToolsError("activation needs the GUI")
    gui_doc = Gui.getDocument(obj.Document.Name)
    if is_assembly(obj):
        # The assembly ViewProvider registers with the stock
        # Assembly workbench; without it setEdit opens a generic
        # property dialog that then blocks every guided command.
        # Assure that workbench for the setEdit, then return to
        # the workbench the user was in (the assembly stays
        # active; only its solver task panel hides).
        previous = None
        try:
            previous = Gui.activeWorkbench().name()
        except Exception:
            previous = None
        try:
            Gui.activateWorkbench("AssemblyWorkbench")
        except Exception:
            pass
        gui_doc.setEdit(obj.Name)
        if previous and previous != "AssemblyWorkbench":
            try:
                Gui.activateWorkbench(previous)
            except Exception:
                pass
        return obj
    target = obj
    if obj.TypeId == "App::Link" and obj.LinkedObject is not None:
        target = obj.LinkedObject
    view = gui_doc.ActiveView
    if view is not None:
        if target.isDerivedFrom("PartDesign::Body"):
            view.setActiveObject("pdbody", target)
        elif is_assembly(target):
            view.setActiveObject("assembly", target)
        else:
            view.setActiveObject("part", target)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(obj)
    return obj


# ---------------------------------------------------------------------------
# Guided panel
# ---------------------------------------------------------------------------

class GuidedAssemblyPanel(_PanelBase.GuidedTaskPanelBase):
    """Create/activate assembly, insert component, new component.

    Subclasses the thin base directly -- no Body, feature or
    profile.  Nothing mutates before OK; accept runs the action
    in the panel transaction and verifies before committing."""

    def __init__(self, doc, action="assembly",
                 command_name="Modern Assembly",
                 panel_kind="assembly"):
        super().__init__(doc, command_name=command_name,
                         panel_kind=panel_kind)
        if action not in ACTIONS:
            action = "assembly"
        self._action = action
        self._result = None
        self._operation_done = False
        self._suppress_checks = {}
        self._external_doc = None
        self._external_path = None
        self._switching_suspended = \
            _PanelBase.suspend_selection_switching()
        self._build_form()
        self._refresh_all()
        self._arm_form_destroyed_hook()

    # -- form ---------------------------------------------------------
    def _build_form(self):
        form = QtWidgets.QWidget()
        form.setObjectName("ModernAssemblyPanel")
        layout = QtWidgets.QVBoxLayout(form)
        title = QtWidgets.QLabel("<b>Assembly</b>")
        layout.addWidget(title)
        intro = QtWidgets.QLabel(
            "Create or activate an assembly, insert components, "
            "or create a new component. Nothing changes until "
            "you click OK.")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Action"))
        self.action_combo = QtWidgets.QComboBox()
        self.action_combo.setObjectName("ModernAssemblyAction")
        for action in ACTIONS:
            self.action_combo.addItem(ACTION_LABELS[action], action)
        self.action_combo.setCurrentIndex(ACTIONS.index(self._action))
        self.action_combo.currentIndexChanged.connect(
            self._on_action_changed)
        row.addWidget(self.action_combo, 1)
        layout.addLayout(row)

        self._assembly_group = self._build_assembly_group()
        layout.addWidget(self._assembly_group)
        self._insert_group = self._build_insert_group()
        layout.addWidget(self._insert_group)
        self._new_group = self._build_new_group()
        layout.addWidget(self._new_group)
        self._suppress_group = self._build_suppress_group()
        layout.addWidget(self._suppress_group)

        self.status_label = QtWidgets.QLabel("")
        self.status_label.setObjectName("ModernAssemblyStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)
        self.form = form

    def _build_assembly_group(self):
        group = QtWidgets.QGroupBox("Assembly")
        layout = QtWidgets.QVBoxLayout(group)
        self.create_radio = QtWidgets.QRadioButton(
            "Create a new assembly")
        self.create_radio.setObjectName("ModernAssemblyCreateRadio")
        self.activate_radio = QtWidgets.QRadioButton(
            "Activate an existing assembly or component")
        self.activate_radio.setObjectName(
            "ModernAssemblyActivateRadio")
        self.create_radio.setChecked(True)
        for radio in (self.create_radio, self.activate_radio):
            radio.toggled.connect(lambda _c: self._refresh_all())
            layout.addWidget(radio)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Name"))
        self.assembly_name = QtWidgets.QLineEdit("Assembly")
        self.assembly_name.setObjectName("ModernAssemblyName")
        self.assembly_name.textChanged.connect(
            lambda _t: self._refresh_status())
        row.addWidget(self.assembly_name, 1)
        layout.addLayout(row)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Inside"))
        self.parent_combo = QtWidgets.QComboBox()
        self.parent_combo.setObjectName("ModernAssemblyParent")
        self.parent_combo.currentIndexChanged.connect(
            lambda _i: self._refresh_status())
        row.addWidget(self.parent_combo, 1)
        layout.addLayout(row)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Activate"))
        self.activate_combo = QtWidgets.QComboBox()
        self.activate_combo.setObjectName("ModernAssemblyActivate")
        self.activate_combo.currentIndexChanged.connect(
            lambda _i: self._refresh_status())
        row.addWidget(self.activate_combo, 1)
        layout.addLayout(row)
        return group

    def _target_row(self, object_name):
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Assembly"))
        combo = QtWidgets.QComboBox()
        combo.setObjectName(object_name)
        combo.currentIndexChanged.connect(
            lambda _i: self._refresh_status())
        row.addWidget(combo, 1)
        return row, combo

    def _quantity_row(self, object_name):
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Quantity"))
        spin = QtWidgets.QSpinBox()
        spin.setObjectName(object_name)
        spin.setRange(1, MAX_QUANTITY)
        spin.setValue(1)
        spin.valueChanged.connect(lambda _v: self._refresh_status())
        row.addWidget(spin)
        row.addStretch(1)
        return row, spin

    def _build_insert_group(self):
        group = QtWidgets.QGroupBox("Insert component")
        layout = QtWidgets.QVBoxLayout(group)
        row, self.insert_target = self._target_row(
            "ModernAssemblyInsertTarget")
        layout.addLayout(row)
        layout.addWidget(QtWidgets.QLabel(
            "Component (this document and other open documents)"))
        self.source_list = QtWidgets.QListWidget()
        self.source_list.setObjectName("ModernAssemblySourceList")
        self.source_list.currentRowChanged.connect(
            lambda _r: self._refresh_status())
        layout.addWidget(self.source_list)
        row = QtWidgets.QHBoxLayout()
        self.open_file_btn = QtWidgets.QPushButton("Open file...")
        self.open_file_btn.setObjectName("ModernAssemblyOpenFile")
        self.open_file_btn.clicked.connect(self._on_open_file)
        row.addWidget(self.open_file_btn)
        self.refresh_btn = QtWidgets.QPushButton("Refresh list")
        self.refresh_btn.setObjectName("ModernAssemblyRefresh")
        self.refresh_btn.clicked.connect(self._refresh_all)
        row.addWidget(self.refresh_btn)
        row.addStretch(1)
        layout.addLayout(row)
        row, self.insert_quantity = self._quantity_row(
            "ModernAssemblyInsertQuantity")
        layout.addLayout(row)
        self.rigid_check = QtWidgets.QCheckBox(
            "Rigid sub-assembly (when inserting an assembly)")
        self.rigid_check.setObjectName("ModernAssemblyRigid")
        self.rigid_check.setChecked(True)
        layout.addWidget(self.rigid_check)
        row = QtWidgets.QHBoxLayout()
        self.save_owner_btn = QtWidgets.QPushButton(
            "Save assembly document")
        self.save_owner_btn.setObjectName("ModernAssemblySaveOwner")
        self.save_owner_btn.clicked.connect(
            lambda: self._save_document(self.doc))
        row.addWidget(self.save_owner_btn)
        self.save_source_btn = QtWidgets.QPushButton(
            "Save component document")
        self.save_source_btn.setObjectName(
            "ModernAssemblySaveSource")
        self.save_source_btn.clicked.connect(self._on_save_source)
        row.addWidget(self.save_source_btn)
        row.addStretch(1)
        layout.addLayout(row)
        return group

    def _build_new_group(self):
        group = QtWidgets.QGroupBox("New component")
        layout = QtWidgets.QVBoxLayout(group)
        row, self.new_target = self._target_row(
            "ModernAssemblyNewTarget")
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Name"))
        self.component_name = QtWidgets.QLineEdit("Component")
        self.component_name.setObjectName("ModernAssemblyNewName")
        self.component_name.textChanged.connect(
            lambda _t: self._refresh_status())
        row.addWidget(self.component_name, 1)
        layout.addLayout(row)
        row, self.new_quantity = self._quantity_row(
            "ModernAssemblyNewQuantity")
        layout.addLayout(row)
        self.new_file_check = QtWidgets.QCheckBox(
            "Create in a new file")
        self.new_file_check.setObjectName("ModernAssemblyNewFile")
        self.new_file_check.setChecked(new_component_in_new_file())
        self.new_file_check.toggled.connect(self._on_new_file_toggled)
        layout.addWidget(self.new_file_check)
        note = QtWidgets.QLabel(
            "On (the guided default): the component lives in "
            "its own file and links in, so it can be used "
            "outside this assembly too. Off: it lives in "
            "this document. The choice is remembered.")
        note.setWordWrap(True)
        layout.addWidget(note)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("File"))
        self.new_file_path = QtWidgets.QLineEdit("")
        self.new_file_path.setObjectName("ModernAssemblyNewPath")
        self.new_file_path.textChanged.connect(
            lambda _t: self._refresh_status())
        row.addWidget(self.new_file_path, 1)
        self.browse_btn = QtWidgets.QPushButton("Browse...")
        self.browse_btn.setObjectName("ModernAssemblyBrowse")
        self.browse_btn.clicked.connect(self._on_browse)
        row.addWidget(self.browse_btn)
        layout.addLayout(row)
        self.save_owner_new_btn = QtWidgets.QPushButton(
            "Save assembly document")
        self.save_owner_new_btn.setObjectName(
            "ModernAssemblySaveOwnerNew")
        self.save_owner_new_btn.clicked.connect(
            lambda: self._save_document(self.doc))
        layout.addWidget(self.save_owner_new_btn)
        return group

    def _build_suppress_group(self):
        # ASM-4: suppression list.  Only joints, rigid groups and
        # pattern (link array) elements can be suppressed; plain
        # components cannot, and the panel says so in plain words
        # instead of offering a toggle that does nothing.
        group = QtWidgets.QGroupBox("Suppress joints")
        layout = QtWidgets.QVBoxLayout(group)
        row, self.suppress_target = self._target_row(
            "ModernAssemblySuppressTarget")
        layout.addLayout(row)
        self.suppress_target.currentIndexChanged.connect(
            lambda _i: self._refresh_all())
        note = QtWidgets.QLabel(
            "Ticked items are suppressed: they stay in the "
            "assembly but do not constrain anything until "
            "unticked. Plain components cannot be suppressed -- "
            "only joints, rigid groups and pattern elements can. "
            "Changes preview live; Cancel restores them.")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.suppress_list = QtWidgets.QWidget()
        self.suppress_list.setObjectName(
            "ModernAssemblySuppressList")
        self._suppress_layout = QtWidgets.QVBoxLayout(
            self.suppress_list)
        self._suppress_layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.suppress_list)
        return group

    def _fill_suppress_list(self):
        layout = self._suppress_layout
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._suppress_checks = {}
        assembly = self._combo_object(self.suppress_target)
        for obj in suppressible_objects(assembly):
            kind = joint_like_kind(obj) or "pattern element"
            check = QtWidgets.QCheckBox(
                "%s -- %s (%s)" % (kind, obj.Label, obj.Name))
            check.setObjectName(
                "ModernAssemblySuppress_" + obj.Name)
            check.setChecked(bool(getattr(obj, "Suppressed",
                                          False)))
            check.toggled.connect(
                lambda checked, name=obj.Name:
                self._on_suppress_toggled(name, checked))
            layout.addWidget(check)
            self._suppress_checks[obj.Name] = check

    def _on_suppress_toggled(self, name, checked):
        # Live-applied inside the panel transaction; Cancel
        # aborts and restores the previous suppression state.
        obj = self.doc.getObject(name)
        if obj is None:
            return
        try:
            obj.Suppressed = bool(checked)
            self.doc.recompute()
        except Exception as exc:  # noqa: BLE001 - loud, in-panel
            self._report_apply_error(
                "Could not %s %s (%s)"
                % ("suppress" if checked else "unsuppress",
                   obj.Label, exc))
            return
        self._clear_apply_error()
        self._refresh_status()
        self._update_ok_button()

    # -- state readers --------------------------------------------------
    def _combo_object(self, combo):
        if combo is None or combo.currentIndex() < 0:
            return None
        name = combo.currentData()
        if not name:
            return None
        return self.doc.getObject(name)

    def _target_assembly(self):
        combo = {"insert": self.insert_target,
                 "suppress": self.suppress_target}.get(
                     self._action, self.new_target)
        return self._combo_object(combo)

    def _selected_source(self):
        item = self.source_list.currentItem()
        if item is None:
            return None
        data = item.data(QtCore.Qt.UserRole)
        if not data:
            return None
        doc_name, obj_name = data
        doc = App.listDocuments().get(doc_name)
        return doc.getObject(obj_name) if doc is not None else None

    def _validation(self):
        """(messages, summary): messages block OK; summary states
        what OK will do, placements included."""
        messages = []
        summary = ""
        if self._action == "assembly":
            if self.create_radio.isChecked():
                parent = self._combo_object(self.parent_combo)
                name = _clean_name(self.assembly_name.text(),
                                   "Assembly")
                if parent is None and enforce_one_root_assembly() \
                        and root_assemblies(self.doc):
                    messages.append(
                        "This document already has a root "
                        "assembly. Activate it, or choose it "
                        "under Inside to nest the new assembly.")
                summary = (
                    "OK creates assembly %s %s and activates it."
                    % (name,
                       "inside " + parent.Label if parent
                       else "at the document root"))
            else:
                target = self._combo_object(self.activate_combo)
                if target is None:
                    messages.append(
                        "Choose an assembly or component to "
                        "activate.")
                else:
                    summary = "OK activates %s." % target.Label
        elif self._action == "insert":
            assembly = self._target_assembly()
            source = self._selected_source()
            quantity = self.insert_quantity.value()
            if assembly is None:
                messages.append(
                    "Choose an assembly to insert into -- create "
                    "one first if there is none.")
            if source is None:
                messages.append("Choose a component to insert.")
            if assembly is not None and source is not None:
                messages.extend(save_friction(assembly, source))
                spacing = stagger_spacing(source)
                summary = (
                    "OK inserts %d instance(s) of %s into %s, "
                    "staggered +%g mm in Y between instances."
                    % (quantity, source.Label, assembly.Label,
                       spacing))
        elif self._action == "suppress":
            assembly = self._target_assembly()
            if assembly is None:
                messages.append(
                    "Choose an assembly first -- create or "
                    "activate one with Assembly tools, then open "
                    "Suppress joints again.")
            elif not suppressible_objects(assembly):
                messages.append(
                    "No joints, rigid groups or pattern elements "
                    "in %s yet -- create a joint first. Plain "
                    "components cannot be suppressed."
                    % assembly.Label)
            else:
                suppressed = [obj.Label for obj in
                              suppressible_objects(assembly)
                              if getattr(obj, "Suppressed", False)]
                summary = (
                    "OK keeps the suppression choices above (%s). "
                    "Suppressed items do not constrain anything "
                    "until unsuppressed."
                    % (", ".join(suppressed) + " suppressed"
                       if suppressed else "nothing suppressed"))
        else:  # new
            assembly = self._target_assembly()
            quantity = self.new_quantity.value()
            name = _clean_name(self.component_name.text(),
                               "Component")
            if assembly is None:
                messages.append(
                    "Choose an assembly for the new component -- "
                    "create one first if there is none.")
            if self.new_file_check.isChecked():
                if not self.doc.FileName:
                    messages.append(
                        "Save the assembly document first -- a "
                        "component in a new file can only link "
                        "into a saved document.")
                path = self.new_file_path.text().strip()
                if not path:
                    messages.append(
                        "Choose the new component's file.")
                elif os.path.exists(
                        path if path.lower().endswith(".fcstd")
                        else path + ".FCStd"):
                    messages.append(
                        "That file already exists -- choose a "
                        "new file.")
                summary = (
                    "OK creates %s in a new file and inserts %d "
                    "instance(s) into %s."
                    % (name, quantity,
                       assembly.Label if assembly else "..."))
            else:
                summary = (
                    "OK creates %s in this document and inserts "
                    "%d instance(s) into %s, staggered +10 mm "
                    "in Y between instances."
                    % (name, quantity,
                       assembly.Label if assembly else "..."))
        return messages, summary

    def _is_valid(self):
        return not self._validation()[0]

    def _render_status(self):
        messages, summary = self._validation()
        text = " ".join(messages + ([summary] if summary else []))
        return ([text] if text else [], None,
                [self._update_ok_button])

    # -- refresh --------------------------------------------------------
    def _fill_assembly_combo(self, combo, include_root=False):
        current = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        if include_root:
            combo.addItem("Document root", "")
        active = active_assembly(self.doc)
        chosen = -1
        for asm in assemblies(self.doc):
            combo.addItem(
                "%s (%s)" % (asm.Label, asm.Name), asm.Name)
            if current == asm.Name:
                chosen = combo.count() - 1
            elif chosen < 0 and active is not None \
                    and asm.Name == active.Name:
                chosen = combo.count() - 1
        if chosen < 0 and combo.count():
            chosen = 0
        combo.setCurrentIndex(chosen)
        combo.blockSignals(False)

    def _fill_activate_combo(self):
        combo = self.activate_combo
        current = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        active = active_assembly(self.doc)
        chosen = -1
        for obj in self.doc.Objects:
            if is_assembly(obj):
                kind = "Assembly"
            elif obj.TypeId == "App::Part":
                kind = "Part"
            elif obj.isDerivedFrom("PartDesign::Body"):
                kind = "Body"
            elif obj.TypeId in ("App::Link",
                                "Assembly::AssemblyLink"):
                kind = "Component"
            else:
                continue
            combo.addItem("%s -- %s (%s)"
                          % (kind, obj.Label, obj.Name), obj.Name)
            if current == obj.Name:
                chosen = combo.count() - 1
            elif chosen < 0 and active is not None \
                    and obj.Name == active.Name:
                chosen = combo.count() - 1
        if chosen < 0 and combo.count():
            chosen = 0
        combo.setCurrentIndex(chosen)
        combo.blockSignals(False)

    def _fill_source_list(self):
        current = None
        item = self.source_list.currentItem()
        if item is not None:
            current = item.data(QtCore.Qt.UserRole)
        self.source_list.blockSignals(True)
        self.source_list.clear()
        target = self._combo_object(self.insert_target)
        chosen = -1
        for obj in component_candidates(target):
            where = ("this document"
                     if obj.Document is self.doc
                     else obj.Document.Label)
            item = QtWidgets.QListWidgetItem(
                "%s -- %s (%s)" % (obj.Label, where, obj.Name))
            item.setData(QtCore.Qt.UserRole,
                         (obj.Document.Name, obj.Name))
            self.source_list.addItem(item)
            if current == (obj.Document.Name, obj.Name):
                chosen = self.source_list.count() - 1
        self.source_list.setCurrentRow(chosen)
        self.source_list.blockSignals(False)

    def _refresh_all(self):
        self._assembly_group.setVisible(self._action == "assembly")
        self._insert_group.setVisible(self._action == "insert")
        self._new_group.setVisible(self._action == "new")
        self._suppress_group.setVisible(
            self._action == "suppress")
        creating = self.create_radio.isChecked()
        self.assembly_name.setEnabled(creating)
        self.parent_combo.setEnabled(creating)
        self.activate_combo.setEnabled(not creating)
        self._fill_assembly_combo(self.parent_combo,
                                  include_root=True)
        self._fill_activate_combo()
        self._fill_assembly_combo(self.insert_target)
        self._fill_assembly_combo(self.new_target)
        self._fill_assembly_combo(self.suppress_target)
        self._fill_suppress_list()
        self._fill_source_list()
        new_file = self.new_file_check.isChecked()
        self.new_file_path.setEnabled(new_file)
        self.browse_btn.setEnabled(new_file)
        self.save_owner_new_btn.setEnabled(new_file)
        self._refresh_status()
        self._update_ok_button()

    # -- widget handlers --------------------------------------------------
    def _on_action_changed(self, _index):
        self._action = self.action_combo.currentData()
        self._refresh_all()

    def _on_new_file_toggled(self, checked):
        set_new_component_in_new_file(bool(checked))
        self._refresh_all()

    def _save_document(self, doc):
        """Explicit in-panel save: save in place, or the save-as
        dialog the user asked for with this button -- never a
        modal surprise mid-pick."""
        try:
            if doc.FileName:
                doc.save()
            elif Gui is not None:
                Gui.getDocument(doc.Name).saveAs()
            App.setActiveDocument(self.doc.Name)
        except Exception as exc:  # noqa: BLE001 - loud, in-panel
            self._report_apply_error(
                "Could not save %s (%s)" % (doc.Label, exc))
            return
        self._clear_apply_error()
        self._refresh_all()

    def _on_save_source(self):
        source = self._selected_source()
        if source is not None:
            self._save_document(source.Document)

    def _on_open_file(self):
        paths, _filter = QtWidgets.QFileDialog.getOpenFileNames(
            self.form, "Open component documents", "",
            "FreeCAD documents (*.FCStd *.fcstd);;All files (*)")
        for path in paths or []:
            already = any(
                os.path.abspath(doc.FileName or "") ==
                os.path.abspath(path)
                for doc in App.listDocuments().values()
                if doc.FileName)
            if not already:
                try:
                    App.openDocument(path, True)
                except Exception as exc:  # noqa: BLE001 - loud
                    self._report_apply_error(
                        "Could not open %s (%s)" % (path, exc))
        App.setActiveDocument(self.doc.Name)
        self._refresh_all()

    def _on_browse(self):
        path, _filter = QtWidgets.QFileDialog.getSaveFileName(
            self.form, "New component file", "",
            "FreeCAD documents (*.FCStd)")
        if path:
            self.new_file_path.setText(path)
        self._refresh_status()

    # -- accept / reap ----------------------------------------------------
    def _run_action(self):
        if self._action == "assembly":
            if self.create_radio.isChecked():
                asm = create_assembly(
                    self.doc, self.assembly_name.text(),
                    self._combo_object(self.parent_combo))
                return {"kind": "create", "object": asm}
            target = self._combo_object(self.activate_combo)
            if target is None:
                raise AssemblyToolsError(
                    "choose what to activate first")
            return {"kind": "activate", "object": target}
        if self._action == "suppress":
            # Suppression was live-applied in the transaction;
            # OK commits it as-is.
            return {"kind": "suppress",
                    "object": self._target_assembly()}
        if self._action == "insert":
            links = insert_components(
                self._target_assembly(), self._selected_source(),
                self.insert_quantity.value(),
                rigid=self.rigid_check.isChecked())
            return {"kind": "insert", "links": links,
                    "object": links[0] if links else None}
        result = new_component(
            self._target_assembly(), self.component_name.text(),
            self.new_quantity.value(),
            in_new_file=self.new_file_check.isChecked(),
            file_path=self.new_file_path.text())
        self._external_doc = result["external_doc"]
        self._external_path = result["file_path"]
        result["kind"] = "new"
        result["object"] = (result["links"][0]
                            if result["links"] else None)
        return result

    def _cleanup_external(self):
        if self._external_doc is not None:
            try:
                App.closeDocument(self._external_doc.Name)
            except Exception:
                pass
            self._external_doc = None
        if self._external_path and os.path.exists(
                self._external_path):
            try:
                os.remove(self._external_path)
            except Exception:
                pass
            self._external_path = None
        try:
            App.setActiveDocument(self.doc.Name)
        except Exception:
            pass

    def _reap_uncommitted(self):
        if getattr(self, "_reaped", False):
            return
        self._reaped = True
        if getattr(self, "_accepted", False):
            return
        if getattr(self, "_txn_open", False):
            try:
                self._abort_transaction()
            except Exception as exc:  # noqa: BLE001 - warn
                App.Console.PrintWarning(
                    "Modern Assembly: abort failed (%s)\n" % exc)
            self._txn_open = False
        self._cleanup_external()

    def accept(self):
        if self._closed:
            return False
        if not self._operation_done:
            messages, _summary = self._validation()
            if messages:
                self._refresh_status()
                return False
            try:
                self._result = self._run_action()
            except Exception as exc:  # noqa: BLE001 - loud (D6)
                # Roll the partial action back and re-open the
                # transaction so the panel can retry or cancel
                # cleanly; the reason stays in the status line.
                if self._txn_open:
                    try:
                        self._abort_transaction()
                    except Exception:
                        pass
                    self._txn_open = False
                self._cleanup_external()
                self._result = None
                try:
                    self.doc.openTransaction("Modern Assembly")
                    self._txn_open = True
                except Exception:
                    pass
                return self._refuse_accept(
                    "Could not complete the action (%s) -- "
                    "nothing was committed." % exc)
            self._operation_done = True
        if not self._commit_open_transaction_or_refuse():
            return False
        self._accepted = True
        result = self._result or {}
        obj = result.get("object")
        # Select before teardown resumes selection switching.
        if obj is not None and Gui is not None:
            try:
                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(obj)
            except Exception:
                pass
        self._teardown()
        # Activation after teardown: setEdit while the task
        # dialog is closing would fight the dialog machinery.
        if obj is not None and result.get("kind") in (
                "create", "activate"):
            try:
                activate_object(obj)
            except Exception as exc:  # noqa: BLE001 - warn
                App.Console.PrintWarning(
                    "Modern Assembly: could not activate %s "
                    "(%s)\n" % (obj.Label, exc))
        return True


def launch_assembly_panel(action="assembly", doc=None,
                          show_dialog=None):
    """Construct + show the guided panel, guarded (R-6 pattern):
    a construction/show failure aborts the transaction and leaves
    no panel, no objects, no stranded state."""
    if Gui is None or not assembly_tools_enabled():
        return None
    doc = doc or App.ActiveDocument
    if doc is None:
        _PanelBase.visible_refusal(
                "No document is open \u2014 open or create one first.")
        return None
    if Gui.Control.activeDialog():
        _PanelBase.visible_refusal(
                "Another panel is open \u2014 finish or cancel it first.")
        return None
    if show_dialog is None:
        show_dialog = Gui.Control.showDialog
    doc.openTransaction("Modern Assembly")
    panel = GuidedAssemblyPanel.__new__(GuidedAssemblyPanel)
    try:
        panel.__init__(
            doc, action,
            panel_kind={"assembly": "assembly",
                        "insert": "assembly_insert",
                        "new": "assembly_new",
                        "suppress": "assembly_suppress"}.get(
                            action, "assembly"))
    except Exception as exc:  # noqa: BLE001 - report, clean up
        _PanelBase.visible_refusal(
            "That panel could not be opened (%s)." % exc)
        torn = False
        try:
            if getattr(panel, "doc", None) is not None:
                panel._teardown()
                torn = True
        except Exception:
            torn = False
        if not torn:
            try:
                doc.abortTransaction()
            except Exception as abort_exc:  # noqa: BLE001 - warn
                App.Console.PrintWarning(
                    "Modern Assembly: abort after panel failure "
                    "also failed (%s)\n" % abort_exc)
        _PanelBase.clear_active_panel(panel)
        return None
    _PanelBase.set_active_panel(panel)
    try:
        show_dialog(panel)
    except Exception as exc:  # noqa: BLE001 - report, clean up
        _PanelBase.visible_refusal(
            "That panel could not be opened (%s)." % exc)
        try:
            panel._teardown()
        except Exception:
            try:
                doc.abortTransaction()
            except Exception as abort_exc:  # noqa: BLE001 - warn
                App.Console.PrintWarning(
                    "Modern Assembly: abort after panel failure "
                    "also failed (%s)\n" % abort_exc)
        _PanelBase.clear_active_panel(panel)
        return None
    try:
        QtCore.QTimer.singleShot(0, panel._update_ok_button)
    except Exception:
        pass
    return panel


class _AssemblyCommand(object):
    _action = "assembly"
    _menu_text = "Assembly tools"
    _tooltip = "Guided assembly entry"
    _pixmap = "Geoassembly"

    def GetResources(self):
        return {
            "MenuText": self._menu_text,
            "ToolTip": self._tooltip,
            "Pixmap": self._pixmap,
        }

    def IsActive(self):
        return bool(assembly_tools_enabled()
                    and App.ActiveDocument is not None
                    and Gui is not None
                    and not Gui.Control.activeDialog())

    def Activated(self):
        launch_assembly_panel(self._action)


class AssemblyCommand(_AssemblyCommand):
    """Modern_Assembly -- create / activate assembly panel."""
    _action = "assembly"
    _menu_text = "Assembly tools"
    _tooltip = ("Create or activate an assembly, insert "
                "components, or create a new component")
    _pixmap = "Geoassembly"


class AssemblyInsertCommand(_AssemblyCommand):
    """Modern_AssemblyInsert -- guided insert panel."""
    _action = "insert"
    _menu_text = "Insert component"
    _tooltip = ("Insert in-document or external components "
                "with a quantity field")
    _pixmap = "LinkImport"


class AssemblyNewComponentCommand(_AssemblyCommand):
    """Modern_AssemblyNewComponent -- guided new-component panel."""
    _action = "new"
    _menu_text = "New component"
    _tooltip = ("Create a new component in a new file "
                "(guided default) or in this document")
    _pixmap = "Geofeaturegroup"

# ---------------------------------------------------------------------------
# Guided joint panel (ASM-2 core types; ASM-3 full vocabulary)
# ---------------------------------------------------------------------------

# All 14 types, in panel order: the ASM-2 core five first, then
# the wider vocabulary.  Distance / Parallel / Perpendicular /
# Angle / Tangent are tagged "Modern only" in the type row
# (small tag, not a lecture); the coupling types follow.
JOINT_CORE_TYPES = ("Fixed", "Revolute", "Slider",
                    "Cylindrical", "Ball")
JOINT_MODERN_ONLY_TYPES = ("Distance", "Parallel",
                           "Perpendicular", "Angle", "Tangent")
JOINT_COUPLING_TYPES = ("RackPinion", "Screw", "Gears", "Belt")
JOINT_TYPES = (JOINT_CORE_TYPES
               + ("Distance", "Parallel", "Perpendicular",
                  "Angle")
               + JOINT_COUPLING_TYPES
               + ("Tangent",))
# Stock JointObject.JointTypes indices (probe-verified, ASM-12).
JOINT_TYPE_INDEX = {
    "Fixed": 0, "Revolute": 1, "Cylindrical": 2,
    "Slider": 3, "Ball": 4, "Distance": 5, "Parallel": 6,
    "Perpendicular": 7, "Angle": 8, "RackPinion": 9,
    "Screw": 10, "Gears": 11, "Belt": 12, "Tangent": 13,
}
# Stock field applicability (JointObject adaptUi lists): offset
# along the joint axis, rotation about it, flip/reverse, which
# limit rows a type has, and the scalar fields.  Fields a type
# does not use are disabled and never written through hidden.
JOINT_OFFSET_TYPES = ("Fixed", "Revolute")
JOINT_ROTATION_TYPES = ("Fixed", "Slider")
JOINT_FLIP_TYPES = ("Fixed", "Revolute", "Slider",
                    "Cylindrical", "Distance", "Parallel")
JOINT_LENGTH_LIMIT_TYPES = ("Slider", "Cylindrical")
JOINT_ANGLE_LIMIT_TYPES = ("Revolute", "Cylindrical")
JOINT_DISTANCE_TYPES = ("Distance",) + JOINT_COUPLING_TYPES
JOINT_DISTANCE2_TYPES = ("Gears", "Belt")
JOINT_ANGLE_TYPES = ("Angle",)
# Coupling ratio bounds (ASM-0 hard dependency): the ratio field
# validates finite positive numbers inside these bounds before
# anything is written to Distance/Distance2 -- non-finite
# coupling numbers segfault recompute/solve (ASM-15), and huge
# finite ones hang it, so neither reaches the joint.
# ASM-4 as-built eligibility: constrain at the current pose via
# Offset/Detach.  Tangent must solve to contact and coupling
# types to their ratio geometry, so as-built is refused for
# those in plain words instead of moving the parts anyway.
JOINT_ASBUILT_TYPES = ("Fixed", "Revolute", "Slider",
                       "Cylindrical", "Ball", "Distance",
                       "Parallel", "Perpendicular", "Angle")
JOINT_RATIO_MAX = 10000.0
JOINT_COUPLING_VALUE_MAX = 10000.0
# ASM-5 driven position: the App mechanism (EnablePosition +
# PositionAngle/PositionLength, corpus ASM-08) poses Revolute
# by angle, Slider by length, Cylindrical by both.  Every other
# type is a stock no-op there, so the panel disables drive for
# them with the reason stated -- never a silent no-op.
JOINT_DRIVE_ANGLE_TYPES = ("Revolute", "Cylindrical")
JOINT_DRIVE_LENGTH_TYPES = ("Slider", "Cylindrical")
JOINT_DRIVE_TYPES = ("Revolute", "Slider", "Cylindrical")


def drive_ineligible_reason(joint_type):
    """Plain-words reason a type cannot be driven by number,
    or None when it can (ASM-5)."""
    if joint_type in JOINT_DRIVE_TYPES:
        return None
    if joint_type in JOINT_COUPLING_TYPES:
        return ("Drive by number is not available for %s "
                "joints: they follow their ratio. Drive the "
                "connected Revolute or Slider joint instead, "
                "and the coupled part follows."
                % joint_type)
    if joint_type == "Distance":
        return ("Drive by number is not available for "
                "Distance joints: the Distance field above "
                "already is the position.")
    if joint_type == "Angle":
        return ("Drive by number is not available for Angle "
                "joints: the Angle field above already is "
                "the position.")
    return ("Drive by number is not available for %s joints: "
            "they have no single angle or length to drive. "
            "Revolute, Slider and Cylindrical joints can be "
            "driven by number." % joint_type)


def measured_drive_values(joint):
    """(angle_deg, length_mm) measured on a joint's current
    pose, or (None, None).  The capture-current-pose source:
    enabling drive writes these back, so nothing jumps."""
    if joint is None:
        return None, None
    try:
        _JointObject, UtilsAssembly = _stock_joint_helpers()
        import math
        angle = math.degrees(
            UtilsAssembly.getJointXYAngle(joint))
        length = float(UtilsAssembly.getJointDistance(joint))
        return angle, length
    except Exception:
        return None, None


def joint_type_label(joint_type):
    """Type-row label; modern-only types carry the small tag."""
    if joint_type in JOINT_MODERN_ONLY_TYPES:
        return "%s \u2014 Modern only" % joint_type
    return joint_type


def _positive_finite(text, label):
    import math
    try:
        value = float(text)
    except Exception:
        raise AssemblyToolsError(
            "%s %r is not a number -- type a finite positive "
            "number; nothing was written." % (label, text))
    if not math.isfinite(value) or value <= 0.0:
        raise AssemblyToolsError(
            "%s must be a finite positive number (got %r) -- "
            "nothing was written." % (label, text))
    if value > JOINT_RATIO_MAX:
        raise AssemblyToolsError(
            "%s %r is too large (maximum %g) -- nothing was "
            "written." % (label, text, JOINT_RATIO_MAX))
    return value


def parse_coupling_ratio(text, joint_type):
    """Validated coupling ratio from panel text, or raise
    AssemblyToolsError with a plain-words refusal.

    Gears/Belt: dimensionless first:second (``2:1`` or ``2``);
    the follower turns ratio x the driver (Gears opposite,
    Belt same direction).  RackPinion/Screw: millimetres of
    follower travel per driver revolution.  Every component
    must be finite, positive and bounded -- unvalidated text
    never reaches Distance/Distance2 (ASM-0/ASM-15)."""
    raw = (text or "").strip()
    if not raw:
        raise AssemblyToolsError(
            "Ratio is empty -- type a finite positive number "
            "(for example 2:1); nothing was written.")
    if joint_type in JOINT_DISTANCE2_TYPES and ":" in raw:
        parts = raw.split(":")
        if len(parts) != 2:
            raise AssemblyToolsError(
                "Ratio %r is not first:second -- type for "
                "example 2:1; nothing was written." % raw)
        first = _positive_finite(parts[0].strip(),
                                 "Ratio first part")
        second = _positive_finite(parts[1].strip(),
                                  "Ratio second part")
        ratio = first / second
        if ratio > JOINT_RATIO_MAX:
            raise AssemblyToolsError(
                "Ratio %r is too large (maximum %g) -- "
                "nothing was written." % (raw, JOINT_RATIO_MAX))
        return ratio
    if ":" in raw:
        raise AssemblyToolsError(
            "Ratio %r: for %s type millimetres per revolution "
            "as one number; nothing was written."
            % (raw, joint_type))
    return _positive_finite(raw, "Ratio")


def coupling_values(joint_type, ratio, radius2):
    """(Distance, Distance2 or None) a validated ratio writes
    through to.  Gears/Belt keep the second radius and set
    radius 1 = ratio x radius 2; RackPinion pitch radius =
    ratio / 2pi; Screw thread pitch = ratio.  Raises plain
    words when the result would leave the safe bounds."""
    import math
    if joint_type in JOINT_DISTANCE2_TYPES:
        second = _positive_finite(radius2, "Radius 2")
        first = ratio * second
        if not math.isfinite(first) \
                or first > JOINT_COUPLING_VALUE_MAX:
            raise AssemblyToolsError(
                "Ratio %g with radius 2 %g mm gives radius 1 "
                "%g mm, above the %g mm maximum -- lower the "
                "ratio or radius 2; nothing was written."
                % (ratio, second, first,
                   JOINT_COUPLING_VALUE_MAX))
        return first, second
    if joint_type == "RackPinion":
        return ratio / (2.0 * math.pi), None
    if joint_type == "Screw":
        return ratio, None
    raise AssemblyToolsError(
        "%s is not a coupling joint type" % (joint_type,))


def guided_joint_panel_enabled():
    """ASM-2: is the guided joint panel on? (D8, default ON)."""
    try:
        return _param_group().GetBool(
            _Registry.toggle("guided_joint_panel")["param"], True)
    except Exception:
        return True


def set_guided_joint_panel(enabled):
    """Set the guided joint panel toggle and persist it (D8).
    Off hides only the guided Joint entry and closes its panel;
    the stock Assembly workbench is untouched."""
    _param_group().SetBool(
        _Registry.toggle("guided_joint_panel")["param"],
        bool(enabled))
    App.saveParameter()
    if not enabled:
        panel = _PanelBase.get_active_panel()
        if isinstance(panel, GuidedJointPanel):
            _close_guided_panel(panel)
    App.Console.PrintMessage(
        "ModernDisplay: guided joint panel %s.\n"
        % ("ON" if enabled else "OFF"))
    return bool(enabled)


def _stock_joint_helpers():
    """(JointObject, UtilsAssembly), imported lazily: the stock
    Assembly modules register with that workbench, and this
    module must stay importable headless without them loaded."""
    import JointObject
    import UtilsAssembly
    return JointObject, UtilsAssembly


def existing_joint_group(assembly):
    """The assembly's Joints group, or None (never creates)."""
    if assembly is None:
        return None
    for obj in assembly.OutList:
        if obj.TypeId == "Assembly::JointGroup":
            return obj
    return None


def _assembly_descendants(assembly):
    """Every object under ``assembly`` (Group, recursively)."""
    out = []
    seen = set()

    def walk(group):
        for obj in getattr(group, "Group", None) or ():
            if obj.Name in seen:
                continue
            seen.add(obj.Name)
            out.append(obj)
            walk(obj)

    if assembly is not None:
        walk(assembly)
    return out


def _is_joint_object(obj):
    return bool(obj is not None and (
        hasattr(obj, "JointType")
        or hasattr(obj, "ObjectToGround")
        or hasattr(obj, "ObjectsToRigidGroup")
        or obj.TypeId == "Assembly::JointGroup"))


def joint_like_kind(obj):
    """ASM-4: "joint" / "ground" / "rigid" for a joint-like
    object, else None.  All three are App::FeaturePython, so
    discriminate by property presence, never by TypeId."""
    if obj is None:
        return None
    if hasattr(obj, "JointType") and hasattr(obj, "Reference1"):
        return "joint"
    if hasattr(obj, "ObjectToGround"):
        return "ground"
    if hasattr(obj, "ObjectsToRigidGroup"):
        return "rigid"
    return None


def joint_group_objects(assembly):
    """Every joint-like object in the assembly's Joints group
    (the full inventory; a suppressed joint drops out of
    ``assembly.Joints`` but stays here)."""
    group = existing_joint_group(assembly)
    if group is None:
        return []
    return [obj for obj in group.Group
            if joint_like_kind(obj) is not None]


def grounded_joint_for(assembly, component):
    """The GroundedJoint grounding ``component``, or None."""
    if component is None:
        return None
    for obj in joint_group_objects(assembly):
        if joint_like_kind(obj) == "ground" \
                and obj.ObjectToGround is component:
            return obj
    return None


def component_is_grounded(assembly, component):
    if assembly is None or component is None:
        return False
    try:
        return bool(assembly.isPartGrounded(component))
    except Exception:
        return grounded_joint_for(assembly, component) is not None


def suppressible_objects(assembly):
    """Objects the suppression panel may toggle: joints and
    rigid groups from the Joints group, plus pattern (link
    array) elements.  Plain components and plain links are not
    suppressible and are never listed."""
    if assembly is None:
        return []
    out = [obj for obj in joint_group_objects(assembly)
           if joint_like_kind(obj) in ("joint", "rigid")
           and hasattr(obj, "Suppressed")]
    for obj in _assembly_descendants(assembly):
        if obj.TypeId == "App::LinkElement" \
                and hasattr(obj, "Suppressed") \
                and obj not in out:
            out.append(obj)
    return out


def assembly_containing(doc, obj):
    """The assembly whose subtree holds ``obj``, or None."""
    if doc is None or obj is None:
        return None
    for asm in assemblies(doc):
        if obj is asm or obj in _assembly_descendants(asm):
            return asm
    return None


def component_from_pick(assembly, root, sub):
    """(component, relative_sub) for a selection root+sub, or
    (None, "") outside the assembly.  Stock normalisation
    first; tree picks rooted at the component itself and nested
    objects resolve to their direct assembly child."""
    if assembly is None or root is None:
        return None, ""
    _JointObject, UtilsAssembly = _stock_joint_helpers()
    comp, new_sub = UtilsAssembly.getComponentReference(
        assembly, root, sub or "")
    if comp is not None:
        return comp, new_sub
    descendants = _assembly_descendants(assembly)
    if root in descendants and not _is_joint_object(root):
        return root, sub or ""
    for child in getattr(assembly, "Group", ()) or ():
        if root is child or root in _assembly_descendants(child):
            return child, sub or ""
    return None, ""


def placement_snapshot(assembly):
    """{name: Placement} for every component under ``assembly``
    (joint-like objects and origin datums excluded)."""
    snapshot = {}
    if assembly is None:
        return snapshot
    for obj in _assembly_descendants(assembly):
        if _is_joint_object(obj):
            continue
        if obj.TypeId.startswith(("App::Origin", "App::Plane",
                                  "App::Line", "App::Point")):
            continue
        if hasattr(obj, "Placement"):
            snapshot[obj.Name] = App.Placement(obj.Placement)
    return snapshot


def restore_placements(doc, snapshot):
    """Restore snapshot placements; returns the names that
    could not be restored (each also warned). R-16: restore
    failures are reported, never silently swallowed."""
    failed = []
    for name, placement in (snapshot or {}).items():
        obj = doc.getObject(name) if doc is not None else None
        if obj is None or not hasattr(obj, "Placement"):
            failed.append(name)
            App.Console.PrintWarning(
                "Modern Assembly: could not restore %s "
                "placement (object is gone)\n" % name)
            continue
        try:
            obj.Placement = App.Placement(placement)
        except Exception as exc:  # noqa: BLE001 - warn
            failed.append(name)
            App.Console.PrintWarning(
                "Modern Assembly: could not restore %s "
                "placement (%s)\n" % (name, exc))
    return failed


def create_grounded_joint(assembly, component, name=None):
    """Create a GroundedJoint for ``component`` (stock proxy +
    view provider).  Grounding sets the component Placement
    ReadOnly; that flag is the solver truth."""
    JointObject, UtilsAssembly = _stock_joint_helpers()
    group = UtilsAssembly.getJointGroup(assembly)
    joint = group.newObject("App::FeaturePython",
                            name or "GroundedJoint")
    JointObject.GroundedJoint(joint, component)
    if Gui is not None and getattr(joint, "ViewObject", None) \
            is not None:
        JointObject.ViewProviderGroundedJoint(joint.ViewObject)
    joint.purgeTouched()
    return joint


def create_rigid_group(assembly, members, name=None):
    """Create a RigidGroupJoint over ``members`` (member[0] is
    the anchor; stock proxy + view provider)."""
    JointObject, UtilsAssembly = _stock_joint_helpers()
    group = UtilsAssembly.getJointGroup(assembly)
    joint = group.newObject("App::FeaturePython",
                            name or "RigidGroupJoint")
    JointObject.RigidGroupJoint(joint, list(members))
    if Gui is not None and getattr(joint, "ViewObject", None) \
            is not None:
        JointObject.ViewProviderRigidGroupJoint(
            joint.ViewObject)
    joint.purgeTouched()
    return joint


def joint_element_kind(sub):
    """Pick kind for a reference sub-name: face / edge / vertex /
    component (whole component or datum) / other."""
    element = (sub or "").split(".")[-1]
    for prefix, kind in (("Face", "face"), ("Edge", "edge"),
                         ("Vertex", "vertex")):
        if element.startswith(prefix) \
                and element[len(prefix):].isdigit():
            return kind
    if not element or element in ("X", "Y", "Z", "Point",
                                  "Line", "Plane"):
        return "component"
    return "other"


def joint_reference_label(ref):
    if not ref or ref[0] is None:
        return "not picked"
    obj, subs = ref[0], ref[1] if len(ref) > 1 else []
    element = (subs[0].split(".")[-1] if subs and subs[0]
               else "")
    if element:
        return "%s %s" % (obj.Label, element)
    return obj.Label


def _element_exists(obj, element):
    try:
        shape = obj.Shape
    except Exception:
        return False
    if shape is None or shape.isNull():
        return False
    try:
        found = shape.getElement(element)
    except Exception:
        return False
    return found is not None and not found.isNull()


def validate_joint_reference(assembly, ref, other=None):
    """Plain-words refusal for one joint reference, or None when
    it is usable.  ``ref`` is the stock link-sub form
    ``[component, [element_sub, vertex_sub]]``.  Invalid picks
    are refused here, inline -- never fed to the solver."""
    if assembly is None:
        return ("Choose an assembly first -- create or "
                "activate one with Assembly tools.")
    if not ref or len(ref) != 2 or ref[0] is None:
        return "That pick did not name a component."
    obj, subs = ref[0], ref[1] or []
    if obj.Document is not assembly.Document:
        return ("%s is in another document -- pick a component "
                "in %s." % (obj.Label, assembly.Label))
    if obj is assembly or _is_joint_object(obj):
        return ("%s is not a component -- pick a face, edge, "
                "vertex or whole component of a part."
                % obj.Label)
    if obj not in _assembly_descendants(assembly):
        return ("%s is not inside %s -- pick a component in "
                "this assembly." % (obj.Label, assembly.Label))
    sub = subs[0] if subs else ""
    if "?" in sub:
        return ("That reference is broken (%s) -- pick the "
                "element again." % sub)
    kind = joint_element_kind(sub)
    if kind == "other":
        return ("That pick (%s) is not a face, edge, vertex or "
                "whole component." % (sub or obj.Label))
    element = sub.split(".")[-1] if sub else ""
    if element and kind != "component" \
            and not _element_exists(obj, element):
        return ("%s has no %s -- that element no longer exists; "
                "pick again." % (obj.Label, element))
    if len(subs) > 1 and subs[1]:
        vertex = subs[1].split(".")[-1]
        if "?" in subs[1]:
            return "That reference is broken -- pick again."
        if joint_element_kind(subs[1]) in ("face", "edge",
                                           "vertex") \
                and not _element_exists(obj, vertex):
            return ("%s has no %s -- pick again."
                    % (obj.Label, vertex))
    if other and other[0] is obj:
        return ("Both references are on %s -- a joint needs two "
                "different components; pick the second "
                "reference on another part." % obj.Label)
    return None


def _axis_reference_problem(ref):
    """Plain-words refusal when a coupling reference carries no
    rotation axis (cylindrical face or circular edge), else
    None.  Whole components are allowed (their origin axis)."""
    obj, subs = ref[0], ref[1] or []
    sub = subs[0] if subs else ""
    kind = joint_element_kind(sub)
    if kind == "component":
        return None
    element = sub.split(".")[-1]
    try:
        shape = obj.Shape.getElement(element)
    except Exception:
        return "%s has no %s -- pick again." % (obj.Label, element)
    if kind == "face" and shape.Surface.TypeId == \
            "Part::GeomCylinder":
        return None
    if kind == "edge" and shape.Curve.TypeId == \
            "Part::GeomCircle":
        return None
    return ("A coupling joint needs a cylindrical face or a "
            "circular edge on each part (that gives the "
            "rotation axis) -- %s %s has no such axis; pick "
            "again." % (obj.Label, element))


def validate_joint_pair(joint_type, ref1, ref2):
    """Plain-words refusal for a reference pair under
    ``joint_type``, or None.  Tangent pairs follow the stock
    element rule; coupling pairs need axis references.  Invalid
    pairs are refused at pick time, never fed to the solver."""
    if ref1 is None or ref2 is None:
        return None
    if joint_type == "Tangent":
        import types as _types
        JointObject, _Utils = _stock_joint_helpers()
        probe = _types.SimpleNamespace(
            JointType="Tangent", Reference1=ref1,
            Reference2=ref2)
        ok, reason = JointObject.tangentElementRule(probe)
        if not ok:
            return ("Tangent joint: %s. Pick two faces that "
                    "can touch -- plane, cylinder or sphere "
                    "pairs." % reason)
        return None
    if joint_type in JOINT_COUPLING_TYPES:
        for ref in (ref1, ref2):
            problem = _axis_reference_problem(ref)
            if problem:
                return problem
    return None


def _finite(value, label):
    import math
    try:
        number = float(value)
    except Exception:
        raise AssemblyToolsError(
            "%s %r is not a number" % (label, value))
    if not math.isfinite(number):
        raise AssemblyToolsError(
            "%s must be a finite number" % label)
    return number


def create_preview_joint(assembly, joint_type):
    """Create the (transaction-owned) preview joint object in
    the assembly's Joints group, stock proxy + view provider.
    The panel owns it until OK commits or Cancel reaps it."""
    if joint_type not in JOINT_TYPE_INDEX:
        raise AssemblyToolsError(
            "%r is not a guided joint type" % (joint_type,))
    JointObject, UtilsAssembly = _stock_joint_helpers()
    group = UtilsAssembly.getJointGroup(assembly)
    joint = group.newObject("App::FeaturePython", "Joint")
    joint.Label = joint_type
    JointObject.Joint(joint, JOINT_TYPE_INDEX[joint_type])
    if Gui is not None and getattr(joint, "ViewObject", None) \
            is not None:
        JointObject.ViewProviderJoint(joint.ViewObject)
    joint.purgeTouched()
    return joint


class _JointPickObserver(object):
    """Selection observer for the joint panel: canvas/tree picks
    become reference picks, preselection feeds the hover joint
    coordinate-system preview.  Pick dispatch is deferred out of
    the pick traversal (the shapes-panel pattern); echoes of the
    panel's own selection writes are dropped at queue time."""

    def __init__(self, panel):
        self._panel = panel
        self._queue = []
        self._scheduled = False

    def _queue_notification(self, kind, doc, obj, sub, pnt):
        panel = self._panel
        if panel is None or getattr(panel, "_closed", True):
            return
        if getattr(panel, "_applying", False):
            return
        self._queue.append((kind, doc, obj, sub, pnt))
        if not self._scheduled:
            self._scheduled = True
            try:
                QtCore.QTimer.singleShot(0, self._process_queued)
            except Exception:
                self._process_queued()

    def _process_queued(self):
        self._scheduled = False
        panel = self._panel
        if panel is None or getattr(panel, "_closed", True):
            self._queue = []
            return
        while self._queue:
            kind, doc, obj, sub, pnt = self._queue.pop(0)
            try:
                if kind == "pick":
                    panel._on_selection_pick(doc, obj, sub, pnt)
                else:
                    panel._on_selection_unpick(doc, obj, sub)
            except Exception:
                import traceback as _tb
                App.Console.PrintWarning(
                    "Modern Joint: dropping failed %s (%r):\n%s\n"
                    % (kind, obj, _tb.format_exc()))

    def flush_queued(self):
        self._process_queued()

    def addSelection(self, doc, obj, sub, pnt):
        self._queue_notification(
            "pick", doc, obj, sub if isinstance(sub, str) else "",
            pnt)

    def removeSelection(self, doc, obj, sub, pnt=None):
        self._queue_notification(
            "unpick", doc, obj,
            sub if isinstance(sub, str) else "", None)

    def setPreselection(self, doc, obj, sub):
        panel = self._panel
        if panel is not None and not getattr(panel, "_closed",
                                             True):
            panel._presel = (doc, obj, sub)

    def clearSelection(self, doc):
        pass


class _JointDragFilter(QtCore.QObject if QtCore else object):
    """Qt event-filter shim for the joint panel drag mode
    (the panel itself is not a QObject).  Delegates to the
    panel; installed only while Drag component is on."""

    def __init__(self, panel):
        if QtCore is not None:
            super().__init__()
        self._panel = panel

    def eventFilter(self, watched, event):
        try:
            return bool(self._panel._drag_event(watched,
                                                event))
        except Exception:
            return False


class _JointReturnFilter(QtCore.QObject if QtCore else object):
    """Return in a joint-panel numeric/expression field
    commits that field only -- it must not also fire the
    task dialog's default OK button and close the panel
    mid-type (the F7 binding-edit pattern)."""

    def eventFilter(self, watched, event):
        try:
            if event.type() == QtCore.QEvent.KeyPress \
                    and event.key() in (
                        QtCore.Qt.Key_Return,
                        QtCore.Qt.Key_Enter):
                try:
                    watched.clearFocus()
                except Exception:
                    pass
                event.accept()
                return True
        except Exception:
            pass
        return False


class GuidedJointPanel(_PanelBase.GuidedTaskPanelBase):
    """Guided joint panel, all 14 types (ASM-3).

    Opens empty and waits: type row (modern-only types tagged),
    two reference rows picked in the canvas (F2-style pick
    filter, invalid picks and invalid pairs refused inline in
    plain words), hover joint coordinate-system preview through
    the stock view provider, live solve preview on a
    transaction-owned preview joint, flip/reverse,
    offset/rotation/distance/angle fields, the coupling ratio
    field (validated finite positive before anything is
    written through to radii/pitch), limits group, and OK
    greyed until two valid references solve (or are honestly
    reported as an ungrounded island).  Cancel / X / external
    close reap the preview joint and restore placements (R-6).
    The Tangent and Coupling ratio entries open this panel
    preselected."""

    def __init__(self, doc, assembly=None,
                 command_name="Modern Joint",
                 panel_kind="assembly_joint",
                 initial_type="Revolute", edit_joint=None,
                 drive_focus=False, as_built=False):
        super().__init__(doc, command_name=command_name,
                         panel_kind=panel_kind)
        # ASM-4 edit mode: the existing joint is the preview
        # object (never created, never reaped); Cancel aborts
        # the transaction and restores it exactly.
        self._edit_joint = edit_joint
        self._edit_name = (edit_joint.Name
                           if edit_joint is not None else None)
        if edit_joint is not None:
            initial_type = edit_joint.JointType
            if assembly is None:
                assembly = assembly_containing(doc, edit_joint)
        self._refs = {"ref1": None, "ref2": None}
        self._pick_filter = None
        self._flipped = False
        self._joint = None
        self._joint_name = None
        self._assembly = None
        self._snapshot = {}
        self._refusal = None
        self._preview_error = None
        self._solve_rc = None
        self._solve_blocking = False
        self._solve_text = ""
        self._presel = None
        self._ratio_error = None
        # ASM-5 drive state: capture-on-enable, drag mode,
        # in-canvas overlay, expression bindings.
        self._drive_focus = bool(drive_focus)
        self._drive_captured = False
        # Contact sets: last accepted drive values (the
        # clamp path starts there) and the plain-words
        # stop/refusal note for the drive group.
        self._contact_values = None
        self._contact_note = None
        self._drag_mode = False
        self._drag_state = None
        self._dragged_pose = False
        self._binding_fields = {}
        self._binding_error = None
        self._incanvas_box = None
        self._last_pick_pnt = None
        self._last_joint_type = initial_type
        if initial_type not in JOINT_TYPES:
            initial_type = "Revolute"
        self._view = None
        self._view_callback = None
        self._move_flags = None
        self._switching_suspended = \
            _PanelBase.suspend_selection_switching()
        self._build_form(initial_type)
        self._return_filter = _JointReturnFilter()
        for cls in (QtWidgets.QDoubleSpinBox,
                    QtWidgets.QLineEdit):
            for widget in self.form.findChildren(cls):
                widget.installEventFilter(
                    self._return_filter)
        chosen = assembly or active_assembly(doc)
        if chosen is None:
            roots = assemblies(doc)
            chosen = roots[0] if roots else None
        self._fill_assembly_combo(chosen)
        self._set_assembly(chosen, edit_joint=edit_joint)
        if edit_joint is not None:
            self._seed_from_joint(edit_joint)
        # Opens empty: a stale selection from before the panel
        # must not eat the first pick (re-adding an already
        # selected element notifies nobody) or pose as a pick
        # made inside the panel.
        if Gui is not None:
            self._applying = True
            try:
                Gui.Selection.clearSelection()
            except Exception:
                pass
            finally:
                self._applying = False
        self._observer = _JointPickObserver(self)
        if Gui is not None:
            try:
                Gui.Selection.addObserver(
                    self._observer,
                    Gui.Selection.ResolveMode.NoResolve)
            except Exception:
                try:
                    Gui.Selection.addObserver(self._observer)
                except Exception:
                    pass
            self._install_hover()
        if edit_joint is not None:
            self._sync_preview()
        if as_built and edit_joint is None \
                and self._joint_type() in JOINT_ASBUILT_TYPES:
            # As-built entry (UI-11 Assemble panel): the same
            # panel with As-built already ticked, so the joint
            # records where the parts already are.
            self.asbuilt_check.setChecked(True)
        if self._drive_focus and not self.drive_check.isChecked() \
                and self._joint_type() in JOINT_DRIVE_TYPES:
            # Drive entry: pre-enable; capture-current-pose
            # runs in the handler (or deferred to the first
            # sync with both references picked).
            self.drive_check.setChecked(True)
        self._refresh_all()
        self._arm_form_destroyed_hook()

    # -- form ---------------------------------------------------------
    def _build_form(self, initial_type="Revolute"):
        form = QtWidgets.QWidget()
        form.setObjectName("ModernJointPanel")
        layout = QtWidgets.QVBoxLayout(form)
        layout.addWidget(QtWidgets.QLabel("<b>Joint</b>"))
        intro = QtWidgets.QLabel(
            "Pick a joint type, then select a reference on each "
            "of two components in the canvas. The preview solves "
            "live; nothing is committed until OK.")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Assembly"))
        self.assembly_combo = QtWidgets.QComboBox()
        self.assembly_combo.setObjectName("ModernJointAssembly")
        self.assembly_combo.currentIndexChanged.connect(
            self._on_assembly_changed)
        row.addWidget(self.assembly_combo, 1)
        layout.addLayout(row)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Type"))
        self.type_combo = QtWidgets.QComboBox()
        self.type_combo.setObjectName("ModernJointType")
        for joint_type in JOINT_TYPES:
            self.type_combo.addItem(
                joint_type_label(joint_type), joint_type)
        self.type_combo.setCurrentIndex(
            JOINT_TYPES.index(initial_type))
        self.type_combo.currentIndexChanged.connect(
            lambda _i: self._on_type_changed())
        row.addWidget(self.type_combo, 1)
        layout.addLayout(row)

        layout.addWidget(self._build_filter_row())
        self._register_pick_rows([
            {"name": "ref1", "button": "ref1_btn",
             "label": lambda _p: "Select"},
            {"name": "ref2", "button": "ref2_btn",
             "label": lambda _p: "Select"},
        ])
        layout.addWidget(self._build_ref_row(
            "ref1", "First reference", "ModernJointRef1"))
        layout.addWidget(self._build_ref_row(
            "ref2", "Second reference", "ModernJointRef2"))

        row = QtWidgets.QHBoxLayout()
        self.flip_btn = QtWidgets.QPushButton("Flip / reverse")
        self.flip_btn.setObjectName("ModernJointFlip")
        self.flip_btn.setCheckable(True)
        self.flip_btn.clicked.connect(self._on_flip_clicked)
        row.addWidget(self.flip_btn)
        row.addStretch(1)
        layout.addLayout(row)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Offset"))
        self.offset_spin = self._spin(
            "ModernJointOffset", -10000.0, 10000.0, " mm")
        row.addWidget(self.offset_spin)
        row.addWidget(self._expr_edit(
            "offset", self.offset_spin, "offset",
            "Offset2.Base.z", "mm"))
        row.addWidget(QtWidgets.QLabel("Rotation"))
        self.rotation_spin = self._spin(
            "ModernJointRotation", -360.0, 360.0, " deg")
        row.addWidget(self.rotation_spin)
        row.addStretch(1)
        layout.addLayout(row)

        row = QtWidgets.QHBoxLayout()
        self.distance_label = QtWidgets.QLabel("Distance")
        row.addWidget(self.distance_label)
        self.distance_spin = self._spin(
            "ModernJointDistance", -10000.0, 10000.0, " mm",
            handler=self._on_distance_changed)
        self.distance_spin.setValue(5.0)
        row.addWidget(self.distance_spin)
        self.distance2_label = QtWidgets.QLabel("Radius 2")
        row.addWidget(self.distance2_label)
        self.distance2_spin = self._spin(
            "ModernJointDistance2", 0.001, 10000.0, " mm",
            handler=self._on_distance_changed)
        self.distance2_spin.setValue(6.0)
        row.addWidget(self.distance2_spin)
        row.addStretch(1)
        layout.addLayout(row)

        row = QtWidgets.QHBoxLayout()
        self.angle_label = QtWidgets.QLabel("Angle")
        row.addWidget(self.angle_label)
        self.angle_spin = self._spin(
            "ModernJointAngle", -360.0, 360.0, " deg")
        self.angle_spin.setValue(30.0)
        row.addWidget(self.angle_spin)
        row.addStretch(1)
        layout.addLayout(row)

        row = QtWidgets.QHBoxLayout()
        self.ratio_label = QtWidgets.QLabel("Ratio")
        row.addWidget(self.ratio_label)
        self.ratio_edit = QtWidgets.QLineEdit("2:1")
        self.ratio_edit.setObjectName("ModernJointRatio")
        self.ratio_edit.setToolTip(
            "Coupling ratio. Gears/Belt: first:second radius; "
            "the follower turns ratio x the driver (Gears "
            "opposite, Belt same direction). RackPinion/Screw: "
            "millimetres of follower travel per driver "
            "revolution. Written through to the radii/pitch "
            "fields; invalid text writes nothing.")
        self.ratio_edit.textChanged.connect(
            self._on_ratio_changed)
        row.addWidget(self.ratio_edit)
        row.addStretch(1)
        layout.addLayout(row)
        self.ratio_note = QtWidgets.QLabel("")
        self.ratio_note.setObjectName("ModernJointRatioNote")
        self.ratio_note.setWordWrap(True)
        layout.addWidget(self.ratio_note)

        self.limits_group = self._build_limits_group()
        layout.addWidget(self.limits_group)
        self.drive_group = self._build_drive_group()
        layout.addWidget(self.drive_group)

        self.asbuilt_check = QtWidgets.QCheckBox(
            "As-built (constrain at current pose)")
        self.asbuilt_check.setObjectName("ModernJointAsBuilt")
        self.asbuilt_check.setToolTip(
            "As-built: the joint records where the parts already "
            "are and nothing moves. Offset, rotation, flip and "
            "distance/angle fields are off in this mode -- the "
            "current pose is recorded in the joint offset.")
        self.asbuilt_check.toggled.connect(
            self._on_asbuilt_toggled)
        layout.addWidget(self.asbuilt_check)
        self.asbuilt_note = QtWidgets.QLabel("")
        self.asbuilt_note.setObjectName("ModernJointAsBuiltNote")
        self.asbuilt_note.setWordWrap(True)
        layout.addWidget(self.asbuilt_note)

        self.suppressed_check = QtWidgets.QCheckBox("Suppressed")
        self.suppressed_check.setObjectName(
            "ModernJointSuppressed")
        self.suppressed_check.setToolTip(
            "Suppressed: the joint stays in the assembly but "
            "does not constrain anything until unsuppressed.")
        self.suppressed_check.toggled.connect(
            self._on_suppressed_toggled)
        layout.addWidget(self.suppressed_check)

        self.guided_check = QtWidgets.QCheckBox(
            "Guided joint panel")
        self.guided_check.setObjectName("ModernJointGuidedCheck")
        self.guided_check.setChecked(True)
        self.guided_check.setToolTip(
            "Off hides the guided Joint entry and closes this "
            "panel; the standard joint tools stay available.")
        self.guided_check.toggled.connect(
            self._on_guided_check_toggled)
        layout.addWidget(self.guided_check)

        self.status_label = QtWidgets.QLabel("")
        self.status_label.setObjectName("ModernJointStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)
        self.form = form

    def _spin(self, object_name, low, high, suffix,
              handler=None):
        spin = QtWidgets.QDoubleSpinBox()
        spin.setObjectName(object_name)
        spin.setRange(low, high)
        spin.setDecimals(3)
        spin.setSuffix(suffix)
        spin.setKeyboardTracking(False)
        spin.valueChanged.connect(
            lambda _v: (handler or self._on_fields_changed)())
        return spin

    def _expr_edit(self, key, spin, label, path, unit):
        """F7 expression edit beside a numeric field (ASM-5):
        type =name to bind the joint property to a parameter,
        a plain number to unbind and set it, empty to clear.
        Reuses the one parameter engine
        (ModernDisplayParameters, R-16)."""
        edit = QtWidgets.QLineEdit()
        edit.setObjectName("ModernJointExpr" + key.title()
                           .replace("_", ""))
        edit.setPlaceholderText("=param...")
        edit.setMinimumWidth(90)
        edit.setToolTip(
            "Bind %s to a parameter: type =name or =name * 2 "
            "and press Enter. A plain number unbinds and sets "
            "a static value; empty clears the binding."
            % label)
        edit.editingFinished.connect(
            lambda k=key: self._on_binding_edit_finished(k))
        self._binding_fields[key] = {
            "spin": spin, "label": label, "path": path,
            "unit": unit, "edit": edit}
        return edit

    def _build_drive_group(self):
        group = QtWidgets.QGroupBox("Drive by number")
        group.setObjectName("ModernJointDrive")
        layout = QtWidgets.QVBoxLayout(group)
        self.drive_check = QtWidgets.QCheckBox(
            "Drive position by number")
        self.drive_check.setObjectName("ModernJointDriveCheck")
        self.drive_check.setToolTip(
            "Drive: the joint holds the angle/length below "
            "and the solver keeps the part there. Enabling "
            "captures the current pose first, so nothing "
            "jumps.")
        self.drive_check.toggled.connect(
            self._on_drive_toggled)
        layout.addWidget(self.drive_check)
        row = QtWidgets.QHBoxLayout()
        self.drive_angle_label = QtWidgets.QLabel("Angle")
        row.addWidget(self.drive_angle_label)
        self.drive_angle_spin = self._spin(
            "ModernJointDriveAngle", -360.0, 360.0, " deg")
        row.addWidget(self.drive_angle_spin)
        row.addWidget(self._expr_edit(
            "drive_angle", self.drive_angle_spin,
            "drive angle", "PositionAngle", "deg"))
        row.addStretch(1)
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        self.drive_length_label = QtWidgets.QLabel("Length")
        row.addWidget(self.drive_length_label)
        self.drive_length_spin = self._spin(
            "ModernJointDriveLength", -10000.0, 10000.0,
            " mm")
        row.addWidget(self.drive_length_spin)
        row.addWidget(self._expr_edit(
            "drive_length", self.drive_length_spin,
            "drive length", "PositionLength", "mm"))
        row.addStretch(1)
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        self.drive_canvas_btn = QtWidgets.QPushButton(
            "Type position in canvas")
        self.drive_canvas_btn.setObjectName(
            "ModernJointDriveCanvas")
        self.drive_canvas_btn.setToolTip(
            "Show the in-canvas numeric input for the driven "
            "position at the last pick point. Type a number, "
            "or =name to bind it to a parameter.")
        self.drive_canvas_btn.clicked.connect(
            lambda _c=False: self._show_drive_incanvas())
        row.addWidget(self.drive_canvas_btn)
        self.drag_btn = QtWidgets.QPushButton("Drag component")
        self.drag_btn.setObjectName("ModernJointDrag")
        self.drag_btn.setCheckable(True)
        self.drag_btn.setToolTip(
            "Drag the moving component in the canvas along "
            "the joint; the position number follows live. "
            "Click again to finish dragging.")
        self.drag_btn.clicked.connect(self._on_drag_toggled)
        row.addWidget(self.drag_btn)
        row.addStretch(1)
        layout.addLayout(row)
        self.drive_note = QtWidgets.QLabel("")
        self.drive_note.setObjectName("ModernJointDriveNote")
        self.drive_note.setWordWrap(True)
        layout.addWidget(self.drive_note)
        return group

    def _build_filter_row(self):
        container = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QtWidgets.QLabel("Pick:"))
        self._filter_group = QtWidgets.QButtonGroup(container)
        self._filter_group.setExclusive(True)
        self._filter_buttons = {}
        for key, label, tip in (
                ("all", "All",
                 "Faces, edges, vertices and whole components "
                 "are all pickable."),
                ("face", "Faces",
                 "Only faces are pickable; other picks are "
                 "refused in the status line."),
                ("edge", "Edges",
                 "Only edges are pickable; other picks are "
                 "refused in the status line."),
                ("vertex", "Vertices",
                 "Only vertices are pickable; other picks are "
                 "refused in the status line."),
                ("component", "Components",
                 "Only whole components are pickable; element "
                 "picks are refused in the status line.")):
            btn = QtWidgets.QPushButton(label)
            btn.setObjectName("ModernJointFilter" + key.title())
            btn.setCheckable(True)
            btn.setToolTip(tip)
            btn.clicked.connect(
                lambda _checked=False, k=key:
                self._on_filter_changed(k))
            self._filter_group.addButton(btn)
            self._filter_buttons[key] = btn
            layout.addWidget(btn)
        layout.addStretch(1)
        self._filter_buttons["all"].setChecked(True)
        return container

    def _build_ref_row(self, name, title, prefix):
        container = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        label = QtWidgets.QLabel("%s: not picked" % title)
        label.setObjectName(prefix + "Label")
        layout.addWidget(label, 1)
        btn = QtWidgets.QPushButton("Select")
        btn.setObjectName(prefix + "Select")
        btn.setCheckable(True)
        layout.addWidget(btn)
        clear = QtWidgets.QPushButton("Clear")
        clear.setObjectName(prefix + "Clear")
        clear.clicked.connect(
            lambda _checked=False, n=name: self._clear_ref(n))
        layout.addWidget(clear)
        setattr(self, name + "_label", label)
        setattr(self, name + "_btn", btn)
        setattr(self, name + "_clear", clear)
        self._connect_pick_row_button(name, btn)
        return container

    def _build_limits_group(self):
        group = QtWidgets.QGroupBox("Limits")
        group.setObjectName("ModernJointLimits")
        layout = QtWidgets.QVBoxLayout(group)
        self._limit_widgets = {}
        for key, title, suffix, low, high in (
                ("length_min", "Length min", " mm",
                 -10000.0, 10000.0),
                ("length_max", "Length max", " mm",
                 -10000.0, 10000.0),
                ("angle_min", "Angle min", " deg",
                 -360.0, 360.0),
                ("angle_max", "Angle max", " deg",
                 -360.0, 360.0)):
            row = QtWidgets.QHBoxLayout()
            check = QtWidgets.QCheckBox(title)
            check.setObjectName(
                "ModernJointLimit" + key.title().replace("_", "")
                + "Check")
            check.toggled.connect(
                lambda _c: self._on_fields_changed())
            spin = self._spin(
                "ModernJointLimit"
                + key.title().replace("_", ""), low, high, suffix)
            row.addWidget(check)
            row.addWidget(spin)
            prop = {"length_min": "LengthMin",
                    "length_max": "LengthMax",
                    "angle_min": "AngleMin",
                    "angle_max": "AngleMax"}[key]
            row.addWidget(self._expr_edit(
                key, spin, title.lower(), prop,
                "mm" if key.startswith("length") else "deg"))
            row.addStretch(1)
            layout.addLayout(row)
            self._limit_widgets[key] = (check, spin)
        return group

    # -- assembly / preview joint lifecycle -----------------------------
    def _fill_assembly_combo(self, chosen=None):
        combo = self.assembly_combo
        combo.blockSignals(True)
        combo.clear()
        chosen_index = -1
        for asm in assemblies(self.doc):
            combo.addItem("%s (%s)" % (asm.Label, asm.Name),
                          asm.Name)
            if chosen is not None and asm.Name == chosen.Name:
                chosen_index = combo.count() - 1
        combo.setCurrentIndex(chosen_index)
        combo.blockSignals(False)

    def _snapshot_placements(self):
        self._snapshot = {}
        if self._assembly is None:
            return
        for obj in _assembly_descendants(self._assembly):
            if _is_joint_object(obj):
                continue
            if obj.TypeId.startswith(("App::Origin",
                                      "App::Plane",
                                      "App::Line",
                                      "App::Point")):
                continue
            if hasattr(obj, "Placement"):
                self._snapshot[obj.Name] = App.Placement(
                    obj.Placement)

    def _restore_snapshot(self):
        # R-16: one restore helper; failures are recorded for
        # the status line instead of swallowed per object.
        failed = restore_placements(self.doc, self._snapshot)
        self._restore_failures = (
            ["placement of %s" % name for name in failed]
            if failed else [])
        return failed

    def _delete_preview_joint(self):
        if getattr(self, "_edit_joint", None) is not None:
            # Edit mode reuses the existing joint; reaping must
            # never delete it (abort restores it instead).
            self._joint = None
            self._joint_name = None
            return
        joint = self._joint
        name = self._joint_name
        self._joint = None
        self._joint_name = None
        if joint is None or not name:
            return
        try:
            if self.doc.getObject(name) is None:
                return
        except Exception:
            return
        # Scrub-first delete rule (F11/R-7).
        if not self._scrub_rollback(joint):
            return
        try:
            self.doc.removeObject(name)
        except Exception as exc:
            App.Console.PrintWarning(
                "Modern Joint: preview joint delete failed "
                "(%s)\n" % exc)

    def _set_assembly(self, assembly, edit_joint=None):
        self._restore_move_flags()
        self._assembly = assembly
        self._refs = {"ref1": None, "ref2": None}
        self._flipped = False
        if hasattr(self, "flip_btn"):
            self.flip_btn.setChecked(False)
        self._snapshot_placements()
        if assembly is not None:
            try:
                assembly.ensureIdentityPlacements()
            except Exception:
                pass
            self._apply_move_flags()
            try:
                _JointObject, UtilsAssembly = \
                    _stock_joint_helpers()
                UtilsAssembly.setJointsPickableState(
                    self.doc, False)
            except Exception:
                pass
            if edit_joint is not None:
                self._joint = edit_joint
            else:
                self._joint = create_preview_joint(
                    assembly, self._joint_type())
            self._joint_name = self._joint.Name

    def _seed_from_joint(self, joint):
        """Edit mode: seed type/refs/fields/limits/ratio/
        suppressed/as-built from the existing joint.  The joint
        Label is preserved (sync never rewrites it in edit
        mode)."""
        for name, ref in (("ref1", joint.Reference1),
                          ("ref2", joint.Reference2)):
            if ref and ref[0] is not None:
                subs = list(ref[1]) if len(ref) > 1 else []
                if len(subs) < 2:
                    subs = subs + subs[:1]
                self._refs[name] = [ref[0], subs]
        try:
            self._set_spin_quiet(self.offset_spin,
                                 joint.Offset2.Base.z)
            self._set_spin_quiet(
                self.rotation_spin,
                joint.Offset2.Rotation.toEuler()[0])
        except Exception:
            pass
        if hasattr(joint, "Distance"):
            self._set_spin_quiet(self.distance_spin,
                                 float(joint.Distance))
        if hasattr(joint, "Distance2"):
            self._set_spin_quiet(self.distance2_spin,
                                 float(joint.Distance2))
        if hasattr(joint, "Angle"):
            try:
                self._set_spin_quiet(
                    self.angle_spin, float(joint.Angle.Value))
            except Exception:
                self._set_spin_quiet(self.angle_spin,
                                     float(joint.Angle))
        joint_type = self._joint_type()
        if joint_type in JOINT_COUPLING_TYPES:
            import math
            first = float(joint.Distance)
            if joint_type in JOINT_DISTANCE2_TYPES:
                second = float(joint.Distance2)
                if first > 0.0 and second > 0.0:
                    self._set_ratio_text_quiet(
                        "%.12g:1" % (first / second))
            elif joint_type == "RackPinion":
                self._set_ratio_text_quiet(
                    "%.12g" % (2.0 * math.pi * first))
            else:
                self._set_ratio_text_quiet("%.12g" % first)
        for key, prop in (("length_min", "LengthMin"),
                          ("length_max", "LengthMax"),
                          ("angle_min", "AngleMin"),
                          ("angle_max", "AngleMax")):
            check, spin = self._limit_widgets[key]
            enabled = bool(getattr(joint, "Enable" + prop,
                                   False))
            check.blockSignals(True)
            check.setChecked(enabled)
            check.blockSignals(False)
            if hasattr(joint, prop):
                try:
                    self._set_spin_quiet(
                        spin, float(getattr(joint, prop).Value))
                except Exception:
                    self._set_spin_quiet(
                        spin, float(getattr(joint, prop)))
        for check, value in (
                (self.suppressed_check,
                 bool(getattr(joint, "Suppressed", False))),
                (self.asbuilt_check,
                 bool(getattr(joint, "Detach1", False)
                      and getattr(joint, "Detach2", False)
                      and joint_type in JOINT_ASBUILT_TYPES))):
            check.blockSignals(True)
            check.setChecked(value)
            check.blockSignals(False)
        # ASM-5: seed the driven position as stored; the
        # stored value is the capture, so opening the panel
        # never jumps the pose.
        drive_on = bool(getattr(joint, "EnablePosition",
                                False))
        self.drive_check.blockSignals(True)
        self.drive_check.setChecked(drive_on)
        self.drive_check.blockSignals(False)
        self._drive_captured = drive_on
        for spin, prop in (
                (self.drive_angle_spin, "PositionAngle"),
                (self.drive_length_spin, "PositionLength")):
            if hasattr(joint, prop):
                try:
                    self._set_spin_quiet(
                        spin,
                        float(getattr(joint, prop).Value))
                except Exception:
                    pass
        self._contact_values = self._drive_values()

    def _apply_move_flags(self):
        # Stock joint-panel view behaviour: only the preselected
        # component drags while picking.  Restored on teardown.
        try:
            vobj = self._assembly.ViewObject
            self._move_flags = (vobj.MoveOnlyPreselected,
                                vobj.MoveInCommand)
            vobj.MoveOnlyPreselected = True
            vobj.MoveInCommand = False
        except Exception:
            self._move_flags = None

    def _restore_move_flags(self):
        if self._assembly is not None \
                and self._move_flags is not None:
            try:
                vobj = self._assembly.ViewObject
                vobj.MoveOnlyPreselected, \
                    vobj.MoveInCommand = self._move_flags
            except Exception:
                pass
        self._move_flags = None

    def _install_hover(self):
        try:
            gui_doc = Gui.getDocument(self.doc.Name)
            self._view = gui_doc.ActiveView
            if self._view is not None:
                self._view_callback = self._view.addEventCallback(
                    "SoLocation2Event", self._on_mouse_move)
        except Exception:
            self._view = None
            self._view_callback = None

    def _remove_hover(self):
        if self._view is not None \
                and self._view_callback is not None:
            try:
                self._view.removeEventCallback(
                    "SoLocation2Event", self._view_callback)
            except Exception:
                pass
        self._view_callback = None
        self._hide_hover_preview()

    def _hide_hover_preview(self):
        joint = self._joint
        if joint is None or not self._joint_name:
            return
        try:
            if self.doc.getObject(self._joint_name) is None:
                return
            joint.ViewObject.Proxy.showPreviewJCS(False)
        except Exception:
            pass

    def _teardown_extra_steps(self):
        return [("remove joint hover", self._remove_hover),
                ("hide drive canvas input",
                 self._hide_incanvas_input),
                ("stop joint drag", self._stop_drag),
                ("restore joint pickable/move state",
                 self._restore_pickable_and_move)]

    def _stop_drag(self):
        self._drag_mode = False
        self._drag_state = None
        app = QtWidgets.QApplication.instance() \
            if QtWidgets is not None else None
        if app is not None:
            try:
                app.removeEventFilter(
                    self._drag_filter_obj())
            except Exception:
                pass

    def _restore_pickable_and_move(self):
        self._restore_move_flags()
        try:
            _JointObject, UtilsAssembly = _stock_joint_helpers()
            UtilsAssembly.setJointsPickableState(self.doc, True)
        except Exception:
            pass

    # -- state readers --------------------------------------------------
    def _joint_type(self):
        return self.type_combo.currentData() or "Revolute"

    def _asbuilt(self):
        return bool(getattr(self, "asbuilt_check", None)
                    is not None
                    and self.asbuilt_check.isChecked()
                    and self._joint_type()
                    in JOINT_ASBUILT_TYPES)

    def _suppressed(self):
        return bool(getattr(self, "suppressed_check", None)
                    is not None
                    and self.suppressed_check.isChecked())

    def _drive_enabled(self):
        """Drive checkbox on AND the type can be driven AND
        not as-built/suppressed (those disable drive with the
        reason in the drive note)."""
        return bool(getattr(self, "drive_check", None)
                    is not None
                    and self.drive_check.isChecked()
                    and self._joint_type() in JOINT_DRIVE_TYPES
                    and not self._asbuilt()
                    and not self._suppressed())

    def _drive_error(self):
        """Plain-words refusal for a driven value outside the
        enabled limits, or None.  Checked before anything is
        written: the pose stays exactly where it was, never
        silently clamped (ASM-5 acceptance)."""
        if not self._drive_enabled():
            return None
        joint_type = self._joint_type()
        checks = []
        if joint_type in JOINT_DRIVE_ANGLE_TYPES:
            checks.append(("angle", self.drive_angle_spin,
                           "deg"))
        if joint_type in JOINT_DRIVE_LENGTH_TYPES:
            checks.append(("length", self.drive_length_spin,
                           "mm"))
        for kind, spin, unit in checks:
            value = spin.value()
            min_check, min_spin = self._limit_widgets[
                kind + "_min"]
            max_check, max_spin = self._limit_widgets[
                kind + "_max"]
            if min_check.isChecked() \
                    and value < min_spin.value():
                return ("Driven %s %g %s is below the %s "
                        "limit %g %s -- type a value inside "
                        "the limits, or widen them. Nothing "
                        "was moved or written; the position "
                        "is never clamped silently."
                        % (kind, value, unit, kind,
                           min_spin.value(), unit))
            if max_check.isChecked() \
                    and value > max_spin.value():
                return ("Driven %s %g %s is above the %s "
                        "limit %g %s -- type a value inside "
                        "the limits, or widen them. Nothing "
                        "was moved or written; the position "
                        "is never clamped silently."
                        % (kind, value, unit, kind,
                           max_spin.value(), unit))
        return None

    def _capture_drive(self):
        """Capture-current-pose: seed the drive fields from
        the measured joint pose so enabling drive (or the
        first sync after it) does not jump the parts."""
        angle, length = measured_drive_values(self._joint)
        if angle is None:
            return False
        if self._joint_type() in JOINT_DRIVE_ANGLE_TYPES:
            self._set_spin_quiet(self.drive_angle_spin,
                                 angle)
        if self._joint_type() in JOINT_DRIVE_LENGTH_TYPES:
            self._set_spin_quiet(self.drive_length_spin,
                                 length)
        self._drive_captured = True
        self._contact_values = self._drive_values()
        return True

    def _drive_values(self):
        """Current drive field values as a clamp dict."""
        values = {}
        if self._joint_type() in JOINT_DRIVE_ANGLE_TYPES:
            values["angle"] = float(
                self.drive_angle_spin.value())
        if self._joint_type() in JOINT_DRIVE_LENGTH_TYPES:
            values["length"] = float(
                self.drive_length_spin.value())
        return values

    def _set_drive_values_quiet(self, values):
        if "angle" in values:
            self._set_spin_quiet(self.drive_angle_spin,
                                 values["angle"])
        if "length" in values:
            self._set_spin_quiet(self.drive_length_spin,
                                 values["length"])

    def _contact_bound_drive(self):
        """True when a drive field is bound to a parameter:
        the parameter owns the position, so contact sets
        do not clamp it (same rule as dragging)."""
        for key, types in (
                ("drive_angle", JOINT_DRIVE_ANGLE_TYPES),
                ("drive_length", JOINT_DRIVE_LENGTH_TYPES)):
            if self._joint_type() in types and \
                    self._field_binding(key):
                return True
        return False

    def _pose_drive_values(self, values):
        """Apply drive values and solve; returns the solve
        result code.  Bound fields are never written."""
        joint = self._joint
        if "angle" in values and not self._field_binding(
                "drive_angle"):
            joint.PositionAngle = _finite(values["angle"],
                                          "PositionAngle")
        if "length" in values and not self._field_binding(
                "drive_length"):
            joint.PositionLength = _finite(
                values["length"], "PositionLength")
        if not joint.EnablePosition:
            joint.EnablePosition = True
        self.doc.recompute()
        self._contact_solve_rc = self._assembly.solve()
        return self._contact_solve_rc

    def _contact_values_text(self, values):
        bits = []
        if "angle" in values:
            bits.append("angle %g deg" % values["angle"])
        if "length" in values:
            bits.append("length %g mm" % values["length"])
        return ", ".join(bits)

    def _contact_clamp_drive(self):
        """Drive-by-number contact enforcement, run after
        the preview solve stands at the typed pose.  A
        stopped drive rewrites the field to the contact
        value and says so; an already-overlapping start
        refuses and blocks OK until the parts are apart.
        No-op exactly when enforcement is off."""
        self._contact_note = None
        if self._assembly is None or self._joint is None \
                or not self._drive_enabled() \
                or not self._drive_captured \
                or self._refs["ref1"] is None \
                or self._refs["ref2"] is None:
            return
        if not contact_sets_enabled(self._assembly):
            self._contact_values = self._drive_values()
            return
        if self._contact_bound_drive():
            self._contact_note = (
                "Contact sets are on, but this position "
                "is bound to a parameter, so it is not "
                "clamped -- the parameter owns the "
                "position.")
            self._contact_values = self._drive_values()
            return
        target = self._drive_values()
        start = self._contact_values
        if not start or set(start) != set(target):
            start = target
        result = contact_clamp(
            self._assembly, self._pose_drive_values,
            start, target,
            max_samples=CONTACT_MAX_SAMPLES_DRIVE)
        accepted = result["values"]
        self._set_drive_values_quiet(accepted)
        self._contact_values = dict(accepted)
        if result["refusal"]:
            self._contact_note = result["refusal"]
            self._solve_blocking = True
            self._solve_text = result["refusal"]
        elif result["stopped"]:
            set_name, label_a, label_b = result["pair"]
            self._contact_note = (
                "Stopped at contact: %s met %s in %s -- "
                "%s instead of %s."
                % (label_a, label_b, set_name,
                   self._contact_values_text(accepted),
                   self._contact_values_text(target)))
            # Re-read the solve outcome at the clamped
            # pose, so the readout names the stopped
            # position, not the typed one.
            rc = getattr(self, "_contact_solve_rc", None)
            if rc is not None:
                self._solve_rc = rc
                self._solve_blocking, self._solve_text = \
                    self._classify_solve(rc)
            self._solve_text = (
                (self._solve_text + " " if self._solve_text
                 else "") + self._contact_note)
        else:
            self._contact_note = (
                "Contact sets on: no contact on this "
                "move.")

    def _field_error(self):
        if self._joint_type() in JOINT_COUPLING_TYPES:
            try:
                ratio = parse_coupling_ratio(
                    self.ratio_edit.text(), self._joint_type())
                coupling_values(self._joint_type(), ratio,
                                self.distance2_spin.value())
            except AssemblyToolsError as exc:
                return str(exc)
        for kind in ("length", "angle"):
            min_check, min_spin = self._limit_widgets[
                kind + "_min"]
            max_check, max_spin = self._limit_widgets[
                kind + "_max"]
            if min_check.isChecked() and max_check.isChecked() \
                    and min_spin.value() > max_spin.value():
                return ("%s min (%g) is above %s max (%g) -- "
                        "fix the limits; OK stays greyed."
                        % (kind.title(), min_spin.value(),
                           kind, max_spin.value()))
        drive_error = self._drive_error()
        if drive_error:
            return drive_error
        if getattr(self, "_binding_error", None):
            return self._binding_error
        return None

    def _validation(self):
        messages = []
        if self._assembly is None:
            messages.append(
                "No assembly in this document -- create or "
                "activate one with Assembly tools, then open "
                "Joint again.")
            return messages, ""
        ref1, ref2 = self._refs["ref1"], self._refs["ref2"]
        if ref1 is None:
            messages.append(
                "Select the first reference in the canvas.")
        if ref2 is None:
            messages.append(
                "Select the second reference, on a different "
                "component.")
        if ref1 is not None and ref2 is not None:
            for ref, other in ((ref1, ref2), (ref2, ref1)):
                problem = validate_joint_reference(
                    self._assembly, ref, other)
                if problem:
                    messages.append(problem)
                    break
            if not messages:
                problem = validate_joint_pair(
                    self._joint_type(), ref1, ref2)
                if problem:
                    messages.append(problem)
        field_error = self._field_error()
        if field_error:
            messages.append(field_error)
        if self._preview_error:
            messages.append(self._preview_error)
        elif self._solve_blocking and self._solve_text:
            messages.append(self._solve_text)
        summary = ""
        if ref1 is not None and ref2 is not None \
                and not messages:
            summary = self._solve_text or (
                "OK %s the %s joint between %s and %s."
                % ("updates" if getattr(
                       self, "_edit_joint", None) is not None
                   else "creates", self._joint_type(),
                   joint_reference_label(ref1),
                   joint_reference_label(ref2)))
            if self._drive_enabled():
                parts = []
                if self._joint_type() in \
                        JOINT_DRIVE_ANGLE_TYPES:
                    parts.append("angle %g deg"
                                 % self.drive_angle_spin
                                 .value())
                if self._joint_type() in \
                        JOINT_DRIVE_LENGTH_TYPES:
                    parts.append("length %g mm"
                                 % self.drive_length_spin
                                 .value())
                summary += (" Driven by number: %s."
                            % ", ".join(parts))
                coupled = [o for o in joint_group_objects(
                    self._assembly)
                    if getattr(o, "JointType", None)
                    in JOINT_COUPLING_TYPES
                    and o is not self._joint]
                if coupled:
                    summary += (
                        " Driving this joint also moves "
                        "coupled parts through %s."
                        % ", ".join(
                            "%s (%s)" % (o.Label,
                                         o.JointType)
                            for o in coupled))
            hints = self._binding_hints()
            if hints:
                summary += " " + "; ".join(hints) + "."
        return messages, summary

    def _is_valid(self):
        return not self._validation()[0]

    def _render_status(self):
        messages, summary = self._validation()
        if self._refusal:
            text = self._refusal
            if messages:
                text += " " + " ".join(messages)
        else:
            text = " ".join(messages + ([summary]
                                         if summary else []))
        return ([text] if text else [], None,
                [self._update_ok_button])

    # -- refresh --------------------------------------------------------
    def _refresh_all(self):
        if not hasattr(self, "asbuilt_note"):
            # Form still building: a spin setValue in
            # _build_form fires its handler before the later
            # rows exist.  The init's final _refresh_all
            # does the real refresh once the form is whole.
            return
        joint_type = self._joint_type()
        has_assembly = self._assembly is not None
        self.assembly_combo.setEnabled(
            self.assembly_combo.count() > 1
            and getattr(self, "_edit_joint", None) is None)
        self.type_combo.setEnabled(has_assembly)
        for name, title in (("ref1", "First reference"),
                            ("ref2", "Second reference")):
            label = getattr(self, name + "_label")
            label.setText("%s: %s" % (
                title,
                joint_reference_label(self._refs[name])))
            btn = getattr(self, name + "_btn")
            btn.setEnabled(has_assembly)
            btn.setChecked(
                self._current_pick_row == name and has_assembly)
            getattr(self, name + "_clear").setEnabled(
                has_assembly and self._refs[name] is not None)
        asbuilt = self._asbuilt()
        self.flip_btn.setEnabled(
            has_assembly and not asbuilt
            and joint_type in JOINT_FLIP_TYPES
            and self._refs["ref1"] is not None
            and self._refs["ref2"] is not None)
        self.flip_btn.setChecked(self._flipped)
        self.offset_spin.setEnabled(
            has_assembly and not asbuilt
            and joint_type in JOINT_OFFSET_TYPES)
        self.rotation_spin.setEnabled(
            has_assembly and not asbuilt
            and joint_type in JOINT_ROTATION_TYPES)
        distance_labels = {
            "Distance": "Distance", "Gears": "Radius 1",
            "Belt": "Radius 1", "RackPinion": "Pitch radius",
            "Screw": "Thread pitch"}
        show_distance = joint_type in JOINT_DISTANCE_TYPES
        self.distance_label.setText(
            distance_labels.get(joint_type, "Distance"))
        self.distance_label.setVisible(show_distance)
        self.distance_spin.setVisible(show_distance)
        self.distance_spin.setEnabled(
            has_assembly and show_distance and not asbuilt)
        show_distance2 = joint_type in JOINT_DISTANCE2_TYPES
        self.distance2_label.setVisible(show_distance2)
        self.distance2_spin.setVisible(show_distance2)
        self.distance2_spin.setEnabled(
            has_assembly and show_distance2)
        show_angle = joint_type in JOINT_ANGLE_TYPES
        self.angle_label.setVisible(show_angle)
        self.angle_spin.setVisible(show_angle)
        self.angle_spin.setEnabled(
            has_assembly and show_angle and not asbuilt)
        show_ratio = joint_type in JOINT_COUPLING_TYPES
        self.ratio_label.setVisible(show_ratio)
        self.ratio_edit.setVisible(show_ratio)
        self.ratio_edit.setEnabled(has_assembly and show_ratio)
        self.ratio_note.setVisible(show_ratio)
        if show_ratio:
            self.ratio_note.setText(
                "Ratio writes through to the radii/pitch "
                "above (stated, never hidden). "
                + ("Gears counter-rotate; Belt turns the same "
                   "way. The follower turns ratio x the "
                   "driver."
                   if joint_type in JOINT_DISTANCE2_TYPES
                   else "Millimetres of follower travel per "
                        "driver revolution."))
        self.limits_group.setVisible(
            joint_type in JOINT_LENGTH_LIMIT_TYPES
            or joint_type in JOINT_ANGLE_LIMIT_TYPES)
        for key, (check, spin) in self._limit_widgets.items():
            applicable = (
                joint_type in JOINT_LENGTH_LIMIT_TYPES
                if key.startswith("length")
                else joint_type in JOINT_ANGLE_LIMIT_TYPES)
            check.setEnabled(has_assembly and applicable)
            spin.setEnabled(has_assembly and applicable
                            and check.isChecked())
        eligible = joint_type in JOINT_ASBUILT_TYPES
        self.asbuilt_check.setEnabled(has_assembly and eligible)
        if eligible:
            self.asbuilt_note.setText(
                "As-built constrains the parts at their current "
                "pose -- nothing moves when the second reference "
                "is picked. Offset, rotation, flip and "
                "distance/angle fields are off in this mode; "
                "the current pose is recorded in the joint "
                "offset. Limits still apply.")
        else:
            self.asbuilt_note.setText(
                "As-built is not available for %s joints: they "
                "must solve to their contact or ratio geometry, "
                "so the parts move to match." % joint_type)
        self._refresh_drive(has_assembly, joint_type)
        self._refresh_binding_displays()
        self.suppressed_check.setEnabled(has_assembly)
        self._refresh_status()
        self._update_ok_button()

    # -- ASM-5 drive / binding / canvas input / drag ------------------
    def _refresh_drive(self, has_assembly, joint_type):
        if not hasattr(self, "drive_check"):
            return
        reason = drive_ineligible_reason(joint_type)
        eligible = reason is None
        blocked = None
        if eligible and self._asbuilt():
            blocked = ("Drive by number is off while "
                       "As-built is on: as-built records the "
                       "current pose in the joint offset. "
                       "Uncheck As-built to drive by number.")
        elif eligible and self._suppressed():
            blocked = ("Drive by number is off while the "
                       "joint is Suppressed: a suppressed "
                       "joint does not constrain anything. "
                       "Uncheck Suppressed to drive by "
                       "number.")
        can_drive = bool(has_assembly and eligible
                         and not blocked)
        self.drive_check.setEnabled(can_drive)
        show_angle = joint_type in JOINT_DRIVE_ANGLE_TYPES
        show_length = joint_type in JOINT_DRIVE_LENGTH_TYPES
        self.drive_angle_label.setVisible(show_angle)
        self.drive_angle_spin.setVisible(show_angle)
        self._binding_fields["drive_angle"]["edit"] \
            .setVisible(show_angle)
        self.drive_length_label.setVisible(show_length)
        self.drive_length_spin.setVisible(show_length)
        self._binding_fields["drive_length"]["edit"] \
            .setVisible(show_length)
        drive_on = can_drive and self.drive_check.isChecked()
        self.drive_angle_spin.setEnabled(drive_on)
        self.drive_length_spin.setEnabled(drive_on)
        self.drive_canvas_btn.setEnabled(
            drive_on and self._refs["ref1"] is not None
            and self._refs["ref2"] is not None)
        self.drag_btn.setEnabled(
            has_assembly and eligible and not blocked
            and self._refs["ref1"] is not None
            and self._refs["ref2"] is not None)
        self.drag_btn.setChecked(self._drag_mode)
        if not eligible:
            note = reason
        elif blocked:
            note = blocked
        elif self._drag_mode:
            note = ("Dragging: drag the moving component in "
                    "the canvas along the joint; the "
                    "position number follows live. Click "
                    "Drag component again to finish.")
        elif drive_on:
            bits = []
            if show_angle:
                bits.append("angle %g deg"
                             % self.drive_angle_spin.value())
            if show_length:
                bits.append("length %g mm"
                             % self.drive_length_spin.value())
            note = ("Driven by number: %s. The solver holds "
                    "the part there; type a new number, use "
                    "Type position in canvas, bind =name, "
                    "or drag the component."
                    % ", ".join(bits))
        else:
            note = ("Check Drive position by number to hold "
                    "this joint at a typed angle/length. "
                    "Enabling captures the current pose "
                    "first, so nothing jumps. Drag component "
                    "moves it by hand with the number "
                    "following live.")
        if getattr(self, "_contact_note", None) and \
                (drive_on or self._drag_mode):
            note = note + " " + self._contact_note
        self.drive_note.setText(note)

    # F7 binding (the one parameter engine, R-16)
    def _bind_joint(self, desc, text):
        path = desc["path"]
        return _Parameters.bind_to_expression(
            self._joint, path, text, desc["unit"],
            read_value=lambda: _Parameters.property_path_value(
                self._joint, path),
            write_value=lambda value:
                _Parameters.set_property_path_value(
                    self._joint, path, value),
            subject=desc["label"])

    def _unbind_joint(self, desc):
        path = desc["path"]
        return _Parameters.unbind(
            self._joint, path,
            read_value=lambda: _Parameters.property_path_value(
                self._joint, path),
            write_value=lambda value:
                _Parameters.set_property_path_value(
                    self._joint, path, value),
            subject=desc["label"])

    def _field_binding(self, key):
        desc = self._binding_fields.get(key)
        if desc is None or self._joint is None:
            return None
        try:
            return _Parameters.bound_expression(
                self._joint, desc["path"])
        except Exception:
            return None

    def _field_binding_display(self, key):
        expr = self._field_binding(key)
        if not expr:
            return ""
        try:
            disp = _Parameters.display_expression(expr, self.doc)
        except Exception:
            disp = str(expr)
        return "=" + disp

    def _binding_hints(self):
        hints = []
        for key, desc in self._binding_fields.items():
            disp = self._field_binding_display(key)
            if disp:
                hints.append("%s bound to %s"
                             % (desc["label"], disp))
        return hints

    def _refresh_binding_displays(self):
        if not hasattr(self, "drive_check"):
            return
        for key, desc in list(self._binding_fields.items()):
            spin, edit = desc["spin"], desc["edit"]
            bound = self._field_binding(key)
            display = (self._field_binding_display(key)
                       if bound else "")
            if not edit.hasFocus():
                edit.blockSignals(True)
                try:
                    edit.setText(display)
                finally:
                    edit.blockSignals(False)
            edit.setEnabled(spin.isEnabled())
            spin.setReadOnly(bool(bound))
            try:
                spin.setButtonSymbols(
                    QtWidgets.QAbstractSpinBox.NoButtons
                    if bound else
                    QtWidgets.QAbstractSpinBox.UpDownArrows)
            except Exception:
                pass
            if bound and self._joint is not None:
                # Show the evaluated value the engine owns.
                try:
                    value = self._joint
                    for part in desc["path"].split("."):
                        value = getattr(value, part)
                    value = float(getattr(value, "Value",
                                          value))
                    if abs(spin.value() - value) > 1e-9:
                        self._set_spin_quiet(spin, value)
                except Exception:
                    pass

    def _on_binding_edit_finished(self, key):
        if getattr(self, "_closed", True) \
                or self._joint is None:
            return
        desc = self._binding_fields.get(key)
        if desc is None:
            return
        text = desc["edit"].text().strip()
        if text == self._field_binding_display(key):
            return
        self._binding_error = None
        self._refusal = None
        try:
            if text == "":
                self._unbind_joint(desc)
            elif text.startswith("=") or any(
                    ch.isalpha() or ch == "_"
                    for ch in text):
                self._bind_joint(desc, text)
                # A bound drive field is a driven value:
                # capture is the binding's value now.
                if key in ("drive_angle", "drive_length"):
                    self._drive_captured = True
            else:
                value = float(text)
                if not (desc["spin"].minimum() <= value
                        <= desc["spin"].maximum()):
                    raise ValueError(
                        "%s must be between %g and %g -- %s "
                        "is outside; nothing was written."
                        % (desc["label"],
                           desc["spin"].minimum(),
                           desc["spin"].maximum(), text))
                self._unbind_joint(desc)
                self._set_spin_quiet(desc["spin"], value)
        except Exception as exc:
            # Loud refusal, nothing silently written (the
            # engine restores any old binding itself).
            self._binding_error = (
                "Could not bind %s: %s Nothing was written."
                % (desc["label"], exc))
            desc["edit"].setStyleSheet(
                "QLineEdit { border: 1px solid red; }")
            self._refresh_all()
            return
        desc["edit"].setStyleSheet("")
        self._sync_preview()
        self._refresh_all()

    def _on_drive_toggled(self, checked):
        if getattr(self, "_closed", True):
            return
        self._refusal = None
        if checked:
            # Capture-current-pose on enable: with both
            # references picked the measured pose seeds the
            # fields; otherwise capture defers to the first
            # sync with both references (see _sync_preview).
            if self._refs["ref1"] is not None \
                    and self._refs["ref2"] is not None:
                self._capture_drive()
            else:
                self._drive_captured = False
        self._sync_preview()
        self._refresh_all()

    # F6 in-canvas numeric input (shared overlay)
    def _incanvas_tools(self):
        try:
            import ModernDisplaySketch as Sketch
            return (Sketch.DimensionValueBox,
                    Sketch._to_gl_local, Sketch._gl_widget,
                    Sketch.parse_dimension_value,
                    Sketch.parse_angle_value,
                    Sketch.expression_is_shaped)
        except Exception:
            return None

    def _show_drive_incanvas(self):
        """Show the shared in-canvas input for the driven
        position at the last pick point.  True when showing;
        False falls back to the panel spinbox."""
        if not self._drive_enabled():
            return False
        tools = self._incanvas_tools()
        if tools is None or Gui is None:
            return False
        _Box, to_gl, gl_widget, _pdv, _pav, _expr = tools
        try:
            gl = gl_widget()
        except Exception:
            gl = None
        if gl is None:
            return False
        fields = []
        if self._joint_type() in JOINT_DRIVE_ANGLE_TYPES:
            fields.append(("drive_angle", "Angle",
                           self.drive_angle_spin.value(),
                           "deg", True))
        if self._joint_type() in JOINT_DRIVE_LENGTH_TYPES:
            fields.append(("drive_length", "Length",
                           self.drive_length_spin.value(),
                           "mm", not fields))
        if not fields:
            return False
        box = self._incanvas_box
        if box is None:
            try:
                box = _Box(gl)
                self._incanvas_box = box
            except Exception:
                return False
        anchor = None
        if self._last_pick_pnt is not None:
            try:
                anchor = to_gl(App.Vector(
                    self._last_pick_pnt))
            except Exception:
                anchor = None
        if anchor is None:
            anchor = QtCore.QPoint(gl.width() // 2,
                                   gl.height() // 2)
        box.on_commit = self._drive_incanvas_commit
        box.on_cancel = self._hide_incanvas_input
        try:
            box.show_for(
                fields, "Drive joint by number",
                "Type the position, Enter to commit, Esc "
                "to cancel. =name binds a parameter.",
                anchor, "dimension")
        except Exception:
            return False
        # Bound fields show their expression, not a number.
        for key, _label, _value, _unit, _focus in fields:
            disp = self._field_binding_display(key)
            if disp:
                try:
                    _lab, edit = box._fields[key]
                    edit.setText(disp)
                    edit.selectAll()
                    box.set_hint("%s bound to %s"
                                 % (self._binding_fields
                                    [key]["label"], disp))
                except Exception:
                    pass
        return True

    def _hide_incanvas_input(self):
        box = getattr(self, "_incanvas_box", None)
        if box is None:
            return
        try:
            box.on_commit = None
            box.on_cancel = None
            box.hide()
        except Exception:
            pass

    def _drive_incanvas_refuse(self, message):
        self._refusal = message
        box = self._incanvas_box
        if box is not None:
            try:
                for key in box._fields:
                    box._mark_valid(key, False)
                box.set_hint(message)
            except Exception:
                pass
        self._refresh_all()

    def _drive_incanvas_commit(self, values):
        box = self._incanvas_box
        raw = {}
        try:
            raw = box.read_typed_raw() if box else {}
        except Exception:
            raw = {}
        tools = self._incanvas_tools()
        shaped_fn = _Parameters.expression_is_shaped
        # Expression-shaped text binds (F7), never a static.
        for key, text in (raw or {}).items():
            shaped = False
            try:
                shaped = bool(shaped_fn(text)) \
                    if shaped_fn else \
                    str(text).strip().startswith("=")
            except Exception:
                shaped = str(text).strip().startswith("=")
            if shaped:
                desc = self._binding_fields[key]
                desc["edit"].setText(
                    text if str(text).strip()
                    .startswith("=") else "=" + str(text))
                self._on_binding_edit_finished(key)
                if self._binding_error:
                    self._drive_incanvas_refuse(
                        self._binding_error)
                    return
                self._hide_incanvas_input()
                return
        # Plain numbers: parse exact, refuse outside the
        # spin range or the enabled limits, write nothing
        # on refusal and keep the overlay open to fix it.
        pending = {}
        for key, text in (raw or {}).items():
            desc = self._binding_fields[key]
            parse = tools[4] if desc["unit"] == "deg" \
                else tools[3]
            value = parse(text) if parse else None
            if value is None:
                self._drive_incanvas_refuse(
                    "%r is not a plain number -- type the "
                    "%s as a number, or =name to bind a "
                    "parameter. Nothing was written."
                    % (text, desc["label"]))
                return
            spin = desc["spin"]
            if not (spin.minimum() <= value
                    <= spin.maximum()):
                self._drive_incanvas_refuse(
                    "%s must be between %g and %g -- %g is "
                    "outside. Nothing was written."
                    % (desc["label"], spin.minimum(),
                       spin.maximum(), value))
                return
            pending[key] = float(value)
        if not pending:
            self._hide_incanvas_input()
            return
        old = {}
        for key, value in pending.items():
            spin = self._binding_fields[key]["spin"]
            old[key] = spin.value()
            self._set_spin_quiet(spin, value)
        error = self._drive_error()
        if error:
            for key, value in old.items():
                self._set_spin_quiet(
                    self._binding_fields[key]["spin"], value)
            self._drive_incanvas_refuse(error)
            return
        self._drive_captured = True
        self._refusal = None
        # A plain number over a bound field unbinds first.
        # R-16: a failed unbind refuses -- writing the number
        # over a live binding would snap back on recompute.
        for key in pending:
            if self._field_binding(key):
                try:
                    self._unbind_joint(self._binding_fields[key])
                except Exception as exc:
                    self._drive_incanvas_refuse(
                        "Could not unbind %s: %s Nothing was "
                        "written."
                        % (self._binding_fields[key]["label"],
                           exc))
                    return
        self._hide_incanvas_input()
        self._sync_preview()
        self._refresh_all()

    # Drag-component affordance (own GL event filter: stock
    # drag needs preselection, which the panel suspends)
    def _on_drag_toggled(self, _checked=False):
        if getattr(self, "_closed", True):
            return
        self._set_drag_mode(not self._drag_mode)

    def _set_drag_mode(self, enabled):
        self._drag_mode = bool(enabled)
        self._drag_state = None
        self._refusal = None
        # Application-level filter: the assembly viewer's
        # own handling consumes the canvas press before a
        # GL-widget filter ever sees it (probe-verified);
        # qApp filters run first.  _drag_event ignores
        # events not aimed at the GL widget.
        app = QtWidgets.QApplication.instance()
        if app is not None:
            try:
                if self._drag_mode:
                    app.installEventFilter(
                        self._drag_filter_obj())
                else:
                    app.removeEventFilter(
                        self._drag_filter_obj())
            except Exception:
                pass
        if not self._drag_mode:
            self._finish_drag()
        self._refresh_all()

    def _drag_filter_obj(self):
        filt = getattr(self, "_drag_filter", None)
        if filt is None:
            filt = _JointDragFilter(self)
            self._drag_filter = filt
        return filt

    def _drag_gl_widget(self):
        tools = self._incanvas_tools()
        if tools is None:
            return None
        try:
            return tools[2]()
        except Exception:
            return None

    def _finish_drag(self):
        """Drag end: capture the dragged pose into the drive
        fields and the placement snapshot.  With drive on,
        sync re-asserts exactly that pose; with drive off
        the pose is left standing (a sync would pre-solve
        it back to matched) and OK commits it as dragged."""
        if self._joint is None:
            return
        angle, length = measured_drive_values(self._joint)
        if angle is not None:
            if self._joint_type() in \
                    JOINT_DRIVE_ANGLE_TYPES:
                self._set_spin_quiet(
                    self.drive_angle_spin, angle)
            if self._joint_type() in \
                    JOINT_DRIVE_LENGTH_TYPES:
                self._set_spin_quiet(
                    self.drive_length_spin, length)
            self._drive_captured = True
        self._snapshot_placements()
        if self._drive_enabled():
            self._sync_preview()
        elif self._assembly is not None:
            # The drag posed through EnablePosition; with
            # drive off the joint must not keep holding
            # the number -- the pose stands on its own.
            try:
                if self._joint.EnablePosition:
                    self._joint.EnablePosition = False
            except Exception:
                pass
            try:
                self._solve_rc = self._assembly.solve()
                self._solve_blocking, self._solve_text = \
                    self._classify_solve(self._solve_rc)
            except Exception:
                pass

    def _drag_axis(self):
        """(pivot, axis) of the joint in global space."""
        _JointObject, UtilsAssembly = \
            _stock_joint_helpers()
        plc = UtilsAssembly.getJcsGlobalPlc(
            self._joint.Placement1, self._joint.Reference1)
        axis = plc.Rotation.multVec(App.Vector(0, 0, 1))
        axis.normalize()
        return plc.Base, axis

    def _drag_ray(self, qt_pos):
        """Cursor ray (origin, direction) for a GL-local Qt
        point.  Coin pixel y is bottom-origin: flip against
        the GL height (the portrait-viewport lesson -- an
        unflipped y drags mirrored)."""
        view = self._view
        gl = self._drag_gl_widget()
        if view is None or gl is None:
            return None
        coin = (int(qt_pos.x()),
                int(gl.height() - qt_pos.y()))
        try:
            p1, p2 = view.projectPointToLine(coin)
        except Exception:
            return None
        direction = p2.sub(p1)
        if direction.Length < 1e-12:
            return None
        direction.normalize()
        return p1, direction

    def _drag_plane_point(self, qt_pos, pivot, axis):
        ray = self._drag_ray(qt_pos)
        if ray is None:
            return None
        origin, direction = ray
        denom = direction.dot(axis)
        if abs(denom) < 0.05:
            return None
        t = pivot.sub(origin).dot(axis) / denom
        return origin.add(direction.multiply(t))

    def _drag_axis_param(self, qt_pos, pivot, axis):
        """Closest-point parameter of the cursor ray on the
        joint axis line (mm along the axis from pivot)."""
        ray = self._drag_ray(qt_pos)
        if ray is None:
            return None
        origin, direction = ray
        w0 = origin.sub(pivot)
        b = direction.dot(axis)
        d = direction.dot(w0)
        e = axis.dot(w0)
        denom = 1.0 - b * b
        if abs(denom) < 1e-6:
            return None
        return (e - b * d) / denom

    def _drag_event(self, watched, event):
        if not self._drag_mode or self._closed:
            return False
        try:
            etype = event.type()
        except Exception:
            return False
        if etype not in (QtCore.QEvent.MouseButtonPress,
                         QtCore.QEvent.MouseMove,
                         QtCore.QEvent.MouseButtonRelease):
            return False
        gl = getattr(self, "_drag_gl", None)
        if gl is None:
            gl = self._drag_gl_widget()
            self._drag_gl = gl
        if gl is not None and watched is not gl:
            return False
        press = QtCore.QEvent.MouseButtonPress
        move = QtCore.QEvent.MouseMove
        release = QtCore.QEvent.MouseButtonRelease
        if etype == press and event.button() == \
                QtCore.Qt.LeftButton:
            return self._drag_press(event)
        if etype == move and self._drag_state is not None:
            return self._drag_move(event)
        if etype == release and event.button() == \
                QtCore.Qt.LeftButton \
                and self._drag_state is not None:
            self._drag_state = None
            self._finish_drag()
            self._refresh_all()
            return True
        return False

    def _drag_press(self, event):
        if self._joint is None or self._assembly is None \
                or self._refs["ref1"] is None \
                or self._refs["ref2"] is None:
            return False
        # Only a press on a joint component starts a drag;
        # other presses keep their normal canvas meaning.
        hit = None
        try:
            # getObjectInfo takes GL-local Qt coords
            # (probe-verified; getCursorPos is Coin coords
            # and would mirror the hit test).
            info = self._view.getObjectInfo(
                (int(event.pos().x()),
                 int(event.pos().y())))
            if info:
                hit = info.get("Object")
        except Exception:
            hit = None
        names = {self._refs["ref1"][0].Name,
                 self._refs["ref2"][0].Name}
        if hit is not None and hit not in names:
            self._refusal = (
                "Drag: press on %s or %s to drag the joint; "
                "that press was on %s."
                % (self._refs["ref1"][0].Label,
                   self._refs["ref2"][0].Label, hit))
            self._refresh_all()
            return True
        for key in ("drive_angle", "drive_length"):
            disp = self._field_binding_display(key)
            if disp:
                self._refusal = (
                    "Drag: the %s is bound to %s, so the "
                    "parameter owns the position -- change "
                    "the parameter, or clear the binding "
                    "to drag."
                    % (self._binding_fields[key]["label"],
                       disp))
                self._refresh_all()
                return True
        try:
            pivot, axis = self._drag_axis()
        except Exception:
            return False
        angle, length = measured_drive_values(self._joint)
        if angle is None:
            return False
        if contact_sets_enabled(self._assembly):
            # Already overlapping: refuse the drag before
            # it starts, pose untouched (never a silent
            # teleport out of overlap).
            joint_names = set()
            for ref in (self._refs["ref1"],
                        self._refs["ref2"]):
                comp, _sub = component_from_pick(
                    self._assembly, ref[0],
                    ref[1][0] if len(ref) > 1 and ref[1]
                    else "")
                if comp is not None:
                    joint_names.add(comp.Name)
            for set_name, comp_a, comp_b, _vol in \
                    contact_overlaps(self._assembly):
                if joint_names and not (
                        comp_a.Name in joint_names
                        or comp_b.Name in joint_names):
                    continue
                self._refusal = (
                    "Drag refused: %s already overlaps %s "
                    "in %s. Move the parts apart with "
                    "Enable Contact Sets off (or undo), "
                    "then turn it back on."
                    % (comp_a.Label, comp_b.Label,
                       set_name))
                self._refresh_all()
                return True
        contact_start = {}
        if self._joint_type() in JOINT_DRIVE_ANGLE_TYPES:
            contact_start["angle"] = angle
        if self._joint_type() in JOINT_DRIVE_LENGTH_TYPES:
            contact_start["length"] = length
        state = {"pivot": pivot, "axis": axis,
                 "angle0": angle, "length0": length,
                 "plane0": None, "param0": None,
                 "basis": None,
                 "contact": contact_start}
        if self._joint_type() in JOINT_DRIVE_ANGLE_TYPES:
            point = self._drag_plane_point(
                event.pos(), pivot, axis)
            if point is None:
                self._refusal = (
                    "Drag: the joint axis points at the "
                    "camera, so an angle drag cannot be "
                    "read here -- orbit the view or type "
                    "the angle.")
                self._refresh_all()
                return True
            rel = point.sub(pivot)
            if rel.Length < 1e-6:
                return True
            u = rel.multiply(1.0 / rel.Length)
            state["plane0"] = point
            state["basis"] = (u, axis.cross(u))
        if self._joint_type() in JOINT_DRIVE_LENGTH_TYPES:
            param = self._drag_axis_param(
                event.pos(), pivot, axis)
            if param is None:
                return True
            state["param0"] = param
        self._drag_state = state
        self._refusal = None
        return True

    def _drag_move(self, event):
        state = self._drag_state
        pivot, axis = state["pivot"], state["axis"]
        import math
        angle = state["angle0"]
        length = state["length0"]
        if state["basis"] is not None:
            point = self._drag_plane_point(
                event.pos(), pivot, axis)
            if point is None:
                return True
            rel = point.sub(pivot)
            u, v = state["basis"]
            delta = math.degrees(math.atan2(
                rel.dot(v), rel.dot(u)))
            angle = state["angle0"] + delta
        if state["param0"] is not None:
            param = self._drag_axis_param(
                event.pos(), pivot, axis)
            if param is None:
                return True
            length = state["length0"] + (
                param - state["param0"])
        # Limits stop the drag at the stated bound, with
        # the note saying so -- never a silent clamp.
        note = None
        for kind, value, unit in (
                ("angle", angle, "deg"),
                ("length", length, "mm")):
            min_check, min_spin = self._limit_widgets[
                kind + "_min"]
            max_check, max_spin = self._limit_widgets[
                kind + "_max"]
            if min_check.isChecked() \
                    and value < min_spin.value():
                value = min_spin.value()
                note = ("Dragging: at the %s min limit "
                        "%g %s." % (kind, value, unit))
            if max_check.isChecked() \
                    and value > max_spin.value():
                value = max_spin.value()
                note = ("Dragging: at the %s max limit "
                        "%g %s." % (kind, value, unit))
            if kind == "angle":
                angle = value
            else:
                length = value
        target = {}
        if self._joint_type() in JOINT_DRIVE_ANGLE_TYPES:
            target["angle"] = angle
        if self._joint_type() in JOINT_DRIVE_LENGTH_TYPES:
            target["length"] = length
        self._drive_captured = True
        self._dragged_pose = True
        # Pose live through the driven mechanism itself, so
        # coupled/downstream parts follow the same way a
        # typed number moves them.  With contact sets on,
        # the shared clamp stops the drag at contact.
        contact_note = None
        try:
            if contact_sets_enabled(self._assembly):
                result = contact_clamp(
                    self._assembly,
                    self._pose_drive_values,
                    state["contact"], target,
                    max_samples=CONTACT_MAX_SAMPLES_DRAG)
                accepted = result["values"]
                state["contact"] = dict(accepted)
                self._contact_values = dict(accepted)
                if result["refusal"]:
                    contact_note = result["refusal"]
                    self._contact_note = contact_note
                elif result["stopped"]:
                    set_name, label_a, label_b = \
                        result["pair"]
                    contact_note = (
                        "Dragging: stopped at contact -- "
                        "%s met %s in %s at %s. Release "
                        "to keep this pose, or drag back."
                        % (label_a, label_b, set_name,
                           self._contact_values_text(
                               accepted)))
                    self._contact_note = contact_note
                else:
                    self._contact_note = None
                angle = accepted.get("angle", angle)
                length = accepted.get("length", length)
            else:
                self._pose_drive_values(target)
                state["contact"] = dict(target)
                self._contact_values = dict(target)
        except Exception as exc:
            self._refusal = ("Drag could not pose the "
                             "joint (%s)." % exc)
        self._set_drive_values_quiet(
            {"angle": angle, "length": length}
            if self._joint_type()
            in JOINT_DRIVE_ANGLE_TYPES
            and self._joint_type()
            in JOINT_DRIVE_LENGTH_TYPES else
            {"angle": angle}
            if self._joint_type()
            in JOINT_DRIVE_ANGLE_TYPES else
            {"length": length})
        measured_angle, measured_length = \
            measured_drive_values(self._joint)
        bits = []
        if self._joint_type() in JOINT_DRIVE_ANGLE_TYPES \
                and measured_angle is not None:
            bits.append("angle %g deg" % measured_angle)
        if self._joint_type() in JOINT_DRIVE_LENGTH_TYPES \
                and measured_length is not None:
            bits.append("length %g mm" % measured_length)
        self.drive_note.setText(
            contact_note or note or (
                "Dragging: %s -- the number follows "
                "live; release to keep this pose."
                % ", ".join(bits)))
        return True


    # -- widget handlers --------------------------------------------------
    def _on_assembly_changed(self, _index):
        if getattr(self, "_edit_joint", None) is not None:
            return
        name = self.assembly_combo.currentData()
        assembly = self.doc.getObject(name) if name else None
        if assembly is self._assembly:
            return
        self._hide_hover_preview()
        self._delete_preview_joint()
        self._restore_snapshot()
        self._set_assembly(assembly)
        self._refusal = None
        self._sync_preview()
        self._refresh_all()

    def _set_spin_quiet(self, spin, value):
        spin.blockSignals(True)
        try:
            spin.setValue(value)
        finally:
            spin.blockSignals(False)

    def _set_ratio_text_quiet(self, text):
        self.ratio_edit.blockSignals(True)
        try:
            self.ratio_edit.setText(text)
        finally:
            self.ratio_edit.blockSignals(False)

    def _on_type_changed(self):
        joint_type = self._joint_type()
        previous = self._last_joint_type
        self._last_joint_type = joint_type
        if joint_type not in JOINT_FLIP_TYPES:
            self._flipped = False
        if joint_type not in JOINT_DRIVE_TYPES \
                and self.drive_check.isChecked():
            self.drive_check.blockSignals(True)
            self.drive_check.setChecked(False)
            self.drive_check.blockSignals(False)
        if previous not in JOINT_DRIVE_TYPES \
                and joint_type in JOINT_DRIVE_TYPES:
            # Capture-current-pose defers to the sync below.
            self._drive_captured = False
        if joint_type not in JOINT_ASBUILT_TYPES \
                and self.asbuilt_check.isChecked():
            self.asbuilt_check.blockSignals(True)
            self.asbuilt_check.setChecked(False)
            self.asbuilt_check.blockSignals(False)
        if joint_type == "Distance" \
                and self.distance_spin.value() == 0.0:
            self._set_spin_quiet(self.distance_spin, 5.0)
        if joint_type in JOINT_COUPLING_TYPES:
            rotation = JOINT_DISTANCE2_TYPES
            same_group = (
                (previous in rotation
                 and joint_type in rotation)
                or (previous in ("RackPinion", "Screw")
                    and joint_type in ("RackPinion", "Screw")))
            if not same_group:
                # Fresh coupling defaults, stated in the fields:
                # ratio 2:1 on radii 12/6, rack pitch radius
                # 10 mm, screw pitch 5 mm/rev.
                if joint_type in rotation:
                    self._set_spin_quiet(
                        self.distance_spin, 12.0)
                    self._set_spin_quiet(
                        self.distance2_spin, 6.0)
                    self._set_ratio_text_quiet("2:1")
                elif joint_type == "RackPinion":
                    self._set_spin_quiet(
                        self.distance_spin, 10.0)
                    self._set_ratio_text_quiet("62.832")
                else:
                    self._set_spin_quiet(
                        self.distance_spin, 5.0)
                    self._set_ratio_text_quiet("5")
            self._ratio_error = None
        self._refusal = None
        self._sync_preview()
        self._refresh_all()

    def _on_distance_changed(self):
        if getattr(self, "_closed", True):
            return
        self._refusal = None
        joint_type = self._joint_type()
        if joint_type in JOINT_COUPLING_TYPES:
            # Radii/pitch edited directly: restate the ratio
            # from them (the write-through runs both ways).
            import math
            first = self.distance_spin.value()
            if joint_type in JOINT_DISTANCE2_TYPES:
                second = self.distance2_spin.value()
                if first > 0.0 and second > 0.0:
                    self._set_ratio_text_quiet(
                        "%g:1" % (first / second))
            elif joint_type == "RackPinion":
                self._set_ratio_text_quiet(
                    "%g" % (2.0 * math.pi * first))
            else:
                self._set_ratio_text_quiet("%g" % first)
            self._ratio_error = None
        self._sync_preview()
        self._refresh_all()

    def _on_ratio_changed(self, text):
        if getattr(self, "_closed", True):
            return
        joint_type = self._joint_type()
        if joint_type not in JOINT_COUPLING_TYPES:
            return
        self._refusal = None
        try:
            ratio = parse_coupling_ratio(text, joint_type)
            first, second = coupling_values(
                joint_type, ratio,
                self.distance2_spin.value())
        except AssemblyToolsError as exc:
            # Refused inline; nothing is written to the joint
            # and the preview keeps its last valid values.
            self._ratio_error = str(exc)
            self._refresh_all()
            return
        self._ratio_error = None
        self._set_spin_quiet(self.distance_spin, first)
        if second is not None:
            self._set_spin_quiet(self.distance2_spin, second)
        self._sync_preview()
        self._refresh_all()

    def _on_filter_changed(self, key):
        self._pick_filter = None if key == "all" else key
        self._refusal = None
        self._refresh_all()

    def _on_flip_clicked(self, _checked=False):
        self._flipped = bool(self.flip_btn.isChecked())
        self._refusal = None
        self._sync_preview()
        self._refresh_all()

    def _on_fields_changed(self):
        if getattr(self, "_closed", True):
            return
        self._refusal = None
        self._binding_error = None
        self._sync_preview()
        self._refresh_all()

    def _on_guided_check_toggled(self, checked):
        if not checked and not getattr(self, "_closed", True):
            set_guided_joint_panel(False)

    def _on_asbuilt_toggled(self, _checked):
        if getattr(self, "_closed", True):
            return
        self._refusal = None
        self._sync_preview()
        self._refresh_all()

    def _on_suppressed_toggled(self, _checked):
        if getattr(self, "_closed", True):
            return
        self._refusal = None
        self._sync_preview()
        self._refresh_all()

    def _activate_pick_row(self, name):
        super()._activate_pick_row(name)
        self._refusal = None
        self._refresh_all()

    def _clear_ref(self, name):
        self._refs[name] = None
        self._refusal = None
        self._set_pick_row(name)
        self._sync_selection()
        self._sync_preview()
        self._refresh_all()

    # -- picking ----------------------------------------------------------
    def _component_reference(self, root, sub):
        """(component, relative_sub) for a selection root+sub, or
        (None, "") when the pick is outside the assembly.  Stock
        normalisation first; tree picks rooted at the component
        itself are the fallback."""
        _JointObject, UtilsAssembly = _stock_joint_helpers()
        comp, new_sub = UtilsAssembly.getComponentReference(
            self._assembly, root, sub or "")
        if comp is not None:
            return comp, new_sub
        descendants = _assembly_descendants(self._assembly)
        if root in descendants and not _is_joint_object(root):
            return root, sub or ""
        # A nested object (Body feature, link target): its
        # component is the direct assembly child containing it.
        for child in getattr(self._assembly, "Group", ()) or ():
            if root is child or root in _assembly_descendants(
                    child):
                return child, sub or ""
        return None, ""

    def _ref_from_pick(self, root, sub, pnt):
        comp, new_sub = self._component_reference(root, sub)
        if comp is None:
            return None, None
        ref = [comp, [new_sub]]
        kind = joint_element_kind(new_sub)
        if kind in ("face", "edge") and pnt is not None:
            _JointObject, UtilsAssembly = _stock_joint_helpers()
            try:
                point = App.Vector(pnt[0], pnt[1], pnt[2])
                vertex = UtilsAssembly.findElementClosestVertex(
                    ref, point)
                if vertex:
                    ref = UtilsAssembly.addVertexToReference(
                        ref, vertex)
            except Exception:
                pass
        if len(ref[1]) < 2:
            ref[1].append(new_sub)
        return ref, kind

    def _refuse_pick(self, text, doc_name=None, obj_name=None,
                     sub=None):
        self._refusal = text
        if Gui is not None and obj_name is not None:
            self._applying = True
            try:
                Gui.Selection.removeSelection(
                    doc_name, obj_name, sub or "")
            except Exception:
                pass
            finally:
                self._applying = False
        self._refresh_all()
        return False

    def _on_selection_pick(self, doc_name, obj_name, sub, pnt):
        if self._closed or self._applying:
            return False
        if getattr(self, "_drag_mode", False):
            # Drag mode owns canvas presses; a selection
            # change mid-drag must not re-pick a reference.
            return False
        if pnt is not None:
            self._last_pick_pnt = tuple(pnt)
        if self._assembly is None:
            return self._refuse_pick(
                "No assembly in this document -- create or "
                "activate one with Assembly tools first.",
                doc_name, obj_name, sub)
        doc = App.listDocuments().get(doc_name)
        root = doc.getObject(obj_name) if doc is not None else None
        if root is None or doc is not self.doc:
            return self._refuse_pick(
                "That pick is in another document -- pick a "
                "component in %s." % self._assembly.Label,
                doc_name, obj_name, sub)
        ref, kind = self._ref_from_pick(root, sub, pnt)
        if ref is None:
            return self._refuse_pick(
                "%s is not inside %s -- pick a component in "
                "this assembly."
                % (root.Label, self._assembly.Label),
                doc_name, obj_name, sub)
        if self._pick_filter is not None \
                and kind != self._pick_filter:
            names = {"face": "faces", "edge": "edges",
                     "vertex": "vertices",
                     "component": "whole components"}
            return self._refuse_pick(
                "Pick filter is set to %s -- that %s pick is "
                "filtered out. Switch the filter to All to "
                "pick it."
                % (names[self._pick_filter], kind),
                doc_name, obj_name, sub)
        row = self._current_pick_row or "ref1"
        other = self._refs["ref2" if row == "ref1" else "ref1"]
        problem = validate_joint_reference(
            self._assembly, ref, other)
        if problem:
            return self._refuse_pick(problem, doc_name,
                                     obj_name, sub)
        if other is not None:
            pair = ((ref, other) if row == "ref1"
                    else (other, ref))
            problem = validate_joint_pair(
                self._joint_type(), pair[0], pair[1])
            if problem:
                return self._refuse_pick(problem, doc_name,
                                         obj_name, sub)
        self._refs[row] = ref
        self._refusal = None
        if row == "ref1" and self._refs["ref2"] is None:
            self._current_pick_row = "ref2"
        self._hide_hover_preview()
        self._sync_selection()
        self._sync_preview()
        self._refresh_all()
        return True

    def _on_selection_unpick(self, doc_name, obj_name, sub):
        if self._closed or self._applying \
                or self._assembly is None:
            return
        doc = App.listDocuments().get(doc_name)
        root = doc.getObject(obj_name) if doc is not None else None
        if root is None:
            return
        comp, new_sub = self._component_reference(root, sub)
        if comp is None:
            return
        for name in ("ref1", "ref2"):
            ref = self._refs[name]
            if ref and ref[0] is comp \
                    and (ref[1][0] if ref[1] else "") == new_sub:
                self._refs[name] = None
                self._current_pick_row = name
                self._sync_preview()
                self._refresh_all()
                return

    def _sync_selection(self):
        if Gui is None:
            return
        _JointObject, UtilsAssembly = _stock_joint_helpers()
        self._applying = True
        try:
            Gui.Selection.clearSelection()
            for name in ("ref1", "ref2"):
                ref = self._refs[name]
                if ref is None:
                    continue
                sub = UtilsAssembly.addTipNameToSub(ref)
                if sub:
                    Gui.Selection.addSelection(ref[0], sub)
                else:
                    Gui.Selection.addSelection(ref[0])
        except Exception:
            pass
        finally:
            self._applying = False

    # -- hover preview ------------------------------------------------------
    def _on_mouse_move(self, _info):
        if self._closed or self._joint is None \
                or self._assembly is None:
            return
        if self._refs["ref1"] is not None \
                and self._refs["ref2"] is not None:
            self._hide_hover_preview()
            return
        if not self._presel:
            self._hide_hover_preview()
            return
        doc_name, obj_name, sub = self._presel
        doc = App.listDocuments().get(doc_name)
        root = doc.getObject(obj_name) if doc is not None else None
        if root is None or doc is not self.doc or not sub:
            self._hide_hover_preview()
            return
        point = None
        try:
            cursor = self._view.getCursorPos()
            info = self._view.getObjectInfo(cursor)
            if info:
                point = (info["x"], info["y"], info["z"])
        except Exception:
            point = None
        ref, _kind = self._ref_from_pick(root, sub, point)
        if ref is None:
            self._hide_hover_preview()
            return
        other = self._refs["ref2" if self._current_pick_row
                           == "ref1" else "ref1"]
        if validate_joint_reference(self._assembly, ref, other):
            self._hide_hover_preview()
            return
        if other is not None:
            pair = ((ref, other)
                    if self._current_pick_row == "ref1"
                    else (other, ref))
            if validate_joint_pair(self._joint_type(),
                                   pair[0], pair[1]):
                self._hide_hover_preview()
                return
        try:
            placement = self._joint.Proxy.findPlacement(
                self._joint, ref, 0)
            self._joint.ViewObject.Proxy.showPreviewJCS(
                True, placement, ref)
        except Exception:
            self._hide_hover_preview()

    # -- live solve preview ---------------------------------------------------
    def _apply_fields_to_joint(self):
        joint = self._joint
        joint_type = self._joint_type()
        offset = (_finite(self.offset_spin.value(), "Offset")
                  if joint_type in JOINT_OFFSET_TYPES else 0.0)
        rotation = (_finite(self.rotation_spin.value(),
                            "Rotation")
                    if joint_type in JOINT_ROTATION_TYPES
                    else 0.0)
        if self._field_binding("offset"):
            # The expression owns Offset2.Base.z; keep its
            # evaluated value, never overwrite it static.
            try:
                offset = float(joint.Offset2.Base.z)
            except Exception:
                pass
        joint.Offset1 = App.Placement()
        joint.Offset2 = App.Placement(
            App.Vector(0.0, 0.0, offset),
            App.Rotation(rotation, 0.0, 0.0))
        if joint_type in JOINT_ANGLE_TYPES:
            joint.Angle = _finite(self.angle_spin.value(),
                                  "Angle")
        if joint_type == "Distance":
            joint.Distance = _finite(
                self.distance_spin.value(), "Distance")
        if joint_type in JOINT_COUPLING_TYPES:
            # Only validated finite positive values are ever
            # written (ASM-0 hard dependency).
            ratio = parse_coupling_ratio(
                self.ratio_edit.text(), joint_type)
            first, second = coupling_values(
                joint_type, ratio,
                self.distance2_spin.value())
            joint.Distance = _finite(first, "Distance")
            if second is not None:
                joint.Distance2 = _finite(second, "Distance2")
            self._set_spin_quiet(self.distance_spin, first)
            if second is not None:
                self._set_spin_quiet(
                    self.distance2_spin, second)
        self._apply_limits_to_joint()
        self._apply_drive_to_joint()

    def _apply_drive_to_joint(self):
        """Write the driven position (ASM-5).  Only called
        from a sync that already passed _drive_error, so an
        outside-limits value never reaches the joint.
        Bound fields are owned by their expression."""
        joint = self._joint
        if joint is None or not hasattr(
                joint, "EnablePosition"):
            return
        if not self._drive_enabled() \
                or not self._drive_captured:
            # Not captured yet: capture-current-pose runs
            # after the connectors pre-solve in the sync,
            # then the second apply writes it.  Writing a
            # stale field first would jump the pose.
            if joint.EnablePosition:
                joint.EnablePosition = False
            return
        joint_type = self._joint_type()
        if joint_type in JOINT_DRIVE_ANGLE_TYPES \
                and not self._field_binding("drive_angle"):
            joint.PositionAngle = _finite(
                self.drive_angle_spin.value(),
                "PositionAngle")
        if joint_type in JOINT_DRIVE_LENGTH_TYPES \
                and not self._field_binding("drive_length"):
            joint.PositionLength = _finite(
                self.drive_length_spin.value(),
                "PositionLength")
        if not joint.EnablePosition:
            joint.EnablePosition = True

    def _apply_limits_to_joint(self):
        joint = self._joint
        joint_type = self._joint_type()
        field_error = None
        for kind in ("length", "angle"):
            min_check, min_spin = self._limit_widgets[
                kind + "_min"]
            max_check, max_spin = self._limit_widgets[
                kind + "_max"]
            if min_check.isChecked() \
                    and max_check.isChecked() \
                    and min_spin.value() \
                    > max_spin.value():
                field_error = "limits inverted"
        for key, prop, applicable in (
                ("length_min", "LengthMin",
                 joint_type in JOINT_LENGTH_LIMIT_TYPES),
                ("length_max", "LengthMax",
                 joint_type in JOINT_LENGTH_LIMIT_TYPES),
                ("angle_min", "AngleMin",
                 joint_type in JOINT_ANGLE_LIMIT_TYPES),
                ("angle_max", "AngleMax",
                 joint_type in JOINT_ANGLE_LIMIT_TYPES)):
            check, spin = self._limit_widgets[key]
            enabled = bool(applicable and check.isChecked()
                           and not field_error)
            setattr(joint, "Enable" + prop, enabled)
            if enabled and not self._field_binding(key):
                setattr(joint, prop,
                        _finite(spin.value(), prop))

    def _solve_readout(self):
        joint_type = self._joint_type()
        _JointObject, UtilsAssembly = _stock_joint_helpers()
        try:
            if joint_type in ("Revolute", "Cylindrical"):
                import math
                angle = math.degrees(
                    UtilsAssembly.getJointXYAngle(self._joint))
                return " Joint angle %g deg." % angle
            if joint_type == "Slider":
                return " Joint distance %g mm." % \
                    UtilsAssembly.getJointDistance(self._joint)
            if joint_type in ("Distance", "Tangent"):
                return " Joint distance %g mm." % \
                    UtilsAssembly.getJointDistance(self._joint)
            if joint_type == "Angle":
                return " Joint angle %g deg." % \
                    float(self._joint.Angle.Value)
            if joint_type in JOINT_COUPLING_TYPES:
                return " Ratio %s." % self.ratio_edit.text()
        except Exception:
            pass
        return ""

    def _classify_solve(self, rc):
        """(blocking, plain-words text) for a preview solve."""
        joint_type = self._joint_type()
        verb = ("updates" if getattr(self, "_edit_joint", None)
                is not None else "creates")
        if rc == 0:
            return False, (
                "Preview solved. OK %s the %s joint "
                "between %s and %s.%s"
                % (verb, joint_type,
                   joint_reference_label(self._refs["ref1"]),
                   joint_reference_label(self._refs["ref2"]),
                   self._solve_readout()))
        if rc == -6:
            return False, (
                "Nothing is grounded yet, so the solver cannot "
                "solve the assembly. The preview shows the "
                "joint matched up; OK %s the %s joint and "
                "you can ground a part afterwards.%s"
                % (verb, joint_type, self._solve_readout()))
        if rc == -5:
            # An ungrounded island / unrelated free part is a
            # warning, not a reason to block this joint; a
            # malformed preview joint on grounded parts blocks.
            malformed = []
            try:
                malformed = list(
                    self._assembly.getLastMalformedConstraints())
            except Exception:
                pass
            group = existing_joint_group(self._assembly)
            index = -1
            if group is not None and self._joint is not None:
                names = [o.Name for o in group.Group]
                if self._joint.Name in names:
                    index = names.index(self._joint.Name)
            connected = []
            for name in ("ref1", "ref2"):
                ref = self._refs[name]
                try:
                    connected.append(bool(
                        ref and self._assembly.isPartConnected(
                            ref[0])))
                except Exception:
                    connected.append(False)
            if self._joint is not None \
                    and self._joint.isValid() \
                    and (index not in malformed
                         or not any(connected)):
                return False, (
                    "The %s joint is ready, but the assembly "
                    "cannot solve as a whole yet -- a part is "
                    "not connected to ground. OK %s the "
                    "joint; ground a part to solve.%s"
                    % (verb, joint_type,
                       self._solve_readout()))
            if joint_type in JOINT_COUPLING_TYPES:
                return True, (
                    "The preview could not solve: a %s "
                    "coupling joint cannot constrain parts on "
                    "its own -- each part also needs a "
                    "connecting joint (Revolute for the "
                    "rotating part, Slider for the sliding "
                    "part) with a path to ground. OK stays "
                    "greyed." % joint_type)
            return True, (
                "The preview could not solve: this joint's "
                "references do not form a solvable %s joint. "
                "Pick different references or another type; "
                "OK stays greyed." % joint_type)
        return True, (
            "The preview could not solve (solver code %s). "
            "Pick different references or another type; OK "
            "stays greyed." % rc)

    def _finish_sync_solve(self, restore_pose=False):
        """Recompute + solve + classify for a synced preview.
        A suppressed joint is excluded from the solve, so its
        solve state never blocks OK; the status says so plainly.
        ``restore_pose`` (as-built / suppressed) puts placements
        back byte-identical after the solve readout."""
        self.doc.recompute()
        rc = self._assembly.solve()
        if self._flipped and not self._asbuilt() \
                and not self._suppressed():
            self._joint.Proxy.flipOnePart(self._joint)
            self.doc.recompute()
            rc = self._assembly.solve()
        self._solve_rc = rc
        self._solve_blocking, self._solve_text = \
            self._classify_solve(rc)
        if self._suppressed():
            verb = ("updates" if getattr(
                        self, "_edit_joint", None) is not None
                    else "creates")
            self._solve_blocking = False
            self._solve_text = (
                "Suppressed: OK %s the %s joint between %s and "
                "%s, but it will not constrain anything until "
                "unsuppressed."
                % (verb, self._joint_type(),
                   joint_reference_label(self._refs["ref1"]),
                   joint_reference_label(self._refs["ref2"])))
        elif self._asbuilt() and not self._solve_blocking:
            self._solve_text += (
                " As-built: the parts stay exactly where they "
                "are.")
        if restore_pose:
            self._restore_snapshot()

    def _sync_asbuilt(self, refs):
        """ASM-4 as-built: write Detach/Offset/Placement/refs
        directly, bypassing setJointConnectors (which
        pre-solves and moves the second part).  Offset2 records
        the current relative pose, so solve holds/restores it
        and creation moves nothing."""
        joint = self._joint
        _JointObject, UtilsAssembly = _stock_joint_helpers()
        joint.Suppressed = True
        if hasattr(joint, "EnablePosition") \
                and joint.EnablePosition:
            joint.EnablePosition = False
        joint.Detach1 = True
        joint.Detach2 = True
        if len(refs) == 2:
            ignore_vertex = self._joint_type() in (
                "Distance", "Tangent")
            p1 = UtilsAssembly.findPlacement(
                (refs[0][0], list(refs[0][1])), ignore_vertex)
            p2 = UtilsAssembly.findPlacement(
                (refs[1][0], list(refs[1][1])), ignore_vertex)
            offset2 = (refs[1][0].Placement * p2).inverse() * \
                (refs[0][0].Placement * p1)
            joint.Offset1 = App.Placement()
            joint.Offset2 = offset2
            joint.Placement1 = p1
            joint.Placement2 = p2 * offset2
            joint.Reference1 = (refs[0][0], list(refs[0][1]))
            joint.Reference2 = (refs[1][0], list(refs[1][1]))
            # The offset already encodes the current pose; a
            # non-zero Distance/Angle would double-count it and
            # move the parts (probe-verified), so both write 0
            # and their fields are disabled in this mode.
            if self._joint_type() == "Distance":
                joint.Distance = 0.0
            if self._joint_type() == "Angle":
                joint.Angle = 0.0
            self._apply_limits_to_joint()
        elif len(refs) == 1:
            joint.Reference1 = (refs[0][0], list(refs[0][1]))
            joint.Reference2 = None
        else:
            joint.Reference1 = None
            joint.Reference2 = None
        joint.Suppressed = self._suppressed()
        if len(refs) == 2:
            self._finish_sync_solve(restore_pose=True)
        else:
            self.doc.recompute()

    def _sync_preview(self):
        self._preview_error = None
        self._solve_rc = None
        self._solve_blocking = False
        self._solve_text = ""
        if self._assembly is None or self._joint is None:
            return
        if self._joint_type() in JOINT_COUPLING_TYPES \
                and self._field_error():
            # Invalid ratio text: refuse inline, write
            # nothing, keep the last valid preview.
            self._solve_blocking = True
            return
        if self._drive_error():
            # Driven outside the limits: refuse inline in
            # plain words, write nothing, pose unchanged --
            # never a silent clamp (ASM-5 acceptance).
            self._solve_blocking = True
            return
        self._dragged_pose = False
        if not self._joint_name or self.doc.getObject(
                self._joint_name) is None:
            if getattr(self, "_edit_joint", None) is not None:
                self._preview_error = (
                    "The joint being edited no longer exists; "
                    "Cancel and pick it again.")
                self._solve_blocking = True
                return
            self._joint = create_preview_joint(
                self._assembly, self._joint_type())
            self._joint_name = self._joint.Name
        refs = [self._refs[name] for name in ("ref1", "ref2")
                if self._refs[name] is not None]
        try:
            self._restore_snapshot()
            joint = self._joint
            if joint.JointType != self._joint_type():
                joint.Proxy.setJointType(joint,
                                         self._joint_type())
            if getattr(self, "_edit_joint", None) is None:
                joint.Label = self._joint_type()
            if self._asbuilt():
                self._sync_asbuilt(refs)
                return
            joint.Detach1 = False
            joint.Detach2 = False
            joint.Suppressed = self._suppressed()
            self._apply_fields_to_joint()
            joint.Proxy.setJointConnectors(joint, refs)
            # Stock may swap the references so the grounded part
            # is first; keep the rows telling the truth.
            if len(refs) == 2 and joint.Reference1 \
                    and joint.Reference2:
                self._refs["ref1"] = [joint.Reference1[0],
                                      list(joint.Reference1[1])]
                self._refs["ref2"] = [joint.Reference2[0],
                                      list(joint.Reference2[1])]
            if len(refs) == 2:
                if self._drive_enabled() \
                        and not self._drive_captured:
                    # Capture-current-pose, deferred until
                    # both references exist: the pre-solved
                    # pose seeds the drive fields.
                    self._capture_drive()
                self._apply_fields_to_joint()
                joint.Suppressed = self._suppressed()
                # A suppressed preview must not move parts:
                # setJointConnectors pre-solves regardless, so
                # restore the pose after the solve readout.
                self._finish_sync_solve(
                    restore_pose=self._suppressed())
                if not self._suppressed():
                    self._contact_clamp_drive()
            else:
                self.doc.recompute()
        except Exception as exc:
            self._preview_error = (
                "The preview could not solve (%s). Pick "
                "different references or another type; OK "
                "stays greyed." % exc)
            App.Console.PrintWarning(
                "Modern Joint: preview failed (%s)\n" % exc)

    # -- accept / reap --------------------------------------------------------
    def _reap_uncommitted(self):
        if getattr(self, "_reaped", False):
            return
        self._reaped = True
        if getattr(self, "_accepted", False):
            return
        self._hide_hover_preview()
        if Gui is not None:
            self._applying = True
            try:
                Gui.Selection.clearSelection()
            except Exception:
                pass
            finally:
                self._applying = False
        if getattr(self, "_txn_open", False):
            try:
                self._abort_transaction()
            except Exception as exc:
                App.Console.PrintWarning(
                    "Modern Joint: abort failed (%s)\n" % exc)
            self._txn_open = False
        # Belt and braces for an externally committed/closed
        # transaction: no preview joint, no moved parts leak.
        self._delete_preview_joint()
        self._restore_snapshot()
        try:
            self.doc.recompute()
        except Exception:
            pass

    def accept(self):
        if self._closed:
            return False
        observer = getattr(self, "_observer", None)
        if observer is not None:
            observer.flush_queued()
        if self._drag_mode:
            self._set_drag_mode(False)
        if not (self._dragged_pose
                and not self._drive_enabled()):
            # A dragged pose with drive off commits as
            # dragged: syncing would pre-solve it back to
            # the matched pose and lose the drag.
            self._sync_preview()
        messages, _summary = self._validation()
        if messages:
            self._refusal = None
            self._refresh_all()
            return False
        if not self._commit_open_transaction_or_refuse():
            return False
        self._accepted = True
        joint = self._joint
        self._hide_hover_preview()
        if joint is not None and Gui is not None:
            try:
                joint.ViewObject.Visibility = False
            except Exception:
                pass
        self._teardown()
        if joint is not None and Gui is not None:
            try:
                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(joint)
            except Exception:
                pass
        return True


# ---------------------------------------------------------------------------
# Guided ground / rigid-group panels (ASM-4)
# ---------------------------------------------------------------------------

class _ComponentPickPanel(_PanelBase.GuidedTaskPanelBase):
    """Shared shell for the ground/rigid panels: assembly row,
    canvas component picking through the joint pick observer,
    placement snapshot, transaction reap.  Subclasses own the
    preview object and the status wording."""

    _title = "Component"
    _intro = ""
    _form_name = "ModernComponentPanel"
    _status_name = "ModernComponentStatus"
    _assembly_name = "ModernComponentAssembly"

    def __init__(self, doc, assembly=None,
                 command_name="Modern Component",
                 panel_kind="assembly_component"):
        super().__init__(doc, command_name=command_name,
                         panel_kind=panel_kind)
        self._assembly = None
        self._snapshot = {}
        self._refusal = None
        self._switching_suspended = \
            _PanelBase.suspend_selection_switching()
        self._build_form()
        chosen = assembly or active_assembly(doc)
        if chosen is None:
            roots = assemblies(doc)
            chosen = roots[0] if roots else None
        self._fill_assembly_combo(chosen)
        self._set_assembly(chosen)
        if Gui is not None:
            self._applying = True
            try:
                Gui.Selection.clearSelection()
            except Exception:
                pass
            finally:
                self._applying = False
        self._observer = _JointPickObserver(self)
        if Gui is not None:
            try:
                Gui.Selection.addObserver(
                    self._observer,
                    Gui.Selection.ResolveMode.NoResolve)
            except Exception:
                try:
                    Gui.Selection.addObserver(self._observer)
                except Exception:
                    pass

    # -- form ---------------------------------------------------------
    def _build_form(self):
        form = QtWidgets.QWidget()
        form.setObjectName(self._form_name)
        layout = QtWidgets.QVBoxLayout(form)
        layout.addWidget(QtWidgets.QLabel(
            "<b>%s</b>" % self._title))
        intro = QtWidgets.QLabel(self._intro)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Assembly"))
        self.assembly_combo = QtWidgets.QComboBox()
        self.assembly_combo.setObjectName(self._assembly_name)
        self.assembly_combo.currentIndexChanged.connect(
            self._on_assembly_changed)
        row.addWidget(self.assembly_combo, 1)
        layout.addLayout(row)
        self._build_body(layout)
        self.status_label = QtWidgets.QLabel("")
        self.status_label.setObjectName(self._status_name)
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)
        self.form = form

    def _build_body(self, layout):
        raise NotImplementedError

    def _fill_assembly_combo(self, chosen=None):
        combo = self.assembly_combo
        combo.blockSignals(True)
        combo.clear()
        chosen_index = -1
        for asm in assemblies(self.doc):
            combo.addItem("%s (%s)" % (asm.Label, asm.Name),
                          asm.Name)
            if chosen is not None and asm.Name == chosen.Name:
                chosen_index = combo.count() - 1
        combo.setCurrentIndex(chosen_index)
        combo.blockSignals(False)

    def _set_assembly(self, assembly):
        self._assembly = assembly
        self._snapshot = placement_snapshot(assembly)

    def _on_assembly_changed(self, _index):
        name = self.assembly_combo.currentData()
        assembly = self.doc.getObject(name) if name else None
        if assembly is self._assembly:
            return
        self._undo_preview()
        restore_placements(self.doc, self._snapshot)
        self._reset_picks()
        self._set_assembly(assembly)
        self._refusal = None
        self._sync_preview()
        self._refresh_all()

    # -- subclass hooks -------------------------------------------------
    def _undo_preview(self):
        """Remove/restore the preview effect (not the picks)."""

    def _reset_picks(self):
        """Clear the picked component(s)."""

    def _sync_preview(self):
        pass

    def _validation(self):
        return [], ""

    def _is_valid(self):
        return not self._validation()[0]

    def _render_status(self):
        messages, summary = self._validation()
        if self._refusal:
            text = self._refusal
            if messages:
                text += " " + " ".join(messages)
        else:
            text = " ".join(messages + ([summary]
                                         if summary else []))
        return ([text] if text else [], None,
                [self._update_ok_button])

    def _refresh_all(self):
        self.assembly_combo.setEnabled(
            self.assembly_combo.count() > 1
            and not getattr(self, "_editing", False))
        self._refresh_body()
        self._refresh_status()
        self._update_ok_button()

    def _refresh_body(self):
        pass

    # -- picking ----------------------------------------------------------
    def _refuse_pick(self, text, doc_name=None, obj_name=None,
                     sub=None):
        self._refusal = text
        if Gui is not None and obj_name is not None:
            self._applying = True
            try:
                Gui.Selection.removeSelection(
                    doc_name, obj_name, sub or "")
            except Exception:
                pass
            finally:
                self._applying = False
        self._refresh_all()
        return False

    def _picked_component(self, doc_name, obj_name, sub):
        """(component, refusal) for a canvas/tree pick."""
        if self._assembly is None:
            return None, (
                "No assembly in this document -- create or "
                "activate one with Assembly tools first.")
        doc = App.listDocuments().get(doc_name)
        root = doc.getObject(obj_name) if doc is not None else None
        if root is None or doc is not self.doc:
            return None, (
                "That pick is in another document -- pick a "
                "component in %s." % self._assembly.Label)
        if _is_joint_object(root):
            return None, (
                "%s is not a component -- pick a part in %s."
                % (root.Label, self._assembly.Label))
        # Canvas picks are rooted at the assembly with the
        # component in the sub-name ("Base.Face2"); tree picks
        # are rooted at the component itself.  Both resolve
        # through component_from_pick.
        comp, _sub = component_from_pick(
            self._assembly, root, sub)
        if comp is None or _is_joint_object(comp) \
                or comp is self._assembly:
            return None, (
                "%s is not inside %s -- pick a component in "
                "this assembly."
                % (root.Label, self._assembly.Label))
        return comp, None

    def _on_selection_pick(self, doc_name, obj_name, sub, pnt):
        if self._closed or self._applying:
            return False
        comp, refusal = self._picked_component(
            doc_name, obj_name, sub)
        if comp is None:
            return self._refuse_pick(refusal, doc_name,
                                     obj_name, sub)
        return self._accept_pick(comp, doc_name, obj_name, sub)

    def _accept_pick(self, comp, doc_name, obj_name, sub):
        raise NotImplementedError

    def _on_selection_unpick(self, doc_name, obj_name, sub):
        pass

    def _sync_selection(self, components):
        if Gui is None:
            return
        self._applying = True
        try:
            Gui.Selection.clearSelection()
            for comp in components:
                if comp is not None:
                    Gui.Selection.addSelection(comp)
        except Exception:
            pass
        finally:
            self._applying = False

    # -- accept / reap ------------------------------------------------------
    def _result_object(self):
        return None

    def accept(self):
        if self._closed:
            return False
        observer = getattr(self, "_observer", None)
        if observer is not None:
            observer.flush_queued()
        self._sync_preview()
        messages, _summary = self._validation()
        if messages:
            self._refusal = None
            self._refresh_all()
            return False
        if not self._commit_open_transaction_or_refuse():
            return False
        self._accepted = True
        result = self._result_object()
        self._teardown()
        if result is not None and Gui is not None:
            try:
                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(result)
            except Exception:
                pass
        return True

    def _reap_uncommitted(self):
        if getattr(self, "_reaped", False):
            return
        self._reaped = True
        if getattr(self, "_accepted", False):
            return
        if Gui is not None:
            self._applying = True
            try:
                Gui.Selection.clearSelection()
            except Exception:
                pass
            finally:
                self._applying = False
        if getattr(self, "_txn_open", False):
            try:
                self._abort_transaction()
            except Exception as exc:  # noqa: BLE001 - warn
                App.Console.PrintWarning(
                    "Modern %s: abort failed (%s)\n"
                    % (self._title, exc))
            self._txn_open = False
        # Belt and braces for an externally committed/closed
        # transaction: no preview object, no moved parts leak.
        self._undo_preview()
        restore_placements(self.doc, self._snapshot)
        try:
            self.doc.recompute()
        except Exception as exc:  # noqa: BLE001 - warn
            App.Console.PrintWarning(
                "Modern %s: recompute after reap failed (%s)\n"
                % (self._title, exc))


class GuidedGroundPanel(_ComponentPickPanel):
    """Guided ground/unground panel (ASM-4).

    Opens empty and guides (the stock command silently does
    nothing with no selection): pick a component, the preview
    grounds it -- or ungrounds it when it is already grounded,
    stated in the status line before OK.  Cancel restores the
    previous ground state exactly."""

    _title = "Ground component"
    _intro = ("Select a component to ground it in place. "
              "Selecting an already grounded component "
              "ungrounds it. Nothing is committed until OK.")
    _form_name = "ModernGroundPanel"
    _status_name = "ModernGroundStatus"
    _assembly_name = "ModernGroundAssembly"

    def __init__(self, doc, assembly=None, component=None,
                 command_name="Ground component",
                 panel_kind="assembly_ground"):
        self._component = None
        self._was_grounded = False
        self._preview_ground_name = None
        self._removed_ground = None
        super().__init__(doc, assembly=assembly,
                         command_name=command_name,
                         panel_kind=panel_kind)
        if component is not None and self._assembly is not None:
            self._set_component(component)
        self._refresh_all()
        self._arm_form_destroyed_hook()

    def _build_body(self, layout):
        self._register_pick_rows([
            {"name": "component", "button": "component_btn",
             "label": lambda _p: "Select"},
        ])
        row = QtWidgets.QHBoxLayout()
        self.component_label = QtWidgets.QLabel(
            "Component: not picked")
        self.component_label.setObjectName(
            "ModernGroundComponentLabel")
        row.addWidget(self.component_label, 1)
        self.component_btn = QtWidgets.QPushButton("Select")
        self.component_btn.setObjectName(
            "ModernGroundComponentSelect")
        self.component_btn.setCheckable(True)
        row.addWidget(self.component_btn)
        self.component_clear = QtWidgets.QPushButton("Clear")
        self.component_clear.setObjectName(
            "ModernGroundComponentClear")
        self.component_clear.clicked.connect(
            lambda _checked=False: self._clear_component())
        row.addWidget(self.component_clear)
        layout.addLayout(row)
        self._connect_pick_row_button("component",
                                      self.component_btn)

    def _reset_picks(self):
        self._component = None
        self._was_grounded = False

    def _undo_preview(self):
        # Remove a preview-created ground; restore a preview-
        # removed ground (recreated under its old name -- the
        # transaction abort on Cancel restores the original
        # object exactly, this is for pick changes and the
        # externally-closed-transaction belt).
        if self._preview_ground_name:
            name = self._preview_ground_name
            self._preview_ground_name = None
            obj = self.doc.getObject(name)
            if obj is not None and self._scrub_rollback(obj):
                try:
                    self.doc.removeObject(name)
                except Exception as exc:  # noqa: BLE001 - warn
                    App.Console.PrintWarning(
                        "Modern Ground: preview delete failed "
                        "(%s)\n" % exc)
        if self._removed_ground is not None:
            name, label, comp_name = self._removed_ground
            self._removed_ground = None
            comp = self.doc.getObject(comp_name)
            if comp is not None and self._assembly is not None \
                    and grounded_joint_for(
                        self._assembly, comp) is None:
                joint = create_grounded_joint(
                    self._assembly, comp, name=name)
                joint.Label = label

    def _set_component(self, comp):
        self._undo_preview()
        restore_placements(self.doc, self._snapshot)
        self._component = comp
        self._was_grounded = component_is_grounded(
            self._assembly, comp)
        self._refusal = None
        self._sync_preview()
        self._sync_selection([comp])
        self._refresh_all()

    def _clear_component(self):
        self._undo_preview()
        restore_placements(self.doc, self._snapshot)
        self._reset_picks()
        self._refusal = None
        self._sync_selection([])
        self._refresh_all()

    def _accept_pick(self, comp, doc_name, obj_name, sub):
        self._set_component(comp)
        return True

    def _on_selection_unpick(self, doc_name, obj_name, sub):
        if self._closed or self._applying \
                or self._component is None:
            return
        comp, _refusal = self._picked_component(
            doc_name, obj_name, sub)
        if comp is self._component:
            self._clear_component()

    def _sync_preview(self):
        if self._assembly is None or self._component is None:
            return
        if self._preview_ground_name is not None \
                or self._removed_ground is not None:
            return
        comp = self._component
        if self.doc.getObject(comp.Name) is None:
            return
        existing = grounded_joint_for(self._assembly, comp)
        if existing is not None:
            self._removed_ground = (existing.Name,
                                    existing.Label, comp.Name)
            if self._scrub_rollback(existing):
                try:
                    self.doc.removeObject(existing.Name)
                except Exception as exc:  # noqa: BLE001 - warn
                    App.Console.PrintWarning(
                        "Modern Ground: preview unground "
                        "failed (%s)\n" % exc)
                    self._removed_ground = None
        else:
            joint = create_grounded_joint(self._assembly, comp)
            self._preview_ground_name = joint.Name
        try:
            self.doc.recompute()
        except Exception as exc:  # noqa: BLE001 - warn
            App.Console.PrintWarning(
                "Modern Ground: preview recompute failed "
                "(%s)\n" % exc)

    def _validation(self):
        if self._assembly is None:
            return (["No assembly in this document -- create "
                     "or activate one with Assembly tools "
                     "first."], "")
        if self._component is None:
            return (["Select a component in the canvas to "
                     "ground or unground it."], "")
        if self._was_grounded:
            summary = (
                "OK ungrounds %s (removes its ground). Cancel "
                "keeps it grounded." % self._component.Label)
        else:
            summary = (
                "OK grounds %s in place. Cancel leaves it "
                "ungrounded." % self._component.Label)
        return [], summary

    def _refresh_body(self):
        has_assembly = self._assembly is not None
        self.component_label.setText(
            "Component: %s" % (
                self._component.Label
                if self._component is not None else "not picked"))
        self.component_btn.setEnabled(has_assembly)
        self.component_btn.setChecked(has_assembly)
        self.component_clear.setEnabled(
            has_assembly and self._component is not None)

    def _result_object(self):
        if self._preview_ground_name:
            return self.doc.getObject(
                self._preview_ground_name)
        return self._component


class GuidedRigidGroupPanel(_ComponentPickPanel):
    """Guided rigid-group panel (ASM-4).

    Pick components to add them as members (first member is
    the anchor), remove/clear from the list, toggle Suppressed
    live.  The status states the honesty limit: membership
    locks members relative to each other, but a member still
    needs a joint or ground to be fully constrained.  Edit
    mode seeds from an existing group and never reaps it."""

    _title = "Rigid group"
    _intro = ("Select components in the canvas to lock them "
              "together as one rigid group. The first member "
              "is the anchor. Nothing is committed until OK.")
    _form_name = "ModernRigidPanel"
    _status_name = "ModernRigidStatus"
    _assembly_name = "ModernRigidAssembly"

    def __init__(self, doc, assembly=None, edit_group=None,
                 command_name="Rigid group",
                 panel_kind="assembly_rigid"):
        self._members = []
        self._group_name = None
        self._editing = edit_group is not None
        self._edit_name = (edit_group.Name
                           if edit_group is not None else None)
        if edit_group is not None and assembly is None:
            assembly = assembly_containing(doc, edit_group)
        super().__init__(doc, assembly=assembly,
                         command_name=command_name,
                         panel_kind=panel_kind)
        if edit_group is not None:
            self._group_name = edit_group.Name
            self._members = [
                obj.Name for obj in
                (edit_group.ObjectsToRigidGroup or [])
                if obj is not None]
            self.suppressed_check.blockSignals(True)
            self.suppressed_check.setChecked(
                bool(getattr(edit_group, "Suppressed", False)))
            self.suppressed_check.blockSignals(False)
            self._sync_selection(self._member_objects())
        self._refresh_all()
        self._arm_form_destroyed_hook()

    def _build_body(self, layout):
        self._register_pick_rows([
            {"name": "member", "button": "member_btn",
             "label": lambda _p: "Select"},
        ])
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Members"), 1)
        self.member_btn = QtWidgets.QPushButton("Select")
        self.member_btn.setObjectName("ModernRigidMemberSelect")
        self.member_btn.setCheckable(True)
        row.addWidget(self.member_btn)
        layout.addLayout(row)
        self.member_list = QtWidgets.QListWidget()
        self.member_list.setObjectName("ModernRigidMemberList")
        layout.addWidget(self.member_list)
        row = QtWidgets.QHBoxLayout()
        self.remove_btn = QtWidgets.QPushButton("Remove member")
        self.remove_btn.setObjectName("ModernRigidRemoveMember")
        self.remove_btn.clicked.connect(
            lambda _checked=False: self._remove_member())
        row.addWidget(self.remove_btn)
        self.clear_btn = QtWidgets.QPushButton("Clear")
        self.clear_btn.setObjectName("ModernRigidClearMembers")
        self.clear_btn.clicked.connect(
            lambda _checked=False: self._clear_members())
        row.addWidget(self.clear_btn)
        row.addStretch(1)
        layout.addLayout(row)
        self.suppressed_check = QtWidgets.QCheckBox("Suppressed")
        self.suppressed_check.setObjectName(
            "ModernRigidSuppressed")
        self.suppressed_check.setToolTip(
            "Suppressed: the group stays in the assembly but "
            "does not lock its members until unsuppressed "
            "(unsuppressing snaps members back to the stored "
            "relative pose).")
        self.suppressed_check.toggled.connect(
            self._on_suppressed_toggled)
        layout.addWidget(self.suppressed_check)
        self._connect_pick_row_button("member", self.member_btn)

    def _member_objects(self):
        return [obj for obj in
                (self.doc.getObject(name)
                 for name in self._members)
                if obj is not None]

    def _reset_picks(self):
        self._members = []

    def _undo_preview(self):
        # Edit mode: the group is the user's object, never
        # deleted by the panel (abort restores it).  Create
        # mode: remove the preview group.
        if self._editing:
            return
        if self._group_name:
            name = self._group_name
            self._group_name = None
            obj = self.doc.getObject(name)
            if obj is not None and self._scrub_rollback(obj):
                try:
                    self.doc.removeObject(name)
                except Exception as exc:  # noqa: BLE001 - warn
                    App.Console.PrintWarning(
                        "Modern Rigid group: preview delete "
                        "failed (%s)\n" % exc)

    def _accept_pick(self, comp, doc_name, obj_name, sub):
        if comp.Name in self._members:
            return self._refuse_pick(
                "%s is already a member -- pick another "
                "component, or remove it from the list first."
                % comp.Label, doc_name, obj_name, sub)
        self._members.append(comp.Name)
        self._refusal = None
        self._sync_preview()
        self._sync_selection(self._member_objects())
        self._refresh_all()
        return True

    def _on_selection_unpick(self, doc_name, obj_name, sub):
        if self._closed or self._applying:
            return
        comp, _refusal = self._picked_component(
            doc_name, obj_name, sub)
        if comp is not None and comp.Name in self._members:
            self._members.remove(comp.Name)
            self._sync_preview()
            self._refresh_all()

    def _remove_member(self):
        row = self.member_list.currentRow()
        if 0 <= row < len(self._members):
            del self._members[row]
            self._refusal = None
            self._sync_preview()
            self._sync_selection(self._member_objects())
            self._refresh_all()

    def _clear_members(self):
        self._members = []
        self._refusal = None
        self._sync_preview()
        self._sync_selection([])
        self._refresh_all()

    def _on_suppressed_toggled(self, _checked):
        if getattr(self, "_closed", True):
            return
        self._refusal = None
        self._sync_preview()
        self._refresh_all()

    def _sync_preview(self):
        if self._assembly is None:
            return
        members = self._member_objects()
        if len(members) < 2:
            if not self._editing:
                self._undo_preview()
            return
        # Capture the relative pose from the panel-open pose,
        # not from wherever a previous preview solve dragged
        # the members.
        restore_placements(self.doc, self._snapshot)
        group = (self.doc.getObject(self._group_name)
                 if self._group_name else None)
        if group is None:
            if self._editing:
                return
            group = create_rigid_group(self._assembly, members)
            self._group_name = group.Name
        else:
            current = [obj.Name for obj in
                       (group.ObjectsToRigidGroup or [])
                       if obj is not None]
            if current != self._members:
                # Plain assignment re-captures the stored
                # relative placements (stock onChanged).
                group.ObjectsToRigidGroup = members
        suppressed = self.suppressed_check.isChecked()
        if not suppressed:
            # Deterministic preview: snap to the stored
            # relative pose around the anchor's panel-open
            # pose (also what unsuppressing does), instead of
            # letting the solver drag the anchor.
            try:
                group.Proxy.restoreFromPlacements(group)
            except Exception as exc:  # noqa: BLE001 - warn
                App.Console.PrintWarning(
                    "Modern Rigid group: snap-back failed "
                    "(%s)\n" % exc)
        if bool(getattr(group, "Suppressed", False)) \
                != suppressed:
            # Unsuppressing snaps members back to the stored
            # relative pose (stock onChanged); the preview
            # shows that snap before OK.
            group.Suppressed = suppressed
        try:
            self.doc.recompute()
            self._solve_rc = self._assembly.solve()
        except Exception as exc:  # noqa: BLE001 - warn
            App.Console.PrintWarning(
                "Modern Rigid group: preview solve failed "
                "(%s)\n" % exc)
            self._solve_rc = None

    def _validation(self):
        if self._assembly is None:
            return (["No assembly in this document -- create "
                     "or activate one with Assembly tools "
                     "first."], "")
        if len(self._members) < 2:
            return (["Select at least two components in the "
                     "canvas to lock together (%d picked)."
                     % len(self._members)], "")
        names = ", ".join(obj.Label
                          for obj in self._member_objects())
        verb = "updates" if self._editing else "creates"
        summary = (
            "OK %s the rigid group (%s)%s. Members are locked "
            "relative to each other, but each member still "
            "needs a joint or ground to be fully constrained "
            "-- the group alone does not ground them."
            % (verb, names,
               ", suppressed" if
               self.suppressed_check.isChecked() else ""))
        return [], summary

    def _refresh_body(self):
        has_assembly = self._assembly is not None
        current = self.member_list.currentRow()
        self.member_list.blockSignals(True)
        self.member_list.clear()
        for index, obj in enumerate(self._member_objects()):
            suffix = " (anchor)" if index == 0 else ""
            self.member_list.addItem(
                "%s (%s)%s" % (obj.Label, obj.Name, suffix))
        if 0 <= current < self.member_list.count():
            self.member_list.setCurrentRow(current)
        self.member_list.blockSignals(False)
        self.member_btn.setEnabled(has_assembly)
        self.member_btn.setChecked(has_assembly)
        self.remove_btn.setEnabled(
            has_assembly and bool(self._members))
        self.clear_btn.setEnabled(
            has_assembly and bool(self._members))
        self.suppressed_check.setEnabled(has_assembly)

    def _result_object(self):
        if self._group_name:
            return self.doc.getObject(self._group_name)
        return None


# ---------------------------------------------------------------------------
# Component pattern + mirror (ASM-7)
# ---------------------------------------------------------------------------
#
# App probe verdict (2026-12-12, headless, 26.3 binary):
# - Part link arrays exist for linear / polar / circular / path /
#   point.  A direct array patterns the component's LOCAL shape:
#   the component Placement is ignored (ASM-14 baseline), so a
#   polar pattern of a component sitting at (30,0,0) collapses
#   around the origin and a linear one starts at the origin.
#   LinkPlacement offsets the whole pattern, which fixes linear
#   but rotates polar copies in place around the component.
#   Patterning a hidden Part::Compound wrapping the component
#   instead patterns the placed shape: element 1 sits exactly on
#   the component, polar copies keep their radius around the
#   assembly axis, and the pattern follows the component when it
#   moves or is resized.  The compound is a solver part, so the
#   panel grounds it (held in place, identity placement); with
#   that, a grounded assembly still solves clean.  The array
#   itself is solver-exempt.  Suppressed elements leave the
#   shape/volume.  Parts-list counting of pattern elements is
#   ASM-9; the panel says so instead of implying a count.
# - Mirror needs no new App work: Part::Mirroring with Source +
#   MirrorPlane (an origin plane, or a planar face) builds a
#   true mirrored solid -- valid, closed, correct handedness,
#   parametric in the component's placement and size.  A
#   reflected Placement / negative Scale link would NOT be a
#   true mirror, so it is not used.  The mirror object is a
#   solver part, so the panel grounds it the same way.
# Circular / path / point arrays are not offered in this panel
# yet (they need a path/point pick); linear + polar are.

PATTERN_KINDS = ("polar", "linear")
PATTERN_AXES = ("X", "Y", "Z")
MIRROR_PLANES = ("XY", "XZ", "YZ")
MAX_PATTERN_COUNT = 999


def _origin_feature(assembly, kind, axis):
    """The assembly origin line/plane for ``axis`` ("X"/"XY"...),
    or None.  Matched by label so a second assembly's renamed
    datums (Z_Axis001) still resolve."""
    origin = getattr(assembly, "Origin", None)
    features = getattr(origin, "OriginFeatures", None) or ()
    want_type = "App::Line" if kind == "axis" else "App::Plane"
    want_label = ("%s-axis" % axis if kind == "axis"
                  else "%s-plane" % axis)
    for feat in features:
        if feat.TypeId == want_type and feat.Label == want_label:
            return feat
    for feat in features:
        if feat.TypeId == want_type and feat.Name.startswith(
                "%s_%s" % (axis, "Axis" if kind == "axis"
                           else "Plane")):
            return feat
    return None


def _pattern_component_problem(component):
    """Plain-words reason ``component`` cannot be patterned or
    mirrored, or None."""
    if component is None:
        return "Select a component in the canvas first."
    if component.TypeId.startswith("Part::LinkArray"):
        return ("%s is already a pattern -- pick the component "
                "it patterns instead." % component.Label)
    if component.TypeId == "Part::Mirroring":
        return ("%s is a mirrored copy -- pick the component "
                "it mirrors instead." % component.Label)
    if component.TypeId == "Part::Compound":
        return ("%s is a pattern source -- pick the component "
                "inside it instead." % component.Label)
    shape = getattr(component, "Shape", None)
    if shape is None or shape.isNull() or not shape.Solids \
            or shape.Volume <= 0:
        return ("%s has no solid to copy -- pick a component "
                "with a solid shape." % component.Label)
    return None


def _check_pattern_fields(kind, count, mode, value):
    """Plain-words field errors for a pattern (empty = valid)."""
    errors = []
    if kind not in PATTERN_KINDS:
        errors.append("Choose a polar or linear pattern.")
    if not isinstance(count, int) or count < 2 \
            or count > MAX_PATTERN_COUNT:
        errors.append(
            "The number of elements must be between 2 and %d."
            % MAX_PATTERN_COUNT)
    if mode not in ("Extent", "Spacing"):
        errors.append("Choose spacing or total extent.")
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = float("nan")
    if number != number or number in (float("inf"),
                                       float("-inf")) \
            or number <= 0:
        errors.append(
            "The %s must be a positive number."
            % ("angle" if kind == "polar" else "length"))
    elif kind == "polar" and mode == "Extent" and number > 360:
        errors.append(
            "A polar pattern cannot span more than 360 degrees "
            "in total.")
    return errors


def create_component_pattern(assembly, component, kind="polar",
                             count=6, mode="Extent", value=360.0,
                             axis="Z", suppressed=()):
    """Create a guided component pattern in ``assembly``.

    Returns {"source", "array", "ground"}: the hidden compound
    wrapping the component's placed shape, the Part link array
    patterning it, and the ground holding the compound in
    place.  Raises AssemblyToolsError in plain words; on
    failure nothing created here is left behind (the caller's
    transaction reap is the second line of defence)."""
    problem = _pattern_component_problem(component)
    if problem:
        raise AssemblyToolsError(problem)
    errors = _check_pattern_fields(kind, count, mode, value)
    if errors:
        raise AssemblyToolsError(" ".join(errors))
    if axis not in PATTERN_AXES:
        raise AssemblyToolsError("Choose an X, Y or Z axis.")
    line = _origin_feature(assembly, "axis", axis)
    if line is None:
        raise AssemblyToolsError(
            "This assembly has no %s axis to pattern around."
            % axis)
    doc = assembly.Document
    created = []
    try:
        source = assembly.newObject("Part::Compound",
                                    "PatternSource")
        created.append(source)
        source.Label = "%s pattern source" % component.Label
        source.Links = [component]
        source.Visibility = False
        if kind == "polar":
            array = assembly.newObject("Part::LinkArrayPolar",
                                       "ComponentPattern")
        else:
            array = assembly.newObject("Part::LinkArrayLinear",
                                       "ComponentPattern")
        created.append(array)
        array.Label = "%s pattern" % component.Label
        array.LinkedObject = source
        array.ShowElement = True
        _apply_pattern_fields(array, kind, count, mode, value,
                              line)
        ground = create_grounded_joint(assembly, source)
        created.append(ground)
        ground.Label = "Pattern source ground"
        doc.recompute()
        _apply_pattern_suppression(array, suppressed)
        doc.recompute()
    except AssemblyToolsError:
        raise
    except Exception as exc:  # noqa: BLE001 - plain words
        _delete_created(doc, assembly, created)
        raise AssemblyToolsError(
            "The pattern could not be built (%s)." % exc)
    return {"source": source, "array": array, "ground": ground}


def _delete_created(doc, assembly, created):
    """Delete helper-created objects, restoring the assembly
    group afterwards: deleting a Part::Compound in the Gui
    evicts its claimed children (the component, an earlier
    pattern source) from the parent group even though the
    objects survive -- group membership is restored exactly."""
    snapshot = [obj.Name for obj in
                getattr(assembly, "Group", ()) or ()]
    for obj in reversed(created):
        if _PanelBase.scrub_rollback_or_warn(doc, obj):
            try:
                doc.removeObject(obj.Name)
            except Exception as exc:  # noqa: BLE001 - warn
                App.Console.PrintWarning(
                    "Modern Assembly: cleanup delete of %s "
                    "failed (%s)\n" % (obj.Name, exc))
    _restore_assembly_group(doc, assembly, snapshot)


def _restore_assembly_group(doc, assembly, snapshot):
    if assembly is None or not snapshot:
        return
    current = [obj.Name for obj in
               getattr(assembly, "Group", ()) or ()]
    if current == snapshot:
        return
    restored = [doc.getObject(name) for name in snapshot]
    restored = [obj for obj in restored if obj is not None]
    # Anything that joined the group in the meantime stays.
    for obj in getattr(assembly, "Group", ()) or ():
        if obj not in restored:
            restored.append(obj)
    try:
        assembly.Group = restored
    except Exception as exc:  # noqa: BLE001 - warn, D6
        App.Console.PrintWarning(
            "Modern Assembly: could not restore the assembly "
            "group (%s)\n" % exc)


def _apply_pattern_fields(array, kind, count, mode, value, line):
    array.Occurrences = int(count)
    array.Mode = mode
    if kind == "polar":
        array.Axis = (line, [""])
        if mode == "Extent":
            array.Angle = float(value)
        else:
            array.Offset = float(value)
    else:
        array.Direction = (line, [""])
        if mode == "Extent":
            array.Length = float(value)
        else:
            array.Offset = float(value)


def _apply_pattern_suppression(array, suppressed):
    wanted = set(suppressed or ())
    for index, element in enumerate(array.ElementList):
        element.Suppressed = index in wanted


def create_component_mirror(assembly, component, plane="YZ"):
    """Create a guided mirrored copy in ``assembly``.

    Returns {"mirror", "ground"}: a Part::Mirroring of the
    component across an origin plane (a true mirror, correct
    handedness, follows the component), grounded so the
    assembly still solves clean."""
    problem = _pattern_component_problem(component)
    if problem:
        raise AssemblyToolsError(problem)
    if plane not in MIRROR_PLANES:
        raise AssemblyToolsError(
            "Choose the XY, XZ or YZ mirror plane.")
    datum = _origin_feature(assembly, "plane", plane)
    if datum is None:
        raise AssemblyToolsError(
            "This assembly has no %s plane to mirror across."
            % plane)
    doc = assembly.Document
    created = []
    try:
        mirror = assembly.newObject("Part::Mirroring",
                                    "ComponentMirror")
        created.append(mirror)
        mirror.Label = "%s mirrored" % component.Label
        mirror.Source = component
        mirror.MirrorPlane = (datum, [""])
        ground = create_grounded_joint(assembly, mirror)
        created.append(ground)
        ground.Label = "Mirror ground"
        doc.recompute()
        shape = getattr(mirror, "Shape", None)
        if shape is None or shape.isNull() or not shape.Solids \
                or not shape.isValid():
            raise AssemblyToolsError(
                "The mirrored copy did not build as a valid "
                "solid -- try another mirror plane.")
    except AssemblyToolsError:
        _delete_created(doc, assembly, created)
        raise
    except Exception as exc:  # noqa: BLE001 - plain words
        _delete_created(doc, assembly, created)
        raise AssemblyToolsError(
            "The mirrored copy could not be built (%s)." % exc)
    return {"mirror": mirror, "ground": ground}


class _PatternMirrorPanel(_ComponentPickPanel):
    """Shared shell for the pattern/mirror panels: one
    component pick, a live preview object set inside the panel
    transaction, Cancel reaps exactly."""

    _verb = "pattern"

    def __init__(self, doc, assembly=None, component=None,
                 command_name="Pattern component",
                 panel_kind="assembly_pattern"):
        self._component = None
        self._preview_names = {}
        self._preview_error = None
        super().__init__(doc, assembly=assembly,
                         command_name=command_name,
                         panel_kind=panel_kind)
        if component is not None and self._assembly is not None:
            self._set_component(component)
        self._refresh_all()
        self._arm_form_destroyed_hook()

    def _build_component_row(self, layout, prefix):
        self._register_pick_rows([
            {"name": "component", "button": "component_btn",
             "label": lambda _p: "Select"},
        ])
        row = QtWidgets.QHBoxLayout()
        self.component_label = QtWidgets.QLabel(
            "Component: not picked")
        self.component_label.setObjectName(
            prefix + "ComponentLabel")
        row.addWidget(self.component_label, 1)
        self.component_btn = QtWidgets.QPushButton("Select")
        self.component_btn.setObjectName(
            prefix + "ComponentSelect")
        self.component_btn.setCheckable(True)
        row.addWidget(self.component_btn)
        self.component_clear = QtWidgets.QPushButton("Clear")
        self.component_clear.setObjectName(
            prefix + "ComponentClear")
        self.component_clear.clicked.connect(
            lambda _checked=False: self._clear_component())
        row.addWidget(self.component_clear)
        layout.addLayout(row)
        self._connect_pick_row_button("component",
                                      self.component_btn)

    def _reset_picks(self):
        self._component = None
        self._preview_error = None

    def _undo_preview(self):
        names = self._preview_names
        self._preview_names = {}
        # Deleting the pattern-source compound evicts its
        # claimed children from the assembly group (Gui claim
        # behaviour); snapshot and restore membership exactly.
        snapshot = [obj.Name for obj in
                    getattr(self._assembly, "Group", ()) or ()]
        # Ground first, then the visible object, then the
        # hidden source: no dangling reference survives a step.
        for key in ("ground", "array", "mirror", "source"):
            name = names.get(key)
            if not name:
                continue
            obj = self.doc.getObject(name)
            if obj is not None and self._scrub_rollback(obj):
                try:
                    self.doc.removeObject(name)
                except Exception as exc:  # noqa: BLE001
                    App.Console.PrintWarning(
                        "Modern %s: preview delete failed "
                        "(%s)\n" % (self._title, exc))
        _restore_assembly_group(self.doc, self._assembly,
                                snapshot)

    def _set_component(self, comp):
        self._undo_preview()
        restore_placements(self.doc, self._snapshot)
        self._component = comp
        self._refusal = None
        self._preview_error = None
        self._sync_preview()
        self._sync_selection([comp])
        self._refresh_all()

    def _clear_component(self):
        self._undo_preview()
        restore_placements(self.doc, self._snapshot)
        self._reset_picks()
        self._refusal = None
        self._sync_selection([])
        self._refresh_all()

    def _accept_pick(self, comp, doc_name, obj_name, sub):
        problem = _pattern_component_problem(comp)
        if problem:
            return self._refuse_pick(problem, doc_name,
                                     obj_name, sub)
        self._set_component(comp)
        return True

    def _on_selection_unpick(self, doc_name, obj_name, sub):
        if self._closed or self._applying \
                or self._component is None:
            return
        comp, _refusal = self._picked_component(
            doc_name, obj_name, sub)
        if comp is self._component:
            self._clear_component()

    def _base_validation(self):
        if self._assembly is None:
            return (["No assembly in this document -- create "
                     "or activate one with Assembly tools "
                     "first."], "")
        if self._component is None:
            return (["Select a component in the canvas to %s "
                     "it." % self._verb], "")
        problem = _pattern_component_problem(self._component)
        if problem:
            return ([problem], "")
        if self._preview_error:
            return ([self._preview_error], "")
        return None

    def _refresh_component_row(self):
        has_assembly = self._assembly is not None
        self.component_label.setText(
            "Component: %s" % (
                self._component.Label
                if self._component is not None else "not picked"))
        self.component_btn.setEnabled(has_assembly)
        self.component_btn.setChecked(has_assembly)
        self.component_clear.setEnabled(
            has_assembly and self._component is not None)

    def _result_object(self):
        for key in ("array", "mirror"):
            name = self._preview_names.get(key)
            if name:
                return self.doc.getObject(name)
        return self._component


class GuidedPatternPanel(_PatternMirrorPanel):
    """Guided component pattern panel (ASM-7).

    Polar or linear pattern over a Part link array, count +
    spacing/extent fields, per-element suppression toggles,
    live preview.  Opens empty and waits; OK greyed until a
    component is picked and the fields are valid."""

    _title = "Pattern component"
    _intro = ("Select a component, then set how its copies "
              "are arranged. The first element sits on the "
              "component. Nothing is committed until OK.")
    _form_name = "ModernPatternPanel"
    _status_name = "ModernPatternStatus"
    _assembly_name = "ModernPatternAssembly"
    _verb = "pattern"

    def __init__(self, doc, assembly=None, component=None,
                 command_name="Pattern component",
                 panel_kind="assembly_pattern"):
        self._suppressed = set()
        self._preview_signature = None
        super().__init__(doc, assembly=assembly,
                         component=component,
                         command_name=command_name,
                         panel_kind=panel_kind)

    def _build_body(self, layout):
        self._build_component_row(layout, "ModernPattern")
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Pattern"))
        self.kind_combo = QtWidgets.QComboBox()
        self.kind_combo.setObjectName("ModernPatternKind")
        self.kind_combo.addItem("Polar (around an axis)",
                                "polar")
        self.kind_combo.addItem("Linear (along an axis)",
                                "linear")
        self.kind_combo.currentIndexChanged.connect(
            self._on_kind_changed)
        row.addWidget(self.kind_combo, 1)
        self.axis_combo = QtWidgets.QComboBox()
        self.axis_combo.setObjectName("ModernPatternAxis")
        for axis in PATTERN_AXES:
            self.axis_combo.addItem("%s axis" % axis, axis)
        self.axis_combo.setCurrentIndex(2)
        self.axis_combo.currentIndexChanged.connect(
            self._on_fields_changed)
        row.addWidget(self.axis_combo)
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Elements"))
        self.count_spin = QtWidgets.QSpinBox()
        self.count_spin.setObjectName("ModernPatternCount")
        self.count_spin.setRange(2, MAX_PATTERN_COUNT)
        self.count_spin.setValue(6)
        self.count_spin.valueChanged.connect(
            self._on_count_changed)
        row.addWidget(self.count_spin)
        self.mode_combo = QtWidgets.QComboBox()
        self.mode_combo.setObjectName("ModernPatternMode")
        self.mode_combo.addItem("Total extent", "Extent")
        self.mode_combo.addItem("Spacing", "Spacing")
        self.mode_combo.currentIndexChanged.connect(
            self._on_fields_changed)
        row.addWidget(self.mode_combo, 1)
        self.value_spin = QtWidgets.QDoubleSpinBox()
        self.value_spin.setObjectName("ModernPatternValue")
        self.value_spin.setRange(0.0, 100000.0)
        self.value_spin.setDecimals(3)
        self.value_spin.setValue(360.0)
        self.value_spin.valueChanged.connect(
            self._on_fields_changed)
        row.addWidget(self.value_spin)
        self.value_unit = QtWidgets.QLabel("degrees")
        row.addWidget(self.value_unit)
        layout.addLayout(row)
        layout.addWidget(QtWidgets.QLabel(
            "Suppressed elements (excluded from the shape):"))
        self.suppress_list = QtWidgets.QListWidget()
        self.suppress_list.setObjectName(
            "ModernPatternSuppressed")
        self.suppress_list.setMaximumHeight(110)
        self.suppress_list.itemChanged.connect(
            self._on_suppress_changed)
        layout.addWidget(self.suppress_list)
        self._rebuild_suppress_list()

    # -- fields ------------------------------------------------------
    def _kind(self):
        return self.kind_combo.currentData()

    def _axis(self):
        return self.axis_combo.currentData()

    def _mode(self):
        return self.mode_combo.currentData()

    def _count(self):
        return int(self.count_spin.value())

    def _value(self):
        return float(self.value_spin.value())

    def _field_errors(self):
        return _check_pattern_fields(
            self._kind(), self._count(), self._mode(),
            self._value())

    def _rebuild_suppress_list(self):
        self.suppress_list.blockSignals(True)
        self.suppress_list.clear()
        for index in range(self._count()):
            suffix = " (on the component)" if index == 0 else ""
            item = QtWidgets.QListWidgetItem(
                "Element %d%s" % (index + 1, suffix))
            item.setFlags(item.flags()
                          | QtCore.Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                QtCore.Qt.CheckState.Checked
                if index in self._suppressed
                else QtCore.Qt.CheckState.Unchecked)
            self.suppress_list.addItem(item)
        self.suppress_list.blockSignals(False)

    def _on_kind_changed(self, _index):
        # A kind flip resets the extent to that kind's sane
        # default (360 degrees / 40 mm) instead of carrying a
        # number across units.
        self.value_spin.blockSignals(True)
        self.value_spin.setValue(
            360.0 if self._kind() == "polar" else 40.0)
        self.value_spin.blockSignals(False)
        self.axis_combo.blockSignals(True)
        self.axis_combo.setCurrentIndex(
            2 if self._kind() == "polar" else 0)
        self.axis_combo.blockSignals(False)
        self._on_fields_changed()

    def _on_count_changed(self, _value):
        self._suppressed = {i for i in self._suppressed
                            if i < self._count()}
        self._rebuild_suppress_list()
        self._on_fields_changed()

    def _on_suppress_changed(self, item):
        index = self.suppress_list.row(item)
        if item.checkState() == QtCore.Qt.CheckState.Checked:
            self._suppressed.add(index)
        else:
            self._suppressed.discard(index)
        self._on_fields_changed()

    def _on_fields_changed(self, *_args):
        if getattr(self, "_closed", True):
            return
        # Sensible defaults when the kind flips under the user.
        self.value_unit.setText(
            "degrees" if self._kind() == "polar" else "mm")
        self._sync_preview()
        self._refresh_all()

    def _reset_picks(self):
        super()._reset_picks()
        self._preview_signature = None

    def _undo_preview(self):
        super()._undo_preview()
        self._preview_signature = None

    def _sync_preview(self):
        if self._assembly is None or self._component is None \
                or self._field_errors():
            if self._preview_names:
                self._undo_preview()
            return
        signature = (self._component.Name, self._kind())
        try:
            if self._preview_names \
                    and signature == self._preview_signature:
                array = self.doc.getObject(
                    self._preview_names["array"])
                line = _origin_feature(self._assembly, "axis",
                                       self._axis())
                if array is None or line is None:
                    raise AssemblyToolsError(
                        "The pattern preview was lost -- pick "
                        "the component again.")
                _apply_pattern_fields(
                    array, self._kind(), self._count(),
                    self._mode(), self._value(), line)
                self.doc.recompute()
                _apply_pattern_suppression(
                    array, self._suppressed)
                self.doc.recompute()
            else:
                self._undo_preview()
                made = create_component_pattern(
                    self._assembly, self._component,
                    kind=self._kind(), count=self._count(),
                    mode=self._mode(), value=self._value(),
                    axis=self._axis(),
                    suppressed=self._suppressed)
                self._preview_names = {
                    key: obj.Name for key, obj in made.items()}
                self._preview_signature = signature
            self._preview_error = None
        except AssemblyToolsError as exc:
            self._preview_error = str(exc)
            App.Console.PrintWarning(
                "Modern Pattern: %s\n" % exc)
        except Exception as exc:  # noqa: BLE001 - plain words
            self._preview_error = (
                "The pattern could not be built (%s)." % exc)
            App.Console.PrintWarning(
                "Modern Pattern: preview failed (%s)\n" % exc)

    def _validation(self):
        base = self._base_validation()
        if base is not None:
            return base
        errors = self._field_errors()
        if errors:
            return errors, ""
        if not self._preview_names:
            return (["The pattern preview is not built yet."], "")
        kind = self._kind()
        if kind == "polar":
            arrangement = (
                "around the %s axis, %s"
                % (self._axis(),
                   ("%g degrees in total" % self._value())
                   if self._mode() == "Extent" else
                   ("%g degrees apart" % self._value())))
        else:
            arrangement = (
                "along the %s axis, %s"
                % (self._axis(),
                   ("%g mm in total" % self._value())
                   if self._mode() == "Extent" else
                   ("%g mm apart" % self._value())))
        suppressed = ""
        if self._suppressed:
            suppressed = (" Element%s %s suppressed and "
                          "excluded from the shape."
                          % ("s" if len(self._suppressed) > 1
                             else "",
                             ", ".join(str(i + 1) for i in
                                       sorted(self._suppressed))))
        summary = (
            "OK creates a %d-element %s pattern of %s %s.%s "
            "The pattern follows %s when it moves; a hidden "
            "pattern source is held in place so the assembly "
            "still solves. Pattern elements are counted in "
            "the bill of materials; suppressed elements are "
            "excluded."
            % (self._count(), kind, self._component.Label,
               arrangement, suppressed, self._component.Label))
        return [], summary

    def _refresh_body(self):
        self._refresh_component_row()
        enabled = self._assembly is not None
        for widget in (self.kind_combo, self.axis_combo,
                       self.count_spin, self.mode_combo,
                       self.value_spin, self.suppress_list):
            widget.setEnabled(enabled)
        self.value_unit.setText(
            "degrees" if self._kind() == "polar" else "mm")


class GuidedMirrorPanel(_PatternMirrorPanel):
    """Guided mirror panel (ASM-7).

    Pick a component and an origin plane; the preview is a
    true mirrored solid that follows the component.  Opens
    empty and waits; OK greyed until a component is picked."""

    _title = "Mirror component"
    _intro = ("Select a component and a mirror plane. The "
              "copy is a true mirror image and follows the "
              "component. Nothing is committed until OK.")
    _form_name = "ModernMirrorPanel"
    _status_name = "ModernMirrorStatus"
    _assembly_name = "ModernMirrorAssembly"
    _verb = "mirror"

    def _build_body(self, layout):
        self._build_component_row(layout, "ModernMirror")
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Mirror plane"))
        self.plane_combo = QtWidgets.QComboBox()
        self.plane_combo.setObjectName("ModernMirrorPlane")
        for plane in MIRROR_PLANES:
            self.plane_combo.addItem("%s plane" % plane, plane)
        self.plane_combo.setCurrentIndex(2)
        self.plane_combo.currentIndexChanged.connect(
            self._on_plane_changed)
        row.addWidget(self.plane_combo, 1)
        layout.addLayout(row)

    def _plane(self):
        return self.plane_combo.currentData()

    def _on_plane_changed(self, *_args):
        if getattr(self, "_closed", True):
            return
        self._sync_preview()
        self._refresh_all()

    def _sync_preview(self):
        if self._assembly is None or self._component is None:
            if self._preview_names:
                self._undo_preview()
            return
        try:
            if self._preview_names:
                mirror = self.doc.getObject(
                    self._preview_names["mirror"])
                datum = _origin_feature(self._assembly, "plane",
                                        self._plane())
                if mirror is None or datum is None:
                    raise AssemblyToolsError(
                        "The mirror preview was lost -- pick "
                        "the component again.")
                mirror.MirrorPlane = (datum, [""])
                self.doc.recompute()
                shape = getattr(mirror, "Shape", None)
                if shape is None or shape.isNull() \
                        or not shape.isValid():
                    raise AssemblyToolsError(
                        "The mirrored copy did not build as "
                        "a valid solid -- try another mirror "
                        "plane.")
            else:
                made = create_component_mirror(
                    self._assembly, self._component,
                    plane=self._plane())
                self._preview_names = {
                    key: obj.Name for key, obj in made.items()}
            self._preview_error = None
        except AssemblyToolsError as exc:
            self._preview_error = str(exc)
            App.Console.PrintWarning(
                "Modern Mirror: %s\n" % exc)
        except Exception as exc:  # noqa: BLE001 - plain words
            self._preview_error = (
                "The mirrored copy could not be built (%s)."
                % exc)
            App.Console.PrintWarning(
                "Modern Mirror: preview failed (%s)\n" % exc)

    def _validation(self):
        base = self._base_validation()
        if base is not None:
            return base
        if not self._preview_names:
            return (["The mirror preview is not built yet."], "")
        summary = (
            "OK creates a mirrored copy of %s across the %s "
            "plane. It is a true mirror image (handedness "
            "flips), follows %s when it moves, and is held in "
            "place so the assembly still solves."
            % (self._component.Label, self._plane(),
               self._component.Label))
        return [], summary

    def _refresh_body(self):
        self._refresh_component_row()
        self.plane_combo.setEnabled(self._assembly is not None)


# ---------------------------------------------------------------------------
# Exploded view + named snapshots (ASM-8)
# ---------------------------------------------------------------------------

EXPLODED_DIRECTIONS = ("+X", "-X", "+Y", "-Y", "+Z", "-Z")


def _stock_view_helpers():
    """(CommandCreateView, CommandCreateSnapshot,
    UtilsAssembly), imported lazily like the joint helpers:
    the stock Assembly modules register with that workbench,
    and this module must stay importable headless.  Both stock
    modules import clean under FreeCADCmd (ASM-14 corpus)."""
    import CommandCreateSnapshot
    import CommandCreateView
    import UtilsAssembly
    return CommandCreateView, CommandCreateSnapshot, UtilsAssembly


def _existing_group(assembly, type_id):
    """The assembly's group of ``type_id``, or None (never
    creates -- opening a panel must not mutate the document
    before the user asks for anything)."""
    if assembly is None:
        return None
    for obj in assembly.OutList:
        if obj.TypeId == type_id:
            return obj
    return None


def exploded_direction_vector(direction):
    """Unit vector for an exploded-step direction, or None."""
    if direction not in EXPLODED_DIRECTIONS:
        return None
    axis = "XYZ".index(direction[1])
    sign = 1.0 if direction[0] == "+" else -1.0
    values = [0.0, 0.0, 0.0]
    values[axis] = sign
    return App.Vector(*values)


def exploded_step_transform(direction, distance):
    """The MovementTransform placement for one step: a pure
    translation of ``distance`` mm along ``direction``."""
    vector = exploded_direction_vector(direction)
    if vector is None:
        return None
    return App.Placement(vector.multiply(float(distance)),
                         App.Rotation())


def _check_exploded_step(assembly, components, direction,
                         distance):
    """Plain-words errors for one exploded step, [] when the
    step is usable.  Distance must be finite and positive --
    the direction carries the sign, so a negative distance is
    refused rather than silently flipping the step."""
    errors = []
    if assembly is None:
        return ["No assembly in this document -- create or "
                "activate one with Assembly tools first."]
    if not components:
        errors.append("Pick at least one component for this "
                      "step.")
    descendants = _assembly_descendants(assembly)
    for comp in components or ():
        if comp is None or comp not in descendants \
                or _is_joint_object(comp) \
                or not hasattr(comp, "Placement"):
            errors.append(
                "%s is not a component in %s."
                % (getattr(comp, "Label", "That pick"),
                   assembly.Label))
    if direction not in EXPLODED_DIRECTIONS:
        errors.append("Choose a direction (+X, -X, +Y, -Y, "
                      "+Z or -Z).")
    try:
        value = float(distance)
    except Exception:
        value = float("nan")
    if not math.isfinite(value) or value <= 0.0:
        errors.append(
            "Type a distance greater than zero -- the "
            "direction carries the sign, so use the opposite "
            "direction to move the other way.")
    return errors


def exploded_step_label(index, components, direction, distance):
    names = ", ".join(comp.Label for comp in components) \
        or "no components"
    return "Step %d: %s %s %g mm" % (
        index + 1, names, direction, float(distance))


def exploded_views(assembly):
    """Exploded-view objects already in ``assembly``."""
    group = _existing_group(assembly, "Assembly::ViewGroup")
    if group is None:
        return []
    return [obj for obj in getattr(group, "Group", ()) or ()
            if hasattr(obj, "Group")]


def _make_exploded_step(assembly, index, components, direction,
                        distance):
    """One stock ExplodedViewStep (Normal move) for the step,
    created in the assembly like the stock panel creates it."""
    CommandCreateView, _snap, _utils = _stock_view_helpers()
    step = assembly.newObject("App::FeaturePython", "Move")
    CommandCreateView.ExplodedViewStep(step, 0)
    if Gui is not None and getattr(step, "ViewObject", None) \
            is not None:
        CommandCreateView.ViewProviderExplodedViewStep(
            step.ViewObject)
    _sync_exploded_step(assembly, step, index, components,
                        direction, distance)
    return step


def _sync_exploded_step(assembly, step, index, components,
                        direction, distance):
    step.Label = exploded_step_label(
        index, components, direction, distance)
    step.References = [assembly,
                       [comp.Name + "." for comp in components]]
    step.MovementTransform = exploded_step_transform(
        direction, distance)
    step.MoveType = "Normal"
    step.purgeTouched()


def create_exploded_view(assembly, steps,
                         label="Exploded view"):
    """Create a guided exploded view in ``assembly``.

    ``steps`` is a list of (components, direction, distance).
    Returns {"view", "steps", "group", "group_created"}: the
    stock ExplodedView recipe object, its step objects, and
    the view group (``group_created`` says whether this call
    created the group, so a cancel can reap it exactly).
    The exploded pose is a recipe only -- this helper does
    not move any component.  Raises AssemblyToolsError in
    plain words; on failure nothing created here is left
    behind."""
    if assembly is None:
        raise AssemblyToolsError(
            "No assembly in this document -- create or "
            "activate one with Assembly tools first.")
    if not steps:
        raise AssemblyToolsError(
            "Add at least one step -- pick components, a "
            "direction and a distance.")
    for index, (components, direction, distance) in \
            enumerate(steps):
        errors = _check_exploded_step(
            assembly, components, direction, distance)
        if errors:
            raise AssemblyToolsError(
                "Step %d: %s" % (index + 1, " ".join(errors)))
    CommandCreateView, _snap, UtilsAssembly = \
        _stock_view_helpers()
    doc = assembly.Document
    group = _existing_group(assembly, "Assembly::ViewGroup")
    group_created = group is None
    if group_created:
        group = UtilsAssembly.getViewGroup(assembly)
    created = []
    try:
        view = group.newObject("App::FeaturePython",
                               "ExplodedView")
        created.append(view)
        CommandCreateView.ExplodedView(view)
        if Gui is not None \
                and getattr(view, "ViewObject", None) is not None:
            CommandCreateView.ViewProviderExplodedView(
                view.ViewObject)
        view.Label = label
        step_objs = []
        for index, (components, direction, distance) in \
                enumerate(steps):
            step = _make_exploded_step(
                assembly, index, components, direction,
                distance)
            created.append(step)
            step_objs.append(step)
        view.Group = step_objs
        for step in step_objs:
            step.Visibility = False
        view.purgeTouched()
    except AssemblyToolsError:
        raise
    except Exception as exc:  # noqa: BLE001 - plain words
        _delete_created(doc, assembly, created)
        if group_created and not getattr(group, "Group", None):
            _delete_created(doc, assembly, [group])
        raise AssemblyToolsError(
            "The exploded view could not be built (%s)." % exc)
    return {"view": view, "steps": step_objs, "group": group,
            "group_created": group_created}


def apply_exploded_steps(steps):
    """Move components to the exploded pose for ``steps``
    (list of (components, direction, distance)), cumulatively
    in step order -- the same arithmetic the stock Normal
    step applies (MovementTransform * Placement), so a step
    moves each of its components by exactly its distance
    along its axis.  Preview only: the caller restores the
    un-exploded placements."""
    for components, direction, distance in steps:
        transform = exploded_step_transform(direction, distance)
        if transform is None:
            continue
        for comp in components:
            comp.Placement = transform.multiply(comp.Placement)
            comp.purgeTouched()


def placements_mismatched(doc, snapshot, tolerance=1e-7):
    """Names in ``snapshot`` ({name: Placement}) whose current
    placement differs by more than ``tolerance`` (mm / rad),
    or whose object is gone.  The honesty check behind both
    panels: never report a pose restored unless this is
    empty."""
    mismatched = []
    for name, placement in (snapshot or {}).items():
        obj = doc.getObject(name)
        if obj is None or not hasattr(obj, "Placement"):
            mismatched.append(name)
            continue
        current = obj.Placement
        if (current.Base.sub(placement.Base).Length
                > tolerance
                or current.Rotation.multiply(
                    placement.Rotation.inverted()).Angle
                > tolerance):
            mismatched.append(name)
    return mismatched


def assembly_snapshots(assembly):
    """Named snapshot objects already in ``assembly``."""
    group = _existing_group(assembly,
                            "Assembly::SnapshotGroup")
    if group is None:
        return []
    return [obj for obj in getattr(group, "Group", ()) or ()
            if hasattr(obj, "Components")
            and hasattr(obj, "Placements")]


def _snapshot_name_problem(assembly, name, exclude=None):
    """Plain-words reason ``name`` cannot name a new snapshot
    in ``assembly``, or None.  Duplicate names are refused so
    the restore list stays unambiguous."""
    text = (name or "").strip()
    if not text:
        return ("Type a name for the snapshot -- the name is "
                "how you will find this pose again.")
    for snap in assembly_snapshots(assembly):
        if snap is not exclude and snap.Label == text:
            return ("A snapshot named %r already exists -- "
                    "choose a different name so the restore "
                    "list stays unambiguous." % text)
    return None


def create_named_snapshot(assembly, name):
    """Create a named snapshot of ``assembly``'s current pose.

    Returns {"snapshot", "group", "group_created"}.  The
    capture is verified against the live placements before
    returning -- a snapshot that does not match the pose it
    claims to bookmark is deleted and reported, never left
    behind looking fine.  Raises AssemblyToolsError in plain
    words."""
    if assembly is None:
        raise AssemblyToolsError(
            "No assembly in this document -- create or "
            "activate one with Assembly tools first.")
    problem = _snapshot_name_problem(assembly, name)
    if problem:
        raise AssemblyToolsError(problem)
    _view, CommandCreateSnapshot, UtilsAssembly = \
        _stock_view_helpers()
    movable = UtilsAssembly.getMovablePartsWithin(
        assembly, partsAsSolid=True)
    movable = [part for part in movable
               if part is not None
               and hasattr(part, "Placement")]
    if not movable:
        raise AssemblyToolsError(
            "%s has no components to snapshot -- insert a "
            "component first." % assembly.Label)
    doc = assembly.Document
    group = _existing_group(assembly,
                            "Assembly::SnapshotGroup")
    group_created = group is None
    if group_created:
        group = UtilsAssembly.getSnapshotGroup(assembly)
    created = []
    try:
        snap = group.newObject("App::FeaturePython", "Snapshot")
        created.append(snap)
        CommandCreateSnapshot.Snapshot(snap)
        if Gui is not None \
                and getattr(snap, "ViewObject", None) is not None:
            CommandCreateSnapshot.ViewProviderSnapshot(
                snap.ViewObject)
        snap.Label = name.strip()
        snap.purgeTouched()
    except AssemblyToolsError:
        raise
    except Exception as exc:  # noqa: BLE001 - plain words
        _delete_created(doc, assembly, created)
        if group_created and not getattr(group, "Group", None):
            _delete_created(doc, assembly, [group])
        raise AssemblyToolsError(
            "The snapshot could not be created (%s)." % exc)
    captured = {}
    for comp, placement in zip(snap.Components,
                               snap.Placements):
        if comp is not None:
            captured[comp.Name] = App.Placement(placement)
    mismatched = placements_mismatched(doc, captured)
    if not captured or mismatched:
        _delete_created(doc, assembly, created)
        if group_created and not getattr(group, "Group", None):
            _delete_created(doc, assembly, [group])
        raise AssemblyToolsError(
            "The snapshot did not capture the current pose "
            "exactly, so it was not kept. Nothing was "
            "changed.")
    return {"snapshot": snap, "group": group,
            "group_created": group_created}


def snapshot_captured_placements(snapshot):
    """{name: Placement} a snapshot claims to restore."""
    captured = {}
    components = getattr(snapshot, "Components", ()) or ()
    placements = getattr(snapshot, "Placements", ()) or ()
    for comp, placement in zip(components, placements):
        if comp is not None:
            captured[comp.Name] = App.Placement(placement)
    return captured


def restore_snapshot_verified(assembly, snapshot):
    """Restore ``snapshot`` and verify the result honestly.

    Applies the captured placements/visibility, re-solves
    when the snapshot asks for it (stock SolveOnActivation),
    then checks every captured component actually sits at
    its captured placement.  Returns {"ok", "message",
    "mismatched"} -- ok is True only when the pose matches;
    a joint/solve that pulls a part away, a deleted
    component, or a malformed snapshot all report plainly
    instead of claiming success."""
    label = getattr(snapshot, "Label", "Snapshot")
    if assembly is None or snapshot is None:
        return {"ok": False, "mismatched": [],
                "message": "Choose a snapshot to restore."}
    components = list(getattr(snapshot, "Components", ())
                      or ())
    placements = list(getattr(snapshot, "Placements", ())
                      or ())
    visibilities = list(getattr(snapshot, "Visibilities", ())
                        or ())
    if not components or len(components) != len(placements) \
            or len(components) != len(visibilities):
        return {"ok": False, "mismatched": [],
                "message": (
                    "Snapshot %r is incomplete -- it does not "
                    "hold a placement and visibility for every "
                    "component it names, so nothing was "
                    "restored." % label)}
    descendants = _assembly_descendants(assembly)
    missing = [comp for comp in components
               if comp is None or comp not in descendants]
    if missing:
        return {"ok": False,
                "mismatched": [getattr(comp, "Name", "?")
                               for comp in missing],
                "message": (
                    "Snapshot %r names a component that is no "
                    "longer in %s, so it was not restored."
                    % (label, assembly.Label))}
    try:
        for comp, placement, visible in zip(
                components, placements, visibilities):
            comp.Placement = App.Placement(placement)
            comp.Visibility = bool(visible)
            comp.purgeTouched()
        if getattr(snapshot, "SolveOnActivation", True):
            assembly.recompute()
            # recompute alone may not re-solve in the Gui
            # (nothing touched); SolveOnActivation means the
            # joints get their say before we verify.
            assembly.solve()
    except Exception as exc:  # noqa: BLE001 - plain words
        return {"ok": False, "mismatched": [],
                "message": (
                    "Restoring %r failed (%s). The pose was "
                    "not restored." % (label, exc))}
    captured = snapshot_captured_placements(snapshot)
    mismatched = placements_mismatched(
        assembly.Document, captured)
    wrong_visibility = [
        comp.Label for comp, visible in zip(
            components, visibilities)
        if bool(comp.Visibility) != bool(visible)]
    if mismatched or wrong_visibility:
        names = []
        for name in mismatched:
            obj = assembly.Document.getObject(name)
            names.append(obj.Label if obj is not None else name)
        names.extend(wrong_visibility)
        return {"ok": False, "mismatched": mismatched,
                "message": (
                    "Snapshot %r did not restore exactly: %s "
                    "ended up somewhere else -- the assembly "
                    "joints/solve moved it after the snapshot "
                    "pose was applied. This is not the "
                    "snapshot pose."
                    % (label, ", ".join(sorted(set(names)))))}
    return {"ok": True, "mismatched": [],
            "message": (
                "Snapshot %r restored -- every component "
                "verified at its captured placement." % label)}


class GuidedExplodedPanel(_ComponentPickPanel):
    """Guided exploded-view panel (ASM-8).

    Steps are built inside the panel: pick components for the
    current step, choose a direction and a distance (panel
    field or F6 in-canvas input), add more steps from the
    step list.  The preview moves components to the exploded
    pose live; the exploded pose is a recipe, so OK saves
    the steps and restores the un-exploded placements
    exactly (verified before commit), and Cancel leaves
    placements untouched.  Opens empty and waits; OK greyed
    until every step is valid.  Axis directions only -- the
    stock panel keeps the dragger/radial flow."""

    _title = "Exploded view"
    _intro = ("Pick components for each step, choose a "
              "direction and a distance. The exploded pose "
              "is a recipe: OK saves the steps and puts "
              "every component back exactly where it was. "
              "Cancel leaves placements untouched.")
    _form_name = "ModernExplodedPanel"
    _status_name = "ModernExplodedStatus"
    _assembly_name = "ModernExplodedAssembly"

    def __init__(self, doc, assembly=None,
                 command_name="Exploded view",
                 panel_kind="assembly_exploded"):
        self._steps = [self._empty_step()]
        self._current = 0
        self._preview_view_name = None
        self._preview_step_names = []
        self._created_group_name = None
        self._preview_error = None
        self._incanvas_box = None
        self._last_pick_pnt = None
        super().__init__(doc, assembly=assembly,
                         command_name=command_name,
                         panel_kind=panel_kind)
        self._refresh_all()
        self._arm_form_destroyed_hook()

    @staticmethod
    def _empty_step():
        return {"components": [], "direction": "+Z",
                "distance": 25.0}

    def _step(self):
        return self._steps[self._current]

    # -- form ---------------------------------------------------------
    def _build_body(self, layout):
        self._register_pick_rows([
            {"name": "components", "button": "component_btn",
             "label": lambda _p: "Select"},
        ])
        row = QtWidgets.QHBoxLayout()
        self.component_label = QtWidgets.QLabel(
            "Step components: not picked")
        self.component_label.setObjectName(
            "ModernExplodedComponentLabel")
        self.component_label.setWordWrap(True)
        row.addWidget(self.component_label, 1)
        self.component_btn = QtWidgets.QPushButton("Select")
        self.component_btn.setObjectName(
            "ModernExplodedComponentSelect")
        self.component_btn.setCheckable(True)
        row.addWidget(self.component_btn)
        self.component_clear = QtWidgets.QPushButton("Clear")
        self.component_clear.setObjectName(
            "ModernExplodedComponentClear")
        self.component_clear.clicked.connect(
            lambda _checked=False: self._clear_components())
        row.addWidget(self.component_clear)
        layout.addLayout(row)
        self._connect_pick_row_button("components",
                                      self.component_btn)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Direction"))
        self.direction_combo = QtWidgets.QComboBox()
        self.direction_combo.setObjectName(
            "ModernExplodedDirection")
        for direction in EXPLODED_DIRECTIONS:
            self.direction_combo.addItem(
                "%s axis" % direction, direction)
        self.direction_combo.setCurrentIndex(
            EXPLODED_DIRECTIONS.index("+Z"))
        self.direction_combo.currentIndexChanged.connect(
            self._on_fields_changed)
        row.addWidget(self.direction_combo, 1)
        row.addWidget(QtWidgets.QLabel("Distance"))
        self.distance_spin = QtWidgets.QDoubleSpinBox()
        self.distance_spin.setObjectName(
            "ModernExplodedDistance")
        self.distance_spin.setRange(-100000.0, 100000.0)
        self.distance_spin.setDecimals(3)
        self.distance_spin.setValue(25.0)
        self.distance_spin.valueChanged.connect(
            self._on_fields_changed)
        row.addWidget(self.distance_spin)
        row.addWidget(QtWidgets.QLabel("mm"))
        self.incanvas_btn = QtWidgets.QPushButton(
            "Type in canvas")
        self.incanvas_btn.setObjectName(
            "ModernExplodedInCanvas")
        self.incanvas_btn.setToolTip(
            "Show the in-canvas numeric input for the step "
            "distance")
        self.incanvas_btn.clicked.connect(
            lambda _checked=False:
                self._show_distance_incanvas())
        row.addWidget(self.incanvas_btn)
        layout.addLayout(row)
        layout.addWidget(QtWidgets.QLabel("Steps:"))
        self.step_list = QtWidgets.QListWidget()
        self.step_list.setObjectName("ModernExplodedSteps")
        self.step_list.setMaximumHeight(110)
        self.step_list.currentRowChanged.connect(
            self._on_step_selected)
        layout.addWidget(self.step_list)
        row = QtWidgets.QHBoxLayout()
        self.add_step_btn = QtWidgets.QPushButton("Add step")
        self.add_step_btn.setObjectName(
            "ModernExplodedAddStep")
        self.add_step_btn.clicked.connect(
            lambda _checked=False: self._add_step())
        row.addWidget(self.add_step_btn)
        self.remove_step_btn = QtWidgets.QPushButton(
            "Remove step")
        self.remove_step_btn.setObjectName(
            "ModernExplodedRemoveStep")
        self.remove_step_btn.clicked.connect(
            lambda _checked=False: self._remove_step())
        row.addWidget(self.remove_step_btn)
        row.addStretch(1)
        layout.addLayout(row)

    # -- model ----------------------------------------------------------
    def _reset_picks(self):
        self._steps = [self._empty_step()]
        self._current = 0
        self._preview_error = None
        self._load_step_fields()

    def _load_step_fields(self):
        step = self._step()
        self.direction_combo.blockSignals(True)
        self.direction_combo.setCurrentIndex(
            EXPLODED_DIRECTIONS.index(step["direction"]))
        self.direction_combo.blockSignals(False)
        self.distance_spin.blockSignals(True)
        self.distance_spin.setValue(step["distance"])
        self.distance_spin.blockSignals(False)

    def _read_step_fields(self):
        step = self._step()
        step["direction"] = self.direction_combo.currentData()
        step["distance"] = float(self.distance_spin.value())

    def _valid_steps(self):
        """[(components, direction, distance)] for steps that
        can preview (components picked, distance usable)."""
        out = []
        for step in self._steps:
            if step["components"] and not _check_exploded_step(
                    self._assembly, step["components"],
                    step["direction"], step["distance"]):
                out.append((list(step["components"]),
                            step["direction"],
                            step["distance"]))
        return out

    def _on_fields_changed(self, *_args):
        if getattr(self, "_closed", True):
            return
        self._read_step_fields()
        self._refusal = None
        self._sync_preview()
        self._refresh_all()

    def _add_step(self):
        self._read_step_fields()
        self._steps.append(self._empty_step())
        self._current = len(self._steps) - 1
        self._load_step_fields()
        self._refusal = None
        self._sync_selection([])
        self._sync_preview()
        self._refresh_all()

    def _remove_step(self):
        if len(self._steps) == 1:
            self._steps = [self._empty_step()]
            self._current = 0
        else:
            del self._steps[self._current]
            self._current = min(self._current,
                                len(self._steps) - 1)
        self._load_step_fields()
        self._refusal = None
        self._sync_selection(self._step()["components"])
        self._sync_preview()
        self._refresh_all()

    def _on_step_selected(self, row):
        if getattr(self, "_closed", True) or row < 0 \
                or row == self._current \
                or row >= len(self._steps):
            return
        self._read_step_fields()
        self._current = row
        self._load_step_fields()
        self._refusal = None
        self._sync_selection(self._step()["components"])
        self._refresh_all()

    def _clear_components(self):
        self._step()["components"] = []
        self._refusal = None
        self._sync_selection([])
        self._sync_preview()
        self._refresh_all()

    # -- picking --------------------------------------------------------
    def _on_selection_pick(self, doc_name, obj_name, sub, pnt):
        if pnt is not None:
            self._last_pick_pnt = pnt
        return super()._on_selection_pick(
            doc_name, obj_name, sub, pnt)

    def _accept_pick(self, comp, doc_name, obj_name, sub):
        step = self._step()
        if comp in step["components"]:
            return self._refuse_pick(
                "%s is already in step %d -- pick another "
                "component, or unpick it to remove it."
                % (comp.Label, self._current + 1),
                doc_name, obj_name, sub)
        step["components"].append(comp)
        self._refusal = None
        self._sync_preview()
        self._sync_selection(step["components"])
        self._refresh_all()
        return True

    def _on_selection_unpick(self, doc_name, obj_name, sub):
        if self._closed or self._applying:
            return
        comp, _refusal = self._picked_component(
            doc_name, obj_name, sub)
        step = self._step()
        if comp is not None and comp in step["components"]:
            step["components"].remove(comp)
            self._refusal = None
            self._sync_preview()
            self._refresh_all()

    # -- preview ----------------------------------------------------------
    def _undo_preview(self):
        names = list(self._preview_step_names)
        if self._preview_view_name:
            names.append(self._preview_view_name)
        if self._created_group_name:
            group = self.doc.getObject(self._created_group_name)
            if group is not None \
                    and not getattr(group, "Group", None):
                names.append(self._created_group_name)
        self._preview_step_names = []
        self._preview_view_name = None
        self._created_group_name = None
        if not names:
            return
        snapshot = [obj.Name for obj in
                    getattr(self._assembly, "Group", ()) or ()]
        for name in names:
            obj = self.doc.getObject(name)
            if obj is not None and self._scrub_rollback(obj):
                try:
                    self.doc.removeObject(name)
                except Exception as exc:  # noqa: BLE001
                    App.Console.PrintWarning(
                        "Modern Exploded: preview delete "
                        "failed (%s)\n" % exc)
        _restore_assembly_group(self.doc, self._assembly,
                                snapshot)

    def _sync_preview(self):
        if self._assembly is None:
            return
        # Preview always starts from the exact un-exploded
        # pose, then applies every valid step cumulatively.
        restore_placements(self.doc, self._snapshot)
        steps = self._valid_steps()
        if not steps:
            if self._preview_view_name:
                self._undo_preview()
            self._preview_error = None
            return
        try:
            if self._preview_view_name is None:
                made = create_exploded_view(self._assembly,
                                            steps)
                self._preview_view_name = made["view"].Name
                self._preview_step_names = [
                    step.Name for step in made["steps"]]
                if made["group_created"]:
                    self._created_group_name = \
                        made["group"].Name
            else:
                view = self.doc.getObject(
                    self._preview_view_name)
                if view is None:
                    raise AssemblyToolsError(
                        "The exploded-view preview was lost "
                        "-- pick the components again.")
                while len(self._preview_step_names) < len(steps):
                    step = _make_exploded_step(
                        self._assembly,
                        len(self._preview_step_names),
                        steps[len(self._preview_step_names)][0],
                        steps[len(self._preview_step_names)][1],
                        steps[len(self._preview_step_names)][2])
                    self._preview_step_names.append(step.Name)
                while len(self._preview_step_names) > len(steps):
                    name = self._preview_step_names.pop()
                    obj = self.doc.getObject(name)
                    if obj is not None \
                            and self._scrub_rollback(obj):
                        self.doc.removeObject(name)
                step_objs = []
                for index, (components, direction,
                            distance) in enumerate(steps):
                    step = self.doc.getObject(
                        self._preview_step_names[index])
                    _sync_exploded_step(
                        self._assembly, step, index,
                        components, direction, distance)
                    step.Visibility = False
                    step_objs.append(step)
                view.Group = step_objs
                view.purgeTouched()
            apply_exploded_steps(steps)
            self._preview_error = None
        except AssemblyToolsError as exc:
            self._preview_error = str(exc)
            App.Console.PrintWarning(
                "Modern Exploded: %s\n" % exc)
        except Exception as exc:  # noqa: BLE001 - plain words
            self._preview_error = (
                "The exploded preview could not be built "
                "(%s)." % exc)
            App.Console.PrintWarning(
                "Modern Exploded: preview failed (%s)\n" % exc)

    # -- F6 in-canvas distance -------------------------------------------
    def _incanvas_tools(self):
        try:
            import ModernDisplaySketch as Sketch
            return (Sketch.DimensionValueBox,
                    Sketch._to_gl_local, Sketch._gl_widget,
                    Sketch.parse_dimension_value)
        except Exception:
            return None

    def _show_distance_incanvas(self):
        """Show the shared in-canvas input for the current
        step distance.  True when showing; False falls back
        to the panel field (stated, never silent)."""
        tools = self._incanvas_tools()
        if tools is None or Gui is None:
            self._refusal = (
                "The in-canvas input is not available here "
                "-- type the distance in the panel field.")
            self._refresh_all()
            return False
        _Box, to_gl, gl_widget, _parse = tools
        try:
            gl = gl_widget()
        except Exception:
            gl = None
        if gl is None:
            self._refusal = (
                "The in-canvas input needs the 3D view -- "
                "type the distance in the panel field.")
            self._refresh_all()
            return False
        box = self._incanvas_box
        if box is None:
            try:
                box = _Box(gl)
                self._incanvas_box = box
            except Exception:
                self._refusal = (
                    "The in-canvas input could not open -- "
                    "type the distance in the panel field.")
                self._refresh_all()
                return False
        anchor = None
        if self._last_pick_pnt is not None:
            try:
                anchor = to_gl(App.Vector(self._last_pick_pnt))
            except Exception:
                anchor = None
        if anchor is None:
            anchor = QtCore.QPoint(gl.width() // 2,
                                   gl.height() // 2)
        box.on_commit = self._distance_incanvas_commit
        box.on_cancel = self._hide_incanvas_input
        try:
            box.show_for(
                [("distance", "Distance",
                  float(self.distance_spin.value()), "mm",
                  True)],
                "Exploded step distance",
                "Type the distance, Enter to commit, Esc "
                "to cancel.",
                anchor, "dimension")
        except Exception:
            self._refusal = (
                "The in-canvas input could not open -- type "
                "the distance in the panel field.")
            self._refresh_all()
            return False
        return True

    def _hide_incanvas_input(self):
        box = getattr(self, "_incanvas_box", None)
        if box is None:
            return
        try:
            box.on_commit = None
            box.on_cancel = None
            box.hide()
        except Exception as exc:  # noqa: BLE001 - warn
            App.Console.PrintWarning(
                "Modern Exploded: hiding in-canvas input "
                "failed (%s)\n" % exc)

    def _distance_incanvas_commit(self, _values):
        box = self._incanvas_box
        raw = {}
        try:
            raw = box.read_typed_raw() if box else {}
        except Exception:
            raw = {}
        tools = self._incanvas_tools()
        parse = tools[3] if tools else None
        text = (raw or {}).get("distance", "")
        value = parse(text) if parse else None
        if value is None:
            message = (
                "%r is not a positive distance -- type the "
                "distance as a number greater than zero. "
                "Nothing was written." % text)
            self._refusal = message
            if box is not None:
                try:
                    box._mark_valid("distance", False)
                    box.set_hint(message)
                except Exception as exc:  # noqa: BLE001
                    App.Console.PrintWarning(
                        "Modern Exploded: in-canvas refusal "
                        "failed (%s)\n" % exc)
            self._refresh_all()
            return
        self.distance_spin.setValue(float(value))
        self._hide_incanvas_input()

    # -- validation / accept ----------------------------------------------
    def _validation(self):
        if self._assembly is None:
            return (["No assembly in this document -- create "
                     "or activate one with Assembly tools "
                     "first."], "")
        if self._preview_error:
            return ([self._preview_error], "")
        messages = []
        for index, step in enumerate(self._steps):
            if not step["components"]:
                if len(self._steps) == 1:
                    messages.append(
                        "Select components in the canvas for "
                        "step 1, then set its direction and "
                        "distance.")
                else:
                    messages.append(
                        "Step %d has no components -- pick "
                        "components for it or remove the step."
                        % (index + 1))
                continue
            for error in _check_exploded_step(
                    self._assembly, step["components"],
                    step["direction"], step["distance"]):
                messages.append("Step %d: %s"
                                % (index + 1, error))
        if messages:
            return messages, ""
        if not self._preview_view_name:
            return (["The exploded preview is not built "
                     "yet."], "")
        summary = (
            "OK saves this exploded view (%s) as a recipe "
            "and puts every component back at its exact "
            "un-exploded placement. Double-click the "
            "exploded view in the tree to see the exploded "
            "pose again. Cancel leaves placements "
            "untouched."
            % "; ".join(
                exploded_step_label(
                    index, step["components"],
                    step["direction"], step["distance"])
                for index, step in enumerate(self._steps)))
        return [], summary

    def _refresh_body(self):
        has_assembly = self._assembly is not None
        step = self._step()
        self.component_label.setText(
            "Step %d components: %s"
            % (self._current + 1,
               ", ".join(comp.Label
                         for comp in step["components"])
               or "not picked"))
        self.component_btn.setEnabled(has_assembly)
        self.component_btn.setChecked(has_assembly)
        self.component_clear.setEnabled(
            has_assembly and bool(step["components"]))
        for widget in (self.direction_combo,
                       self.distance_spin, self.incanvas_btn,
                       self.step_list, self.add_step_btn,
                       self.remove_step_btn):
            widget.setEnabled(has_assembly)
        self.step_list.blockSignals(True)
        self.step_list.clear()
        for index, item in enumerate(self._steps):
            if item["components"]:
                text = exploded_step_label(
                    index, item["components"],
                    item["direction"], item["distance"])
            else:
                text = "Step %d: pick components" % (index + 1)
            self.step_list.addItem(text)
        self.step_list.setCurrentRow(self._current)
        self.step_list.blockSignals(False)

    def _result_object(self):
        if self._preview_view_name:
            return self.doc.getObject(self._preview_view_name)
        return self._assembly

    def accept(self):
        if self._closed:
            return False
        observer = getattr(self, "_observer", None)
        if observer is not None:
            observer.flush_queued()
        self._read_step_fields()
        self._sync_preview()
        messages, _summary = self._validation()
        if messages:
            self._refusal = None
            self._refresh_all()
            return False
        # Recipe, not a pose: restore the exact un-exploded
        # placements and verify before committing anything.
        restore_placements(self.doc, self._snapshot)
        mismatched = placements_mismatched(
            self.doc, self._snapshot, tolerance=1e-9)
        if mismatched:
            names = []
            for name in mismatched:
                obj = self.doc.getObject(name)
                names.append(obj.Label if obj is not None
                             else name)
            self._refusal = (
                "The components could not be put back "
                "exactly (%s), so the exploded view was not "
                "saved. Cancel returns to the pose before "
                "this panel." % ", ".join(names))
            self._sync_preview()
            self._refresh_all()
            return False
        for name in self._preview_step_names:
            step = self.doc.getObject(name)
            if step is not None:
                step.Visibility = False
                step.purgeTouched()
        if not self._commit_open_transaction_or_refuse():
            return False
        self._accepted = True
        self._teardown()
        # Select the assembly, not the exploded view:
        # selecting the view object temporarily explodes the
        # pose (stock selection behaviour), which would undo
        # the exact restore this accept just verified.
        if self._assembly is not None and Gui is not None:
            try:
                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(self._assembly)
            except Exception as exc:  # noqa: BLE001 - warn
                App.Console.PrintWarning(
                    "Modern Exploded: selecting the assembly "
                    "failed (%s)\n" % exc)
        return True


class GuidedSnapshotPanel(_ComponentPickPanel):
    """Guided named-snapshot panel (ASM-8).

    Create mode: type a name, OK saves a snapshot of the
    current pose under that name (capture verified).  Restore
    mode: pick a snapshot from the list; the restore is
    previewed live and verified -- OK keeps the restored
    pose only when every component verified at its captured
    placement, otherwise OK stays greyed and the status says
    plainly that the pose did not restore exactly.  Cancel
    returns to the pose before the panel either way.  A
    snapshot is a pose bookmark, not a configuration table.
    Opens empty and waits; OK greyed until valid."""

    _title = "Snapshot"
    _intro = ("Save the current pose under a name, or "
              "restore a saved pose. A snapshot is a pose "
              "bookmark, not a configuration table. "
              "Restores are verified before OK can keep "
              "them; Cancel returns to the pose before this "
              "panel.")
    _form_name = "ModernSnapshotPanel"
    _status_name = "ModernSnapshotStatus"
    _assembly_name = "ModernSnapshotAssembly"

    def __init__(self, doc, assembly=None,
                 command_name="Snapshot",
                 panel_kind="assembly_snapshot"):
        self._preview_snapshot_name = None
        self._created_group_name = None
        self._preview_error = None
        self._restore_result = None
        self._selected_snapshot_name = None
        super().__init__(doc, assembly=assembly,
                         command_name=command_name,
                         panel_kind=panel_kind)
        self._rebuild_snapshot_list()
        self._refresh_all()
        self._arm_form_destroyed_hook()

    def _mode(self):
        return self.mode_combo.currentData()

    # -- form ---------------------------------------------------------
    def _build_body(self, layout):
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Action"))
        self.mode_combo = QtWidgets.QComboBox()
        self.mode_combo.setObjectName("ModernSnapshotMode")
        self.mode_combo.addItem("Create snapshot", "create")
        self.mode_combo.addItem("Restore snapshot", "restore")
        self.mode_combo.currentIndexChanged.connect(
            self._on_mode_changed)
        row.addWidget(self.mode_combo, 1)
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Name"))
        self.name_edit = QtWidgets.QLineEdit()
        self.name_edit.setObjectName("ModernSnapshotName")
        self.name_edit.setPlaceholderText(
            "Name for this pose, e.g. Home pose")
        self.name_edit.textChanged.connect(
            self._on_name_changed)
        row.addWidget(self.name_edit, 1)
        layout.addLayout(row)
        layout.addWidget(QtWidgets.QLabel("Saved snapshots:"))
        self.snapshot_list = QtWidgets.QListWidget()
        self.snapshot_list.setObjectName(
            "ModernSnapshotList")
        self.snapshot_list.setMaximumHeight(110)
        self.snapshot_list.currentRowChanged.connect(
            self._on_snapshot_selected)
        layout.addWidget(self.snapshot_list)

    # -- model ----------------------------------------------------------
    def _reset_picks(self):
        self._preview_error = None
        self._restore_result = None
        self._selected_snapshot_name = None
        if hasattr(self, "snapshot_list"):
            self._rebuild_snapshot_list()

    def _rebuild_snapshot_list(self):
        self.snapshot_list.blockSignals(True)
        self.snapshot_list.clear()
        for snap in assembly_snapshots(self._assembly):
            item = QtWidgets.QListWidgetItem(snap.Label)
            item.setData(QtCore.Qt.ItemDataRole.UserRole,
                         snap.Name)
            self.snapshot_list.addItem(item)
        self.snapshot_list.setCurrentRow(-1)
        self.snapshot_list.blockSignals(False)

    def _selected_snapshot(self):
        if not self._selected_snapshot_name:
            return None
        return self.doc.getObject(
            self._selected_snapshot_name)

    def _on_mode_changed(self, *_args):
        if getattr(self, "_closed", True):
            return
        self._undo_preview()
        restore_placements(self.doc, self._snapshot)
        self._restore_result = None
        self._selected_snapshot_name = None
        self._preview_error = None
        self._refusal = None
        self._rebuild_snapshot_list()
        self._sync_preview()
        self._refresh_all()

    def _on_name_changed(self, *_args):
        if getattr(self, "_closed", True):
            return
        self._refusal = None
        self._sync_preview()
        self._refresh_all()

    def _on_snapshot_selected(self, row):
        if getattr(self, "_closed", True):
            return
        item = self.snapshot_list.item(row) if row >= 0 \
            else None
        self._selected_snapshot_name = (
            item.data(QtCore.Qt.ItemDataRole.UserRole)
            if item is not None else None)
        self._refusal = None
        self._sync_preview()
        self._refresh_all()

    def _accept_pick(self, comp, doc_name, obj_name, sub):
        return self._refuse_pick(
            "The snapshot panel does not pick components -- "
            "type a name to save this pose, or choose a "
            "saved snapshot to restore it.",
            doc_name, obj_name, sub)

    # -- preview ----------------------------------------------------------
    def _undo_preview(self):
        names = []
        if self._preview_snapshot_name:
            names.append(self._preview_snapshot_name)
        if self._created_group_name:
            group = self.doc.getObject(self._created_group_name)
            if group is not None \
                    and not getattr(group, "Group", None):
                names.append(self._created_group_name)
        self._preview_snapshot_name = None
        self._created_group_name = None
        if not names:
            return
        snapshot = [obj.Name for obj in
                    getattr(self._assembly, "Group", ()) or ()]
        for name in names:
            obj = self.doc.getObject(name)
            if obj is not None and self._scrub_rollback(obj):
                try:
                    self.doc.removeObject(name)
                except Exception as exc:  # noqa: BLE001
                    App.Console.PrintWarning(
                        "Modern Snapshot: preview delete "
                        "failed (%s)\n" % exc)
        _restore_assembly_group(self.doc, self._assembly,
                                snapshot)

    def _sync_preview(self):
        if self._assembly is None:
            return
        if self._mode() == "create":
            self._restore_result = None
            name = self.name_edit.text().strip()
            problem = _snapshot_name_problem(
                self._assembly, name,
                exclude=self.doc.getObject(
                    self._preview_snapshot_name or ""))
            if problem:
                if self._preview_snapshot_name:
                    self._undo_preview()
                self._preview_error = None
                return
            try:
                if self._preview_snapshot_name:
                    snap = self.doc.getObject(
                        self._preview_snapshot_name)
                    if snap is None:
                        raise AssemblyToolsError(
                            "The snapshot preview was lost "
                            "-- type the name again.")
                    snap.Label = name
                    snap.purgeTouched()
                else:
                    made = create_named_snapshot(
                        self._assembly, name)
                    self._preview_snapshot_name = \
                        made["snapshot"].Name
                    if made["group_created"]:
                        self._created_group_name = \
                            made["group"].Name
                self._preview_error = None
            except AssemblyToolsError as exc:
                self._preview_error = str(exc)
                App.Console.PrintWarning(
                    "Modern Snapshot: %s\n" % exc)
            except Exception as exc:  # noqa: BLE001
                self._preview_error = (
                    "The snapshot could not be created "
                    "(%s)." % exc)
                App.Console.PrintWarning(
                    "Modern Snapshot: preview failed (%s)\n"
                    % exc)
            return
        # Restore mode: preview from the exact pre-panel pose.
        restore_placements(self.doc, self._snapshot)
        snap = self._selected_snapshot()
        if snap is None:
            self._restore_result = None
            return
        self._restore_result = restore_snapshot_verified(
            self._assembly, snap)

    # -- validation / accept ----------------------------------------------
    def _validation(self):
        if self._assembly is None:
            return (["No assembly in this document -- create "
                     "or activate one with Assembly tools "
                     "first."], "")
        if self._preview_error:
            return ([self._preview_error], "")
        if self._mode() == "create":
            problem = _snapshot_name_problem(
                self._assembly, self.name_edit.text(),
                exclude=self.doc.getObject(
                    self._preview_snapshot_name or ""))
            if problem:
                return ([problem], "")
            if not self._preview_snapshot_name:
                return (["The snapshot preview is not built "
                         "yet."], "")
            summary = (
                "OK saves the current pose as snapshot %r. "
                "Cancel saves nothing."
                % self.name_edit.text().strip())
            return [], summary
        snapshots = assembly_snapshots(self._assembly)
        if not snapshots:
            return (["No snapshots saved for %s yet -- "
                     "create one first, then restore it "
                     "from this list." % self._assembly.Label],
                    "")
        snap = self._selected_snapshot()
        if snap is None:
            return (["Choose a snapshot from the list to "
                     "preview restoring it."], "")
        result = self._restore_result
        if result is None:
            return (["The restore preview is not built "
                     "yet."], "")
        if not result["ok"]:
            return ([result["message"]
                     + " OK stays greyed; Cancel returns "
                       "to the pose before this panel."], "")
        summary = (
            "%s OK keeps this pose; Cancel returns to the "
            "pose before this panel." % result["message"])
        return [], summary

    def _refresh_body(self):
        has_assembly = self._assembly is not None
        create = self._mode() == "create"
        self.mode_combo.setEnabled(has_assembly)
        self.name_edit.setEnabled(has_assembly and create)
        self.snapshot_list.setEnabled(
            has_assembly and not create)

    def _result_object(self):
        if self._mode() == "create" \
                and self._preview_snapshot_name:
            return self.doc.getObject(
                self._preview_snapshot_name)
        return self._selected_snapshot() or self._assembly

    def accept(self):
        if self._closed:
            return False
        observer = getattr(self, "_observer", None)
        if observer is not None:
            observer.flush_queued()
        self._sync_preview()
        messages, _summary = self._validation()
        if messages:
            self._refusal = None
            self._refresh_all()
            return False
        if self._mode() == "create":
            snap = self.doc.getObject(
                self._preview_snapshot_name or "")
            captured = snapshot_captured_placements(snap) \
                if snap is not None else {}
            if not captured or placements_mismatched(
                    self.doc, captured):
                self._refusal = (
                    "The snapshot no longer matches the "
                    "current pose, so it was not saved. "
                    "Cancel saves nothing.")
                self._refresh_all()
                return False
        else:
            snap = self._selected_snapshot()
            captured = snapshot_captured_placements(snap) \
                if snap is not None else {}
            if not captured or placements_mismatched(
                    self.doc, captured):
                self._refusal = (
                    "The current pose no longer matches "
                    "snapshot %r, so OK will not claim it "
                    "restored. Cancel returns to the pose "
                    "before this panel."
                    % (snap.Label if snap is not None
                       else ""))
                self._refresh_all()
                return False
        if not self._commit_open_transaction_or_refuse():
            return False
        self._accepted = True
        result = self._result_object()
        self._teardown()
        if result is not None and Gui is not None:
            try:
                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(result)
            except Exception as exc:  # noqa: BLE001 - warn
                App.Console.PrintWarning(
                    "Modern Snapshot: selecting the result "
                    "failed (%s)\n" % exc)
        return True



# ---------------------------------------------------------------------------
# Bill of materials + isolate (ASM-9)
# ---------------------------------------------------------------------------
# BOM: the preview table is the real BomObject sheet, created
# inside the panel transaction and read back cell by cell, so the
# preview the user sees is exactly what OK commits (Cancel reaps
# it).  Quantities aggregate identical components in the App
# layer: pattern elements are counted (the seed component is
# represented by its elements, never double-counted), suppressed
# elements are excluded, and a mirrored copy aggregates with
# other mirrors of its source, never with the original.  The
# panel states the suppressed count instead of hiding it.
#
# Isolate: picking a component hides every other top-level
# component as a live preview; Cancel restores the visibility
# snapshot taken when the panel opened, exactly.  OK keeps the
# isolation, and the way back is the same entry: reopening
# Isolate component offers "Show all components" whenever
# anything is hidden, so the user is never stranded in a
# hidden-everything state with no obvious return.

BOM_COLUMNS = ("Index", "Name", "Description", "File Name",
               "Quantity")


def _bom_column_problem(columns):
    """Plain-words problem with a BOM column list, or None."""
    if not columns:
        return ("Choose at least the Name and Quantity "
                "columns.")
    seen = set()
    for column in columns:
        name = (column or "").strip()
        if not name:
            return "Column names cannot be empty."
        if name in seen:
            return ("Column %r is listed twice -- remove the "
                    "duplicate." % name)
        seen.add(name)
    for required in ("Name", "Quantity"):
        if required not in seen:
            return ("The %s column is needed -- without it the "
                    "parts list cannot %s."
                    % (required,
                       "name its parts" if required == "Name"
                       else "count them"))
    return None


def bom_group(assembly, create=False):
    """The assembly's Bills of Materials group, or None.
    ``create`` makes it (the caller owns the transaction)."""
    if assembly is None:
        return None
    for obj in getattr(assembly, "Group", ()) or ():
        if obj.TypeId == "Assembly::BomGroup":
            return obj
    if create:
        return assembly.newObject(
            "Assembly::BomGroup", "Bills of Materials")
    return None


def create_bom(assembly, columns=None, only_parts=False,
               detail_parts=True, detail_subassemblies=True):
    """Create a bill of materials for ``assembly`` and recompute
    it.  Returns {"bom", "group", "group_created"}; raises
    AssemblyToolsError in plain words.  Headless-safe."""
    if assembly is None:
        raise AssemblyToolsError(
            "No assembly in this document -- create or "
            "activate one with Assembly tools first.")
    columns = list(columns or BOM_COLUMNS)
    problem = _bom_column_problem(columns)
    if problem:
        raise AssemblyToolsError(problem)
    group = bom_group(assembly)
    group_created = group is None
    if group_created:
        group = bom_group(assembly, create=True)
    bom = group.newObject(
        "Assembly::BomObject", "Bill of Materials")
    bom.columnsNames = columns
    bom.onlyParts = bool(only_parts)
    bom.detailParts = bool(detail_parts)
    bom.detailSubAssemblies = bool(detail_subassemblies)
    assembly.Document.recompute()
    return {"bom": bom, "group": group,
            "group_created": group_created}


def bom_sheet_rows(bom):
    """The BOM sheet as a list of row tuples (header first),
    read cell by cell -- the preview/commit comparison and the
    panel table both use this, so they cannot drift."""
    if bom is None:
        return []
    columns = list(getattr(bom, "columnsNames", ()) or ())
    rows = []
    for row_index in range(1, 10000):
        values = []
        for col_index in range(len(columns)):
            address = "%s%d" % (
                chr(ord("A") + col_index), row_index)
            try:
                text = bom.getContents(address) or ""
            except Exception:
                text = ""
            if text.startswith("'"):
                text = text[1:]
            values.append(text)
        if not any(values):
            break
        rows.append(tuple(values))
    return rows


def bom_suppressed_pattern_elements(assembly):
    """Suppressed pattern elements in ``assembly`` (direct
    children): excluded from the BOM quantities, stated in the
    panel so the count is never silently short."""
    count = 0
    if assembly is None:
        return count
    for obj in getattr(assembly, "Group", ()) or ():
        if not obj.TypeId.startswith("Part::LinkArray"):
            continue
        for element in getattr(obj, "ElementList", ()) or ():
            if getattr(element, "Suppressed", False):
                count += 1
    return count


def _component_visibility(component):
    view = getattr(component, "ViewObject", None)
    if view is None:
        return None
    try:
        return bool(view.Visibility)
    except Exception:
        return None


def visibility_snapshot(assembly):
    """{component name: visible} for every top-level component
    of ``assembly`` (Gui only; empty headless)."""
    snapshot = {}
    for component in assembly_components(assembly):
        visible = _component_visibility(component)
        if visible is not None:
            snapshot[component.Name] = visible
    return snapshot


def restore_visibility(doc, snapshot):
    """Restore a visibility_snapshot exactly (names that no
    longer exist are skipped)."""
    for name, visible in (snapshot or {}).items():
        obj = doc.getObject(name) if doc is not None else None
        view = getattr(obj, "ViewObject", None) \
            if obj is not None else None
        if view is None:
            continue
        try:
            view.Visibility = bool(visible)
        except Exception as exc:  # noqa: BLE001 - warn, D6
            App.Console.PrintWarning(
                "Modern Isolate: could not restore the "
                "visibility of %s (%s)\n" % (name, exc))


def hidden_components(assembly):
    """Top-level components currently hidden (Gui only)."""
    return [component
            for component in assembly_components(assembly)
            if _component_visibility(component) is False]


def isolate_component(assembly, component):
    """Show only ``component`` among the assembly's top-level
    components.  Returns the hidden components.  Gui only."""
    if Gui is None:
        raise AssemblyToolsError("Isolate needs the GUI.")
    hidden = []
    for other in assembly_components(assembly):
        view = getattr(other, "ViewObject", None)
        if view is None:
            continue
        view.Visibility = other is component
        if other is not component:
            hidden.append(other)
    return hidden


def show_all_components(assembly):
    """Show every top-level component of ``assembly``.
    Returns the components that were hidden.  Gui only."""
    if Gui is None:
        raise AssemblyToolsError("Show all needs the GUI.")
    shown = []
    for component in assembly_components(assembly):
        view = getattr(component, "ViewObject", None)
        if view is None:
            continue
        if not view.Visibility:
            shown.append(component)
        view.Visibility = True
    return shown



# ---------------------------------------------------------------------------
# Simulation (ASM-10)
# ---------------------------------------------------------------------------

# Joints a motion can drive (the stock simulation gating: the
# entry is inactive until one of these exists).
SIM_MOTION_JOINT_TYPES = ("Revolute", "Slider", "Cylindrical")
SIM_MOTION_TYPES = ("Angular", "Linear")
# Formula bounds (the ASM-3 coupling guard lesson): a formula
# is evaluated at sample times before anything is written, and
# non-finite or absurd values are refused in plain words --
# the solver hangs or silently produces no frames on them.
SIM_ANGULAR_MAX = 1000.0    # radians over the whole motion
SIM_LINEAR_MAX = 1000000.0  # mm over the whole motion
SIM_LITERAL_MAX = 1000000.0
SIM_FRAMES_MAX = 10001


def _stock_simulation_helpers():
    """(CommandCreateSimulation, UtilsAssembly), imported
    lazily like the joint helpers; the stock simulation module
    imports clean under FreeCADCmd."""
    import CommandCreateSimulation
    import UtilsAssembly
    return CommandCreateSimulation, UtilsAssembly


def motion_joints(assembly):
    """Unsuppressed Revolute/Slider/Cylindrical joints in
    ``assembly`` -- the joints a simulation motion can drive."""
    if assembly is None:
        return []
    return [obj for obj in joint_group_objects(assembly)
            if getattr(obj, "JointType", None)
            in SIM_MOTION_JOINT_TYPES
            and not getattr(obj, "Suppressed", False)]


def assembly_has_motion_joint(doc):
    """True when any assembly in ``doc`` has a motion joint
    (the ASM-0 simulation gating, both ways)."""
    if doc is None:
        return False
    return any(motion_joints(asm) for asm in assemblies(doc))


def simulation_motion_types(joint):
    """Motion types ``joint`` can take: Revolute turns,
    Slider slides, Cylindrical does both."""
    joint_type = getattr(joint, "JointType", None)
    if joint_type == "Revolute":
        return ("Angular",)
    if joint_type == "Slider":
        return ("Linear",)
    if joint_type == "Cylindrical":
        return SIM_MOTION_TYPES
    return ()


def _joint_limit_text(joint):
    """Plain-words enabled limits on ``joint``, or ""."""
    parts = []
    for enable, value, label, unit in (
            ("EnableAngleMin", "AngleMin", "angle min", "deg"),
            ("EnableAngleMax", "AngleMax", "angle max", "deg"),
            ("EnableLengthMin", "LengthMin", "length min", "mm"),
            ("EnableLengthMax", "LengthMax", "length max", "mm")):
        if getattr(joint, enable, False):
            try:
                number = float(getattr(joint, value))
            except Exception:
                continue
            parts.append("%s %g %s" % (label, number, unit))
    return ", ".join(parts)


def simulation_honesty_text(assembly):
    """The sim-honesty limits, stated plainly (D6).

    ``generateSimulation`` skips the limit, coupling and
    interference passes the normal solve applies (limits are
    only added when there are no motions at all), so a motion
    can pass through a joint limit, a coupling follower is not
    driven by its ratio, and parts can pass through each
    other.  When this assembly actually has limits or coupling
    joints, they are named specifically."""
    text = ("Simulation limits: joint limits, coupling "
            "ratios and interference are not applied while "
            "simulating -- a part can pass a limit or through "
            "another part. The normal solve still applies "
            "them.")
    if assembly is None:
        return text
    limited = []
    coupling = []
    for obj in joint_group_objects(assembly):
        if getattr(obj, "Suppressed", False):
            continue
        limits = _joint_limit_text(obj)
        if limits:
            limited.append("%s (%s)" % (obj.Label, limits))
        if getattr(obj, "JointType", None) \
                in JOINT_COUPLING_TYPES:
            coupling.append(obj.Label)
    if limited:
        text += (" In this assembly, %s -- simulation will "
                 "ignore %s."
                 % ("; ".join(limited),
                    "that limit" if len(limited) == 1
                    else "those limits"))
    if coupling:
        text += (" %s %s a coupling joint; its follower will "
                 "not be driven by the ratio in simulation."
                 % (", ".join(coupling),
                    "is" if len(coupling) == 1 else "are"))
    return text


_SIM_FORMULA_FUNCTIONS = {
    "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "asin": math.asin, "acos": math.acos,
    "atan": math.atan, "arctan": math.atan,
    "sinh": math.sinh, "cosh": math.cosh,
    "tanh": math.tanh, "exp": math.exp, "log": math.log,
    "log10": math.log10, "sqrt": math.sqrt, "abs": abs,
}


def _formula_problem(formula, motion_type, start, end,
                     initial_value):
    """Plain-words reason ``formula`` cannot be written, or
    None.  The formula is parsed and evaluated at sample
    times in [start, end] before anything is written: unknown
    names, non-finite numbers, division by zero and absurd
    magnitudes are all refused inline (nothing written)."""
    import ast
    text = (formula or "").strip()
    unit = "radians" if motion_type == "Angular" else "mm"
    if not text:
        return ("Type a formula for the motion -- for "
                "example initialValue + (pi/4)*time.")
    try:
        tree = ast.parse(text.replace("^", "**"),
                         mode="eval")
    except SyntaxError:
        return ("The formula %r does not parse -- check the "
                "brackets and operators; nothing was written."
                % text)
    allowed_names = set(_SIM_FORMULA_FUNCTIONS) | {
        "time", "initialValue", "pi", "e"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) \
                and node.id not in allowed_names:
            return ("The formula uses %r, which simulation "
                    "does not know. Use time, initialValue, "
                    "pi, and sin, cos, arctan, exp or sqrt; "
                    "nothing was written." % node.id)
        if isinstance(node, ast.Constant):
            if not isinstance(node.value, (int, float)) \
                    or isinstance(node.value, bool) \
                    or not math.isfinite(float(node.value)):
                return ("The formula contains a number that "
                        "is not finite; nothing was written.")
            if abs(float(node.value)) > SIM_LITERAL_MAX:
                return ("The formula contains %g, which is "
                        "too large to simulate safely; nothing "
                        "was written." % float(node.value))
        if isinstance(node, ast.Call) and not (
                isinstance(node.func, ast.Name)
                and node.func.id in _SIM_FORMULA_FUNCTIONS
                and len(node.args) == 1
                and not node.keywords):
            return ("The formula calls something simulation "
                    "does not know. Use sin, cos, arctan, "
                    "exp or sqrt with one value; nothing was "
                    "written.")
        if isinstance(node, (ast.Attribute, ast.Subscript,
                             ast.List, ast.Tuple, ast.Dict,
                             ast.Set, ast.Lambda,
                             ast.IfExp, ast.Compare,
                             ast.BoolOp)):
            return ("The formula %r is not a plain motion "
                    "formula; nothing was written." % text)
    bound = (SIM_ANGULAR_MAX if motion_type == "Angular"
             else SIM_LINEAR_MAX)
    code = compile(tree, "<simulation formula>", "eval")
    for index in range(9):
        when = start + (end - start) * index / 8.0
        namespace = dict(_SIM_FORMULA_FUNCTIONS)
        namespace.update(time=when,
                         initialValue=float(initial_value),
                         pi=math.pi, e=math.e)
        try:
            value = eval(code, {"__builtins__": {}},
                         namespace)  # noqa: S307 - AST-checked
            value = float(value)
        except Exception:
            return ("The formula cannot be evaluated at "
                    "t = %g s (for example dividing by "
                    "zero); nothing was written." % when)
        if not math.isfinite(value):
            return ("The formula gives a non-finite value "
                    "at t = %g s; nothing was written."
                    % when)
        if abs(value) > bound:
            return ("The formula reaches %g %s at t = %g s, "
                    "which is too far to simulate safely; "
                    "nothing was written."
                    % (value, unit, when))
    return None


def _motion_initial_value(joint, motion_type):
    """The joint's current angle (radians) or length (mm):
    what ``initialValue`` means for this motion."""
    angle_deg, length = measured_drive_values(joint)
    if motion_type == "Angular":
        return math.radians(angle_deg or 0.0)
    return float(length or 0.0)


def simulation_field_errors(assembly, motions, start, end,
                            step, fps):
    """Plain-words errors for a simulation definition, []
    when it can be generated.  ``motions`` is a list of
    {"joint", "type", "formula"} dicts."""
    if assembly is None:
        return ["No assembly in this document -- create or "
                "activate one with Assembly tools first."]
    errors = []
    for label, value in (("Start time", start),
                         ("End time", end),
                         ("Frame step", step)):
        try:
            number = float(value)
        except Exception:
            number = float("nan")
        if not math.isfinite(number):
            errors.append("%s must be a finite number of "
                          "seconds." % label)
    if errors:
        return errors
    start, end, step = float(start), float(end), float(step)
    if end <= start:
        errors.append("End time must be after start time.")
    if step <= 0:
        errors.append("Frame step must be greater than zero "
                      "seconds.")
    elif end > start and (end - start) / step \
            > SIM_FRAMES_MAX - 2:
        errors.append(
            "That is more than %d frames -- use a larger "
            "frame step or a shorter time range."
            % SIM_FRAMES_MAX)
    try:
        fps_value = int(fps)
    except Exception:
        fps_value = 0
    if fps_value < 1 or fps_value > 240:
        errors.append("Frames per second must be between "
                      "1 and 240.")
    if not motions:
        errors.append(
            "Add a motion: choose a joint, check the "
            "formula, then Add motion.")
        return errors
    joints = motion_joints(assembly)
    seen = set()
    for index, motion in enumerate(motions):
        joint = motion.get("joint")
        motion_type = motion.get("type")
        label = "Motion %d" % (index + 1)
        if joint is None or joint not in joints:
            errors.append(
                "%s: choose a Revolute, Slider or "
                "Cylindrical joint in %s."
                % (label, assembly.Label))
            continue
        if motion_type not in simulation_motion_types(joint):
            errors.append(
                "%s: a %s joint cannot take a %s motion."
                % (label, joint.JointType, motion_type))
            continue
        key = (joint.Name, motion_type)
        if key in seen:
            errors.append(
                "%s: %s already has a %s motion -- edit "
                "that one instead."
                % (label, joint.Label, motion_type))
            continue
        seen.add(key)
        problem = _formula_problem(
            motion.get("formula"), motion_type, start, end,
            _motion_initial_value(joint, motion_type))
        if problem:
            errors.append("%s (%s): %s"
                          % (label, joint.Label, problem))
    grounded = [obj for obj in joint_group_objects(assembly)
                if joint_like_kind(obj) == "ground"
                and not getattr(obj, "Suppressed", False)]
    if not grounded:
        errors.append(
            "Ground a component first -- simulation needs "
            "a fixed part to move against.")
    return errors


def simulation_frame_time(start, step, frame):
    """Time of generated frame ``frame``: frame 0 is the
    starting pose, frame k >= 1 is start + (k - 1) * step
    (measured on the stock generator; its own player label
    overstates this by one step)."""
    if frame <= 0:
        return float(start)
    return float(start) + (frame - 1) * float(step)


def create_simulation(assembly, motions, start, end, step,
                      fps, label="Simulation"):
    """Create a guided simulation in ``assembly``.

    Returns {"simulation", "motions", "group",
    "group_created"}: the stock Simulation object, its Motion
    objects, and the simulation group.  Every field is
    validated (finite formula values included) before
    anything is created, and the written values are read
    back and verified.  Raises AssemblyToolsError in plain
    words; on failure nothing created here is left behind."""
    errors = simulation_field_errors(
        assembly, motions, start, end, step, fps)
    if errors:
        raise AssemblyToolsError(" ".join(errors))
    CommandCreateSimulation, UtilsAssembly = \
        _stock_simulation_helpers()
    doc = assembly.Document
    group = _existing_group(assembly,
                            "Assembly::SimulationGroup")
    group_created = group is None
    if group_created:
        group = UtilsAssembly.getSimulationGroup(assembly)
    created = []
    try:
        sim = group.newObject("App::FeaturePython",
                              "Simulation")
        created.append(sim)
        CommandCreateSimulation.Simulation(sim)
        if Gui is not None \
                and getattr(sim, "ViewObject", None) \
                is not None:
            CommandCreateSimulation.ViewProviderSimulation(
                sim.ViewObject)
        sim.Label = label
        sim.aTimeStart = float(start)
        sim.bTimeEnd = float(end)
        sim.cTimeStepOutput = float(step)
        sim.jFramesPerSecond = int(fps)
        motion_objs = []
        for motion in motions:
            obj = assembly.newObject("App::FeaturePython",
                                     "Motion")
            created.append(obj)
            CommandCreateSimulation.Motion(
                obj, motion["type"], motion["joint"],
                motion["formula"].strip())
            if Gui is not None \
                    and getattr(obj, "ViewObject", None) \
                    is not None:
                CommandCreateSimulation.ViewProviderMotion(
                    obj.ViewObject)
            obj.Label = "%s (%s)" % (motion["joint"].Label,
                                     motion["type"])
            obj.purgeTouched()
            motion_objs.append(obj)
        sim.Group = motion_objs
        sim.purgeTouched()
    except AssemblyToolsError:
        raise
    except Exception as exc:  # noqa: BLE001 - plain words
        _delete_created(doc, assembly, created)
        if group_created and not getattr(group, "Group", None):
            _delete_created(doc, assembly, [group])
        raise AssemblyToolsError(
            "The simulation could not be built (%s)." % exc)
    # Read-back honesty: what was written is what was asked.
    written = []
    for obj in sim.Group:
        joint = obj.Joint[0] if obj.Joint else None
        written.append((joint.Name if joint else None,
                        obj.MotionType, obj.Formula))
    asked = [(motion["joint"].Name, motion["type"],
              motion["formula"].strip())
             for motion in motions]
    if written != asked \
            or abs(float(getattr(sim.aTimeStart, "Value", sim.aTimeStart)) - float(start)) > 1e-12 \
            or abs(float(getattr(sim.bTimeEnd, "Value", sim.bTimeEnd)) - float(end)) > 1e-12 \
            or abs(float(getattr(sim.cTimeStepOutput, "Value",
                              sim.cTimeStepOutput))
                   - float(step)) > 1e-12 \
            or int(sim.jFramesPerSecond) != int(fps):
        _delete_created(doc, assembly, created)
        if group_created and not getattr(group, "Group", None):
            _delete_created(doc, assembly, [group])
        raise AssemblyToolsError(
            "The simulation did not keep the values it was "
            "given, so it was not kept. Nothing was changed.")
    return {"simulation": sim, "motions": motion_objs,
            "group": group, "group_created": group_created}


def generate_simulation_frames(assembly, sim):
    """Generate ``sim``'s frames; returns the frame count.

    The stock generator returns 0 even when a bad formula
    produces no frames at all, so the frame count is the
    truth checked here -- never the return code alone.
    Raises AssemblyToolsError in plain words."""
    if assembly is None or sim is None:
        raise AssemblyToolsError(
            "Generate the simulation first.")
    try:
        rc = assembly.generateSimulation(sim)
    except Exception as exc:  # noqa: BLE001 - plain words
        raise AssemblyToolsError(
            "Generating the simulation failed (%s). Check "
            "the motions and formulas." % exc)
    frames = 0
    try:
        frames = int(assembly.numberOfFrames())
    except Exception:
        frames = 0
    if rc != 0 or frames < 2:
        if rc == -6:
            raise AssemblyToolsError(
                "Ground a component first -- simulation "
                "needs a fixed part to move against.")
        raise AssemblyToolsError(
            "The simulation produced no frames (solver "
            "code %s). Check that every motion joint is "
            "connected to ground and every formula "
            "evaluates over the time range." % rc)
    return frames


class GuidedBomPanel(_ComponentPickPanel):
    """Guided bill-of-materials panel (ASM-9).

    Opens with the preview table already built from the real
    BOM sheet inside the panel transaction: column chooser and
    detail options re-run the sheet live, OK commits exactly
    the previewed rows, Cancel creates nothing.  OK is greyed
    with no assembly, with Name/Quantity unchosen, or with no
    component rows to list."""

    _title = "Bill of materials"
    _intro = ("Preview the parts list for this assembly, "
              "choose its columns, then OK to create it. "
              "Quantities aggregate identical components; "
              "pattern elements are counted and suppressed "
              "elements are excluded. Cancel creates "
              "nothing.")
    _form_name = "ModernBomPanel"
    _status_name = "ModernBomStatus"
    _assembly_name = "ModernBomAssembly"

    def __init__(self, doc, assembly=None,
                 command_name="Bill of materials",
                 panel_kind="assembly_bom"):
        self._preview_bom_name = None
        self._created_group_name = None
        self._preview_error = None
        self._preview_rows = []
        super().__init__(doc, assembly=assembly,
                         command_name=command_name,
                         panel_kind=panel_kind)
        self._sync_preview()
        self._refresh_all()
        self._arm_form_destroyed_hook()

    # -- form ---------------------------------------------------------
    def _build_body(self, layout):
        layout.addWidget(QtWidgets.QLabel("Columns:"))
        self.column_checks = {}
        for column in BOM_COLUMNS:
            check = QtWidgets.QCheckBox(column)
            check.setObjectName(
                "ModernBomColumn" + column.replace(" ", ""))
            check.setChecked(True)
            check.stateChanged.connect(
                self._on_options_changed)
            self.column_checks[column] = check
            layout.addWidget(check)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Custom columns"))
        self.custom_columns_edit = QtWidgets.QLineEdit()
        self.custom_columns_edit.setObjectName(
            "ModernBomCustomColumns")
        self.custom_columns_edit.setPlaceholderText(
            "Comma-separated, e.g. Material, .Length")
        self.custom_columns_edit.textChanged.connect(
            self._on_options_changed)
        row.addWidget(self.custom_columns_edit, 1)
        layout.addLayout(row)
        self.only_parts_check = QtWidgets.QCheckBox(
            "Only part containers (ignore plain solids)")
        self.only_parts_check.setObjectName(
            "ModernBomOnlyParts")
        self.only_parts_check.stateChanged.connect(
            self._on_options_changed)
        layout.addWidget(self.only_parts_check)
        self.detail_parts_check = QtWidgets.QCheckBox(
            "Detail part children")
        self.detail_parts_check.setObjectName(
            "ModernBomDetailParts")
        self.detail_parts_check.setChecked(True)
        self.detail_parts_check.stateChanged.connect(
            self._on_options_changed)
        layout.addWidget(self.detail_parts_check)
        self.detail_subassemblies_check = QtWidgets.QCheckBox(
            "Detail sub-assembly children")
        self.detail_subassemblies_check.setObjectName(
            "ModernBomDetailSubAssemblies")
        self.detail_subassemblies_check.setChecked(True)
        self.detail_subassemblies_check.stateChanged.connect(
            self._on_options_changed)
        layout.addWidget(self.detail_subassemblies_check)
        layout.addWidget(QtWidgets.QLabel("Preview:"))
        self.preview_table = QtWidgets.QTableWidget()
        self.preview_table.setObjectName("ModernBomPreview")
        self.preview_table.setEditTriggers(
            QtWidgets.QAbstractItemView.NoEditTriggers)
        self.preview_table.setMaximumHeight(220)
        layout.addWidget(self.preview_table)

    def _columns(self):
        columns = [column for column in BOM_COLUMNS
                   if self.column_checks[column].isChecked()]
        custom = self.custom_columns_edit.text()
        for name in custom.split(","):
            name = name.strip()
            if name:
                columns.append(name)
        return columns

    def _on_options_changed(self, *_args):
        if getattr(self, "_closed", True):
            return
        self._refusal = None
        self._sync_preview()
        self._refresh_all()

    def _accept_pick(self, comp, doc_name, obj_name, sub):
        return self._refuse_pick(
            "The bill of materials lists the whole assembly "
            "-- choose its columns, then OK to create it.",
            doc_name, obj_name, sub)

    # -- preview --------------------------------------------------------
    def _reset_picks(self):
        self._preview_error = None
        self._preview_rows = []

    def _undo_preview(self):
        names = []
        if self._preview_bom_name:
            names.append(self._preview_bom_name)
        if self._created_group_name:
            group = self.doc.getObject(
                self._created_group_name)
            if group is not None \
                    and not getattr(group, "Group", None):
                names.append(self._created_group_name)
        self._preview_bom_name = None
        self._created_group_name = None
        self._preview_rows = []
        if not names:
            return
        snapshot = [obj.Name for obj in
                    getattr(self._assembly, "Group", ())
                    or ()]
        for name in names:
            obj = self.doc.getObject(name)
            if obj is not None and self._scrub_rollback(obj):
                try:
                    self.doc.removeObject(name)
                except Exception as exc:  # noqa: BLE001
                    App.Console.PrintWarning(
                        "Modern Bill of materials: preview "
                        "delete failed (%s)\n" % exc)
        _restore_assembly_group(self.doc, self._assembly,
                                snapshot)

    def _fill_preview_table(self, rows):
        table = self.preview_table
        if not rows:
            table.clear()
            table.setRowCount(0)
            table.setColumnCount(0)
            return
        header, body = rows[0], rows[1:]
        table.setColumnCount(len(header))
        table.setHorizontalHeaderLabels(list(header))
        table.setRowCount(len(body))
        for row_index, row in enumerate(body):
            for col_index, value in enumerate(row):
                table.setItem(
                    row_index, col_index,
                    QtWidgets.QTableWidgetItem(value))
        table.resizeColumnsToContents()

    def _sync_preview(self):
        if self._assembly is None:
            self._preview_rows = []
            self._fill_preview_table([])
            return
        columns = self._columns()
        problem = _bom_column_problem(columns)
        if problem:
            self._preview_error = problem
            self._preview_rows = []
            self._fill_preview_table([])
            return
        try:
            bom = self.doc.getObject(
                self._preview_bom_name or "")
            if bom is None:
                made = create_bom(
                    self._assembly, columns=columns,
                    only_parts=self.only_parts_check.isChecked(),
                    detail_parts=(
                        self.detail_parts_check.isChecked()),
                    detail_subassemblies=(
                        self.detail_subassemblies_check
                        .isChecked()))
                bom = made["bom"]
                self._preview_bom_name = bom.Name
                if made["group_created"]:
                    self._created_group_name = \
                        made["group"].Name
            else:
                bom.columnsNames = columns
                bom.onlyParts = \
                    self.only_parts_check.isChecked()
                bom.detailParts = \
                    self.detail_parts_check.isChecked()
                bom.detailSubAssemblies = \
                    self.detail_subassemblies_check.isChecked()
                self.doc.recompute()
            self._preview_rows = bom_sheet_rows(bom)
            self._preview_error = None
        except AssemblyToolsError as exc:
            self._preview_error = str(exc)
            self._preview_rows = []
        except Exception as exc:  # noqa: BLE001 - plain words
            self._preview_error = (
                "The bill of materials could not be built "
                "(%s)." % exc)
            self._preview_rows = []
            App.Console.PrintWarning(
                "Modern Bill of materials: preview failed "
                "(%s)\n" % exc)
        self._fill_preview_table(self._preview_rows)

    # -- validation / accept ----------------------------------------------
    def _validation(self):
        if self._assembly is None:
            return (["No assembly in this document -- create "
                      "or activate one with Assembly tools "
                      "first."], "")
        if self._preview_error:
            return ([self._preview_error], "")
        rows = self._preview_rows[1:] \
            if self._preview_rows else []
        if not rows:
            return (["No components to list in %s yet -- "
                      "insert a component first, then create "
                      "the bill of materials."
                      % self._assembly.Label], "")
        suppressed = bom_suppressed_pattern_elements(
            self._assembly)
        suppressed_text = ""
        if suppressed:
            suppressed_text = (
                " %d suppressed pattern element%s excluded "
                "from the quantities."
                % (suppressed,
                   " is" if suppressed == 1 else "s are"))
        summary = (
            "OK creates the bill of materials for %s with "
            "%d part row%s, exactly as previewed.%s Cancel "
            "creates nothing."
            % (self._assembly.Label, len(rows),
               "" if len(rows) == 1 else "s",
               suppressed_text))
        return [], summary

    def _refresh_body(self):
        enabled = self._assembly is not None
        for check in self.column_checks.values():
            check.setEnabled(enabled)
        self.custom_columns_edit.setEnabled(enabled)
        self.only_parts_check.setEnabled(enabled)
        self.detail_parts_check.setEnabled(enabled)
        self.detail_subassemblies_check.setEnabled(enabled)
        self.preview_table.setEnabled(enabled)

    def _result_object(self):
        if self._preview_bom_name:
            return self.doc.getObject(self._preview_bom_name)
        return self._assembly

    def accept(self):
        if self._closed:
            return False
        observer = getattr(self, "_observer", None)
        if observer is not None:
            observer.flush_queued()
        self._sync_preview()
        messages, _summary = self._validation()
        if messages:
            self._refusal = None
            self._refresh_all()
            return False
        # Preview honesty: the sheet must still read exactly
        # as previewed at commit, or OK refuses in plain words.
        bom = self.doc.getObject(self._preview_bom_name or "")
        if bom is None or bom_sheet_rows(bom) \
                != self._preview_rows:
            self._refusal = (
                "The preview no longer matches the bill of "
                "materials sheet, so nothing was created. "
                "Change a column to rebuild the preview, or "
                "Cancel.")
            self._refresh_all()
            return False
        if not self._commit_open_transaction_or_refuse():
            return False
        self._accepted = True
        result = self._result_object()
        self._teardown()
        if result is not None and Gui is not None:
            try:
                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(result)
            except Exception as exc:  # noqa: BLE001 - warn
                App.Console.PrintWarning(
                    "Modern Bill of materials: selecting the "
                    "result failed (%s)\n" % exc)
        return True


class GuidedIsolatePanel(_ComponentPickPanel):
    """Guided isolate panel (ASM-9).

    Opens empty and waits: pick a component and every other
    top-level component hides as a live preview.  OK keeps
    only the picked component visible; Cancel restores the
    visibility from when the panel opened, exactly.  The way
    back is this same panel -- whenever anything is hidden it
    offers "Show all components", and OK after that shows
    everything again."""

    _title = "Isolate component"
    _intro = ("Select a component to show only it; every "
              "other component hides. OK keeps it isolated; "
              "Cancel restores what was visible before. To "
              "bring everything back, reopen this panel and "
              "choose Show all components.")
    _form_name = "ModernIsolatePanel"
    _status_name = "ModernIsolateStatus"
    _assembly_name = "ModernIsolateAssembly"

    def __init__(self, doc, assembly=None, component=None,
                 command_name="Isolate component",
                 panel_kind="assembly_isolate"):
        self._component = None
        self._show_all = False
        self._visibility = {}
        super().__init__(doc, assembly=assembly,
                         command_name=command_name,
                         panel_kind=panel_kind)
        if component is not None \
                and self._assembly is not None:
            self._set_component(component)
        self._refresh_all()
        self._arm_form_destroyed_hook()

    def _set_assembly(self, assembly):
        super()._set_assembly(assembly)
        self._visibility = visibility_snapshot(assembly)

    # -- form ---------------------------------------------------------
    def _build_body(self, layout):
        self._register_pick_rows([
            {"name": "component", "button": "component_btn",
             "label": lambda _p: "Select"},
        ])
        row = QtWidgets.QHBoxLayout()
        self.component_label = QtWidgets.QLabel(
            "Component: not picked")
        self.component_label.setObjectName(
            "ModernIsolateComponentLabel")
        row.addWidget(self.component_label, 1)
        self.component_btn = QtWidgets.QPushButton("Select")
        self.component_btn.setObjectName(
            "ModernIsolateComponentSelect")
        self.component_btn.setCheckable(True)
        row.addWidget(self.component_btn)
        self.component_clear = QtWidgets.QPushButton("Clear")
        self.component_clear.setObjectName(
            "ModernIsolateComponentClear")
        self.component_clear.clicked.connect(
            lambda _checked=False: self._clear_component())
        row.addWidget(self.component_clear)
        layout.addLayout(row)
        self._connect_pick_row_button("component",
                                      self.component_btn)
        self.show_all_btn = QtWidgets.QPushButton(
            "Show all components")
        self.show_all_btn.setObjectName(
            "ModernIsolateShowAll")
        self.show_all_btn.clicked.connect(
            lambda _checked=False: self._choose_show_all())
        layout.addWidget(self.show_all_btn)

    # -- model ----------------------------------------------------------
    def _reset_picks(self):
        self._component = None
        self._show_all = False

    def _undo_preview(self):
        # Restore the visibility from when the panel (or the
        # current assembly choice) opened, exactly.
        if self._visibility:
            restore_visibility(self.doc, self._visibility)

    def _sync_preview(self):
        if self._assembly is None:
            return
        if self._show_all:
            show_all_components(self._assembly)
        elif self._component is not None:
            isolate_component(self._assembly,
                              self._component)
        else:
            restore_visibility(self.doc, self._visibility)

    def _set_component(self, comp):
        self._component = comp
        self._show_all = False
        self._refusal = None
        self._sync_preview()
        self._sync_selection([comp])
        self._refresh_all()

    def _clear_component(self):
        self._reset_picks()
        self._refusal = None
        self._sync_preview()
        self._sync_selection([])
        self._refresh_all()

    def _choose_show_all(self):
        self._component = None
        self._show_all = True
        self._refusal = None
        self._sync_preview()
        self._sync_selection([])
        self._refresh_all()

    def _accept_pick(self, comp, doc_name, obj_name, sub):
        self._set_component(comp)
        return True

    def _on_selection_unpick(self, doc_name, obj_name, sub):
        if self._closed or self._applying \
                or self._component is None:
            return
        comp, _refusal = self._picked_component(
            doc_name, obj_name, sub)
        if comp is self._component:
            self._clear_component()

    # -- validation -------------------------------------------------------
    def _validation(self):
        if self._assembly is None:
            return (["No assembly in this document -- create "
                      "or activate one with Assembly tools "
                      "first."], "")
        if self._show_all:
            return [], (
                "OK shows every component in %s again. "
                "Cancel restores what was visible before "
                "this panel." % self._assembly.Label)
        if self._component is not None:
            hidden = hidden_components(self._assembly)
            return [], (
                "OK keeps only %s visible (%d other "
                "component%s hidden). Reopen Isolate "
                "component and choose Show all components "
                "to bring everything back. Cancel restores "
                "what was visible before."
                % (self._component.Label, len(hidden),
                   "" if len(hidden) == 1 else "s"))
        hidden = hidden_components(self._assembly)
        if hidden:
            return (["%d component%s hidden in %s. Select "
                      "a component to isolate it, or choose "
                      "Show all components to bring "
                      "everything back."
                      % (len(hidden),
                         " is" if len(hidden) == 1 else "s are",
                         self._assembly.Label)], "")
        return (["Select a component in the canvas to show "
                  "only it."], "")

    def _refresh_body(self):
        has_assembly = self._assembly is not None
        self.component_label.setText(
            "Component: %s" % (
                self._component.Label
                if self._component is not None
                else "not picked"))
        self.component_btn.setEnabled(has_assembly)
        self.component_btn.setChecked(has_assembly)
        self.component_clear.setEnabled(
            has_assembly and self._component is not None)
        # The way back is offered whenever anything is
        # hidden (including a preview isolation), never
        # buried.
        self.show_all_btn.setEnabled(
            has_assembly
            and bool(hidden_components(self._assembly)))

    def _result_object(self):
        return self._component or self._assembly




class GuidedSimulationPanel(_ComponentPickPanel):
    """Guided simulation panel (ASM-10).

    Opens empty and waits: add motions (joint + formula,
    plain-words help), set the time range, Generate, then
    play the frames or export them.  OK is greyed until the
    motions are valid and generated exactly as shown; OK
    saves the simulation and puts every component back at
    its exact initial placement (verified), Cancel creates
    nothing and restores the pose.  The sim-honesty limits
    are stated in the panel, naming this assembly's limits
    and coupling joints when it has them.  Play backward
    works; there is no dead button."""

    _title = "Simulation"
    _intro = ("Add a motion for a Revolute, Slider or "
              "Cylindrical joint, generate the frames, then "
              "play or export them. OK saves the simulation "
              "and puts every component back exactly where "
              "it was. Cancel creates nothing.")
    _form_name = "ModernSimulationPanel"
    _status_name = "ModernSimulationStatus"
    _assembly_name = "ModernSimulationAssembly"

    def __init__(self, doc, assembly=None,
                 command_name="Simulation",
                 panel_kind="assembly_simulation"):
        self._motions = []
        self._current = -1
        self._loading = False
        self._combo_assembly_name = None
        self._preview_sim_name = None
        self._preview_motion_names = []
        self._created_group_name = None
        self._frames = 0
        self._frame = 0
        self._generated_signature = None
        self._generate_error = None
        self._player_direction = 1
        self._player_timer = None
        self._exported_path = None
        super().__init__(doc, assembly=assembly,
                         command_name=command_name,
                         panel_kind=panel_kind)
        self._refresh_all()
        self._arm_form_destroyed_hook()

    # -- form ---------------------------------------------------------
    def _build_body(self, layout):
        self.honesty_label = QtWidgets.QLabel("")
        self.honesty_label.setObjectName(
            "ModernSimulationHonesty")
        self.honesty_label.setWordWrap(True)
        layout.addWidget(self.honesty_label)
        layout.addWidget(QtWidgets.QLabel("Motions:"))
        self.motion_list = QtWidgets.QListWidget()
        self.motion_list.setObjectName(
            "ModernSimulationMotions")
        self.motion_list.setMaximumHeight(90)
        self.motion_list.currentRowChanged.connect(
            self._on_motion_selected)
        layout.addWidget(self.motion_list)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Joint"))
        self.joint_combo = QtWidgets.QComboBox()
        self.joint_combo.setObjectName(
            "ModernSimulationJoint")
        self.joint_combo.currentIndexChanged.connect(
            self._on_joint_changed)
        row.addWidget(self.joint_combo, 1)
        row.addWidget(QtWidgets.QLabel("Motion"))
        self.motion_type_combo = QtWidgets.QComboBox()
        self.motion_type_combo.setObjectName(
            "ModernSimulationMotionType")
        self.motion_type_combo.currentIndexChanged.connect(
            self._on_fields_changed)
        row.addWidget(self.motion_type_combo)
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Formula"))
        self.formula_edit = QtWidgets.QLineEdit()
        self.formula_edit.setObjectName(
            "ModernSimulationFormula")
        self.formula_edit.setText(
            "initialValue + (pi/4)*time")
        self.formula_edit.textChanged.connect(
            self._on_fields_changed)
        row.addWidget(self.formula_edit, 1)
        layout.addLayout(row)
        self.formula_help = QtWidgets.QLabel("")
        self.formula_help.setObjectName(
            "ModernSimulationFormulaHelp")
        self.formula_help.setWordWrap(True)
        layout.addWidget(self.formula_help)
        row = QtWidgets.QHBoxLayout()
        self.add_motion_btn = QtWidgets.QPushButton(
            "Add motion")
        self.add_motion_btn.setObjectName(
            "ModernSimulationAddMotion")
        self.add_motion_btn.clicked.connect(
            lambda _checked=False: self._add_motion())
        row.addWidget(self.add_motion_btn)
        self.remove_motion_btn = QtWidgets.QPushButton(
            "Remove motion")
        self.remove_motion_btn.setObjectName(
            "ModernSimulationRemoveMotion")
        self.remove_motion_btn.clicked.connect(
            lambda _checked=False: self._remove_motion())
        row.addWidget(self.remove_motion_btn)
        row.addStretch(1)
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        self.time_spins = {}
        for key, label, value, low in (
                ("start", "Start", 0.0, -10000.0),
                ("end", "End", 2.0, -10000.0),
                ("step", "Step", 0.5, -10000.0)):
            row.addWidget(QtWidgets.QLabel(label))
            spin = QtWidgets.QDoubleSpinBox()
            spin.setObjectName(
                "ModernSimulationTime" + key.title())
            spin.setRange(low, 10000.0)
            spin.setDecimals(3)
            spin.setValue(value)
            spin.valueChanged.connect(
                self._on_fields_changed)
            row.addWidget(spin)
            self.time_spins[key] = spin
        row.addWidget(QtWidgets.QLabel("s"))
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Frames per second"))
        self.fps_spin = QtWidgets.QSpinBox()
        self.fps_spin.setObjectName("ModernSimulationFps")
        self.fps_spin.setRange(1, 240)
        self.fps_spin.setValue(30)
        self.fps_spin.valueChanged.connect(
            self._on_fields_changed)
        row.addWidget(self.fps_spin)
        self.generate_btn = QtWidgets.QPushButton("Generate")
        self.generate_btn.setObjectName(
            "ModernSimulationGenerate")
        self.generate_btn.clicked.connect(
            lambda _checked=False: self._generate())
        row.addWidget(self.generate_btn)
        row.addStretch(1)
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        self.play_backward_btn = QtWidgets.QPushButton(
            "Play backward")
        self.play_backward_btn.setObjectName(
            "ModernSimulationPlayBackward")
        self.play_backward_btn.clicked.connect(
            lambda _checked=False: self._play(-1))
        row.addWidget(self.play_backward_btn)
        self.step_backward_btn = QtWidgets.QPushButton(
            "Step back")
        self.step_backward_btn.setObjectName(
            "ModernSimulationStepBackward")
        self.step_backward_btn.clicked.connect(
            lambda _checked=False: self._step_frame(-1))
        row.addWidget(self.step_backward_btn)
        self.stop_btn = QtWidgets.QPushButton("Stop")
        self.stop_btn.setObjectName("ModernSimulationStop")
        self.stop_btn.clicked.connect(
            lambda _checked=False: self._stop_clicked())
        row.addWidget(self.stop_btn)
        self.step_forward_btn = QtWidgets.QPushButton(
            "Step forward")
        self.step_forward_btn.setObjectName(
            "ModernSimulationStepForward")
        self.step_forward_btn.clicked.connect(
            lambda _checked=False: self._step_frame(1))
        row.addWidget(self.step_forward_btn)
        self.play_forward_btn = QtWidgets.QPushButton(
            "Play forward")
        self.play_forward_btn.setObjectName(
            "ModernSimulationPlayForward")
        self.play_forward_btn.clicked.connect(
            lambda _checked=False: self._play(1))
        row.addWidget(self.play_forward_btn)
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        self.frame_slider = QtWidgets.QSlider(
            QtCore.Qt.Horizontal)
        self.frame_slider.setObjectName(
            "ModernSimulationFrame")
        self.frame_slider.setRange(0, 0)
        self.frame_slider.valueChanged.connect(
            self._on_frame_changed)
        row.addWidget(self.frame_slider, 1)
        self.frame_label = QtWidgets.QLabel("No frames yet")
        self.frame_label.setObjectName(
            "ModernSimulationFrameLabel")
        row.addWidget(self.frame_label)
        layout.addLayout(row)
        self.export_btn = QtWidgets.QPushButton(
            "Export animation...")
        self.export_btn.setObjectName(
            "ModernSimulationExport")
        self.export_btn.clicked.connect(
            lambda _checked=False: self._export_clicked())
        layout.addWidget(self.export_btn)

    # -- model ----------------------------------------------------------
    def _times(self):
        return (float(self.time_spins["start"].value()),
                float(self.time_spins["end"].value()),
                float(self.time_spins["step"].value()),
                int(self.fps_spin.value()))

    def _signature(self):
        start, end, step, fps = self._times()
        return (tuple((motion["joint"].Name
                       if motion.get("joint") else None,
                       motion.get("type"),
                       (motion.get("formula") or "").strip())
                      for motion in self._motions),
                start, end, step, fps)

    def _generated_current(self):
        return bool(self._frames >= 2
                    and self._generated_signature
                    == self._signature())

    def _selected_joint(self):
        name = self.joint_combo.currentData()
        if not name or self._assembly is None:
            return None
        return self.doc.getObject(name)

    def _fill_joint_combo(self, chosen_name=None):
        self._loading = True
        try:
            combo = self.joint_combo
            combo.clear()
            chosen_index = -1
            for joint in motion_joints(self._assembly):
                combo.addItem(
                    "%s (%s joint)"
                    % (joint.Label, joint.JointType),
                    joint.Name)
                if joint.Name == chosen_name:
                    chosen_index = combo.count() - 1
            if chosen_index < 0 and combo.count():
                chosen_index = 0
            combo.setCurrentIndex(chosen_index)
            self._combo_assembly_name = (
                self._assembly.Name
                if self._assembly is not None else None)
        finally:
            self._loading = False
        self._fill_motion_type_combo()

    def _fill_motion_type_combo(self, chosen=None):
        joint = self._selected_joint()
        types = simulation_motion_types(joint)
        self._loading = True
        try:
            combo = self.motion_type_combo
            combo.clear()
            for motion_type in types:
                combo.addItem(motion_type, motion_type)
            if chosen in types:
                combo.setCurrentIndex(types.index(chosen))
            elif combo.count():
                combo.setCurrentIndex(0)
        finally:
            self._loading = False

    def _load_motion_fields(self):
        if not (0 <= self._current < len(self._motions)):
            return
        motion = self._motions[self._current]
        joint = motion.get("joint")
        self._fill_joint_combo(
            joint.Name if joint is not None else None)
        self._fill_motion_type_combo(motion.get("type"))
        self._loading = True
        try:
            self.formula_edit.setText(
                motion.get("formula") or "")
        finally:
            self._loading = False

    def _read_motion_fields(self):
        if not (0 <= self._current < len(self._motions)):
            return
        motion = self._motions[self._current]
        motion["joint"] = self._selected_joint()
        motion["type"] = self.motion_type_combo.currentData()
        motion["formula"] = self.formula_edit.text()

    def _invalidate_generated(self):
        """Fields changed after Generate: the frames no
        longer match what is shown, so the player/export/OK
        all wait for a fresh Generate and the pose returns
        to the starting placements."""
        if self._generated_signature is None:
            return
        self._stop_player()
        self._frames = 0
        self._frame = 0
        self._generated_signature = None
        restore_placements(self.doc, self._snapshot)

    def _on_joint_changed(self, *_args):
        if getattr(self, "_closed", True) or self._loading:
            return
        self._fill_motion_type_combo()
        self._on_fields_changed()

    def _on_fields_changed(self, *_args):
        if getattr(self, "_closed", True) or self._loading:
            return
        self._read_motion_fields()
        self._refusal = None
        self._generate_error = None
        if self._generated_signature is not None \
                and self._generated_signature \
                != self._signature():
            self._invalidate_generated()
        self._refresh_all()

    def _add_motion(self):
        joint = self._selected_joint()
        if joint is None:
            self._refusal = (
                "No Revolute, Slider or Cylindrical joint "
                "to drive -- create one with Joint first.")
            self._refresh_all()
            return
        self._motions.append({
            "joint": joint,
            "type": self.motion_type_combo.currentData(),
            "formula": self.formula_edit.text()})
        self._current = len(self._motions) - 1
        self._refusal = None
        self._generate_error = None
        if self._generated_signature is not None:
            self._invalidate_generated()
        self._refresh_all()

    def _remove_motion(self):
        if not (0 <= self._current < len(self._motions)):
            return
        del self._motions[self._current]
        self._current = min(self._current,
                            len(self._motions) - 1)
        self._refusal = None
        self._generate_error = None
        if self._generated_signature is not None:
            self._invalidate_generated()
        if self._current >= 0:
            self._load_motion_fields()
        self._refresh_all()

    def _on_motion_selected(self, row):
        if getattr(self, "_closed", True) or self._loading \
                or row < 0 or row == self._current \
                or row >= len(self._motions):
            return
        self._read_motion_fields()
        self._current = row
        self._load_motion_fields()
        self._refusal = None
        self._refresh_all()

    def _accept_pick(self, comp, doc_name, obj_name, sub):
        return self._refuse_pick(
            "Simulation motions are chosen from the joint "
            "list in this panel -- pick a joint there, "
            "then Add motion.",
            doc_name, obj_name, sub)

    # -- preview objects --------------------------------------------------
    def _reset_picks(self):
        self._stop_player()
        self._motions = []
        self._current = -1
        self._frames = 0
        self._frame = 0
        self._generated_signature = None
        self._generate_error = None
        self._exported_path = None
        self._combo_assembly_name = None

    def _undo_preview(self):
        self._stop_player()
        names = list(self._preview_motion_names)
        if self._preview_sim_name:
            names.append(self._preview_sim_name)
        if self._created_group_name:
            group = self.doc.getObject(
                self._created_group_name)
            if group is not None \
                    and not getattr(group, "Group", None):
                names.append(self._created_group_name)
        self._preview_motion_names = []
        self._preview_sim_name = None
        self._created_group_name = None
        self._frames = 0
        self._generated_signature = None
        if not names:
            return
        snapshot = [obj.Name for obj in
                    getattr(self._assembly, "Group", ())
                    or ()]
        for name in names:
            obj = self.doc.getObject(name)
            if obj is not None and self._scrub_rollback(obj):
                try:
                    self.doc.removeObject(name)
                except Exception as exc:  # noqa: BLE001
                    App.Console.PrintWarning(
                        "Modern Simulation: preview delete "
                        "failed (%s)\n" % exc)
        _restore_assembly_group(self.doc, self._assembly,
                                snapshot)

    def _sync_preview(self):
        # Generation is explicit (the Generate button): a
        # field edit never silently re-runs the solver or
        # moves parts.  See _invalidate_generated.
        pass

    # -- generate / player --------------------------------------------------
    def _generate(self):
        if self._closed or self._assembly is None:
            return False
        self._read_motion_fields()
        start, end, step, fps = self._times()
        errors = simulation_field_errors(
            self._assembly, self._motions, start, end,
            step, fps)
        if errors:
            self._generate_error = " ".join(errors)
            self._refusal = None
            self._refresh_all()
            return False
        self._stop_player()
        # initialValue and frame 0 mean the pose the panel
        # opened on, whatever frame is showing now.
        restore_placements(self.doc, self._snapshot)
        self._undo_preview()
        try:
            made = create_simulation(
                self._assembly, self._motions, start, end,
                step, fps)
            self._preview_sim_name = \
                made["simulation"].Name
            self._preview_motion_names = [
                obj.Name for obj in made["motions"]]
            if made["group_created"]:
                self._created_group_name = \
                    made["group"].Name
            frames = generate_simulation_frames(
                self._assembly, made["simulation"])
        except AssemblyToolsError as exc:
            self._generate_error = str(exc)
            self._frames = 0
            self._generated_signature = None
            restore_placements(self.doc, self._snapshot)
            self._refresh_all()
            return False
        self._frames = frames
        self._generated_signature = self._signature()
        self._generate_error = None
        self._refusal = None
        # Show the last frame, like the stock player: proof
        # the motion ran, labelled with its exact time.
        self._set_frame(frames - 1)
        self._refresh_all()
        return True

    def _set_frame(self, frame):
        if self._frames < 1 or self._assembly is None:
            return
        frame = max(0, min(int(frame), self._frames - 1))
        self._frame = frame
        self._assembly.updateForFrame(frame)
        self._loading = True
        try:
            self.frame_slider.setRange(0, self._frames - 1)
            self.frame_slider.setValue(frame)
        finally:
            self._loading = False
        self._update_frame_label()

    def _update_frame_label(self):
        if self._frames < 1:
            self.frame_label.setText("No frames yet")
            return
        start, _end, step, _fps = self._times()
        when = simulation_frame_time(start, step,
                                     self._frame)
        suffix = " (starting pose)" if self._frame == 0 \
            else ""
        self.frame_label.setText(
            "Frame %d / %d, t = %g s%s"
            % (self._frame, self._frames - 1, when, suffix))

    def _on_frame_changed(self, value):
        if getattr(self, "_closed", True) or self._loading \
                or not self._generated_current():
            return
        self._stop_player()
        self._set_frame(value)
        self._refresh_status()
        self._update_ok_button()

    def _step_frame(self, direction):
        if not self._generated_current():
            return
        self._stop_player()
        frame = self._frame + direction
        if frame < 0:
            frame = self._frames - 1
        elif frame > self._frames - 1:
            frame = 0
        self._set_frame(frame)
        self._refresh_status()
        self._update_ok_button()

    def _play(self, direction):
        if not self._generated_current():
            return
        self._player_direction = 1 if direction > 0 else -1
        if self._player_timer is None:
            self._player_timer = QtCore.QTimer()
            self._player_timer.timeout.connect(
                self._player_tick)
        _start, _end, _step, fps = self._times()
        self._player_timer.setInterval(
            max(1, int(round(1000.0 / fps))))
        self._player_timer.start()
        self._refresh_player_buttons()
        self._refresh_status()
        self._update_ok_button()

    def _player_tick(self):
        if self._closed or not self._generated_current():
            self._stop_player()
            return
        frame = self._frame + self._player_direction
        if frame < 0:
            frame = self._frames - 1
        elif frame > self._frames - 1:
            frame = 0
        self._set_frame(frame)

    def _stop_player(self):
        timer = getattr(self, "_player_timer", None)
        if timer is not None:
            try:
                timer.stop()
            except Exception:
                pass

    def _stop_clicked(self):
        self._stop_player()
        self._refresh_player_buttons()
        self._refresh_status()
        self._update_ok_button()

    def _refresh_player_buttons(self):
        generated = self._generated_current()
        self.stop_btn.setEnabled(
            generated and self._player_running())

    def _player_running(self):
        timer = getattr(self, "_player_timer", None)
        return bool(timer is not None and timer.isActive())

    # -- export -------------------------------------------------------------
    def _export_clicked(self):
        if not self._generated_current():
            return
        formats = "Animated GIF (*.gif);;MP4 Video (*.mp4)" \
                  ";;AVI Video (*.avi)"
        try:
            import av
            if "libvpx-vp9" in av.codecs_available:
                formats += ";;WebM Video (*.webm)"
        except Exception:
            pass
        path, _filter = QtWidgets.QFileDialog.getSaveFileName(
            self.form, "Export animation", "", formats)
        if not path:
            return
        if not os.path.splitext(path)[1]:
            path += ".gif"
        self.export_animation(path)

    def export_animation(self, path):
        """Export the generated frames to ``path`` (GIF, MP4,
        AVI or WebM by extension), rendering each frame from
        the 3D view like the stock export.  Returns True on
        success; failures are stated in the panel, never a
        dead button or a silent no-op.  The showing frame is
        restored afterwards."""
        if not self._generated_current():
            self._refusal = (
                "Generate the simulation first, then "
                "export its frames.")
            self._refresh_all()
            return False
        extension = os.path.splitext(path)[1].lower()
        if extension not in (".gif", ".mp4", ".avi",
                             ".webm"):
            self._refusal = (
                "Export as .gif, .mp4, .avi or .webm -- "
                "%r is not an animation format this panel "
                "writes." % extension)
            self._refresh_all()
            return False
        try:
            from PIL import Image
        except Exception:
            self._refusal = (
                "Export needs Pillow (PIL), which is not "
                "installed here. The frames still play in "
                "this panel.")
            self._refresh_all()
            return False
        if extension != ".gif":
            try:
                import av  # noqa: F401
            except Exception:
                self._refusal = (
                    "Video export needs PyAV, which is not "
                    "installed here. Export a .gif instead.")
                self._refresh_all()
                return False
        self._stop_player()
        view = None
        try:
            gui_doc = Gui.getDocument(self.doc)
            view = gui_doc.activeView() if gui_doc else None
        except Exception:
            view = None
        if view is None:
            self._refusal = (
                "Export needs the 3D view -- open the "
                "assembly in the canvas, then export.")
            self._refresh_all()
            return False
        _start, _end, _step, fps = self._times()
        showing = self._frame
        width, height = view.getSize()
        width -= width % 2
        height -= height % 2
        import tempfile
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                frame_files = []
                for index in range(self._frames):
                    self._set_frame(index)
                    Gui.updateGui()
                    frame_file = os.path.join(
                        temp_dir, "frame_%05d.png" % index)
                    view.saveImage(frame_file, width,
                                   height, "Current")
                    frame_files.append(frame_file)
                if extension == ".gif":
                    images = [Image.open(name)
                              for name in frame_files]
                    images[0].save(
                        path, save_all=True,
                        append_images=images[1:],
                        optimize=True,
                        duration=int(1000 / fps), loop=0)
                else:
                    self._write_video(path, frame_files,
                                      fps, (width, height))
        except Exception as exc:  # noqa: BLE001 - plain words
            self._refusal = (
                "Export failed (%s). Nothing was written "
                "to %s." % (exc, path))
            self._set_frame(showing)
            self._refresh_all()
            return False
        self._set_frame(showing)
        self._refusal = None
        self._exported_path = path
        self._refresh_all()
        return True

    def _write_video(self, path, frame_files, fps, size):
        import av
        import numpy as np
        from PIL import Image
        extension = os.path.splitext(path)[1].lower()
        with av.open(path, "w") as output:
            if extension == ".mp4":
                try:
                    stream = output.add_stream("libx264", fps)
                except Exception:
                    stream = output.add_stream("mpeg4", fps)
            elif extension == ".webm":
                stream = output.add_stream("libvpx-vp9", fps)
            else:
                stream = output.add_stream("mpeg4", fps)
            stream.width, stream.height = size
            for name in frame_files:
                image = Image.open(name).convert("RGB")
                frame = av.VideoFrame.from_ndarray(
                    np.array(image), format="rgb24")
                for packet in stream.encode(frame):
                    output.mux(packet)
            for packet in stream.encode(None):
                output.mux(packet)

    # -- validation / refresh ---------------------------------------------
    def _validation(self):
        if self._assembly is None:
            return (["No assembly in this document -- "
                      "create or activate one with Assembly "
                      "tools first."], "")
        if self._generate_error:
            return ([self._generate_error], "")
        start, end, step, fps = self._times()
        errors = simulation_field_errors(
            self._assembly, self._motions, start, end,
            step, fps)
        if errors:
            return errors, ""
        if not self._generated_current():
            return (["Generate the simulation to check it "
                      "runs, then play or export the frames. "
                      "OK stays greyed until the generated "
                      "frames match these motions."], "")
        names = "; ".join(
            "%s %s: %s" % (motion["joint"].Label,
                           motion["type"].lower(),
                           motion["formula"].strip())
            for motion in self._motions)
        summary = (
            "Generated %d frames (%s). Frame 0 is the "
            "starting pose. OK saves this simulation and "
            "puts every component back at its exact "
            "initial placement. Cancel creates nothing "
            "and restores the pose."
            % (self._frames, names))
        exported = getattr(self, "_exported_path", None)
        if exported:
            summary += " Exported to %s." % exported
        return [], summary

    def _formula_help_text(self):
        motion_type = self.motion_type_combo.currentData()
        if motion_type == "Linear":
            return ("Formula gives the joint distance in "
                    "millimetres at time t seconds. "
                    "initialValue is the distance now. "
                    "Example: initialValue + 5*time moves "
                    "5 mm per second. You can use + - * / "
                    "^, pi, sin, cos, arctan, exp and sqrt.")
        return ("Formula gives the joint angle in radians "
                "at time t seconds. initialValue is the "
                "angle now. Example: initialValue + "
                "(pi/4)*time turns 45 degrees per second "
                "(90 degrees in 2 s). You can use + - * / "
                "^, pi, sin, cos, arctan, exp and sqrt.")

    def _refresh_body(self):
        has_assembly = self._assembly is not None
        assembly_name = (self._assembly.Name
                         if has_assembly else None)
        if assembly_name != self._combo_assembly_name:
            self._fill_joint_combo()
        self.honesty_label.setText(
            simulation_honesty_text(self._assembly))
        self.formula_help.setText(self._formula_help_text())
        self._loading = True
        try:
            self.motion_list.clear()
            for index, motion in enumerate(self._motions):
                joint = motion.get("joint")
                self.motion_list.addItem(
                    "Motion %d: %s %s: %s"
                    % (index + 1,
                       joint.Label if joint else "?",
                       (motion.get("type") or "?").lower(),
                       (motion.get("formula")
                        or "").strip()))
            self.motion_list.setCurrentRow(self._current)
        finally:
            self._loading = False
        has_joint = self.joint_combo.count() > 0
        generated = self._generated_current()
        for widget in (self.joint_combo,
                       self.motion_type_combo,
                       self.formula_edit,
                       self.motion_list,
                       self.fps_spin, self.generate_btn):
            widget.setEnabled(has_assembly)
        for spin in self.time_spins.values():
            spin.setEnabled(has_assembly)
        self.add_motion_btn.setEnabled(
            has_assembly and has_joint)
        self.remove_motion_btn.setEnabled(
            has_assembly and bool(self._motions))
        for widget in (self.play_backward_btn,
                       self.step_backward_btn,
                       self.step_forward_btn,
                       self.play_forward_btn,
                       self.frame_slider, self.export_btn):
            widget.setEnabled(generated)
        self.stop_btn.setEnabled(
            generated and self._player_running())
        if generated:
            self._loading = True
            try:
                self.frame_slider.setRange(
                    0, self._frames - 1)
                self.frame_slider.setValue(self._frame)
            finally:
                self._loading = False
            self._update_frame_label()
        else:
            self.frame_label.setText("No frames yet")

    def _result_object(self):
        if self._preview_sim_name:
            return self.doc.getObject(
                self._preview_sim_name)
        return self._assembly

    def accept(self):
        if self._closed:
            return False
        observer = getattr(self, "_observer", None)
        if observer is not None:
            observer.flush_queued()
        self._read_motion_fields()
        messages, _summary = self._validation()
        if messages:
            self._refusal = None
            self._refresh_all()
            return False
        self._stop_player()
        # A simulation is a recipe, not a pose: restore the
        # exact initial placements and verify before
        # committing anything.
        restore_placements(self.doc, self._snapshot)
        mismatched = placements_mismatched(
            self.doc, self._snapshot, tolerance=1e-9)
        if mismatched:
            names = []
            for name in mismatched:
                obj = self.doc.getObject(name)
                names.append(obj.Label if obj is not None
                             else name)
            self._refusal = (
                "The components could not be put back "
                "exactly (%s), so the simulation was not "
                "saved. Cancel returns to the pose before "
                "this panel." % ", ".join(names))
            self._refresh_all()
            return False
        if not self._commit_open_transaction_or_refuse():
            return False
        self._accepted = True
        result = self._result_object()
        self._teardown()
        if result is not None and Gui is not None:
            try:
                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(result)
            except Exception as exc:  # noqa: BLE001 - warn
                App.Console.PrintWarning(
                    "Modern Simulation: selecting the "
                    "result failed (%s)\n" % exc)
        return True

    def _teardown_extra_steps(self):
        return [("stop simulation player",
                 self._stop_player)]



# ---------------------------------------------------------------------------
# Diagnostics + interference (ASM-6)
# ---------------------------------------------------------------------------

class GuidedContactSetsPanel(_ComponentPickPanel):
    """Guided contact-sets panel.

    Defines the sets stored on the assembly (name, members,
    suppressed) and the Enable flag, previewed live inside
    the panel transaction: Cancel / X restores the stored
    sets exactly.  Members are picked in the canvas or
    added from the component list.  The status states the
    honesty limits: enforcement covers drive-by-number and
    drag-component in the joint panel; a bound parameter,
    simulation playback and hand-edited placements are not
    clamped."""

    _title = "Contact sets"
    _intro = ("Group components into a set: with Enable "
              "contact sets on, driving or dragging one "
              "member stops at contact with the others "
              "instead of passing through them. Pick "
              "members in the canvas. Nothing is committed "
              "until OK.")
    _form_name = "ModernContactPanel"
    _status_name = "ModernContactStatus"
    _assembly_name = "ModernContactAssembly"

    def __init__(self, doc, assembly=None,
                 command_name="Contact sets",
                 panel_kind="assembly_contact"):
        self._sets = []
        self._enabled = False
        self._current = -1
        self._original = None
        super().__init__(doc, assembly=assembly,
                         command_name=command_name,
                         panel_kind=panel_kind)
        self._refresh_all()
        self._arm_form_destroyed_hook()

    # -- form ---------------------------------------------------------
    def _build_body(self, layout):
        self._register_pick_rows([
            {"name": "member", "button": "member_btn",
             "label": lambda _p: "Select"},
        ])
        self.enable_check = QtWidgets.QCheckBox(
            "Enable contact sets for this assembly")
        self.enable_check.setObjectName(
            "ModernContactEnable")
        self.enable_check.setToolTip(
            "On: driving or dragging a component stops at "
            "contact with the other components in its "
            "set. Off: components pass through each other "
            "as before. Stored with the document.")
        self.enable_check.toggled.connect(
            self._on_enable_toggled)
        layout.addWidget(self.enable_check)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Sets"), 1)
        self.new_set_btn = QtWidgets.QPushButton("New set")
        self.new_set_btn.setObjectName(
            "ModernContactNewSet")
        self.new_set_btn.clicked.connect(
            lambda _c=False: self._new_set())
        row.addWidget(self.new_set_btn)
        self.delete_set_btn = QtWidgets.QPushButton(
            "Delete set")
        self.delete_set_btn.setObjectName(
            "ModernContactDeleteSet")
        self.delete_set_btn.clicked.connect(
            lambda _c=False: self._delete_set())
        row.addWidget(self.delete_set_btn)
        layout.addLayout(row)
        self.set_list = QtWidgets.QListWidget()
        self.set_list.setObjectName("ModernContactSetList")
        self.set_list.currentRowChanged.connect(
            self._on_set_selected)
        layout.addWidget(self.set_list)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Name"))
        self.name_edit = QtWidgets.QLineEdit()
        self.name_edit.setObjectName("ModernContactName")
        self.name_edit.textChanged.connect(
            self._on_name_changed)
        row.addWidget(self.name_edit, 1)
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Members"), 1)
        self.member_btn = QtWidgets.QPushButton("Select")
        self.member_btn.setObjectName(
            "ModernContactMemberSelect")
        self.member_btn.setCheckable(True)
        row.addWidget(self.member_btn)
        layout.addLayout(row)
        self.member_list = QtWidgets.QListWidget()
        self.member_list.setObjectName(
            "ModernContactMemberList")
        layout.addWidget(self.member_list)
        row = QtWidgets.QHBoxLayout()
        self.component_combo = QtWidgets.QComboBox()
        self.component_combo.setObjectName(
            "ModernContactComponent")
        row.addWidget(self.component_combo, 1)
        self.add_btn = QtWidgets.QPushButton("Add")
        self.add_btn.setObjectName("ModernContactAdd")
        self.add_btn.clicked.connect(
            lambda _c=False: self._add_from_combo())
        row.addWidget(self.add_btn)
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        self.remove_btn = QtWidgets.QPushButton(
            "Remove member")
        self.remove_btn.setObjectName(
            "ModernContactRemoveMember")
        self.remove_btn.clicked.connect(
            lambda _c=False: self._remove_member())
        row.addWidget(self.remove_btn)
        self.clear_btn = QtWidgets.QPushButton("Clear")
        self.clear_btn.setObjectName(
            "ModernContactClearMembers")
        self.clear_btn.clicked.connect(
            lambda _c=False: self._clear_members())
        row.addWidget(self.clear_btn)
        row.addStretch(1)
        layout.addLayout(row)
        self.suppressed_check = QtWidgets.QCheckBox(
            "Suppressed (kept, not enforced)")
        self.suppressed_check.setObjectName(
            "ModernContactSuppressed")
        self.suppressed_check.setToolTip(
            "Suppressed: the set stays stored but its "
            "members pass through each other until it is "
            "unsuppressed.")
        self.suppressed_check.toggled.connect(
            self._on_suppressed_toggled)
        layout.addWidget(self.suppressed_check)
        self._connect_pick_row_button("member",
                                      self.member_btn)

    # -- state ----------------------------------------------------------
    def _set_assembly(self, assembly):
        super()._set_assembly(assembly)
        self._sets = contact_sets(assembly)
        self._enabled = bool(
            getattr(assembly, CONTACT_ENABLED_PROP, False)) \
            if assembly is not None else False
        self._current = 0 if self._sets else -1
        # The stored state at panel open, restored by
        # _undo_preview on Cancel / assembly switch.
        self._original = (assembly.Name if assembly
                          else None,
                          contact_sets(assembly),
                          self._enabled)

    def _current_set(self):
        if 0 <= self._current < len(self._sets):
            return self._sets[self._current]
        return None

    def _reset_picks(self):
        # Assembly switch: _set_assembly reloads the new
        # assembly's stored sets right after this.
        self._sets = []
        self._enabled = False
        self._current = -1

    def _undo_preview(self):
        # Restore the stored sets captured at panel open
        # (the preview writes live inside the transaction;
        # this also covers storage properties created by
        # the preview, which an abort alone may keep).
        if not self._original:
            return
        name, sets, enabled = self._original
        assembly = (self.doc.getObject(name)
                    if name else None)
        if assembly is not None and (
                contact_sets(assembly) != sets
                or bool(getattr(
                    assembly, CONTACT_ENABLED_PROP,
                    False)) != enabled):
            set_contact_sets(assembly, sets,
                             enabled=enabled)

    def _sync_preview(self):
        if self._assembly is None:
            return
        set_contact_sets(self._assembly, self._sets,
                         enabled=self._enabled)

    # -- edits ------------------------------------------------------------
    def _new_set(self):
        if self._assembly is None:
            return
        names = [entry["name"] for entry in self._sets]
        number = len(self._sets) + 1
        while "Contact set %d" % number in names:
            number += 1
        self._sets.append({
            "name": "Contact set %d" % number,
            "members": [], "suppressed": False})
        self._current = len(self._sets) - 1
        self._refusal = None
        self._sync_preview()
        self._refresh_all()

    def _delete_set(self):
        current = self._current_set()
        if current is None:
            return
        del self._sets[self._current]
        self._current = min(self._current,
                            len(self._sets) - 1)
        self._refusal = None
        self._sync_preview()
        self._sync_selection(self._member_objects())
        self._refresh_all()

    def _on_set_selected(self, row):
        if getattr(self, "_refreshing", False):
            return
        if 0 <= row < len(self._sets):
            self._current = row
            self._refusal = None
            self._sync_selection(self._member_objects())
            self._refresh_all()

    def _on_name_changed(self, text):
        current = self._current_set()
        if current is None or getattr(
                self, "_refreshing", False):
            return
        current["name"] = text
        self._sync_preview()
        self._refresh_set_list()
        self._refresh_status()
        self._update_ok_button()

    def _on_enable_toggled(self, checked):
        if getattr(self, "_closed", True) or getattr(
                self, "_refreshing", False):
            return
        self._enabled = bool(checked)
        self._refusal = None
        self._sync_preview()
        self._refresh_all()

    def _on_suppressed_toggled(self, checked):
        current = self._current_set()
        if current is None or getattr(
                self, "_refreshing", False):
            return
        current["suppressed"] = bool(checked)
        self._refusal = None
        self._sync_preview()
        self._refresh_all()

    def _member_objects(self):
        current = self._current_set()
        if current is None or self._assembly is None:
            return []
        objects, _missing, _suppressed = \
            contact_member_objects(self._assembly, current)
        return objects

    def _add_member(self, comp):
        current = self._current_set()
        if current is None:
            self._new_set()
            current = self._current_set()
        if comp.Name in current["members"]:
            return ("%s is already in %s -- pick another "
                    "component, or remove it from the list "
                    "first." % (comp.Label, current["name"]))
        current["members"].append(comp.Name)
        return None

    def _accept_pick(self, comp, doc_name, obj_name, sub):
        problem = self._add_member(comp)
        if problem:
            return self._refuse_pick(problem, doc_name,
                                     obj_name, sub)
        self._refusal = None
        self._sync_preview()
        self._sync_selection(self._member_objects())
        self._refresh_all()
        return True

    def _on_selection_unpick(self, doc_name, obj_name, sub):
        if self._closed or self._applying:
            return
        current = self._current_set()
        if current is None:
            return
        comp, _refusal = self._picked_component(
            doc_name, obj_name, sub)
        if comp is not None and \
                comp.Name in current["members"]:
            current["members"].remove(comp.Name)
            self._sync_preview()
            self._refresh_all()

    def _add_from_combo(self):
        name = self.component_combo.currentData()
        comp = self.doc.getObject(name) if name else None
        if comp is None:
            return
        problem = self._add_member(comp)
        self._refusal = problem
        if problem is None:
            self._sync_preview()
            self._sync_selection(self._member_objects())
        self._refresh_all()

    def _remove_member(self):
        current = self._current_set()
        row = self.member_list.currentRow()
        if current is None or not (
                0 <= row < len(current["members"])):
            return
        del current["members"][row]
        self._refusal = None
        self._sync_preview()
        self._sync_selection(self._member_objects())
        self._refresh_all()

    def _clear_members(self):
        current = self._current_set()
        if current is None:
            return
        current["members"] = []
        self._refusal = None
        self._sync_preview()
        self._sync_selection([])
        self._refresh_all()

    # -- validation / refresh ----------------------------------------------
    def _validation(self):
        if self._assembly is None:
            return (["No assembly in this document -- "
                      "create or activate one with Assembly "
                      "tools first."], "")
        messages = []
        names = [entry["name"].strip()
                 for entry in self._sets]
        for entry in self._sets:
            if not entry["name"].strip():
                messages.append(
                    "Every set needs a name -- type one "
                    "for the unnamed set.")
            elif names.count(entry["name"].strip()) > 1:
                messages.append(
                    "Two sets are both called %s -- rename "
                    "one so the stop message can say which "
                    "set met." % entry["name"].strip())
            if len(entry["members"]) < 2:
                messages.append(
                    "%s needs at least two components "
                    "(%d picked) -- pick members in the "
                    "canvas, or delete the set."
                    % (entry["name"] or "The set",
                       len(entry["members"])))
        if messages:
            return messages, ""
        if not self._sets:
            summary = (
                "OK saves no contact sets for %s%s. "
                "New set defines one."
                % (self._assembly.Label,
                   ", with Enable on" if self._enabled
                   else ""))
            return [], summary
        described = []
        for entry in self._sets:
            objects, missing, suppressed = \
                contact_member_objects(self._assembly,
                                       entry)
            labels = [obj.Label for obj in objects]
            labels += ["%s (suppressed, skipped)"
                       % obj.Label for obj in suppressed]
            labels += ["%s (gone, skipped)" % name
                       for name in missing]
            described.append(
                "%s: %s%s" % (
                    entry["name"], ", ".join(labels),
                    " (suppressed)" if entry["suppressed"]
                    else ""))
        summary = (
            "OK saves %s for %s, Enable %s. Driving or "
            "dragging a member in the joint panel stops "
            "at contact; a bound parameter, simulation "
            "playback and hand-edited placements are not "
            "clamped."
            % ("; ".join(described), self._assembly.Label,
               "ON" if self._enabled else "OFF"))
        return [], summary

    def _refresh_set_list(self):
        self.set_list.blockSignals(True)
        self.set_list.clear()
        for entry in self._sets:
            self.set_list.addItem(
                "%s (%d components)%s"
                % (entry["name"] or "(unnamed)",
                   len(entry["members"]),
                   ", suppressed" if entry["suppressed"]
                   else ""))
        if 0 <= self._current < self.set_list.count():
            self.set_list.setCurrentRow(self._current)
        self.set_list.blockSignals(False)

    def _refresh_body(self):
        has_assembly = self._assembly is not None
        current = self._current_set()
        self._refreshing = True
        try:
            self.enable_check.setChecked(self._enabled)
            self.enable_check.setEnabled(has_assembly)
            self._refresh_set_list()
            self.name_edit.setText(
                current["name"] if current else "")
            self.name_edit.setEnabled(
                has_assembly and current is not None)
            self.member_list.clear()
            if current is not None and has_assembly:
                by_name = dict(
                    (comp.Name, comp) for comp in
                    assembly_components(self._assembly))
                for name in current["members"]:
                    comp = by_name.get(name)
                    if comp is None:
                        text = "%s (gone, skipped)" % name
                    elif bool(getattr(comp, "Suppressed",
                                      False)):
                        text = ("%s (%s, suppressed, "
                                "skipped)"
                                % (comp.Label, comp.Name))
                    else:
                        text = "%s (%s)" % (comp.Label,
                                            comp.Name)
                    self.member_list.addItem(text)
            self.component_combo.blockSignals(True)
            self.component_combo.clear()
            if has_assembly:
                for comp in assembly_components(
                        self._assembly):
                    self.component_combo.addItem(
                        "%s (%s)" % (comp.Label, comp.Name),
                        comp.Name)
            self.component_combo.blockSignals(False)
            self.suppressed_check.setChecked(
                bool(current and current["suppressed"]))
            self.suppressed_check.setEnabled(
                has_assembly and current is not None)
        finally:
            self._refreshing = False
        self.new_set_btn.setEnabled(has_assembly)
        self.delete_set_btn.setEnabled(
            has_assembly and current is not None)
        self.member_btn.setEnabled(has_assembly)
        self.member_btn.setChecked(has_assembly)
        self.add_btn.setEnabled(has_assembly)
        self.component_combo.setEnabled(has_assembly)
        self.remove_btn.setEnabled(
            has_assembly and current is not None
            and bool(current["members"]))
        self.clear_btn.setEnabled(
            has_assembly and current is not None
            and bool(current["members"]))

    def _result_object(self):
        return self._assembly


def assembly_status_banner_enabled():
    """ASM-6: is the diagnostics status banner on? (D8,
    default ON).  The banner is the plain-words solve status
    at the top of the diagnostics panel; off hides only it."""
    try:
        return _param_group().GetBool(
            _Registry.toggle("assembly_status_banner")["param"],
            True)
    except Exception:
        return True


def set_assembly_status_banner(enabled):
    """Set the status-banner toggle and persist it (D8).  An
    open diagnostics panel shows/hides its banner at once;
    the diagnostics list and interference check stay usable
    either way."""
    _param_group().SetBool(
        _Registry.toggle("assembly_status_banner")["param"],
        bool(enabled))
    App.saveParameter()
    panel = _PanelBase.get_active_panel()
    if isinstance(panel, GuidedDiagnosticsPanel):
        panel._refresh_banner()
    App.Console.PrintMessage(
        "ModernDisplay: assembly status banner %s.\n"
        % ("ON" if enabled else "OFF"))
    return bool(enabled)


def assembly_interference_on_solve_enabled():
    """ASM-6: check interference on solve? (D8, the one
    default-OFF switch -- the boolean check is expensive on
    large assemblies, so it never runs unasked; the panel's
    Run check button is the on-demand path)."""
    try:
        return _param_group().GetBool(
            _Registry.toggle(
                "assembly_interference_on_solve")["param"],
            False)
    except Exception:
        return False


def set_assembly_interference_on_solve(enabled):
    """Set the check-interference-on-solve toggle and persist
    it (D8, default OFF).

    The persisted preference is the switch; the mechanism is
    each assembly's own ``CheckInterference`` property (the
    App layer runs the check inside solve() only when it is
    true).  Applying the switch writes that property on every
    open assembly, each document in its own transaction, so a
    plain solve afterwards honours it; an open diagnostics
    panel reflects it in its checkbox and syncs its assembly
    inside the panel transaction instead (Cancel restores the
    property exactly).  A newly created assembly starts with
    the property off and is synced when the diagnostics panel
    next opens on it or the switch is next applied."""
    enabled = bool(enabled)
    _param_group().SetBool(
        _Registry.toggle(
            "assembly_interference_on_solve")["param"], enabled)
    App.saveParameter()
    panel = _PanelBase.get_active_panel()
    diag_panel = panel if isinstance(
        panel, GuidedDiagnosticsPanel) else None
    if diag_panel is not None:
        diag_panel._apply_on_solve(enabled)
    for doc in list(App.listDocuments().values()):
        targets = [
            asm for asm in assemblies(doc)
            if bool(getattr(asm, "CheckInterference", False))
            != enabled]
        if diag_panel is not None and doc is diag_panel.doc:
            # The panel's assembly was synced above, inside the
            # panel transaction; any other assembly in the same
            # document rides that transaction too.
            for asm in targets:
                if asm is not diag_panel._assembly:
                    asm.CheckInterference = enabled
            continue
        if not targets:
            continue
        try:
            doc.openTransaction(
                "Check interference on solve")
            for asm in targets:
                asm.CheckInterference = enabled
            doc.commitTransaction()
        except Exception as exc:  # noqa: BLE001 - warn, D6
            App.Console.PrintWarning(
                "Modern Assembly: could not apply the "
                "interference-on-solve switch in %s (%s)\n"
                % (doc.Label, exc))
            try:
                doc.abortTransaction()
            except Exception as abort_exc:  # noqa: BLE001
                App.Console.PrintWarning(
                    "Modern Assembly: abort after the failed "
                    "interference-on-solve apply also failed "
                    "(%s)\n" % abort_exc)
    App.Console.PrintMessage(
        "ModernDisplay: check interference on solve %s.\n"
        % ("ON" if enabled else "OFF"))
    return enabled


def assembly_components(assembly):
    """Top-level components of ``assembly``: its direct
    children that are parts, bodies, links or sub-assemblies
    (the Joints group, origin datums, joint-like objects and
    view/snapshot/bom helpers are not components)."""
    out = []
    if assembly is None:
        return out
    for obj in getattr(assembly, "Group", ()) or ():
        if obj.TypeId == "Assembly::JointGroup":
            continue
        if _is_joint_object(obj):
            continue
        if obj.TypeId.startswith(("App::Origin", "App::Plane",
                                  "App::Line", "App::Point")):
            continue
        if not (obj.isDerivedFrom("App::Link")
                or obj.isDerivedFrom("App::Part")
                or obj.isDerivedFrom("Part::Feature")):
            continue
        out.append(obj)
    return out


# ---------------------------------------------------------------------------
# Contact sets: groups of components that stop against each
# other on the guided motion paths (drive by number and drag
# component in the joint panel).
#
# Storage: two document properties on the assembly itself --
# the set list as JSON (name, member internal names,
# suppressed flag) and the enabled flag -- so sets save and
# reload with the file and need no proxy object.  Members
# are named by internal name, which is stable across
# save/reload; a member that no longer exists, or is
# suppressed, is skipped and named in the panel, never
# silently enforced.
#
# Collision: exact solid intersection volume behind a
# bounding-box broadphase.  Pairs whose boxes are disjoint
# or only touching never run a boolean; touching faces
# measure a common volume of exactly 0 (probe-verified),
# and overlap counts only above CONTACT_OVERLAP_TOLERANCE.
# Pairs are only ever within one non-suppressed set, so
# there is no all-pairs mesh checking: cost per pose is
# bbox checks per set pair plus booleans only where boxes
# actually overlap.
# ---------------------------------------------------------------------------

CONTACT_SETS_PROP = "ModernContactSets"
CONTACT_ENABLED_PROP = "ModernContactSetsEnabled"
# mm^3 of common volume above which two members count as
# interpenetrating rather than touching.
CONTACT_OVERLAP_TOLERANCE = 1e-4
# Bounded work per drive / per drag move: the path is
# sampled so a fast move cannot tunnel through a thin
# member, then bisected to the contact point.
CONTACT_MAX_SAMPLES_DRIVE = 64
CONTACT_MAX_SAMPLES_DRAG = 16
CONTACT_BISECT_STEPS = 24


def contact_sets_feature_enabled():
    """The D8 "Contact sets" switch, default ON.  Off hides
    the feature surface (the Assemble panel returns to its
    earlier disabled entries) and stops all enforcement;
    the sets stored in documents are left untouched."""
    try:
        return bool(_param_group().GetBool(
            _Registry.toggle(
                "modern_chrome_contact_sets")["param"], True))
    except Exception:
        return True


def _ensure_contact_props(assembly):
    """Create the two storage properties on ``assembly`` if
    they are not there yet.  Returns True when both exist."""
    if assembly is None:
        return False
    props = getattr(assembly, "PropertiesList", ()) or ()
    try:
        if CONTACT_SETS_PROP not in props:
            assembly.addProperty(
                "App::PropertyString", CONTACT_SETS_PROP,
                "Contact sets",
                "Contact sets in this assembly: groups of "
                "components that stop against each other "
                "when driven or dragged.")
        if CONTACT_ENABLED_PROP not in props:
            assembly.addProperty(
                "App::PropertyBool", CONTACT_ENABLED_PROP,
                "Contact sets",
                "Enable contact sets: driving or dragging "
                "a component stops at contact with the "
                "other components in its set.")
    except Exception as exc:  # noqa: BLE001 - reported, D6
        App.Console.PrintWarning(
            "Modern Contact sets: could not store contact "
            "sets on %s (%s)\n" % (assembly.Label, exc))
        return False
    return True


def contact_sets(assembly):
    """The stored sets of ``assembly`` as a list of
    {"name", "members" (internal names), "suppressed"}
    dicts.  [] when none are stored; never raises."""
    if assembly is None:
        return []
    raw = getattr(assembly, CONTACT_SETS_PROP, "") or ""
    try:
        data = json.loads(raw) if raw else []
    except Exception:
        return []
    out = []
    for entry in data if isinstance(data, list) else []:
        if not isinstance(entry, dict):
            continue
        members = [str(name) for name
                   in entry.get("members") or []
                   if isinstance(name, str) and name]
        out.append({
            "name": str(entry.get("name") or "Contact set"),
            "members": members,
            "suppressed": bool(entry.get("suppressed")),
        })
    return out


def contact_sets_enabled(assembly):
    """Is enforcement on for ``assembly``?  The D8 feature
    switch AND the assembly's own stored Enable flag
    (default OFF: enforcement is opt-in per assembly)."""
    if assembly is None or not contact_sets_feature_enabled():
        return False
    return bool(getattr(assembly, CONTACT_ENABLED_PROP,
                        False))


def set_contact_sets(assembly, sets, enabled=None):
    """Store ``sets`` (and the Enable flag when given) on
    ``assembly``.  The caller owns the transaction.  Member
    names are de-duplicated in order; returns the stored
    list, or None when storage failed."""
    if not _ensure_contact_props(assembly):
        return None
    clean = []
    for entry in sets or []:
        members = []
        for name in entry.get("members") or []:
            if name and name not in members:
                members.append(str(name))
        clean.append({
            "name": str(entry.get("name") or "Contact set"),
            "members": members,
            "suppressed": bool(entry.get("suppressed")),
        })
    try:
        setattr(assembly, CONTACT_SETS_PROP,
                json.dumps(clean))
        if enabled is not None:
            setattr(assembly, CONTACT_ENABLED_PROP,
                    bool(enabled))
    except Exception as exc:  # noqa: BLE001 - reported, D6
        App.Console.PrintWarning(
            "Modern Contact sets: could not write contact "
            "sets on %s (%s)\n" % (assembly.Label, exc))
        return None
    return clean


def contact_member_objects(assembly, contact_set):
    """(objects, missing_names, suppressed_objects) for one
    set: members resolved to top-level components of the
    assembly.  Suppressed components (pattern elements) are
    returned separately -- they neither block nor are
    blocked while suppressed."""
    by_name = dict((comp.Name, comp) for comp
                   in assembly_components(assembly))
    objects, missing, suppressed = [], [], []
    for name in contact_set.get("members") or []:
        comp = by_name.get(name)
        if comp is None:
            missing.append(name)
        elif bool(getattr(comp, "Suppressed", False)):
            suppressed.append(comp)
        else:
            objects.append(comp)
    return objects, missing, suppressed


def contact_pairs(assembly):
    """[(set_name, comp_a, comp_b)] for every pair inside a
    non-suppressed set, de-duplicated across sets (the
    first set naming a pair owns it).  Grounded members
    are included: they block like any other member."""
    pairs = []
    seen = set()
    for contact_set in contact_sets(assembly):
        if contact_set["suppressed"]:
            continue
        objects, _missing, _suppressed = \
            contact_member_objects(assembly, contact_set)
        for index, comp_a in enumerate(objects):
            for comp_b in objects[index + 1:]:
                key = tuple(sorted((comp_a.Name,
                                    comp_b.Name)))
                if key in seen:
                    continue
                seen.add(key)
                pairs.append((contact_set["name"],
                              comp_a, comp_b))
    return pairs


def _contact_shape(comp):
    shape = getattr(comp, "Shape", None)
    if shape is None:
        return None
    try:
        if shape.isNull() or not shape.Solids:
            return None
    except Exception:
        return None
    return shape


def _boxes_overlap(box_a, box_b):
    """True when the boxes share volume (touching faces or
    edges do not count), so a boolean is worth running."""
    return bool(
        min(box_a.XMax, box_b.XMax)
        > max(box_a.XMin, box_b.XMin)
        and min(box_a.YMax, box_b.YMax)
        > max(box_a.YMin, box_b.YMin)
        and min(box_a.ZMax, box_b.ZMax)
        > max(box_a.ZMin, box_b.ZMin))


def contact_overlaps(assembly, pairs=None, stats=None):
    """[(set_name, comp_a, comp_b, volume)] for the pairs
    interpenetrating at the current pose.  Bounding-box
    broadphase first; a boolean runs only where boxes
    overlap.  ``stats`` (a dict) accumulates "pairs" and
    "booleans" counts so callers can prove the bound."""
    if pairs is None:
        pairs = contact_pairs(assembly)
    out = []
    for set_name, comp_a, comp_b in pairs:
        if stats is not None:
            stats["pairs"] = stats.get("pairs", 0) + 1
        shape_a = _contact_shape(comp_a)
        shape_b = _contact_shape(comp_b)
        if shape_a is None or shape_b is None:
            continue
        if not _boxes_overlap(shape_a.BoundBox,
                              shape_b.BoundBox):
            continue
        if stats is not None:
            stats["booleans"] = stats.get("booleans", 0) + 1
        try:
            volume = float(shape_a.common(shape_b).Volume)
        except Exception as exc:  # noqa: BLE001 - D6
            App.Console.PrintWarning(
                "Modern Contact sets: overlap check "
                "between %s and %s failed (%s)\n"
                % (comp_a.Label, comp_b.Label, exc))
            continue
        if volume > CONTACT_OVERLAP_TOLERANCE:
            out.append((set_name, comp_a, comp_b, volume))
    return out


def _placement_moved(before, after):
    if before is None or after is None:
        return True
    try:
        if before.Base.distanceToPoint(after.Base) > 1e-7:
            return True
        angle = before.Rotation.inverted().multiply(
            after.Rotation).Angle
        return abs(angle) > 1e-9
    except Exception:
        return True


def contact_clamp(assembly, pose, start, target,
                  max_samples=CONTACT_MAX_SAMPLES_DRIVE):
    """Move from ``start`` values to ``target`` values via
    ``pose(values)``, stopping at contact.

    ``start``/``target`` are dicts of drive values (angle
    and/or length); ``pose`` applies a values dict and
    solves.  Returns a dict: "values" (the accepted pose,
    already applied), "stopped" (True when contact cut the
    move short), "pair" ((set, label_a, label_b) met, or
    None), "refusal" (plain-words text when the start pose
    already overlaps, else None), and work counters
    "samples"/"booleans"/"pairs".

    Only pairs where a member actually moves between start
    and target are enforced, so an unrelated overlap
    elsewhere in the assembly does not block this move.
    The path is sampled (step from the smallest member
    size, capped) so a long drive cannot tunnel through a
    thin member, then bisected; the accepted pose is the
    clear side of contact.  An already-overlapping start
    refuses the whole move and leaves the start pose
    standing -- never a silent teleport out of overlap.
    With enforcement off (or no set pairs) the target pose
    is applied exactly as before, with no checks at all.
    """
    stats = {"pairs": 0, "booleans": 0}
    result = {"values": dict(target), "stopped": False,
              "pair": None, "refusal": None, "samples": 0,
              "booleans": 0, "pairs": 0}
    pairs = (contact_pairs(assembly)
             if contact_sets_enabled(assembly) else [])
    if not pairs:
        pose(dict(target))
        return result

    def finish(values):
        result["values"] = dict(values)
        result["booleans"] = stats["booleans"]
        result["pairs"] = stats["pairs"]
        return result

    def interp(fraction):
        return dict(
            (key, start[key] + (target[key] - start[key])
             * fraction) for key in target)

    # Which pairs does this move actually involve?  Pose
    # the target once and compare member placements.
    pose(dict(start))
    members = {}
    for _set_name, comp_a, comp_b in pairs:
        for comp in (comp_a, comp_b):
            if comp.Name not in members:
                members[comp.Name] = (
                    comp, App.Placement(comp.Placement))
    pose(dict(target))
    moved = set(
        name for name, (comp, before) in members.items()
        if _placement_moved(before, comp.Placement))
    relevant = [pair for pair in pairs
                if pair[1].Name in moved
                or pair[2].Name in moved]
    if not relevant:
        return finish(target)

    # Already overlapping at the start: refuse, pose left
    # exactly at the start.
    pose(dict(start))
    overlaps = contact_overlaps(assembly, relevant, stats)
    if overlaps:
        set_name, comp_a, comp_b, _volume = overlaps[0]
        result["refusal"] = (
            "%s already overlaps %s in %s, so this move "
            "was refused and nothing moved. Move the parts "
            "apart with Enable Contact Sets off (or undo), "
            "then turn it back on."
            % (comp_a.Label, comp_b.Label, set_name))
        result["pair"] = (set_name, comp_a.Label,
                          comp_b.Label)
        return finish(start)

    delta = max([abs(target[key] - start[key])
                 for key in target] or [0.0])
    if delta <= 0.0:
        return finish(target)

    # Sample step: half the smallest member dimension, so
    # a member cannot be jumped over unseen; bounded.
    smallest = None
    for _set_name, comp_a, comp_b in relevant:
        for comp in (comp_a, comp_b):
            shape = _contact_shape(comp)
            if shape is None:
                continue
            box = shape.BoundBox
            extent = min(box.XLength, box.YLength,
                         box.ZLength)
            if extent > 0 and (smallest is None
                               or extent < smallest):
                smallest = extent
    step = (smallest / 2.0) if smallest else delta
    step = max(0.5, min(10.0, step))
    samples = int(math.ceil(delta / step))
    samples = max(1, min(int(max_samples), samples))
    result["samples"] = samples

    clear_fraction = 0.0
    hit = None
    for index in range(1, samples + 1):
        fraction = index / float(samples)
        pose(interp(fraction))
        overlaps = contact_overlaps(assembly, relevant,
                                    stats)
        if overlaps:
            hit = (fraction, overlaps[0])
            break
        clear_fraction = fraction
    if hit is None:
        return finish(target)

    # Bisect between the last clear sample and the first
    # overlapping one; accept the clear side.
    low, high = clear_fraction, hit[0]
    for _step in range(CONTACT_BISECT_STEPS):
        if (high - low) * delta < 1e-3:
            break
        mid = (low + high) / 2.0
        pose(interp(mid))
        if contact_overlaps(assembly, relevant, stats):
            high = mid
        else:
            low = mid
    values = interp(low)
    pose(values)
    set_name, comp_a, comp_b, _volume = hit[1]
    result["stopped"] = True
    result["pair"] = (set_name, comp_a.Label, comp_b.Label)
    return finish(values)


def toggle_contact_sets(assembly=None, doc=None):
    """Flip Enable Contact Sets for one assembly (the
    active assembly, else the first in the document) in
    its own transaction, saying the new state in plain
    words.  Returns (assembly, enabled) or (None, False)
    with a plain-words reason shown."""
    doc = doc or App.ActiveDocument
    if doc is None:
        _PanelBase.show_visible_message(
            "No document is open -- open an assembly "
            "first, then enable contact sets.")
        return None, False
    if assembly is None:
        assembly = active_assembly(doc)
    if assembly is None:
        roots = assemblies(doc)
        assembly = roots[0] if roots else None
    if assembly is None:
        _PanelBase.show_visible_message(
            "No assembly in this document -- create one "
            "with Assembly tools first, then enable "
            "contact sets.")
        return None, False
    enabled = not bool(getattr(assembly,
                               CONTACT_ENABLED_PROP, False))
    try:
        doc.openTransaction("Enable contact sets")
        stored = set_contact_sets(
            assembly, contact_sets(assembly),
            enabled=enabled)
        if stored is None:
            raise AssemblyToolsError(
                "contact sets could not be stored")
        doc.commitTransaction()
    except Exception as exc:  # noqa: BLE001 - D6
        try:
            doc.abortTransaction()
        except Exception as abort_exc:  # noqa: BLE001
            App.Console.PrintWarning(
                "Modern Contact sets: abort after the "
                "failed Enable change also failed (%s)\n"
                % abort_exc)
        _PanelBase.visible_refusal(
            "Enable Contact Sets could not be changed "
            "(%s). Nothing was written." % exc)
        return assembly, not enabled
    sets = contact_sets(assembly)
    if enabled and not sets:
        text = ("Contact sets are ON for %s, but no sets "
                "are defined yet -- Contact Sets in the "
                "Assemble panel defines them."
                % assembly.Label)
    elif enabled:
        text = ("Contact sets are ON for %s: driving or "
                "dragging a component stops at contact "
                "with the other components in its set."
                % assembly.Label)
    else:
        text = ("Contact sets are OFF for %s: components "
                "pass through each other when driven or "
                "dragged." % assembly.Label)
    _PanelBase.show_visible_message(text)
    return assembly, enabled


def _ref_object_and_subs(ref):
    """(object, [sub, ...]) for a joint reference in either
    stored form, or (None, [])."""
    if ref is None:
        return None, []
    if hasattr(ref, "Name") and hasattr(ref, "TypeId"):
        return ref, []
    try:
        obj = ref[0]
        subs = ref[1] if len(ref) > 1 else []
    except Exception:
        return None, []
    if isinstance(subs, str):
        subs = [subs]
    return obj, list(subs or [])


def _component_for_ref(assembly, ref, components):
    """The top-level component a joint reference names, or
    None.  Both stored forms resolve: the reference object is
    the component itself, or an assembly/root whose sub-path
    names the component ("Mover.Face1"); a nested object
    resolves to the direct assembly child containing it."""
    obj, subs = _ref_object_and_subs(ref)
    if obj is None:
        return None
    by_name = dict((c.Name, c) for c in components)
    if obj.Name in by_name:
        return by_name[obj.Name]
    for sub in subs:
        head = (sub or "").split(".")[0]
        if head in by_name:
            return by_name[head]
    for comp in components:
        if obj in _assembly_descendants(comp):
            return comp
    return None


def _joint_suppressed(obj):
    return bool(getattr(obj, "Suppressed", False))


def diagnostics_graph(assembly):
    """Grounded / free / island derivation for ``assembly``
    (headless-safe, no solve): the component graph from
    grounded joints, active connecting joints and rigid
    groups.  Coupling joints alone do not connect a component
    to ground (they only couple motion), and suppressed
    joints/groups do not connect anything."""
    components = assembly_components(assembly)
    grounded = []
    edges = dict((c.Name, set()) for c in components)

    def connect(a, b):
        if a is None or b is None or a is b:
            return
        edges[a.Name].add(b.Name)
        edges[b.Name].add(a.Name)

    for obj in joint_group_objects(assembly):
        if _joint_suppressed(obj):
            continue
        kind = joint_like_kind(obj)
        if kind == "ground":
            comp = _component_for_ref(
                assembly, obj.ObjectToGround, components)
            if comp is not None and comp not in grounded:
                grounded.append(comp)
        elif kind == "rigid":
            members = [
                _component_for_ref(assembly, member, components)
                for member in
                (getattr(obj, "ObjectsToRigidGroup", None) or ())]
            members = [m for m in members if m is not None]
            for member in members[1:]:
                connect(members[0], member)
        elif kind == "joint":
            if getattr(obj, "JointType", None) \
                    in JOINT_COUPLING_TYPES:
                continue
            connect(
                _component_for_ref(
                    assembly, getattr(obj, "Reference1", None),
                    components),
                _component_for_ref(
                    assembly, getattr(obj, "Reference2", None),
                    components))
    by_name = dict((c.Name, c) for c in components)
    grounded_names = set(c.Name for c in grounded)
    connected_names = set(grounded_names)
    frontier = list(grounded_names)
    while frontier:
        name = frontier.pop()
        for other in edges.get(name, ()):
            if other not in connected_names:
                connected_names.add(other)
                frontier.append(other)
    free = [c for c in components
            if c.Name not in grounded_names
            and not edges.get(c.Name)]
    # Jointed islands: edge-connected groups with no path to
    # ground (free singletons are reported as free, above).
    islands = []
    seen = set()
    for comp in components:
        if comp.Name in seen \
                or comp.Name in connected_names \
                or not edges.get(comp.Name):
            continue
        group = []
        frontier = [comp.Name]
        while frontier:
            name = frontier.pop()
            if name in seen:
                continue
            seen.add(name)
            group.append(by_name[name])
            frontier.extend(edges.get(name, ()))
        group.sort(key=lambda c: components.index(c))
        islands.append(group)
    connected = [c for c in components
                 if c.Name in connected_names
                 and c.Name not in grounded_names]
    return {
        "components": components,
        "grounded": grounded,
        "connected": connected,
        "free": free,
        "islands": islands,
        "edges": edges,
    }


def _names(objects):
    return ", ".join(obj.Label for obj in objects)


def solve_status_text(rc, graph=None):
    """Plain-words solve outcome (never a raw code).  ``rc``
    is None before any solve."""
    if rc is None:
        return ("Not solved yet -- click Solve / refresh to "
                "solve and read the diagnostics.")
    if rc == 0:
        return ("Solved. Every component is grounded or "
                "jointed to a grounded component.")
    if rc == -6:
        return ("Nothing is grounded, so the assembly cannot "
                "solve. Ground a component first.")
    if rc == -5:
        detail = []
        if graph:
            if graph["free"]:
                detail.append(
                    "free component%s %s %s neither grounded "
                    "nor jointed"
                    % ("s" if len(graph["free"]) > 1 else "",
                       _names(graph["free"]),
                       "are" if len(graph["free"]) > 1 else "is"))
            for island in graph["islands"]:
                detail.append(
                    "%s are jointed to each other but have no "
                    "path to ground" % _names(island))
        if detail:
            return ("The assembly cannot solve yet: %s."
                    % "; ".join(detail))
        return ("The assembly cannot solve yet: a joint is "
                "malformed, broken, or has no path to ground "
                "-- see the diagnostics list.")
    if rc == -4:
        return ("The assembly is over-constrained: the joints "
                "ask for more than the parts can give. Remove "
                "or suppress a joint.")
    if rc == -3:
        return ("Conflicting joints: two or more joints "
                "disagree about where a part belongs.")
    if rc == -2:
        return ("Redundant joints: at least one joint repeats "
                "a constraint another joint already makes.")
    if rc == -1:
        return ("The solver failed to solve this assembly. "
                "Check the joints named below, then solve "
                "again.")
    return ("The assembly could not solve. Check the "
            "diagnostics below, then solve again.")


def _joint_at_index(assembly, index):
    """The JointGroup object at a report ``index``, or None
    (-1 names a joint in a sub-assembly; an out-of-range
    index names nothing here)."""
    group = existing_joint_group(assembly)
    if group is None or index is None or index < 0:
        return None
    objects = list(group.Group)
    if index >= len(objects):
        return None
    return objects[index]


def _objects_by_name(doc, names):
    out = []
    for name in names or ():
        obj = doc.getObject(name) if doc is not None else None
        out.append((name, obj))
    return out


def diagnostics_report(assembly, solve_rc=None):
    """Everything the diagnostics panel renders, from real
    state: the grounded/free/island graph plus the last
    solve's redundant / conflicting / malformed / clamp /
    coupling reports.  ``solve_rc`` None means no solve has
    run in the panel yet, so the per-solve lists are reported
    as not checked rather than as a false "none"."""
    graph = diagnostics_graph(assembly)
    solved = solve_rc is not None
    report = dict(graph)
    report["solve_rc"] = solve_rc
    report["solved"] = solved
    report["status"] = solve_status_text(solve_rc, graph)

    def getter(name, default):
        if not solved:
            return default
        try:
            return getattr(assembly, name)()
        except Exception:
            return default

    doc = assembly.Document if assembly is not None else None
    report["redundant"] = _objects_by_name(
        doc, getter("getLastRedundant", []))
    report["partially_redundant"] = _objects_by_name(
        doc, getter("getLastPartiallyRedundant", []))
    report["conflicting"] = _objects_by_name(
        doc, getter("getLastConflicting", []))
    report["has_malformed"] = bool(
        getter("getLastHasMalformedConstraints", False))
    report["malformed"] = [
        (index, _joint_at_index(assembly, index))
        for index in getter("getLastMalformedConstraints", [])]
    report["limit_clamps"] = [
        (index, _joint_at_index(assembly, index))
        for index in getter("getLastLimitClamps", [])]
    report["coupling_moves"] = [
        (index, _joint_at_index(assembly, index))
        for index in getter("getLastCouplingMoves", [])]
    report["at_limit"] = _joints_at_limit(assembly) \
        if solved else []
    return report


def _joints_at_limit(assembly):
    """[(joint, detail)] for active joints sitting exactly
    on an enabled limit.  A pose beyond a limit is clamped
    back by the solve; when the GUI recompute already
    settled that clamp before the panel opened, the clamp
    report itself is gone (the settling solve clears it),
    but the joint sitting on its limit is still the honest,
    selectable fact to surface."""
    out = []
    for obj in joint_group_objects(assembly):
        if joint_like_kind(obj) != "joint" \
                or _joint_suppressed(obj):
            continue
        angle, length = measured_drive_values(obj)
        details = []
        for enabled, value, measured, unit, label in (
                ("EnableAngleMin", "AngleMin", angle,
                 "deg", "angle"),
                ("EnableAngleMax", "AngleMax", angle,
                 "deg", "angle"),
                ("EnableLengthMin", "LengthMin", length,
                 "mm", "length"),
                ("EnableLengthMax", "LengthMax", length,
                 "mm", "length")):
            if measured is None \
                    or not getattr(obj, enabled, False):
                continue
            limit = getattr(obj, value, None)
            if limit is None:
                continue
            limit = float(getattr(limit, "Value", limit))
            if abs(measured - limit) <= 1e-4:
                details.append(
                    "%s %g %s is at its %g %s limit"
                    % (label, measured, unit, limit, unit))
        if details:
            out.append((obj, "; ".join(details)))
    return out


def merge_diagnostics_reports(reports):
    """Merge per-solve reports from one Solve / refresh.

    A recompute that moves a part runs its own solve (and
    reports clamps / coupling moves from it); the explicit
    solve that follows is a settling solve and clears those
    reports.  Merging -- graph and status from the last
    report, per-solve lists unioned in order -- surfaces
    what the whole refresh actually did, instead of the
    settling solve's empty lists."""
    reports = [r for r in reports if r is not None]
    if not reports:
        return None
    merged = dict(reports[-1])
    for key in ("redundant", "partially_redundant",
                "conflicting"):
        seen = []
        for report in reports:
            for name, obj in report.get(key, []):
                if name not in [n for n, _o in seen]:
                    seen.append((name, obj))
        merged[key] = seen
    for key in ("malformed", "limit_clamps",
                "coupling_moves"):
        seen = []
        for report in reports:
            for index, obj in report.get(key, []):
                if index not in [i for i, _o in seen]:
                    seen.append((index, obj))
        merged[key] = seen
    merged["has_malformed"] = any(
        r.get("has_malformed") for r in reports)
    return merged


def _joint_row_text(verb, index, obj):
    if obj is not None:
        return "%s: %s -- click to select it." % (verb, obj.Label)
    if index == -1:
        return ("%s: a joint in a sub-assembly (open that "
                "sub-assembly's diagnostics to select it)."
                % verb)
    return "%s: a joint that could not be named here." % verb


def diagnostics_rows(report):
    """[(text, (object names to select)), ...] for the panel
    list, in plain words.  Headless-safe formatting over a
    ``diagnostics_report`` dict."""
    rows = []
    if report["grounded"]:
        for comp in report["grounded"]:
            rows.append(("Grounded: %s" % comp.Label,
                         (comp.Name,)))
    else:
        rows.append((
            "Nothing is grounded -- ground a component so "
            "the assembly can solve.", ()))
    for comp in report["connected"]:
        rows.append((
            "Connected to ground: %s" % comp.Label,
            (comp.Name,)))
    for comp in report["free"]:
        rows.append((
            "Free: %s -- not grounded and not jointed to "
            "anything, so it can move anywhere. Ground it or "
            "joint it to a grounded component." % comp.Label,
            (comp.Name,)))
    for island in report["islands"]:
        rows.append((
            "Not connected to ground: %s -- jointed to each "
            "other but with no path to a grounded component."
            % _names(island),
            tuple(c.Name for c in island)))
    if not report["solved"]:
        rows.append((
            "Redundant, conflicting and malformed joints, "
            "limit clamps and coupling moves: not checked "
            "yet -- click Solve / refresh.", ()))
        return rows
    if report["redundant"]:
        for name, obj in report["redundant"]:
            label = obj.Label if obj is not None else name
            rows.append((
                "Redundant joint: %s -- it repeats a "
                "constraint another joint already makes; "
                "click to select it." % label,
                (obj.Name,) if obj is not None else ()))
    else:
        rows.append(("Redundant joints: none in the last "
                     "solve.", ()))
    for name, obj in report["partially_redundant"]:
        label = obj.Label if obj is not None else name
        rows.append((
            "Partly redundant joint: %s -- click to select "
            "it." % label,
            (obj.Name,) if obj is not None else ()))
    if report["conflicting"]:
        for name, obj in report["conflicting"]:
            label = obj.Label if obj is not None else name
            rows.append((
                "Conflicting joint: %s -- click to select "
                "it." % label,
                (obj.Name,) if obj is not None else ()))
    else:
        # Honest limitation (C-ASM3): the solver does not
        # report conflicts separately today.
        rows.append((
            "Conflicting joints: the solver does not report "
            "conflicts separately today -- a conflict shows "
            "up in the redundant list above, if it is "
            "reported at all.", ()))
    if report["malformed"]:
        for index, obj in report["malformed"]:
            rows.append((
                _joint_row_text("Malformed joint", index, obj),
                (obj.Name,) if obj is not None else ()))
    elif report["has_malformed"]:
        rows.append((
            "Malformed joints: no joint itself is malformed "
            "-- the solve failed on the free or ungrounded "
            "components above.", ()))
    else:
        rows.append(("Malformed joints: none in the last "
                     "solve.", ()))
    if report["limit_clamps"]:
        for index, obj in report["limit_clamps"]:
            rows.append((
                _joint_row_text(
                    "Clamped to its limit in the last solve",
                    index, obj),
                (obj.Name,) if obj is not None else ()))
    else:
        rows.append(("Limit clamps: none in the last solve.",
                     ()))
    clamped_names = set(
        obj.Name for _i, obj in report["limit_clamps"]
        if obj is not None)
    for obj, detail in report.get("at_limit", []):
        if obj.Name in clamped_names:
            continue
        rows.append((
            "At its limit: %s -- %s; a pose beyond it is "
            "clamped back here. Click to select it."
            % (obj.Label, detail), (obj.Name,)))
    if report["coupling_moves"]:
        for index, obj in report["coupling_moves"]:
            rows.append((
                _joint_row_text(
                    "Coupling moved a part in the last solve",
                    index, obj),
                (obj.Name,) if obj is not None else ()))
    else:
        rows.append(("Coupling moves: none in the last "
                     "solve.", ()))
    return rows


def interference_rows(assembly, pairs, error=None):
    """[(text, (names)), ...] for the interference list.
    ``pairs`` None means not checked yet (never a false
    clean); [] after a check means no interference."""
    if error:
        return [("Interference check failed: %s" % error, ())]
    if pairs is None:
        return [(
            "Not checked yet -- click Run check to look for "
            "overlapping components at the current pose.",
            ())]
    if not pairs:
        return [(
            "No interference found -- no components overlap "
            "at the current pose.", ())]
    doc = assembly.Document if assembly is not None else None
    labels = {}
    for comp in assembly_components(assembly):
        labels.setdefault(comp.Label, []).append(comp.Name)
    rows = []
    for name1, name2, volume in pairs:
        def display(name):
            obj = doc.getObject(name) if doc is not None \
                else None
            if obj is None:
                return name
            if obj.Label != name or \
                    len(labels.get(obj.Label, ())) > 1:
                return "%s (%s)" % (obj.Label, name)
            return obj.Label
        rows.append((
            "%s overlaps %s by %.3f mm\u00b3 -- click to "
            "select both." % (display(name1), display(name2),
                              float(volume)),
            (name1, name2)))
    return rows


class GuidedDiagnosticsPanel(_PanelBase.GuidedTaskPanelBase):
    """Plain-words diagnostics + interference (ASM-6).

    One panel, two entries: Assembly diagnostics and Check
    interference preselect the section.  Opening (or changing
    assembly, or Solve / refresh) solves inside the panel
    transaction from a placement snapshot, so Cancel / X /
    external close restore placements and the assembly's
    CheckInterference property exactly and OK commits the
    solved pose and the on-solve property.  The on-demand
    interference check never moves parts.  Clicking a row
    selects (highlights) the named components/joints -- the
    hidden stock select-commands, surfaced as rows and
    buttons with a direct-selection fallback, so the panel
    never depends on the stock workbench being active."""

    def __init__(self, doc, focus="diagnostics", assembly=None,
                 command_name="Modern Assembly diagnostics",
                 panel_kind=None):
        if panel_kind is None:
            panel_kind = ("assembly_interference"
                          if focus == "interference"
                          else "assembly_diagnostics")
        super().__init__(doc, command_name=command_name,
                         panel_kind=panel_kind)
        self._focus = focus
        self._assembly = None
        self._snapshots = {}
        self._solve_rc = None
        self._report = None
        self._report_override = None
        self._interference = None
        self._interference_error = None
        self._syncing_on_solve = False
        self._switching_suspended = \
            _PanelBase.suspend_selection_switching()
        self._build_form()
        chosen = assembly or active_assembly(doc)
        if chosen is None:
            roots = root_assemblies(doc)
            chosen = roots[0] if roots else None
        if chosen is None:
            all_asm = assemblies(doc)
            chosen = all_asm[0] if all_asm else None
        self._fill_assembly_combo(chosen)
        self._set_assembly(chosen, solve=True)
        self._arm_form_destroyed_hook()
        if focus == "interference":
            self.run_check_btn.setFocus()
        else:
            self.diag_list.setFocus()

    # -- form ---------------------------------------------------------
    def _build_form(self):
        form = QtWidgets.QWidget()
        form.setObjectName("ModernAssemblyDiagnosticsPanel")
        layout = QtWidgets.QVBoxLayout(form)
        layout.addWidget(QtWidgets.QLabel(
            "<b>Assembly diagnostics</b>"))
        intro = QtWidgets.QLabel(
            "What is grounded, what is free, which joints are "
            "redundant or malformed, and whether components "
            "overlap -- in plain words. Click a line to "
            "select what it names. OK keeps the solved pose; "
            "Cancel puts every part back where it was.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Assembly"))
        self.assembly_combo = QtWidgets.QComboBox()
        self.assembly_combo.setObjectName(
            "ModernAssemblyDiagnosticsAssembly")
        self.assembly_combo.currentIndexChanged.connect(
            self._on_assembly_changed)
        row.addWidget(self.assembly_combo, 1)
        layout.addLayout(row)
        self.banner_label = QtWidgets.QLabel("")
        self.banner_label.setObjectName(
            "ModernAssemblyDiagnosticsBanner")
        self.banner_label.setWordWrap(True)
        layout.addWidget(self.banner_label)
        self.solve_btn = QtWidgets.QPushButton(
            "Solve / refresh")
        self.solve_btn.setObjectName(
            "ModernAssemblyDiagnosticsSolve")
        self.solve_btn.clicked.connect(
            lambda _c=False: self._solve_and_refresh())
        layout.addWidget(self.solve_btn)

        diag_group = QtWidgets.QGroupBox("Diagnostics")
        diag_layout = QtWidgets.QVBoxLayout(diag_group)
        self.diag_list = QtWidgets.QListWidget()
        self.diag_list.setObjectName(
            "ModernAssemblyDiagnosticsList")
        self.diag_list.itemClicked.connect(
            lambda item: self._select_row(item))
        diag_layout.addWidget(self.diag_list)
        self._select_buttons = {}
        button_grid = QtWidgets.QGridLayout()
        for idx, (key, label) in enumerate((
                ("redundant", "Select redundant joints"),
                ("conflicting", "Select conflicting joints"),
                ("malformed", "Select malformed joints"),
                ("free", "Select components that can move"))):
            btn = QtWidgets.QPushButton(label)
            btn.setObjectName(
                "ModernAssemblyDiagnosticsSelect%s"
                % key.capitalize())
            btn.clicked.connect(
                lambda _c=False, _k=key:
                self._select_category(_k))
            button_grid.addWidget(btn, idx // 2, idx % 2)
            self._select_buttons[key] = btn
        diag_layout.addLayout(button_grid)
        layout.addWidget(diag_group)

        int_group = QtWidgets.QGroupBox("Interference")
        int_layout = QtWidgets.QVBoxLayout(int_group)
        self.on_solve_check = QtWidgets.QCheckBox(
            "Check interference on solve")
        self.on_solve_check.setObjectName(
            "ModernAssemblyDiagnosticsOnSolve")
        self.on_solve_check.setToolTip(
            "Also run the overlap check after every solve. "
            "Default off: the boolean check is expensive on "
            "large assemblies. Run check works either way.")
        self.on_solve_check.toggled.connect(
            self._on_on_solve_toggled)
        int_layout.addWidget(self.on_solve_check)
        self.run_check_btn = QtWidgets.QPushButton("Run check")
        self.run_check_btn.setObjectName(
            "ModernAssemblyDiagnosticsRunCheck")
        self.run_check_btn.clicked.connect(
            lambda _c=False: self._run_interference_check())
        int_layout.addWidget(self.run_check_btn)
        self.interference_list = QtWidgets.QListWidget()
        self.interference_list.setObjectName(
            "ModernAssemblyInterferenceList")
        self.interference_list.itemClicked.connect(
            lambda item: self._select_row(item))
        int_layout.addWidget(self.interference_list)
        layout.addWidget(int_group)

        self.status_label = QtWidgets.QLabel("")
        self.status_label.setObjectName(
            "ModernAssemblyDiagnosticsStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        layout.addStretch(1)
        self.form = form

    # -- assembly / snapshot -------------------------------------------
    def _fill_assembly_combo(self, chosen=None):
        combo = self.assembly_combo
        combo.blockSignals(True)
        combo.clear()
        chosen_index = -1
        for asm in assemblies(self.doc):
            combo.addItem("%s (%s)" % (asm.Label, asm.Name),
                          asm.Name)
            if chosen is not None and asm.Name == chosen.Name:
                chosen_index = combo.count() - 1
        combo.setCurrentIndex(chosen_index)
        combo.blockSignals(False)

    def _snapshot_assembly(self, assembly):
        if assembly is None \
                or assembly.Name in self._snapshots:
            return
        self._snapshots[assembly.Name] = {
            "placements": placement_snapshot(assembly),
            "check": bool(getattr(
                assembly, "CheckInterference", False)),
        }

    def _set_assembly(self, assembly, solve=False):
        self._assembly = assembly
        self._solve_rc = None
        self._report_override = None
        self._interference = None
        self._interference_error = None
        if assembly is not None:
            self._snapshot_assembly(assembly)
            # Sync the on-solve mechanism to the switch,
            # inside the panel transaction.
            assembly.CheckInterference = \
                assembly_interference_on_solve_enabled()
        if solve and assembly is not None:
            self._solve_and_refresh()
        else:
            self._refresh_all()

    def _on_assembly_changed(self, _index):
        name = self.assembly_combo.currentData()
        assembly = self.doc.getObject(name) if name else None
        if assembly is self._assembly:
            return
        self._set_assembly(assembly, solve=True)

    # -- solve / interference -------------------------------------------
    def _solve_and_refresh(self):
        if self._assembly is None:
            self._refresh_all()
            return
        reports = []
        interference = []
        on_solve = bool(getattr(
            self._assembly, "CheckInterference", False))
        try:
            # Direct solve FIRST (the corpus semantics): a
            # pose beyond a limit, or off a coupling ratio,
            # is clamped/moved by this solve and reported by
            # it.  A recompute first would run its own solve
            # plus a settling solve that clears the clamp /
            # coupling reports before they could be read.
            self._solve_rc = self._assembly.solve()
            reports.append(diagnostics_report(
                self._assembly, self._solve_rc))
            if on_solve:
                interference.extend(
                    tuple(pair) for pair in
                    self._assembly.getLastInterferences())
            # Then settle pending edits (shapes, properties)
            # and solve once more; merge every report so
            # nothing the refresh did is lost.
            if any("Touched" in (getattr(obj, "State", None)
                                 or ())
                   for obj in self.doc.Objects):
                self.doc.recompute()
                reports.append(diagnostics_report(
                    self._assembly,
                    self._assembly.getLastSolverStatus()))
                if on_solve:
                    interference.extend(
                        tuple(pair) for pair in
                        self._assembly.getLastInterferences())
                self._solve_rc = self._assembly.solve()
                reports.append(diagnostics_report(
                    self._assembly, self._solve_rc))
                if on_solve:
                    interference.extend(
                        tuple(pair) for pair in
                        self._assembly.getLastInterferences())
        except Exception as exc:  # noqa: BLE001 - plain words
            App.Console.PrintWarning(
                "Modern Assembly diagnostics: solve failed "
                "(%s)\n" % exc)
            self._solve_rc = -1
            self._report_override = None
            self._interference_error = None
            self._refresh_all()
            self._set_status(
                "The solve failed (%s). The diagnostics "
                "below are from the current pose." % exc)
            return
        self._report_override = merge_diagnostics_reports(
            reports)
        if on_solve:
            pairs = {}
            for pair in interference:
                pairs[(pair[0], pair[1])] = pair
            self._interference = list(pairs.values())
            self._interference_error = None
        else:
            # Off means off: a plain solve does not populate
            # the interference report.
            self._interference = None
            self._interference_error = None
        self._refresh_all()

    def _run_interference_check(self):
        if self._assembly is None:
            return
        try:
            self._interference = [
                tuple(pair) for pair in
                self._assembly.checkInterference()]
            self._interference_error = None
        except Exception as exc:  # noqa: BLE001 - never silent
            self._interference = None
            self._interference_error = str(exc)
        self._refresh_all()

    def _apply_on_solve(self, enabled):
        """Reflect the switch in the checkbox and sync this
        assembly's property (panel transaction)."""
        self._syncing_on_solve = True
        try:
            self.on_solve_check.setChecked(bool(enabled))
        finally:
            self._syncing_on_solve = False
        if self._assembly is not None:
            self._snapshot_assembly(self._assembly)
            self._assembly.CheckInterference = bool(enabled)

    def _on_on_solve_toggled(self, checked):
        if self._syncing_on_solve:
            return
        # The checkbox is the D8 switch itself: persist it
        # (and apply to other open assemblies) through the
        # canonical setter, which syncs this panel back.
        set_assembly_interference_on_solve(bool(checked))
        self._refresh_all()

    # -- selection --------------------------------------------------------
    def _select_objects(self, objects):
        objects = [o for o in objects if o is not None]
        if Gui is None or not objects:
            return False
        try:
            Gui.Selection.clearSelection()
            for obj in objects:
                Gui.Selection.addSelection(obj)
            return True
        except Exception:
            return False

    def _objects_for_names(self, names):
        out = []
        for name in names or ():
            obj = self.doc.getObject(name)
            if obj is not None:
                out.append(obj)
        return out

    def _select_row(self, item):
        if item is None:
            return
        names = item.data(QtCore.Qt.UserRole) or ()
        objects = self._objects_for_names(names)
        if objects:
            self._select_objects(objects)
            self._set_status(
                "Selected %s." % _names(objects))
        elif names:
            self._set_status(
                "Could not select %s here -- it lives in a "
                "sub-assembly or another document."
                % ", ".join(names))

    def _category_objects(self, key):
        report = self._report or {}
        if key == "redundant":
            return [obj for _n, obj in
                    report.get("redundant", []) if obj]
        if key == "conflicting":
            # The solver reports conflicts as redundant today
            # (labelled in the list); select that same set.
            objs = [obj for _n, obj in
                    report.get("conflicting", []) if obj]
            return objs or self._category_objects("redundant")
        if key == "malformed":
            return [obj for _i, obj in
                    report.get("malformed", []) if obj]
        if key == "free":
            objs = list(report.get("free", []))
            for island in report.get("islands", []):
                objs.extend(island)
            return objs
        return []

    def _select_category(self, key):
        """Surface the hidden stock select-commands: run the
        stock command when it is registered, active, and this
        assembly is the active one; otherwise select the same
        objects directly from the panel data.  Either way the
        named objects end up selected, or the status says
        there is nothing to select."""
        objects = self._category_objects(key)
        stock = {
            "redundant":
                "Assembly_SelectRedundantConstraints",
            "conflicting":
                "Assembly_SelectConflictingConstraints",
            "malformed":
                "Assembly_SelectMalformedConstraints",
            "free": "Assembly_SelectComponentsWithDoFs",
        }[key]
        if not objects:
            self._set_status(
                "Nothing to select: no %s in the last solve."
                % {"redundant": "redundant joints",
                   "conflicting": "conflicting joints",
                   "malformed": "malformed joints",
                   "free": "components that can still move",
                   }[key])
            return
        ran_stock = False
        if Gui is not None and self._assembly is not None \
                and active_assembly(self.doc) is self._assembly:
            try:
                cmd = Gui.Command.get(stock)
                if cmd is not None and cmd.isActive():
                    Gui.runCommand(stock)
                    ran_stock = True
            except Exception:
                ran_stock = False
        selected = []
        if ran_stock and Gui is not None:
            try:
                selected = list(Gui.Selection.getSelection())
            except Exception:
                selected = []
        if set(o.Name for o in selected) \
                != set(o.Name for o in objects):
            self._select_objects(objects)
        self._set_status("Selected %s." % _names(objects))

    # -- refresh ------------------------------------------------------------
    def _refresh_banner(self):
        banner = getattr(self, "banner_label", None)
        if banner is None:
            return
        banner.setVisible(assembly_status_banner_enabled())
        if self._report is not None:
            banner.setText(
                "<b>%s</b>" % self._report["status"])

    def _fill_list(self, widget, rows):
        widget.clear()
        for text, names in rows:
            item = QtWidgets.QListWidgetItem(text)
            item.setData(QtCore.Qt.UserRole, tuple(names))
            widget.addItem(item)

    def _validation(self):
        if self._assembly is None:
            return (["No assembly in this document -- create "
                     "or activate one with Assembly tools "
                     "first, then reopen diagnostics."], "")
        return [], self._report["status"] if self._report \
            else ""

    def _is_valid(self):
        return self._assembly is not None

    def _render_status(self):
        messages, summary = self._validation()
        text = " ".join(messages + ([summary] if summary
                                    else []))
        return ([text] if text else [], None,
                [self._update_ok_button])

    def _refresh_all(self):
        if self._assembly is not None:
            self._report = self._report_override or \
                diagnostics_report(
                    self._assembly, self._solve_rc)
            self._fill_list(
                self.diag_list,
                diagnostics_rows(self._report))
            self._fill_list(
                self.interference_list,
                interference_rows(
                    self._assembly, self._interference,
                    self._interference_error))
        else:
            self._report = None
            self._fill_list(self.diag_list, [(
                "No assembly in this document -- create or "
                "activate one with Assembly tools first.",
                ())])
            self._fill_list(self.interference_list, [(
                "No assembly to check yet.", ())])
        self._syncing_on_solve = True
        try:
            self.on_solve_check.setChecked(
                assembly_interference_on_solve_enabled())
        finally:
            self._syncing_on_solve = False
        has_assembly = self._assembly is not None
        self.solve_btn.setEnabled(has_assembly)
        self.run_check_btn.setEnabled(has_assembly)
        self.on_solve_check.setEnabled(has_assembly)
        for key, btn in self._select_buttons.items():
            btn.setEnabled(
                has_assembly
                and bool(self._category_objects(key)))
        self.assembly_combo.setEnabled(
            self.assembly_combo.count() > 1)
        self._refresh_banner()
        self._refresh_status()
        self._update_ok_button()

    # -- accept / reap ------------------------------------------------------
    def accept(self):
        if self._closed:
            return False
        if self._assembly is None:
            self._refresh_all()
            return False
        if not self._commit_open_transaction_or_refuse():
            return False
        self._accepted = True
        assembly = self._assembly
        self._teardown()
        if assembly is not None and Gui is not None:
            try:
                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(assembly)
            except Exception:
                pass
        return True

    def _reap_uncommitted(self):
        if getattr(self, "_reaped", False):
            return
        self._reaped = True
        if getattr(self, "_accepted", False):
            return
        if getattr(self, "_txn_open", False):
            try:
                self._abort_transaction()
            except Exception as exc:  # noqa: BLE001 - warn
                App.Console.PrintWarning(
                    "Modern Assembly diagnostics: abort "
                    "failed (%s)\n" % exc)
            self._txn_open = False
        # Belt and braces: restore every visited assembly's
        # placements and CheckInterference property exactly.
        # No recompute here -- it would re-solve and could
        # move parts back to the pose Cancel just undid.
        for name, snapshot in self._snapshots.items():
            restore_placements(
                self.doc, snapshot["placements"])
            assembly = self.doc.getObject(name)
            if assembly is not None:
                try:
                    assembly.CheckInterference = \
                        snapshot["check"]
                except Exception:
                    pass


def launch_diagnostics_panel(doc=None, show_dialog=None,
                             focus="diagnostics",
                             assembly=None):
    label = ("Check interference"
             if focus == "interference"
             else "Assembly diagnostics")
    return _launch_component_panel(
        GuidedDiagnosticsPanel, label, doc=doc,
        show_dialog=show_dialog, focus=focus,
        assembly=assembly)


class _AssemblyDiagnosticsCommand(object):
    """Guided diagnostics/interference entry; subclasses
    preselect the panel section (ASM-6)."""

    _focus = "diagnostics"
    _menu_text = "Assembly diagnostics"
    _tooltip = ("Grounded, free, redundant and malformed "
                "joints in plain words, with "
                "select-to-highlight")
    _pixmap = "Assembly_SolveAssembly"

    def GetResources(self):
        return {
            "MenuText": self._menu_text,
            "ToolTip": self._tooltip,
            "Pixmap": self._pixmap,
        }

    def IsActive(self):
        return bool(assembly_tools_enabled()
                    and App.ActiveDocument is not None
                    and Gui is not None
                    and not Gui.Control.activeDialog())

    def Activated(self):
        launch_diagnostics_panel(focus=self._focus)


class AssemblyDiagnosticsCommand(
        _AssemblyDiagnosticsCommand):
    """Modern_AssemblyDiagnostics -- diagnostics panel."""


class AssemblyInterferenceCommand(
        _AssemblyDiagnosticsCommand):
    """Modern_AssemblyInterference -- interference panel."""

    _focus = "interference"
    _menu_text = "Check interference"
    _tooltip = ("Check for overlapping components, on "
                "demand or on every solve, with overlap "
                "volumes")
    _pixmap = "Assembly_SelectJointsOfComponent"


def launch_joint_panel(doc=None, show_dialog=None,
                       initial_type="Revolute",
                       panel_kind="assembly_joint",
                       edit_joint=None, drive_focus=False,
                       as_built=False):
    """Construct + show the guided joint panel, guarded (R-6):
    opens empty and waits, even with no assembly yet (the
    status line says what to do); a construction/show failure
    aborts the transaction and leaves nothing stranded."""
    if Gui is None or not assembly_tools_enabled() \
            or not guided_joint_panel_enabled():
        return None
    doc = doc or App.ActiveDocument
    if doc is None:
        _PanelBase.visible_refusal(
            "No document is open \u2014 open or create one first.")
        return None
    if Gui.Control.activeDialog():
        _PanelBase.visible_refusal(
            "Another panel is open \u2014 finish or cancel it "
            "first.")
        return None
    if show_dialog is None:
        show_dialog = Gui.Control.showDialog
    doc.openTransaction("Modern Joint")
    panel = GuidedJointPanel.__new__(GuidedJointPanel)
    try:
        panel.__init__(doc, panel_kind=panel_kind,
                       initial_type=initial_type,
                       edit_joint=edit_joint,
                       drive_focus=drive_focus,
                       as_built=as_built)
    except Exception as exc:
        _PanelBase.visible_refusal(
            "That panel could not be opened (%s)." % exc)
        torn = False
        try:
            if getattr(panel, "doc", None) is not None:
                panel._teardown()
                torn = True
        except Exception:
            torn = False
        if not torn:
            try:
                doc.abortTransaction()
            except Exception as abort_exc:
                App.Console.PrintWarning(
                    "Modern Joint: abort after panel failure "
                    "also failed (%s)\n" % abort_exc)
        _PanelBase.clear_active_panel(panel)
        return None
    _PanelBase.set_active_panel(panel)
    try:
        show_dialog(panel)
    except Exception as exc:
        _PanelBase.visible_refusal(
            "That panel could not be opened (%s)." % exc)
        try:
            panel._teardown()
        except Exception:
            try:
                doc.abortTransaction()
            except Exception as abort_exc:
                App.Console.PrintWarning(
                    "Modern Joint: abort after panel failure "
                    "also failed (%s)\n" % abort_exc)
        _PanelBase.clear_active_panel(panel)
        return None
    try:
        QtCore.QTimer.singleShot(0, panel._update_ok_button)
    except Exception:
        pass
    return panel


def _launch_component_panel(panel_cls, label, doc=None,
                            show_dialog=None, **kwargs):
    """Construct + show a ground/rigid panel, guarded (R-6):
    opens and guides even with no assembly yet; a construction
    or show failure aborts the transaction and leaves nothing
    stranded."""
    if Gui is None or not assembly_tools_enabled():
        return None
    doc = doc or App.ActiveDocument
    if doc is None:
        _PanelBase.visible_refusal(
            "No document is open \u2014 open or create one first.")
        return None
    if Gui.Control.activeDialog():
        _PanelBase.visible_refusal(
            "Another panel is open \u2014 finish or cancel it "
            "first.")
        return None
    if show_dialog is None:
        show_dialog = Gui.Control.showDialog
    doc.openTransaction("Modern " + label)
    panel = panel_cls.__new__(panel_cls)
    try:
        panel.__init__(doc, **kwargs)
    except Exception as exc:  # noqa: BLE001 - report, clean up
        _PanelBase.visible_refusal(
            "That panel could not be opened (%s)." % exc)
        torn = False
        try:
            if getattr(panel, "doc", None) is not None:
                panel._teardown()
                torn = True
        except Exception as teardown_exc:  # noqa: BLE001 - warn
            App.Console.PrintWarning(
                "Modern %s: teardown after panel failure also "
                "failed (%s)\n" % (label, teardown_exc))
            torn = False
        if not torn:
            try:
                doc.abortTransaction()
            except Exception as abort_exc:  # noqa: BLE001 - warn
                App.Console.PrintWarning(
                    "Modern %s: abort after panel failure also "
                    "failed (%s)\n" % (label, abort_exc))
        _PanelBase.clear_active_panel(panel)
        return None
    _PanelBase.set_active_panel(panel)
    try:
        show_dialog(panel)
    except Exception as exc:  # noqa: BLE001 - report, clean up
        _PanelBase.visible_refusal(
            "That panel could not be opened (%s)." % exc)
        try:
            panel._teardown()
        except Exception as teardown_exc:  # noqa: BLE001 - warn
            App.Console.PrintWarning(
                "Modern %s: teardown after panel failure also "
                "failed (%s)\n" % (label, teardown_exc))
            try:
                doc.abortTransaction()
            except Exception as abort_exc:  # noqa: BLE001 - warn
                App.Console.PrintWarning(
                    "Modern %s: abort after panel failure also "
                    "failed (%s)\n" % (label, abort_exc))
        _PanelBase.clear_active_panel(panel)
        return None
    try:
        QtCore.QTimer.singleShot(0, panel._update_ok_button)
    except Exception:
        pass
    return panel


def launch_ground_panel(doc=None, show_dialog=None,
                        assembly=None, component=None):
    return _launch_component_panel(
        GuidedGroundPanel, "Ground component", doc=doc,
        show_dialog=show_dialog, assembly=assembly,
        component=component)


def launch_rigid_panel(doc=None, show_dialog=None,
                       assembly=None, edit_group=None):
    return _launch_component_panel(
        GuidedRigidGroupPanel, "Rigid group", doc=doc,
        show_dialog=show_dialog, assembly=assembly,
        edit_group=edit_group)


def _prepare_guided_edit():
    """True when a guided edit panel may open: no guided panel
    is already open.  The stock solver task dialog (active
    whenever an assembly is in edit mode) is rejected first,
    exactly as stock editJoint does -- otherwise double-click
    routing could never fire in real use."""
    if Gui is None:
        return False
    if _PanelBase.get_active_panel() is not None:
        return False
    try:
        task = Gui.Control.activeTaskDialog()
    except Exception:
        task = None
    if task is not None:
        try:
            task.reject()
        except Exception as exc:  # noqa: BLE001 - warn
            _PanelBase.visible_refusal(
                "The open dialog could not be closed (%s)." % exc)
            return False
    return True


def open_guided_joint_edit(obj):
    """ASM-4 tree double-click routing for joints: open the
    guided joint panel editing ``obj``.  True when the guided
    panel opened; False leaves the caller on the stock panel
    unchanged (toggle off, no assembly, dialog already open,
    not a joint)."""
    if Gui is None or joint_like_kind(obj) != "joint":
        return False
    if not assembly_tools_enabled() \
            or not guided_joint_panel_enabled():
        return False
    if not _prepare_guided_edit():
        return False
    doc = obj.Document
    if assembly_containing(doc, obj) is None:
        return False
    return launch_joint_panel(doc=doc, edit_joint=obj) \
        is not None


def open_guided_ground_edit(obj):
    """Double-click routing for a GroundedJoint: guided ground
    panel preselected to its component (OK ungrounds)."""
    if Gui is None or joint_like_kind(obj) != "ground":
        return False
    if not assembly_tools_enabled():
        return False
    if not _prepare_guided_edit():
        return False
    doc = obj.Document
    assembly = assembly_containing(doc, obj)
    component = obj.ObjectToGround
    if assembly is None or component is None:
        return False
    return launch_ground_panel(
        doc=doc, assembly=assembly,
        component=component) is not None


def open_guided_rigid_edit(obj):
    """Double-click routing for a RigidGroupJoint: guided
    rigid panel seeded with its members/suppressed state."""
    if Gui is None or joint_like_kind(obj) != "rigid":
        return False
    if not assembly_tools_enabled():
        return False
    if not _prepare_guided_edit():
        return False
    doc = obj.Document
    assembly = assembly_containing(doc, obj)
    if assembly is None:
        return False
    return launch_rigid_panel(
        doc=doc, assembly=assembly,
        edit_group=obj) is not None


class _AssemblyJointCommand(object):
    """Guided joint panel entry; subclasses preselect a type
    (ASM-3: Tangent and Coupling ratio are discoverable
    entries, not combo-only)."""

    _initial_type = "Revolute"
    _panel_kind = "assembly_joint"
    _menu_text = "Joint"
    _tooltip = ("Create a joint of any of the 14 types by "
                "picking two references in the panel")
    _pixmap = "Assembly_CreateJointRevolute"

    def GetResources(self):
        return {
            "MenuText": self._menu_text,
            "ToolTip": self._tooltip,
            "Pixmap": self._pixmap,
        }

    def IsActive(self):
        return bool(assembly_tools_enabled()
                    and guided_joint_panel_enabled()
                    and App.ActiveDocument is not None
                    and Gui is not None
                    and not Gui.Control.activeDialog())

    def Activated(self):
        launch_joint_panel(initial_type=self._initial_type,
                           panel_kind=self._panel_kind)


class AssemblyJointCommand(_AssemblyJointCommand):
    """Modern_AssemblyJoint -- guided joint panel."""


class AssemblyJointTangentCommand(_AssemblyJointCommand):
    """Modern_AssemblyJointTangent -- Tangent joint entry."""

    _initial_type = "Tangent"
    _panel_kind = "assembly_joint_tangent"
    _menu_text = "Tangent joint"
    _tooltip = ("Create a Tangent joint: pick two faces that "
                "touch (plane, cylinder or sphere pairs)")
    _pixmap = "Assembly_CreateJointTangent"


class AssemblyJointRatioCommand(_AssemblyJointCommand):
    """Modern_AssemblyJointRatio -- coupling ratio entry."""

    _initial_type = "Gears"
    _panel_kind = "assembly_joint_ratio"
    _menu_text = "Coupling ratio"
    _tooltip = ("Create a coupling joint (Gears, Belt, "
                "RackPinion or Screw) with an explicit ratio "
                "field written through to the radii/pitch")
    _pixmap = "Assembly_CreateJointGears"


class AssemblyDriveCommand(_AssemblyJointCommand):
    """Modern_AssemblyDrive -- drive a joint by number
    (ASM-5).  A selected joint opens editing it with drive
    enabled; otherwise the panel opens drive-ready and
    guides the picks (capture-current-pose on enable)."""

    _panel_kind = "assembly_joint_drive"
    _menu_text = "Drive joint by number"
    _tooltip = ("Hold a Revolute, Slider or Cylindrical "
                "joint at a typed angle/length, a bound "
                "parameter, or a dragged pose")
    _pixmap = "Assembly_CreateJointRevolute"

    def Activated(self):
        edit_joint = None
        if Gui is not None:
            try:
                for sel in Gui.Selection.getSelection():
                    if joint_like_kind(sel) == "joint":
                        edit_joint = sel
                        break
            except Exception:
                edit_joint = None
        if edit_joint is not None:
            _prepare_guided_edit()
            launch_joint_panel(
                doc=edit_joint.Document,
                panel_kind=self._panel_kind,
                edit_joint=edit_joint, drive_focus=True)
        else:
            launch_joint_panel(
                initial_type="Revolute",
                panel_kind=self._panel_kind,
                drive_focus=True)


class AssemblyGroundCommand(object):
    """Modern_AssemblyGround -- guided ground panel (ASM-4)."""

    def GetResources(self):
        return {
            "MenuText": "Ground component",
            "ToolTip": ("Ground a component in place, or "
                        "unground it, by picking it in the "
                        "panel"),
            "Pixmap": "Assembly_ToggleGrounded",
        }

    def IsActive(self):
        return bool(assembly_tools_enabled()
                    and App.ActiveDocument is not None
                    and Gui is not None
                    and not Gui.Control.activeDialog())

    def Activated(self):
        launch_ground_panel()


class AssemblyRigidGroupCommand(object):
    """Modern_AssemblyRigidGroup -- guided rigid panel."""

    def GetResources(self):
        return {
            "MenuText": "Rigid group",
            "ToolTip": ("Lock picked components together as "
                        "one rigid group"),
            "Pixmap": "Assembly_CreateJointRigidGroup",
        }

    def IsActive(self):
        return bool(assembly_tools_enabled()
                    and App.ActiveDocument is not None
                    and Gui is not None
                    and not Gui.Control.activeDialog())

    def Activated(self):
        launch_rigid_panel()


class AssemblySuppressCommand(_AssemblyCommand):
    """Modern_AssemblySuppress -- suppression list panel."""

    _action = "suppress"
    _menu_text = "Suppress joints"
    _tooltip = ("Suppress or unsuppress joints, rigid groups "
                "and pattern elements")
    _pixmap = "feature_suppressed"


def launch_pattern_panel(doc=None, show_dialog=None,
                         assembly=None, component=None):
    return _launch_component_panel(
        GuidedPatternPanel, "Pattern component", doc=doc,
        show_dialog=show_dialog, assembly=assembly,
        component=component)


def launch_mirror_panel(doc=None, show_dialog=None,
                        assembly=None, component=None):
    return _launch_component_panel(
        GuidedMirrorPanel, "Mirror component", doc=doc,
        show_dialog=show_dialog, assembly=assembly,
        component=component)


class AssemblyPatternCommand(object):
    """Modern_AssemblyPattern -- guided pattern panel (ASM-7)."""

    def GetResources(self):
        return {
            "MenuText": "Pattern component",
            "ToolTip": ("Pattern a component polar or linear, "
                        "with element suppression"),
            "Pixmap": "PartDesign_LinearPattern",
        }

    def IsActive(self):
        return bool(assembly_tools_enabled()
                    and App.ActiveDocument is not None
                    and Gui is not None
                    and not Gui.Control.activeDialog())

    def Activated(self):
        launch_pattern_panel()


class AssemblyMirrorCommand(object):
    """Modern_AssemblyMirror -- guided mirror panel (ASM-7)."""

    def GetResources(self):
        return {
            "MenuText": "Mirror component",
            "ToolTip": ("Mirror a component across an origin "
                        "plane"),
            "Pixmap": "PartDesign_Mirrored",
        }

    def IsActive(self):
        return bool(assembly_tools_enabled()
                    and App.ActiveDocument is not None
                    and Gui is not None
                    and not Gui.Control.activeDialog())

    def Activated(self):
        launch_mirror_panel()


def launch_exploded_panel(doc=None, show_dialog=None,
                          assembly=None):
    return _launch_component_panel(
        GuidedExplodedPanel, "Exploded view", doc=doc,
        show_dialog=show_dialog, assembly=assembly)


def launch_snapshot_panel(doc=None, show_dialog=None,
                          assembly=None):
    return _launch_component_panel(
        GuidedSnapshotPanel, "Snapshot", doc=doc,
        show_dialog=show_dialog, assembly=assembly)


class AssemblyExplodedCommand(object):
    """Modern_AssemblyExploded -- guided exploded panel
    (ASM-8)."""

    def GetResources(self):
        return {
            "MenuText": "Exploded view",
            "ToolTip": ("Build an exploded view from steps: "
                        "pick components, direction and "
                        "distance per step; OK saves the "
                        "recipe and restores the un-exploded "
                        "placements exactly"),
            "Pixmap": "Assembly_ExplodedView",
        }

    def IsActive(self):
        return bool(assembly_tools_enabled()
                    and App.ActiveDocument is not None
                    and Gui is not None
                    and not Gui.Control.activeDialog())

    def Activated(self):
        launch_exploded_panel()


class AssemblySnapshotCommand(object):
    """Modern_AssemblySnapshot -- guided snapshot panel
    (ASM-8)."""

    def GetResources(self):
        return {
            "MenuText": "Snapshot",
            "ToolTip": ("Save the current pose under a name "
                        "or restore a saved pose, verified "
                        "against the captured placements"),
            "Pixmap": "Std_ViewScreenShot",
        }

    def IsActive(self):
        return bool(assembly_tools_enabled()
                    and App.ActiveDocument is not None
                    and Gui is not None
                    and not Gui.Control.activeDialog())

    def Activated(self):
        launch_snapshot_panel()


def launch_bom_panel(doc=None, show_dialog=None,
                     assembly=None):
    return _launch_component_panel(
        GuidedBomPanel, "Bill of materials", doc=doc,
        show_dialog=show_dialog, assembly=assembly)


def launch_isolate_panel(doc=None, show_dialog=None,
                         assembly=None, component=None):
    return _launch_component_panel(
        GuidedIsolatePanel, "Isolate component", doc=doc,
        show_dialog=show_dialog, assembly=assembly,
        component=component)


class AssemblyBomCommand(object):
    """Modern_AssemblyBom -- guided bill of materials (ASM-9).

    Inactive without an assembly in the active document (the
    stock entry creates a whole-document sheet instead); the
    panel itself still guides in plain words if it is reached
    with no assembly."""

    def GetResources(self):
        return {
            "MenuText": "Bill of materials",
            "ToolTip": ("Preview the parts list in the panel "
                        "(quantities aggregate identical "
                        "components; pattern elements counted, "
                        "suppressed excluded), choose columns, "
                        "then OK to create it exactly as "
                        "previewed"),
            "Pixmap": "Assembly_BillOfMaterials",
        }

    def IsActive(self):
        return bool(assembly_tools_enabled()
                    and App.ActiveDocument is not None
                    and assemblies(App.ActiveDocument)
                    and Gui is not None
                    and not Gui.Control.activeDialog())

    def Activated(self):
        launch_bom_panel()


class AssemblyIsolateCommand(object):
    """Modern_AssemblyIsolate -- guided isolate panel (ASM-9)."""

    def GetResources(self):
        return {
            "MenuText": "Isolate component",
            "ToolTip": ("Show only the picked component; "
                        "reopen this panel and choose Show "
                        "all components to bring everything "
                        "back"),
            "Pixmap": "Std_ToggleVisibility",
        }

    def IsActive(self):
        return bool(assembly_tools_enabled()
                    and App.ActiveDocument is not None
                    and Gui is not None
                    and not Gui.Control.activeDialog())

    def Activated(self):
        launch_isolate_panel()


def launch_simulation_panel(doc=None, show_dialog=None,
                            assembly=None):
    return _launch_component_panel(
        GuidedSimulationPanel, "Simulation", doc=doc,
        show_dialog=show_dialog, assembly=assembly)


class AssemblySimulationCommand(object):
    """Modern_AssemblySimulation -- guided simulation panel
    (ASM-10).

    Inactive until an assembly in the active document has a
    Revolute, Slider or Cylindrical joint to drive (the
    ASM-0 gating, both ways, like the stock entry); the
    panel itself still guides in plain words if it is
    reached without one."""

    def GetResources(self):
        return {
            "MenuText": "Simulation",
            "ToolTip": ("Animate the assembly: add motions "
                        "for Revolute, Slider or Cylindrical "
                        "joints, generate frames, play them "
                        "forward or backward, and export. "
                        "Joint limits, coupling ratios and "
                        "interference are not applied while "
                        "simulating; the panel says so"),
            "Pixmap": "Assembly_CreateSimulation",
        }

    def IsActive(self):
        return bool(assembly_tools_enabled()
                    and App.ActiveDocument is not None
                    and assembly_has_motion_joint(
                        App.ActiveDocument)
                    and Gui is not None
                    and not Gui.Control.activeDialog())

    def Activated(self):
        launch_simulation_panel()


def launch_contact_sets_panel(doc=None, show_dialog=None,
                              assembly=None):
    if not contact_sets_feature_enabled():
        _PanelBase.visible_refusal(
            "Contact sets are turned off in Settings -- "
            "turn Contact sets on there to define sets.")
        return None
    return _launch_component_panel(
        GuidedContactSetsPanel, "Contact sets", doc=doc,
        show_dialog=show_dialog, assembly=assembly)


class AssemblyContactSetsCommand(object):
    """Modern_AssemblyContactSets -- guided contact-sets
    panel.  Inactive while the D8 Contact sets switch is
    off (the earlier window exactly)."""

    def GetResources(self):
        return {
            "MenuText": "Define contact sets",
            "ToolTip": ("Group components into sets that "
                        "stop against each other when "
                        "driven or dragged, instead of "
                        "passing through"),
            "Pixmap": "Assembly_CreateJointRigidGroup",
        }

    def IsActive(self):
        return bool(assembly_tools_enabled()
                    and contact_sets_feature_enabled()
                    and App.ActiveDocument is not None
                    and Gui is not None
                    and not Gui.Control.activeDialog())

    def Activated(self):
        launch_contact_sets_panel()


class AssemblyEnableContactSetsCommand(object):
    """Modern_AssemblyEnableContactSets -- flip the stored
    Enable flag for the active assembly, saying the new
    state in plain words."""

    def GetResources(self):
        return {
            "MenuText": "Enable contact sets",
            "ToolTip": ("Turn contact-set enforcement on "
                        "or off for the active assembly; "
                        "stored with the document, off "
                        "until first turned on"),
            "Pixmap": "Assembly_CreateJointRigidGroup",
        }

    def IsActive(self):
        return bool(assembly_tools_enabled()
                    and contact_sets_feature_enabled()
                    and App.ActiveDocument is not None
                    and assemblies(App.ActiveDocument)
                    and Gui is not None
                    and not Gui.Control.activeDialog())

    def Activated(self):
        toggle_contact_sets()
