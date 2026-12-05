/***************************************************************************
 *   Copyright (c) 2026 Neal Peacock                                       *
 *                                                                         *
 *   This file is part of the FreeCAD CAx development system.              *
 *                                                                         *
 *   This library is free software; you can redistribute it and/or         *
 *   modify it under the terms of the GNU Library General Public           *
 *   License as published by the Free Software Foundation; either          *
 *   version 2 of the License, or (at your option) any later version.      *
 *                                                                         *
 *   This library  is distributed in the hope that it is useful,           *
 *   but WITHOUT ANY WARRANTY; without even the implied warranty of        *
 *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the         *
 *   GNU Library General Public License for more details.                  *
 *                                                                         *
 *   You should have received a copy of the GNU Library General Public     *
 *   License along with the FreeCAD source code.                           *
 *                                                                         *
 ***************************************************************************/

#include "PreCompiled.h"

#include "DrawViewFeatureControlFrame.h"

#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

#include <Base/Console.h>
#include <Base/Exception.h>


using namespace TechDraw;

PROPERTY_SOURCE(TechDraw::DrawViewFeatureControlFrame, TechDraw::DrawViewAnchor)

// All 14 ISO 1101 characteristics. Keep this list synchronized with
// SymbolEnums in the header's documentation; v1 verifies the subset
// in isV1Symbol() below, the rest are stored (and rendered in piece 3)
// with generic validation only.
const char* DrawViewFeatureControlFrame::SymbolEnums[] = {
    "Straightness", "Flatness", "Circularity", "Cylindricity",
    "ProfileOfLine", "ProfileOfSurface", "Angularity", "Perpendicularity",
    "Parallelism", "Position", "Concentricity", "Symmetry",
    "CircularRunout", "TotalRunout", nullptr};
const char* DrawViewFeatureControlFrame::DiameterSymbolEnums[] = {
    "None", "Diameter", "SphericalDiameter", nullptr};
const char* DrawViewFeatureControlFrame::MaterialModifierEnums[] = {
    "None", "MaximumMaterial", "LeastMaterial", "ProjectedToleranceZone", nullptr};

namespace
{

// Fail loud: console error + exception, so the object goes Invalid and
// an invalid frame is never silently stored. Throws.
[[noreturn]] void frameFail(const DrawViewFeatureControlFrame* self, const std::string& message)
{
    Base::Console().error("DrawViewFeatureControlFrame '%s': %s\n", self->getNameInDocument(),
                          message.c_str());
    throw Base::RuntimeError(message);
}

bool isKnownSymbol(const std::string& symbol)
{
    for (const char** p = DrawViewFeatureControlFrame::SymbolEnums; *p; ++p) {
        if (symbol == *p) {
            return true;
        }
    }
    return false;
}

// v1 verification subset (plan §4): the symbols whose tolerance-zone
// validation is wired in this piece. Every other symbol is stored and
// rendered but its symbol-specific validation is out of v1.
bool isV1Symbol(const std::string& symbol)
{
    return symbol == "Position" || symbol == "Flatness" || symbol == "Perpendicularity"
        || symbol == "Parallelism" || symbol == "ProfileOfSurface";
}

bool isKnownDiameterSymbol(const std::string& symbol)
{
    for (const char** p = DrawViewFeatureControlFrame::DiameterSymbolEnums; *p; ++p) {
        if (symbol == *p) {
            return true;
        }
    }
    return false;
}

bool isKnownMaterialModifier(const std::string& modifier)
{
    for (const char** p = DrawViewFeatureControlFrame::MaterialModifierEnums; *p; ++p) {
        if (modifier == *p) {
            return true;
        }
    }
    return false;
}

// ISO 1101 symbol glyphs, as UTF-8 text, for the diagnostic FrameText
// only (piece 3 draws the real compartment glyphs). Total runout has
// no single Unicode glyph; "↗↗" is the text approximation, recorded.
const char* symbolGlyph(const std::string& symbol)
{
    if (symbol == "Straightness") { return "—"; }
    if (symbol == "Flatness") { return "⏥"; }
    if (symbol == "Circularity") { return "○"; }
    if (symbol == "Cylindricity") { return "⌭"; }
    if (symbol == "ProfileOfLine") { return "⌒"; }
    if (symbol == "ProfileOfSurface") { return "⌓"; }
    if (symbol == "Angularity") { return "∠"; }
    if (symbol == "Perpendicularity") { return "⊥"; }
    if (symbol == "Parallelism") { return "∥"; }
    if (symbol == "Position") { return "⌖"; }
    if (symbol == "Concentricity") { return "◎"; }
    if (symbol == "Symmetry") { return "≡"; }
    if (symbol == "CircularRunout") { return "↗"; }
    if (symbol == "TotalRunout") { return "↗↗"; }
    return "?";
}

const char* modifierGlyph(const std::string& modifier)
{
    if (modifier == "MaximumMaterial") { return "Ⓜ"; }
    if (modifier == "LeastMaterial") { return "Ⓛ"; }
    if (modifier == "ProjectedToleranceZone") { return "Ⓟ"; }
    return "";
}

struct DatumRef
{
    std::vector<std::string> letters; // 1 letter, or 2 for a common datum "A-B"
    std::string modifier;             // "" | "M" | "L" (Ⓟ is not a datum modifier)
};

// Parse one DatumReferences entry: "A", "A:M", "A-B", "A-B:M".
// Returns false with err set on any malformed entry.
bool parseDatumRef(const std::string& entry, DatumRef& out, std::string& err)
{
    out = DatumRef{};
    std::string body = entry;
    std::string modifier;
    auto colon = entry.find(':');
    if (colon != std::string::npos) {
        body = entry.substr(0, colon);
        modifier = entry.substr(colon + 1);
        if (entry.find(':', colon + 1) != std::string::npos) {
            err = "datum reference '" + entry + "' has more than one ':'";
            return false;
        }
        if (modifier != "M" && modifier != "L") {
            err = "datum reference '" + entry
                + "' has invalid modifier '" + modifier
                + "' (datum modifiers are M or L only; P is a tolerance modifier, not a datum modifier)";
            return false;
        }
        out.modifier = modifier;
    }
    if (body.empty()) {
        err = "datum reference '" + entry + "' is empty";
        return false;
    }
    // Split a common datum "A-B" on '-'; a single letter has no '-'.
    std::string cur;
    for (char c : body) {
        if (c == '-') {
            if (cur.empty()) {
                err = "datum reference '" + entry + "' has an empty letter in a common datum";
                return false;
            }
            out.letters.push_back(cur);
            cur.clear();
        }
        else {
            cur.push_back(c);
        }
    }
    if (cur.empty()) {
        err = "datum reference '" + entry + "' ends with '-'";
        return false;
    }
    out.letters.push_back(cur);
    if (out.letters.size() > 2) {
        err = "datum reference '" + entry + "' has more than 2 letters (a common datum is A-B)";
        return false;
    }
    for (const std::string& letter : out.letters) {
        if (letter.size() != 1 || letter[0] < 'A' || letter[0] > 'Z') {
            err = "datum reference '" + entry + "' has invalid datum letter '" + letter
                + "' (a single capital letter A-Z)";
            return false;
        }
    }
    if (out.letters.size() == 2 && out.letters[0] == out.letters[1]) {
        err = "datum reference '" + entry + "' repeats the same datum letter";
        return false;
    }
    return true;
}

struct RowData
{
    std::string symbol;
    double tolerance = 0.0;
    std::string diameter;   // None | Diameter | SphericalDiameter
    std::string modifier;   // None | MaximumMaterial | LeastMaterial | ProjectedToleranceZone
    std::vector<DatumRef> datums;
};

// v1 validation for one row. Generic checks apply to every symbol;
// symbol-specific datum rules apply only to the v1 subset.
bool validateRow(const RowData& row, std::string& err)
{
    if (!isKnownSymbol(row.symbol)) {
        err = "unknown characteristic symbol '" + row.symbol + "'";
        return false;
    }
    if (!isKnownDiameterSymbol(row.diameter)) {
        err = "unknown diameter symbol '" + row.diameter + "'";
        return false;
    }
    if (!isKnownMaterialModifier(row.modifier)) {
        err = "unknown material modifier '" + row.modifier + "'";
        return false;
    }
    if (!(row.tolerance > 0.0) || !std::isfinite(row.tolerance)) {
        err = "tolerance value must be > 0 (got " + std::to_string(row.tolerance) + ")";
        return false;
    }
    std::vector<std::string> letters;
    for (const DatumRef& ref : row.datums) {
        for (const std::string& letter : ref.letters) {
            letters.push_back(letter);
        }
    }
    if (letters.size() > 3) {
        err = "at most 3 datum references per row (got " + std::to_string(letters.size()) + ")";
        return false;
    }
    for (size_t i = 0; i < letters.size(); ++i) {
        for (size_t j = i + 1; j < letters.size(); ++j) {
            if (letters[i] == letters[j]) {
                err = "datum letter '" + letters[i] + "' is repeated in one row";
                return false;
            }
        }
    }
    if (!isV1Symbol(row.symbol)) {
        // Stored, not validated: tolerance-zone validation for this
        // symbol is out of v1 (recorded in TechDraw-Piece2-Results.md).
        return true;
    }
    if (row.symbol == "Position" && letters.empty()) {
        err = "position requires at least one datum reference";
        return false;
    }
    if (row.symbol == "Flatness" && !letters.empty()) {
        err = "flatness is a form tolerance and takes no datum reference";
        return false;
    }
    if ((row.symbol == "Perpendicularity" || row.symbol == "Parallelism") && letters.empty()) {
        err = row.symbol + " requires at least one datum reference";
        return false;
    }
    // ProfileOfSurface: datums optional (with or without a datum
    // reference frame), so no datum rule here.
    return true;
}

// Parse one ExtraRows entry:
// "Symbol|Tolerance|DiameterSymbol|MaterialModifier|DatumRefs"
// DatumRefs is comma-separated ("A:M,B") or empty.
bool parseExtraRow(const std::string& entry, RowData& out, std::string& err)
{
    out = RowData{};
    std::vector<std::string> fields;
    std::string cur;
    for (char c : entry) {
        if (c == '|') {
            fields.push_back(cur);
            cur.clear();
        }
        else {
            cur.push_back(c);
        }
    }
    fields.push_back(cur);
    if (fields.size() != 5) {
        err = "extra row '" + entry
            + "' must have 5 '|'-separated fields "
              "(Symbol|Tolerance|DiameterSymbol|MaterialModifier|DatumRefs)";
        return false;
    }
    out.symbol = fields[0];
    try {
        size_t used = 0;
        out.tolerance = std::stod(fields[1], &used);
        if (used != fields[1].size()) {
            err = "extra row '" + entry + "' has a non-numeric tolerance '" + fields[1] + "'";
            return false;
        }
    }
    catch (...) {
        err = "extra row '" + entry + "' has a non-numeric tolerance '" + fields[1] + "'";
        return false;
    }
    out.diameter = fields[2];
    out.modifier = fields[3];
    if (!fields[4].empty()) {
        std::string datumCur;
        std::vector<std::string> datumEntries;
        for (char c : fields[4]) {
            if (c == ',') {
                datumEntries.push_back(datumCur);
                datumCur.clear();
            }
            else {
                datumCur.push_back(c);
            }
        }
        datumEntries.push_back(datumCur);
        for (const std::string& datumEntry : datumEntries) {
            DatumRef ref;
            if (!parseDatumRef(datumEntry, ref, err)) {
                return false;
            }
            out.datums.push_back(ref);
        }
    }
    return true;
}

std::string formatTolerance(double value)
{
    // Diagnostic text only (piece 3 renders the real value): 4 decimals,
    // trailing zeros stripped but at least two kept, so 0.10 stays "0.10"
    // (not "0.1") and 0.005 stays "0.005".
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.4f", value);
    std::string text(buf);
    auto dot = text.find('.');
    if (dot != std::string::npos) {
        while (text.size() - dot - 1 > 2 && text.back() == '0') {
            text.pop_back();
        }
    }
    return text;
}

std::string formatRow(const RowData& row)
{
    std::string text = symbolGlyph(row.symbol);
    text += " ";
    if (row.diameter == "Diameter") {
        text += "⌀";
    }
    else if (row.diameter == "SphericalDiameter") {
        text += "S⌀";
    }
    text += formatTolerance(row.tolerance);
    const char* modGlyph = modifierGlyph(row.modifier);
    if (*modGlyph) {
        text += " ";
        text += modGlyph;
    }
    for (const DatumRef& ref : row.datums) {
        text += " | ";
        for (size_t i = 0; i < ref.letters.size(); ++i) {
            if (i) {
                text += "-";
            }
            text += ref.letters[i];
        }
        if (!ref.modifier.empty()) {
            text += ":";
            text += (ref.modifier == "M" ? "Ⓜ" : "Ⓛ");
        }
    }
    return text;
}

}  // namespace

DrawViewFeatureControlFrame::DrawViewFeatureControlFrame()
{
    Symbol.setEnums(SymbolEnums);
    ADD_PROPERTY(Symbol, ((long)9));  // Position (the D1 frame) as the default
    DiameterSymbol.setEnums(DiameterSymbolEnums);
    ADD_PROPERTY(DiameterSymbol, ((long)0));  // None
    MaterialModifier.setEnums(MaterialModifierEnums);
    ADD_PROPERTY(MaterialModifier, ((long)0));  // None

    ADD_PROPERTY_TYPE(ToleranceValue, (0.0), "Frame", App::Prop_None,
                      "Tolerance-zone width, in mm (must be > 0)");
    ToleranceValue.setUnit(Base::Unit::Length);

    ADD_PROPERTY_TYPE(DatumReferences, (), "Frame", App::Prop_None,
                      "Datum references, up to 3 datum letters in total; each entry is "
                      "\"A\", \"A:M\", \"A-B\" or \"A-B:M\" (datum modifiers are M or L only)");
    ADD_PROPERTY_TYPE(ExtraRows, (), "Frame", App::Prop_None,
                      "Rows 2..3 of a multi-row frame (up to 3 rows total), one entry per row: "
                      "\"Symbol|Tolerance|DiameterSymbol|MaterialModifier|DatumRefs\" "
                      "(DatumRefs comma-separated, e.g. \"A:M,B\")");

    ADD_PROPERTY_TYPE(RowCount, (1), "Frame", App::Prop_Output,
                      "Number of rows in the frame (1 + ExtraRows)");
    ADD_PROPERTY_TYPE(FrameText, (""), "Frame", App::Prop_Output,
                      "Canonical text form of the frame, e.g. \"⌖ ⌀0.10 Ⓜ | A | B\"");
}

DrawViewFeatureControlFrame::~DrawViewFeatureControlFrame() = default;

App::DocumentObjectExecReturn* DrawViewFeatureControlFrame::execute()
{
    // --- primary row, from the typed properties ---
    RowData primary;
    primary.symbol = Symbol.getValueAsString();
    primary.tolerance = ToleranceValue.getValue();
    primary.diameter = DiameterSymbol.getValueAsString();
    primary.modifier = MaterialModifier.getValueAsString();
    {
        std::string err;
        for (const std::string& entry : DatumReferences.getValue()) {
            DatumRef ref;
            if (!parseDatumRef(entry, ref, err)) {
                frameFail(this, "row 1: " + err);
            }
            primary.datums.push_back(ref);
        }
        if (!validateRow(primary, err)) {
            frameFail(this, "row 1: " + err);
        }
    }

    // --- extra rows (rows 2..3) ---
    std::vector<RowData> rows;
    rows.push_back(primary);
    std::vector<std::string> extra = ExtraRows.getValue();
    if (extra.size() > 2) {
        frameFail(this, "at most 2 extra rows (3 rows total per frame); got "
                            + std::to_string(extra.size()));
    }
    for (size_t i = 0; i < extra.size(); ++i) {
        RowData row;
        std::string err;
        if (!parseExtraRow(extra[i], row, err)) {
            frameFail(this, "row " + std::to_string(i + 2) + ": " + err);
        }
        if (!validateRow(row, err)) {
            frameFail(this, "row " + std::to_string(i + 2) + ": " + err);
        }
        rows.push_back(row);
    }

    // --- anchor resolution (base class): fail-loud on anchor loss ---
    App::DocumentObjectExecReturn* ret = DrawViewAnchor::execute();

    // --- publish outputs ---
    RowCount.setValue(static_cast<long>(rows.size()));
    std::string text;
    for (size_t i = 0; i < rows.size(); ++i) {
        if (i) {
            text += " ; ";
        }
        text += formatRow(rows[i]);
    }
    FrameText.setValue(text);

    return ret;
}
