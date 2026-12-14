# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay command palette (plan A2.1) — Gui-layer Python only.

A stock-independent palette, built on the existing command registry
(``Gui.Command.listAll()`` — 456 commands on a fresh profile, 1,115 once
every workbench has been activated) plus the registry's own ``getInfo()``
(title + shortcut).  No SearchBar, no core change, no copied code: the
matching here is original (exact / prefix / substring / subsequence
scoring), not SearchBar's — SearchBar's license conflict is unresolved
and its code is never imported for the palette.

Hotkey (plan Q6, decided 2026-12-02 from the LIVE shortcut table, all
1,115 registered commands): ``Ctrl+K``.  Zero collisions in stock.
``S`` is taken (Sketcher symmetric constraint, Assembly slider joint),
``Ctrl+Space`` by Arch_ToggleSubs, ``Ctrl+Shift+P`` by
Std_SendToPythonConsole, ``Ctrl+P`` by Std_Print.  The binding is a
``QShortcut`` parented to the main window (installed once per session
by ``ensure_palette_hotkey``): the menu QAction's shortcut alone is
NOT enough, because that QAction lives in the ModernDisplay menu and
goes dead the moment another workbench is active (verified live
2026-12-02).  The command's ``Accel`` resource and the Shortcut
parameter still carry the same value, so the binding shows in
Customize and in the palette's own search rows; a user's own
parameter binding is respected there, but the global QShortcut keeps
Ctrl+K.

Honest limit: most modelling commands have NO stock shortcut in 1.1.4
(Pad and Fillet both report ``shortcut == ''``).  The palette shows the
shortcut column for every row and prints ``no shortcut`` where stock
has none — it does not invent one.
"""

import FreeCAD as App

import ModernDisplayRegistry as _Registry

PALETTE_HOTKEY = "Ctrl+K"
PALETTE_COMMAND_NAME = "ModernDisplay_CommandPalette"

_PALETTE_DIALOG = None


def _entries():
    """All currently registered commands as {name, title, shortcut,
    tooltip} dicts.  Commands register when their workbench is first
    activated, so this is read live at every palette open — never cached
    across workbench activations."""
    import FreeCADGui as Gui

    # F19: the Form commands are their own palette section, and
    # the Form tools toggle (D8, default ON) removes them from the
    # palette entirely when off — no Form entry appears anywhere in
    # Modern Display mode.  The Forms workbench menu is untouched.
    try:
        _form_on = App.ParamGet(_Registry.PARAM_GROUP).GetBool(
            _Registry.toggle("form_tools")["param"], True)
    except Exception:
        _form_on = True
    # ASM-1: same D8 treatment for the Assembly tools -- off
    # drops the guided assembly commands from the palette.
    # ASM-2: the guided joint entry also drops when only its
    # own toggle is off.
    try:
        _assembly_on = App.ParamGet(_Registry.PARAM_GROUP).GetBool(
            _Registry.toggle("assembly_tools")["param"], True)
    except Exception:
        _assembly_on = True
    try:
        _joint_on = App.ParamGet(_Registry.PARAM_GROUP).GetBool(
            _Registry.toggle("guided_joint_panel")["param"], True)
    except Exception:
        _joint_on = True
    out = []
    for name in Gui.Command.listAll():
        _entry = _Registry.command(name)
        _toggles = _entry["toggles"] if _entry is not None else ()
        _is_form = ("form_tools" in _toggles
                    or name.startswith("Forms_"))
        if _is_form and not _form_on:
            continue
        _is_assembly = "assembly_tools" in _toggles
        if _is_assembly and not _assembly_on:
            continue
        if "guided_joint_panel" in _toggles and not _joint_on:
            continue
        try:
            cmd = Gui.Command.get(name)
            if cmd is None:
                continue
            info = cmd.getInfo()
        except Exception:
            continue
        out.append({
            "section": ("Form" if _is_form else
                        "Assembly" if _is_assembly else ""),
            "name": name,
            "title": (info.get("menuText") or name),
            "shortcut": (info.get("shortcut") or ""),
            "tooltip": (info.get("toolTip") or ""),
        })
    return out


def _score(query, entry):
    """(rank, name) or None.  Lower rank first; ties break by command
    name so the order is deterministic."""
    q = query.strip().lower()
    if not q:
        return None
    title = entry["title"].lower()
    name = entry["name"].lower()
    if title == q:
        return (0, entry["name"])
    if name == q:
        return (1, entry["name"])
    if name.rsplit("_", 1)[-1] == q:
        return (2, entry["name"])
    if title.startswith(q):
        return (3, entry["name"])
    if name.startswith(q):
        return (4, entry["name"])
    if q in title:
        return (5, entry["name"])
    if q in name:
        return (6, entry["name"])
    # Fuzzy subsequence, in title or in name ("flt" matches "Fillet").
    for text in (title, name):
        it = iter(text)
        if all(c in it for c in q):
            return (7, entry["name"])
    return None


def starter_entries(limit=8):
    """R-13 empty-state teaching: the tools shown before the
    user types -- the S-key quick bar's feature defaults,
    derived from the registry, resolved against the live
    command entries so titles/shortcuts are the real ones and
    a tool hidden by its own switch stays hidden.  Clicking
    one runs it, exactly like a search result."""
    by_name = dict((entry["name"], entry)
                   for entry in _entries())
    out = []
    for name in _Registry.quickbar_defaults("feature"):
        entry = by_name.get(name)
        if entry is not None:
            out.append(entry)
        if len(out) >= limit:
            break
    return out


def search_commands(query, limit=12):
    """Ranked command entries matching ``query`` (best first).  Pure
    over the live registry; unit-checkable from a GUI script."""
    scored = []
    for entry in _entries():
        rank = _score(query, entry)
        if rank is not None:
            scored.append((rank, entry))
    scored.sort(key=lambda item: item[0])
    return [entry for _rank, entry in scored[:limit]]


def format_row(entry):
    """One list row: title, shortcut (or the honest 'no shortcut'),
    internal name."""
    shortcut = entry["shortcut"] if entry["shortcut"] else "no shortcut"
    return "%s  [%s]" % (entry["title"], shortcut)


def ensure_palette_hotkey():
    """Bind the palette hotkey (``Ctrl+K``) for the session.

    Two layers, because neither alone survives a workbench switch:

    * The Shortcut parameter (and the command's ``Accel`` resource) set
      the menu QAction's shortcut — visible in Customize and in the
      palette's own search rows.  But that QAction lives in the
      ModernDisplay menu, which is only live while ModernDisplay is
      the active workbench: with PartDesign active the QAction exists
      (``findChildren`` sees it, shortcut reads ``Ctrl+K``) yet the
      key does nothing — verified live 2026-12-02 (first attempt and
      an explicit-activation retry both failed with PartDesign
      active; the same key worked the moment ModernDisplay was
      active again).
    * A ``QShortcut`` parented to the MAIN WINDOW (objectName
      ``ModernDisplay_PaletteHotkey``, created once per session).
      It is workbench-independent, so Ctrl+K opens the palette from
      any workbench.  Known limitation: if the user rebinds the
      command in Customize, this global shortcut keeps Ctrl+K while
      the menu action follows the new binding.

    Only writes the Shortcut parameter when absent, so a user's own
    binding is respected there.  Returns the effective shortcut.
    """
    try:
        group = App.ParamGet(
            "User parameter:BaseApp/Preferences/Shortcut"
        )
        present = False
        try:
            for listing in (group.GetStrings(),):
                for item in listing:
                    if (item[0] if isinstance(item, (list, tuple))
                            else item) == PALETTE_COMMAND_NAME:
                        present = True
        except Exception:
            present = False
        if not present:
            group.SetString(PALETTE_COMMAND_NAME, PALETTE_HOTKEY)
            App.saveParameter()
            App.Console.PrintMessage(
                "ModernDisplay: command palette hotkey set to %s.\n"
                % PALETTE_HOTKEY
            )
    except Exception:
        pass
    try:
        import FreeCADGui as Gui
        from PySide import QtGui

        mw = Gui.getMainWindow()
        if mw is not None:
            for child in mw.findChildren(QtGui.QShortcut):
                if child.objectName() == "ModernDisplay_PaletteHotkey":
                    return group.GetString(PALETTE_COMMAND_NAME,
                                           PALETTE_HOTKEY)
            key = QtGui.QShortcut(QtGui.QKeySequence(PALETTE_HOTKEY), mw)
            key.setObjectName("ModernDisplay_PaletteHotkey")
            key.activated.connect(open_palette)
    except Exception as exc:  # pragma: no cover - GUI-only path
        App.Console.PrintWarning(
            "ModernDisplay: could not install the palette hotkey: %s\n"
            % exc
        )
    try:
        return group.GetString(PALETTE_COMMAND_NAME, PALETTE_HOTKEY)
    except Exception:
        return PALETTE_HOTKEY
    except Exception as exc:
        App.Console.PrintWarning(
            "ModernDisplay: could not set palette hotkey (%s)\n" % exc
        )
        return PALETTE_HOTKEY


def run_palette_command(name):
    """Run a command by internal name (what the palette does on Enter).
    Returns True if FreeCAD accepted it."""
    import FreeCADGui as Gui

    if Gui.Command.get(name) is None:
        raise RuntimeError("unknown command: %s" % name)
    Gui.runCommand(name)
    return True


# --- dialog (Qt; only constructed from the GUI) -----------------------------

def palette_dialog():
    """The live palette dialog, or None."""
    return _PALETTE_DIALOG


def open_palette(parent=None):
    """Show the palette (singleton: re-raise the existing dialog instead
    of opening a second).  Returns the dialog."""
    global _PALETTE_DIALOG
    import FreeCADGui as Gui
    from PySide import QtCore, QtWidgets

    if _PALETTE_DIALOG is not None:
        try:
            if _PALETTE_DIALOG.isVisible():
                _PALETTE_DIALOG.raise_()
                _PALETTE_DIALOG.activateWindow()
                _PALETTE_DIALOG._edit.setFocus()
                return _PALETTE_DIALOG
        except Exception:
            _PALETTE_DIALOG = None

    if parent is None:
        parent = Gui.getMainWindow()

    class CommandPaletteDialog(QtWidgets.QDialog):
        def __init__(self, parent):
            super().__init__(parent)
            self.setWindowTitle(
                "Command palette  —  %s to open, type to search, "
                "Enter to run" % PALETTE_HOTKEY
            )
            self.setMinimumSize(560, 360)
            self.setModal(False)
            layout = QtWidgets.QVBoxLayout(self)
            self._edit = QtWidgets.QLineEdit(self)
            self._edit.setPlaceholderText(
                "Type a command — e.g. fillet, pad, pocket…"
            )
            self._edit.textChanged.connect(self._refresh)
            self._edit.returnPressed.connect(self._run_first)
            layout.addWidget(self._edit)
            self._list = QtWidgets.QListWidget(self)
            self._list.itemActivated.connect(self._run_item)
            layout.addWidget(self._list)
            hint = QtWidgets.QLabel("", self)
            hint.setObjectName("ModernPaletteHint")
            hint.setWordWrap(True)
            layout.addWidget(hint)
            self._hint = hint
            self._results = []
            self._refresh("")

        def hideEvent(self, event):
            # A non-modal dialog that is shown then hidden leaves the
            # main window without an active focus widget (under Xvfb
            # there is no window manager to restore activation) — and
            # a main window with no focus widget swallows the next
            # hotkey (Ctrl+K) and starves the next focus request
            # (SearchBar's edit never gets focus).  Hand activation
            # back to the main window when this dialog hides.
            try:
                import FreeCADGui as Gui

                mw = Gui.getMainWindow()
                if mw is not None:
                    mw.activateWindow()
                    mw.raise_()
            except Exception:
                pass
            super().hideEvent(event)

        def _refresh(self, text):
            text = (text or "").strip()
            if text:
                self._results = search_commands(text)
                self._hint.setText(
                    "Enter runs the top result; Esc closes. "
                    "S opens your quick bar; D raises the "
                    "\u2713 confirm check while a panel is open.")
            else:
                # R-13: never a blank list.  The empty state
                # teaches: starter tools to click (the S-key
                # set), how search works, and the other keys.
                self._results = starter_entries()
                self._hint.setText(
                    "Start typing to search every tool \u2014 "
                    "try \u201cfillet\u201d or \u201cpocket\u201d. "
                    "Or click a starter tool above (your S-key "
                    "quick bar set). Enter runs the top result; "
                    "Esc closes. D raises the \u2713 confirm "
                    "check while a panel is open.")
            self._list.clear()
            for entry in self._results:
                self._list.addItem(format_row(entry))
            if self._results:
                self._list.setCurrentRow(0)

        def _run_first(self):
            if self._results:
                self._run_entry(self._results[0])

        def _run_item(self, item):
            row = self._list.row(item)
            if 0 <= row < len(self._results):
                self._run_entry(self._results[row])

        def _run_entry(self, entry):
            try:
                run_palette_command(entry["name"])
            except Exception as exc:
                import ModernDisplayPanelBase as _PanelBase
                _PanelBase.visible_refusal(
                    "That tool could not be opened (%s)." % exc)
            self.close()

    _PALETTE_DIALOG = CommandPaletteDialog(parent)
    _PALETTE_DIALOG.show()
    _PALETTE_DIALOG.raise_()
    _PALETTE_DIALOG.activateWindow()
    _PALETTE_DIALOG._edit.setFocus()
    return _PALETTE_DIALOG
