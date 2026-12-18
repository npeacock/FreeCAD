# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay Gui command classes.

Split out of ModernDisplayCmd.py in R-18 slice 43 (file
splits, sliced as touched): the nineteen command classes
registered by InitGui.py (through the ModernDisplayRegistry
names, which still name ModernDisplayCmd as the owning
module) plus the _show_dialog helper, moved verbatim.
ModernDisplayCmd re-exports every name, so
ModernDisplayCmd.<name> paths keep resolving to the same
objects as here.

Import-home decision (deliberate): the classes resolve
their plain-function globals directly from the defining
modules -- the preference-pack / ribbon / PieMenu /
SearchBar functions from ModernDisplayPacks, _visible_refusal
from ModernDisplayDeleteGuard, and the selection-switching
accessors from ModernDisplaySelection -- never through the
Cmd shim.  None of those modules imports Cmd or this
module, and this module never imports Cmd, so there is no
cycle in either import order (Cmd -> Commands ->
Packs / DeleteGuard / Selection).  The lazy inner imports
(ModernDisplayPalette, ModernDisplayTaskStrip,
ModernDisplayFirstRun, ModernDisplayTimeline, FreeCADGui /
PySide in _show_dialog) stay verbatim inside Activated() /
_show_dialog, attempted only when called.  No rebound
state and no monkeypatch writers on any moved name
(writer audit), so the plain Cmd re-export is exact.
"""

from ModernDisplayPacks import (  # noqa: F401
    apply_pack,
    apply_alternative_nav,
    revert_to_stock,
    apply_ribbon_layout,
    revert_ribbon_layout,
    ribbon_available,
    apply_piemenu_presets,
    revert_piemenu_presets,
    piemenu_available,
    apply_searchbar_defaults,
    revert_searchbar_defaults,
    searchbar_available,
    warm_searchbar_cache,
)
from ModernDisplayDeleteGuard import _visible_refusal  # noqa: F401
from ModernDisplaySelection import (  # noqa: F401
    selection_switching_enabled,
    set_selection_switching,
)


# --- Gui command classes (registered by InitGui.py) ------------------------
# These live here, in a normally-imported module, because FreeCAD execs
# InitGui.py in the loader's scope: classes defined in InitGui.py are NOT
# visible from its methods.  They need no Gui import: Activated() only
# calls the plain functions above.



class ApplyPackCommand:
    def GetResources(self):
        return {
            "MenuText": "Apply Modern Display preferences",
            "ToolTip": "Apply the ModernDisplay preference pack: Blender "
                       "navigation, FreeCAD Dark theme, overlay on. "
                       "Previous values are backed up first.",
        }

    def Activated(self):
        apply_pack()

    def IsActive(self):
        return True


class ApplyAlternativeNavCommand:
    def GetResources(self):
        return {
            "MenuText": "Switch to alternative navigation (middle-mouse pan)",
            "ToolTip": "Navigation Q2 alternative: Revit style — "
                       "middle-mouse pan, Shift+middle orbit, wheel zoom, "
                       "zoom at cursor. Theme and colours are untouched.",
        }

    def Activated(self):
        apply_alternative_nav()

    def IsActive(self):
        return True


class RevertToStockCommand:
    def GetResources(self):
        return {
            "MenuText": "Revert to original defaults",
            "ToolTip": "Undo the ModernDisplay pack: restore the values "
                       "saved when the pack was applied (or the original defaults "
                       "if no backup exists) and Normal selection.",
        }

    def Activated(self):
        revert_to_stock()

    def IsActive(self):
        return True


def _show_dialog(kind, title, text):
    """Best-effort message box; falls back to console-only when there is
    no GUI (e.g. FreeCADCmd)."""
    try:
        import FreeCADGui as Gui
        from PySide.QtWidgets import QMessageBox

        box = QMessageBox(Gui.getMainWindow())
        box.setWindowTitle(title)
        box.setText(text)
        if kind == "warn":
            box.setIcon(QMessageBox.Icon.Warning)
        else:
            box.setIcon(QMessageBox.Icon.Information)
        box.exec_()
    except Exception:
        pass


class ApplyRibbonLayoutCommand:
    def GetResources(self):
        return {
            "MenuText": "Apply Modern Ribbon Layout",
            "ToolTip": "Merge the Modern-style ribbon layout (task panels "
                       "on the Part Design, Sketcher, Part and Surface "
                       "tabs) into FreeCAD-Ribbon's structure. Requires "
                       "FreeCAD-Ribbon. Applies live — no restart needed "
                       "(A0a: the running ribbon is rebuilt on apply).",
        }

    def Activated(self):
        try:
            found, detail = ribbon_available()
            if not found:
                _visible_refusal(
                    "ModernDisplay: cannot apply ribbon layout: %s\n"
                    % detail
                )
                _show_dialog(
                    "warn", "Modern Ribbon Layout — Ribbon missing", detail
                )
                return
            summary = apply_ribbon_layout()
            _show_dialog(
                "info",
                "Modern Ribbon Layout applied",
                "Modern ribbon layout applied: %d task panels "
                "(%d commands) on the Part Design, Sketcher, Part and "
                "Surface tabs; %d standard toolbars hidden.\n\n"
                "Previous ribbon structure backed up to:\n%s\n\n"
                "Applied live — no restart needed; the panels are "
                "already on the tabs."
                % (
                    summary["panels"],
                    summary["commands"],
                    summary["ignored_added"],
                    summary["backup"],
                ),
            )
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to apply ribbon layout (%s)\n" % exc
            )
            _show_dialog(
                "warn",
                "Modern Ribbon Layout — failed",
                "Could not apply the Modern ribbon layout:\n%s" % exc,
            )

    def IsActive(self):
        return True


class RevertRibbonLayoutCommand:
    def GetResources(self):
        return {
            "MenuText": "Revert Modern Ribbon Layout",
            "ToolTip": "Undo 'Apply Modern Ribbon Layout': restore the "
                       "ribbon structure saved before it was applied. "
                       "Applies live — no restart needed.",
        }

    def Activated(self):
        try:
            backup_path = revert_ribbon_layout()
            _show_dialog(
                "info",
                "Modern Ribbon Layout reverted",
                "Modern ribbon layout reverted.\n\nRibbon structure "
                "restored from:\n%s\n\n"
                "Applied live — no restart needed."
                % backup_path,
            )
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to revert ribbon layout (%s)\n" % exc
            )
            _show_dialog(
                "warn",
                "Modern Ribbon Layout — revert failed",
                "Could not revert the Modern ribbon layout:\n%s" % exc,
            )

    def IsActive(self):
        return True


class ApplyPieMenuPresetsCommand:
    def GetResources(self):
        return {
            "MenuText": "Apply PieMenu Modern presets",
            "ToolTip": "Write the Modern PieMenu preset (sketch, pad, "
                       "pocket, fillet, chamfer, hole, extrude, move, "
                       "search) into PieMenu's own settings and make "
                       "TAB open it. Needs PieMenu installed; restart "
                       "FreeCAD afterwards for the new menu to register.",
        }

    def Activated(self):
        try:
            found, detail = piemenu_available()
            if not found:
                _visible_refusal(
                    "ModernDisplay: cannot apply PieMenu preset: %s\n"
                    % detail
                )
                _show_dialog(
                    "warn", "PieMenu presets — PieMenu missing", detail
                )
                return
            summary = apply_piemenu_presets()
            _show_dialog(
                "info",
                "PieMenu Modern presets applied",
                "Modern PieMenu preset applied: %s.\n\n"
                "Restart FreeCAD for the new menu command to register; "
                "then TAB opens the Modern menu."
                % (
                    ", ".join(
                        "%s (%d tools)" % (n, c)
                        for n, _i, c in summary["menus"]
                    )
                ),
            )
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to apply PieMenu preset (%s)\n"
                % exc
            )
            _show_dialog(
                "warn",
                "PieMenu presets — failed",
                "Could not apply the PieMenu Modern preset:\n%s" % exc,
            )

    def IsActive(self):
        return True


class RevertPieMenuPresetsCommand:
    def GetResources(self):
        return {
            "MenuText": "Revert PieMenu Modern presets",
            "ToolTip": "Undo 'Apply PieMenu Modern presets': restore "
                       "the PieMenu settings saved before it was applied.",
        }

    def Activated(self):
        try:
            revert_piemenu_presets()
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to revert PieMenu preset (%s)\n"
                % exc
            )
            _show_dialog(
                "warn",
                "PieMenu presets — revert failed",
                "Could not revert the PieMenu Modern preset:\n%s" % exc,
            )

    def IsActive(self):
        return True


class ApplySearchBarDefaultsCommand:
    def GetResources(self):
        return {
            "MenuText": "Apply SearchBar Modern defaults",
            "ToolTip": "Write the Modern SearchBar defaults (MouseBar "
                       "popup on, toolbar box on, all result filters on, "
                       "hotkey S) into SearchBar's own settings. Needs "
                       "SearchBar installed.",
        }

    def Activated(self):
        try:
            found, detail = searchbar_available()
            if not found:
                _visible_refusal(
                    "ModernDisplay: cannot apply SearchBar defaults: "
                    "%s\n" % detail
                )
                _show_dialog(
                    "warn",
                    "SearchBar defaults — SearchBar missing",
                    detail,
                )
                return
            apply_searchbar_defaults()
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to apply SearchBar defaults "
                "(%s)\n" % exc
            )
            _show_dialog(
                "warn",
                "SearchBar defaults — failed",
                "Could not apply the SearchBar Modern defaults:\n%s"
                % exc,
            )

    def IsActive(self):
        return True


class RevertSearchBarDefaultsCommand:
    def GetResources(self):
        return {
            "MenuText": "Revert SearchBar Modern defaults",
            "ToolTip": "Undo 'Apply SearchBar Modern defaults': restore "
                       "the SearchBar settings saved before it was "
                       "applied.",
        }

    def Activated(self):
        try:
            revert_searchbar_defaults()
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to revert SearchBar defaults "
                "(%s)\n" % exc
            )
            _show_dialog(
                "warn",
                "SearchBar defaults — revert failed",
                "Could not revert the SearchBar Modern defaults:\n%s"
                % exc,
            )

    def IsActive(self):
        return True


class ToggleSelectionSwitchingCommand:
    def GetResources(self):
        state = "ON" if selection_switching_enabled() else "OFF"
        return {
            "MenuText": "Selection-driven ribbon switching (%s)" % state,
            "ToolTip": "Toggle whether the ribbon tab follows the "
                       "current selection (sketch selected -> Sketcher "
                       "tab; solid selected -> Part Design tab). "
                       "Currently %s. The switch is done by activating "
                       "the owning workbench — Ribbon builds one tab "
                       "per workbench, so there is no other tab API."
                       % state,
        }

    def Activated(self):
        try:
            set_selection_switching(
                not selection_switching_enabled()
            )
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to toggle selection switching "
                "(%s)\n" % exc
            )

    def IsActive(self):
        return True


# --- A2.1: stock-independent command palette -------------------------------
# Gui Python only (ModernDisplayPalette.py): the live command registry +
# original matching, as a workbench menu command.  R-17: it carries
# NO accelerator -- Ctrl+K belongs to the native palette command
# (Std_CommandPalette) alone; two handlers for the key swallowed
# the first press after a workbench switch.


class CommandPaletteCommand:
    def GetResources(self):
        return {
            "MenuText": "Command palette",
            "ToolTip": "Open the command palette: type a few "
                       "letters, run any command. Ctrl+K opens "
                       "the palette from anywhere.",
        }

    def Activated(self):
        try:
            import ModernDisplayPalette as Palette

            Palette.open_palette()
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to open command palette (%s)\n"
                % exc
            )

    def IsActive(self):
        return True


# --- A2.2: warm the SearchBar cache on demand -------------------------------


class WarmSearchBarCacheCommand:
    def GetResources(self):
        return {
            "MenuText": "Warm SearchBar cache (activate all workbenches once)",
            "ToolTip": "Activate every workbench once so SearchBar's "
                       "first search works on a fresh profile (its "
                       "toolbar scan crashes on never-activated "
                       "workbenches). Uses SearchBar's own cache build; "
                       "also runs automatically when the SearchBar "
                       "defaults are applied.",
        }

    def Activated(self):
        try:
            summary = warm_searchbar_cache(force=True)
            _show_dialog(
                "info",
                "SearchBar cache warmed",
                "SearchBar cache %s (%d workbenches activated in "
                "%.0f ms). The first S search now finds commands."
                % (
                    "written" if summary.get("warmed") else "not written",
                    summary.get("workbenches", 0),
                    summary.get("ms", 0.0),
                ),
            )
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to warm SearchBar cache (%s)\n"
                % exc
            )
            _show_dialog(
                "warn",
                "SearchBar cache — failed",
                "Could not warm the SearchBar cache:\n%s" % exc,
            )

    def IsActive(self):
        return True


# --- A4.1: task strip (show / hide) -----------------------------------------
# The strip itself lives in ModernDisplayTaskStrip.py (Gui-layer Python,
# plain-Qt top dock).  These command classes only delegate to it.


class SettingsCommand:
    """R-13: open the one Settings home (the strip Settings
    popup, every switch registry-rendered).  Menu/palette
    route to the same surface the strip button opens, so the
    switches are findable with the strip hidden."""

    def GetResources(self):
        return {
            "MenuText": "Modern Display settings",
            "ToolTip": "Open Settings: every Modern Display "
                       "switch in one place. Turning a switch "
                       "off restores the earlier behaviour.",
        }

    def Activated(self):
        try:
            import ModernDisplayTaskStrip as TaskStrip

            if TaskStrip.open_settings_home() is None:
                _visible_refusal(
                    "Settings could not be opened \u2014 the "
                    "task strip needs the FreeCAD GUI.")
        except Exception as exc:
            _visible_refusal(
                "Settings could not be opened (%s)." % exc)

    def IsActive(self):
        return True


class KeyMapCommand:
    """R-13: open the key map + setup summary (the teaching
    surface, re-openable any time)."""

    def GetResources(self):
        return {
            "MenuText": "Key map and setup summary",
            "ToolTip": "What S, D and Ctrl+K do, and what "
                       "turning on Modern Display set up.",
        }

    def Activated(self):
        try:
            import ModernDisplayFirstRun as FirstRun

            if FirstRun.open_key_map() is None:
                _visible_refusal(
                    "The key map could not be opened \u2014 "
                    "it needs the FreeCAD GUI.")
        except Exception as exc:
            _visible_refusal(
                "The key map could not be opened (%s)." % exc)

    def IsActive(self):
        return True


class ShowTaskStripCommand:
    def GetResources(self):
        return {
            "MenuText": "Show task strip",
            "ToolTip": "Show the task strip (top dock): one button per "
                       "task — Sketch, Solid, Part, Surface. Each button "
                       "activates the owning workbench, so the ribbon "
                       "tab follows. Task strip, not true tabs: it does "
                       "not change the ribbon tab bar.",
        }

    def Activated(self):
        try:
            import ModernDisplayTaskStrip as TaskStrip

            dock = TaskStrip.ensure_task_strip_dock()
            if dock is None:
                _show_dialog(
                    "warn",
                    "Task strip — no GUI",
                    "The task strip needs the FreeCAD GUI.",
                )
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to show task strip (%s)\n" % exc
            )

    def IsActive(self):
        return True


class HideTaskStripCommand:
    def GetResources(self):
        return {
            "MenuText": "Hide task strip",
            "ToolTip": "Hide the task strip dock (it is re-created the "
                       "next time the Modern Display workbench is "
                       "activated or 'Show task strip' runs).",
        }

    def Activated(self):
        try:
            import ModernDisplayTaskStrip as TaskStrip

            TaskStrip.hide_task_strip_dock()
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to hide task strip (%s)\n" % exc
            )

    def IsActive(self):
        return True


# --- Piece (b): timeline strip ----------------------------------------------
# The strip itself lives in ModernDisplayTimeline.py (Gui-layer Python,
# plain-Qt bottom dock).  These command classes only delegate to it, so
# the strip stays importable/testable without the command layer.


class ShowTimelineStripCommand:
    def GetResources(self):
        return {
            "MenuText": "Show timeline strip",
            "ToolTip": "Show the Modern-style timeline strip (bottom "
                       "dock): the active Body's features in order, "
                       "click to select, drag the slider to move the "
                       "Tip, Suppress / Set Tip / Edit per row. "
                       "The strip is re-created by the workbench on "
                       "every launch (a runtime dock is not restored "
                       "by Qt). Tip scrub is display-level rollback "
                       "only — it saves no recompute work.",
        }

    def Activated(self):
        try:
            import ModernDisplayTimeline as Timeline

            dock = Timeline.ensure_timeline_dock()
            if dock is None:
                _show_dialog(
                    "warn",
                    "Timeline strip — no GUI",
                    "The timeline strip needs the FreeCAD GUI.",
                )
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to show timeline strip (%s)\n"
                % exc
            )

    def IsActive(self):
        return True


class HideTimelineStripCommand:
    def GetResources(self):
        return {
            "MenuText": "Hide timeline strip",
            "ToolTip": "Hide the timeline strip dock (it is re-created "
                       "the next time the Modern Display workbench is "
                       "activated or 'Show timeline strip' runs).",
        }

    def Activated(self):
        try:
            import ModernDisplayTimeline as Timeline

            Timeline.hide_timeline_dock()
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to hide timeline strip (%s)\n"
                % exc
            )

    def IsActive(self):
        return True


class ToggleComboViewCommand:
    def GetResources(self):
        try:
            import ModernDisplayTimeline as Timeline

            visible = Timeline.comboview_visible()
        except Exception:
            visible = None
        state = "shown" if visible else "hidden"
        return {
            "MenuText": "Toggle Model panel (ComboView, currently %s)"
            % state,
            "ToolTip": "Hide or show the Model (ComboView) panel. "
                       "Hiding it is persistent across restarts; the "
                       "timeline strip ships at the bottom with the "
                       "Model panel left alone by default, so this is "
                       "opt-in.",
        }

    def Activated(self):
        try:
            import ModernDisplayTimeline as Timeline

            visible = Timeline.comboview_visible()
            if visible is None:
                _visible_refusal(
                    "ModernDisplay: Model panel not found.\n"
                )
                return
            Timeline.set_comboview_visible(not visible)
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to toggle Model panel (%s)\n"
                % exc
            )

    def IsActive(self):
        return True
