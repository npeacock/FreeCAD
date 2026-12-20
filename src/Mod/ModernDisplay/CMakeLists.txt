# SPDX-License-Identifier: LGPL-2.1-or-later
# ModernDisplay workbench (Modern UI clone) — Gui Python only, no C++.
# Ships the ModernDisplay workbench (preference pack, ribbon layout data,
# PieMenu/SearchBar presets, selection switching, task strip, timeline
# strip) plus the guided Modern_* commands (Pieces 1-10 of the clone plan).

SET(ModernDisplay_SRCS
    InitGui.py
    ModernDisplayCmd.py
    ModernDisplayCommands.py
    ModernDisplayPacks.py
    ModernDisplayDeleteGuard.py
    ModernDisplaySelection.py
    ModernDisplayRegistry.py
    ModernDisplayEvents.py
    ModernDisplayRollback.py
    ModernDisplayAssumptions.py
    ModernDisplayParameters.py
    ModernDisplayPanelBase.py
    ModernDisplayPalette.py
    ModernDisplayTaskStrip.py
    ModernDisplayTimeline.py
    ModernDisplayGuidedCore.py
    ModernDisplayGuided.py
    ModernDisplaySketchCore.py
    ModernDisplaySketch.py
    ModernDisplayVersions.py
    ModernDisplayMacros.py
    ModernDisplayQuickBar.py
    ModernDisplayForm.py
    ModernDisplayAssembly.py
    ModernDisplayFirstRun.py
    ModernDisplayChrome.py
    ModernDisplayConfigurations.py
    ModernDisplayIcons.py
)

SET(ModernDisplay_Data_SRCS
    ModernDisplay/ModernDisplay.cfg
    Resources/ModernDisplay.svg
    Resources/PieMenu-Modern.json
    Resources/RibbonStructure-Modern.json
    Resources/SearchBar-Modern.json
    package.xml
    README.md
    LICENSE
    RevertToStockDefaults.FCMacro
)

# GUI gate package (R-1): canonical home of the Modern Display GUI
# verifiers + check manifest. Copied to the build tree so the
# runner and the corpus mirrors execute identical files; product
# code never imports it (Gui-layer tests only, no new dependency).
SET(ModernDisplay_Test_SRCS
    ModernDisplayTests/__init__.py
    ModernDisplayTests/gate_harness.py
    ModernDisplayTests/lint_modern_display.py
    ModernDisplayTests/check_manifest.json
    ModernDisplayTests/verify_f0_gui.py
    ModernDisplayTests/verify_final_walk.py
    ModernDisplayTests/verify_r2_restart.py
    ModernDisplayTests/verify_r4_restart.py
    ModernDisplayTests/verify_asm0_gui.py
    ModernDisplayTests/verify_hx1_gui.py
    ModernDisplayTests/verify_r12_gui.py
    ModernDisplayTests/verify_r13_gui.py
    ModernDisplayTests/verify_r13_restart.py
    ModernDisplayTests/verify_r14_gui.py
    ModernDisplayTests/verify_r15_gui.py
    ModernDisplayTests/verify_r16_gui.py
    ModernDisplayTests/verify_r17_gui.py
    ModernDisplayTests/verify_r18_gui.py
    ModernDisplayTests/verify_r19_gui.py
    ModernDisplayTests/verify_ui1_gui.py
    ModernDisplayTests/verify_ui2_gui.py
    ModernDisplayTests/verify_ui3_gui.py
    ModernDisplayTests/verify_ui4_gui.py
    ModernDisplayTests/verify_ui5_gui.py
    ModernDisplayTests/verify_ui6_gui.py
    ModernDisplayTests/verify_ui7_gui.py
    ModernDisplayTests/verify_ui8_gui.py
    ModernDisplayTests/verify_ui9_gui.py
    ModernDisplayTests/verify_ui10_gui.py
    ModernDisplayTests/verify_ui11_gui.py
    ModernDisplayTests/verify_ui12_gui.py
    ModernDisplayTests/verify_presspull_gui.py
    ModernDisplayTests/verify_qasm1_gui.py
    ModernDisplayTests/verify_contact_gui.py
    ModernDisplayTests/verify_config_gui.py
    ModernDisplayTests/verify_handson_gui.py
    ModernDisplayTests/run_gui_gates.py
    ModernDisplayTests/update_manifest.py
    ModernDisplayTests/README.md
)

SET(ModernDisplay_TestSketch_SRCS
    ModernDisplayTests/sketch/s8b_core.py
    ModernDisplayTests/sketch/skh1_core.py
    ModernDisplayTests/sketch/verify_s10_gui.py
    ModernDisplayTests/sketch/verify_s11_gui.py
    ModernDisplayTests/sketch/verify_s12_gui.py
    ModernDisplayTests/sketch/verify_s13_gui.py
    ModernDisplayTests/sketch/verify_s14_gui.py
    ModernDisplayTests/sketch/verify_s14b_gui.py
    ModernDisplayTests/sketch/verify_s1_gui.py
    ModernDisplayTests/sketch/verify_s2_gui.py
    ModernDisplayTests/sketch/verify_s3_gui.py
    ModernDisplayTests/sketch/verify_s4_gui.py
    ModernDisplayTests/sketch/verify_s5_gui.py
    ModernDisplayTests/sketch/verify_s6_gui.py
    ModernDisplayTests/sketch/verify_s7_gui.py
    ModernDisplayTests/sketch/verify_s8_gui.py
    ModernDisplayTests/sketch/verify_s8b_gui.py
    ModernDisplayTests/sketch/verify_s9_gui.py
    ModernDisplayTests/sketch/verify_s9b_gui.py
    ModernDisplayTests/sketch/verify_skh1_gui.py
)

SET(ModernDisplay_All_SRCS
    ${ModernDisplay_SRCS}
    ${ModernDisplay_Data_SRCS}
    ${ModernDisplay_Test_SRCS}
    ${ModernDisplay_TestSketch_SRCS}
)

ADD_CUSTOM_TARGET(ModernDisplay ALL
    SOURCES ${ModernDisplay_All_SRCS}
)

fc_copy_sources(ModernDisplay "${CMAKE_BINARY_DIR}/Mod/ModernDisplay" ${ModernDisplay_All_SRCS})

INSTALL(
    FILES
        ${ModernDisplay_SRCS}
    DESTINATION Mod/ModernDisplay
)
INSTALL(
    FILES
        ModernDisplay/ModernDisplay.cfg
    DESTINATION Mod/ModernDisplay/ModernDisplay
)
INSTALL(
    FILES
        Resources/ModernDisplay.svg
        Resources/PieMenu-Modern.json
        Resources/RibbonStructure-Modern.json
        Resources/SearchBar-Modern.json
    DESTINATION Mod/ModernDisplay/Resources
)
INSTALL(
    FILES
        package.xml
        README.md
        LICENSE
        RevertToStockDefaults.FCMacro
    DESTINATION Mod/ModernDisplay
)

INSTALL(
    FILES
        ${ModernDisplay_Test_SRCS}
    DESTINATION Mod/ModernDisplay/ModernDisplayTests
)

INSTALL(
    FILES
        ${ModernDisplay_TestSketch_SRCS}
    DESTINATION Mod/ModernDisplay/ModernDisplayTests/sketch
)
