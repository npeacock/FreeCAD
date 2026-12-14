// SPDX-License-Identifier: LGPL-2.1-or-later

/****************************************************************************
 *   Copyright (c) 2026 FreeCAD Project Association                        *
 *                                                                          *
 *   This file is part of FreeCAD.                                          *
 *                                                                          *
 *   FreeCAD is free software: you can redistribute it and/or modify it     *
 *   under the terms of the GNU Lesser General Public License as            *
 *   published by the Free Software Foundation, either version 2.1 of the   *
 *   License, or (at your option) any later version.                        *
 *                                                                          *
 *   FreeCAD is distributed in the hope that it will be useful, but         *
 *   WITHOUT ANY WARRANTY; without even the implied warranty of             *
 *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU       *
 *   Lesser General Public License for more details.                        *
 *                                                                          *
 *   You should have received a copy of the GNU Lesser General Public       *
 *   License along with FreeCAD. If not, see                                *
 *   <https://www.gnu.org/licenses/>.                                       *
 *                                                                          *
 ***************************************************************************/

#ifndef GUI_COMMAND_PALETTE_H
#define GUI_COMMAND_PALETTE_H

#include <FCGlobal.h>

#include <QDialog>
#include <QLineEdit>
#include <QListWidget>
#include <QString>

#include <vector>

class QLabel;

namespace Gui
{

/// Pure fuzzy ranking, ported verbatim tier-for-tier from the Python
/// palette (ModernDisplayPalette._score). Returns the match rank 0-7,
/// or -1 when the query does not match:
///   0 exact title, 1 exact name, 2 last name segment, 3 title prefix,
///   4 name prefix, 5 title substring, 6 name substring,
///   7 fuzzy subsequence (title or name).
/// Ties break by command name in the caller, so the order is
/// deterministic. No FreeCAD dependency — unit-testable without a GUI.
int commandPaletteScore(const QString& query, const QString& title, const QString& name);

/**
 * Native command palette (plan A2.3): a non-modal dialog over the live
 * command registry. Type to search, Enter runs the top result, Esc
 * closes. Ranking matches the Python palette exactly; rows are
 * formatted `Title [shortcut] — name`, with `no shortcut` where stock
 * has none.
 */
class GuiExport CommandPalette: public QDialog
{
    Q_OBJECT
public:
    explicit CommandPalette(QWidget* parent = nullptr);
    ~CommandPalette() override = default;

    /// Clear the query, re-rank over the live registry, show and focus.
    void showPalette();

protected:
    void hideEvent(QHideEvent* event) override;

private Q_SLOTS:
    void onTextChanged(const QString& text);
    void onReturnPressed();
    void onItemActivated(QListWidgetItem* item);

private:
    struct Entry
    {
        QString name;
        QString title;
        QString shortcut;
        int rank = -1;
    };

    void refresh(const QString& text);
    void runEntry(const Entry& entry);

    QLineEdit* edit = nullptr;
    QListWidget* list = nullptr;
    std::vector<Entry> results;
};

/// Show the singleton palette (creating it on first use). Ctrl+K is
/// the Std_CommandPalette command's own accelerator (its QAction
/// lives in the Tools menu, present in every workbench) -- there
/// is deliberately no second main-window shortcut; see the note
/// in CommandPalette.cpp.
void showCommandPalette();

}  // namespace Gui

#endif  // GUI_COMMAND_PALETTE_H
