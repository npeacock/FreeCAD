# verify_ui3_gui.py -- UI-3 application bar.
# Application-bar switch default ON (chrome switch still
# default OFF, window untouched while chrome is off); chrome
# on at 1920: bar above the tab row with the left cluster
# (data panel, file menu, save, undo, redo, home, workspace
# label), document tabs and new-document button in the
# centre, view-cube placeholder, help and Settings on the
# right; tab row is tabs only and the ribbon minimum width
# shrinks below the UI-2 1174 px; file menu, save, undo,
# redo and new run the real standard commands; document
# tabs list, activate, mark unsaved changes, and close
# through the save prompt (Cancel keeps, Discard closes);
# unbuilt pieces disabled with plain-words reasons;
# application bar OFF is the UI-2 ribbon exactly (bar
# hidden, Settings and view-cube placeholder back in the
# tab row, minimum width back up); bar back ON; chrome OFF
# restores.
import os as _os
import sys as _sys
import time

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets
from PySide6.QtTest import QTest

_here = _os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path:
    _sys.path.insert(0, _here)
import gate_harness as _harness

_rec = _harness.GateRecorder(
    "ui3_gui", "VERIFY_UI3_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_ui3_gui.%d.results" % _os.getpid()))


def check(name, cond, extra=""):
    return _rec.check(name, cond, extra)


def wait(seconds=0.8):
    end = time.time() + seconds
    while time.time() < end:
        Gui.updateGui()
        QTest.qWait(50)


try:
    QtCore.QTimer.singleShot(300000, _rec.finish)
except Exception:
    pass

Gui.activateWorkbench("ModernDisplayWorkbench")
wait(1.2)
_harness.freeze_layout()
_rec.begin_gate("gate_ui3")

try:
    import ModernDisplayChrome as Chrome
    import ModernDisplayRegistry as R

    mw = Gui.getMainWindow()

    def dock(name):
        return mw.findChild(QtWidgets.QDockWidget, name)

    def visibility():
        snap = {"menubar": mw.menuBar().isVisible()
                if mw.menuBar() is not None else None}
        for bar in mw.findChildren(QtWidgets.QToolBar):
            snap["tb:" + bar.objectName()] = bar.isVisible()
        for d in mw.findChildren(QtWidgets.QDockWidget):
            snap["dock:" + d.objectName()] = d.isVisible()
        return snap

    def button(name):
        return mw.findChild(QtWidgets.QWidget, name)

    def x_of(widget, ribbon):
        return widget.mapTo(ribbon.widget, QtCore.QPoint(0, 0)).x()

    def y_of(widget, ribbon):
        return widget.mapTo(ribbon.widget, QtCore.QPoint(0, 0)).y()

    # -- defaults: app bar ON, chrome OFF, untouched ---------
    check("ui3_appbar_default_on",
          Chrome.appbar_enabled() is True)
    toggle = R.toggle("modern_chrome_appbar")
    check("ui3_toggle_registered",
          toggle is not None and toggle["default"] is True
          and toggle["label"] == "Application bar"
          and toggle["object_name"] == "ModernStrip_AppBar"
          and toggle["strip_setting"] is True)
    check("ui3_chrome_default_off",
          Chrome.chrome_enabled() is False
          and R.toggle("modern_chrome")["default"] is False)
    check("ui3_no_chrome_docks_off",
          dock(Chrome.RIBBON_DOCK_OBJECT_NAME) is None
          and dock(Chrome.BROWSER_DOCK_OBJECT_NAME) is None)
    check("ui3_ensure_noop_off",
          Chrome.ensure_chrome() is False
          and dock(Chrome.RIBBON_DOCK_OBJECT_NAME) is None)
    stock = Gui.listCommands()
    check("ui3_stock_commands_exist",
          all(cmd in stock for cmd in (
              "Std_New", "Std_Open", "Std_Save", "Std_SaveAs",
              "Std_Export", "Std_Undo", "Std_Redo",
              "Std_OnlineHelp")),
          ",".join(cmd for cmd in (
              "Std_New", "Std_Open", "Std_Save", "Std_SaveAs",
              "Std_Export", "Std_Undo", "Std_Redo",
              "Std_OnlineHelp") if cmd not in stock))

    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("UI3Doc")
    doc_name = doc.Name
    Gui.setActiveDocument(doc_name)
    body = doc.addObject("PartDesign::Body", "Body")
    box = doc.addObject("PartDesign::AdditiveBox", "Box")
    body.addObject(box)
    box.Length = 20
    box.Width = 20
    box.Height = 20
    body.Tip = box
    doc.recompute()
    save_path = "/tmp/ui3-gate-%d/UI3Doc.FCStd" % _os.getpid()
    _os.makedirs(_os.path.dirname(save_path), exist_ok=True)
    doc.saveAs(save_path)
    wait(0.5)
    mw.resize(1920, 1080)
    wait(0.5)
    before = visibility()

    # -- chrome ON at 1920: bar above the tab row ------------
    # UI-5 replaced the placeholder with the real cube;
    # this gate pins the earlier window, so cube off.
    Chrome.set_viewcube_enabled(False)
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    ribbon = Chrome.ribbon_widget()
    ribbon._refresh_appbar_state()
    wait(0.5)
    metrics_on = ribbon.layout_metrics()
    _rec.log("UI3_METRICS_ON %r" % (metrics_on,))
    check("ui3_chrome_on_applied",
          Chrome.chrome_is_applied() is True
          and dock(Chrome.RIBBON_DOCK_OBJECT_NAME).isVisible())
    check("ui3_window_1920", mw.width() == 1920,
          "mw=%dx%d ribbon=%d"
          % (mw.width(), mw.height(), ribbon.widget.width()))
    appbar = mw.findChild(QtWidgets.QWidget,
                          "ModernChromeAppBar")
    solid_tab = ribbon._tab_buttons["Solid"]
    check("ui3_appbar_above_tabs",
          appbar is not None and appbar.isVisible()
          and y_of(appbar, ribbon) + appbar.height()
          <= y_of(solid_tab, ribbon) + 2,
          "appbar y=%d h=%d tab y=%d"
          % (y_of(appbar, ribbon), appbar.height(),
             y_of(solid_tab, ribbon)))
    left_names = ["ModernChromeDataPanel",
                  "ModernChromeFileMenu", "ModernChromeSave",
                  "ModernChromeUndo", "ModernChromeRedo",
                  "ModernChromeHome", "ModernChromeWorkspace"]
    left_xs = [x_of(button(name), ribbon)
               for name in left_names]
    doc_tab = ribbon._doc_tab_buttons.get(doc_name)
    check("ui3_left_cluster_order",
          left_xs == sorted(left_xs)
          and doc_tab is not None
          and left_xs[-1] < x_of(doc_tab, ribbon)
          < x_of(button("ModernChromeNewDocument"), ribbon),
          "xs=%r" % (left_xs,))
    cube = button("ModernChromeViewCube")
    help_btn = button("ModernChromeHelp")
    settings_btn = button("ModernChromeSettings")
    check("ui3_right_cluster_order",
          x_of(button("ModernChromeNewDocument"), ribbon)
          < x_of(cube, ribbon) < x_of(help_btn, ribbon)
          < x_of(settings_btn, ribbon)
          and help_btn.isEnabled() and settings_btn.isEnabled()
          and not cube.isEnabled()
          and "not available yet" in cube.text(),
          "cube=%d help=%d settings=%d"
          % (x_of(cube, ribbon), x_of(help_btn, ribbon),
             x_of(settings_btn, ribbon)))
    check("ui3_settings_in_appbar",
          y_of(settings_btn, ribbon)
          < y_of(solid_tab, ribbon)
          and y_of(cube, ribbon) < y_of(solid_tab, ribbon))
    check("ui3_tab_row_min_shrunk",
          metrics_on["tab_row_min_width"] < 1174
          and metrics_on["ribbon_min_width"] < 1174,
          "tab_row_min=%d ribbon_min=%d appbar_min=%d"
          % (metrics_on["tab_row_min_width"],
             metrics_on["ribbon_min_width"],
             metrics_on["appbar_min_width"]))
    data_btn = button("ModernChromeDataPanel")
    home_btn = button("ModernChromeHome")
    check("ui3_unbuilt_disabled_reasons",
          not data_btn.isEnabled() and not home_btn.isEnabled()
          and "not available yet" in data_btn.toolTip()
          and "not available yet" in home_btn.toolTip(),
          "%r / %r" % (data_btn.toolTip(), home_btn.toolTip()))

    # -- file menu and workspace menu -------------------------
    file_labels = [label for label, _c, _t
                   in Chrome._Ribbon.FILE_MENU_ITEMS]
    check("ui3_file_menu_items",
          file_labels == ["New", "Open...", "Save",
                          "Save As...", "Export..."]
          and [a.text() for a in
               ribbon._file_menu.actions()] == file_labels
          and all(a.isEnabled()
                  for a in ribbon._file_menu.actions()))
    button("ModernChromeFileMenu").click()
    wait(0.5)
    check("ui3_file_menu_opens", ribbon._file_menu.isVisible())
    ribbon._file_menu.hide()
    wait(0.3)
    workspace_btn = button("ModernChromeWorkspace")
    check("ui3_workspace_label",
          workspace_btn.text().startswith("DESIGN")
          and [a.text() for a in
               ribbon._workspace_menu.actions()]
          == list(Chrome._Ribbon.WORKSPACES)
          and ribbon._workspace_actions["Design"].isChecked()
          and ribbon._workspace_actions["Design"].isEnabled()
          and all(not ribbon._workspace_actions[name].isEnabled()
                  and "Only the Design workspace"
                  in ribbon._workspace_actions[name].toolTip()
                  for name in Chrome._Ribbon.WORKSPACES[1:]),
          workspace_btn.text())

    # -- document tab, unsaved marker, real Save --------------
    # saveAs leaves the modified flag set until a real Save
    # (measured), so the tab honestly shows the asterisk.
    check("ui3_doc_tab_listed",
          doc_tab is not None
          and doc_tab.text() in ("UI3Doc", "UI3Doc*")
          and doc_tab.isChecked()
          and doc_name in ribbon._doc_close_buttons,
          "tab=%r" % (doc_tab.text() if doc_tab else None,))
    doc.openTransaction("ui3 gate change")
    box.Length = 33
    doc.commitTransaction()
    doc.recompute()
    ribbon._refresh_appbar_state()
    wait(0.5)
    doc_tab = ribbon._doc_tab_buttons.get(doc_name)
    check("ui3_unsaved_marker",
          doc_tab is not None and doc_tab.text() == "UI3Doc*"
          and "unsaved changes" in doc_tab.toolTip(),
          "tab=%r modified=%r"
          % (doc_tab.text() if doc_tab else None,
             Gui.getDocument(doc_name).Modified))
    check("ui3_save_enabled",
          button("ModernChromeSave").isEnabled())
    button("ModernChromeSave").click()
    wait(0.8)
    ribbon._refresh_appbar_state()
    doc_tab = ribbon._doc_tab_buttons.get(doc_name)
    check("ui3_save_real_clears_marker",
          not Gui.getDocument(doc_name).Modified
          and doc_tab is not None
          and doc_tab.text() == "UI3Doc",
          "modified=%r tab=%r"
          % (Gui.getDocument(doc_name).Modified,
             doc_tab.text() if doc_tab else None))

    # -- undo / redo run for real -----------------------------
    doc.openTransaction("ui3 gate undo")
    box.Length = 44
    doc.commitTransaction()
    doc.recompute()
    ribbon._refresh_appbar_state()
    wait(0.5)
    check("ui3_undo_enabled_redo_disabled",
          button("ModernChromeUndo").isEnabled()
          and not button("ModernChromeRedo").isEnabled(),
          "undo=%d redo=%d"
          % (doc.UndoCount, doc.RedoCount))
    button("ModernChromeUndo").click()
    wait(0.8)
    doc.recompute()
    ribbon._refresh_appbar_state()
    check("ui3_undo_real",
          abs(float(box.Length) - 33) < 0.001
          and button("ModernChromeRedo").isEnabled(),
          "length=%r" % (box.Length,))
    button("ModernChromeRedo").click()
    wait(0.8)
    doc.recompute()
    check("ui3_redo_real",
          abs(float(box.Length) - 44) < 0.001,
          "length=%r" % (box.Length,))

    # -- new document button and tab activation ---------------
    docs_before = set(App.listDocuments())
    button("ModernChromeNewDocument").click()
    wait(0.8)
    ribbon._refresh_appbar_state()
    wait(0.5)
    new_docs = [name for name in App.listDocuments()
                if name not in docs_before]
    check("ui3_new_document_real",
          len(new_docs) == 1
          and App.ActiveDocument is not None
          and App.ActiveDocument.Name == new_docs[0]
          and len(ribbon._doc_tab_buttons) == 2,
          "new=%r tabs=%r"
          % (new_docs, list(ribbon._doc_tab_buttons)))
    ribbon._doc_tab_buttons[doc_name].click()
    wait(0.8)
    ribbon._refresh_appbar_state()
    check("ui3_doc_tab_activates",
          App.ActiveDocument is not None
          and App.ActiveDocument.Name == doc_name
          and ribbon._doc_tab_buttons[doc_name].isChecked(),
          "active=%r" % (App.ActiveDocument.Name
                         if App.ActiveDocument else None,))

    # -- close through the save prompt ------------------------
    def close_with_answer(name, answer):
        def click_answer():
            prompt = None
            for candidate in mw.findChildren(
                    QtWidgets.QMessageBox,
                    "ModernChromeClosePrompt"):
                if candidate.isVisible():
                    prompt = candidate
            if prompt is not None:
                for btn in prompt.buttons():
                    if answer in btn.text():
                        btn.click()
                        return
        QtCore.QTimer.singleShot(700, click_answer)
        ribbon._doc_close_buttons[name].click()
        wait(0.8)
        ribbon._refresh_appbar_state()
        wait(0.5)

    # The redo left UI3Doc with unsaved changes.
    check("ui3_close_prompt_needed",
          Gui.getDocument(doc_name).Modified)
    close_with_answer(doc_name, "Cancel")
    check("ui3_close_cancel_keeps",
          doc_name in App.listDocuments()
          and doc_name in ribbon._doc_tab_buttons)
    close_with_answer(doc_name, "Discard")
    check("ui3_close_discard_closes",
          doc_name not in App.listDocuments()
          and doc_name not in ribbon._doc_tab_buttons,
          "docs=%r" % (list(App.listDocuments()),))

    # -- Settings reachable from the bar ----------------------
    settings_btn.click()
    wait(0.5)
    settings_menu = mw.findChild(
        QtWidgets.QMenu, "ModernStrip_SettingsMenu")
    check("ui3_settings_opens",
          settings_menu is not None
          and settings_menu.isVisible())
    if settings_menu is not None:
        settings_menu.hide()
    wait(0.3)

    # -- application bar OFF: UI-2 ribbon exactly -------------
    Chrome.set_appbar_enabled(False)
    wait(0.8)
    metrics_off = ribbon.layout_metrics()
    _rec.log("UI3_METRICS_OFF %r" % (metrics_off,))
    check("ui3_appbar_off_param",
          Chrome.appbar_enabled() is False)
    check("ui3_appbar_off_hidden",
          not appbar.isVisible()
          and not button("ModernChromeSave").isVisible())
    check("ui3_off_settings_cube_in_tab_row",
          settings_btn.isVisible() and cube.isVisible()
          and abs(y_of(settings_btn, ribbon)
                  - y_of(solid_tab, ribbon)) <= 2
          and abs(y_of(cube, ribbon)
                  - y_of(solid_tab, ribbon)) <= 2
          and x_of(solid_tab, ribbon) < x_of(cube, ribbon)
          < x_of(settings_btn, ribbon),
          "tab y=%d cube y=%d settings y=%d"
          % (y_of(solid_tab, ribbon), y_of(cube, ribbon),
             y_of(settings_btn, ribbon)))
    # Hands-on fix: Settings and the cube placeholder size
    # to their text in both placements, so the tab row
    # minimum no longer forces the layout past a laptop
    # window; off is the UI-2 ribbon with that fix applied.
    check("ui3_off_min_width_back",
          metrics_off["tab_row_min_width"]
          > metrics_on["tab_row_min_width"]
          and metrics_off["ribbon_min_width"] < 1174,
          "off tab_row_min=%d ribbon_min=%d on ribbon_min=%d"
          % (metrics_off["tab_row_min_width"],
             metrics_off["ribbon_min_width"],
             metrics_on["ribbon_min_width"]))
    check("ui3_off_ui2_ribbon_intact",
          ribbon.visible_compact == 4
          and ribbon._panel_info[0]["buttons"][0].width()
          == Chrome._Ribbon.LARGE_WIDTH
          and ribbon._panel_info[0]["caption"].text()
          == "Create ▾",
          "compact=%r" % (ribbon.visible_compact,))

    # -- bar back ON, then chrome OFF restores ----------------
    Chrome.set_appbar_enabled(True)
    wait(0.8)
    metrics_reon = ribbon.layout_metrics()
    _rec.log("UI3_METRICS_REON %r" % (metrics_reon,))
    check("ui3_appbar_reon",
          Chrome.appbar_enabled() is True
          and appbar.isVisible()
          and y_of(settings_btn, ribbon)
          < y_of(solid_tab, ribbon)
          and metrics_reon["ribbon_min_width"] < 1174,
          "ribbon_min=%d" % metrics_reon["ribbon_min_width"])
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui3_ribbon_hidden_off",
          not dock(Chrome.RIBBON_DOCK_OBJECT_NAME).isVisible()
          and not dock(
              Chrome.BROWSER_DOCK_OBJECT_NAME).isVisible())
    after = visibility()
    check("ui3_chrome_off_restores",
          all(after.get(k) == v for k, v in before.items()),
          ";".join("%s %s->%s" % (k, v, after.get(k))
                   for k, v in before.items()
                   if after.get(k) != v))
except Exception as exc:
    import traceback
    _rec.gate_error("gate_ui3", exc)
    traceback.print_exc()

_rec.end_gate("gate_ui3")
_rec.finish()
