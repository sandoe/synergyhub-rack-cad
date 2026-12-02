#!/usr/bin/env python3
"""
Complete 3D FreeCAD Assembly & Multi-View Technical Render for SynergyHub 27U Rack.

Models the entire Lanberg FF01-6827-12BL (27U, 600 x 800 mm) cabinet populated
with all SynergyHub IT/OT components, including the three custom sheet-metal
mounting plates (Panel A 2U, Panel B 4U DIN, Panel C 1U UCG-Fiber), UniFi
USW-24-PoE, FortiSwitch 124F, Data Diode, Dewesoft (400 mm deep), and rear PDUs.

Outputs:
  - synergyhub_27u_rack_assembly.FCStd  (FreeCAD assembly with named objects)
  - synergyhub_27u_rack_assembly.step   (STEP AP214/AP203 3D CAD exchange)
  - synergyhub_27u_rack_3d_views.png    (A3 3D isometric + front + side + U-schedule)
  - synergyhub_27u_rack_3d_views.pdf

Run inside the kugleramme-freecad Docker container:
  docker run --rm -v /home/aso/Dokumenter/github/SynergyHub/rack-cad:/work \
    kugleramme-freecad:latest sh -c \
    "python3 /work/generate_rack_assembly_3d.py && chown $(id -u):$(id -g) /work/synergyhub_*"
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.append("/usr/lib/freecad/lib")
sys.path.append(str(Path(__file__).resolve().parent))

import FreeCAD
import Import
import Part
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

import generate_rack_drawings as grd

OUT_DIR = Path(__file__).resolve().parent

# ==============================================================================
# 1. LANBERG FF01-6827-12BL CABINET & RACK GEOMETRY (mm)
#    Coordinate convention (Z-up right-handed):
#      X: 0..600 (Left -> Right)
#      Y: 0..800 (Front -> Rear)
#      Z: 0..1461 (Floor -> Top; Casters=107, Body=107..1461)
# ==============================================================================
CAB_W = 600.0
CAB_D = 800.0
CASTER_H = 107.0
BODY_H = 1354.0
CAB_TOTAL_H = CASTER_H + BODY_H  # 1461.0 mm (Lanberg V2 datasheet w/ casters)

U_PITCH = 44.45
U_COUNT = 27
RAIL_TOTAL_H = U_COUNT * U_PITCH  # 1200.15 mm

# Center 19" mounting rails vertically inside body
FRAME_WALL_T = 25.0
Z_RAIL_BASE = CASTER_H + (BODY_H - RAIL_TOTAL_H) / 2.0  # 183.925 mm (U1 bottom)
Y_FRONT_RAIL = 100.0  # Front 19" rail face (90 mm behind glass door for cables/SFPs)
Y_REAR_RAIL = 600.0   # Rear 19" rail face (500 mm rail span matches AK-1005-B; 185 mm rear space)
WORKING_DEPTH = Y_REAR_RAIL - Y_FRONT_RAIL  # 500.0 mm

X_PANEL_0 = (CAB_W - grd.PANEL_W) / 2.0     # 58.70 mm
X_OPEN_0 = (CAB_W - grd.RAIL_OPENING) / 2.0 # 75.00 mm


def u_to_z(u_num: int) -> float:
    """Return Z height (mm from floor) of the bottom of rack unit U<u_num> (1..27)."""
    return Z_RAIL_BASE + (u_num - 1) * U_PITCH


def panel_local_to_cab(shape: Part.Shape, u_start: int, y_front: float = Y_FRONT_RAIL - grd.SHEET_T) -> Part.Shape:
    """
    Map a panel solid from local (x_right, y_up, z_into_rack) into cabinet
    coordinates (X_right, Y_into_rack, Z_up) with faceplate rear flush against Y_FRONT_RAIL:
      x_panel -> X_cab = X_PANEL_0 + x_panel
      y_panel -> Z_cab = u_to_z(u_start) + 0.40 + y_panel
      z_panel -> Y_cab = y_front + z_panel
    (Uses -90 deg X-rotation followed by XY-plane mirror to swap Y/Z cleanly.)
    """
    V = FreeCAD.Vector
    s = shape.copy()
    s.rotate(V(0, 0, 0), V(1, 0, 0), -90)
    s = s.mirror(V(0, 0, 0), V(0, 0, 1))
    s.translate(V(X_PANEL_0, y_front, u_to_z(u_start) + 0.40))
    return s


def make_box(x0: float, y0: float, z0: float, dx: float, dy: float, dz: float) -> Part.Shape:
    return Part.makeBox(dx, dy, dz, FreeCAD.Vector(x0, y0, z0))


# ==============================================================================
# 2. U1..U27 ALLOCATION TABLE & COLLISION VERIFICATION
# ==============================================================================
# (u_start, u_end, mount_side, label, category, depth_mm)
RACK_PLAN = [
    (27, 27, "FRONT", "U27: 24p Patchpanel (Cat6 / Keystone)", "PATCH", 100.0),
    (26, 26, "FRONT", "U26: Panel C - UniFi UCG-Fiber (145 D)", "CUSTOM_C", 145.0),
    (25, 25, "FRONT", "U25: UniFi USW-24-PoE (24p, 442x200)", "IT_NET", 200.0),
    (24, 24, "FRONT", "U24: Kabelstyring (Lanberg AK-1202-B)", "MGMT", 60.0),
    (22, 23, "FRONT", "U22-23: Panel A - FG-30G + FS-108F + RPi5", "CUSTOM_A", 185.0),
    (21, 21, "FRONT", "U21: FortiSwitch 124F (24p, 209 D)", "OT_NET", 209.0),
    (20, 20, "FRONT", "U20: Børstepanel (Lanberg AK-1101-B)", "MGMT", 20.0),
    (19, 19, "FRONT", "U19: Ventileret blindplade (luftspalte)", "VENT", 15.0),
    (15, 18, "FRONT", "U15-18: Panel B - 4U DIN (PLANET+PSU+NTP)", "CUSTOM_B", 130.0),
    (14, 14, "FRONT", "U14: Ventileret blindplade (luftspalte)", "VENT", 15.0),
    (13, 13, "FRONT", "U13: Panel D - Data Diode (2x RPi5 + 2x MC210CS)", "CUSTOM_D", 145.0),
    (12, 12, "FRONT", "U12: Ventileret blindplade (Dewesoft luft)", "VENT", 15.0),
    (3, 11,  "FRONT", "U03-11: Hylde AK-1005-B - Dewesoft (350 H x 400 D)", "DAQ", 500.0),
    (1, 2,   "FRONT", "U01-02: Reserve (fremtidig 2U UPS)", "RESERVE", 0.0),
    (1, 2,   "REAR",  "U01-02 (Bag): 2x PDU (PDU-07F-0200-BK)", "POWER", 55.0),
]


def verify_rack_plan():
    """Programmatically verify zero U-collisions and depth clearance."""
    used = {"FRONT": {}, "REAR": {}}
    for u0, u1, side, lbl, _cat, depth in RACK_PLAN:
        assert 1 <= u0 <= u1 <= U_COUNT, f"Out of range U: {lbl}"
        assert depth <= WORKING_DEPTH, f"Depth {depth} exceeds working depth {WORKING_DEPTH}: {lbl}"
        for u in range(u0, u1 + 1):
            if u in used[side]:
                raise AssertionError(f"U-collision on {side} U{u}: '{lbl}' vs '{used[side][u]}'")
            used[side][u] = lbl
    print(f"[Verify] U1..U{U_COUNT} allocation verified: ZERO collisions, max depth <= {WORKING_DEPTH:.0f} mm.")


# ==============================================================================
# 3. BUILD CABINET & ALL EQUIPMENT SOLIDS
# ==============================================================================
def build_cabinet_objects():
    """Return list of (name, shape, rgb, alpha) for Lanberg FF01-6827-12BL."""
    objs = []
    V = FreeCAD.Vector
    dark_steel = (0.14, 0.16, 0.20)
    rail_steel = (0.55, 0.58, 0.62)
    glass_col = (0.55, 0.78, 0.92)

    # 4 Casters
    casters = []
    for cx in (55.0, CAB_W - 55.0):
        for cy in (55.0, CAB_D - 55.0):
            casters.append(Part.makeCylinder(32.0, CASTER_H - 10.0, V(cx, cy, 0), V(0, 0, 1)))
            casters.append(make_box(cx - 35, cy - 35, CASTER_H - 12, 70, 70, 12))
    objs.append(("Cab_Casters", Part.makeCompound(casters), (0.20, 0.20, 0.22), 1.0))

    # Cabinet outer frame (bottom, top, 4 corner pillars, rear door)
    frame_parts = [
        make_box(0, 0, CASTER_H, CAB_W, CAB_D, FRAME_WALL_T),
        make_box(0, 0, CAB_TOTAL_H - FRAME_WALL_T, CAB_W, CAB_D, FRAME_WALL_T),
        make_box(0, 0, CASTER_H, 45, 45, BODY_H),
        make_box(CAB_W - 45, 0, CASTER_H, 45, 45, BODY_H),
        make_box(0, CAB_D - 45, CASTER_H, 45, 45, BODY_H),
        make_box(CAB_W - 45, CAB_D - 45, CASTER_H, 45, 45, BODY_H),
        # Solid steel rear door (semi-open/cutaway edge)
        make_box(20, CAB_D - 15, CASTER_H + 25, CAB_W - 40, 15, BODY_H - 50),
    ]
    objs.append(("Cab_Frame", Part.makeCompound(frame_parts), dark_steel, 1.0))

    # Top 4-fan roof panel (sits flush underneath top frame plate Z=1436.0)
    fans = [make_box(120, 240, CAB_TOTAL_H - FRAME_WALL_T - 20.0, 360, 320, 20.0)]
    for fx in (210.0, 390.0):
        for fy in (320.0, 480.0):
            fans.append(Part.makeCylinder(52.0, 20.0, V(fx, fy, CAB_TOTAL_H - FRAME_WALL_T - 20.0), V(0, 0, 1)))
    objs.append(("Cab_Top_4Fans", Part.makeCompound(fans), (0.25, 0.28, 0.34), 1.0))

    # 4 vertical 19" EIA-310 rails
    rails = []
    for rx in (X_PANEL_0, CAB_W - X_PANEL_0 - 16.0):
        for ry in (Y_FRONT_RAIL, Y_REAR_RAIL):
            rails.append(make_box(rx, ry, Z_RAIL_BASE, 16.0, 20.0, RAIL_TOTAL_H))
    objs.append(("Cab_19in_Rails", Part.makeCompound(rails), rail_steel, 1.0))

    # Front tempered glass door (frame + transparent glass pane)
    door_frame = [
        make_box(15, 0, CASTER_H + 25, 42, 16, BODY_H - 50),
        make_box(CAB_W - 57, 0, CASTER_H + 25, 42, 16, BODY_H - 50),
        make_box(57, 0, CASTER_H + 25, CAB_W - 114, 16, 40),
        make_box(57, 0, CAB_TOTAL_H - 65, CAB_W - 114, 16, 40),
    ]
    objs.append(("Cab_Front_Door_Frame", Part.makeCompound(door_frame), dark_steel, 1.0))
    glass = make_box(57, 5, CASTER_H + 65, CAB_W - 114, 5, BODY_H - 130)
    objs.append(("Cab_Front_Glass", glass, glass_col, 0.18))
    return objs


def make_19in_device(u_start: int, u_count: int, body_w: float, body_d: float,
                     ear_offset_x: float = 0.0, rear_mount: bool = False) -> Part.Shape:
    """Create 19-inch rackmount unit bolted flush in front of Y_FRONT_RAIL (or rear of Y_REAR_RAIL+20)."""
    h = u_count * U_PITCH - 0.8
    z0 = u_to_z(u_start) + 0.4
    if not rear_mount:
        y0 = Y_FRONT_RAIL - 2.5
        face = make_box(X_PANEL_0, y0, z0, grd.PANEL_W, 2.5, h)
        bx0 = (CAB_W - body_w) / 2.0 + ear_offset_x
        body = make_box(bx0, Y_FRONT_RAIL, z0 + 1.0, body_w, body_d - 2.5, h - 2.0)
    else:
        y0 = Y_REAR_RAIL + 20.0
        face = make_box(X_PANEL_0, y0, z0, grd.PANEL_W, 2.5, h)
        bx0 = (CAB_W - body_w) / 2.0 + ear_offset_x
        body = make_box(bx0, y0 + 2.5, z0 + 1.0, body_w, body_d - 2.5, h - 2.0)
    return face.fuse(body)


def make_shelf_ak1005(u_start: int) -> Part.Shape:
    """Create 1U Lanberg AK-1005-B 4-point fixed shelf (445 W x 500 D) bolted front & rear."""
    z0 = u_to_z(u_start) + 0.4
    y0 = Y_FRONT_RAIL
    plate = make_box(X_OPEN_0 + 2.5, y0, z0, 445.0, 500.0, 2.0)
    lip_f = make_box(X_OPEN_0 + 2.5, y0, z0, 445.0, 2.0, 18.0)
    lip_r = make_box(X_OPEN_0 + 2.5, y0 + 498.0, z0, 445.0, 2.0, 18.0)
    # Side rails span front ears (Y=97.5..100) to rear ears (Y=620..622.5) inside rail opening
    side_l = make_box(X_OPEN_0 + 2.5, y0 - 2.5, z0, 2.0, 525.0, 42.0)
    side_r = make_box(CAB_W - X_OPEN_0 - 4.5, y0 - 2.5, z0, 2.0, 525.0, 42.0)
    ear_fl = make_box(X_PANEL_0, y0 - 2.5, z0, 20.8, 2.5, 42.0)
    ear_fr = make_box(CAB_W - X_PANEL_0 - 20.8, y0 - 2.5, z0, 20.8, 2.5, 42.0)
    ear_rl = make_box(X_PANEL_0, Y_REAR_RAIL + 20.0, z0, 20.8, 2.5, 42.0)
    ear_rr = make_box(CAB_W - X_PANEL_0 - 20.8, Y_REAR_RAIL + 20.0, z0, 20.8, 2.5, 42.0)
    return plate.fuse(lip_f).fuse(lip_r).fuse(side_l).fuse(side_r).fuse(ear_fl).fuse(ear_fr).fuse(ear_rl).fuse(ear_rr)


def build_equipment_objects():
    """Return list of (name, shape, rgb, alpha) for all SynergyHub devices."""
    objs = []

    # U27: 24p Patchpanel
    objs.append(("U27_Patchpanel_24p", make_19in_device(27, 1, 442.0, 100.0), (0.18, 0.20, 0.24), 1.0))

    # U26: Panel C + UniFi UCG-Fiber (212.8 x 127.6 x 30.0 mm)
    y_pan = Y_FRONT_RAIL - grd.SHEET_T
    panel_c_solid = panel_local_to_cab(grd.build_panel_c_3d(), 26)
    objs.append(("U26_Panel_C_1U", panel_c_solid, (0.16, 0.18, 0.22), 1.0))
    ucg_x0 = (CAB_W - grd.UCG_W) / 2.0
    ucg_solid = make_box(ucg_x0, y_pan + 2.0, u_to_z(26) + 0.4 + 8.0, grd.UCG_W, grd.UCG_D, grd.UCG_H)
    objs.append(("U26_UniFi_UCG_Fiber", ucg_solid, (0.92, 0.94, 0.96), 1.0))

    # U25: UniFi USW-24-PoE (442.4 x 200 x 43.7 mm)
    objs.append(("U25_UniFi_USW_24_PoE", make_19in_device(25, 1, 442.4, 200.0), (0.85, 0.87, 0.90), 1.0))

    # U24: Cable Management AK-1202-B
    objs.append(("U24_CableManager_AK1202", make_19in_device(24, 1, 442.0, 60.0), (0.22, 0.24, 0.28), 1.0))

    # U22-23: Panel A + FortiGate 30G + FortiSwitch 108F + RPi 5 #1 & #2
    panel_a_solid = panel_local_to_cab(grd.build_panel_a_3d(), 22)
    objs.append(("U22_Panel_A_2U", panel_a_solid, (0.16, 0.18, 0.22), 1.0))
    z_a = u_to_z(22) + 0.4 + 9.0  # Aligned on 7 mm feet/standoffs with front cutouts
    fg_solid = make_box(X_PANEL_0 + grd.PA_FG_X0 + 0.5, y_pan + 5.0, z_a,
                        grd.FG30G_W, grd.FG30G_D, grd.FG30G_H)
    objs.append(("U22_FortiGate_30G", fg_solid, (0.88, 0.25, 0.20), 1.0))
    fs_solid = make_box(X_PANEL_0 + grd.PA_FS_X0 + 0.5, y_pan + 5.0, z_a,
                        grd.FS108F_W, grd.FS108F_D, grd.FS108F_H)
    objs.append(("U22_FortiSwitch_108F", fs_solid, (0.15, 0.52, 0.85), 1.0))
    rpi1_solid = make_box(X_PANEL_0 + grd.PA_RPI_X0 + 0.5, y_pan + grd.PA_RPI1_Z0, z_a,
                          grd.RPI5_W, grd.RPI5_D, grd.RPI5_H)
    rpi2_solid = make_box(X_PANEL_0 + grd.PA_RPI_X0 + 0.5, y_pan + grd.PA_RPI1_Z0, u_to_z(22) + 0.4 + grd.PA_CUT_RPI2_Y0,
                          grd.RPI5_W, grd.RPI5_D, grd.RPI5_H)
    objs.append(("U22_RPi5_Tailscale", rpi1_solid, (0.16, 0.65, 0.32), 1.0))
    objs.append(("U22_RPi5_Spare", rpi2_solid, (0.22, 0.55, 0.28), 1.0))

    # U21: FortiSwitch 124F (250 W x 209 D x 44 H + rack ears)
    objs.append(("U21_FortiSwitch_124F", make_19in_device(21, 1, 250.0, 209.0), (0.90, 0.90, 0.88), 1.0))

    # U20: Brush Panel AK-1101-B
    objs.append(("U20_BrushPanel_AK1101", make_19in_device(20, 1, 442.0, 20.0), (0.15, 0.15, 0.18), 1.0))

    # U19: Vented Blank Panel
    objs.append(("U19_Vented_Blank_1U", make_19in_device(19, 1, 442.0, 15.0), (0.25, 0.27, 0.32), 0.7))

    # U15-18: Panel B + DIN Rail + PLANET + Beckhoff PSU + Teltonika NTP001
    panel_b_solid = panel_local_to_cab(grd.build_panel_b_3d(), 15)
    objs.append(("U15_Panel_B_4U_DIN", panel_b_solid, (0.16, 0.18, 0.22), 1.0))
    z_b = u_to_z(15) + 0.4
    y_backplate_front = y_pan + grd.PB_RECESS_D - grd.SHEET_T
    din_rail = make_box((CAB_W - grd.DIN_RAIL_LEN) / 2.0, y_backplate_front - 7.5,
                        z_b + grd.DIN_Y - 17.5, grd.DIN_RAIL_LEN, 7.5, 35.0)
    objs.append(("U15_DIN_Rail_420mm", din_rail, (0.72, 0.74, 0.78), 1.0))
    planet_solid = make_box(X_PANEL_0 + 38.0, y_backplate_front - 7.5 - grd.PLANET_D,
                            z_b + (grd.U4_H - grd.PLANET_H) / 2.0,
                            grd.PLANET_W_V4, grd.PLANET_D, grd.PLANET_H)
    objs.append(("U15_PLANET_IGS5225", planet_solid, (0.82, 0.22, 0.22), 1.0))
    psu_solid = make_box(X_PANEL_0 + 165.0, y_backplate_front - 7.5 - 115.0,
                         z_b + (grd.U4_H - 125.0) / 2.0, 55.0, 115.0, 125.0)
    objs.append(("U15_Beckhoff_24V_PSU", psu_solid, (0.88, 0.55, 0.12), 1.0))
    ntp_solid = make_box(X_PANEL_0 + 250.0, y_backplate_front - 7.5 - 95.0,
                         z_b + (grd.U4_H - 105.0) / 2.0, 85.0, 95.0, 105.0)
    objs.append(("U15_Teltonika_NTP001", ntp_solid, (0.12, 0.52, 0.82), 1.0))

    # U14: Vented Blank Panel
    objs.append(("U14_Vented_Blank_1U", make_19in_device(14, 1, 442.0, 15.0), (0.25, 0.27, 0.32), 0.7))

    # U13: Panel D + Data Diode (2x RPi 5, 2x MC210CS, 1x2 Splitter)
    panel_d_solid = panel_local_to_cab(grd.build_panel_d_3d(), 13)
    objs.append(("U13_Panel_D_1U", panel_d_solid, (0.16, 0.18, 0.22), 1.0))
    z_d = u_to_z(13) + 0.4 + 9.0
    objs.append(("U13_DataDiode_RPi_TX", make_box(X_PANEL_0 + grd.PD_RPI_TX_X0 + 0.75, y_pan + grd.PD_RPI_Z0, z_d, grd.RPI5_W, grd.RPI5_D, grd.RPI5_H), (0.16, 0.65, 0.32), 1.0))
    objs.append(("U13_DataDiode_MC210_A", make_box(X_PANEL_0 + grd.PD_MC_A_X0 + 0.75, y_pan + 5.0, z_d, grd.MC210_W, grd.MC210_D, grd.MC210_H), (0.20, 0.45, 0.75), 1.0))
    objs.append(("U13_DataDiode_MC210_B", make_box(X_PANEL_0 + grd.PD_MC_B_X0 + 0.75, y_pan + 5.0, z_d, grd.MC210_W, grd.MC210_D, grd.MC210_H), (0.14, 0.52, 0.82), 1.0))
    objs.append(("U13_DataDiode_RPi_RX", make_box(X_PANEL_0 + grd.PD_RPI_RX_X0 + 0.75, y_pan + grd.PD_RPI_Z0, z_d, grd.RPI5_W, grd.RPI5_D, grd.RPI5_H), (0.16, 0.65, 0.32), 1.0))
    objs.append(("U13_DataDiode_Splitter", make_box(X_PANEL_0 + grd.PANEL_W / 2.0 - grd.SPLITTER_W / 2.0, y_pan + 86.0, u_to_z(13) + 0.4 + grd.SHEET_T + 1.0, grd.SPLITTER_W, grd.SPLITTER_D, grd.SPLITTER_H), (0.90, 0.78, 0.15), 1.0))

    # U12: Vented Blank Panel (airflow over Dewesoft + 48 mm headroom)
    objs.append(("U12_Vented_Blank_1U", make_19in_device(12, 1, 442.0, 15.0), (0.25, 0.27, 0.32), 0.7))

    # U03-11: Shelf + Dewesoft (350 mm H x 400 mm D) + M-Switch + XHS 1 & 2
    objs.append(("U03_Shelf_Dewesoft", make_shelf_ak1005(3), (0.20, 0.22, 0.26), 1.0))
    z_dw = u_to_z(3) + 2.4
    objs.append(("U03_Dewesoft_Server_350H_400D", make_box(90, Y_FRONT_RAIL + 20, z_dw, 230, 400, 350), (0.25, 0.30, 0.38), 1.0))
    objs.append(("U03_Dewesoft_MSwitch", make_box(340, Y_FRONT_RAIL + 25, z_dw, 150, 110, 35), (0.45, 0.50, 0.58), 1.0))
    objs.append(("U03_Dewesoft_XHS_1", make_box(340, Y_FRONT_RAIL + 160, z_dw, 165, 220, 68), (0.12, 0.58, 0.72), 1.0))
    objs.append(("U03_Dewesoft_XHS_2", make_box(340, Y_FRONT_RAIL + 160, z_dw + 78, 165, 220, 68), (0.12, 0.58, 0.72), 1.0))

    # U01-02 (Rear rails): 2x PDU-07F-0200-BK
    objs.append(("U02_Rear_PDU_1", make_19in_device(2, 1, 442.0, 55.0, rear_mount=True), (0.12, 0.12, 0.14), 1.0))
    objs.append(("U01_Rear_PDU_2", make_19in_device(1, 1, 442.0, 55.0, rear_mount=True), (0.12, 0.12, 0.14), 1.0))

    # Detailed front/rear connectors (RJ45, SFP+, SC Fiber, USB, D-rings, Schuko PDUs)
    objs.extend(build_detail_objects())

    return objs


def make_cyl_y(cx: float, y0: float, cz: float, r: float, dy: float) -> Part.Shape:
    """Create a cylinder oriented along +Y."""
    return Part.makeCylinder(r, dy, FreeCAD.Vector(cx, y0, cz), FreeCAD.Vector(0, 1, 0))


def add_rj45(dark_list, metal_list, led_list, x_c: float, y_front: float, z_c: float,
             add_led: bool = True, led_side: int = 1):
    """Add metallic RJ45 shield bezel, dark port cavity, and optional link LED in front of y_front."""
    metal_list.append(make_box(x_c - 6.4, y_front - 0.8, z_c - 5.6, 12.8, 0.7, 11.2))
    dark_list.append(make_box(x_c - 5.0, y_front - 1.2, z_c - 4.3, 10.0, 0.35, 8.6))
    if add_led:
        z_led = z_c + 6.4 if led_side >= 0 else z_c - 8.4
        led_list.append(make_box(x_c - 4.8, y_front - 0.6, z_led, 2.2, 0.45, 2.0))


def add_sfp(dark_list, metal_list, fiber_list, x_c: float, y_front: float, z_c: float, populated: bool = True):
    """Add SFP/SFP+ cage and optional fiber transceiver bail in front of y_front."""
    metal_list.append(make_box(x_c - 7.0, y_front - 0.8, z_c - 5.2, 14.0, 0.7, 10.4))
    dark_list.append(make_box(x_c - 5.8, y_front - 1.2, z_c - 4.0, 11.6, 0.35, 8.0))
    if populated:
        fiber_list.append(make_box(x_c - 5.0, y_front - 1.8, z_c - 2.2, 10.0, 0.55, 4.4))


def add_sc_fiber(dark_list, fiber_list, x_c: float, y_front: float, z_c: float):
    """Add blue SC/UPC duplex fiber port in front of MC210CS."""
    fiber_list.append(make_box(x_c - 7.0, y_front - 0.9, z_c - 5.0, 14.0, 0.8, 10.0))
    dark_list.append(make_cyl_y(x_c - 3.2, y_front - 1.3, z_c, 1.5, 0.35))
    dark_list.append(make_cyl_y(x_c + 3.2, y_front - 1.3, z_c, 1.5, 0.35))


def add_usb_stack(dark_list, metal_list, x_c: float, y_front: float, z_c: float):
    """Add dual-stacked USB-A port in front of RPi 5 / gateway / server."""
    metal_list.append(make_box(x_c - 6.6, y_front - 0.8, z_c - 7.4, 13.2, 0.7, 14.8))
    dark_list.append(make_box(x_c - 5.2, y_front - 1.2, z_c + 1.4, 10.4, 0.35, 4.4))
    dark_list.append(make_box(x_c - 5.2, y_front - 1.2, z_c - 5.8, 10.4, 0.35, 4.4))


def add_schuko_rear(dark_list, metal_list, x_c: float, y_rear: float, z_c: float):
    """Add rear-facing Schuko Type F round socket recess and earth clips."""
    dark_list.append(make_cyl_y(x_c, y_rear + 0.1, z_c, 17.0, 0.7))
    metal_list.append(make_box(x_c - 2.0, y_rear + 0.85, z_c + 13.5, 4.0, 0.45, 3.5))
    metal_list.append(make_box(x_c - 2.0, y_rear + 0.85, z_c - 17.0, 4.0, 0.45, 3.5))


def build_detail_objects():
    """Return high-detail port/connector compounds grouped by layer & material."""
    y_pan = Y_FRONT_RAIL - grd.SHEET_T  # 98.0
    y_back = y_pan + grd.PB_RECESS_D - grd.SHEET_T  # 226.0

    # --- Layer: panels (Patchpanel RJ45, Cable Manager D-rings, Brush, Vented Blanks) ---
    pan_dark, pan_metal = [], []
    z_u27 = u_to_z(27) + 22.2
    for g in range(4):
        for p in range(6):
            xc = 111.0 + g * 101.0 + p * 15.0
            add_rj45(pan_dark, pan_metal, [], xc, Y_FRONT_RAIL - 2.5, z_u27, add_led=False)

    z_u24_cm = u_to_z(24) + 22.2
    for xd in (125.0, 212.5, 300.0, 387.5, 475.0):
        pan_metal.append(make_box(xd - 6.0, 60.0, z_u24_cm + 13.0, 12.0, 37.4, 4.0))
        pan_metal.append(make_box(xd - 6.0, 60.0, z_u24_cm - 17.0, 12.0, 37.4, 4.0))
        pan_metal.append(make_box(xd - 6.0, 60.0, z_u24_cm - 13.0, 12.0, 4.0, 26.0))

    z_u20_br = u_to_z(20) + 22.2
    pan_dark.append(make_box(105.0, Y_FRONT_RAIL - 3.3, z_u20_br - 11.0, 390.0, 0.7, 22.0))

    for u_v in (19, 14, 12):
        z_v = u_to_z(u_v) + 22.2
        for col in range(8):
            vx = 104.0 + col * 51.0
            for dz in (-11.0, 0.0, 11.0):
                pan_dark.append(make_box(vx, Y_FRONT_RAIL - 3.2, z_v + dz - 2.2, 36.0, 0.6, 4.4))

    # --- Layer: net (UCG-Fiber, USW-24-PoE, FG-30G, FS-108F, RPi5, FS-124F, PLANET, PSU, NTP001) ---
    net_dark, net_metal, net_led, net_fiber, net_lcm = [], [], [], [], []

    # U26: UniFi UCG-Fiber (front face at y_pan + 2.0 = 100.0, inside Panel C cutout)
    z_u26 = u_to_z(26) + 0.4 + 8.0 + 15.0
    net_lcm.append(make_box(205.0, y_pan + 1.2, z_u26 - 6.5, 20.0, 0.7, 13.0))
    for i in range(5):
        add_rj45(net_dark, net_metal, net_led, 248.0 + i * 17.0, y_pan + 2.0, z_u26, add_led=True)
    for xs in (345.0, 366.0):
        add_sfp(net_dark, net_metal, net_fiber, xs, y_pan + 2.0, z_u26, populated=True)

    # U25: UniFi USW-24-PoE
    z_u25 = u_to_z(25) + 22.2
    net_lcm.append(make_box(89.0, Y_FRONT_RAIL - 3.3, z_u25 - 11.0, 26.0, 0.7, 22.0))
    for blk in range(2):
        for col in range(6):
            xc = 165.0 + blk * 100.0 + col * 15.0
            add_rj45(net_dark, net_metal, net_led, xc, Y_FRONT_RAIL - 2.5, z_u25 + 6.8, add_led=True, led_side=1)
            add_rj45(net_dark, net_metal, net_led, xc, Y_FRONT_RAIL - 2.5, z_u25 - 6.8, add_led=True, led_side=-1)
    for xs in (415.0, 434.0):
        add_sfp(net_dark, net_metal, net_fiber, xs, Y_FRONT_RAIL - 2.5, z_u25, populated=True)

    # U22-23: FortiGate 30G + FortiSwitch 108F + RPi 5 #1 (inside Panel A cutouts, behind faceplate)
    z_a_base = u_to_z(22) + 0.4 + 9.0
    z_fg = z_a_base + grd.FG30G_H / 2.0
    add_rj45(net_dark, net_metal, net_led, 118.0, y_pan + 5.0, z_fg, add_led=False)
    add_usb_stack(net_dark, net_metal, 134.0, y_pan + 5.0, z_fg)
    for i in range(4):
        add_rj45(net_dark, net_metal, net_led, 156.0 + i * 17.0, y_pan + 5.0, z_fg, add_led=True)

    z_fs = z_a_base + grd.FS108F_H / 2.0
    for i in range(8):
        add_rj45(net_dark, net_metal, net_led, 272.0 + i * 16.0, y_pan + 5.0, z_fs, add_led=True)
    for xs in (404.0, 421.0):
        add_sfp(net_dark, net_metal, net_fiber, xs, y_pan + 5.0, z_fs, populated=True)

    z_rpi_a = z_a_base + grd.RPI5_H / 2.0
    add_rj45(net_dark, net_metal, net_led, 461.5, y_pan + grd.PA_RPI1_Z0, z_rpi_a, add_led=True)
    add_usb_stack(net_dark, net_metal, 479.0, y_pan + grd.PA_RPI1_Z0, z_rpi_a)
    add_usb_stack(net_dark, net_metal, 496.5, y_pan + grd.PA_RPI1_Z0, z_rpi_a)

    z_rpi2_a = u_to_z(22) + 0.4 + grd.PA_CUT_RPI2_Y0 + grd.RPI5_H / 2.0
    add_rj45(net_dark, net_metal, net_led, 461.5, y_pan + grd.PA_RPI1_Z0, z_rpi2_a, add_led=True)
    add_usb_stack(net_dark, net_metal, 479.0, y_pan + grd.PA_RPI1_Z0, z_rpi2_a)
    add_usb_stack(net_dark, net_metal, 496.5, y_pan + grd.PA_RPI1_Z0, z_rpi2_a)

    # U21: FortiSwitch 124F
    z_u21 = u_to_z(21) + 22.2
    add_rj45(net_dark, net_metal, net_led, 188.0, Y_FRONT_RAIL - 2.5, z_u21, add_led=False)
    add_usb_stack(net_dark, net_metal, 204.0, Y_FRONT_RAIL - 2.5, z_u21)
    for col in range(12):
        xc = 222.0 + col * 14.5
        add_rj45(net_dark, net_metal, net_led, xc, Y_FRONT_RAIL - 2.5, z_u21 + 6.8, add_led=True, led_side=1)
        add_rj45(net_dark, net_metal, net_led, xc, Y_FRONT_RAIL - 2.5, z_u21 - 6.8, add_led=True, led_side=-1)
    for xs in (398.0, 415.0):
        add_sfp(net_dark, net_metal, net_fiber, xs, Y_FRONT_RAIL - 2.5, z_u21 + 6.8, populated=True)
        add_sfp(net_dark, net_metal, net_fiber, xs, Y_FRONT_RAIL - 2.5, z_u21 - 6.8, populated=False)

    # U15: PLANET IGS-5225-8T2S2X (upright), Beckhoff 24V PSU, Teltonika NTP001
    z_b = u_to_z(15) + 0.4
    y_pl = y_back - 7.5 - grd.PLANET_D
    for r in range(4):
        for c in range(2):
            add_rj45(net_dark, net_metal, net_led, X_PANEL_0 + 55.0 + c * 20.0, y_pl, z_b + 44.0 + r * 18.0, add_led=True)
    for r in range(2):
        for c in range(2):
            add_sfp(net_dark, net_metal, net_fiber, X_PANEL_0 + 95.0 + c * 16.0, y_pl, z_b + 55.0 + r * 20.0, populated=True)
    add_rj45(net_dark, net_metal, net_led, X_PANEL_0 + 101.0, y_pl, z_b + 140.0, add_led=False)

    y_psu = y_back - 7.5 - 115.0
    net_dark.append(make_box(X_PANEL_0 + 173.0, y_psu - 0.8, z_b + 30.0, 39.0, 0.7, 12.0))
    net_dark.append(make_box(X_PANEL_0 + 173.0, y_psu - 0.8, z_b + 135.0, 39.0, 0.7, 12.0))
    net_led.append(make_box(X_PANEL_0 + 190.0, y_psu - 0.7, z_b + 115.0, 5.0, 0.6, 5.0))

    y_ntp = y_back - 7.5 - 95.0
    add_rj45(net_dark, net_metal, net_led, X_PANEL_0 + 276.0, y_ntp, z_b + 75.0, add_led=True)
    add_rj45(net_dark, net_metal, net_led, X_PANEL_0 + 294.0, y_ntp, z_b + 75.0, add_led=True)
    net_metal.append(make_cyl_y(X_PANEL_0 + 316.0, y_ntp - 2.0, z_b + 105.0, 4.0, 1.9))

    # --- Layer: diode (U13 Panel D: 2x RPi 5, 2x MC210CS) ---
    dio_dark, dio_metal, dio_led, dio_fiber = [], [], [], []
    z_d_base = u_to_z(13) + 0.4 + 9.0
    z_drpi = z_d_base + grd.RPI5_H / 2.0
    z_dmc = z_d_base + grd.MC210_H / 2.0

    for rx0 in (X_PANEL_0 + grd.PD_RPI_TX_X0 + 0.75, X_PANEL_0 + grd.PD_RPI_RX_X0 + 0.75):
        add_rj45(dio_dark, dio_metal, dio_led, rx0 + 10.0, y_pan + grd.PD_RPI_Z0, z_drpi, add_led=True)
        add_usb_stack(dio_dark, dio_metal, rx0 + 28.0, y_pan + grd.PD_RPI_Z0, z_drpi)
        add_usb_stack(dio_dark, dio_metal, rx0 + 45.5, y_pan + grd.PD_RPI_Z0, z_drpi)

    for mx0 in (X_PANEL_0 + grd.PD_MC_A_X0 + 0.75, X_PANEL_0 + grd.PD_MC_B_X0 + 0.75):
        add_sc_fiber(dio_dark, dio_fiber, mx0 + 26.0, y_pan + 5.0, z_dmc)
        add_rj45(dio_dark, dio_metal, dio_led, mx0 + 62.0, y_pan + 5.0, z_dmc, add_led=True)
        for lx in (mx0 + 76.0, mx0 + 81.0, mx0 + 86.0):
            dio_led.append(make_box(lx, y_pan + 4.4, z_dmc + 5.0, 2.2, 0.5, 2.2))

    # --- Layer: dewesoft (U03 Dewesoft Server, M-Switch, XHS 1 & 2) ---
    dw_dark, dw_metal, dw_led = [], [], []
    z_dw = u_to_z(3) + 2.4
    for s in range(8):
        dw_dark.append(make_box(115.0, Y_FRONT_RAIL + 19.2, z_dw + 55.0 + s * 22.0, 180.0, 0.7, 12.0))
    add_rj45(dw_dark, dw_metal, dw_led, 130.0, Y_FRONT_RAIL + 20.0, z_dw + 295.0, add_led=True)
    add_usb_stack(dw_dark, dw_metal, 155.0, Y_FRONT_RAIL + 20.0, z_dw + 295.0)
    dw_led.append(make_box(280.0, Y_FRONT_RAIL + 19.3, z_dw + 293.0, 6.0, 0.6, 6.0))

    for i in range(8):
        add_rj45(dw_dark, dw_metal, dw_led, 358.0 + i * 16.0, Y_FRONT_RAIL + 25.0, z_dw + 17.5, add_led=True)

    for z_x in (z_dw + 34.0, z_dw + 78.0 + 34.0):
        for i in range(8):
            dw_metal.append(make_cyl_y(358.0 + i * 18.0, Y_FRONT_RAIL + 159.0, z_x, 6.0, 0.9))
            dw_dark.append(make_cyl_y(358.0 + i * 18.0, Y_FRONT_RAIL + 158.6, z_x, 3.8, 0.35))
        dw_led.append(make_box(346.0, Y_FRONT_RAIL + 159.2, z_x + 20.0, 4.0, 0.6, 4.0))

    # --- Layer: pdu (Rear U01-U02: 7x Schuko Type F + Red Rocker Switch) ---
    pdu_dark, pdu_metal, pdu_red = [], [], []
    y_pdu_rear = Y_REAR_RAIL + 20.0 + 55.0
    for u_p in (1, 2):
        z_p = u_to_z(u_p) + 22.2
        pdu_red.append(make_box(103.0, y_pdu_rear + 0.1, z_p - 7.0, 18.0, 0.9, 14.0))
        for i in range(7):
            add_schuko_rear(pdu_dark, pdu_metal, 165.0 + i * 52.0, y_pdu_rear, z_p)

    details = [
        ("Detail_Panels_Dark", pan_dark, (0.06, 0.07, 0.09), 1.0),
        ("Detail_Panels_Metal", pan_metal, (0.76, 0.79, 0.84), 1.0),
        ("Detail_Net_Dark", net_dark, (0.05, 0.06, 0.08), 1.0),
        ("Detail_Net_Metal", net_metal, (0.78, 0.81, 0.86), 1.0),
        ("Detail_Net_LED", net_led, (0.12, 0.92, 0.35), 1.0),
        ("Detail_Net_Fiber", net_fiber, (0.08, 0.58, 0.92), 1.0),
        ("Detail_Net_LCM", net_lcm, (0.08, 0.42, 0.65), 1.0),
        ("Detail_Diode_Dark", dio_dark, (0.05, 0.06, 0.08), 1.0),
        ("Detail_Diode_Metal", dio_metal, (0.78, 0.81, 0.86), 1.0),
        ("Detail_Diode_LED", dio_led, (0.12, 0.92, 0.35), 1.0),
        ("Detail_Diode_Fiber", dio_fiber, (0.08, 0.52, 0.95), 1.0),
        ("Detail_Dewesoft_Dark", dw_dark, (0.06, 0.07, 0.09), 1.0),
        ("Detail_Dewesoft_Metal", dw_metal, (0.76, 0.80, 0.85), 1.0),
        ("Detail_Dewesoft_LED", dw_led, (0.12, 0.92, 0.35), 1.0),
        ("Detail_PDU_Dark", pdu_dark, (0.06, 0.06, 0.08), 1.0),
        ("Detail_PDU_Metal", pdu_metal, (0.82, 0.82, 0.85), 1.0),
        ("Detail_PDU_Red", pdu_red, (0.90, 0.14, 0.14), 1.0),
    ]
    return [(n, Part.makeCompound(shs), col, al) for n, shs, col, al in details if shs]


def verify_3d_solid_collisions(all_objs):
    """Exact FreeCAD boolean intersection check across all 3D solid pairs."""
    hits = []
    for i in range(len(all_objs)):
        n1, s1, _, _ = all_objs[i]
        b1 = s1.BoundBox
        for j in range(i + 1, len(all_objs)):
            n2, s2, _, _ = all_objs[j]
            if not b1.intersect(s2.BoundBox):
                continue
            vol = s1.common(s2).Volume
            if vol > 0.05:
                hits.append((n1, n2, round(vol, 2)))
    if hits:
        raise AssertionError(f"3D solid intersections detected: {hits}")
    print(f"[Verify] Exact FreeCAD 3D collision audit: 0 solid intersections across {len(all_objs)} objects.")


def export_assembly_fcstd_step(all_objs):
    verify_3d_solid_collisions(all_objs)
    doc = FreeCAD.newDocument("SynergyHub_27U_Rack")
    fc_objs = []
    invalid = []
    for name, shape, rgb, alpha in all_objs:
        if not shape.isValid():
            invalid.append(name)
        obj = doc.addObject("Part::Feature", name)
        obj.Shape = shape
        fc_objs.append(obj)
    doc.recompute()
    if invalid:
        raise RuntimeError(f"Invalid FreeCAD solids: {invalid}")

    fcstd_path = OUT_DIR / "synergyhub_27u_rack_assembly.FCStd"
    step_path = OUT_DIR / "synergyhub_27u_rack_assembly.step"
    doc.saveAs(str(fcstd_path))
    Import.export(fc_objs, str(step_path))
    print(f"[FreeCAD] Exported {len(fc_objs)} valid objects to {fcstd_path.name} and {step_path.name}")


# ==============================================================================
# 4. MULTI-VIEW 3D + 2D PRESENTATION SHEET (PNG & PDF)
# ==============================================================================
def add_box_3d(ax, x0, y0, z0, dx, dy, dz, color, alpha=0.85, edge="#1e293b", lw=0.4):
    """Add an axis-aligned 3D cuboid to matplotlib Axes3D."""
    x1, y1, z1 = x0 + dx, y0 + dy, z0 + dz
    verts = [
        [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)],
        [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
        [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
        [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)],
        [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)],
        [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
    ]
    poly = Poly3DCollection(verts, facecolors=color, edgecolors=edge, linewidths=lw, alpha=alpha)
    ax.add_collection3d(poly)


def render_3d_presentation(all_objs):
    """Render 3D isometric cabinet view + 2D front & side views + U1-U27 legend."""
    fig = plt.figure(figsize=(16.54, 11.69), dpi=200)  # A3 landscape
    fig.patch.set_facecolor("#ffffff")
    fig.suptitle(
        "AAMS SynergyHub — Komplet 27U Rackopbygning (Lanberg FF01-6827-12BL, 600 × 800 × 1461 mm)",
        fontsize=14, fontweight="bold", y=0.97, color="#0f172a"
    )

    # ---- Subplot 1: 3D Isometric Cutaway ----
    ax3d = fig.add_subplot(1, 3, 1, projection="3d")
    ax3d.set_title("3D Isometrisk Oversigt (Front & Dybde)", fontsize=10.5, fontweight="bold", pad=8)

    # Wireframe/translucent cabinet envelope
    add_box_3d(ax3d, 0, 0, CASTER_H, CAB_W, CAB_D, BODY_H, "#cbd5e1", alpha=0.06, edge="#475569", lw=0.7)
    for cx in (55, CAB_W - 55):
        for cy in (55, CAB_D - 55):
            add_box_3d(ax3d, cx - 25, cy - 25, 0, 50, 50, CASTER_H, "#334155", alpha=0.8)
    for rx in (X_PANEL_0, CAB_W - X_PANEL_0 - 16):
        for ry in (Y_FRONT_RAIL, Y_REAR_RAIL):
            add_box_3d(ax3d, rx, ry, Z_RAIL_BASE, 16, 20, RAIL_TOTAL_H, "#94a3b8", alpha=0.55)

    # Plot equipment bounding solids cleanly in 3D
    skip_prefixes = ("Cab_",)
    for name, shape, rgb, alpha in all_objs:
        if name.startswith(skip_prefixes):
            continue
        bb = shape.BoundBox
        add_box_3d(ax3d, bb.XMin, bb.YMin, bb.ZMin, bb.XLength, bb.YLength, bb.ZLength,
                   rgb, alpha=0.88 if alpha > 0.8 else 0.45, edge="#0f172a", lw=0.45)

    ax3d.set_xlim(-20, 620)
    ax3d.set_ylim(-20, 820)
    ax3d.set_zlim(0, 1500)
    ax3d.set_box_aspect((640, 840, 1500))
    ax3d.view_init(elev=18, azim=-58)
    ax3d.set_xlabel("Bredde X (mm)", fontsize=8)
    ax3d.set_ylabel("Dybde Y (mm)", fontsize=8)
    ax3d.set_zlabel("Højde Z (mm)", fontsize=8)
    ax3d.tick_params(labelsize=7)

    # ---- Subplot 2: Front Elevation with U1..U27 Scale ----
    ax_f = fig.add_subplot(1, 3, 2)
    ax_f.set_title("Frontvisning (U01–U27) & Komponenter", fontsize=10.5, fontweight="bold", pad=8)
    ax_f.add_patch(Rectangle((0, CASTER_H), CAB_W, BODY_H, facecolor="#f1f5f9", edgecolor="#0f172a", lw=1.4))
    ax_f.add_patch(Rectangle((X_OPEN_0, Z_RAIL_BASE), grd.RAIL_OPENING, RAIL_TOTAL_H,
                             facecolor="#ffffff", edgecolor="#94a3b8", lw=0.8))

    cat_colors = {
        "PATCH": "#475569", "MGMT": "#64748b", "IT_NET": "#0ea5e9", "CUSTOM_C": "#0284c7",
        "OT_NET": "#f59e0b", "CUSTOM_A": "#dc2626", "CUSTOM_B": "#b91c1c", "CUSTOM_D": "#16a34a",
        "VENT": "#e2e8f0", "OT_DIODE": "#16a34a", "DAQ": "#0d9488", "RESERVE": "#f8fafc",
    }
    for u in range(1, U_COUNT + 1):
        z = u_to_z(u)
        ax_f.axhline(z, xmin=0.05, xmax=0.95, color="#e2e8f0", lw=0.4, zorder=1)
        ax_f.text(28, z + U_PITCH / 2.0, f"U{u:02d}", ha="center", va="center",
                  fontsize=6.5, color="#334155", fontweight="bold")

    for u0, u1, side, lbl, cat, _depth in RACK_PLAN:
        if side != "FRONT":
            continue
        z0 = u_to_z(u0) + 1.0
        h = (u1 - u0 + 1) * U_PITCH - 2.0
        col = cat_colors.get(cat, "#cbd5e1")
        ls = "--" if cat in ("RESERVE", "VENT") else "-"
        txt_col = "#0f172a" if cat in ("VENT", "RESERVE") else "#ffffff"
        ax_f.add_patch(FancyBboxPatch((X_PANEL_0, z0), grd.PANEL_W, h, boxstyle="round,pad=0.3",
                                      facecolor=col, edgecolor="#0f172a", lw=0.8, linestyle=ls, alpha=0.9, zorder=3))
        ax_f.text(CAB_W / 2.0, z0 + h / 2.0, lbl, ha="center", va="center",
                  fontsize=6.7, color=txt_col, fontweight="bold", zorder=4)

    ax_f.set_xlim(-10, CAB_W + 10)
    ax_f.set_ylim(0, CAB_TOTAL_H + 30)
    ax_f.set_aspect("equal")
    ax_f.set_xlabel("Bredde X (mm)", fontsize=8)
    ax_f.set_ylabel("Højde Z (mm)", fontsize=8)
    ax_f.tick_params(labelsize=7)

    # ---- Subplot 3: Side Cutaway (Depth Y vs Height Z) ----
    ax_s = fig.add_subplot(1, 3, 3)
    ax_s.set_title("Sideprofil (800 mm Dybde / 500 mm Skinneafstand)", fontsize=10.5, fontweight="bold", pad=8)
    ax_s.add_patch(Rectangle((0, CASTER_H), CAB_D, BODY_H, facecolor="#f8fafc", edgecolor="#0f172a", lw=1.4))
    ax_s.axvline(Y_FRONT_RAIL, color="#2563eb", lw=1.0, ls="--")
    ax_s.axvline(Y_REAR_RAIL, color="#2563eb", lw=1.0, ls="--")
    ax_s.text(Y_FRONT_RAIL + 8, CAB_TOTAL_H - 45, f"Frontskinne\n(Y={int(Y_FRONT_RAIL)})", fontsize=6.5, color="#1d4ed8")
    ax_s.text(Y_REAR_RAIL - 8, CAB_TOTAL_H - 45, f"Bagskinne\n(Y={int(Y_REAR_RAIL)})", ha="right", fontsize=6.5, color="#1d4ed8")

    for u0, u1, side, lbl, cat, depth in RACK_PLAN:
        if depth <= 0:
            continue
        z0 = u_to_z(u0) + 1.0
        h = (u1 - u0 + 1) * U_PITCH - 2.0
        y0 = Y_FRONT_RAIL if side == "FRONT" else (Y_REAR_RAIL + 20.0)
        col = cat_colors.get(cat, "#334155")
        ax_s.add_patch(Rectangle((y0, z0), depth, h, facecolor=col, edgecolor="#0f172a", lw=0.7, alpha=0.85))
        u_tag = lbl.split(":")[0]
        if depth >= 180:
            ax_s.text(y0 + depth / 2.0, z0 + h / 2.0, f"{u_tag} ({int(depth)} mm)", ha="center", va="center",
                      fontsize=6.3, color="#ffffff", fontweight="bold")
        elif depth >= 120:
            ax_s.text(y0 + depth / 2.0, z0 + h / 2.0, f"{u_tag}\n({int(depth)} mm)", ha="center", va="center",
                      fontsize=6.0, color="#ffffff", fontweight="bold")
        elif side == "REAR":
            ax_s.text(y0 + depth + 10, z0 + h / 2.0, "U01-02 (Bag)\n2x PDU (55 mm)", ha="left", va="center",
                      fontsize=6.0, color="#0f172a", fontweight="bold")

    ax_s.set_xlim(-20, CAB_D + 20)
    ax_s.set_ylim(0, CAB_TOTAL_H + 30)
    ax_s.set_aspect("equal")
    ax_s.set_xlabel("Dybde Y (mm: 0 = frontdør, 800 = bagdør)", fontsize=8)
    ax_s.tick_params(labelsize=7)

    plt.tight_layout(rect=[0.01, 0.02, 0.99, 0.94])
    png_path = OUT_DIR / "synergyhub_27u_rack_3d_views.png"
    pdf_path = OUT_DIR / "synergyhub_27u_rack_3d_views.pdf"
    fig.savefig(str(png_path), dpi=200)
    fig.savefig(str(pdf_path))
    plt.close(fig)
    print(f"[Render] Exported {png_path.name} and {pdf_path.name}")


def main():
    os.chdir(OUT_DIR)
    print("=== SynergyHub 27U Complete 3D Rack Assembly ===")
    verify_rack_plan()
    all_objs = build_cabinet_objects() + build_equipment_objects()
    export_assembly_fcstd_step(all_objs)
    render_3d_presentation(all_objs)
    print("=== Done ===")


if __name__ == "__main__":
    main()
