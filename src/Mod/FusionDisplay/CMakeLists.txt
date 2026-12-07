# SPDX-License-Identifier: LGPL-2.1-or-later
# FusionDisplay workbench (Fusion UI clone) — Gui Python only, no C++.
# Ships the FusionDisplay workbench (preference pack, ribbon layout data,
# PieMenu/SearchBar presets, selection switching, task strip, timeline
# strip) plus the guided Fusion_* commands (Pieces 1-10 of the clone plan).

SET(FusionDisplay_SRCS
    InitGui.py
    FusionDisplayCmd.py
    FusionDisplayPalette.py
    FusionDisplayTaskStrip.py
    FusionDisplayTimeline.py
    FusionDisplayGuided.py
    FusionDisplaySketch.py
)

SET(FusionDisplay_Data_SRCS
    FusionDisplay/FusionDisplay.cfg
    Resources/FusionDisplay.svg
    Resources/PieMenu-Fusion.json
    Resources/RibbonStructure-Fusion.json
    Resources/SearchBar-Fusion.json
    package.xml
    README.md
    LICENSE
    RevertToStockDefaults.FCMacro
)

SET(FusionDisplay_All_SRCS
    ${FusionDisplay_SRCS}
    ${FusionDisplay_Data_SRCS}
)

ADD_CUSTOM_TARGET(FusionDisplay ALL
    SOURCES ${FusionDisplay_All_SRCS}
)

fc_copy_sources(FusionDisplay "${CMAKE_BINARY_DIR}/Mod/FusionDisplay" ${FusionDisplay_All_SRCS})

INSTALL(
    FILES
        ${FusionDisplay_SRCS}
    DESTINATION Mod/FusionDisplay
)
INSTALL(
    FILES
        FusionDisplay/FusionDisplay.cfg
    DESTINATION Mod/FusionDisplay/FusionDisplay
)
INSTALL(
    FILES
        Resources/FusionDisplay.svg
        Resources/PieMenu-Fusion.json
        Resources/RibbonStructure-Fusion.json
        Resources/SearchBar-Fusion.json
    DESTINATION Mod/FusionDisplay/Resources
)
INSTALL(
    FILES
        package.xml
        README.md
        LICENSE
        RevertToStockDefaults.FCMacro
    DESTINATION Mod/FusionDisplay
)
