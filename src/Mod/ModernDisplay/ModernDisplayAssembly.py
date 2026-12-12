# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay guided assembly entry (ASM-1) -- Gui Python only.

One guided panel, in the shapes pattern, for the assembly entry
flows: create or activate an assembly, insert components
(in-document or external, with a quantity field), and create a new
component.  The panel opens on the requested action, choices are
made inside the panel, OK stays greyed until the action is valid,
and save friction is stated in the status line with explicit Save
buttons -- never a modal prompt in the middle of a pick.

File model (Q-ASM1, still Neal's call): the guided default is
multi-component in one file -- a new component is created in the
assembly document unless "Create in a new file" is checked.  That
checkbox is a persisted preference
(``AssemblyNewComponentInNewFile``, default OFF), so flipping the
default later flips a preference, not this design.  External
insertion is equally available from the same source list.

D8 off-switch: the strip "Assembly tools" toggle, persisted as
the ``AssemblyTools`` user parameter, default ON.  Off hides the
Assembly strip section, task, menu/palette/quick-bar entries and
assembly classification, and closes this panel -- Modern Display
mode looks exactly as before ASM-1; the stock Assembly workbench
is untouched either way.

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

import os
import re

import FreeCAD as App

import ModernDisplayPanelBase as _PanelBase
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

ACTIONS = ("assembly", "insert", "new")
ACTION_LABELS = {
    "assembly": "Assembly",
    "insert": "Insert component",
    "new": "New component",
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


def set_assembly_tools(enabled):
    """Set the Assembly tools toggle and persist it (D8).  Off
    closes the guided panel; the strip section/task, palette and
    classification follow the same parameter, restoring the
    pre-ASM-1 modern mode exactly."""
    _param_group().SetBool(ENABLED_KEY, bool(enabled))
    App.saveParameter()
    if not enabled:
        panel = _PanelBase.get_active_panel()
        if isinstance(panel, GuidedAssemblyPanel):
            try:
                panel.reject()
            except Exception:
                pass
    App.Console.PrintMessage(
        "ModernDisplay: assembly tools %s.\n"
        % ("ON" if enabled else "OFF"))
    return bool(enabled)


def new_component_in_new_file():
    """Q-ASM1 guided default: False = new components are created
    in the assembly document (multi-component in one file)."""
    try:
        return _param_group().GetBool(NEW_FILE_KEY, False)
    except Exception:
        return False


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
            "Off (the guided default): the component lives in "
            "this document. On: it lives in its own file and "
            "links in. The choice is remembered.")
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

    # -- state readers --------------------------------------------------
    def _combo_object(self, combo):
        if combo is None or combo.currentIndex() < 0:
            return None
        name = combo.currentData()
        if not name:
            return None
        return self.doc.getObject(name)

    def _target_assembly(self):
        combo = (self.insert_target if self._action == "insert"
                 else self.new_target)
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
        creating = self.create_radio.isChecked()
        self.assembly_name.setEnabled(creating)
        self.parent_combo.setEnabled(creating)
        self.activate_combo.setEnabled(not creating)
        self._fill_assembly_combo(self.parent_combo,
                                  include_root=True)
        self._fill_activate_combo()
        self._fill_assembly_combo(self.insert_target)
        self._fill_assembly_combo(self.new_target)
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
        App.Console.PrintWarning(
            "Modern Assembly: no document -- open or create "
            "one first.\n")
        return None
    if Gui.Control.activeDialog():
        App.Console.PrintWarning(
            "Modern Assembly: another panel is open -- finish "
            "or cancel it first.\n")
        return None
    if show_dialog is None:
        show_dialog = Gui.Control.showDialog
    doc.openTransaction("Modern Assembly")
    panel = GuidedAssemblyPanel.__new__(GuidedAssemblyPanel)
    try:
        panel.__init__(doc, action)
    except Exception as exc:  # noqa: BLE001 - report, clean up
        App.Console.PrintError(
            "Modern Assembly: could not open the guided panel "
            "(%s)\n" % exc)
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
        App.Console.PrintError(
            "Modern Assembly: could not show the guided panel "
            "(%s)\n" % exc)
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
    _tooltip = ("Create a new component in this document "
                "(guided default) or in a new file")
    _pixmap = "Geofeaturegroup"
