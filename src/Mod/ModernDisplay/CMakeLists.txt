# SPDX-License-Identifier: LGPL-2.1-or-later
# ModernDisplay workbench (Modern UI clone) — Gui Python only, no C++.
# Ships the ModernDisplay workbench (preference pack, ribbon layout data,
# PieMenu/SearchBar presets, selection switching, task strip, timeline
# strip) plus the guided Modern_* commands (Pieces 1-10 of the clone plan).

SET(ModernDisplay_SRCS
    InitGui.py
    ModernDisplayCmd.py
    ModernDisplayPalette.py
    ModernDisplayTaskStrip.py
    ModernDisplayTimeline.py
    ModernDisplayGuided.py
    ModernDisplaySketch.py
    ModernDisplayVersions.py
    ModernDisplayMacros.py
    ModernDisplayQuickBar.py
    ModernDisplayForm.py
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

SET(ModernDisplay_All_SRCS
    ${ModernDisplay_SRCS}
    ${ModernDisplay_Data_SRCS}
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
