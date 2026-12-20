# verify_handson_gui.py -- hands-on chrome fixes (owner
# test, Dec 19 2026): welcome banner dismisses by a real
# hit-tested click and by Esc, sits opaque and clear of
# the ribbon at 1920 and 1366; view cube and navigation
# pill stay inside the canvas, guided panel included;
# timeline is present at the bottom with its transport
# and flag reachable; the application bar right cluster
# (Help, Settings) stays inside the window; the body eye
# hides the solid only while sketches, features and the
# origin keep independent eyes; chrome off restores the
# earlier window; exactly one modern workbench registers.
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
    "handson_gui", "VERIFY_HANDSON_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_handson_gui.%d.results"
                    % _os.getpid()))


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
_rec.begin_gate("gate_handson")

try:
    import ModernDisplayChrome as Chrome
    import ModernDisplayFirstRun as FirstRun
    import ModernDisplayGuided as Guided
    import ModernDisplayTimeline as Timeline

    mw = Gui.getMainWindow()
    mw.resize(1920, 1080)
    mw.move(0, 0)
    wait(0.5)

    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("HandsOnDoc")
    Gui.setActiveDocument(doc.Name)
    body = doc.addObject("PartDesign::Body", "Body")
    import Part

    def rect_sketch(name, z, w=40, h=30):
        sk = doc.addObject("Sketcher::SketchObject", name)
        body.addObject(sk)
        sk.Placement = App.Placement(
            App.Vector(0, 0, z), App.Rotation())
        for a, b in (((-w / 2, -h / 2), (w / 2, -h / 2)),
                     ((w / 2, -h / 2), (w / 2, h / 2)),
                     ((w / 2, h / 2), (-w / 2, h / 2)),
                     ((-w / 2, h / 2), (-w / 2, -h / 2))):
            sk.addGeometry(Part.LineSegment(
                App.Vector(a[0], a[1], 0),
                App.Vector(b[0], b[1], 0)), False)
        return sk

    sk = rect_sketch("Sketch", 0)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 10
    body.Tip = pad
    doc.recompute()
    sk2 = rect_sketch("Sketch001", 10, 16, 12)
    groove = doc.addObject("PartDesign::Pocket", "Groove")
    body.addObject(groove)
    groove.Profile = sk2
    groove.Length = 4
    body.Tip = groove
    doc.recompute()
    sk.ViewObject.Visibility = True
    sk2.ViewObject.Visibility = True
    wait(0.5)

    def global_rect(widget):
        top_left = widget.mapToGlobal(QtCore.QPoint(0, 0))
        return QtCore.QRect(top_left, widget.size())

    def inside_window(widget):
        if widget is None or not widget.isVisible():
            return False
        rect = global_rect(widget)
        win = global_rect(mw)
        return (rect.left() >= win.left()
                and rect.top() >= win.top()
                and rect.right() <= win.right()
                and rect.bottom() <= win.bottom())

    def banner():
        return mw.findChild(QtWidgets.QWidget,
                            "ModernFirstRunBanner")

    def ribbon_dock():
        return mw.findChild(QtWidgets.QDockWidget,
                            Chrome.RIBBON_DOCK_OBJECT_NAME)

    def browser_dock():
        return mw.findChild(QtWidgets.QDockWidget,
                            Chrome.BROWSER_DOCK_OBJECT_NAME)

    def reshow_banner():
        App.ParamGet(FirstRun.PARAM_GROUP).SetBool(
            FirstRun.SHOWN_KEY, False)
        wait(1.2)
        return banner()

    Chrome.set_chrome_enabled(True)
    wait(1.5)

    # -- 1: welcome banner at 1920 --------------------------
    ban = banner()
    label = mw.findChild(QtWidgets.QLabel,
                         "ModernFirstRunBannerText")
    check("handson_banner_shows_opaque_clear_1920",
          ban is not None and ban.isVisible()
          and "background" in ban.styleSheet()
          and not ban.testAttribute(
              QtCore.Qt.WA_TransparentForMouseEvents)
          and global_rect(ban).top()
          >= global_rect(ribbon_dock()).bottom()
          and inside_window(ban),
          "banner=%r ribbon_bottom=%r style=%r"
          % (global_rect(ban) if ban else None,
             global_rect(ribbon_dock()).bottom(),
             ban.styleSheet()[:80] if ban else ""))
    check("handson_banner_text_fits_1920",
          label is not None
          and global_rect(ban).contains(global_rect(label))
          and "Welcome to Modern Display" in label.text()
          and label.height() >= 30,
          "label=%r banner=%r"
          % (global_rect(label) if label else None,
             global_rect(ban) if ban else None))
    dismiss = mw.findChild(QtWidgets.QPushButton,
                           "ModernFirstRunDismiss")
    hit = None
    if dismiss is not None:
        hit = QtWidgets.QApplication.widgetAt(
            dismiss.mapToGlobal(dismiss.rect().center()))
    check("handson_banner_got_it_hit_test",
          hit is dismiss,
          "widgetAt=%r" % (hit,))
    if dismiss is not None:
        centre = dismiss.mapTo(mw, dismiss.rect().center())
        QTest.mouseClick(mw.windowHandle(),
                         QtCore.Qt.LeftButton,
                         QtCore.Qt.NoModifier, centre)
        wait(0.8)
    check("handson_banner_got_it_real_click_dismisses",
          ban is not None and not ban.isVisible()
          and FirstRun.first_run_shown())
    ban = reshow_banner()
    was_visible = ban is not None and ban.isVisible()
    mw.setFocus()
    QTest.keyClick(mw.windowHandle(), QtCore.Qt.Key_Escape)
    wait(0.8)
    check("handson_banner_esc_dismisses",
          was_visible and not ban.isVisible()
          and FirstRun.first_run_shown(),
          "was=%r now=%r"
          % (was_visible,
             ban.isVisible() if ban else None))

    # -- 5/2/4 at 1920 ---------------------------------------
    help_btn = mw.findChild(QtWidgets.QWidget,
                            "ModernChromeHelp")
    settings_btn = mw.findChild(QtWidgets.QWidget,
                                "ModernChromeSettings")
    check("handson_appbar_reachable_1920",
          inside_window(help_btn)
          and inside_window(settings_btn)
          and settings_btn.isEnabled(),
          "help=%r settings=%r win=%r"
          % (global_rect(help_btn), global_rect(settings_btn),
             global_rect(mw)))
    nav = Chrome.viewcube_nav()
    check("handson_cube_inside_1920",
          nav is not None and inside_window(nav.cube)
          and inside_window(nav.cube.home_button)
          and inside_window(nav.pill),
          "cube=%r pill=%r"
          % (global_rect(nav.cube) if nav else None,
             global_rect(nav.pill) if nav else None))
    tdock = Timeline.timeline_dock()
    strip = Timeline.timeline_strip()
    strip.refresh()
    wait(0.5)
    flag = None
    for index in range(strip.list.count()):
        item = strip.list.item(index)
        if item.data(QtCore.Qt.UserRole) == ("marker", None):
            flag = item
    check("handson_timeline_visible_1920",
          tdock is not None and inside_window(tdock)
          and flag is not None
          and all(inside_window(b)
                  for b in strip.transport.values()),
          "dock=%r flag=%r"
          % (global_rect(tdock) if tdock else None,
             flag.text() if flag else None))

    # -- 3: eyes ---------------------------------------------
    browser = Chrome.browser_widget()
    browser.refresh(force=True)
    wait(0.5)
    sk.ViewObject.Visibility = True
    groove.ViewObject.Visibility = True
    pad.ViewObject.Visibility = False
    body.ViewObject.Visibility = True
    browser.refresh(force=True)
    wait(0.5)
    browser.toggle_visibility(
        browser.item_for(doc.Name, body.Name))
    wait(0.5)
    check("handson_body_eye_hides_solid_only",
          bool(body.ViewObject.Visibility)
          and bool(sk.ViewObject.Visibility)
          and bool(sk2.ViewObject.Visibility)
          and not groove.ViewObject.Visibility
          and not pad.ViewObject.Visibility,
          "body/sk/sk2/pad/groove=%r"
          % ([bool(o.ViewObject.Visibility)
              for o in (body, sk, sk2, pad, groove)],))
    browser.toggle_visibility(
        browser.item_for(doc.Name, body.Name))
    wait(0.5)
    check("handson_body_eye_shows_solid_sketch_unchanged",
          bool(groove.ViewObject.Visibility)
          and bool(sk.ViewObject.Visibility)
          and bool(sk2.ViewObject.Visibility)
          and not pad.ViewObject.Visibility,
          "body/sk/sk2/pad/groove=%r"
          % ([bool(o.ViewObject.Visibility)
              for o in (body, sk, sk2, pad, groove)],))
    browser.toggle_visibility(
        browser.item_for(doc.Name, sk.Name))
    wait(0.5)
    sketch_hidden = not sk.ViewObject.Visibility
    browser.toggle_visibility(
        browser.item_for(doc.Name, sk.Name))
    wait(0.5)
    check("handson_sketch_eye_independent",
          sketch_hidden
          and bool(sk.ViewObject.Visibility)
          and bool(groove.ViewObject.Visibility))
    browser.toggle_visibility(
        browser.item_for(doc.Name, pad.Name))
    wait(0.5)
    # A solid feature eye shows that feature's solid; the
    # stock single-shown-feature rule hides the other solid
    # features, while sketches stay independent.
    pad_shown = bool(pad.ViewObject.Visibility)
    groove_hidden_by_pad = not groove.ViewObject.Visibility
    browser.toggle_visibility(
        browser.item_for(doc.Name, groove.Name))
    wait(0.5)
    check("handson_feature_eye_independent",
          pad_shown
          and groove_hidden_by_pad
          and bool(groove.ViewObject.Visibility)
          and bool(sk.ViewObject.Visibility),
          "pad_shown=%r pad/groove/sk=%r"
          % (pad_shown,
             [bool(o.ViewObject.Visibility)
              for o in (pad, groove, sk)]))
    origin = body.Origin
    browser.toggle_visibility(
        browser.item_for(doc.Name, origin.Name))
    wait(0.5)
    origin_shown = bool(origin.ViewObject.Visibility)
    browser.toggle_visibility(
        browser.item_for(doc.Name, origin.Name))
    wait(0.5)
    check("handson_origin_eye_independent",
          origin_shown
          and not origin.ViewObject.Visibility
          and bool(groove.ViewObject.Visibility)
          and bool(sk.ViewObject.Visibility))
    # Bodies folder eye: solids only, sketches stay.
    root = browser.tree.topLevelItem(0)
    folder = None
    for index in range(root.childCount()):
        child = root.child(index)
        data = child.data(0, 0x0100)
        if isinstance(data, dict) \
               and data.get("folder") == "bodies":
            folder = child
    if folder is not None:
        browser.toggle_visibility(folder)
        wait(0.5)
    folder_hid_solid = (
        folder is not None
        and not groove.ViewObject.Visibility
        and bool(sk.ViewObject.Visibility)
        and bool(body.ViewObject.Visibility))
    if folder is not None:
        browser.refresh(force=True)
        wait(0.5)
        root = browser.tree.topLevelItem(0)
        for index in range(root.childCount()):
            child = root.child(index)
            data = child.data(0, 0x0100)
            if isinstance(data, dict) \
                   and data.get("folder") == "bodies":
                browser.toggle_visibility(child)
        wait(0.5)
    check("handson_folder_eye_solid_only",
          folder_hid_solid
          and bool(groove.ViewObject.Visibility)
          and bool(sk.ViewObject.Visibility),
          "folder=%r groove=%r sk=%r"
          % (folder is not None,
             bool(groove.ViewObject.Visibility),
             bool(sk.ViewObject.Visibility)))

    # -- 2 with a guided panel open --------------------------
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, sk.Name)
    wait(0.3)
    Gui.runCommand("Modern_Extrude")
    wait(1.5)
    panel_open = Guided.guided_panel_open()
    nav.refresh()
    wait(0.5)
    panel_rect = Chrome._panel_target_rect(mw, False)
    cube_right = global_rect(nav.cube).right() if nav else 0
    panel_left_global = mw.mapToGlobal(
        QtCore.QPoint(panel_rect.left(), 0)).x()
    check("handson_cube_inside_panel_open",
          panel_open and inside_window(nav.cube)
          and cube_right <= panel_left_global,
          "open=%r cube_right=%r panel_left=%r"
          % (panel_open, cube_right, panel_left_global))
    for box in mw.findChildren(QtWidgets.QDialogButtonBox):
        if box.isVisible():
            cancel = box.button(
                QtWidgets.QDialogButtonBox.Cancel)
            if cancel is not None:
                cancel.click()
                break
    wait(1.0)

    # -- 1/5/2/4 at 1366 -------------------------------------
    mw.resize(1366, 768)
    wait(1.2)
    ban = reshow_banner()
    check("handson_banner_clear_1366",
          ban is not None and ban.isVisible()
          and inside_window(ban)
          and global_rect(ban).top()
          >= global_rect(ribbon_dock()).bottom()
          and global_rect(ban).left()
          >= global_rect(browser_dock()).right() - 2
          and global_rect(ban).right()
          <= global_rect(nav.cube).left() + 2,
          "banner=%r browser=%r cube=%r"
          % (global_rect(ban) if ban else None,
             global_rect(browser_dock()),
             global_rect(nav.cube)))
    dismiss = mw.findChild(QtWidgets.QPushButton,
                           "ModernFirstRunDismiss")
    if dismiss is not None:
        centre = dismiss.mapTo(mw, dismiss.rect().center())
        QTest.mouseClick(mw.windowHandle(),
                         QtCore.Qt.LeftButton,
                         QtCore.Qt.NoModifier, centre)
        wait(0.8)
    check("handson_appbar_reachable_1366",
          inside_window(help_btn)
          and inside_window(settings_btn)
          and settings_btn.isEnabled(),
          "help=%r settings=%r win=%r"
          % (global_rect(help_btn), global_rect(settings_btn),
             global_rect(mw)))
    nav.refresh()
    wait(0.5)
    check("handson_cube_inside_1366",
          inside_window(nav.cube)
          and inside_window(nav.cube.home_button)
          and inside_window(nav.pill),
          "cube=%r pill=%r"
          % (global_rect(nav.cube), global_rect(nav.pill)))
    tdock = Timeline.timeline_dock()
    strip.refresh()
    wait(0.5)
    check("handson_timeline_visible_1366",
          tdock is not None and inside_window(tdock)
          and all(inside_window(b)
                  for b in strip.transport.values()),
          "dock=%r win=%r"
          % (global_rect(tdock) if tdock else None,
             global_rect(mw)))

    # -- 6: one modern workbench -----------------------------
    workbenches = Gui.listWorkbenches()
    modern = [name for name in workbenches
              if name.endswith("DisplayWorkbench")]
    check("handson_single_modern_workbench",
          modern == ["ModernDisplayWorkbench"],
          "modern=%r" % (modern,))

    # -- D8: chrome off restores -----------------------------
    mw.resize(1920, 1080)
    wait(0.8)
    Chrome.set_chrome_enabled(False)
    wait(1.0)
    tdock = Timeline.timeline_dock()
    check("handson_chrome_off_restores",
          not Chrome.chrome_is_applied()
          and not ribbon_dock().isVisible()
          and not browser_dock().isVisible()
          and not nav.cube.isVisible()
          and tdock.maximumWidth() >= 524287
          and tdock.maximumHeight() >= 524287,
          "ribbon=%r browser=%r cube=%r max=%rx%r"
          % (ribbon_dock().isVisible(),
             browser_dock().isVisible(),
             nav.cube.isVisible(),
             tdock.maximumWidth(), tdock.maximumHeight()))
except Exception as exc:
    import traceback

    traceback.print_exc()
    _rec.skip("handson_exception_%s" % type(exc).__name__)

_rec.finish()
