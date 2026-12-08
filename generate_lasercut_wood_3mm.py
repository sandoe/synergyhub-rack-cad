#!/usr/bin/env python3
"""
SynergyHub Rack CAD — 3.0 mm Laser-Cut Birch Plywood (Panel A, C & D, Glue-Free)
================================================================================
Generates glue-free (limfri) 3.0 mm plywood panels: every tab lands in a CLOSED,
pulled-in through-mortise (floor at Y = 2.50..5.50 mm, side walls 3.00 mm inside the
rear-wall edges) and each tray is locked with 4x M3x12 captive-nut T-slot corner bolts.
Panels:
  - Panel A (2U): FortiGate 30G + FortiSwitch 108F + 2x Raspberry Pi 5 (with A8_RPi_Mid_Shelf)
  - Panel C (1U): UniFi Cloud Gateway Fiber (UCG-Fiber)
  - Panel D (1U): Optical Data Diode (RPi TX -> 2x MC210CS -> Splitter -> RPi RX)
  - Kerf Test Comb (2.60 .. 3.20 mm slots) for pre-cut 3 mm plywood calibration

NOTE: Panel B (4U DIN with 230V AC / 24V DC PSU + din-rail) is intentionally kept
in sheet metal for electrical and thermal safety and is NOT exported in wood.

Outputs in rack-cad/lasercut-wood-3mm/ (sized <= 580 x 355 mm for FLUX Beambox Pro 600 x 375 mm):
  - panel_a_2u_wood_3mm_ark1.dxf
  - panel_a_2u_wood_3mm_ark2.dxf
  - panel_c_1u_wood_3mm.dxf
  - panel_d_1u_wood_3mm.dxf
  - kerf_test_comb_3mm.dxf
  - panel_a_wood_3mm_assembled.step
  - panel_c_wood_3mm_assembled.step
  - panel_d_wood_3mm_assembled.step
  - lasercut_wood_3mm_guide.png
  - lasercut_wood_3mm_guide.pdf

Run inside FreeCAD Docker:
  docker run --rm -v $(pwd):/work kugleramme-freecad:latest python3 /work/generate_lasercut_wood_3mm.py
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import FreeCAD as App
import Part
import ezdxf
from ezdxf.enums import TextEntityAlignment

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon as MplPolygon, Circle as MplCircle
from mpl_toolkits.mplot3d.art3d import Poly3DCollection


# ---------------------------------------------------------------------------
# Parametric Wood & Kerf Constants
# ---------------------------------------------------------------------------
T_WOOD = 3.00        # Birch plywood nominal thickness (mm)
KERF = 0.10          # Laser beam kerf compensation (mm)


def slot_w(nom: float = T_WOOD, kerf: float = KERF) -> float:
    """Slot width for wood thickness/tab length after kerf compensation."""
    return nom - kerf


def tab_w(nom: float, kerf: float = KERF) -> float:
    """Tab length after kerf compensation."""
    return nom + kerf


# ---------------------------------------------------------------------------
# EIA-310 19-inch Rack & Exact Cutout Dimensions
# ---------------------------------------------------------------------------
PANEL_W = 482.60
RAIL_OPENING = 450.00
HOLE_X_SPACING = 465.10
X_HOLE_L = 8.75
X_HOLE_R = 473.85

U1_H = 43.65
U1_SLOT_Y = [5.95, 37.70]

U2_H = 88.10
U2_SLOT_Y = [5.95, 37.70, 50.40, 82.15]

SLOT_L = 10.50
SLOT_H = 7.00

TRAY_X0 = 18.80
TRAY_X1 = 463.80
TRAY_OUT_W = 445.00   # TRAY_X1 - TRAY_X0

# ---------------------------------------------------------------------------
# Limfri samling (glue-free): pulled-in closed mortises + M3 T-slot corner locks
# ---------------------------------------------------------------------------
Y_FLOOR = 2.50                     # Floor underside -> floor occupies Y in [2.50, 5.50]
Y_FLOOR_TOP = Y_FLOOR + T_WOOD     # 5.50
SIDE_INSET = 3.00                  # Side walls pulled inward from rear-wall outer edges
SW_L_X0 = TRAY_X0 + SIDE_INSET     # 21.80
SW_L_X1 = SW_L_X0 + T_WOOD         # 24.80
SW_R_X1 = TRAY_X1 - SIDE_INSET     # 460.80
SW_R_X0 = SW_R_X1 - T_WOOD         # 457.80
SW_L_XC = SW_L_X0 + T_WOOD / 2.0   # 23.30 (M3 bolt axis, left)
SW_R_XC = SW_R_X0 + T_WOOD / 2.0   # 459.30 (M3 bolt axis, right)

M3_HOLE_DIA = 3.20                 # M3 clearance hole in faceplate / rear wall
TSLOT_SHANK_H = 3.20               # T-slot shank height (M3 shank)
TSLOT_DEPTH = 11.00                # T-slot depth from mating edge (M3x12 - 3 mm plate = 9 mm)
TSLOT_NUT_H = 5.60                 # M3 hex nut pocket height (5.5 AF + clearance)
TSLOT_NUT_U0 = 5.50                # Nut pocket start from mating edge
TSLOT_NUT_U1 = 8.00                # Nut pocket end from mating edge (2.5 mm wide)
BOLT_Y_2U = 42.0                   # Bolt height on Panel A (2U)
BOLT_Y_1U = 22.5                   # Bolt height on Panels C & D (1U)

# Panel A (2U) Cutouts & Holes — exact alignment with generate_rack_drawings.py
PA_TRAY_D = 185.00
PA_WALL_H = 78.00
PA_FG_X0, PA_FG_X1 = 33.55, 176.55
PA_CUT_FG_Y0, PA_CUT_FG_H = 9.00, 41.50
PA_FS_X0, PA_FS_X1 = 193.80, 374.80
PA_CUT_FS_Y0, PA_CUT_FS_H = 9.00, 31.00
PA_RPI_X0, PA_RPI_X1 = 392.05, 449.05
PA_CUT_RPI1_Y0, PA_CUT_RPI_H = 9.00, 24.00
PA_CUT_RPI2_Y0 = 47.00
PA_CUT_R = 1.00
PA_RPI_HX = [396.05, 445.05]
PA_RPI_HZ = [10.50, 68.50]
RPI_HOLE_DIA = 2.75

# Panel C (1U UCG-Fiber) Cutouts — aligned with generate_rack_drawings.py
PC_TRAY_D = 145.00
PC_WALL_H = 38.00
PC_CUT_X0, PC_CUT_X1 = 134.05, 348.55
PC_CUT_Y0, PC_CUT_Y1 = 7.50, 38.50
PC_CUT_R = 2.50

# Panel D (1U Data Diode) Cutouts & Holes — aligned with generate_rack_drawings.py
PD_TRAY_D = 145.00
PD_WALL_H = 38.00
PD_RPI_TX_X0, PD_RPI_TX_X1 = 44.90, 102.40
PD_MC_A_X0, PD_MC_A_X1 = 131.00, 227.00
PD_MC_B_X0, PD_MC_B_X1 = 255.60, 351.60
PD_RPI_RX_X0, PD_RPI_RX_X1 = 380.20, 437.70
PD_RPI_Y0, PD_RPI_Y1 = 9.00, 33.00
PD_MC_Y0, PD_MC_Y1 = 9.00, 37.00
PD_CUT_R = 1.50
PD_RPI_TX_HX = [49.15, 98.15]
PD_RPI_RX_HX = [384.45, 433.45]
PD_RPI_HZ = [10.50, 68.50]


# ---------------------------------------------------------------------------
# 2D Cutout Primitives (Single Source of Truth for DXF + FreeCAD 3D Solid)
# ---------------------------------------------------------------------------
@dataclass
class RectCut:
    x0: float
    y0: float
    w: float
    h: float
    r: float = 0.0


@dataclass
class SlotCut:
    cx: float
    cy: float
    length: float
    height: float


@dataclass
class CircleCut:
    cx: float
    cy: float
    dia: float


@dataclass
class EngraveLabel:
    x: float
    y: float
    text: str
    height: float = 3.5
    rotation: float = 0.0


@dataclass
class EngraveLine:
    x0: float
    y0: float
    x1: float
    y1: float


@dataclass
class WoodPart2D:
    name: str
    label: str
    outer_poly: list[tuple[float, float]]
    cuts: list[RectCut | SlotCut | CircleCut] = field(default_factory=list)
    engrave_labels: list[EngraveLabel] = field(default_factory=list)
    engrave_lines: list[EngraveLine] = field(default_factory=list)
    color_rgb: tuple[float, float, float] = (0.83, 0.69, 0.49)

    def bbox(self) -> tuple[float, float, float, float]:
        xs = [p[0] for p in self.outer_poly]
        ys = [p[1] for p in self.outer_poly]
        return min(xs), min(ys), max(xs), max(ys)

    def width(self) -> float:
        x0, _, x1, _ = self.bbox()
        return x1 - x0

    def height(self) -> float:
        _, y0, _, y1 = self.bbox()
        return y1 - y0


def clean_poly(pts: list[tuple[float, float]], tol: float = 1e-6) -> list[tuple[float, float]]:
    """Remove duplicate consecutive vertices and strictly collinear mid-points."""
    out: list[tuple[float, float]] = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > tol:
            out.append((round(p[0], 6), round(p[1], 6)))
    if len(out) > 1 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= tol:
        out.pop()

    changed = True
    while changed and len(out) >= 3:
        changed = False
        nxt: list[tuple[float, float]] = []
        n = len(out)
        for i in range(n):
            p_prev = out[(i - 1) % n]
            p_curr = out[i]
            p_next = out[(i + 1) % n]
            dx1, dy1 = p_curr[0] - p_prev[0], p_curr[1] - p_prev[1]
            dx2, dy2 = p_next[0] - p_curr[0], p_next[1] - p_curr[1]
            cross = abs(dx1 * dy2 - dy1 * dx2)
            dot = dx1 * dx2 + dy1 * dy2
            if cross <= 1e-6 and dot >= -1e-6:
                changed = True
                continue
            nxt.append(p_curr)
        out = nxt
    return out


def make_notched_plate_poly(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    bottom_notches: list[tuple[float, float]] | None = None,
    top_notches: list[tuple[float, float]] | None = None,
    left_notches: list[tuple[float, float]] | None = None,
    right_notches: list[tuple[float, float]] | None = None,
    bottom_tabs: list[tuple[float, float]] | None = None,
    top_tabs: list[tuple[float, float]] | None = None,
    left_tabs: list[tuple[float, float]] | None = None,
    right_tabs: list[tuple[float, float]] | None = None,
    depth: float = T_WOOD,
    left_tslots: list[float] | None = None,
    right_tslots: list[float] | None = None,
    tslot_kerf: float = 0.0,
) -> list[tuple[float, float]]:
    """
    Build a single closed CCW orthogonal polygon starting at (x0, y0) with
    inward edge notches (depth inward) and/or outward finger tabs (depth outward).
    Intervals along edges must be non-overlapping and strictly inside (x0..x1 / y0..y1).

    left_tslots / right_tslots: centre positions (along y) of M3 captive-nut
    T-slots opening inward from the left (x0) / right (x1) edge.
    """
    pts: list[tuple[float, float]] = [(x0, y0)]

    # Bottom edge: x0 -> x1 at y0 (inward = +depth, outward = -depth)
    b_feats = []
    for a, b in (bottom_notches or []):
        b_feats.append((a, b, y0 + depth))
    for a, b in (bottom_tabs or []):
        b_feats.append((a, b, y0 - depth))
    for a, b, y_feat in sorted(b_feats):
        pts.extend([(a, y0), (a, y_feat), (b, y_feat), (b, y0)])
    pts.append((x1, y0))

    # Right edge: y0 -> y1 at x1 (inward = -depth, outward = +depth)
    prof = tslot_profile(tslot_kerf)
    r_feats: list[tuple[float, list[tuple[float, float]]]] = []
    for a, b in (right_notches or []):
        r_feats.append((a, [(x1, a), (x1 - depth, a), (x1 - depth, b), (x1, b)]))
    for a, b in (right_tabs or []):
        r_feats.append((a, [(x1, a), (x1 + depth, a), (x1 + depth, b), (x1, b)]))
    for c in (right_tslots or []):
        r_feats.append((c, [(x1 - n, c - s) for n, s in prof]))
    for _, f_pts in sorted(r_feats, key=lambda f: f[0]):
        pts.extend(f_pts)
    pts.append((x1, y1))

    # Top edge: x1 -> x0 at y1 (inward = -depth, outward = +depth)
    t_feats = []
    for a, b in (top_notches or []):
        t_feats.append((a, b, y1 - depth))
    for a, b in (top_tabs or []):
        t_feats.append((a, b, y1 + depth))
    for a, b, y_feat in sorted(t_feats, reverse=True):
        pts.extend([(b, y1), (b, y_feat), (a, y_feat), (a, y1)])
    pts.append((x0, y1))

    # Left edge: y1 -> y0 at x0 (inward = +depth, outward = -depth)
    l_feats: list[tuple[float, list[tuple[float, float]]]] = []
    for a, b in (left_notches or []):
        l_feats.append((a, [(x0, b), (x0 + depth, b), (x0 + depth, a), (x0, a)]))
    for a, b in (left_tabs or []):
        l_feats.append((a, [(x0, b), (x0 - depth, b), (x0 - depth, a), (x0, a)]))
    for c in (left_tslots or []):
        l_feats.append((c, [(x0 + n, c + s) for n, s in prof]))
    for _, f_pts in sorted(l_feats, key=lambda f: f[0], reverse=True):
        pts.extend(f_pts)

    pts = clean_poly(pts)
    assert_simple_polygon(pts)
    return pts


def tslot_profile(kerf: float = 0.0) -> list[tuple[float, float]]:
    """
    M3 captive-nut T-slot profile as (n = inward depth from edge, s = offset along edge),
    ordered from +s side to -s side. Kerf-compensated so the burned slot equals nominal:
      shank 3.2 x 11.0 mm, nut pocket 5.6 x 2.5 mm at n = 6.0 .. 8.5 mm.
    """
    hk = kerf / 2.0
    hs = (TSLOT_SHANK_H - kerf) / 2.0
    hn = (TSLOT_NUT_H - kerf) / 2.0
    n1 = TSLOT_NUT_U0 + hk
    n2 = TSLOT_NUT_U1 - hk
    L = TSLOT_DEPTH - hk
    return [
        (0.0, +hs), (n1, +hs), (n1, +hn), (n2, +hn), (n2, +hs), (L, +hs),
        (L, -hs), (n2, -hs), (n2, -hn), (n1, -hn), (n1, -hs), (0.0, -hs),
    ]


def _segments_intersect(p1, p2, p3, p4) -> bool:
    def orient(a, b, c):
        v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return 0 if abs(v) < 1e-9 else (1 if v > 0 else -1)

    def on_seg(a, b, c):
        return min(a[0], b[0]) - 1e-9 <= c[0] <= max(a[0], b[0]) + 1e-9 and min(a[1], b[1]) - 1e-9 <= c[1] <= max(a[1], b[1]) + 1e-9

    o1, o2, o3, o4 = orient(p1, p2, p3), orient(p1, p2, p4), orient(p3, p4, p1), orient(p3, p4, p2)
    if o1 != o2 and o3 != o4:
        return True
    return (o1 == 0 and on_seg(p1, p2, p3)) or (o2 == 0 and on_seg(p1, p2, p4)) or \
           (o3 == 0 and on_seg(p3, p4, p1)) or (o4 == 0 and on_seg(p3, p4, p2))


def assert_simple_polygon(pts: list[tuple[float, float]]) -> None:
    """Raise if any two non-adjacent edges of the closed polygon touch or cross."""
    n = len(pts)
    for i in range(n):
        a1, a2 = pts[i], pts[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            if _segments_intersect(a1, a2, pts[j], pts[(j + 1) % n]):
                raise ValueError(f"Self-intersecting outer polygon: edge {i} {a1}->{a2} vs edge {j}")


def kerf_pad_intervals(intervals: list[tuple[float, float]], delta_each_side: float) -> list[tuple[float, float]]:
    """Expand/shrink intervals symmetrically by delta_each_side."""
    return [(a - delta_each_side, b + delta_each_side) for a, b in intervals]


def closed_slots_h(intervals: list[tuple[float, float]], v0: float, kerf: float) -> list[RectCut]:
    """Closed mortise slots lying along u (length = L - kerf) at v in [v0, v0 + T_WOOD] (height = T - kerf)."""
    hk = kerf / 2.0
    return [RectCut(a + hk, v0 + hk, (b - a) - kerf, slot_w(T_WOOD, kerf)) for a, b in intervals]


def closed_slots_v(u0: float, intervals: list[tuple[float, float]], kerf: float) -> list[RectCut]:
    """Closed mortise slots lying along v at u in [u0, u0 + T_WOOD]."""
    hk = kerf / 2.0
    return [RectCut(u0 + hk, a + hk, slot_w(T_WOOD, kerf), (b - a) - kerf) for a, b in intervals]


def side_wall_mortises(intervals_y: list[tuple[float, float]], kerf: float) -> list[RectCut]:
    """Closed mortises in faceplate / rear wall receiving the pulled-in side-wall tabs."""
    return closed_slots_v(SW_L_X0, intervals_y, kerf) + closed_slots_v(SW_R_X0, intervals_y, kerf)


def m3_bolt_holes(y: float) -> list[CircleCut]:
    """M3 clearance holes on the side-wall axes (faceplate / rear wall)."""
    return [CircleCut(SW_L_XC, y, M3_HOLE_DIA), CircleCut(SW_R_XC, y, M3_HOLE_DIA)]


# ---------------------------------------------------------------------------
# FreeCAD 3D Solid Builders from WoodPart2D (Exact 1:1 with DXF)
# ---------------------------------------------------------------------------
def _make_rect_extrude_w(x0: float, y0: float, w: float, h: float, r: float, depth: float) -> Part.Shape:
    if r <= 1e-4:
        return Part.makeBox(w, h, depth, App.Vector(x0, y0, 0.0))
    r = min(r, w / 2.0 - 0.05, h / 2.0 - 0.05)
    p1 = App.Vector(x0 + r, y0, 0.0)
    p2 = App.Vector(x0 + w - r, y0, 0.0)
    p3 = App.Vector(x0 + w, y0 + r, 0.0)
    p4 = App.Vector(x0 + w, y0 + h - r, 0.0)
    p5 = App.Vector(x0 + w - r, y0 + h, 0.0)
    p6 = App.Vector(x0 + r, y0 + h, 0.0)
    p7 = App.Vector(x0, y0 + h - r, 0.0)
    p8 = App.Vector(x0, y0 + r, 0.0)

    c1 = App.Vector(x0 + w - r + r * math.cos(-math.pi / 4), y0 + r + r * math.sin(-math.pi / 4), 0.0)
    c2 = App.Vector(x0 + w - r + r * math.cos(math.pi / 4), y0 + h - r + r * math.sin(math.pi / 4), 0.0)
    c3 = App.Vector(x0 + r + r * math.cos(3 * math.pi / 4), y0 + h - r + r * math.sin(3 * math.pi / 4), 0.0)
    c4 = App.Vector(x0 + r + r * math.cos(5 * math.pi / 4), y0 + r + r * math.sin(5 * math.pi / 4), 0.0)

    wire = Part.Wire([
        Part.makeLine(p1, p2),
        Part.Arc(p2, c1, p3).toShape(),
        Part.makeLine(p3, p4),
        Part.Arc(p4, c2, p5).toShape(),
        Part.makeLine(p5, p6),
        Part.Arc(p6, c3, p7).toShape(),
        Part.makeLine(p7, p8),
        Part.Arc(p8, c4, p1).toShape(),
    ])
    return Part.Face(wire).extrude(App.Vector(0.0, 0.0, depth))


def _make_slot_extrude_w(cx: float, cy: float, length: float, height: float, depth: float) -> Part.Shape:
    r = height / 2.0
    dx = max(0.01, (length - height) / 2.0)
    p1 = App.Vector(cx - dx, cy - r, 0.0)
    p2 = App.Vector(cx + dx, cy - r, 0.0)
    p3 = App.Vector(cx + dx, cy + r, 0.0)
    p4 = App.Vector(cx - dx, cy + r, 0.0)
    arc_r_mid = App.Vector(cx + dx + r, cy, 0.0)
    arc_l_mid = App.Vector(cx - dx - r, cy, 0.0)
    wire = Part.Wire([
        Part.makeLine(p1, p2),
        Part.Arc(p2, arc_r_mid, p3).toShape(),
        Part.makeLine(p3, p4),
        Part.Arc(p4, arc_l_mid, p1).toShape(),
    ])
    return Part.Face(wire).extrude(App.Vector(0.0, 0.0, depth))


def part2d_to_local_solid(part: WoodPart2D, thickness: float = T_WOOD) -> Part.Shape:
    """Extrude WoodPart2D along +W = [0, thickness] and subtract all cutouts."""
    pts = part.outer_poly
    edges = []
    n = len(pts)
    for i in range(n):
        p_a = App.Vector(pts[i][0], pts[i][1], 0.0)
        p_b = App.Vector(pts[(i + 1) % n][0], pts[(i + 1) % n][1], 0.0)
        edges.append(Part.makeLine(p_a, p_b))
    outer_face = Part.Face(Part.Wire(edges))
    solid = outer_face.extrude(App.Vector(0.0, 0.0, thickness))

    cut_shapes: list[Part.Shape] = []
    z_pad = 1.0
    for c in part.cuts:
        if isinstance(c, RectCut):
            sh = _make_rect_extrude_w(c.x0, c.y0, c.w, c.h, c.r, thickness + 2 * z_pad)
            sh.translate(App.Vector(0.0, 0.0, -z_pad))
            cut_shapes.append(sh)
        elif isinstance(c, SlotCut):
            sh = _make_slot_extrude_w(c.cx, c.cy, c.length, c.height, thickness + 2 * z_pad)
            sh.translate(App.Vector(0.0, 0.0, -z_pad))
            cut_shapes.append(sh)
        elif isinstance(c, CircleCut):
            sh = Part.makeCylinder(c.dia / 2.0, thickness + 2 * z_pad, App.Vector(c.cx, c.cy, -z_pad))
            cut_shapes.append(sh)

    if cut_shapes:
        compound_cuts = Part.Compound(cut_shapes)
        solid = solid.cut(compound_cuts)
    return solid


def _cut_prism(c: RectCut | SlotCut | CircleCut, depth: float = 1.0) -> Part.Shape:
    if isinstance(c, RectCut):
        return _make_rect_extrude_w(c.x0, c.y0, c.w, c.h, c.r, depth)
    if isinstance(c, SlotCut):
        return _make_slot_extrude_w(c.cx, c.cy, c.length, c.height, depth)
    return Part.makeCylinder(c.dia / 2.0, depth, App.Vector(c.cx, c.cy, 0.0))


def audit_part_webs(part: WoodPart2D, min_web: float = 1.0) -> tuple[int, float, float]:
    """
    2D web audit on the kerf-compensated laser contour: every inner cut must lie fully
    inside the outer polygon and keep >= min_web solid wood to the outer edge and to
    every other cut. Returns (n_errors, min_edge_web, min_cut_to_cut_web).
    """
    pts = part.outer_poly
    edges = [Part.makeLine(App.Vector(*pts[i], 0.0), App.Vector(*pts[(i + 1) % len(pts)], 0.0)) for i in range(len(pts))]
    outer_wire = Part.Wire(edges)
    outer_prism = Part.Face(outer_wire).extrude(App.Vector(0.0, 0.0, 1.0))
    prisms = [_cut_prism(c) for c in part.cuts]
    errors = 0
    min_edge = math.inf
    min_cc = math.inf
    for i, pr in enumerate(prisms):
        if abs(pr.common(outer_prism).Volume - pr.Volume) > 1e-3:
            errors += 1
            print(f"  [WEB] {part.name}: cut #{i} {part.cuts[i]} leaves the outer contour")
            continue
        dist = pr.distToShape(outer_wire)[0]
        min_edge = min(min_edge, dist)
        if dist < min_web:
            errors += 1
            print(f"  [WEB] {part.name}: cut #{i} {part.cuts[i]} only {dist:.2f} mm from outer edge")
        for j in range(i + 1, len(prisms)):
            dcc = pr.distToShape(prisms[j])[0]
            min_cc = min(min_cc, dcc)
            if dcc < min_web:
                errors += 1
                print(f"  [WEB] {part.name}: cuts #{i} & #{j} only {dcc:.2f} mm apart")
    return errors, min_edge, min_cc


def map_solid_to_world(solid: Part.Shape, origin: tuple[float, float, float], u_vec: tuple[float, float, float], v_vec: tuple[float, float, float], w_vec: tuple[float, float, float]) -> Part.Shape:
    """
    Map local (u, v, w) solid to world (X, Y, Z) via affine matrix:
      P_world = origin + u * u_vec + v * v_vec + w * w_vec
    Right-handedness preserved so OCCT solid stays valid with positive volume.
    """
    ux, uy, uz = u_vec
    vx, vy, vz = v_vec
    wx, wy, wz = w_vec
    ox, oy, oz = origin
    mat = App.Matrix(
        ux, vx, wx, ox,
        uy, vy, wy, oy,
        uz, vz, wz, oz,
        0.0, 0.0, 0.0, 1.0,
    )
    return solid.transformGeometry(mat)


# ---------------------------------------------------------------------------
# Panel Builders (Panel A 2U, Panel C 1U, Panel D 1U)
# ---------------------------------------------------------------------------
def build_panel_a(kerf: float = 0.0) -> tuple[list[tuple[WoodPart2D, tuple, tuple, tuple, tuple]], float]:
    """
    Panel A (2U, D=185.0) — limfri samling (glue-free):
      - Faceplate: Z in [0, 5], X in [0, 482.6], Y in [0, 88.10]
      - Floor:     Y in [2.50, 7.50], X in [26.80, 455.80], Z in [5, 180]
      - Left Wall: X in [21.80, 26.80], Y in [0, 78], Z in [5, 180]
      - Right Wall:X in [455.80, 460.80], Y in [0, 78], Z in [5, 180]
      - Rear Wall: Z in [180, 185], X in [18.80, 463.80], Y in [0, 78]
      - Divider L: X in [182.675, 187.675], Y in [7.50, 78], Z in [5, 180]
      - Divider R: X in [380.925, 385.925], Y in [7.50, 78], Z in [5, 180]
      - RPi Shelf: Y in [39.50, 44.50], X in [385.925, 455.80], Z in [5, 108]
      All tabs land in CLOSED through-mortises; 4x M3x16 T-slot locks at Y = 42.0.
    """
    d = PA_TRAY_D
    h_wall = PA_WALL_H
    x_div1 = 185.175
    x_div2 = 383.425

    floor_front_x = [(179.55, 190.80), (377.80, 389.05)]
    floor_rear_x = [(55.0, 95.0), (130.0, 170.0), (220.0, 265.0), (305.0, 345.0), (405.0, 440.0)]
    floor_side_z = [(30.0, 65.0), (115.0, 150.0)]
    side_vert_y = [(16.0, 34.0), (50.0, 68.0)]
    bolt_y = BOLT_Y_2U
    div_vert_y = [(22.0, 62.0)]
    div_bot_z = [(30.0, 65.0), (115.0, 150.0)]

    s_w = slot_w(T_WOOD, kerf)
    half_k = kerf / 2.0

    # 1. Faceplate A (local u=X, v=Y, w=Z -> world origin (0,0,0), u=(1,0,0), v=(0,1,0), w=(0,0,1))
    fp_cuts: list[RectCut | SlotCut | CircleCut] = []
    for sx in (X_HOLE_L, X_HOLE_R):
        for sy in U2_SLOT_Y:
            fp_cuts.append(SlotCut(sx, sy, SLOT_L, SLOT_H))
    fp_cuts.append(RectCut(PA_FG_X0, PA_CUT_FG_Y0, PA_FG_X1 - PA_FG_X0, PA_CUT_FG_H, r=PA_CUT_R))
    fp_cuts.append(RectCut(PA_FS_X0, PA_CUT_FS_Y0, PA_FS_X1 - PA_FS_X0, PA_CUT_FS_H, r=PA_CUT_R))
    fp_cuts.append(RectCut(PA_RPI_X0, PA_CUT_RPI1_Y0, PA_RPI_X1 - PA_RPI_X0, PA_CUT_RPI_H, r=PA_CUT_R))
    fp_cuts.append(RectCut(PA_RPI_X0, PA_CUT_RPI2_Y0, PA_RPI_X1 - PA_RPI_X0, PA_CUT_RPI_H, r=PA_CUT_R))

    # Closed through-mortises for side walls (X = [21.80..26.80] and [455.80..460.80])
    fp_cuts.extend(side_wall_mortises(side_vert_y, kerf))
    # Closed through-mortises for floor front tabs (Y = [2.50..7.50], 2.50 mm solid below)
    fp_cuts.extend(closed_slots_h(floor_front_x, Y_FLOOR, kerf))
    # M3x16 bolt holes into the side-wall T-slots
    fp_cuts.extend(m3_bolt_holes(bolt_y))
    # Through-slots for dividers (centered at x_div1, x_div2)
    for xdiv in (x_div1, x_div2):
        for ya, yb in div_vert_y:
            fp_cuts.append(RectCut(xdiv - s_w / 2.0, ya + half_k, s_w, (yb - ya) - kerf))
    # Front tab slot for intermediate RPi shelf A8 (Y in [40.0, 43.0], centered in 14 mm web between RPi #1 & #2)
    shelf_front_x = (408.0, 433.0)
    shelf_side_z = [(22.0, 46.0), (72.0, 96.0)]
    shelf_y0 = 40.00
    fp_cuts.append(RectCut(shelf_front_x[0] + half_k, shelf_y0 + half_k, (shelf_front_x[1] - shelf_front_x[0]) - kerf, s_w))

    fp_a = WoodPart2D(
        name="A1_Faceplate_2U",
        label="A1: Frontplade 2U (482.6 x 88.1 mm)",
        outer_poly=make_notched_plate_poly(0.0, 0.0, PANEL_W, U2_H),
        cuts=fp_cuts,
        engrave_labels=[
            EngraveLabel(105.0, 74.0, "SYNERGYHUB PANEL A - 2U [3mm BIRK]", 3.2),
            EngraveLabel(105.0, 56.0, "FORTIGATE 30G", 3.0),
            EngraveLabel(284.0, 46.0, "FORTISWITCH 108F", 3.0),
            EngraveLabel(420.5, 76.0, "RPi #2 / #1", 2.8),
        ],
    )

    # 2. Floor A (local u=X in [26.80..455.80], v=Z in [5..180], w -> world Y in [2.50..7.50])
    fl_cuts: list[RectCut | SlotCut | CircleCut] = []
    for hx in PA_RPI_HX:
        for hz in PA_RPI_HZ:
            fl_cuts.append(CircleCut(hx, hz, RPI_HOLE_DIA))
    # Divider bottom slots in floor
    for xdiv in (x_div1, x_div2):
        for za, zb in div_bot_z:
            fl_cuts.append(RectCut(xdiv - s_w / 2.0, za + half_k, s_w, (zb - za) - kerf))
    # Airflow / cable tie slots under FG-30G and FS-108F
    for zc in (48.0, 92.0, 136.0):
        fl_cuts.append(SlotCut(105.0, zc, 95.0, 12.0))
        fl_cuts.append(SlotCut(284.0, zc, 115.0, 12.0))

    fl_a = WoodPart2D(
        name="A2_Floor",
        label="A2: Bundplade (439 x 185 mm)",
        outer_poly=make_notched_plate_poly(
            SW_L_X1, T_WOOD, SW_R_X0, d - T_WOOD,
            bottom_tabs=kerf_pad_intervals(floor_front_x, +half_k),
            top_tabs=kerf_pad_intervals(floor_rear_x, +half_k),
            left_tabs=kerf_pad_intervals(floor_side_z, +half_k),
            right_tabs=kerf_pad_intervals(floor_side_z, +half_k),
            depth=T_WOOD,
        ),
        cuts=fl_cuts,
        engrave_labels=[
            EngraveLabel(105.0, 24.0, "A2 BUNDPLADE - FG-30G ZONE", 3.5),
            EngraveLabel(284.0, 24.0, "FS-108F ZONE", 3.5),
            EngraveLabel(420.5, 40.0, "RPi5 M2.5", 3.0),
        ],
    )

    # 3 & 4. Side Walls A (closed floor mortises + front/rear M3 T-slots at v = 42.0)
    side_poly = make_notched_plate_poly(
        T_WOOD, 0.0, d - T_WOOD, h_wall,
        left_tabs=kerf_pad_intervals(side_vert_y, +half_k),
        right_tabs=kerf_pad_intervals(side_vert_y, +half_k),
        left_tslots=[bolt_y],
        right_tslots=[bolt_y],
        tslot_kerf=kerf,
        depth=T_WOOD,
    )
    side_floor_slots = closed_slots_h(floor_side_z, Y_FLOOR, kerf)
    sw_l = WoodPart2D(
        name="A3_Side_Left",
        label="A3: Venstre Sidevaeg (185 x 78 mm)",
        outer_poly=side_poly,
        cuts=[SlotCut(92.5, 42.0, 56.0, 14.0)] + side_floor_slots,
        engrave_labels=[EngraveLabel(92.5, 16.0, "A3 VENSTRE SIDE (FRONT ->)", 3.0)],
    )
    sw_r_cuts: list[RectCut | SlotCut | CircleCut] = [SlotCut(142.0, 42.0, 44.0, 14.0)] + side_floor_slots
    for za, zb in shelf_side_z:
        sw_r_cuts.append(RectCut(za + half_k, shelf_y0 + half_k, (zb - za) - kerf, s_w))
    sw_r = WoodPart2D(
        name="A4_Side_Right",
        label="A4: Hoejre Sidevaeg (185 x 78 mm)",
        outer_poly=side_poly,
        cuts=sw_r_cuts,
        engrave_labels=[EngraveLabel(92.5, 16.0, "A4 HOEJRE SIDE (FRONT ->)", 3.0)],
    )

    # 5. Rear Wall A
    rw_cuts: list[RectCut | SlotCut | CircleCut] = []
    for xdiv in (x_div1, x_div2):
        for ya, yb in div_vert_y:
            rw_cuts.append(RectCut(xdiv - s_w / 2.0, ya + half_k, s_w, (yb - ya) - kerf))
    rw_cuts.append(RectCut(50.0, 16.0, 110.0, 42.0, r=3.0))
    rw_cuts.append(RectCut(212.0, 16.0, 142.0, 42.0, r=3.0))
    rw_cuts.append(RectCut(400.0, 16.0, 46.0, 42.0, r=3.0))
    rw_cuts.extend(closed_slots_h(floor_rear_x, Y_FLOOR, kerf))
    rw_cuts.extend(side_wall_mortises(side_vert_y, kerf))
    rw_cuts.extend(m3_bolt_holes(bolt_y))

    rw_a = WoodPart2D(
        name="A5_Rear_Wall",
        label="A5: Bagvaeg (445 x 78 mm)",
        outer_poly=make_notched_plate_poly(TRAY_X0, 0.0, TRAY_X1, h_wall),
        cuts=rw_cuts,
        engrave_labels=[EngraveLabel(241.3, 66.0, "A5 BAGVAEG PANEL A", 3.2)],
    )

    # 6 & 7. Dividers A
    div_poly = make_notched_plate_poly(
        T_WOOD, Y_FLOOR_TOP, d - T_WOOD, h_wall,
        bottom_tabs=kerf_pad_intervals(div_bot_z, +half_k),
        left_tabs=kerf_pad_intervals(div_vert_y, +half_k),
        right_tabs=kerf_pad_intervals(div_vert_y, +half_k),
        depth=T_WOOD,
    )
    div1_a = WoodPart2D(
        name="A6_Divider_Left",
        label="A6: Skillevaeg 1 (FG / FS)",
        outer_poly=div_poly,
        cuts=[SlotCut(92.5, 42.0, 52.0, 16.0)],
        engrave_labels=[EngraveLabel(92.5, 15.0, "A6 SKILLEVAEG 1 (FRONT <-)", 3.0)],
    )
    div2_cuts: list[RectCut | SlotCut | CircleCut] = [SlotCut(142.0, 42.0, 44.0, 16.0)]
    for za, zb in shelf_side_z:
        div2_cuts.append(RectCut(za + half_k, shelf_y0 + half_k, (zb - za) - kerf, s_w))
    div2_a = WoodPart2D(
        name="A7_Divider_Right",
        label="A7: Skillevaeg 2 (FS / RPi)",
        outer_poly=div_poly,
        cuts=div2_cuts,
        engrave_labels=[EngraveLabel(92.5, 15.0, "A7 SKILLEVAEG 2 (FRONT <-)", 3.0)],
    )

    # 8. Intermediate RPi 5 Shelf (A8_RPi_Mid_Shelf: Y in [40.0, 43.0], Z in [3.0, 108.0], X in [384.925, 457.80])
    rpi_shelf_cuts: list[RectCut | SlotCut | CircleCut] = [
        SlotCut(420.55, 39.5, 30.0, 14.0),  # Airflow slot above RPi #1 active cooler
    ]
    for hx in PA_RPI_HX:
        for hz in PA_RPI_HZ:
            rpi_shelf_cuts.append(CircleCut(hx, hz, RPI_HOLE_DIA))

    rpi_shelf_a = WoodPart2D(
        name="A8_RPi_Mid_Shelf",
        label="A8: RPi5 Mellemhylde (72.9 x 105 mm)",
        outer_poly=make_notched_plate_poly(
            x_div2 + T_WOOD / 2.0, T_WOOD, SW_R_X0, 108.0,
            bottom_tabs=kerf_pad_intervals([shelf_front_x], +half_k),
            left_tabs=kerf_pad_intervals(shelf_side_z, +half_k),
            right_tabs=kerf_pad_intervals(shelf_side_z, +half_k),
            depth=T_WOOD,
        ),
        cuts=rpi_shelf_cuts,
        engrave_labels=[
            EngraveLabel(421.4, 88.0, "A8 RPi#2 HYLDE Y=40.0", 2.6),
        ],
    )

    assembly = [
        (fp_a, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
        (fl_a, (0.0, Y_FLOOR_TOP, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)),
        (sw_l, (SW_L_X1, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0)),
        (sw_r, (SW_R_X1, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0)),
        (rw_a, (0.0, 0.0, d - T_WOOD), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
        (div1_a, (x_div1 + T_WOOD / 2.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0)),
        (div2_a, (x_div2 + T_WOOD / 2.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0)),
        (rpi_shelf_a, (0.0, shelf_y0 + T_WOOD, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)),
    ]
    return assembly, U2_H


def build_panel_c(kerf: float = 0.0) -> tuple[list[tuple[WoodPart2D, tuple, tuple, tuple, tuple]], float]:
    """Panel C (1U UCG-Fiber, D=145.0): 5 glue-free wood parts (closed mortises + 4x M3 T-slots)."""
    d = PC_TRAY_D
    h_wall = PC_WALL_H
    floor_front_x = [(45.0, 75.0), (95.0, 120.0), (362.6, 387.6), (407.6, 437.6)]
    floor_rear_x = [(45.0, 75.0), (95.0, 120.0), (175.0, 215.0), (267.6, 307.6), (362.6, 387.6), (407.6, 437.6)]
    floor_side_z = [(25.0, 55.0), (85.0, 115.0)]
    side_vert_y = [(10.5, 17.5), (27.5, 34.5)]
    bolt_y = BOLT_Y_1U

    half_k = kerf / 2.0

    # 1. Faceplate C
    fp_cuts: list[RectCut | SlotCut | CircleCut] = []
    for sx in (X_HOLE_L, X_HOLE_R):
        for sy in U1_SLOT_Y:
            fp_cuts.append(SlotCut(sx, sy, SLOT_L, SLOT_H))
    fp_cuts.append(RectCut(PC_CUT_X0, PC_CUT_Y0, PC_CUT_X1 - PC_CUT_X0, PC_CUT_Y1 - PC_CUT_Y0, r=PC_CUT_R))
    fp_cuts.extend(side_wall_mortises(side_vert_y, kerf))
    fp_cuts.extend(closed_slots_h(floor_front_x, Y_FLOOR, kerf))
    fp_cuts.extend(m3_bolt_holes(bolt_y))

    fp_c = WoodPart2D(
        name="C1_Faceplate_1U",
        label="C1: Frontplade 1U UCG-Fiber (482.6 x 43.65 mm)",
        outer_poly=make_notched_plate_poly(0.0, 0.0, PANEL_W, U1_H),
        cuts=fp_cuts,
        engrave_labels=[
            EngraveLabel(82.5, 22.0, "PANEL C - 1U UCG-FIBER", 3.0),
            EngraveLabel(400.0, 22.0, "3mm BIRK", 3.0),
        ],
    )

    # 2. Floor C
    fl_cuts: list[RectCut | SlotCut | CircleCut] = [
        SlotCut(241.3, 45.0, 150.0, 12.0),
        SlotCut(241.3, 95.0, 150.0, 12.0),
    ]
    fl_c = WoodPart2D(
        name="C2_Floor",
        label="C2: Bundplade (439 x 145 mm)",
        outer_poly=make_notched_plate_poly(
            SW_L_X1, T_WOOD, SW_R_X0, d - T_WOOD,
            bottom_tabs=kerf_pad_intervals(floor_front_x, +half_k),
            top_tabs=kerf_pad_intervals(floor_rear_x, +half_k),
            left_tabs=kerf_pad_intervals(floor_side_z, +half_k),
            right_tabs=kerf_pad_intervals(floor_side_z, +half_k),
            depth=T_WOOD,
        ),
        cuts=fl_cuts,
        engrave_labels=[EngraveLabel(241.3, 70.0, "C2 BUNDPLADE - UCG-FIBER (CENTERED)", 3.2)],
        engrave_lines=[
            EngraveLine(PC_CUT_X0, 15.0, PC_CUT_X0, 130.0),
            EngraveLine(PC_CUT_X1, 15.0, PC_CUT_X1, 130.0),
        ],
    )

    # 3 & 4. Side Walls C
    side_poly = make_notched_plate_poly(
        T_WOOD, 0.0, d - T_WOOD, h_wall,
        left_tabs=kerf_pad_intervals(side_vert_y, +half_k),
        right_tabs=kerf_pad_intervals(side_vert_y, +half_k),
        left_tslots=[bolt_y],
        right_tslots=[bolt_y],
        tslot_kerf=kerf,
        depth=T_WOOD,
    )
    side_floor_slots = closed_slots_h(floor_side_z, Y_FLOOR, kerf)
    sw_l = WoodPart2D(
        name="C3_Side_Left",
        label="C3: Venstre Sidevaeg (145 x 38 mm)",
        outer_poly=side_poly,
        cuts=list(side_floor_slots),
        engrave_labels=[EngraveLabel(72.5, 22.5, "C3 VENSTRE SIDE", 3.0)],
    )
    sw_r = WoodPart2D(
        name="C4_Side_Right",
        label="C4: Hoejre Sidevaeg (145 x 38 mm)",
        outer_poly=side_poly,
        cuts=list(side_floor_slots),
        engrave_labels=[EngraveLabel(72.5, 22.5, "C4 HOEJRE SIDE", 3.0)],
    )

    # 5. Rear Wall C
    rw_cuts_c: list[RectCut | SlotCut | CircleCut] = [RectCut(145.0, 11.0, 192.6, 20.0, r=2.5)]
    rw_cuts_c.extend(closed_slots_h(floor_rear_x, Y_FLOOR, kerf))
    rw_cuts_c.extend(side_wall_mortises(side_vert_y, kerf))
    rw_cuts_c.extend(m3_bolt_holes(bolt_y))
    rw_c = WoodPart2D(
        name="C5_Rear_Wall",
        label="C5: Bagvaeg (445 x 38 mm)",
        outer_poly=make_notched_plate_poly(TRAY_X0, 0.0, TRAY_X1, h_wall),
        cuts=rw_cuts_c,
        engrave_labels=[EngraveLabel(82.5, 22.5, "C5 BAGVAEG", 3.0)],
    )

    assembly = [
        (fp_c, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
        (fl_c, (0.0, Y_FLOOR_TOP, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)),
        (sw_l, (SW_L_X1, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0)),
        (sw_r, (SW_R_X1, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0)),
        (rw_c, (0.0, 0.0, d - T_WOOD), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
    ]
    return assembly, U1_H


def build_panel_d(kerf: float = 0.0) -> tuple[list[tuple[WoodPart2D, tuple, tuple, tuple, tuple]], float]:
    """Panel D (1U Data Diode, D=145.0): 6 glue-free wood parts with TX/RX center rib (closed mortises + 4x M3 T-slots)."""
    d = PD_TRAY_D
    h_wall = PD_WALL_H
    x_div = 241.30
    floor_front_x = [(106.70, 126.70), (355.90, 375.90)]
    floor_rear_x = [(48.0, 78.0), (106.70, 126.70), (165.0, 195.0), (287.6, 317.6), (355.90, 375.90), (404.6, 434.6)]
    floor_side_z = [(25.0, 55.0), (85.0, 115.0)]
    side_vert_y = [(10.5, 17.5), (27.5, 34.5)]
    bolt_y = BOLT_Y_1U
    div_vert_y = [(12.0, 32.0)]
    div_bot_z = [(28.0, 58.0), (88.0, 118.0)]

    s_w = slot_w(T_WOOD, kerf)
    half_k = kerf / 2.0

    # 1. Faceplate D
    fp_cuts: list[RectCut | SlotCut | CircleCut] = []
    for sx in (X_HOLE_L, X_HOLE_R):
        for sy in U1_SLOT_Y:
            fp_cuts.append(SlotCut(sx, sy, SLOT_L, SLOT_H))
    fp_cuts.append(RectCut(PD_RPI_TX_X0, PD_RPI_Y0, PD_RPI_TX_X1 - PD_RPI_TX_X0, PD_RPI_Y1 - PD_RPI_Y0, r=PD_CUT_R))
    fp_cuts.append(RectCut(PD_MC_A_X0, PD_MC_Y0, PD_MC_A_X1 - PD_MC_A_X0, PD_MC_Y1 - PD_MC_Y0, r=PD_CUT_R))
    fp_cuts.append(RectCut(PD_MC_B_X0, PD_MC_Y0, PD_MC_B_X1 - PD_MC_B_X0, PD_MC_Y1 - PD_MC_Y0, r=PD_CUT_R))
    fp_cuts.append(RectCut(PD_RPI_RX_X0, PD_RPI_Y0, PD_RPI_RX_X1 - PD_RPI_RX_X0, PD_RPI_Y1 - PD_RPI_Y0, r=PD_CUT_R))
    fp_cuts.extend(side_wall_mortises(side_vert_y, kerf))
    fp_cuts.extend(closed_slots_h(floor_front_x, Y_FLOOR, kerf))
    fp_cuts.extend(m3_bolt_holes(bolt_y))
    for ya, yb in div_vert_y:
        fp_cuts.append(RectCut(x_div - s_w / 2.0, ya + half_k, s_w, (yb - ya) - kerf))

    fp_d = WoodPart2D(
        name="D1_Faceplate_1U",
        label="D1: Frontplade 1U Data Diode (482.6 x 43.65 mm)",
        outer_poly=make_notched_plate_poly(0.0, 0.0, PANEL_W, U1_H),
        cuts=fp_cuts,
        engrave_labels=[
            EngraveLabel(73.65, 38.3, "RPi TX", 2.8),
            EngraveLabel(179.00, 40.3, "MC210CS A", 2.5),
            EngraveLabel(303.60, 40.3, "MC210CS B", 2.5),
            EngraveLabel(408.95, 38.3, "RPi RX", 2.8),
        ],
    )

    # 2. Floor D
    fl_cuts: list[RectCut | SlotCut | CircleCut] = []
    for hx in PD_RPI_TX_HX + PD_RPI_RX_HX:
        for hz in PD_RPI_HZ:
            fl_cuts.append(CircleCut(hx, hz, RPI_HOLE_DIA))
    for za, zb in div_bot_z:
        fl_cuts.append(RectCut(x_div - s_w / 2.0, za + half_k, s_w, (zb - za) - kerf))
    # Splitter tie-down slots behind MC A (X=142..208, Z=92..118, cleanly clear of X_DIV=241.3)
    fl_cuts.append(SlotCut(175.0, 88.0, 32.0, 5.0))
    fl_cuts.append(SlotCut(175.0, 122.0, 32.0, 5.0))
    # Ventilation slot under MC B
    fl_cuts.append(SlotCut(303.6, 55.0, 60.0, 12.0))

    fl_d = WoodPart2D(
        name="D2_Floor",
        label="D2: Bundplade (439 x 145 mm)",
        outer_poly=make_notched_plate_poly(
            SW_L_X1, T_WOOD, SW_R_X0, d - T_WOOD,
            bottom_tabs=kerf_pad_intervals(floor_front_x, +half_k),
            top_tabs=kerf_pad_intervals(floor_rear_x, +half_k),
            left_tabs=kerf_pad_intervals(floor_side_z, +half_k),
            right_tabs=kerf_pad_intervals(floor_side_z, +half_k),
            depth=T_WOOD,
        ),
        cuts=fl_cuts,
        engrave_labels=[
            EngraveLabel(73.65, 40.0, "RPi TX", 3.0),
            EngraveLabel(175.0, 105.0, "SPLITTER", 3.0),
            EngraveLabel(408.95, 40.0, "RPi RX", 3.0),
        ],
    )

    # 3 & 4. Side Walls D
    side_poly = make_notched_plate_poly(
        T_WOOD, 0.0, d - T_WOOD, h_wall,
        left_tabs=kerf_pad_intervals(side_vert_y, +half_k),
        right_tabs=kerf_pad_intervals(side_vert_y, +half_k),
        left_tslots=[bolt_y],
        right_tslots=[bolt_y],
        tslot_kerf=kerf,
        depth=T_WOOD,
    )
    side_floor_slots = closed_slots_h(floor_side_z, Y_FLOOR, kerf)
    sw_l = WoodPart2D(
        name="D3_Side_Left",
        label="D3: Venstre Sidevaeg (145 x 38 mm)",
        outer_poly=side_poly,
        cuts=list(side_floor_slots),
        engrave_labels=[EngraveLabel(72.5, 22.5, "D3 TX SIDE", 3.0)],
    )
    sw_r = WoodPart2D(
        name="D4_Side_Right",
        label="D4: Hoejre Sidevaeg (145 x 38 mm)",
        outer_poly=side_poly,
        cuts=list(side_floor_slots),
        engrave_labels=[EngraveLabel(72.5, 22.5, "D4 RX SIDE", 3.0)],
    )

    # 5. Rear Wall D
    rw_cuts: list[RectCut | SlotCut | CircleCut] = []
    for ya, yb in div_vert_y:
        rw_cuts.append(RectCut(x_div - s_w / 2.0, ya + half_k, s_w, (yb - ya) - kerf))
    rw_cuts.append(RectCut(52.0, 12.0, 165.0, 19.0, r=2.0))
    rw_cuts.append(RectCut(265.6, 12.0, 165.0, 19.0, r=2.0))
    rw_cuts.extend(closed_slots_h(floor_rear_x, Y_FLOOR, kerf))
    rw_cuts.extend(side_wall_mortises(side_vert_y, kerf))
    rw_cuts.extend(m3_bolt_holes(bolt_y))

    rw_d = WoodPart2D(
        name="D5_Rear_Wall",
        label="D5: Bagvaeg (445 x 38 mm)",
        outer_poly=make_notched_plate_poly(TRAY_X0, 0.0, TRAY_X1, h_wall),
        cuts=rw_cuts,
        engrave_labels=[
            EngraveLabel(134.5, 34.0, "D5 TX ZONE", 2.5),
            EngraveLabel(348.0, 34.0, "D5 RX ZONE", 2.5),
        ],
    )

    # 6. Center Divider D (TX / RX optical isolation rib)
    div_d = WoodPart2D(
        name="D6_Center_Divider",
        label="D6: Center Skillevaeg TX/RX (145 x 35.5 mm)",
        outer_poly=make_notched_plate_poly(
            T_WOOD, Y_FLOOR_TOP, d - T_WOOD, h_wall,
            bottom_tabs=kerf_pad_intervals(div_bot_z, +half_k),
            left_tabs=kerf_pad_intervals(div_vert_y, +half_k),
            right_tabs=kerf_pad_intervals(div_vert_y, +half_k),
            depth=T_WOOD,
        ),
        cuts=[SlotCut(72.5, 22.0, 36.0, 10.0)],
        engrave_labels=[EngraveLabel(72.5, 12.0, "D6 SKILLEVAEG", 2.8)],
    )

    assembly = [
        (fp_d, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
        (fl_d, (0.0, Y_FLOOR_TOP, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)),
        (sw_l, (SW_L_X1, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0)),
        (sw_r, (SW_R_X1, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0)),
        (rw_d, (0.0, 0.0, d - T_WOOD), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
        (div_d, (x_div + T_WOOD / 2.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0)),
    ]
    return assembly, U1_H


# ---------------------------------------------------------------------------
# DXF Exporter (CUT + ENGRAVE Layers, Zero Overlapping CUT Contours)
# ---------------------------------------------------------------------------
def _dxf_add_rounded_rect(msp, x0: float, y0: float, w: float, h: float, r: float, layer: str = "CUT") -> None:
    if r <= 1e-4:
        pts = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)]
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": layer})
        return
    r = min(r, w / 2.0 - 0.05, h / 2.0 - 0.05)
    bulge = math.tan(math.pi / 8.0)  # 90 deg CCW arc
    pts_b = [
        (x0 + r, y0, 0.0),
        (x0 + w - r, y0, bulge),
        (x0 + w, y0 + r, 0.0),
        (x0 + w, y0 + h - r, bulge),
        (x0 + w - r, y0 + h, 0.0),
        (x0 + r, y0 + h, bulge),
        (x0, y0 + h - r, 0.0),
        (x0, y0 + r, bulge),
    ]
    msp.add_lwpolyline(pts_b, format="xyb", close=True, dxfattribs={"layer": layer})


def _dxf_add_slot(msp, cx: float, cy: float, length: float, height: float, layer: str = "CUT") -> None:
    r = height / 2.0
    dx = max(0.01, (length - height) / 2.0)
    bulge = 1.0  # 180 deg CCW semicircle
    pts_b = [
        (cx - dx, cy - r, 0.0),
        (cx + dx, cy - r, bulge),
        (cx + dx, cy + r, 0.0),
        (cx - dx, cy + r, bulge),
    ]
    msp.add_lwpolyline(pts_b, format="xyb", close=True, dxfattribs={"layer": layer})


def layout_parts_for_sheet(parts: list[WoodPart2D], max_row_w: float = 576.0, gap: float = 10.0) -> list[tuple[WoodPart2D, float, float]]:
    """Pack parts into rows with first-fit shelf packing anchored cleanly at (0, 0) for Beambox Pro (600x375 mm)."""
    rows: list[tuple[float, float, list[tuple[WoodPart2D, float]]]] = []  # (used_w, row_h, [(part, x_start)])
    margin = 0.0
    for p in parts:
        x0, _, x1, _ = p.bbox()
        pw = x1 - x0
        ph = p.height()
        placed = False
        for idx, (used_w, row_h, items) in enumerate(rows):
            needed = pw if not items else gap + pw
            if used_w + needed <= max_row_w + 1e-6:
                x_pos = margin if not items else used_w + gap
                items.append((p, x_pos))
                rows[idx] = (x_pos + pw, max(row_h, ph), items)
                placed = True
                break
        if not placed:
            rows.append((margin + pw, ph, [(p, margin)]))

    placements: list[tuple[WoodPart2D, float, float]] = []
    cur_y = margin
    for _, row_h, items in rows:
        for p, x_pos in items:
            x0, y0, _, _ = p.bbox()
            placements.append((p, x_pos - x0, cur_y - y0))
        cur_y += row_h + gap
    return placements


def export_panel_dxf(path: Path, title: str, parts: list[WoodPart2D], max_row_w: float = 576.0) -> tuple[list[tuple[WoodPart2D, float, float]], float, float]:
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    doc.layers.add("CUT", color=1)      # Red = laser cut through
    doc.layers.add("ENGRAVE", color=3)  # Green = surface engrave / labels
    msp = doc.modelspace()

    placements = layout_parts_for_sheet(parts, max_row_w=max_row_w)
    for part, ox, oy in placements:
        # Outer CUT contour
        poly_shifted = [(x + ox, y + oy) for x, y in part.outer_poly]
        msp.add_lwpolyline(poly_shifted, close=True, dxfattribs={"layer": "CUT"})

        # Inner CUT apertures
        for c in part.cuts:
            if isinstance(c, RectCut):
                _dxf_add_rounded_rect(msp, c.x0 + ox, c.y0 + oy, c.w, c.h, c.r, layer="CUT")
            elif isinstance(c, SlotCut):
                _dxf_add_slot(msp, c.cx + ox, c.cy + oy, c.length, c.height, layer="CUT")
            elif isinstance(c, CircleCut):
                msp.add_circle((c.cx + ox, c.cy + oy), radius=c.dia / 2.0, dxfattribs={"layer": "CUT"})

        # Surface ENGRAVE labels & reference lines (strictly inside each part so sheet bbox stays tight)
        for lbl in part.engrave_labels:
            t = msp.add_text(lbl.text, height=lbl.height, dxfattribs={"layer": "ENGRAVE", "rotation": lbl.rotation})
            t.set_placement((lbl.x + ox, lbl.y + oy), align=TextEntityAlignment.MIDDLE_CENTER)
        for ln in part.engrave_lines:
            msp.add_line((ln.x0 + ox, ln.y0 + oy), (ln.x1 + ox, ln.y1 + oy), dxfattribs={"layer": "ENGRAVE"})

    sheet_w = max(p.bbox()[2] + ox for p, ox, oy in placements) - min(p.bbox()[0] + ox for p, ox, oy in placements)
    sheet_h = max(p.bbox()[3] + oy for p, ox, oy in placements) - min(p.bbox()[1] + oy for p, ox, oy in placements)
    doc.saveas(path)
    return placements, sheet_w, sheet_h


def export_kerf_test_comb_dxf(path: Path) -> None:
    """Export a 3 mm kerf calibration comb with 2.60 .. 3.20 mm slots + mating tab gauge."""
    widths = [2.60, 2.70, 2.80, 2.90, 3.00, 3.10, 3.20]
    slot_depth = 12.0
    pitch = 16.0
    margin_x = 12.0
    comb_w = margin_x * 2 + (len(widths) - 1) * pitch + max(widths)
    comb_h = 34.0

    # Top-notched comb profile (single closed non-intersecting CUT polyline)
    pts: list[tuple[float, float]] = [(0.0, 0.0), (comb_w, 0.0), (comb_w, comb_h)]
    cx_list = [margin_x + i * pitch for i in range(len(widths))]
    for cx, sw in reversed(list(zip(cx_list, widths))):
        pts.extend([
            (cx + sw / 2.0, comb_h),
            (cx + sw / 2.0, comb_h - slot_depth),
            (cx - sw / 2.0, comb_h - slot_depth),
            (cx - sw / 2.0, comb_h),
        ])
    pts.append((0.0, comb_h))
    comb_poly = clean_poly(pts)

    # Mating test tongue (20 mm wide x 15 mm tall protrusion on 45 x 22 body)
    tongue_x = comb_w + 15.0
    tongue_pts = [
        (tongue_x, 0.0), (tongue_x + 45.0, 0.0), (tongue_x + 45.0, 22.0),
        (tongue_x + 32.5, 22.0), (tongue_x + 32.5, 34.0),
        (tongue_x + 12.5, 34.0), (tongue_x + 12.5, 22.0),
        (tongue_x, 22.0),
    ]

    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    doc.layers.add("CUT", color=1)
    doc.layers.add("ENGRAVE", color=3)
    msp = doc.modelspace()

    msp.add_lwpolyline(comb_poly, close=True, dxfattribs={"layer": "CUT"})
    msp.add_lwpolyline(tongue_pts, close=True, dxfattribs={"layer": "CUT"})

    for cx, sw in zip(cx_list, widths):
        t = msp.add_text(f"{sw:.1f}", height=3.2, dxfattribs={"layer": "ENGRAVE"})
        t.set_placement((cx, comb_h - slot_depth - 6.0), align=TextEntityAlignment.MIDDLE_CENTER)

    t_hdr = msp.add_text("SYNERGYHUB KERF TEST (3mm BIRK)", height=3.5, dxfattribs={"layer": "ENGRAVE"})
    t_hdr.set_placement((comb_w / 2.0, 5.0), align=TextEntityAlignment.MIDDLE_CENTER)
    t_tg = msp.add_text("3mm TEST TAP", height=3.2, dxfattribs={"layer": "ENGRAVE"})
    t_tg.set_placement((tongue_x + 22.5, 11.0), align=TextEntityAlignment.MIDDLE_CENTER)

    doc.saveas(path)


# ---------------------------------------------------------------------------
# Visual Guide (A3 PNG + PDF with 2D Cut Sheets & 3D Assemblies)
# ---------------------------------------------------------------------------
def _draw_2d_part(ax, part: WoodPart2D, ox: float, oy: float) -> None:
    xy = [(x + ox, y + oy) for x, y in part.outer_poly]
    ax.add_patch(MplPolygon(xy, closed=True, facecolor="#E8C99B", edgecolor="#8B1A1A", linewidth=0.9))
    for c in part.cuts:
        if isinstance(c, RectCut):
            ax.add_patch(FancyBboxPatch(
                (c.x0 + ox, c.y0 + oy), c.w, c.h,
                boxstyle=f"round,pad=0,rounding_size={max(0.01, c.r)}",
                facecolor="white", edgecolor="#B22222", linewidth=0.75,
            ))
        elif isinstance(c, SlotCut):
            ax.add_patch(FancyBboxPatch(
                (c.cx + ox - c.length / 2.0, c.cy + oy - c.height / 2.0), c.length, c.height,
                boxstyle=f"round,pad=0,rounding_size={c.height / 2.0}",
                facecolor="white", edgecolor="#B22222", linewidth=0.75,
            ))
        elif isinstance(c, CircleCut):
            ax.add_patch(MplCircle((c.cx + ox, c.cy + oy), c.dia / 2.0, facecolor="white", edgecolor="#B22222", linewidth=0.7))
    x0, y0, x1, y1 = part.bbox()
    ax.text((x0 + x1) / 2.0 + ox, y1 + oy + 2.5, part.name, fontsize=6.0, ha="center", va="bottom", color="#1A5D1A", fontweight="bold")


def _draw_3d_solid_mesh(ax, solid: Part.Shape, color: str, alpha: float = 0.88) -> None:
    verts, faces = solid.tessellate(0.6)
    tris = []
    for f in faces:
        # Map FreeCAD (X, Y=up, Z=depth) -> matplotlib (X, Z=depth, Y=up)
        tri = [(verts[idx].x, verts[idx].z, verts[idx].y) for idx in f]
        tris.append(tri)
    coll = Poly3DCollection(tris, facecolors=color, edgecolors="none", alpha=alpha)
    ax.add_collection3d(coll)
    for edge in solid.Edges:
        pts = edge.discretize(8) if edge.Length > 2.0 and type(edge.Curve).__name__ != "Line" else [edge.Vertexes[0].Point, edge.Vertexes[-1].Point]
        ax.plot([p.x for p in pts], [p.z for p in pts], [p.y for p in pts], color="#4A3219", linewidth=0.45, alpha=0.9)


def render_guide(
    out_png: Path,
    out_pdf: Path,
    panels_info: list[tuple[str, list[tuple[str, list[tuple[WoodPart2D, float, float]]]], list[Part.Shape], float]],
) -> None:
    fig = plt.figure(figsize=(16.54, 11.69), dpi=200)  # A3 Landscape
    fig.patch.set_facecolor("#F7F6F2")

    fig.suptitle(
        f"SYNERGYHUB RACK — 3.0 mm BIRKEKRYDSFINER, LIMFRI SAMLING (BEAMBOX PRO <= 580x355 mm | KERF = {KERF:.2f} mm)",
        fontsize=14.5, fontweight="bold", color="#1E293B", y=0.975,
    )
    fig.text(
        0.5, 0.948,
        f"Roed = DXF CUT (indtrukne LUKKEDE slidser {slot_w():.2f} mm, tappe +{KERF:.2f} mm)  |  Groen = DXF ENGRAVE  |  "
        f"4x M3x12 T-slidser pr. panel  |  Panel B forbliver i staal/alu",
        ha="center", fontsize=9.5, color="#475569",
    )

    part_colors = ["#E8C99B", "#D9B382", "#CFA36E", "#C99A63", "#DEC08F", "#B88952", "#CCA06B", "#E2BB80"]

    for row_idx, (title, sheet_groups, solids, tray_d) in enumerate(panels_info):
        n_sheets = len(sheet_groups)
        total_w = 0.56
        gap_ax = 0.02 if n_sheets > 1 else 0.0
        sub_w = (total_w - gap_ax * (n_sheets - 1)) / n_sheets
        for s_idx, (sub_title, placements) in enumerate(sheet_groups):
            ax2d = fig.add_axes([0.04 + s_idx * (sub_w + gap_ax), 0.655 - row_idx * 0.285, sub_w, 0.24])
            ax2d.set_facecolor("white")
            for p, ox, oy in placements:
                _draw_2d_part(ax2d, p, ox, oy)
            max_x = max(p.bbox()[2] + ox for p, ox, oy in placements) + 12.0
            max_y = max(p.bbox()[3] + oy for p, ox, oy in placements) + 16.0
            ax2d.set_xlim(-5.0, max_x)
            ax2d.set_ylim(-5.0, max_y)
            ax2d.set_aspect("equal", adjustable="box")
            ax2d.set_title(sub_title, fontsize=9.2, fontweight="bold", loc="left", color="#0F172A")
            ax2d.tick_params(labelsize=6.5)
            ax2d.grid(True, linestyle=":", alpha=0.35)

        # Right 36%: 3D Isometric assembled view
        ax3d = fig.add_axes([0.62, 0.64 - row_idx * 0.285, 0.36, 0.265], projection="3d")
        ax3d.set_facecolor("#F7F6F2")
        for idx, s in enumerate(solids):
            _draw_3d_solid_mesh(ax3d, s, part_colors[idx % len(part_colors)], alpha=0.88)
        z_max = 100.0 if row_idx == 0 else 60.0
        ax3d.set_xlim(0, PANEL_W)
        ax3d.set_ylim(0, max(200.0, tray_d + 15.0))
        ax3d.set_zlim(0, z_max)
        ax3d.set_box_aspect([PANEL_W, max(200.0, tray_d + 15.0), z_max * 1.15])
        ax3d.view_init(elev=24, azim=-58)
        ax3d.set_title(f"{title} — 3D Samlet (0 kollisioner)", fontsize=10, fontweight="bold", color="#0F172A")
        ax3d.set_xlabel("X (mm)", fontsize=7)
        ax3d.set_ylabel("Dybde Z (mm)", fontsize=7)
        ax3d.set_zlabel("Hoejde Y (mm)", fontsize=7)
        ax3d.tick_params(labelsize=6.5)

    # Footer Box (cleanly wrapped across 3 lines)
    fig.text(
        0.04, 0.012,
        f"LIMFRI SAMLING 3 mm (KERF={KERF:.2f} mm): 1) Skaar foerst kerf_test_comb_3mm.dxf og tjek pasform (DXF forkompenseret -> {slot_w():.2f} mm lukkede slidser).\n"
        f"2) Alle tappe gaar i indtrukne LUKKEDE gennemgaaende slidser: bund Y={Y_FLOOR:.1f}..{Y_FLOOR_TOP:.1f} mm ({Y_FLOOR:.1f} mm massiv kant), sidevaegge {SIDE_INSET:.1f} mm inde.\n"
        f"3) Laas 4 hjoerner med M3x12 + M3 moetrik i T-slids (OE{M3_HOLE_DIA:.1f} mm hul, moetrik {TSLOT_NUT_U0:.1f}-{TSLOT_NUT_U1:.1f} mm inde). Ingen lim.  "
        "4) Brug ekstra brede M6 skiver (OE20-25 mm) paa rackskinner + L-skinner bag Panel A.",
        fontsize=8.0, color="#1E293B", linespacing=1.35,
        bbox=dict(boxstyle="round,pad=0.5", facecolor="#FEF3C7", edgecolor="#D97706", linewidth=1.0),
    )

    fig.savefig(out_png, dpi=200)
    fig.savefig(out_pdf)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Main Execution & FreeCAD Collision Audit
# ---------------------------------------------------------------------------
def main() -> None:
    out_dir = Path(__file__).resolve().parent / "lasercut-wood-3mm"
    out_dir.mkdir(parents=True, exist_ok=True)

    specs = [
        (
            "Panel A (2U - FG-30G + FS-108F + 2x RPi5)",
            [
                ("panel_a_2u_wood_3mm_ark1.dxf", ["A1_Faceplate_2U", "A2_Floor", "A8_RPi_Mid_Shelf"]),
                ("panel_a_2u_wood_3mm_ark2.dxf", ["A5_Rear_Wall", "A3_Side_Left", "A4_Side_Right", "A6_Divider_Left", "A7_Divider_Right"]),
            ],
            "panel_a_wood_3mm_assembled.step",
            build_panel_a,
            PA_TRAY_D,
        ),
        (
            "Panel C (1U - UCG-Fiber)",
            [("panel_c_1u_wood_3mm.dxf", None)],
            "panel_c_wood_3mm_assembled.step",
            build_panel_c,
            PC_TRAY_D,
        ),
        (
            "Panel D (1U - Data Diode)",
            [("panel_d_1u_wood_3mm.dxf", None)],
            "panel_d_wood_3mm_assembled.step",
            build_panel_d,
            PD_TRAY_D,
        ),
    ]

    panels_guide_data = []
    total_collisions = 0
    invalid_solids = 0
    web_errors = 0
    max_sheet_w = 580.0
    max_sheet_h = 355.0

    for title, dxf_sheets, step_name, builder, tray_d in specs:
        print(f"=== Building {title} (nominal 3D check + KERF={KERF:.2f} mm DXF, max bed {max_sheet_w:.0f}x{max_sheet_h:.0f}) ===")
        # Nominal geometry (kerf=0.0) for 3D solid & 0-collision STEP assembly
        assembly_3d, _ = builder(kerf=0.0)
        world_solids: list[Part.Shape] = []

        for part2d, origin, u_vec, v_vec, w_vec in assembly_3d:
            local_solid = part2d_to_local_solid(part2d, T_WOOD)
            world_solid = map_solid_to_world(local_solid, origin, u_vec, v_vec, w_vec)
            valid = world_solid.isValid()
            vol = world_solid.Volume
            if not valid or vol <= 1.0:
                invalid_solids += 1
            print(f"  {part2d.name:20s}: valid={valid}, vol={vol:9.1f} mm3, bbox2d={part2d.width():.1f}x{part2d.height():.1f} mm")
            world_solids.append(world_solid)

        # Pairwise boolean collision check across all mating solids
        n = len(world_solids)
        panel_cols = 0
        for i in range(n):
            for j in range(i + 1, n):
                inter = world_solids[i].common(world_solids[j])
                if inter.Volume > 0.05:
                    panel_cols += 1
                    print(f"  [COLLISION] {assembly_3d[i][0].name} <-> {assembly_3d[j][0].name}: {inter.Volume:.3f} mm3")
        total_collisions += panel_cols
        print(f"  Pairwise collisions: {panel_cols}")

        # Export assembled STEP
        comp = Part.Compound(world_solids)
        step_path = out_dir / step_name
        comp.exportStep(str(step_path))
        print(f"  Wrote STEP: {step_path.name}")

        # Kerf-compensated geometry (kerf=KERF) for 1:1 laser-cut DXF sheets
        assembly_dxf, _ = builder(kerf=KERF)
        parts_2d_dxf = [part2d for part2d, *_ in assembly_dxf]
        by_name = {p.name: p for p in parts_2d_dxf}
        for p2d in parts_2d_dxf:
            n_err, m_edge, m_cc = audit_part_webs(p2d)
            web_errors += n_err
            print(f"  {p2d.name:20s}: min web to edge={m_edge:6.2f} mm, min web cut-cut={m_cc:6.2f} mm")
        # Rear-wall check: >= 6 mm solid between side-wall mortises and vent cutouts
        for p2d in parts_2d_dxf:
            if "Rear_Wall" not in p2d.name:
                continue
            vents = [c for c in p2d.cuts if isinstance(c, RectCut) and c.r > 0.0]
            side_slots = [c for c in p2d.cuts if isinstance(c, RectCut) and c.r == 0.0
                          and (abs(c.x0 - (SW_L_X0 + KERF / 2.0)) < 1e-6 or abs(c.x0 - (SW_R_X0 + KERF / 2.0)) < 1e-6)]
            gap = min(_cut_prism(s).distToShape(_cut_prism(v))[0] for s in side_slots for v in vents)
            print(f"  {p2d.name:20s}: side mortise <-> vent clear wood = {gap:.2f} mm")
            if gap < 6.0:
                web_errors += 1

        sheet_groups = []
        for dxf_name, part_names in dxf_sheets:
            sheet_parts = parts_2d_dxf if part_names is None else [by_name[nm] for nm in part_names]
            dxf_path = out_dir / dxf_name
            placements, sw, sh = export_panel_dxf(dxf_path, title, sheet_parts)
            print(f"  Wrote DXF : {dxf_name:32s} -> {sw:.1f} x {sh:.1f} mm (KERF={KERF:.2f}, slot={slot_w():.2f})")
            assert sw <= max_sheet_w and sh <= max_sheet_h, f"{dxf_name} ({sw:.1f}x{sh:.1f}) exceeds {max_sheet_w}x{max_sheet_h}"
            sheet_groups.append((f"{dxf_name} ({sw:.0f}x{sh:.0f} mm)", placements))

        panels_guide_data.append((title, sheet_groups, world_solids, tray_d))

    # Export kerf test comb
    comb_path = out_dir / "kerf_test_comb_3mm.dxf"
    export_kerf_test_comb_dxf(comb_path)
    print(f"=== Wrote Kerf Comb: {comb_path.name} ===")

    # Render A3 visual guide
    png_path = out_dir / "lasercut_wood_3mm_guide.png"
    pdf_path = out_dir / "lasercut_wood_3mm_guide.pdf"
    render_guide(png_path, pdf_path, panels_guide_data)
    print(f"=== Wrote Guide: {png_path.name} & {pdf_path.name} ===")

    print(f"=== Summary: invalid_solids={invalid_solids}, total_collisions={total_collisions}, web_errors={web_errors} ===")
    if invalid_solids > 0 or total_collisions > 0 or web_errors > 0:
        raise RuntimeError(f"Audit failed: invalid_solids={invalid_solids}, total_collisions={total_collisions}, web_errors={web_errors}")
    print("ALL 3mm WOOD LASER-CUT PANELS BUILT GLUE-FREE WITH 0 COLLISIONS, 100% VALID SOLIDS AND CLEAN WEBS.")


if __name__ == "__main__":
    main()
