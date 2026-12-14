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

#include "CommandPalette.h"

#include <QApplication>
#include <QHideEvent>
#include <QLabel>
#include <QPointer>
#include <QVBoxLayout>
#include <algorithm>

#include "Action.h"
#include "Application.h"
#include "Command.h"
#include "MainWindow.h"

#include <Base/Console.h>


namespace Gui
{

namespace
{

bool isSubsequence(const QString& query, const QString& text)
{
    // "flt" matches "Fillet": every query char appears in order.
    int pos = 0;
    for (const QChar ch : query) {
        pos = text.indexOf(ch, pos);
        if (pos < 0) {
            return false;
        }
        ++pos;
    }
    return true;
}

}  // namespace

int commandPaletteScore(const QString& query, const QString& title, const QString& name)
{
    QString q = query.trimmed().toLower();
    if (q.isEmpty()) {
        return -1;
    }
    QString titleLower = title.toLower();
    QString nameLower = name.toLower();
    if (titleLower == q) {
        return 0;
    }
    if (nameLower == q) {
        return 1;
    }
    // Last name segment ("PartDesign_Pad" -> "pad").
    int lastUnderscore = nameLower.lastIndexOf(QLatin1Char('_'));
    QString lastSegment = (lastUnderscore >= 0) ? nameLower.mid(lastUnderscore + 1) : nameLower;
    if (lastSegment == q) {
        return 2;
    }
    if (titleLower.startsWith(q)) {
        return 3;
    }
    if (nameLower.startsWith(q)) {
        return 4;
    }
    if (titleLower.contains(q)) {
        return 5;
    }
    if (nameLower.contains(q)) {
        return 6;
    }
    if (isSubsequence(q, titleLower) || isSubsequence(q, nameLower)) {
        return 7;
    }
    return -1;
}

CommandPalette::CommandPalette(QWidget* parent)
    : QDialog(parent)
{
    setObjectName(QStringLiteral("Std_CommandPalette"));
    setWindowTitle(tr("Command palette  —  Ctrl+K to open, type to search, Enter to run"));
    setMinimumSize(560, 360);
    setModal(false);

    auto* layout = new QVBoxLayout(this);
    edit = new QLineEdit(this);
    edit->setObjectName(QStringLiteral("paletteSearchEdit"));
    edit->setPlaceholderText(tr("Type a command — e.g. fillet, pad, pocket…"));
    connect(edit, &QLineEdit::textChanged, this, &CommandPalette::onTextChanged);
    connect(edit, &QLineEdit::returnPressed, this, &CommandPalette::onReturnPressed);
    layout->addWidget(edit);

    list = new QListWidget(this);
    list->setObjectName(QStringLiteral("paletteResultList"));
    // The list never takes focus; the edit keeps it (same discipline as
    // the Preferences search popup).
    list->setFocusPolicy(Qt::NoFocus);
    connect(list, &QListWidget::itemActivated, this, &CommandPalette::onItemActivated);
    layout->addWidget(list);

    auto* hint = new QLabel(tr("Enter runs the top result; Esc closes."), this);
    hint->setWordWrap(true);
    layout->addWidget(hint);

    refresh(QString());
}

void CommandPalette::showPalette()
{
    edit->clear();
    refresh(QString());
    show();
    raise();
    activateWindow();
    edit->setFocus();
}

void CommandPalette::hideEvent(QHideEvent* event)
{
    // A non-modal dialog that is shown then hidden leaves the main window
    // without an active focus widget (under Xvfb there is no window
    // manager to restore activation) — and a main window with no focus
    // widget swallows the next hotkey (Ctrl+K). Hand activation back to
    // the main window when this dialog hides. Ported from the Python
    // palette's hideEvent fix; no C++ dialog in-tree does this.
    if (auto* mw = getMainWindow()) {
        mw->activateWindow();
        mw->raise();
    }
    QDialog::hideEvent(event);
}

void CommandPalette::onTextChanged(const QString& text)
{
    refresh(text);
}

void CommandPalette::onReturnPressed()
{
    if (!results.empty()) {
        runEntry(results.front());
    }
}

void CommandPalette::onItemActivated(QListWidgetItem* item)
{
    int row = list->row(item);
    if (row >= 0 && row < static_cast<int>(results.size())) {
        runEntry(results[row]);
    }
}

void CommandPalette::refresh(const QString& text)
{
    results.clear();
    QString query = text.trimmed();
    if (!query.isEmpty()) {
        // Read live at every open/keystroke, never cached across
        // workbench activations (Python parity).
        CommandManager& manager = Application::Instance->commandManager();
        for (Command* cmd : manager.getAllCommands()) {
            if (!cmd) {
                continue;
            }
            QString name = QString::fromUtf8(cmd->getName());
            // Translated, &-cleaned title with name fallback.
            QString title = Action::commandMenuText(cmd);
            if (title == name) {
                // commandMenuText falls back to the internal name when
                // the command's action text is empty (Std_WindowsMenu:
                // its action is a WindowAction group with no text of
                // its own). Scoring the NAME in the title tiers would
                // promote it above true title matches -- e.g. "std_"
                // would rank it at tier 3 (title prefix) ahead of
                // Std_About at tier 4 -- while the Python palette reads
                // the raw menu text ("Activate Window") and ranks it on
                // the name tiers only. Use the translated, cleaned raw
                // menu text when it exists; the name stays the fallback
                // when there is none.
                if (const char* rawMenuText = cmd->getMenuText()) {
                    QString rawTitle = Action::cleanTitle(
                        qApp->translate(cmd->className(), rawMenuText));
                    if (!rawTitle.isEmpty()) {
                        title = rawTitle;
                    }
                }
            }
            int rank = commandPaletteScore(query, title, name);
            if (rank < 0) {
                continue;
            }
            results.push_back({name, title, cmd->getShortcut(), rank});
        }
        std::sort(results.begin(), results.end(), [](const Entry& a, const Entry& b) {
            if (a.rank != b.rank) {
                return a.rank < b.rank;
            }
            return a.name < b.name;
        });
        // Python palette caps at 12 rows.
        if (results.size() > 12) {
            results.resize(12);
        }
    }
    list->clear();
    for (const Entry& entry : results) {
        QString shortcut = entry.shortcut.isEmpty() ? QStringLiteral("no shortcut") : entry.shortcut;
        list->addItem(QStringLiteral("%1  [%2]  — %3").arg(entry.title, shortcut, entry.name));
    }
    if (!results.empty()) {
        list->setCurrentRow(0);
    }
}

void CommandPalette::runEntry(const Entry& entry)
{
    CommandManager& manager = Application::Instance->commandManager();
    if (!manager.getCommandByName(entry.name.toUtf8().constData())) {
        Base::Console().warning("Command palette: unknown command '{}'\n",
                                entry.name.toUtf8().constData());
        return;
    }
    // R-17: close BEFORE running. The command may open a panel or
    // dialog of its own; running it while the palette is still up
    // leaves the palette on top of (and holding focus from) what
    // the user just asked for. Copy the name first -- close() can
    // refresh the results the entry references.
    const QString name = entry.name;
    close();
    manager.runCommandByName(name.toUtf8().constData());
}

// NOTE (A2.3, 2026-12-04; R-17): there is intentionally NO
// main-window QShortcut for Ctrl+K here. The native palette's
// QAction lives in the Tools menu, which exists in every workbench,
// so the QAction alone covers all states. Registering BOTH a QAction
// shortcut and a QShortcut for the same key makes Qt drop the first
// Ctrl+K dispatched after a workbench switch rebuilds the menus
// (verified live: first press swallowed in 4 of 5 runs with both
// registered, first press works in 3 of 3 runs with the QAction
// alone). The Python palette (A2.1) used to be that second handler;
// R-17 retired it, so this command is now the single Ctrl+K
// handler and the first press stays reliable.

void showCommandPalette()
{
    // No WA_DeleteOnClose: close() only hides the dialog, so the
    // singleton survives and is re-shown on the next open.
    static QPointer<CommandPalette> dlg = nullptr;
    if (!dlg) {
        dlg = new CommandPalette(getMainWindow());
    }
    dlg->showPalette();
}

}  // namespace Gui

#include "moc_CommandPalette.cpp"
