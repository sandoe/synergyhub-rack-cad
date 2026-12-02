#!/usr/bin/env python3
"""
3D-Printable Modular CAD Generator (STL, STEP, FCStd) for SynergyHub Panels C & D.

Engineered specifically for Prusa MK4 (250 x 210 x 220 mm) and Prusa XL (360 x 360 x 360 mm)
in ASA or PETG-CF with 100% support-free flat printing:
  - Panel C (1U UniFi UCG-Fiber):
      Split into 3 structural cradle sections (X = 121.30 & 361.30 mm) + 1 bolt-on flat top bezel bar
      so the 214.5 mm UCG-Fiber window is completely uncut and prints without any bridging/supports.
  - Panel D (1U Data Diode: 2x RPi 5 + 2x TP-Link MC210CS + 1x2 Fiber Splitter):
      Split into 2 mirror-symmetric halves (X = 241.30 mm, 241.30 x 145.00 mm each) + 2 bolt-on top bars,
      with integral M2.5 heat-set standoff bosses (OD 7.5 mm, bore 3.8 x 5.5 mm), longitudinal stiffening
      walls/ribs, 12 mm twin center M4x20 mating flanges, and a rear splitter bay.

Outputs inside rack-cad/3d-print/:
  - Individual ready-to-print .stl, .step, .FCStd files (oriented flat on build plate, Z-up)
  - Full assembled verification files: panel_c_3dp_assembled.step, panel_d_3dp_assembled.step
  - Dimensioned A3 print & assembly guide: 3dprint_panels_c_d_guide.png / .pdf

Run inside kugleramme-freecad Docker container:
  docker run --rm -v /home/aso/Dokumenter/github/SynergyHub/rack-cad:/work \
    kugleramme-freecad:latest sh -c \
    "python3 /work/generate_3dprint_panels.py && rm -f /work/3d-print/*.FCStd1 && chown -R $(id -u):$(id -g) /work/3d-print"
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

sys.path.append("/usr/lib/freecad/lib")
sys.path.append(str(Path(__file__).resolve().parent))

import FreeCAD
import Import
import MeshPart
import Part
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

import generate_rack_drawings as grd

OUT_DIR = Path(__file__).resolve().parent / "3d-print"

# ==============================================================================
# 1. PRINTER ENVELOPES & 3D-PRINT MECHANICAL CONSTANTS (mm)
# ==============================================================================
MK4_BED_X, MK4_BED_Y, MK4_BED_Z = 250.0, 210.0, 220.0
XL_BED_X, XL_BED_Y, XL_BED_Z = 360.0, 360.0, 360.0

PANEL_W = grd.PANEL_W         # 482.60 mm
U1_H = grd.U1_H               # 43.65 mm
TRAY_X0 = 18.80               # inside 450.00 mm rail opening (16.30..466.30)
TRAY_X1 = PANEL_W - TRAY_X0   # 463.80 mm
TRAY_D = 145.00               # tray depth behind front face

# Structural wall thicknesses for ASA / PETG-CF
FLOOR_T = 4.00
FACE_T = 5.00
EAR_T = 6.00                  # thicker rack ear + solid transition (no bend relief notches!)
SIDE_WALL_T = 4.00
SIDE_WALL_H = 34.00           # Y = 4.0..38.0 (clears U1 top 43.65 comfortably)
REAR_WALL_T = 4.00
REAR_WALL_H = 12.00           # Y = 4.0..16.0 (rear stiffening lip)
PILLAR_BOSS_Z = 10.00         # Z = 0..10.0 behind front pillars for M3 top bar heat-set inserts

# Joint hardware (twin mating flanges = 12.0 mm grip -> M4 x 20 mm bolts + washers + locknuts)
FLANGE_T = 6.00
FLANGE_H = 26.00              # Y = 4.0..30.0 (stays below 1U top & keeps center rigid)
FLANGE_Z0 = 14.00             # clears PILLAR_BOSS_Z (0..10.0)
FLANGE_Z1 = 141.00            # meets rear wall cleanly
M4_HOLE_DIA = 4.40            # clearance hole for M4x20 mm bolt
M4_BOLT_Z = [26.0, 58.0, 92.0, 124.0]
M4_BOLT_Y = 17.0

# M3 heat-set insert + top bar fastening
M3_CLEAR_DIA = 3.40
M3_CBORE_DIA = 6.20
M3_CBORE_DEPTH = 3.20
M3_INSERT_BORE = 4.20         # standard Ruthex/CNC Kitchen M3x5.7 heat-set bore
M3_INSERT_DEPTH = 8.50        # 8.5 mm bore gives >=1.45 mm bottom clearance for M3x10 screws

# Panel D M2.5 heat-set standoff bosses for 2x RPi 5
M25_BOSS_OD = 7.50
M25_BOSS_H = 4.00             # lifts PCB underside to Y = 4.0 + 4.0 = 8.00 mm
M25_INSERT_BORE = 3.80        # M2.5x4 heat-set insert bore
M25_BORE_DEPTH = 5.50         # extends 1.5 mm into 4.0 mm floor (leaves 2.5 mm solid floor under insert)

# Panel C (1U UCG-Fiber: 212.8 x 30.0 x 127.6 mm) splits at X = 121.30 & 361.30
PC_SPLIT_L = 121.30
PC_SPLIT_R = 361.30           # center span = 240.00 mm (uncut 214.5 mm cradle + twin 12.75 mm shoulders)
PC_CUT_X0 = grd.PC_CUT_X0     # 134.05 mm
PC_CUT_X1 = grd.PC_CUT_X1     # 348.55 mm
PC_CUT_Y0 = 6.00              # 4.0 floor + 2.5 feet = 6.5 mm -> 0.5 mm lower clearance
PC_CUT_Y1 = 37.50             # 31.50 mm opening height, 6.15 mm removable top bar
PC_M3_XS = [PC_SPLIT_L + (PC_CUT_X0 - PC_SPLIT_L) / 2.0, PC_CUT_X1 + (PC_SPLIT_R - PC_CUT_X1) / 2.0]  # 127.675, 354.925

# Panel D (1U Data Diode) symmetric split at X = 241.30 mm (middle of 28.60 mm center pillar)
PD_SPLIT_X = PANEL_W / 2.0    # 241.30 mm
PD_CUT_Y0 = 7.50              # 4.0 floor + 4.0 feet = 8.0 mm (or RPi PCB @ Y=8.0) -> 0.5 mm lower clearance
PD_CUT_Y1 = 36.00             # 28.50 mm opening height (fits 27 mm MC210CS + 23 mm RPi 5), 7.65 mm top bar
PD_RIB_X = 116.70             # internal 4 mm rib centered in 28.6 mm pillar between RPi TX & MC210CS A
PD_M3_LEFT_XS = [31.85, 116.70, 234.15]
PD_M3_RIGHT_XS = [PANEL_W - x for x in reversed(PD_M3_LEFT_XS)]


# ==============================================================================
# 2. GEOMETRY HELPERS (LOCAL PANEL COORDS: X=right, Y=up, Z=depth)
# ==============================================================================
V = FreeCAD.Vector


def make_box(x0: float, y0: float, z0: float, dx: float, dy: float, dz: float) -> Part.Shape:
    return Part.makeBox(dx, dy, dz, V(x0, y0, z0))


def make_cyl_y(cx: float, y0: float, cz: float, r: float, dy: float) -> Part.Shape:
    return Part.makeCylinder(r, dy, V(cx, y0, cz), V(0, 1, 0))


def make_cyl_x(x0: float, cy: float, cz: float, r: float, dx: float) -> Part.Shape:
    return Part.makeCylinder(r, dx, V(x0, cy, cz), V(1, 0, 0))


def make_cyl_z(cx: float, cy: float, z0: float, r: float, dz: float) -> Part.Shape:
    return Part.makeCylinder(r, dz, V(cx, cy, z0), V(0, 0, 1))


def make_slot_z(cx: float, cy: float, length: float, height: float, z0: float, dz: float) -> Part.Shape:
    return grd.make_slot_extrude_z(cx, cy, length, height, z0, dz)


def make_slot_y(cx: float, cz: float, lx: float, hz: float, y0: float, dy: float) -> Part.Shape:
    return grd.make_slot_extrude_y(cx, cz, lx, hz, y0, dy)


def make_ear_block(is_left: bool, gusset_h: float = SIDE_WALL_H + FLOOR_T) -> Part.Shape:
    """Solid 1U rack ear + transition to tray side wall (no bend-relief notches!)."""
    if is_left:
        ear = make_box(0.0, 0.0, 0.0, TRAY_X0, U1_H, EAR_T)
        gusset = make_box(TRAY_X0, 0.0, 0.0, SIDE_WALL_T, gusset_h, 18.0)
        return ear.fuse(gusset)
    else:
        ear = make_box(TRAY_X1, 0.0, 0.0, TRAY_X0, U1_H, EAR_T)
        gusset = make_box(TRAY_X1 - SIDE_WALL_T, 0.0, 0.0, SIDE_WALL_T, gusset_h, 18.0)
        return ear.fuse(gusset)


def cut_ear_slots(is_left: bool) -> list[Part.Shape]:
    x = grd.X_HOLE_L if is_left else grd.X_HOLE_R
    return [make_slot_z(x, y, grd.SLOT_L, grd.SLOT_H, -1.0, EAR_T + 2.0) for y in grd.U1_SLOT_Y]


def make_m4_flange_holes(x_start: float, dx: float) -> list[Part.Shape]:
    return [make_cyl_x(x_start, M4_BOLT_Y, zb, M4_HOLE_DIA / 2.0, dx) for zb in M4_BOLT_Z]


def orient_flat_on_bed(shape: Part.Shape) -> Part.Shape:
    """
    Rotate assembly coordinates (X_right, Y_up, Z_depth) to print-ready STL orientation:
      - Tray floor (Y=0) lies flat on print bed (Z_stl = 0)
      - X_stl = x - xMin >= 0
      - Y_stl = TRAY_D - Z_depth (rear wall near Y=0, front face at Y=145)
      - Z_stl = Y_up (0..43.65)
    """
    s = shape.copy()
    s.rotate(V(0, 0, 0), V(1, 0, 0), 90.0)
    bb = s.BoundBox
    s.translate(V(-bb.XMin, -bb.YMin, -bb.ZMin))
    return s


# ==============================================================================
# 3. PANEL C (1U UNIFI UCG-FIBER) — 3 MODULAR PIECES + 1 FLAT TOP BAR
# ==============================================================================
def build_panel_c_parts() -> dict[str, Part.Shape]:
    # --- Left Wing (X = 0..121.30) ---
    parts_l = [
        make_ear_block(is_left=True),
        make_box(TRAY_X0, 0.0, 0.0, PC_SPLIT_L - TRAY_X0, U1_H, FACE_T),            # front face
        make_box(TRAY_X0, 0.0, 0.0, PC_SPLIT_L - TRAY_X0, FLOOR_T, TRAY_D),         # 4 mm tray floor
        make_box(TRAY_X0, FLOOR_T, 0.0, SIDE_WALL_T, SIDE_WALL_H, TRAY_D),          # outer side rib
        make_box(TRAY_X0 + SIDE_WALL_T, FLOOR_T, TRAY_D - REAR_WALL_T,
                 PC_SPLIT_L - TRAY_X0 - SIDE_WALL_T, REAR_WALL_H, REAR_WALL_T),     # rear stiffening wall
        make_box(PC_SPLIT_L - FLANGE_T, FLOOR_T, FLANGE_Z0, FLANGE_T, FLANGE_H, FLANGE_Z1 - FLANGE_Z0),  # M4 mating flange
    ]
    solid_l = parts_l[0]
    for p in parts_l[1:]:
        solid_l = solid_l.fuse(p)

    cuts_l = cut_ear_slots(is_left=True)
    # Support-free VERTICAL vent slots on front wing (only 5 mm bridge!)
    for vx in (42.0, 56.0, 70.0, 84.0, 98.0):
        cuts_l.append(make_slot_z(vx, 22.0, 5.0, 22.0, -1.0, FACE_T + 2.0))
    # Rear zip-tie slot on floor
    cuts_l.append(make_slot_y(70.0, 132.0, 10.0, 3.5, -1.0, FLOOR_T + 2.0))
    cuts_l.extend(make_m4_flange_holes(PC_SPLIT_L - FLANGE_T - 1.0, FLANGE_T + 2.0))
    solid_l = solid_l.cut(Part.makeCompound(cuts_l)).removeSplitter()

    # --- Center UCG-Fiber Cradle (X = 121.30..361.30, open top bezel Y = 6.0..37.5 -> NO bridges!) ---
    w_c = PC_SPLIT_R - PC_SPLIT_L  # 240.00
    parts_c = [
        # Bottom tray floor across entire 240 mm cradle
        make_box(PC_SPLIT_L, 0.0, 0.0, w_c, FLOOR_T, TRAY_D),
        # Lower front sill under UCG-Fiber window
        make_box(PC_SPLIT_L, FLOOR_T, 0.0, w_c, PC_CUT_Y0 - FLOOR_T, FACE_T),
        # Left & right front shoulder pillars (thickened to Z=10.0 for M3 heat-set inserts)
        make_box(PC_SPLIT_L, FLOOR_T, 0.0, PC_CUT_X0 - PC_SPLIT_L, PC_CUT_Y1 - FLOOR_T, PILLAR_BOSS_Z),
        make_box(PC_CUT_X1, FLOOR_T, 0.0, PC_SPLIT_R - PC_CUT_X1, PC_CUT_Y1 - FLOOR_T, PILLAR_BOSS_Z),
        # Left & right M4 mating flanges
        make_box(PC_SPLIT_L, FLOOR_T, FLANGE_Z0, FLANGE_T, FLANGE_H, FLANGE_Z1 - FLANGE_Z0),
        make_box(PC_SPLIT_R - FLANGE_T, FLOOR_T, FLANGE_Z0, FLANGE_T, FLANGE_H, FLANGE_Z1 - FLANGE_Z0),
        # Rear 12 mm stiffening wall across center
        make_box(PC_SPLIT_L, FLOOR_T, TRAY_D - REAR_WALL_T, w_c, REAR_WALL_H, REAR_WALL_T),
    ]
    solid_c = parts_c[0]
    for p in parts_c[1:]:
        solid_c = solid_c.fuse(p)

    cuts_c = []
    # 4+4 M4 mating holes
    cuts_c.extend(make_m4_flange_holes(PC_SPLIT_L - 1.0, FLANGE_T + 2.0))
    cuts_c.extend(make_m4_flange_holes(PC_SPLIT_R - FLANGE_T - 1.0, FLANGE_T + 2.0))
    # 2x M3 heat-set bores on top of shoulders (Y = 37.50 downward)
    for mx in PC_M3_XS:
        cuts_c.append(make_cyl_y(mx, PC_CUT_Y1 - M3_INSERT_DEPTH, 5.5, M3_INSERT_BORE / 2.0, M3_INSERT_DEPTH + 1.0))
    # Tray floor cooling slots under UCG-Fiber + zip-tie slots
    for vx in (175.0, 241.3, 307.6):
        for vz in (38.0, 72.0, 106.0):
            cuts_c.append(make_slot_y(vx, vz, 36.0, 5.5, -1.0, FLOOR_T + 2.0))
    for zx in (130.5, 352.0):
        for zz in (40.0, 95.0):
            cuts_c.append(make_slot_y(zx, zz, 3.0, 8.0, -1.0, FLOOR_T + 2.0))
    for rx in (160.0, 241.3, 322.0):
        cuts_c.append(make_slot_y(rx, 133.5, 10.0, 3.5, -1.0, FLOOR_T + 2.0))
    solid_c = solid_c.cut(Part.makeCompound(cuts_c)).removeSplitter()

    # --- Right Wing (X = 361.30..482.60) ---
    parts_r = [
        make_ear_block(is_left=False),
        make_box(PC_SPLIT_R, 0.0, 0.0, TRAY_X1 - PC_SPLIT_R, U1_H, FACE_T),
        make_box(PC_SPLIT_R, 0.0, 0.0, TRAY_X1 - PC_SPLIT_R, FLOOR_T, TRAY_D),
        make_box(TRAY_X1 - SIDE_WALL_T, FLOOR_T, 0.0, SIDE_WALL_T, SIDE_WALL_H, TRAY_D),
        make_box(PC_SPLIT_R, FLOOR_T, TRAY_D - REAR_WALL_T,
                 TRAY_X1 - PC_SPLIT_R - SIDE_WALL_T, REAR_WALL_H, REAR_WALL_T),
        make_box(PC_SPLIT_R, FLOOR_T, FLANGE_Z0, FLANGE_T, FLANGE_H, FLANGE_Z1 - FLANGE_Z0),
    ]
    solid_r = parts_r[0]
    for p in parts_r[1:]:
        solid_r = solid_r.fuse(p)

    cuts_r = cut_ear_slots(is_left=False)
    for vx in (384.6, 398.6, 412.6, 426.6, 440.6):
        cuts_r.append(make_slot_z(vx, 22.0, 5.0, 22.0, -1.0, FACE_T + 2.0))
    cuts_r.append(make_slot_y(412.6, 132.0, 10.0, 3.5, -1.0, FLOOR_T + 2.0))
    cuts_r.extend(make_m4_flange_holes(PC_SPLIT_R - 1.0, FLANGE_T + 2.0))
    solid_r = solid_r.cut(Part.makeCompound(cuts_r)).removeSplitter()

    # --- Flat Bolt-On Top Bar (X = 121.30..361.30, Y = 37.50..43.65, Z = 0..10.0) ---
    top_bar = make_box(PC_SPLIT_L, PC_CUT_Y1, 0.0, w_c, U1_H - PC_CUT_Y1, PILLAR_BOSS_Z)
    # Cut M3 through-holes and counterbores sequentially (overlapping compound cuts break OCCT)
    tb_through = [make_cyl_y(mx, PC_CUT_Y1 - 1.0, 5.5, M3_CLEAR_DIA / 2.0, (U1_H - PC_CUT_Y1) + 2.0) for mx in PC_M3_XS]
    tb_cbore = [make_cyl_y(mx, U1_H - M3_CBORE_DEPTH, 5.5, M3_CBORE_DIA / 2.0, M3_CBORE_DEPTH + 1.0) for mx in PC_M3_XS]
    top_bar = top_bar.cut(Part.makeCompound(tb_through)).cut(Part.makeCompound(tb_cbore)).removeSplitter()

    return {
        "panel_c_3dp_left": solid_l,
        "panel_c_3dp_center": solid_c,
        "panel_c_3dp_right": solid_r,
        "panel_c_3dp_top_bar": top_bar,
    }


# ==============================================================================
# 4. PANEL D (1U DATA DIODE) — 2 MIRROR HALVES + 2 FLAT TOP BARS
# ==============================================================================
def build_panel_d_parts() -> dict[str, Part.Shape]:
    def build_half(is_left: bool) -> Part.Shape:
        x0 = TRAY_X0 if is_left else PD_SPLIT_X
        w_tray = (PD_SPLIT_X - TRAY_X0) if is_left else (TRAY_X1 - PD_SPLIT_X)
        rpi_x0 = grd.PD_RPI_TX_X0 if is_left else grd.PD_RPI_RX_X0
        rpi_x1 = grd.PD_RPI_TX_X1 if is_left else grd.PD_RPI_RX_X1
        mc_x0 = grd.PD_MC_A_X0 if is_left else grd.PD_MC_B_X0
        mc_x1 = grd.PD_MC_A_X1 if is_left else grd.PD_MC_B_X1
        rib_x = PD_RIB_X if is_left else (PANEL_W - PD_RIB_X)
        fl_x0 = PD_SPLIT_X - FLANGE_T if is_left else PD_SPLIT_X
        m3_xs = PD_M3_LEFT_XS if is_left else PD_M3_RIGHT_XS
        hx_list = grd.PD_RPI_TX_HX if is_left else grd.PD_RPI_RX_HX

        # Pillars between open-top cutouts (Y = 4.0..36.0)
        if is_left:
            pillars = [
                (TRAY_X0, rpi_x0 - TRAY_X0),
                (rpi_x1, mc_x0 - rpi_x1),
                (mc_x1, PD_SPLIT_X - mc_x1),
            ]
            side_x0 = TRAY_X0
        else:
            pillars = [
                (PD_SPLIT_X, mc_x0 - PD_SPLIT_X),
                (mc_x1, rpi_x0 - mc_x1),
                (rpi_x1, TRAY_X1 - rpi_x1),
            ]
            side_x0 = TRAY_X1 - SIDE_WALL_T

        solids = [
            make_ear_block(is_left=is_left, gusset_h=PD_CUT_Y1),
            make_box(x0, 0.0, 0.0, w_tray, FLOOR_T, TRAY_D),                               # 4 mm tray floor
            make_box(x0, FLOOR_T, 0.0, w_tray, PD_CUT_Y0 - FLOOR_T, FACE_T),                # lower front sill
            make_box(side_x0, FLOOR_T, PILLAR_BOSS_Z, SIDE_WALL_T, SIDE_WALL_H, TRAY_D - PILLAR_BOSS_Z),  # outer side wall
            make_box(rib_x - 2.0, FLOOR_T, PILLAR_BOSS_Z, 4.0, 14.0, TRAY_D - PILLAR_BOSS_Z - REAR_WALL_T),  # longitudinal rib
            make_box(x0, FLOOR_T, TRAY_D - REAR_WALL_T, w_tray, REAR_WALL_H, REAR_WALL_T),  # rear stiffening lip
            make_box(fl_x0, FLOOR_T, FLANGE_Z0, FLANGE_T, FLANGE_H, FLANGE_Z1 - FLANGE_Z0), # M4 center flange
        ]
        for px0, pw in pillars:
            solids.append(make_box(px0, FLOOR_T, 0.0, pw, PD_CUT_Y1 - FLOOR_T, PILLAR_BOSS_Z))

        # 4x M2.5 integral standoff bosses (OD 7.5 mm, Y = 4.0..8.0 mm)
        for hx in hx_list:
            for hz in grd.PD_RPI_HZ:
                solids.append(make_cyl_y(hx, FLOOR_T, hz, M25_BOSS_OD / 2.0, M25_BOSS_H))

        solid = solids[0]
        for p in solids[1:]:
            solid = solid.fuse(p)

        cuts = cut_ear_slots(is_left=is_left)
        cuts.extend(make_m4_flange_holes(fl_x0 - 1.0, FLANGE_T + 2.0))
        # M3 heat-set bores on top of front pillars (Y = 36.00 downward)
        for mx in m3_xs:
            cuts.append(make_cyl_y(mx, PD_CUT_Y1 - M3_INSERT_DEPTH, 5.5, M3_INSERT_BORE / 2.0, M3_INSERT_DEPTH + 1.0))
        # M2.5 blind heat-set insert bores (top Y=8.0 down 5.5 mm to Y=2.5, leaving 2.5 mm floor)
        for hx in hx_list:
            for hz in grd.PD_RPI_HZ:
                cuts.append(make_cyl_y(hx, (FLOOR_T + M25_BOSS_H) - M25_BORE_DEPTH, hz,
                                       M25_INSERT_BORE / 2.0, M25_BORE_DEPTH + 1.0))

        # Ventilation + retention zip-tie slots on tray floor
        mc_xc = (mc_x0 + mc_x1) / 2.0
        for vx in (mc_xc - 18.0, mc_xc + 18.0):
            for vz in (26.0, 50.0):
                cuts.append(make_slot_y(vx, vz, 22.0, 5.0, -1.0, FLOOR_T + 2.0))
        for zx in (mc_x0 - 6.0, mc_x1 + 6.0):
            for zz in (26.0, 58.0):
                cuts.append(make_slot_y(zx, zz, 3.0, 8.0, -1.0, FLOOR_T + 2.0))
        # 1x2 Fiber Splitter zip-tie slots on left half behind MC210CS A (clear of center flange!)
        if is_left:
            for sx in (142.0, 208.0):
                for sz in (92.0, 118.0):
                    cuts.append(make_slot_y(sx, sz, 3.0, 8.0, -1.0, FLOOR_T + 2.0))
        # Rear cable routing slots
        for rx in (([68.0, 115.0, 175.0]) if is_left else ([305.0, 368.0, 414.0])):
            cuts.append(make_slot_y(rx, 132.0, 9.0, 3.5, -1.0, FLOOR_T + 2.0))

        return solid.cut(Part.makeCompound(cuts)).removeSplitter()

    def build_top_bar(is_left: bool) -> Part.Shape:
        x0 = TRAY_X0 if is_left else PD_SPLIT_X
        w_bar = (PD_SPLIT_X - TRAY_X0) if is_left else (TRAY_X1 - PD_SPLIT_X)
        m3_xs = PD_M3_LEFT_XS if is_left else PD_M3_RIGHT_XS
        bar = make_box(x0, PD_CUT_Y1, 0.0, w_bar, U1_H - PD_CUT_Y1, PILLAR_BOSS_Z)
        cuts_t = [make_cyl_y(mx, PD_CUT_Y1 - 1.0, 5.5, M3_CLEAR_DIA / 2.0, (U1_H - PD_CUT_Y1) + 2.0) for mx in m3_xs]
        cuts_c = [make_cyl_y(mx, U1_H - M3_CBORE_DEPTH, 5.5, M3_CBORE_DIA / 2.0, M3_CBORE_DEPTH + 1.0) for mx in m3_xs]
        return bar.cut(Part.makeCompound(cuts_t)).cut(Part.makeCompound(cuts_c)).removeSplitter()

    return {
        "panel_d_3dp_left": build_half(True),
        "panel_d_3dp_right": build_half(False),
        "panel_d_3dp_top_bar_left": build_top_bar(True),
        "panel_d_3dp_top_bar_right": build_top_bar(False),
    }


# ==============================================================================
# 5. AUDIT, EXPORT (STL/STEP/FCStd) & A3 VISUAL PRINT GUIDE
# ==============================================================================
def verify_and_export(group_name: str, parts: dict[str, Part.Shape]) -> dict[str, tuple[float, float, float]]:
    items = list(parts.items())
    # Collision check between assembled parts
    for i in range(len(items)):
        n1, s1 = items[i]
        assert s1.isValid(), f"Invalid FreeCAD solid: {n1}"
        for j in range(i + 1, len(items)):
            n2, s2 = items[j]
            if not s1.BoundBox.intersect(s2.BoundBox):
                continue
            vol = s1.common(s2).Volume
            if vol > 0.05:
                raise AssertionError(f"Mating collision in {group_name}: {n1} vs {n2} = {vol:.2f} mm^3")
    print(f"[Verify] {group_name}: {len(items)} valid solids, 0 mating collisions.")

    # Export full assembled STEP for reference
    doc_asm = FreeCAD.newDocument(f"{group_name}_assembled")
    asm_objs = []
    for pname, shp in items:
        obj = doc_asm.addObject("Part::Feature", pname)
        obj.Shape = shp
        asm_objs.append(obj)
    doc_asm.recompute()
    Import.export(asm_objs, str(OUT_DIR / f"{group_name}_assembled.step"))

    # Export each piece flat-on-bed ready to slice (STL + STEP + FCStd)
    bed_sizes: dict[str, tuple[float, float, float]] = {}
    for pname, shp in items:
        flat_shp = orient_flat_on_bed(shp)
        bb = flat_shp.BoundBox
        dx, dy, dz = bb.XLength, bb.YLength, bb.ZLength
        bed_sizes[pname] = (dx, dy, dz)

        fits_mk4 = (max(dx, dy) <= MK4_BED_X and min(dx, dy) <= MK4_BED_Y and dz <= MK4_BED_Z)
        fits_xl = (max(dx, dy) <= XL_BED_X and min(dx, dy) <= XL_BED_Y and dz <= XL_BED_Z)
        assert fits_mk4 and fits_xl, f"{pname} ({dx:.1f}x{dy:.1f}x{dz:.1f}) exceeds printer bed!"

        doc = FreeCAD.newDocument(pname)
        obj = doc.addObject("Part::Feature", pname)
        obj.Shape = flat_shp
        doc.recompute()
        doc.saveAs(str(OUT_DIR / f"{pname}.FCStd"))
        Import.export([obj], str(OUT_DIR / f"{pname}.step"))

        mesh = MeshPart.meshFromShape(Shape=flat_shp, LinearDeflection=0.12, AngularDeflection=0.35, Relative=False)
        assert mesh.isSolid() and not mesh.hasNonManifolds(), f"Non-watertight STL mesh: {pname}"
        mesh.write(str(OUT_DIR / f"{pname}.stl"))
        print(f"[3DP Export] {pname}.stl: ({dx:.2f} x {dy:.2f} x {dz:.2f} mm) | solid={mesh.isSolid()}, MK4={fits_mk4}, XL={fits_xl}")

    return bed_sizes


def add_exploded_mesh(ax, shape: Part.Shape, color: str, alpha=0.88, offset=(0.0, 0.0, 0.0)):
    pts, tris = shape.tessellate(1.0)
    ox, oy, oz = offset
    verts = [[(pts[i].x + ox, pts[i].y + oy, pts[i].z + oz) for i in tri] for tri in tris]
    ax.add_collection3d(Poly3DCollection(verts, facecolors=color, edgecolors="#0f172a", linewidths=0.14, alpha=alpha))


def render_print_guide(c_parts: dict[str, Part.Shape], d_parts: dict[str, Part.Shape],
                       c_beds: dict[str, tuple[float, float, float]], d_beds: dict[str, tuple[float, float, float]]):
    fig = plt.figure(figsize=(16.54, 11.69), dpi=200)
    fig.patch.set_facecolor("#ffffff")
    fig.suptitle(
        "SYNERGYHUB 3D-PRINT (PRUSA MK4 & PRUSA XL) — MODULÆR PANEL C (1U) & PANEL D (1U) UDEN SUPPORT",
        fontsize=13.5, fontweight="bold", y=0.97, color="#0f172a"
    )

    # Top-Left: Panel C Exploded 3D (4 parts)
    ax_c = fig.add_axes([0.02, 0.50, 0.46, 0.41], projection="3d")
    ax_c.set_title("Panel C (1U UCG-Fiber) — 3 Moduler + Bolt-On Topstykke (Ingen bridging!)", fontsize=10.2, fontweight="bold")
    c_cols = {
        "panel_c_3dp_left": ("#0284c7", (-18, 0, 0)),
        "panel_c_3dp_center": ("#38bdf8", (0, 0, 0)),
        "panel_c_3dp_right": ("#0284c7", (18, 0, 0)),
        "panel_c_3dp_top_bar": ("#f59e0b", (0, 0, 22)),
    }
    for k, shp in c_parts.items():
        col, off = c_cols[k]
        # map (x, y_up, z_depth) -> plot (x, z_depth, y_up)
        s = shp.copy()
        s.rotate(V(0, 0, 0), V(1, 0, 0), -90)
        s = s.mirror(V(0, 0, 0), V(0, 0, 1))
        add_exploded_mesh(ax_c, s, col, alpha=0.85, offset=off)
    ax_c.set_xlim(-30, 520)
    ax_c.set_ylim(-10, 160)
    ax_c.set_zlim(-5, 75)
    ax_c.set_box_aspect((550, 170, 80))
    ax_c.view_init(elev=25, azim=-58)
    ax_c.set_xlabel("X Bredde (mm)", fontsize=8)
    ax_c.set_ylabel("Dybde (mm)", fontsize=8)
    ax_c.set_zlabel("Højde (mm)", fontsize=8)
    ax_c.tick_params(labelsize=7)

    # Top-Right: Panel D Exploded 3D (4 parts)
    ax_d = fig.add_axes([0.51, 0.50, 0.46, 0.41], projection="3d")
    ax_d.set_title("Panel D (1U Data Diode) — 2 Halvdele + 2 Topstykker + M2.5 Bosser", fontsize=10.2, fontweight="bold")
    d_cols = {
        "panel_d_3dp_left": ("#16a34a", (-16, 0, 0)),
        "panel_d_3dp_right": ("#22c55e", (16, 0, 0)),
        "panel_d_3dp_top_bar_left": ("#f59e0b", (-16, 0, 22)),
        "panel_d_3dp_top_bar_right": ("#eab308", (16, 0, 22)),
    }
    for k, shp in d_parts.items():
        col, off = d_cols[k]
        s = shp.copy()
        s.rotate(V(0, 0, 0), V(1, 0, 0), -90)
        s = s.mirror(V(0, 0, 0), V(0, 0, 1))
        add_exploded_mesh(ax_d, s, col, alpha=0.85, offset=off)
    ax_d.set_xlim(-30, 520)
    ax_d.set_ylim(-10, 160)
    ax_d.set_zlim(-5, 75)
    ax_d.set_box_aspect((550, 170, 80))
    ax_d.view_init(elev=25, azim=-58)
    ax_d.set_xlabel("X Bredde (mm)", fontsize=8)
    ax_d.set_ylabel("Dybde (mm)", fontsize=8)
    ax_d.set_zlabel("Højde (mm)", fontsize=8)
    ax_d.tick_params(labelsize=7)

    # Bottom-Left: Build Plate Footprint Comparison (Prusa MK4 & Prusa XL)
    ax_b = fig.add_axes([0.05, 0.06, 0.45, 0.39])
    ax_b.set_title("Byggeplade-kontrol: Alle dele passer på Prusa MK4 (250×210) & XL (360×360)", fontsize=10, fontweight="bold")
    ax_b.add_patch(Rectangle((0, 0), XL_BED_X, XL_BED_Y, facecolor="#f8fafc", edgecolor="#64748b", lw=1.2, ls="--"))
    ax_b.add_patch(Rectangle((0, 0), MK4_BED_X, MK4_BED_Y, facecolor="#eff6ff", edgecolor="#2563eb", lw=1.8))
    ax_b.text(245, 202, "Prusa MK4 (250 × 210 mm)", ha="right", va="top", fontsize=8.5, fontweight="bold", color="#1d4ed8")
    ax_b.text(355, 352, "Prusa XL (360 × 360 mm)", ha="right", va="top", fontsize=8.5, fontweight="bold", color="#475569")

    # Show Panel D half (largest part: 241.3 x 145 mm) + Panel C center (240 x 145 mm) + top bar (240 x 10 mm)
    ax_b.add_patch(Rectangle((4, 4), 241.3, 145.0, facecolor="#bbf7d0", edgecolor="#15803d", lw=1.2, alpha=0.85))
    ax_b.text(124.6, 76.5, "Største del: panel_d_3dp_left / right\n241,3 × 145,0 × 43,65 mm (MK4 + XL)", ha="center", va="center",
              fontsize=8.2, fontweight="bold", color="#14532d")
    ax_b.add_patch(Rectangle((4, 155), 240.0, 10.0, facecolor="#fde68a", edgecolor="#b45309", lw=1.0))
    ax_b.text(124, 160, "top_bar (240 × 10 mm)", ha="center", va="center", fontsize=7.5, fontweight="bold", color="#78350f")
    ax_b.add_patch(Rectangle((252, 4), 100.0, 145.0, facecolor="none"))
    ax_b.text(180, 265, "Tip til Prusa XL (360 × 360 mm):\n• Panel C: alle 4 dele i 1–2 printjobs\n• Panel D: hele venstre+højre i 1 printjob!",
              fontsize=8.3, color="#0f172a", bbox=dict(boxstyle="round,pad=0.35", fc="#ffffff", ec="#cbd5e1"))

    ax_b.set_xlim(-10, 375)
    ax_b.set_ylim(-10, 375)
    ax_b.set_aspect("equal")
    ax_b.set_xlabel("X Byggeplade (mm)", fontsize=8)
    ax_b.set_ylabel("Y Byggeplade (mm)", fontsize=8)
    ax_b.tick_params(labelsize=7.5)

    # Bottom-Right: Material, Slicer & Hardware BOM
    ax_t = fig.add_axes([0.53, 0.05, 0.44, 0.40])
    ax_t.axis("off")
    notes = [
        ("PRINT- & MONTERINGSGUIDE (PRUSA MK4 & XL)", 10.5, "bold", "#0f172a"),
        ("Anbefalet materiale (varmt rackskab):", 9.0, "bold", "#dc2626"),
        ("• ASA (anbefalet, ~93 °C HDT) eller PETG-CF (~80 °C+, ekstra stiv)", 8.3, "normal", "#1e293b"),
        ("• Undgå PLA (blødgøres ved 50–55 °C og kryber under vægt)", 8.3, "normal", "#475569"),
        ("", 4.0, "normal", "#000"),
        ("PrusaSlicer indstillinger (0 støttemateriale nødvendigt!):", 9.0, "bold", "#1d4ed8"),
        ("• Orientering: Alle STL'er er eksporteret klar-til-print (bund fladt nedad)", 8.3, "normal", "#1e293b"),
        ("• Laghøjde: 0,20 mm Structural | Perimetre: 4–5 | Gyroid infill: 35–40 %", 8.3, "normal", "#1e293b"),
        ("", 4.0, "normal", "#000"),
        ("Samle-hardware (til 1× Panel C + 1× Panel D):", 9.0, "bold", "#15803d"),
        ("• Flange-bolte: 12× M4 × 20 mm skruer + 24× store skiver + 12× låsemøtrikker", 8.3, "normal", "#1e293b"),
        ("  (8× til Panel C venstre/højre flanger + 4× til Panel D midterflange)", 8.0, "normal", "#475569"),
        ("• Topstykker: 8× M3 × 10 mm + 8× M3×5,7 varmeindsatser (Ø4,2 mm hul)", 8.3, "normal", "#1e293b"),
        ("• RPi 5 (Panel D): 8× M2,5×4 varmeindsatser (Ø3,8 mm) + M2,5×6 mm skruer", 8.3, "normal", "#1e293b"),
        ("• Gummifødder: 2,5 mm under UCG-Fiber (Panel C) | 4,0 mm under MC210CS (Panel D)", 8.3, "normal", "#1e293b"),
        ("• Rack-ører: M6 skruer m. store skiver (eller M6 stål-bakplade ved ørerne)", 8.3, "normal", "#1e293b"),
    ]
    yp = 0.96
    for txt, fs, wt, col in notes:
        ax_t.text(0.01, yp, txt, fontsize=fs, fontweight=wt, color=col, va="top", transform=ax_t.transAxes)
        yp -= 0.056

    for ext in ("png", "pdf"):
        out = OUT_DIR / f"3dprint_panels_c_d_guide.{ext}"
        fig.savefig(str(out), dpi=200)
    plt.close(fig)
    print("[Guide] Saved 3dprint_panels_c_d_guide.png/.pdf")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    os.chdir(OUT_DIR)
    print("=== SynergyHub 3D-Print Modular CAD Generator (Prusa MK4 & XL) ===")
    c_parts = build_panel_c_parts()
    d_parts = build_panel_d_parts()

    c_beds = verify_and_export("panel_c_3dp", c_parts)
    d_beds = verify_and_export("panel_d_3dp", d_parts)
    render_print_guide(c_parts, d_parts, c_beds, d_beds)
    print("=== Done ===")


if __name__ == "__main__":
    main()
