# verify_r18_gui.py -- R-18 file splits, slices 1-2.
# Slice 1: the preference-pack / addon-defaults cluster moved
# from ModernDisplayCmd.py to ModernDisplayPacks.py behind a
# re-export shim.  Slice 2: the delete guard + Settings toggle
# accessors (plus the three helpers both clusters share) moved
# to ModernDisplayDeleteGuard.py behind the same shim, with the
# guard's rebound state delegated live instead of copied.  This
# gate pins the split contract for both: every old
# ModernDisplayCmd.<name> path resolves to the same object as
# the new home's <name> (identity, not a copy), the moved
# definitions live in the new module only, neither new module
# imports Cmd (shim direction Cmd -> Packs / DeleteGuard, no
# cycle in either fresh-interpreter import order), the command
# classes and selection logic stayed in Cmd, a pack
# apply/revert round-trip on this throwaway HOME restores the
# exact pre-apply parameter state, and a delete-guard toggle
# flipped through the old Cmd path reads back through the new
# DeleteGuard path (and restores).
import ast as _ast
import os as _os
import subprocess as _subprocess
import sys as _sys
import tempfile as _tempfile
import time

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore
from PySide6.QtTest import QTest

_here = _os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path:
    _sys.path.insert(0, _here)
import gate_harness as _harness

_rec = _harness.GateRecorder(
    "r18_gui", "VERIFY_R18_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_r18_gui.%d.results" % _os.getpid()))


def check(name, cond, extra=""):
    return _rec.check(name, cond, extra)


poll = _harness.poll


def wait(seconds=0.8):
    end = time.time() + seconds
    while time.time() < end:
        Gui.updateGui()
        QTest.qWait(50)


QtCore.QTimer.singleShot(300000, _rec.finish)
Gui.activateWorkbench("ModernDisplayWorkbench")
wait(1.2)
_harness.freeze_layout()
_rec.begin_gate("gate_r18")

# Every name the R-18 slice moved (46 functions + 12 constants).
MOVED = """PACK_NAME NORMAL_SELECTION GREEDY_SELECTION PACK_PARAMS
ALTERNATIVE_NAV RIBBON_LAYOUT_NAME RIBBON_DATA_DIRNAME
RIBBON_STRUCTURE_NAME PIEMENU_PRESET_NAME SEARCHBAR_DEFAULTS_NAME
PIEMENU_BACKUP_NAME SEARCHBAR_BACKUP_NAME _addon_dir pack_cfg_path
_backup_path _group _get _set _remove _has _selection_style
_set_selection_style _parse_cfg _coerce ribbon_layout_path
_ribbon_data_dir _ribbon_structure_path _ribbon_addon_dir
ribbon_available _load_live_structure _merge_layout _unmerge_layout
_live_ribbon _rebuild_live_ribbon _remove_stale_ribbon_panels
_sync_live_ribbon apply_ribbon_layout revert_ribbon_layout apply_pack
apply_alternative_nav revert_to_stock read_back piemenu_preset_path
_piemenu_addon_dir piemenu_available _piemenu_backup_path _param_has
apply_piemenu_presets revert_piemenu_presets searchbar_defaults_path
_searchbar_addon_dir searchbar_available _searchbar_backup_path
searchbar_cache_path searchbar_cache_exists warm_searchbar_cache
apply_searchbar_defaults revert_searchbar_defaults""".split()

# Every name R-18 slice 2 moved (45 functions + 1 class + 4
# state names, including the three shared helpers).
MOVED_S2 = """_moderndisplay_param_group _active_workbench_name
_visible_refusal _DELETE_GUARD_OBSERVER _DELETE_DIALOG
_DELETE_GUARD_RECORDS _DELETE_GUARD_PENDING _doc_is_live
delete_guard_enabled set_delete_guard
tree_double_click_guided_edit_enabled
set_tree_double_click_guided_edit versions_enabled
set_versions_panel macros_enabled set_macros_panel
quick_bar_enabled form_tools_enabled assembly_tools_enabled
set_assembly_tools guided_joint_panel_enabled
set_guided_joint_panel assembly_status_banner_enabled
set_assembly_status_banner
assembly_interference_on_solve_enabled
set_assembly_interference_on_solve set_form_tools set_quick_bar
shell_table_validation_enabled set_shell_table_validation
confirm_key_enabled set_confirm_key _body_name_of
_is_external_dependent _joint_like_kind _joint_like_targets
find_delete_dependents delete_guard_should_show
_delete_guard_panel_active _delete_guard_dialog_open
_scrub_deleted_from_rollback _hide_stale_shapes
_restore_hidden _make_delete_warning_dialog
_DeleteGuardObserver _delete_guard_handle_all
_delete_guard_handle_record _on_delete_dialog_closed
install_delete_guard delete_guard_installed""".split()



def _top_level_defs(path):
    with open(path, encoding="utf-8") as fh:
        tree = _ast.parse(fh.read(), path)
    names = []
    for node in tree.body:
        if isinstance(node, (_ast.FunctionDef, _ast.ClassDef)):
            names.append(node.name)
        elif isinstance(node, _ast.Assign):
            for target in node.targets:
                if isinstance(target, _ast.Name):
                    names.append(target.id)
    return names


def _fresh_import_order(first, second):
    """Fresh FreeCADCmd interpreter: import ``first``, report
    whether ``second`` was pulled in, then import ``second`` and
    report shim identity.  Returns (ok, detail)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18_SECOND_LOADED', %r in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayCmd as Cmd\n"
        "import ModernDisplayPacks as Packs\n"
        "print('R18_IDENTITY', Cmd.apply_pack is Packs.apply_pack"
        " and Cmd.PACK_PARAMS is Packs.PACK_PARAMS"
        " and Cmd.apply_pack.__module__ == 'ModernDisplayPacks')\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    # FreeCADCmd takes a script file; "-c" drops into its console.
    script = _os.path.join(home, "r18_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18_SECOND_LOADED True" in out
    identity = "R18_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded), (
        "rc=%s second_loaded=%s identity=%s tail=%s"
        % (proc.returncode, second_loaded, identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s2(first, second):
    """Slice-2 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity plus live rebound-state delegation."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S2_SECOND_LOADED', %r in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayCmd as Cmd\n"
        "import ModernDisplayDeleteGuard as DG\n"
        "DG._DELETE_DIALOG = object()\n"
        "print('R18S2_IDENTITY',"
        " Cmd.install_delete_guard is DG.install_delete_guard"
        " and Cmd._DELETE_GUARD_RECORDS is DG._DELETE_GUARD_RECORDS"
        " and Cmd._DELETE_DIALOG is DG._DELETE_DIALOG"
        " and Cmd.install_delete_guard.__module__"
        " == 'ModernDisplayDeleteGuard')\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s2-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s2_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S2_SECOND_LOADED True" in out
    identity = "R18S2_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded), (
        "rc=%s second_loaded=%s identity=%s tail=%s"
        % (proc.returncode, second_loaded, identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


try:
    import ModernDisplayCmd as Cmd
    import ModernDisplayPacks as Packs

    check("r18_packs_module_imports",
          Packs.__name__ == "ModernDisplayPacks"
          and _os.path.basename(Packs.__file__)
          == "ModernDisplayPacks.py",
          Packs.__file__)

    # Representative old paths resolve to the same objects.
    for name in ("apply_pack", "revert_to_stock", "read_back",
                 "apply_ribbon_layout", "apply_piemenu_presets",
                 "apply_searchbar_defaults", "warm_searchbar_cache",
                 "PACK_PARAMS"):
        check("r18_identity_" + name,
              getattr(Cmd, name) is getattr(Packs, name))

    check("r18_all_moved_names_identity",
          len(MOVED) == 58
          and all(getattr(Cmd, n) is getattr(Packs, n)
                  for n in MOVED),
          "moved=%d" % len(MOVED))

    moved_funcs = [n for n in MOVED
                   if callable(getattr(Packs, n))]
    check("r18_moved_defs_live_in_packs",
          len(moved_funcs) == 46
          and all(getattr(Cmd, n).__module__
                  == "ModernDisplayPacks" for n in moved_funcs),
          "funcs=%d" % len(moved_funcs))

    cmd_defs = _top_level_defs(Cmd.__file__)
    check("r18_cmd_source_has_no_moved_defs",
          not [n for n in MOVED if n in cmd_defs],
          "leaked=%s" % [n for n in MOVED if n in cmd_defs])

    with open(Packs.__file__, encoding="utf-8") as fh:
        packs_tree = _ast.parse(fh.read(), Packs.__file__)
    packs_imports = []
    for node in _ast.walk(packs_tree):
        if isinstance(node, _ast.Import):
            packs_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            packs_imports.append(node.module)
    check("r18_packs_never_imports_cmd",
          "ModernDisplayCmd" not in packs_imports,
          "imports=%s" % sorted(set(packs_imports)))

    ok, detail = _fresh_import_order("ModernDisplayPacks",
                                     "ModernDisplayCmd")
    check("r18_fresh_packs_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order("ModernDisplayCmd",
                                     "ModernDisplayPacks")
    # Cmd-first legitimately pulls Packs in through the shim, so
    # for this order only identity + clean exit are required;
    # _fresh_import_order reports second_loaded in the detail.
    check("r18_fresh_cmd_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18_addon_dir_and_pack_cfg_resolve",
          Packs._addon_dir()
          == _os.path.dirname(_os.path.abspath(Packs.__file__))
          and _os.path.isfile(Packs.pack_cfg_path())
          and Cmd.pack_cfg_path() == Packs.pack_cfg_path(),
          Packs.pack_cfg_path())

    check("r18_command_classes_stayed_in_cmd",
          Cmd.ApplyPackCommand.__module__ == "ModernDisplayCmd"
          and Cmd.RevertToStockCommand.__module__
          == "ModernDisplayCmd"
          and Cmd.classify_object.__module__
          == "ModernDisplayCmd"
          and not hasattr(Packs, "ApplyPackCommand"))

    # Pack apply/revert round-trip on this throwaway HOME:
    # apply through the old Cmd path, revert through the new
    # Packs path, exact parameter state restored.
    before = Cmd.read_back()
    written = Cmd.apply_pack()
    during = Packs.read_back()
    changed = [k for k in before if before[k] != during[k]]
    check("r18_pack_apply_writes",
          written > 0 and len(changed) > 0
          and _os.path.isfile(Packs._backup_path()),
          "written=%s changed=%d" % (written, len(changed)))
    reverted = Packs.revert_to_stock()
    after = Cmd.read_back()
    check("r18_pack_revert_restores",
          reverted is True and after == before,
          "diff=%s" % [k for k in before
                       if before[k] != after[k]][:5])

    # --- R-18 slice 2: delete guard + toggles in DeleteGuard ---
    import ModernDisplayDeleteGuard as DG

    check("r18s2_deleteguard_module_imports",
          DG.__name__ == "ModernDisplayDeleteGuard"
          and _os.path.basename(DG.__file__)
          == "ModernDisplayDeleteGuard.py",
          DG.__file__)

    for name in ("install_delete_guard", "find_delete_dependents",
                 "delete_guard_enabled", "set_delete_guard",
                 "versions_enabled", "assembly_tools_enabled",
                 "confirm_key_enabled", "_DELETE_GUARD_RECORDS"):
        check("r18s2_identity_" + name,
              getattr(Cmd, name) is getattr(DG, name))

    check("r18s2_all_moved_names_identity",
          len(MOVED_S2) == 50
          and all(getattr(Cmd, n) is getattr(DG, n)
                  for n in MOVED_S2),
          "moved=%d" % len(MOVED_S2))

    moved_s2_funcs = [n for n in MOVED_S2
                      if callable(getattr(DG, n))]
    check("r18s2_moved_defs_live_in_deleteguard",
          len(moved_s2_funcs) == 46
          and all(getattr(Cmd, n).__module__
                  == "ModernDisplayDeleteGuard"
                  for n in moved_s2_funcs),
          "funcs=%d" % len(moved_s2_funcs))

    check("r18s2_cmd_source_has_no_moved_defs",
          not [n for n in MOVED_S2 if n in cmd_defs],
          "leaked=%s" % [n for n in MOVED_S2 if n in cmd_defs])

    with open(DG.__file__, encoding="utf-8") as fh:
        dg_tree = _ast.parse(fh.read(), DG.__file__)
    dg_imports = []
    for node in _ast.walk(dg_tree):
        if isinstance(node, _ast.Import):
            dg_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            dg_imports.append(node.module)
    check("r18s2_deleteguard_never_imports_cmd",
          "ModernDisplayCmd" not in dg_imports,
          "imports=%s" % sorted(set(dg_imports)))

    ok, detail = _fresh_import_order_s2(
        "ModernDisplayDeleteGuard", "ModernDisplayCmd")
    check("r18s2_fresh_deleteguard_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s2(
        "ModernDisplayCmd", "ModernDisplayDeleteGuard")
    # Cmd-first legitimately pulls DeleteGuard in through the
    # shim; only identity + clean exit are required here.
    check("r18s2_fresh_cmd_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    # Rebound state reads live through Cmd, never a frozen copy:
    # flip the dialog/pending state in DeleteGuard and read it
    # back through the old Cmd path, then restore exactly.
    _saved_dialog = DG._DELETE_DIALOG
    _saved_pending = DG._DELETE_GUARD_PENDING
    _sentinel = object()
    try:
        DG._DELETE_DIALOG = _sentinel
        DG._DELETE_GUARD_PENDING = not _saved_pending
        _live = (
            Cmd._DELETE_DIALOG is _sentinel
            and Cmd._DELETE_GUARD_PENDING is (not _saved_pending)
            and Cmd._DELETE_GUARD_OBSERVER
            is DG._DELETE_GUARD_OBSERVER
            and Cmd.delete_guard_installed()
            == DG.delete_guard_installed()
            and "_DELETE_DIALOG" in dir(Cmd))
    finally:
        DG._DELETE_DIALOG = _saved_dialog
        DG._DELETE_GUARD_PENDING = _saved_pending
    check("r18s2_rebound_state_reads_live",
          _live and Cmd._DELETE_DIALOG is _saved_dialog
          and Cmd._DELETE_GUARD_PENDING is _saved_pending)

    # The records dict is one shared object on both paths:
    # a record written through Cmd is seen (and removed)
    # through DeleteGuard, as the R-15 gate relies on.
    Cmd._DELETE_GUARD_RECORDS["r18s2-probe"] = _sentinel
    _shared = (DG._DELETE_GUARD_RECORDS.get("r18s2-probe")
               is _sentinel)
    del DG._DELETE_GUARD_RECORDS["r18s2-probe"]
    check("r18s2_records_dict_shared",
          _shared
          and "r18s2-probe" not in Cmd._DELETE_GUARD_RECORDS)

    check("r18s2_helpers_moved_with_cluster",
          all(getattr(Cmd, n) is getattr(DG, n)
              and getattr(DG, n).__module__
              == "ModernDisplayDeleteGuard"
              for n in ("_moderndisplay_param_group",
                        "_active_workbench_name",
                        "_visible_refusal"))
          and DG._moderndisplay_param_group() is not None)

    # The registry still names ModernDisplayCmd as the owning
    # module for every toggle; the moved getter/setter paths
    # (12 toggles) must resolve through the shim to the
    # DeleteGuard objects.
    import ModernDisplayRegistry as _Registry
    _moved_paths = []
    for _toggle in _Registry.TOGGLES:
        for _key in ("getter", "setter"):
            _mod, _fn = _toggle[_key]
            if _mod == "ModernDisplayCmd" and _fn in MOVED_S2:
                _moved_paths.append(_fn)
    check("r18s2_registry_toggle_paths_resolve",
          len(_moved_paths) == 24
          and all(getattr(Cmd, n) is getattr(DG, n)
                  for n in _moved_paths),
          "paths=%d" % len(_moved_paths))

    check("r18s2_staying_code_stayed_in_cmd",
          Cmd.ToggleComboViewCommand.__module__
          == "ModernDisplayCmd"
          and Cmd.SettingsCommand.__module__ == "ModernDisplayCmd"
          and Cmd.classify_object.__module__ == "ModernDisplayCmd"
          and Cmd.selection_switching_enabled.__module__
          == "ModernDisplayCmd"
          and Cmd.instant3d_enabled.__module__
          == "ModernDisplayCmd"
          and Cmd.status_readout_enabled.__module__
          == "ModernDisplayCmd"
          and not hasattr(DG, "ToggleComboViewCommand")
          and not hasattr(DG, "classify_object"))

    # Toggle round-trip across the shim: flip through the old
    # Cmd path, read through the new DeleteGuard path, restore
    # through DeleteGuard, read back through Cmd.
    _original = Cmd.delete_guard_enabled()
    try:
        Cmd.set_delete_guard(not _original)
        _flipped = (DG.delete_guard_enabled()
                    == (not _original)
                    and Cmd.versions_enabled()
                    == DG.versions_enabled())
        DG.set_delete_guard(_original)
        _restored = Cmd.delete_guard_enabled() == _original
    finally:
        if DG.delete_guard_enabled() != _original:
            DG.set_delete_guard(_original)
    check("r18s2_toggle_round_trip_old_and_new_paths",
          _flipped and _restored,
          "original=%s" % _original)
except Exception as exc:
    import traceback
    traceback.print_exc()
    check("r18_gate_exception", False, repr(exc))
_rec.end_gate("gate_r18")
_rec.finish()
