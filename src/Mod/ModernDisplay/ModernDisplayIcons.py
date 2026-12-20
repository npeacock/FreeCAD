# SPDX-License-Identifier: LGPL-2.1-or-later
"""Drawn-by-us tool icons for the modern chrome (UI-9 to UI-12).

Every icon is original artwork written here as SVG path data
on a 32x32 canvas and rendered at the size asked for, so the
large ribbon tool (32 px), the compact tool and the menu,
application-bar and marking-menu uses (16-22 px) all stay
crisp.  The visual language follows the reference frames:
flat shapes, blue solids, grey construction geometry, orange
surface and accent marks, green only for finishing.

This module is presentation only: it maps a plain tool name
to a picture and knows nothing about commands.  The chrome
layer decides when these icons are used (the UI-9 switch);
with the switch off it never asks, and the earlier icons
return exactly.  Gui-layer Python only, no other imports
from the workbench.
"""

import math

# Palette (flat, high contrast at 16 px).
_B = "#2470b8"    # solid blue
_D = "#2e3d4a"    # outline ink
_L = "#cfe3f5"    # pale blue fill
_M = "#7fb0d8"    # mid blue fill
_O = "#e8833a"    # orange accent / surface
_G = "#8a97a3"    # construction grey
_LG = "#dde4ea"   # pale grey fill
_GR = "#2e9e4f"   # finish green
_R = "#c94f4f"    # delete red
_P = "#8e6cc8"    # form purple
_T = "#1f9e8f"    # plastic / mesh teal
_Y = "#e5b83b"    # warning yellow
_W = "#ffffff"


def _p(d, fill="none", stroke=_D, w=2, dash=""):
    extra = ' stroke-dasharray="%s"' % dash if dash else ""
    return ('<path d="%s" fill="%s" stroke="%s" '
            'stroke-width="%s" stroke-linecap="round" '
            'stroke-linejoin="round"%s/>'
            % (d, fill, stroke, w, extra))


def _l(x1, y1, x2, y2, c=_D, w=2, dash=""):
    extra = ' stroke-dasharray="%s"' % dash if dash else ""
    return ('<line x1="%s" y1="%s" x2="%s" y2="%s" '
            'stroke="%s" stroke-width="%s" '
            'stroke-linecap="round"%s/>'
            % (x1, y1, x2, y2, c, w, extra))


def _r(x, y, w, h, fill=_L, stroke=_D, sw=2, rx=2):
    return ('<rect x="%s" y="%s" width="%s" height="%s" '
            'rx="%s" fill="%s" stroke="%s" '
            'stroke-width="%s"/>'
            % (x, y, w, h, rx, fill, stroke, sw))


def _c(cx, cy, r, fill="none", stroke=_D, sw=2):
    return ('<circle cx="%s" cy="%s" r="%s" fill="%s" '
            'stroke="%s" stroke-width="%s"/>'
            % (cx, cy, r, fill, stroke, sw))


def _e(cx, cy, rx, ry, fill="none", stroke=_D, sw=2):
    return ('<ellipse cx="%s" cy="%s" rx="%s" ry="%s" '
            'fill="%s" stroke="%s" stroke-width="%s"/>'
            % (cx, cy, rx, ry, fill, stroke, sw))


def _poly(points, fill=_L, stroke=_D, sw=2):
    pts = " ".join("%s,%s" % p for p in points)
    return ('<polygon points="%s" fill="%s" stroke="%s" '
            'stroke-width="%s" stroke-linejoin="round"/>'
            % (pts, fill, stroke, sw))


def _cube(cx=16, cy=16, s=11, top=_L, left=_M, right=_B):
    """Isometric block: pale top, mid left, blue right."""
    h = s / 2.0
    return (
        _poly([(cx, cy - s), (cx + s, cy - h), (cx, cy),
               (cx - s, cy - h)], top)
        + _poly([(cx - s, cy - h), (cx, cy), (cx, cy + s),
                 (cx - s, cy + h)], left)
        + _poly([(cx, cy), (cx + s, cy - h),
                 (cx + s, cy + h), (cx, cy + s)], right))


def _plane(cx=16, cy=16, w=13, h=7, fill=_L, stroke=_B):
    """Construction plane as a flat diamond."""
    return _poly([(cx, cy - h), (cx + w, cy), (cx, cy + h),
                  (cx - w, cy)], fill, stroke)


def _page(x=8, y=4, w=16, h=24, fill=_W):
    return (_r(x, y, w, h, fill, _G, 2, 2)
            + _p("M%s %s L%s %s L%s %s Z"
                 % (x + w - 5, y, x + w, y + 5,
                    x + w - 5, y + 5), _LG, _G, 1.5))


def _gear(cx=16, cy=16, r=7, c=_G):
    out = []
    for i in range(8):
        a = i * math.pi / 4.0
        out.append(_l(cx + (r - 1) * math.cos(a),
                      cy + (r - 1) * math.sin(a),
                      cx + (r + 3) * math.cos(a),
                      cy + (r + 3) * math.sin(a), c, 3))
    out.append(_c(cx, cy, r, _LG, c, 2))
    out.append(_c(cx, cy, 3, _W, c, 2))
    return "".join(out)


def _plus(cx, cy, c=_GR, s=5, w=3):
    return (_l(cx - s, cy, cx + s, cy, c, w)
            + _l(cx, cy - s, cx, cy + s, c, w))


def _badge(symbol, fill=_O, cx=24, cy=24):
    """Small round badge at a corner, white symbol inside."""
    marks = {
        "plus": _plus(cx, cy, _W, 3.5, 2.5),
        "check": _p("M%s %s L%s %s L%s %s"
                    % (cx - 3.5, cy, cx - 1, cy + 3,
                       cx + 4, cy - 3), "none", _W, 2.5),
        "cross": (_l(cx - 3, cy - 3, cx + 3, cy + 3, _W, 2.5)
                  + _l(cx + 3, cy - 3, cx - 3, cy + 3,
                       _W, 2.5)),
        "arrow": _p("M%s %s L%s %s M%s %s L%s %s L%s %s"
                    % (cx - 4, cy + 4, cx + 3, cy - 3,
                       cx - 1, cy - 3.5, cx + 3.5, cy - 3.5,
                       cx + 3.5, cy + 1), "none", _W, 2.5),
        "dot": _c(cx, cy, 2.2, _W, _W, 1),
        "minus": _l(cx - 3.5, cy, cx + 3.5, cy, _W, 2.5),
    }
    return (_c(cx, cy, 7, fill, _W, 2)
            + marks.get(symbol, ""))


def _arrow(x1, y1, x2, y2, c=_O, w=3):
    """Straight arrow with a filled head at (x2, y2)."""
    ang = math.atan2(y2 - y1, x2 - x1)
    head = []
    for spread in (2.75, -2.75):
        head.append((x2 + 6 * math.cos(ang + spread),
                     y2 + 6 * math.sin(ang + spread)))
    return (_l(x1, y1, x2, y2, c, w)
            + _poly([(x2, y2)] + head, c, c, 1))


def _magnifier(c=_B, cx=14, cy=14, r=8):
    return (_c(cx, cy, r, _L, c, 2.5)
            + _l(cx + r * 0.7, cy + r * 0.7, 27, 27, c, 3.5))


def _ruler():
    out = [_r(4, 12, 24, 9, _Y, _D, 2, 1)]
    for x in (9, 14, 19, 24):
        out.append(_l(x, 12, x, 17, _D, 1.8))
    return "".join(out)


def _table(x=6, y=7, w=20, h=18, head=_B):
    out = [_r(x, y, w, h, _W, _D, 2, 1),
           _r(x, y, w, 6, head, _D, 1.5, 1)]
    for i in (1, 2):
        out.append(_l(x, y + 6 + i * 6, x + w,
                      y + 6 + i * 6, _G, 1.5))
    out.append(_l(x + w / 2.0, y + 6, x + w / 2.0, y + h,
                  _G, 1.5))
    return "".join(out)


def _mesh(fill=_L, stroke=_T):
    """Triangulated patch."""
    pts = [(6, 24), (12, 8), (22, 10), (27, 22), (16, 27)]
    out = [_poly(pts, fill, stroke)]
    for a, b in ((0, 2), (1, 4), (2, 4), (1, 3)):
        out.append(_l(pts[a][0], pts[a][1], pts[b][0],
                      pts[b][1], stroke, 1.5))
    return "".join(out)


def _sheet(bend=_B):
    """Bent sheet-metal strip."""
    return (_p("M5 24 L18 24 L18 10 L27 10 L27 16 L23 16 "
               "L23 28 L5 28 Z", _LG, _D, 2)
            + _l(18, 10, 18, 24, bend, 2, "3 2"))


def _axis(x1, y1, x2, y2, c=_O):
    return (_l(x1, y1, x2, y2, c, 2.5, "5 3")
            + _c(x1, y1, 2.4, c, c, 1)
            + _c(x2, y2, 2.4, c, c, 1))


def _dot(cx, cy, c=_O, r=3):
    return _c(cx, cy, r, c, _D, 1.5)


def _profile(c=_B, fill=_L):
    """Sketch profile: rounded rectangle with corner dots."""
    return (_r(7, 9, 18, 15, fill, c, 2.5, 3)
            + _dot(7, 9, _O, 2.6) + _dot(25, 24, _O, 2.6))


def _finish():
    return (_c(16, 16, 13, _GR, _GR, 2)
            + _p("M9 16.5 L14 21.5 L23.5 10.5", "none", _W, 4))


_ICONS = {
    # -- Solid / Surface create -------------------------------------
    "New Component": _cube(15, 15, 10) + _badge("plus", _GR),
    "Create Sketch": _plane(16, 20, 12, 6)
        + _p("M10 16 L22 5 L26 9 L14 20 L9 21 Z", _Y, _D, 2),
    "Sketch": _plane(16, 20, 12, 6)
        + _p("M10 16 L22 5 L26 9 L14 20 L9 21 Z", _Y, _D, 2),
    "Edit Sketch": _profile() + _badge("arrow", _B),
    "Create Form": _cube(15, 15, 10, "#e3d7f7", "#b79ce0", _P)
        + _badge("plus", _P),
    "Derive": _cube(12, 13, 8) + _arrow(19, 20, 27, 26, _O),
    "Extrude": _profile(_B, _L)
        + _arrow(16, 24, 16, 5, _O, 3.5),
    "Press Pull": _cube(16, 19, 9)
        + _arrow(16, 13, 16, 4, _O, 3.5),
    "Revolve": _l(9, 4, 9, 28, _G, 2, "4 3")
        + _r(9, 9, 7, 14, _L, _B, 2, 1)
        + _p("M16 9 C25 10 27 14 26 17 C25 21 21 23 16 23",
             "none", _B, 2.5)
        + _p("M23 7 A11 11 0 0 1 27 14", "none", _O, 2.5)
        + _poly([(27, 18), (24, 12), (29, 12)], _O, _O, 1),
    "Sweep": _p("M6 26 C6 12 14 8 26 8", "none", _G, 2, "4 3")
        + _c(8, 24, 5, _L, _B, 2.5)
        + _c(25, 8, 4, _M, _B, 2),
    "Loft": _e(10, 22, 7, 5, _L, _B, 2.5)
        + _e(22, 10, 5, 7, _M, _B, 2)
        + _l(6, 18, 18, 6, _G, 1.8, "3 2")
        + _l(16, 25, 26, 15, _G, 1.8, "3 2"),
    "Rib": _l(5, 27, 27, 27, _D, 3)
        + _poly([(13, 27), (13, 8), (22, 27)], _M, _B),
    "Web": _l(5, 27, 27, 27, _D, 3)
        + _poly([(9, 27), (16, 9), (23, 27)], _T, _D)
        + _l(16, 9, 16, 27, _W, 2),
    "Emboss": _r(6, 8, 20, 17, _LG, _D, 2, 2)
        + _c(16, 16, 6, _M, _B, 2)
        + _c(16, 16, 2.5, _B, _B, 1),
    "Hole": _cube(16, 17, 10)
        + _e(16, 12, 5, 2.6, _D, _D, 1.5)
        + _arrow(16, 3, 16, 9, _O, 3),
    "Thread": _r(11, 5, 10, 22, _LG, _D, 2, 2)
        + _p("M11 10 L21 13 M11 15 L21 18 M11 20 L21 23",
             "none", _B, 2.5),
    "Box": _cube(16, 16, 11),
    "Cylinder": _e(16, 8, 8, 3.5, _L, _B, 2)
        + _p("M8 8 L8 24 A8 3.5 0 0 0 24 24 L24 8",
             _M, _B, 2),
    "Sphere": _c(16, 16, 11, _M, _B, 2)
        + _e(16, 16, 11, 4, "none", _W, 1.8)
        + _e(16, 16, 4, 11, "none", _W, 1.8),
    "Torus": _c(16, 16, 11, _M, _B, 2)
        + _c(16, 16, 5, _W, _B, 2),
    "Coil": _p("M9 5 C23 7 23 11 9 12 C23 13 23 17 9 18 "
               "C23 19 23 23 9 24", "none", _B, 3),
    "Pipe": _p("M7 27 L7 13 A6 6 0 0 1 13 7 L26 7",
               "none", _M, 7)
        + _p("M7 27 L7 13 A6 6 0 0 1 13 7 L26 7",
             "none", _B, 2),
    "Pattern": "".join(
        _r(5 + 9 * i, 5 + 9 * j, 7, 7,
           _M if (i + j) % 2 else _L, _B, 1.8, 1)
        for i in range(3) for j in range(3)),
    "Mirror": _poly([(5, 9), (13, 6), (13, 26), (5, 23)],
                    _M, _B)
        + _l(16, 4, 16, 28, _O, 2.5, "4 3")
        + _poly([(27, 9), (19, 6), (19, 26), (27, 23)],
                _L, _B),
    "Thicken": _p("M5 20 C11 10 21 10 27 18", "none", _O, 3)
        + _p("M5 25 C11 15 21 15 27 23", "none", _B, 3)
        + _arrow(16, 12, 16, 5, _G, 2.5),
    "Boundary Fill": _p("M7 8 C16 4 25 8 25 16 C25 25 16 28 "
                        "8 24 C4 18 4 12 7 8 Z", _L, _B, 2.5)
        + _dot(16, 16, _O, 3),
    "Create Base Feature": _cube(14, 14, 9)
        + _badge("check", _B),
    "Create PCB": _r(5, 7, 22, 18, "#1e7d4f", _D, 2, 2)
        + _r(12, 12, 8, 8, _D, _W, 1.5, 1)
        + _p("M8 11 L12 11 M8 21 L12 21 M20 11 L24 11 "
             "M20 21 L24 21", "none", _Y, 2),
    "Patch": _p("M6 22 C8 10 20 6 27 12 C24 22 14 27 6 22 Z",
                "#f6cfa8", _O, 2.5)
        + _p("M10 19 C13 13 19 11 23 13", "none", _O, 2,
             "3 2"),
    "Offset": _r(9, 9, 15, 15, "none", _G, 2)
        + _r(6, 6, 21, 21, "none", _O, 2.5, 3)
        + _dot(9, 9, _B, 2.5),
    "Ruled": _l(7, 6, 7, 26, _B, 3)
        + _l(25, 6, 25, 26, _B, 3)
        + "".join(_l(7, 9 + 5 * i, 25, 9 + 5 * i, _O, 1.8)
                  for i in range(4)),
    # -- Modify -------------------------------------------------------
    "Fillet": _p("M6 26 L6 14 A8 8 0 0 1 14 6 L26 6",
                 "none", _B, 4)
        + _p("M6 26 L6 6 L26 6", "none", _G, 1.8, "3 3"),
    "Chamfer": _p("M6 26 L6 13 L13 6 L26 6", "none", _B, 4)
        + _p("M6 13 L6 6 L13 6", "none", _G, 1.8, "3 3"),
    "Shell": _cube(16, 17, 10)
        + _poly([(16, 9), (22, 12), (16, 15), (10, 12)],
                _W, _O, 2),
    "Draft": _poly([(9, 27), (13, 7), (21, 7), (25, 27)],
                   _M, _B)
        + _l(9, 27, 9, 7, _G, 1.8, "3 3"),
    "Scale": _r(5, 17, 11, 11, _L, _B, 2, 1)
        + _r(14, 5, 14, 14, "none", _O, 2.5, 1)
        + _arrow(13, 16, 22, 8, _O, 2.5),
    "Combine": _c(13, 16, 8, _M, _B, 2)
        + '<circle cx="20" cy="16" r="8" fill="#f6cfa8" '
          'fill-opacity="0.75" stroke="%s" '
          'stroke-width="2"/>' % _O,
    "Offset Face": _cube(14, 18, 9)
        + _arrow(21, 11, 27, 5, _O, 3),
    "Replace Face": _cube(14, 16, 9)
        + _badge("arrow", _O),
    "Split Face": _r(6, 7, 20, 18, _L, _B, 2, 2)
        + _p("M16 7 L13 14 L19 18 L15 25", "none", _O, 2.5),
    "Split Body": _poly([(5, 10), (14, 7), (14, 25),
                         (5, 22)], _M, _B)
        + _poly([(27, 10), (18, 7), (18, 25), (27, 22)],
                "#f6cfa8", _O)
        + _l(16, 4, 16, 28, _R, 2, "4 3"),
    "Silhouette Split": _c(16, 16, 10, _L, _B, 2.5)
        + _p("M16 6 A10 10 0 0 1 16 26 Z", _M, _B, 1.5),
    "Move/Copy": _arrow(16, 16, 16, 5, _B, 3)
        + _arrow(16, 16, 16, 27, _B, 3)
        + _arrow(16, 16, 5, 16, _B, 3)
        + _arrow(16, 16, 27, 16, _B, 3),
    "Move": _arrow(8, 24, 24, 8, _B, 3.5)
        + _r(5, 21, 8, 8, _L, _B, 2, 1),
    "Copy": _r(10, 10, 15, 15, _M, _B, 2, 2)
        + _r(6, 6, 15, 15, _L, _D, 2, 2),
    "Align": _l(6, 5, 6, 27, _O, 2.5, "4 3")
        + _r(9, 7, 13, 7, _M, _B, 2, 1)
        + _r(9, 18, 16, 7, _L, _B, 2, 1),
    "Delete": _p("M9 10 L23 10 L21.5 27 L10.5 27 Z",
                 _LG, _R, 2)
        + _l(7, 10, 25, 10, _R, 3)
        + _l(13, 6, 19, 6, _R, 3)
        + _l(14, 14, 14, 23, _G, 2)
        + _l(18, 14, 18, 23, _G, 2),
    "Physical Material": _cube(14, 14, 9)
        + _badge("dot", _T),
    "Appearance": _c(16, 16, 11, _W, _D, 2)
        + _c(12, 12, 3.2, _R, _R, 1)
        + _c(20, 11, 3.2, _Y, _Y, 1)
        + _c(21, 19, 3.2, _B, _B, 1)
        + _c(12, 20, 3.2, _GR, _GR, 1),
    "Manage Materials": _cube(13, 13, 8) + _c(23, 23, 6, _W, _D, 1.8) + _c(21, 21, 2, _R, _R, 1) + _c(25.5, 22, 2, _Y, _Y, 1) + _c(23, 25.5, 2, _B, _B, 1),
    "Change Parameters": _p("M8 25 C8 14 14 8 24 7",
                            "none", _B, 3)
        + _l(8, 25, 24, 25, _G, 2)
        + _dot(15, 13, _O, 3),
    "Trim": _c(10, 9, 4, "none", _D, 2.5)
        + _c(10, 23, 4, "none", _D, 2.5)
        + _l(13, 11, 26, 24, _B, 2.5)
        + _l(13, 21, 26, 8, _O, 2.5),
    "Extend": _l(5, 22, 18, 22, _B, 3.5)
        + _l(18, 22, 27, 22, _O, 2.5, "4 3")
        + _arrow(20, 14, 27, 14, _O, 2.5),
    "Stitch": _poly([(5, 8), (15, 8), (15, 24), (5, 24)],
                    "#f6cfa8", _O)
        + _poly([(17, 8), (27, 8), (27, 24), (17, 24)],
                _L, _B)
        + _p("M13 11 L19 14 M13 17 L19 20", "none", _D, 2),
    "Unstitch": _poly([(4, 8), (13, 8), (13, 24), (4, 24)],
                      "#f6cfa8", _O)
        + _poly([(19, 8), (28, 8), (28, 24), (19, 24)],
                _L, _B)
        + _arrow(14, 16, 18, 16, _R, 2.5),
    "Reverse Normal": _plane(16, 20, 12, 6, "#f6cfa8", _O)
        + _arrow(16, 20, 16, 6, _O, 3),
    "Reduce": _mesh() + _badge("minus", _T),
    "Smooth": _p("M5 22 C10 10 14 26 19 14 C22 8 25 10 27 12",
                 "none", _T, 3)
        + _p("M5 26 L27 26", "none", _G, 2, "3 3"),
    "Remesh": _mesh(_LG, _B) + _badge("arrow", _T),
    "Erase and Fill": _mesh() + _badge("cross", _R),
    "Plane Cut": _mesh() + _l(6, 26, 26, 6, _R, 2.5),
    "Separate": _poly([(5, 9), (13, 7), (13, 25), (5, 23)],
                      _T, _D)
        + _poly([(27, 9), (19, 7), (19, 25), (27, 23)],
                _L, _B)
        + _arrow(14, 16, 18, 16, _O, 2.5),
    "Convert Mesh": _mesh() + _arrow(20, 24, 27, 27, _O, 2.5)
        + _cube(9, 9, 5),
    "Rip": _sheet(_R) + _l(10, 28, 22, 10, _R, 2.5, "4 3"),
    "Unfold": _sheet() + _arrow(20, 14, 27, 8, _O, 2.5),
    "Refold": _sheet() + _arrow(27, 8, 20, 14, _B, 2.5),
    "Create Flat Pattern": _r(5, 9, 22, 15, _LG, _D, 2, 1)
        + _l(12, 9, 12, 24, _B, 2, "4 3")
        + _l(20, 9, 20, 24, _B, 2, "4 3"),
    "Sheet Metal Rules": _sheet() + _gear(24, 24, 4.5),
    "Flange": _sheet(),
    "Bend": _p("M6 26 L18 26 A8 8 0 0 0 26 18 L26 6",
               "none", _B, 5)
        + _p("M6 26 L18 26 A8 8 0 0 0 26 18 L26 6",
             "none", _L, 2),
    "Boss": _r(6, 22, 20, 6, _LG, _D, 2, 1)
        + _c(16, 15, 7, _T, _D, 2)
        + _c(16, 15, 3, _W, _D, 1.8),
    "Snap Fit": _p("M8 27 L8 12 L20 12 L20 18 L14 18 L14 27",
                   _T, _D, 2)
        + _arrow(24, 8, 20, 13, _O, 2.5),
    "Rest": _r(6, 22, 20, 6, _LG, _D, 2, 1)
        + _poly([(11, 22), (16, 10), (21, 22)], _T, _D),
    "Lip": _r(6, 8, 20, 13, _LG, _D, 2, 2)
        + _p("M6 21 C11 27 21 27 26 21", "none", _T, 3.5),
    "Plastic Rules": _cube(13, 13, 8, "#cdeeea", "#7fd1c6", _T)
        + _gear(23, 23, 5),
}

_ICONS.update({
    # -- Assemble -------------------------------------------------------
    "Joint": _c(11, 16, 6, _L, _B, 2.5)
        + _c(21, 16, 6, "#f6cfa8", _O, 2.5)
        + _dot(16, 16, _D, 2.6),
    "As-built Joint": _cube(13, 13, 8) + _badge("check", _O),
    "Joint Origin": _c(16, 16, 4, _O, _D, 2)
        + _l(16, 16, 16, 5, _R, 2.5)
        + _l(16, 16, 26, 21, _GR, 2.5)
        + _l(16, 16, 6, 21, _B, 2.5),
    "Rigid Group": _cube(11, 12, 7)
        + _cube(21, 20, 7, "#f6cfa8", "#f0b27a", _O)
        + _r(4, 4, 24, 24, "none", _G, 1.8, 3),
    "Ground": _cube(16, 13, 8)
        + _l(5, 26, 27, 26, _D, 3)
        + _p("M9 26 L6 30 M16 26 L13 30 M23 26 L20 30",
             "none", _G, 2),
    "Drive Joints": _gear(13, 13, 6) + _gear(23, 23, 4.5, _B),
    "Motion Link": _c(9, 23, 5, _L, _B, 2.5)
        + _c(23, 9, 5, "#f6cfa8", _O, 2.5)
        + _l(12, 20, 20, 12, _D, 2.5, "4 3"),
    "Tangent Relationship": _c(14, 14, 9, _L, _B, 2.5)
        + _l(5, 23, 27, 23, _O, 3)
        + _dot(14, 23, _O, 2.6),
    "Contact Sets": _cube(12, 16, 8)
        + _cube(21, 16, 8, "#f6cfa8", "#f0b27a", _O),
    "Enable Contact Sets": _cube(12, 14, 7)
        + _cube(21, 14, 7, "#f6cfa8", "#f0b27a", _O)
        + _badge("check", _GR),
    # -- Configure ------------------------------------------------------
    "Configure Component": _cube(13, 13, 8) + _gear(23, 23, 5),
    "Configuration Table": _table(),
    # -- Construct ------------------------------------------------------
    "Offset Plane": _plane(16, 21, 12, 6, _LG, _G)
        + _plane(16, 12, 12, 6)
        + _arrow(27, 20, 27, 12, _O, 2.5),
    "Plane at Angle": _plane(15, 21, 12, 6, _LG, _G)
        + _poly([(8, 22), (24, 10), (27, 16), (11, 27)],
                _L, _B)
        + _p("M24 21 A9 9 0 0 0 21 13", "none", _O, 2.5),
    "Tangent Plane": _c(15, 18, 9, _M, _B, 2)
        + _poly([(7, 10), (25, 5), (27, 11), (9, 16)],
                "#f6cfa8", _O),
    "Midplane": _r(6, 7, 7, 18, _M, _B, 2, 1)
        + _r(19, 7, 7, 18, _L, _B, 2, 1)
        + _plane(16, 16, 4, 10, "#f6cfa8", _O),
    "Axis Through Cylinder": _e(16, 8, 8, 3.5, _L, _B, 2)
        + _p("M8 8 L8 24 A8 3.5 0 0 0 24 24 L24 8",
             _M, _B, 2)
        + _axis(16, 3, 16, 29),
    "Axis Perpendicular": _plane(16, 22, 12, 6)
        + _axis(16, 22, 16, 5),
    "Axis Through Two Planes": _plane(11, 11, 9, 5)
        + _plane(21, 22, 9, 5, "#f6cfa8", _O)
        + _axis(11, 11, 21, 22),
    "Axis Through Two Points": _axis(7, 25, 25, 7)
        + _dot(12, 20, _B, 3) + _dot(20, 12, _B, 3),
    "Axis Through Edge": _cube(15, 18, 9)
        + _axis(5, 13.5, 25, 4),
    "Point at Vertex": _poly([(7, 25), (16, 7), (25, 25)],
                             _L, _B)
        + _dot(16, 7, _O, 3.5),
    "Point Through Two Edges": _l(6, 6, 26, 26, _B, 3)
        + _l(6, 26, 26, 6, _G, 3)
        + _dot(16, 16, _O, 3.5),
    "Point Through Three Planes": _plane(16, 10, 11, 5)
        + _plane(11, 21, 9, 5, "#f6cfa8", _O)
        + _plane(22, 21, 9, 5, _LG, _G)
        + _dot(16, 17, _R, 3),
    "Point at Center": _c(16, 16, 10, _L, _B, 2.5)
        + _dot(16, 16, _O, 3.5),
    "Point at Edge and Plane": _plane(16, 21, 12, 6)
        + _l(8, 6, 24, 20, _B, 3)
        + _dot(19, 16, _O, 3.5),
    "Point Along Path": _p("M6 25 C12 8 20 24 26 8",
                           "none", _B, 3)
        + _dot(16, 17, _O, 3.5),
    # -- Inspect --------------------------------------------------------
    "Measure": _ruler() + _l(7, 8, 7, 11, _O, 2.5) + _l(25, 8, 25, 11, _O, 2.5) + _l(7, 9.5, 25, 9.5, _O, 2),
    "Interference": _cube(12, 16, 8)
        + _cube(20, 16, 8, "#f8d7d7", "#e5a3a3", _R)
        + _badge("cross", _R, 25, 8),
    "Curvature Comb Analysis": _p("M5 24 C11 10 21 10 27 22",
                                  "none", _B, 3)
        + "".join(_l(x, 24 - (x - 5) * (27 - x) / 14.0,
                     x, 27, _O, 1.8)
                  for x in (9, 13, 17, 21, 25)),
    "Draft Analysis": _poly([(9, 27), (13, 7), (21, 7),
                             (25, 27)], _M, _B)
        + _magnifier(_O, 22, 22, 6),
    "Zebra Analysis": _c(16, 16, 11, _W, _D, 2.5)
        + _p("M7 10 C13 14 19 10 25 13 M6 17 C12 21 20 17 "
             "26 20 M8 24 C13 27 19 24 24 26",
             "none", _D, 2.5),
    "Curvature Map Analysis": _p("M6 22 C8 10 20 6 27 12 "
                                 "C24 22 14 27 6 22 Z",
                                 _M, _B, 2)
        + _p("M11 19 C13 13 19 11 23 13", "none", _R, 2.5)
        + _p("M13 22 C15 17 19 15 22 17", "none", _Y, 2.5),
    "Accessibility Analysis": _c(16, 8, 4, _B, _D, 2)
        + _p("M16 12 L16 20 M9 15 L23 15 M16 20 L11 28 "
             "M16 20 L21 28", "none", _B, 3),
    "Section Analysis": _cube(15, 16, 10)
        + _poly([(6, 26), (26, 6), (28, 10), (10, 28)],
                "#f6cfa8", _O)
        + _l(6, 26, 26, 6, _R, 2),
    "Center of Mass": _cube(16, 16, 10)
        + _c(16, 16, 6, "none", _O, 2.5)
        + _dot(16, 16, _O, 2.6)
        + _p("M16 6 L16 11 M16 21 L16 26 M6 16 L11 16 "
             "M21 16 L26 16", "none", _O, 2),
    "Component Color Cycling": _cube(13, 13, 8)
        + _p("M24 8 A9 9 0 1 1 23 24", "none", _O, 2.5)
        + _poly([(24, 4), (27, 9), (21, 9)], _O, _O, 1),
    "Assembly diagnostics": _cube(13, 13, 8)
        + _magnifier(_R, 22, 22, 6),
    # -- Insert ---------------------------------------------------------
    "Insert Component": _cube(13, 15, 8)
        + _arrow(27, 8, 19, 14, _GR, 3),
    "Insert Fastener": _poly([(11, 6), (21, 6), (24, 11),
                              (21, 16), (11, 16), (8, 11)],
                             _LG, _D, 2)
        + _c(16, 11, 3, _W, _D, 1.8)
        + _p("M13.5 16 L18.5 16 L17.5 27 L14.5 27 Z",
             _G, _D, 2)
        + _p("M13.5 20 L18.5 22 M14 24 L18 26",
             "none", _D, 2),
    "Decal": _cube(14, 16, 9)
        + _c(20, 12, 6, _Y, _O, 2)
        + _p("M17 12 L23 12 M20 9 L20 15", "none", _O, 2),
    "Canvas": _r(6, 7, 20, 18, _W, _D, 2, 1)
        + _c(12, 13, 3, _Y, _O, 1.5)
        + _poly([(7, 24), (15, 15), (20, 20), (23, 17),
                 (25, 24)], _M, _B),
    "Insert Image": _r(6, 7, 20, 18, _W, _D, 2, 1)
        + _c(12, 13, 3, _Y, _O, 1.5)
        + _poly([(7, 24), (14, 16), (19, 21), (22, 18),
                 (25, 24)], _GR, _D)
        + _badge("plus", _B, 25, 8),
    "Insert Mesh": _mesh() + _badge("plus", _T, 25, 8),
    "Insert SVG": _page() + _p("M11 22 C14 12 18 22 21 12",
                               "none", _O, 2.5)
        + _dot(11, 22, _B, 2.2) + _dot(21, 12, _B, 2.2),
    "Insert DXF": _page()
        + _p("M11 11 L21 11 L21 21 L11 21 Z M11 11 L21 21",
             "none", _B, 2.2),
    "Insert McMaster-Carr Component": _gear(14, 14, 7, _B)
        + _badge("plus", _O),
    "Insert a manufacturer part": _gear(14, 14, 7, _G)
        + _badge("arrow", _B),
    "Insert TraceParts Component": _cube(13, 13, 8)
        + _badge("arrow", _T),
    "Project / Include": _profile()
        + _arrow(16, 5, 16, 12, _O, 3),
    # -- Select ---------------------------------------------------------
    "Selection Filters": _poly([(7, 7), (25, 7), (19, 16),
                                (19, 25), (13, 28), (13, 16)],
                               _L, _B),
    "Selection Sets": _r(5, 9, 14, 14, _M, _B, 2, 2)
        + _r(13, 5, 14, 14, "none", _O, 2.5, 2),
    # -- Mesh / sheet / plastic create leftovers ------------------------
    "Create Mesh Section Sketch": _mesh()
        + _l(6, 20, 26, 12, _R, 2.5, "4 3"),
    "Create Face Groups": _mesh() + _badge("plus", _T),
    "Generate Face Groups": _mesh(_LG, _B)
        + _badge("check", _T),
    "Direct Edit": _mesh() + _arrow(22, 22, 28, 28, _O, 3),
    "Export Mesh": _mesh() + _arrow(16, 14, 16, 4, _O, 3),
    # -- Manage / Utilities / Automation --------------------------------
    "Modern Display settings": _gear(16, 16, 8, _B),
    "Settings": _gear(16, 16, 8, _B),
    "Key map": _r(5, 9, 22, 14, _LG, _D, 2, 2)
        + "".join(_r(8 + 5 * i, 12, 4, 4, _W, _G, 1.2, 1)
                  for i in range(4))
        + _r(10, 18, 12, 3, _W, _G, 1.2, 1),
    "Command palette": _r(6, 8, 20, 16, _W, _D, 2, 2)
        + _p("M10 13 L14 16 L10 19", "none", _B, 2.5)
        + _l(16, 20, 22, 20, _O, 2.5),
    "Versions": _page(7, 5, 15, 22)
        + _p("M22 12 A8 8 0 1 1 21 24", "none", _O, 2.5)
        + _poly([(22, 8), (25, 13), (19, 13)], _O, _O, 1),
    "Macros": _p("M11 8 L6 16 L11 24 M21 8 L26 16 L21 24",
                 "none", _B, 3)
        + _l(18, 7, 14, 25, _O, 2.5),
    "Bill of materials": _table(6, 6, 20, 20, _T),
    "3D Print": _r(7, 5, 18, 6, _LG, _D, 2, 1)
        + _l(16, 11, 16, 16, _O, 3)
        + _cube(16, 22, 6)
        + _l(6, 29, 26, 29, _D, 2.5),
    "Scripts and Add-Ins": _p("M11 8 L6 16 L11 24 "
                              "M21 8 L26 16 L21 24",
                              "none", _G, 3)
        + _badge("plus", _B),
    # -- Sketch create ----------------------------------------------------
    "Line": _l(7, 25, 25, 7, _B, 3)
        + _dot(7, 25, _O, 3) + _dot(25, 7, _O, 3),
    "Rectangle": _r(7, 10, 18, 13, _L, _B, 2.5, 1)
        + _dot(7, 10, _O, 2.6) + _dot(25, 23, _O, 2.6),
    "Circle": _c(16, 16, 10, _L, _B, 2.5)
        + _dot(16, 16, _O, 2.6),
    "Arc": _p("M7 24 A12 12 0 0 1 25 10", "none", _B, 3)
        + _dot(7, 24, _O, 3) + _dot(25, 10, _O, 3),
    "Polygon": _poly([(16, 6), (26, 13), (22, 25),
                      (10, 25), (6, 13)], _L, _B, 2.5),
    "Ellipse": _e(16, 16, 11, 7, _L, _B, 2.5)
        + _dot(12, 16, _O, 2.4) + _dot(20, 16, _O, 2.4),
    "Slot": _r(6, 12, 20, 9, _L, _B, 2.5, 4.5)
        + _dot(11, 16.5, _O, 2.4) + _dot(21, 16.5, _O, 2.4),
    "Spline": _p("M6 24 C10 8 16 26 21 12 C23 7 25 8 26 9",
                 "none", _B, 3)
        + _dot(6, 24, _O, 2.8) + _dot(15, 18, _O, 2.8)
        + _dot(26, 9, _O, 2.8),
    "Conic Curve": _p("M7 25 C10 12 18 7 26 7", "none", _P, 3)
        + _l(7, 25, 7, 7, _G, 1.8, "3 3")
        + _l(7, 7, 26, 7, _G, 1.8, "3 3")
        + _dot(7, 25, _O, 2.8),
    "Point": _c(16, 16, 4, _O, _D, 2)
        + _p("M16 5 L16 10 M16 22 L16 27 M5 16 L10 16 "
             "M22 16 L27 16", "none", _G, 2),
    "Text": _p("M8 9 L24 9 M16 9 L16 25", "none", _B, 3.5),
    "Centreline": _l(5, 16, 27, 16, _O, 2.5, "7 3 2 3")
        + _r(9, 8, 14, 16, "none", _G, 1.8, 1),
    "Circular Pattern": "".join(
        _c(16 + 9 * math.cos(i * math.pi / 3),
           16 + 9 * math.sin(i * math.pi / 3), 3.4,
           _M, _B, 1.8) for i in range(6))
        + _dot(16, 16, _O, 2.6),
    "Rectangular Pattern": "".join(
        _c(9 + 7 * i, 9 + 7 * j, 2.8, _M, _B, 1.8)
        for i in range(3) for j in range(3)),
    # -- Sketch modify ----------------------------------------------------
    "Break": _l(6, 22, 14, 14, _B, 3.5)
        + _l(19, 12, 26, 6, _O, 3.5)
        + _dot(16, 13, _R, 3),
    "Sketch Scale": _r(6, 16, 10, 10, _L, _B, 2, 1)
        + _r(15, 6, 12, 12, "none", _O, 2.5, 1)
        + _arrow(14, 15, 22, 9, _O, 2.5),
    # -- Constraints --------------------------------------------------------
    "Coincident": _l(6, 26, 20, 12, _B, 3)
        + _l(26, 26, 12, 12, _G, 3)
        + _c(16, 16, 4.5, _O, _D, 2),
    "Parallel": _l(11, 6, 7, 26, _B, 3.5)
        + _l(23, 6, 19, 26, _B, 3.5)
        + _p("M12 15 L16 12 L13 19", "none", _O, 2),
    "Perpendicular": _l(9, 6, 9, 24, _B, 3.5)
        + _l(9, 24, 27, 24, _B, 3.5)
        + _r(9, 17, 7, 7, "none", _O, 2, 0),
    "Horizontal/Vertical": _l(6, 22, 22, 22, _B, 3.5)
        + _l(22, 22, 22, 7, _O, 3.5)
        + _dot(22, 22, _D, 2.6),
    "Equal": _l(8, 12, 24, 12, _B, 3.5)
        + _l(8, 21, 24, 21, _B, 3.5)
        + _p("M14 9 L16 15 M14 18 L16 24", "none", _O, 2),
    "Midpoint": _l(6, 22, 26, 10, _B, 3.5)
        + _poly([(16, 10), (21, 16), (11, 16)], _O, _D, 1.5),
    "Symmetry": _poly([(6, 10), (13, 16), (6, 24)], _M, _B)
        + _l(16, 5, 16, 27, _O, 2.5, "4 3")
        + _poly([(26, 10), (19, 16), (26, 24)], _L, _B),
    "Tangent": _c(15, 15, 9, _L, _B, 2.5)
        + _l(5, 24, 27, 24, _O, 3)
        + _dot(15, 24, _O, 2.6),
    "Concentric": _c(16, 16, 11, "none", _B, 2.5)
        + _c(16, 16, 6.5, "none", _M, 2.5)
        + _dot(16, 16, _O, 2.6),
    "Fix/UnFix": _r(10, 15, 12, 10, _Y, _D, 2, 2)
        + _p("M13 15 L13 11 A3.5 3.5 0 0 1 20 11 L20 15",
             "none", _D, 2.5)
        + _dot(16, 20, _D, 2.2),
    "Collinear": _l(5, 22, 14, 16, _B, 3.5)
        + _l(18, 14, 27, 8, _B, 3.5)
        + _l(5, 22, 27, 8, _O, 1.8, "3 3"),
    "Curvature": _p("M6 24 C12 8 20 24 26 9", "none", _P, 3)
        + _l(16, 17, 16, 6, _O, 2, "3 2")
        + _dot(16, 17, _O, 2.6),
    # -- Dimensions ---------------------------------------------------------
    "Dimension": _l(7, 16, 25, 16, _B, 2.5)
        + _poly([(7, 16), (12, 13), (12, 19)], _B, _B, 1)
        + _poly([(25, 16), (20, 13), (20, 19)], _B, _B, 1)
        + _l(7, 8, 7, 24, _G, 2) + _l(25, 8, 25, 24, _G, 2),
    "Sketch Dimension": _profile()
        + _l(7, 28, 25, 28, _B, 2.5)
        + _poly([(7, 28), (11, 26), (11, 30)], _B, _B, 1)
        + _poly([(25, 28), (21, 26), (21, 30)], _B, _B, 1),
    "Toggle Driving": _l(6, 12, 26, 12, _B, 2.5)
        + _r(8, 19, 16, 7, _LG, _D, 2, 3.5)
        + _c(20, 22.5, 3, _GR, _D, 1.5),
    "Clean Up Sketch": _profile()
        + _p("M22 4 L24 9 L29 11 L24 13 L22 18 L20 13 "
             "L15 11 L20 9 Z", _Y, _O, 1.5),
    "Finish Sketch": _finish(),
    # -- Application bar ----------------------------------------------------
    "Data panel": _r(5, 6, 22, 20, _W, _D, 2, 2)
        + "".join(_r(8 + 6 * i, 9 + 6 * j, 4.5, 4.5,
                     _M if (i + j) % 2 else _L, _B, 1.2, 1)
                  for i in range(3) for j in range(3)),
    "File": _page(9, 4, 15, 24)
        + _l(13, 13, 20, 13, _G, 2) + _l(13, 18, 20, 18, _G, 2),
    "New": _page(9, 4, 15, 24) + _badge("plus", _GR),
    "Open": _p("M5 11 L13 11 L16 15 L27 15 L25 26 L7 26 Z",
               _Y, _D, 2)
        + _l(5, 11, 5, 26, _D, 2),
    "Save": _r(7, 6, 18, 20, _B, _D, 2, 2)
        + _r(11, 6, 10, 8, _W, _D, 1.8, 1)
        + _r(11, 17, 10, 9, _L, _D, 1.8, 1),
    "Save As": _r(6, 6, 16, 18, _B, _D, 2, 2)
        + _r(10, 6, 8, 7, _W, _D, 1.5, 1)
        + _badge("arrow", _O),
    "Export": _page(8, 8, 14, 20)
        + _arrow(20, 18, 27, 8, _O, 3),
    "Undo": _p("M13 9 L7 15 L13 21", "none", _B, 3.5)
        + _p("M8 15 L19 15 A6 6 0 0 1 19 27 L13 27",
             "none", _B, 3),
    "Redo": _p("M19 9 L25 15 L19 21", "none", _B, 3.5)
        + _p("M24 15 L13 15 A6 6 0 0 0 13 27 L19 27",
             "none", _B, 3),
    "Home": _poly([(6, 16), (16, 7), (26, 16)], _O, _D)
        + _r(10, 15, 12, 11, _L, _D, 2, 1)
        + _r(14, 20, 4.5, 6, _B, _D, 1.5, 1),
    "Workspace": _cube(16, 15, 9)
        + _p("M11 27 L16 30 L21 27", "none", _O, 2.5),
    "Help": _c(16, 16, 11, _L, _B, 2.5)
        + _p("M13 12 A3.5 3.5 0 1 1 16 17 L16 20",
             "none", _B, 3)
        + _dot(16, 24, _B, 2),
    "Document": _cube(16, 16, 10),
    "New document": _page(8, 5, 15, 22) + _plus(24, 24, _GR, 5, 3),
    "Close": _l(10, 10, 22, 22, _G, 3)
        + _l(22, 10, 10, 22, _G, 3),
    # -- Marking menu ---------------------------------------------------------
    "Repeat": _p("M24 10 A10 10 0 1 0 26 19", "none", _B, 3)
        + _poly([(24, 4), (27, 11), (20, 10)], _B, _B, 1),
    "OK": _c(16, 16, 11, _GR, _GR, 2)
        + _p("M10.5 16.5 L14.5 20.5 L22 11.5", "none", _W, 3.5),
    "Cancel": _c(16, 16, 11, _LG, _G, 2)
        + _l(12, 12, 20, 20, _R, 3)
        + _l(20, 12, 12, 20, _R, 3),
    "Pan": _p("M11 27 L11 15 C11 12 14 12 14 15 L14 10 "
              "C14 7 17 7 17 10 L17 9 C17 6 20 6 20 9 "
              "L20 12 C20 9 23 10 23 13 L23 20 C23 25 "
              "20 28 16 28 C13 28 11 27 11 27 Z", _L, _B, 2)
        + _p("M11 19 C8 17 6 19 8 22 L11 24", "none", _B, 2),
    "Zoom": _magnifier(_B, 14, 14, 8) + _plus(14, 14, _B, 4, 2.5),
    "Constrained Orbit": _c(16, 16, 5, _M, _B, 2)
        + _e(16, 16, 12, 5.5, "none", _O, 2.5),
    "Show All": _e(16, 16, 12, 7, _L, _B, 2.5)
        + _c(16, 16, 4, _B, _D, 1.5),
    "Show": _e(16, 16, 11, 6.5, _W, _G, 2.5)
        + _c(16, 16, 3.5, _G, _D, 1.5),
    "Hide": _e(16, 16, 11, 6.5, _LG, _G, 2.5)
        + _c(16, 16, 3.5, _G, _G, 1.5)
        + _l(7, 25, 25, 7, _R, 3),
    "Isolate": _cube(16, 16, 8)
        + _r(4, 4, 24, 24, "none", _O, 2.5, 3),
    "Remove": _c(16, 16, 11, _LG, _R, 2.5)
        + _l(10, 16, 22, 16, _R, 3.5),
    "Unisolate": _cube(12, 14, 7)
        + _cube(21, 19, 6, _LG, _G, _G)
        + _badge("check", _GR, 25, 8),
})


_ICONS.update({
    # -- UI-10 remaining tabs -------------------------------------------
    "Fold": _p("M6 26 L18 26 A8 8 0 0 0 26 18 L26 6",
               "none", _T, 5)
        + _arrow(20, 8, 26, 14, _O, 2.5),
    "Preferences": _page(6, 4, 15, 24) + _gear(22, 22, 5, _B),
    "Customize": _r(6, 6, 20, 20, _LG, _D, 2, 2)
        + _l(6, 13, 26, 13, _B, 2.5)
        + _l(6, 20, 26, 20, _G, 2.5)
        + _dot(12, 13, _O, 3) + _dot(20, 20, _O, 3),
    "Spreadsheet": _table(6, 6, 20, 20, _T)
        + _l(6, 19, 26, 19, _G, 1.8),
    "Check Geometry": _cube(14, 14, 9)
        + _badge("check", _T),
    "Record Macro": _c(16, 16, 11, _W, _D, 2)
        + _c(16, 16, 6, _R, _R, 1),
    "Run Macro": _c(16, 16, 11, _W, _D, 2)
        + _poly([(13, 10), (23, 16), (13, 22)], _GR, _D),
})

_ICONS.update({
    # -- UI-11 assembly chrome --------------------------------------
    "Show Joint Origins": _c(16, 16, 4, _O, _D, 2)
        + _l(16, 3, 16, 10, _B, 2.5) + _l(16, 22, 16, 29, _B, 2.5)
        + _l(3, 16, 10, 16, _G, 2.5) + _l(22, 16, 29, 16, _G, 2.5)
        + _dot(16, 16, _W, 1.8),
    "Suppress Joints": _c(12, 16, 6, _L, _B, 2.5)
        + _c(21, 16, 6, _LG, _G, 2.5) + _badge("minus", _R),
    "Pattern Component": _cube(10, 11, 6)
        + _cube(22, 11, 6, _LG, _G, _G)
        + _cube(10, 23, 6, _LG, _G, _G) + _cube(22, 23, 6),
    "Mirror Component": _poly([(4, 10), (11, 7), (11, 25), (4, 22)],
                              _M, _D, 2)
        + _l(16, 4, 16, 28, _O, 2.5, "4 3")
        + _poly([(28, 10), (21, 7), (21, 25), (28, 22)],
                _LG, _G, 2),
    "Exploded View": _cube(16, 20, 8)
        + _cube(9, 9, 5, _LG, _G, _G) + _cube(24, 8, 5)
        + _arrow(13, 14, 10, 11, _O, 2)
        + _arrow(20, 13, 23, 11, _O, 2),
    "Snapshot": _r(4, 10, 24, 16, _LG, _D, 2, 3)
        + _r(11, 6, 10, 5, _G, _D, 2, 2)
        + _c(16, 18, 5, _L, _B, 2.5) + _dot(25, 13, _O, 1.8),
    "Isolate Component": _cube(16, 16, 8)
        + _r(3, 3, 26, 26, "none", _O, 2.5, 3)
        + _badge("dot", _B, 25, 8),
    "Bill of Materials": _table(5, 5, 22, 22, _B)
        + _l(5, 16, 27, 16, _O, 2),
    "Assembly Diagnostics": _cube(13, 14, 8)
        + _magnifier(_O, 20, 20, 6),
    "Simulation": _cube(11, 16, 7)
        + _p("M18 8 A10 10 0 1 1 18 24", "none", _O, 2.5)
        + _poly([(18, 4), (24, 9), (16, 11)], _O, _O, 1),
})


_ICONS.update({
    # -- UI-12 timeline chrome ------------------------------------
    "Pocket": _cube(16, 18, 10)
        + _r(11, 8, 10, 8, _W, _R, 2, 1)
        + _arrow(16, 3, 16, 7, _R, 3),
    "Groove": _l(9, 4, 9, 28, _G, 2, "4 3")
        + _r(9, 9, 8, 14, _LG, _D, 2, 1)
        + _p("M17 13 L25 13 L25 19 L17 19 Z", _W, _R, 2)
        + _p("M23 7 A11 11 0 0 1 27 14", "none", _O, 2.5),
    "Rename": _r(5, 9, 22, 14, _W, _D, 2, 2)
        + _l(9, 16, 17, 16, _B, 2.5)
        + _p("M20 20 L27 8 L29 10 L22 22 L19 23 Z",
             _Y, _D, 1.8),
    "Timeline start": _l(8, 7, 8, 25, _D, 3.5)
        + _poly([(26, 7), (12, 16), (26, 25)], _B, _D),
    "Timeline back": _poly([(24, 7), (10, 16), (24, 25)],
                           _B, _D),
    "Timeline play": _poly([(11, 7), (26, 16), (11, 25)],
                           _GR, _D),
    "Timeline pause": _r(9, 7, 5, 18, _O, _D, 2, 1)
        + _r(19, 7, 5, 18, _O, _D, 2, 1),
    "Timeline forward": _poly([(8, 7), (22, 16), (8, 25)],
                              _B, _D),
    "Timeline end": _poly([(6, 7), (20, 16), (6, 25)],
                          _B, _D)
        + _l(24, 7, 24, 25, _D, 3.5),
    "End marker": _l(10, 4, 10, 28, _D, 3)
        + _poly([(10, 5), (27, 10), (10, 16)], _O, _D),
})


_ICONS.update({
    # -- Manage / Utilities / Automation tab correction -----
    # Panels from the owner's screenshots; original drawings
    # in the same flat blue/grey/orange language.
    "Assign Material": _cube(13, 14, 9)
        + _poly([(19, 19), (28, 19), (28, 28), (19, 28)],
                _O, _D)
        + _dot(22, 22, _W, 1.8),
    "Assign Appearance": _c(14, 15, 10, _W, _D, 2)
        + _c(10, 11, 3, _R, _R, 1)
        + _c(18, 10, 3, _Y, _Y, 1)
        + _c(19, 18, 3, _T, _T, 1)
        + _badge("check", _B),
    "Mark Released": _page(7, 4, 15, 24)
        + _l(11, 11, 19, 11, _G, 2)
        + _l(11, 16, 19, 16, _G, 2)
        + _badge("check", _GR),
    "Nest Parts": _r(4, 5, 24, 22, _LG, _D, 2, 1)
        + _r(7, 8, 9, 8, _M, _B, 1.8, 1)
        + _r(18, 8, 7, 12, _O, _D, 1.8, 1)
        + _r(7, 19, 14, 5, _L, _B, 1.8, 1),
    "Carbon Footprint": _c(15, 16, 11, _L, _B, 2)
        + _e(15, 16, 5, 11, "none", _B, 1.6)
        + _l(4, 16, 26, 16, _B, 1.6)
        + _p("M21 24 C25 20 28 21 28 21 C28 25 25 28 "
             "21 27 Z", _GR, _D, 1.6),
    "Create PMI": _cube(12, 18, 8)
        + _l(18, 8, 27, 8, _O, 2.5)
        + _l(18, 5, 18, 11, _O, 2)
        + _l(27, 5, 27, 11, _O, 2)
        + _r(17, 13, 11, 7, _W, _D, 1.8, 1),
    "Annotation Label": _poly(
        [(6, 8), (20, 8), (27, 15), (20, 24), (6, 24)],
        _Y, _D)
        + _dot(11, 13, _W, 2.2)
        + _l(11, 18, 20, 18, _D, 2),
    "Save to FBX File": _page(6, 4, 16, 24)
        + _cube(14, 17, 6)
        + _arrow(20, 22, 26, 27, _O, 2.5),
    "System Modeler": _r(4, 6, 10, 8, _M, _B, 2, 2)
        + _r(19, 6, 10, 8, _LG, _G, 2, 2)
        + _r(11, 20, 11, 8, _O, _D, 2, 2)
        + _l(14, 10, 19, 10, _D, 2)
        + _l(9, 14, 13, 20, _D, 2)
        + _l(24, 14, 20, 20, _D, 2),
})


def icon_names():
    """Every plain tool name with a drawn icon, sorted."""
    return tuple(sorted(_ICONS))


def has_icon(name):
    return name in _ICONS


def icon_svg(name):
    """Full SVG document for ``name``, or None."""
    body = _ICONS.get(name)
    if body is None:
        return None
    return ('<svg xmlns="http://www.w3.org/2000/svg" '
            'viewBox="0 0 32 32" width="32" height="32">'
            + body + "</svg>")


# Rendered sizes: the menu / application-bar size, the
# compact ribbon sizes, the large ribbon size, and one
# larger step so high-density displays stay crisp.
_SIZES = (16, 22, 24, 28, 32, 48)
_CACHE = {}


def drawn_icon(name):
    """QIcon for ``name`` rendered at every used size, or
    None when the name has no drawn icon (the caller then
    keeps its earlier icon).  Cached: one icon per name."""
    if name in _CACHE:
        return _CACHE[name]
    svg = icon_svg(name)
    if svg is None:
        return None
    try:
        from PySide import QtCore, QtGui
        from PySide6.QtSvg import QSvgRenderer

        renderer = QSvgRenderer(
            QtCore.QByteArray(svg.encode("utf-8")))
        if not renderer.isValid():
            return None
        icon = QtGui.QIcon()
        for size in _SIZES:
            image = QtGui.QImage(
                size, size, QtGui.QImage.Format_ARGB32)
            image.fill(QtCore.Qt.transparent)
            painter = QtGui.QPainter(image)
            painter.setRenderHint(QtGui.QPainter.Antialiasing)
            renderer.render(painter)
            painter.end()
            icon.addPixmap(QtGui.QPixmap.fromImage(image))
        if icon.isNull():
            return None
    except Exception:
        return None
    _CACHE[name] = icon
    return icon


def rendered_pixel_count(name, size=16):
    """Opaque-ish pixel count of the icon rendered at
    ``size`` -- a cheap readability floor for gates (a
    blank or hairline icon at menu size fails it), or -1
    when the name has no icon."""
    icon = drawn_icon(name)
    if icon is None:
        return -1
    try:
        from PySide import QtCore

        image = icon.pixmap(size, size).toImage()
        count = 0
        for y in range(image.height()):
            for x in range(image.width()):
                if image.pixelColor(x, y).alpha() > 40:
                    count += 1
        return count
    except Exception:
        return -1
