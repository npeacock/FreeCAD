# verify_ui2_gui.py -- UI-2 ribbon sizing and panel collapse.
# Sizing switch default ON (chrome switch still default OFF,
# window untouched while chrome is off); chrome on at 1920:
# first tool in each Solid panel large, rest compact, panel
# name + chevron opens the full panel list in order, vertical
# rules between panels, all panels visible, no sideways
# scroll, no tool unreachable; at 1366 the same with fewer
# compact tools (measured collapse); Mesh tab also fits at
# 1366; sizing OFF is the UI-1 ribbon exactly (first four
# text buttons, chevron overflow menu, plain caption,
# scrolling row); sizing back ON; chrome OFF restores.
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
    "ui2_gui", "VERIFY_UI2_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_ui2_gui.%d.results" % _os.getpid()))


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
_rec.begin_gate("gate_ui2")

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

    def panels_visible(ribbon):
        # Every panel fully inside the ribbon widget width.
        out = []
        for info in ribbon._panel_info:
            widget = info["widget"]
            left = widget.mapTo(ribbon.widget,
                                QtCore.QPoint(0, 0)).x()
            out.append(widget.isVisible() and left >= 0
                       and left + widget.width()
                       <= ribbon.widget.width())
        return out

    def no_unreachable(ribbon, tab):
        ok = True
        detail = []
        for (panel_name, tools), info in zip(
                Chrome.ribbon_panels(tab), ribbon._panel_info):
            labels = [t[0] for t in tools]
            reachable = set(info["visible_labels"]) | set(
                info["dropdown_labels"])
            if reachable != set(labels):
                ok = False
                detail.append(panel_name)
        return ok, ",".join(detail)

    # -- defaults: sizing ON, chrome OFF, window untouched --
    check("ui2_sizing_default_on",
          Chrome.ribbon_sizing_enabled() is True)
    toggle = R.toggle("modern_chrome_sizing")
    check("ui2_toggle_registered",
          toggle is not None and toggle["default"] is True
          and toggle["label"] == "Ribbon tool sizing"
          and toggle["object_name"]
          == "ModernStrip_RibbonSizing"
          and toggle["strip_setting"] is True)
    check("ui2_chrome_default_off",
          Chrome.chrome_enabled() is False
          and R.toggle("modern_chrome")["default"] is False)
    check("ui2_no_chrome_docks_off",
          dock(Chrome.RIBBON_DOCK_OBJECT_NAME) is None
          and dock(Chrome.BROWSER_DOCK_OBJECT_NAME) is None)
    check("ui2_ensure_noop_off",
          Chrome.ensure_chrome() is False
          and dock(Chrome.RIBBON_DOCK_OBJECT_NAME) is None)

    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("UI2Doc")
    Gui.setActiveDocument(doc.Name)
    body = doc.addObject("PartDesign::Body", "Body")
    box = doc.addObject("PartDesign::AdditiveBox", "Box")
    body.addObject(box)
    box.Length = 20
    box.Width = 20
    box.Height = 20
    body.Tip = box
    doc.recompute()
    wait(0.5)
    mw.resize(1920, 1080)
    wait(0.5)
    before = visibility()

    # -- chrome ON at 1920 -----------------------------------
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    ribbon = Chrome.ribbon_widget()
    metrics_1920 = ribbon.layout_metrics()
    _rec.log("UI2_METRICS_1920 %r" % (metrics_1920,))
    check("ui2_chrome_on_applied",
          Chrome.chrome_is_applied() is True
          and dock(Chrome.RIBBON_DOCK_OBJECT_NAME).isVisible())
    check("ui2_window_1920", mw.width() == 1920,
          "mw=%dx%d ribbon=%d"
          % (mw.width(), mw.height(), ribbon.widget.width()))
    solid = Chrome.ribbon_panels("Solid")
    check("ui2_solid_panels_order",
          [info["name"] for info in ribbon._panel_info]
          == [name for name, _t in solid],
          ",".join(info["name"]
                   for info in ribbon._panel_info))
    first = ribbon._panel_info[0]["buttons"][0]
    check("ui2_large_first_tool",
          first.width() == Chrome._Ribbon.LARGE_WIDTH
          and first.height() == Chrome._Ribbon.LARGE_HEIGHT
          and first.iconSize().width()
          == Chrome._Ribbon.LARGE_ICON
          and first.text() == "New\nComponent",
          "%dx%d icon=%d text=%r"
          % (first.width(), first.height(),
             first.iconSize().width(), first.text()))
    compact_buttons = ribbon._panel_info[0]["buttons"][1:]
    check("ui2_compact_rest",
          len(compact_buttons) >= 2
          and all(b.width() == Chrome._Ribbon.COMPACT_WIDTH
                  and b.height()
                  == Chrome._Ribbon.COMPACT_HEIGHT
                  and b.width() < first.width()
                  for b in compact_buttons),
          "%r" % ([(b.width(), b.height())
                   for b in compact_buttons],))
    check("ui2_large_each_panel",
          all(info["buttons"]
              and info["buttons"][0].width()
              == Chrome._Ribbon.LARGE_WIDTH
              and info["buttons"][0].height()
              == Chrome._Ribbon.LARGE_HEIGHT
              for info in ribbon._panel_info))
    check("ui2_panel_caption_chevron",
          all(info["caption"].text()
              == info["name"] + " ▾"
              for info in ribbon._panel_info),
          ",".join(info["caption"].text()
                   for info in ribbon._panel_info))
    create_tools = [t[0] for t in dict(solid)["Create"]]
    check("ui2_dropdown_full_list_create",
          ribbon._panel_info[0]["dropdown_labels"]
          == create_tools
          and [a.text() for a in
               ribbon._panel_info[0]["dropdown_actions"]]
          == create_tools)
    check("ui2_dropdown_full_list_all_panels",
          all(info["dropdown_labels"]
              == [t[0] for t in tools]
              for (_n, tools), info
              in zip(solid, ribbon._panel_info)))
    rib = [a for a in ribbon._panel_info[0]["dropdown_actions"]
           if a.text() == "Rib"][0]
    check("ui2_dropdown_disabled_reason",
          not rib.isEnabled()
          and "Not available yet" in rib.toolTip())
    ribbon._panel_info[0]["caption"].click()
    wait(0.5)
    check("ui2_caption_opens_dropdown",
          ribbon._panel_info[0]["menu"].isVisible())
    ribbon._panel_info[0]["menu"].hide()
    wait(0.3)
    compact_1920 = ribbon.visible_compact
    check("ui2_visible_pinned_order",
          all(info["visible_labels"]
              == [t[0] for t in tools][:1 + compact_1920]
              for (_n, tools), info
              in zip(solid, ribbon._panel_info)),
          "compact=%r" % (compact_1920,))
    ok, detail = no_unreachable(ribbon, "Solid")
    check("ui2_no_tool_unreachable_1920", ok, detail)
    check("ui2_all_panels_visible_1920",
          all(panels_visible(ribbon)),
          "widths=%r ribbon=%d"
          % (metrics_1920["panel_widths"],
             ribbon.widget.width()))
    scroll = mw.findChild(QtWidgets.QScrollArea,
                          "ModernChromeRibbonScroll")
    check("ui2_no_hscroll_1920",
          scroll.horizontalScrollBar().maximum() == 0
          and not scroll.horizontalScrollBar().isVisible()
          and scroll.horizontalScrollBarPolicy()
          == QtCore.Qt.ScrollBarAlwaysOff,
          "max=%d" % scroll.horizontalScrollBar().maximum())
    check("ui2_vertical_rules",
          len(ribbon._rule_widgets) == len(solid) - 1
          and all(rule.isVisible()
                  and rule.frameShape()
                  == QtWidgets.QFrame.VLine
                  for rule in ribbon._rule_widgets),
          "rules=%d" % len(ribbon._rule_widgets))
    check("ui2_compact_count_1920", compact_1920 == 4,
          "compact=%r available=%d row=%r"
          % (compact_1920, metrics_1920["available_width"],
             metrics_1920["row_width"]))

    # Dropdown action runs the registered command (Fillet).
    modify = [info for info in ribbon._panel_info
              if info["name"] == "Modify"][0]
    fillet_action = [a for a in modify["dropdown_actions"]
                     if a.text() == "Fillet"][0]
    fillet_action.trigger()
    wait(1.0)
    check("ui2_dropdown_runs_command",
          bool(Gui.Control.activeDialog()))
    if bool(Gui.Control.activeDialog()):
        Gui.Control.closeDialog()
        wait(0.5)

    # -- narrow window: measured collapse --------------------
    mw.resize(1366, 768)
    wait(1.0)
    metrics_1366 = ribbon.layout_metrics()
    _rec.log("UI2_METRICS_1366 %r" % (metrics_1366,))
    compact_1366 = ribbon.visible_compact
    check("ui2_window_1366", mw.width() == 1366,
          "mw=%dx%d ribbon=%d"
          % (mw.width(), mw.height(), ribbon.widget.width()))
    check("ui2_all_panels_visible_1366",
          all(panels_visible(ribbon)),
          "widths=%r ribbon=%d"
          % (metrics_1366["panel_widths"],
             ribbon.widget.width()))
    check("ui2_no_hscroll_1366",
          scroll.horizontalScrollBar().maximum() == 0
          and not scroll.horizontalScrollBar().isVisible(),
          "max=%d" % scroll.horizontalScrollBar().maximum())
    ok, detail = no_unreachable(ribbon, "Solid")
    check("ui2_no_tool_unreachable_1366", ok, detail)
    check("ui2_compact_count_1366",
          compact_1366 == 2 and compact_1366 < compact_1920,
          "compact=%r available=%d row=%r"
          % (compact_1366, metrics_1366["available_width"],
             metrics_1366["row_width"]))
    check("ui2_large_still_large_1366",
          all(info["buttons"]
              and info["buttons"][0].width()
              == Chrome._Ribbon.LARGE_WIDTH
              for info in ribbon._panel_info))

    # Widest tab (Mesh, ten panels) also fits at 1366.
    ribbon.show_tab("Mesh")
    wait(0.8)
    _rec.log("UI2_METRICS_MESH_1366 %r"
             % (ribbon.layout_metrics(),))
    ok, detail = no_unreachable(ribbon, "Mesh")
    check("ui2_mesh_tab_fits_1366",
          all(panels_visible(ribbon))
          and scroll.horizontalScrollBar().maximum() == 0
          and ok,
          "compact=%r %s" % (ribbon.visible_compact, detail))
    ribbon.show_tab("Solid")
    wait(0.5)

    # -- sizing OFF: UI-1 ribbon exactly ---------------------
    mw.resize(1920, 1080)
    wait(0.8)
    Chrome.set_ribbon_sizing_enabled(False)
    wait(0.8)
    check("ui2_sizing_off_param",
          Chrome.ribbon_sizing_enabled() is False)
    create_info = ribbon._panel_info[0]
    check("ui2_off_first_four_text",
          create_info["visible_labels"] == create_tools[:4]
          and all(isinstance(b, QtWidgets.QPushButton)
                  and not isinstance(b, QtWidgets.QToolButton)
                  and b.text() == label
                  for b, label in zip(
                      create_info["buttons"],
                      create_tools[:4])),
          "%r" % (create_info["visible_labels"],))
    check("ui2_off_overflow_menu",
          create_info["dropdown_labels"] == create_tools[4:]
          and create_info["more"] is not None
          and create_info["more"].text() == "▾")
    check("ui2_off_caption_plain",
          isinstance(create_info["caption"],
                     QtWidgets.QLabel)
          and create_info["caption"].text() == "Create")
    check("ui2_off_scroll_as_needed",
          scroll.horizontalScrollBarPolicy()
          == QtCore.Qt.ScrollBarAsNeeded)
    check("ui2_off_no_rules", ribbon._rule_widgets == [])
    check("ui2_off_dropdown_not_full",
          create_info["dropdown_labels"] != create_tools
          and "Rib" in create_info["dropdown_labels"]
          and "New Component"
          not in create_info["dropdown_labels"])

    # -- sizing back ON, then chrome OFF restores ------------
    Chrome.set_ribbon_sizing_enabled(True)
    wait(0.8)
    check("ui2_sizing_reon",
          Chrome.ribbon_sizing_enabled() is True
          and ribbon._panel_info[0]["buttons"][0].width()
          == Chrome._Ribbon.LARGE_WIDTH
          and ribbon._panel_info[0]["caption"].text()
          == "Create ▾")
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui2_ribbon_hidden_off",
          not dock(Chrome.RIBBON_DOCK_OBJECT_NAME).isVisible()
          and not dock(
              Chrome.BROWSER_DOCK_OBJECT_NAME).isVisible())
    after = visibility()
    check("ui2_chrome_off_restores",
          all(after.get(k) == v for k, v in before.items()),
          ";".join("%s %s->%s" % (k, v, after.get(k))
                   for k, v in before.items()
                   if after.get(k) != v))
except Exception as exc:
    import traceback
    _rec.gate_error("gate_ui2", exc)
    traceback.print_exc()

_rec.end_gate("gate_ui2")
_rec.finish()
