# verify_r13_gui.py -- R-13 settings home + first-run teaching.
# Fresh HOME (runner): the welcome banner must show on first
# activation, dismiss once, and stay gone; every switch lives
# in the one Settings home and flips its behaviour; S and D
# have separate switches; the palette empty state teaches;
# timeline rows show the user's Label in plain words.
import os as _os, sys as _sys, time
import FreeCAD as App
import FreeCADGui as Gui
import Part, Sketcher
from PySide import QtCore, QtWidgets
from PySide6.QtTest import QTest
_here = _os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path:
    _sys.path.insert(0, _here)
import gate_harness as _harness
_rec = _harness.GateRecorder(
    "r13_gui", "VERIFY_R13_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_r13_gui.%d.results" % _os.getpid()))
def check(n, c, e=""):
    return _rec.check(n, c, e)
poll = _harness.poll
def wait(s=1.0):
    end = time.time() + s
    while time.time() < end:
        Gui.updateGui(); QTest.qWait(50)

QtCore.QTimer.singleShot(300000, _rec.finish)
Gui.activateWorkbench("ModernDisplayWorkbench"); wait(1.2)
_harness.freeze_layout()
_rec.begin_gate("gate_r13")
try:
    import ModernDisplayCmd as F
    import ModernDisplayFirstRun as FR
    import ModernDisplayGuided as G
    import ModernDisplayPalette as Pal
    import ModernDisplayQuickBar as QB
    import ModernDisplayRegistry as R
    import ModernDisplayTaskStrip as TS
    import ModernDisplayTimeline as T
    mw = Gui.getMainWindow()

    def find(cls, name):
        return mw.findChild(cls, name)

    def open_settings():
        menu = find(QtWidgets.QMenu, "ModernStrip_SettingsMenu")
        if menu is not None and menu.isVisible():
            return menu
        button = find(QtWidgets.QPushButton, "ModernStrip_Settings")
        QTest.mouseClick(button, QtCore.Qt.LeftButton)
        wait(0.5)
        return find(QtWidgets.QMenu, "ModernStrip_SettingsMenu")

    def click_setting(object_name):
        menu = open_settings()
        toggle = find(QtWidgets.QPushButton, object_name)
        if toggle is None:
            return False
        scroll = find(QtWidgets.QScrollArea,
                      "ModernStrip_SettingsScroll")
        if scroll is not None:
            scroll.ensureWidgetVisible(toggle)
            wait(0.3)
        QTest.mouseClick(toggle, QtCore.Qt.LeftButton)
        wait(0.5)
        if menu is not None:
            menu.hide()
        wait(0.3)
        return True

    def press(key):
        target = QtWidgets.QApplication.focusWidget() or mw
        QTest.keyClick(target, key)
        wait(0.4)

    # -- registry / lint -------------------------------------------
    check("r13_registry_coverage_clean",
          R.coverage_errors() == []
          and len(R.settings_toggles()) == len(R.TOGGLES),
          "errors=%r" % (R.coverage_errors(),))
    import lint_modern_display as L
    src_root = _os.path.dirname(_here)
    sources = {}
    for fn in _os.listdir(src_root):
        if fn.endswith(".py"):
            with open(_os.path.join(src_root, fn),
                      encoding="utf-8") as fh:
                sources[fn] = fh.read()
    check("r13_lint_user_strings_clean",
          L.user_string_issues(sources) == [],
          "%r" % (L.user_string_issues(sources)[:3],))

    # -- first-run banner: shows once, teaches, dismisses ----------
    banner = find(QtWidgets.QWidget, "ModernFirstRunBanner")
    banner_text = find(QtWidgets.QLabel, "ModernFirstRunBannerText")
    check("r13_first_run_banner_shows",
          banner is not None and banner.isVisible()
          and not FR.first_run_shown(),
          "banner=%r shown=%r" % (banner, FR.first_run_shown()))
    check("r13_banner_teaches_keys_and_settings",
          banner_text is not None
          and "S opens" in banner_text.text()
          and "D raises" in banner_text.text()
          and "Ctrl+K" in banner_text.text()
          and "Settings" in banner_text.text(),
          banner_text.text()[:160] if banner_text else "")
    dismiss = find(QtWidgets.QPushButton, "ModernFirstRunDismiss")
    QTest.mouseClick(dismiss, QtCore.Qt.LeftButton); wait(0.6)
    check("r13_banner_dismiss_persists",
          not banner.isVisible() and FR.first_run_shown()
          and not FR.should_show_banner())
    Gui.activateWorkbench("PartDesignWorkbench"); wait(0.8)
    Gui.activateWorkbench("ModernDisplayWorkbench"); wait(0.8)
    check("r13_banner_stays_gone_on_reactivate",
          not banner.isVisible())

    # -- settings home: every toggle, grouped, plain summary -------
    menu = open_settings()
    missing = [t["id"] for t in R.TOGGLES
               if find(QtWidgets.QPushButton,
                       t["object_name"]) is None]
    check("r13_settings_home_all_toggles",
          menu is not None and menu.isVisible() and not missing,
          "missing=%r" % (missing,))
    group_labels = [find(QtWidgets.QLabel,
                         "ModernStrip_SettingsGroup_"
                         + g.replace(" ", "_"))
                    for g, _ts in R.settings_groups()]
    check("r13_settings_home_grouped",
          all(g is not None for g in group_labels),
          "groups=%r" % ([g for g, _ in R.settings_groups()],))
    summary = find(QtWidgets.QLabel, "ModernStrip_SettingsSummary")
    check("r13_settings_summary_plain",
          summary is not None
          and "Every Modern Display switch lives here"
          in summary.text(),
          summary.text() if summary else "")
    if menu is not None:
        menu.hide()
    wait(0.3)

    # menu carries Settings + key map, not the old lone toggle
    menu_texts = []
    for m in mw.findChildren(QtWidgets.QMenu):
        if m.title() == "Modern Display":
            menu_texts = [a.text() for a in m.actions()]
    check("r13_menu_settings_and_keymap",
          "Modern Display settings" in menu_texts
          and "Key map and setup summary" in menu_texts
          and not any("Selection-driven" in t
                      for t in menu_texts),
          "menu=%r" % (menu_texts,))

    # -- key map re-openable from Settings --------------------------
    menu = open_settings()
    key_map_btn = find(QtWidgets.QPushButton, "ModernStrip_KeyMap")
    QTest.mouseClick(key_map_btn, QtCore.Qt.LeftButton); wait(0.8)
    dlg = FR.key_map_dialog()
    table = dlg.findChild(QtWidgets.QTableWidget,
                          "ModernKeyMapTable") if dlg else None
    keys = [table.item(r, 0).text()
            for r in range(table.rowCount())] if table else []
    setup = dlg.findChild(QtWidgets.QLabel,
                          "ModernKeyMapSummary") if dlg else None
    check("r13_keymap_reopenable_from_settings",
          dlg is not None and dlg.isVisible()
          and "S" in keys and "D" in keys and "Ctrl+K" in keys
          and setup is not None
          and "Settings" in setup.text()
          and "timeline" in setup.text(),
          "keys=%r" % (keys,))
    teach = dlg.findChild(QtWidgets.QCheckBox,
                          "ModernKeyMapTeachingCheck") if dlg else None
    def click_check(box):
        QTest.mouseClick(box, QtCore.Qt.LeftButton,
                         QtCore.Qt.NoModifier,
                         QtCore.QPoint(8, box.height() // 2))
        wait(0.4)
    if teach is not None and teach.isChecked():
        click_check(teach)
    off_ok = not FR.teaching_enabled()
    if teach is not None and not teach.isChecked():
        click_check(teach)
    check("r13_keymap_teaching_checkbox_flips",
          off_ok and FR.teaching_enabled())
    if dlg is not None:
        dlg.close(); wait(0.4)
    # and from the menu command
    Gui.runCommand("ModernDisplay_KeyMap"); wait(0.8)
    check("r13_keymap_reopenable_from_menu",
          dlg is not None and dlg.isVisible())
    if dlg is not None:
        dlg.close(); wait(0.4)

    # -- document for behaviour flips -------------------------------
    doc = App.newDocument("R13")
    body = doc.addObject("PartDesign::Body", "Body")
    planes = {o.Role: o for o in body.Origin.OriginFeatures}
    sk = G.create_sketch(doc, body, (planes["XY_Plane"], ""))
    ids = []
    for a, b in (((-10, -10), (10, -10)), ((10, -10), (10, 10)),
                 ((10, 10), (-10, 10)), ((-10, 10), (-10, -10))):
        ids.append(sk.addGeometry(
            Part.LineSegment(App.Vector(a[0], a[1], 0),
                             App.Vector(b[0], b[1], 0)), False))
    for i in range(4):
        sk.addConstraint(Sketcher.Constraint(
            "Coincident", ids[i], 2, ids[(i + 1) % 4], 1))
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 10.0
    body.Tip = pad
    doc.recompute(); wait(0.6)
    Gui.activateWorkbench("ModernDisplayWorkbench"); wait(0.8)

    # -- selection switching switch flips behaviour -----------------
    click_setting("ModernStrip_SelectionSwitching")
    check("r13_selection_switching_off_in_settings",
          not F.selection_switching_enabled())
    Gui.Selection.clearSelection(); wait(0.3)
    Gui.Selection.addSelection(sk); wait(1.0)
    check("r13_selection_switching_off_no_switch",
          F._active_workbench_name() == "ModernDisplayWorkbench",
          "wb=%r" % F._active_workbench_name())
    click_setting("ModernStrip_SelectionSwitching")
    check("r13_selection_switching_on_in_settings",
          F.selection_switching_enabled())
    Gui.Selection.clearSelection(); wait(0.3)
    Gui.Selection.addSelection(sk)
    check("r13_selection_switching_on_switches",
          poll(lambda: F._active_workbench_name()
               == "SketcherWorkbench", timeout=5.0),
          "wb=%r" % F._active_workbench_name())
    Gui.activateWorkbench("ModernDisplayWorkbench"); wait(0.8)
    # Park selection switching off for the rest of the gate so
    # selection changes below cannot switch workbenches.
    F.set_selection_switching(False)

    # -- status readout switch flips behaviour ----------------------
    label = mw.statusBar().findChild(QtWidgets.QLabel,
                                     "rightSideLabel")
    Gui.Selection.clearSelection(); wait(0.3)
    Gui.Selection.addSelection(body)
    check("r13_status_readout_shows_selection",
          poll(lambda: label is not None
               and body.Label in label.text(), timeout=5.0),
          "label=%r" % (label.text() if label else None,))
    click_setting("ModernStrip_StatusReadout")
    check("r13_status_readout_off_in_settings",
          not F.status_readout_enabled()
          and body.Label not in label.text(),
          "label=%r" % label.text())
    Gui.Selection.clearSelection(); wait(0.3)
    Gui.Selection.addSelection(sk); wait(0.9)
    check("r13_status_readout_off_stays_silent",
          sk.Label not in label.text(), "label=%r" % label.text())
    click_setting("ModernStrip_StatusReadout")
    Gui.Selection.clearSelection(); wait(0.3)
    Gui.Selection.addSelection(body)
    check("r13_status_readout_on_restores",
          F.status_readout_enabled()
          and poll(lambda: body.Label in label.text(),
                   timeout=5.0),
          "label=%r" % label.text())

    # -- S/D split ----------------------------------------------------
    # Guided panel open gives D something to confirm.
    Gui.Selection.clearSelection(); wait(0.3)
    Gui.runCommand("Modern_Extrude"); wait(1.4)
    panel = G._active_panel
    check("r13_panel_open_for_d", panel is not None)
    click_setting("ModernStrip_QuickBar")
    check("r13_s_off_in_settings", not QB.quick_bar_enabled()
          and QB.confirm_key_enabled())
    mw.setFocus(); wait(0.3)
    press(QtCore.Qt.Key_S)
    check("r13_s_off_does_nothing", not QB.quick_bar_visible())
    press(QtCore.Qt.Key_D)
    check("r13_d_works_with_s_off",
          poll(lambda: QB.confirmation_visible(), timeout=5.0))
    press(QtCore.Qt.Key_Escape)
    check("r13_esc_dismisses_check",
          not QB.confirmation_visible())
    click_setting("ModernStrip_QuickBar")
    click_setting("ModernStrip_ConfirmKey")
    check("r13_d_off_in_settings", QB.quick_bar_enabled()
          and not QB.confirm_key_enabled())
    mw.setFocus(); wait(0.3)
    press(QtCore.Qt.Key_D)
    check("r13_d_off_does_nothing",
          not QB.confirmation_visible())
    press(QtCore.Qt.Key_S)
    check("r13_s_works_with_d_off",
          poll(lambda: QB.quick_bar_visible(), timeout=5.0))
    press(QtCore.Qt.Key_Escape)
    click_setting("ModernStrip_ConfirmKey")
    check("r13_sd_both_restored",
          QB.quick_bar_enabled() and QB.confirm_key_enabled())
    Gui.Control.closeDialog(); wait(1.0)

    # -- palette empty-state teaching --------------------------------
    pal_dlg = Pal.open_palette(); wait(0.8)
    check("r13_palette_empty_state_teaches",
          pal_dlg is not None and pal_dlg.isVisible()
          and pal_dlg._list.count() > 0
          and "Start typing" in pal_dlg._hint.text()
          and "S-key" in pal_dlg._hint.text(),
          "rows=%r hint=%r" % (
              pal_dlg._list.count() if pal_dlg else None,
              pal_dlg._hint.text()[:120] if pal_dlg else ""))
    starters = [e["name"] for e in Pal.starter_entries()]
    check("r13_palette_starters_from_registry",
          starters == list(R.quickbar_defaults("feature"))
          [:len(starters)] and len(starters) > 0,
          "starters=%r" % (starters,))
    pal_dlg._edit.setText("fillet"); wait(0.6)
    rows = [pal_dlg._list.item(i).text()
            for i in range(pal_dlg._list.count())]
    check("r13_palette_search_still_works",
          any("Fillet" in r for r in rows), "rows=%r" % (rows[:4],))
    pal_dlg.close(); wait(0.4)

    # -- timeline Label + plain words --------------------------------
    pad.Label = "My block"
    T.ensure_timeline_dock(); wait(0.8)
    strip = T._STRIP
    def _rows():
        return [strip.list.item(i).text()
                for i in range(strip.list.count())]
    check("r13_timeline_shows_label_plain",
          poll(lambda: any("My block" in r and "current" in r
                           for r in _rows()), timeout=5.0)
          and not any("TIP" in r or "pending" in r
                      for r in _rows()),
          "rows=%r" % (_rows(),))

    # -- teaching switch governs the banner --------------------------
    App.ParamGet(R.PARAM_GROUP).SetBool("FirstRunShown", False)
    App.saveParameter(); wait(0.8)
    check("r13_banner_returns_when_unshown",
          poll(lambda: banner.isVisible(), timeout=5.0))
    click_setting("ModernStrip_FirstRunTeaching")
    check("r13_teaching_off_hides_banner",
          not FR.teaching_enabled()
          and poll(lambda: not banner.isVisible(), timeout=5.0))
    click_setting("ModernStrip_FirstRunTeaching")
    check("r13_teaching_on_restores_banner",
          FR.teaching_enabled()
          and poll(lambda: banner.isVisible(), timeout=5.0))
    QTest.mouseClick(dismiss, QtCore.Qt.LeftButton); wait(0.6)
    check("r13_banner_final_dismiss",
          not banner.isVisible() and FR.first_run_shown())
    F.set_selection_switching(True)
except Exception as exc:
    import traceback; traceback.print_exc()
    check("r13_gate_exception", False, repr(exc))
_rec.end_gate("gate_r13")
_rec.finish()
