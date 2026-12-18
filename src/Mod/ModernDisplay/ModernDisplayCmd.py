# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay command logic: the re-export shim host.

Four clusters were split out in R-18 (file splits, sliced as
touched) and are re-exported below, so ModernDisplayCmd.<name>
paths keep resolving to the same objects as the new homes:
the preference-pack / addon-defaults cluster in
ModernDisplayPacks.py (slice 1), the delete guard plus the
Settings toggle accessors in ModernDisplayDeleteGuard.py
(slice 2), the selection switching / drag manager /
command label+icon helpers / status readout in
ModernDisplaySelection.py (slice 3), and the nineteen Gui
command classes plus _show_dialog in
ModernDisplayCommands.py (slice 43; the registry still
names ModernDisplayCmd as their owning module, and InitGui
registers them from here).  Shim direction is
Cmd -> Packs / DeleteGuard / Selection / Commands only;
none of them imports Cmd, and Commands imports its
plain-function globals directly from Packs / DeleteGuard /
Selection, never through this shim.  Rebound state (the delete guard's
_DELETE_GUARD_OBSERVER / _DELETE_DIALOG /
_DELETE_GUARD_PENDING and the selection cluster's
_SELECTION_OBSERVER / _DRAG_MANAGER / _STATUSBAR_OBSERVER /
_STATUSBAR_TIMER) is delegated live via module __getattr__
below, never copied.
"""

# R-18 shim: re-export the preference-pack / addon-defaults cluster
# from its new home.  These are the same objects, not copies.
from ModernDisplayPacks import (  # noqa: F401
    PACK_NAME,
    NORMAL_SELECTION,
    GREEDY_SELECTION,
    PACK_PARAMS,
    ALTERNATIVE_NAV,
    RIBBON_LAYOUT_NAME,
    RIBBON_DATA_DIRNAME,
    RIBBON_STRUCTURE_NAME,
    PIEMENU_PRESET_NAME,
    SEARCHBAR_DEFAULTS_NAME,
    PIEMENU_BACKUP_NAME,
    SEARCHBAR_BACKUP_NAME,
    _addon_dir,
    pack_cfg_path,
    _backup_path,
    _group,
    _get,
    _set,
    _remove,
    _has,
    _selection_style,
    _set_selection_style,
    _parse_cfg,
    _coerce,
    ribbon_layout_path,
    _ribbon_data_dir,
    _ribbon_structure_path,
    _ribbon_addon_dir,
    ribbon_available,
    _load_live_structure,
    _merge_layout,
    _unmerge_layout,
    _live_ribbon,
    _rebuild_live_ribbon,
    _remove_stale_ribbon_panels,
    _sync_live_ribbon,
    apply_ribbon_layout,
    revert_ribbon_layout,
    apply_pack,
    apply_alternative_nav,
    revert_to_stock,
    read_back,
    piemenu_preset_path,
    _piemenu_addon_dir,
    piemenu_available,
    _piemenu_backup_path,
    _param_has,
    apply_piemenu_presets,
    revert_piemenu_presets,
    searchbar_defaults_path,
    _searchbar_addon_dir,
    searchbar_available,
    _searchbar_backup_path,
    searchbar_cache_path,
    searchbar_cache_exists,
    warm_searchbar_cache,
    apply_searchbar_defaults,
    revert_searchbar_defaults,
)

# R-18 slice 2 shim: re-export the delete guard + Settings toggle
# accessors from their new home.  These are the same objects, not
# copies.  The three rebound state names are NOT imported here
# (that would freeze stale values); __getattr__ below delegates
# reads of them to ModernDisplayDeleteGuard live.
from ModernDisplayDeleteGuard import (  # noqa: F401
    _moderndisplay_param_group,
    _active_workbench_name,
    _visible_refusal,
    _DELETE_GUARD_RECORDS,
    _doc_is_live,
    delete_guard_enabled,
    set_delete_guard,
    tree_double_click_guided_edit_enabled,
    set_tree_double_click_guided_edit,
    versions_enabled,
    set_versions_panel,
    macros_enabled,
    set_macros_panel,
    quick_bar_enabled,
    form_tools_enabled,
    assembly_tools_enabled,
    set_assembly_tools,
    guided_joint_panel_enabled,
    set_guided_joint_panel,
    assembly_status_banner_enabled,
    set_assembly_status_banner,
    assembly_interference_on_solve_enabled,
    set_assembly_interference_on_solve,
    set_form_tools,
    set_quick_bar,
    shell_table_validation_enabled,
    set_shell_table_validation,
    confirm_key_enabled,
    set_confirm_key,
    _body_name_of,
    _is_external_dependent,
    _joint_like_kind,
    _joint_like_targets,
    find_delete_dependents,
    delete_guard_should_show,
    _delete_guard_panel_active,
    _delete_guard_dialog_open,
    _scrub_deleted_from_rollback,
    _hide_stale_shapes,
    _restore_hidden,
    _make_delete_warning_dialog,
    _DeleteGuardObserver,
    _delete_guard_handle_all,
    _delete_guard_handle_record,
    _on_delete_dialog_closed,
    install_delete_guard,
    delete_guard_installed,
)

# R-18 slice 3 shim: re-export the selection cluster from its
# new home.  These are the same objects, not copies.  The four
# rebound state names are NOT imported here (that would freeze
# stale values); __getattr__ below delegates reads of them to
# ModernDisplaySelection live.
from ModernDisplaySelection import (  # noqa: F401
    SURFACE_TYPEIDS,
    classify_object,
    selection_switch_target,
    selection_switching_explicit,
    selection_switching_enabled,
    ensure_selection_switching_default,
    set_selection_switching,
    instant3d_enabled,
    set_instant3d,
    MODERN_COMMAND_ICONS,
    _menu_text_without_ellipsis,
    modern_command_label,
    modern_command_pixmap,
    modern_command_icon,
    modern_workbench_icon,
    _SelectionSwitchObserver,
    install_selection_observer,
    selection_observer_installed,
    install_drag_manager,
    drag_manager_installed,
    _SUBELEMENT_KINDS,
    selection_status_text,
    status_readout_enabled,
    set_status_readout,
    _StatusBarSelectionObserver,
    _schedule_statusbar_refresh,
    _refresh_statusbar_selection,
    install_statusbar_observer,
    statusbar_observer_installed,
)

# R-18 slice 43 shim: re-export the Gui command classes +
# _show_dialog from their new home.  These are the same
# objects, not copies.  No rebound state and no
# monkeypatch writers on any of these names (writer
# audit), so a plain re-export is exact; the registry
# names ModernDisplayCmd as the owning module and InitGui
# registers the classes from here.
from ModernDisplayCommands import (  # noqa: F401
    ApplyPackCommand,
    ApplyAlternativeNavCommand,
    RevertToStockCommand,
    _show_dialog,
    ApplyRibbonLayoutCommand,
    RevertRibbonLayoutCommand,
    ApplyPieMenuPresetsCommand,
    RevertPieMenuPresetsCommand,
    ApplySearchBarDefaultsCommand,
    RevertSearchBarDefaultsCommand,
    ToggleSelectionSwitchingCommand,
    CommandPaletteCommand,
    WarmSearchBarCacheCommand,
    SettingsCommand,
    KeyMapCommand,
    ShowTaskStripCommand,
    HideTaskStripCommand,
    ShowTimelineStripCommand,
    HideTimelineStripCommand,
    ToggleComboViewCommand,
)

# Rebound state, delegated live (see shim notes above).
_DELETE_GUARD_STATE_NAMES = frozenset((
    "_DELETE_GUARD_OBSERVER",
    "_DELETE_DIALOG",
    "_DELETE_GUARD_PENDING",
))
_SELECTION_STATE_NAMES = frozenset((
    "_SELECTION_OBSERVER",
    "_DRAG_MANAGER",
    "_STATUSBAR_OBSERVER",
    "_STATUSBAR_TIMER",
))


def __getattr__(name):
    if name in _DELETE_GUARD_STATE_NAMES:
        import ModernDisplayDeleteGuard as _DeleteGuard
        return getattr(_DeleteGuard, name)
    if name in _SELECTION_STATE_NAMES:
        import ModernDisplaySelection as _Selection
        return getattr(_Selection, name)
    raise AttributeError(
        "module %r has no attribute %r" % (__name__, name))


def __dir__():
    return sorted(set(globals()) | _DELETE_GUARD_STATE_NAMES
                  | _SELECTION_STATE_NAMES)


# --- Gui command classes (registered by InitGui.py) ------------------------
# Moved verbatim to ModernDisplayCommands.py in R-18 slice 43
# and re-exported above; they live in a normally-imported
# module because FreeCAD execs InitGui.py in the loader's
# scope: classes defined in InitGui.py are NOT visible from
# its methods.
