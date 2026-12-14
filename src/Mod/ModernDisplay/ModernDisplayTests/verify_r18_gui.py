# verify_r18_gui.py -- R-18 file splits, slice 1.
# The preference-pack / addon-defaults cluster moved from
# ModernDisplayCmd.py to ModernDisplayPacks.py behind a re-export
# shim.  This gate pins the split contract: every old
# ModernDisplayCmd.<name> path resolves to the same object as
# ModernDisplayPacks.<name> (identity, not a copy), the moved
# definitions live in Packs only, Packs never imports Cmd (shim
# direction Cmd -> Packs, no cycle in either fresh-interpreter
# import order), the command classes and selection logic stayed
# in Cmd, and a pack apply/revert round-trip on this throwaway
# HOME restores the exact pre-apply parameter state.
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
except Exception as exc:
    import traceback
    traceback.print_exc()
    check("r18_gate_exception", False, repr(exc))
_rec.end_gate("gate_r18")
_rec.finish()
