#!/usr/bin/env python3
"""
Parametric 2D & 3D Sheet-Metal CAD Generator for SynergyHub 19" Rack Panels.

Generates laser-cutting DXF flat patterns, dimensioned A3 2D technical drawings
(SVG, PDF, PNG), and FreeCAD 3D reference models (FCStd, STEP) for:
  - Panel A (2U): FortiGate 30G + FortiSwitch 108F (non-PoE) + Raspberry Pi 5
  - Panel B (4U): Recessed 35 mm DIN-rail channel for PLANET IGS-5225-8T2S2X
                  (+ spare DIN capacity for 24V PSU and Teltonika NTP001)

Run inside the kugleramme-freecad Docker container:
  docker run --rm -v /home/aso/Dokumenter/github/SynergyHub/rack-cad:/work \
    kugleramme-freecad:latest sh -c \
    "python3 /work/generate_rack_drawings.py && chown $(id -u):$(id -g) /work/panel_*"
"""

from __future__ import annotations

import math
import os
import subprocess
import sys
from pathlib import Path

sys.path.append("/usr/lib/freecad/lib")

import ezdxf
from ezdxf.enums import TextEntityAlignment
import FreeCAD
import Import
import Part
import svgwrite

OUT_DIR = Path(__file__).resolve().parent

# ==============================================================================
# 1. EIA-310-D / IEC 60297-3-100 & SHEET-METAL CONSTANTS (mm)
# ==============================================================================
PANEL_W = 482.60
RAIL_OPENING = 450.00
HOLE_X_SPACING = 465.10
X_HOLE_L = (PANEL_W - HOLE_X_SPACING) / 2.0  # 8.75 mm
X_HOLE_R = PANEL_W - X_HOLE_L                # 473.85 mm

U1_H = 43.65
U1_SLOT_Y = [5.95, 37.70]

U2_H = 88.10
U2_SLOT_Y = [5.95, 37.70, 50.40, 82.15]

U4_H = 177.00
U4_SLOT_Y = [5.95, 37.70, 50.40, 82.15, 94.85, 126.60, 139.30, 171.05]

SLOT_L = 10.50
SLOT_H = 7.00
SLOT_R = SLOT_H / 2.0  # 3.50 mm

# Material & Bend Parameters (2.0 mm DC01/S235 Cold-Rolled Steel)
SHEET_T = 2.00
BEND_R = 2.00
K_FACTOR = 0.40
BA_90 = (math.pi / 2.0) * (BEND_R + K_FACTOR * SHEET_T)  # 4.3982 mm
OSSB_90 = BEND_R + SHEET_T                               # 4.0000 mm
BD_90 = 2.0 * OSSB_90 - BA_90                            # 3.6018 mm

RELIEF_W = 2.50
RELIEF_D = 4.50

# ==============================================================================
# 2. PANEL A (2U) PARAMETERS
# ==============================================================================
PA_TRAY_OUT_W = 445.00
PA_TRAY_X0 = (PANEL_W - PA_TRAY_OUT_W) / 2.0   # 18.80 mm
PA_TRAY_X1 = PANEL_W - PA_TRAY_X0              # 463.80 mm
PA_TRAY_D = 185.00                             # outside depth behind front face
PA_LIP_H = 12.00                               # rear upturned stiffening lip

# Device cutout dimensions (+1.0 mm total clearance)
FG30G_W, FG30G_H, FG30G_D = 142.0, 40.5, 160.0
FS108F_W, FS108F_H, FS108F_D = 180.0, 30.0, 120.0
RPI5_W, RPI5_H, RPI5_D = 56.0, 23.0, 85.0

CUT_CLEAR = 1.0
PA_CUT_FG_W = FG30G_W + CUT_CLEAR    # 143.0
PA_CUT_FG_H = FG30G_H + CUT_CLEAR    # 41.5
PA_CUT_FS_W = FS108F_W + CUT_CLEAR   # 181.0
PA_CUT_FS_H = FS108F_H + CUT_CLEAR   # 31.0
PA_CUT_RPI_W = RPI5_W + CUT_CLEAR    # 57.0
PA_CUT_RPI_H = RPI5_H + CUT_CLEAR    # 24.0

# Horizontal spacing inside 450.00 mm rail opening (X = 16.30..466.30)
PA_OPEN_X0 = (PANEL_W - RAIL_OPENING) / 2.0  # 16.30 mm
PA_GAP = (RAIL_OPENING - (PA_CUT_FG_W + PA_CUT_FS_W + PA_CUT_RPI_W)) / 4.0  # 17.25 mm

PA_FG_X0 = PA_OPEN_X0 + PA_GAP                 # 33.55
PA_FG_X1 = PA_FG_X0 + PA_CUT_FG_W              # 176.55
PA_FS_X0 = PA_FG_X1 + PA_GAP                 # 193.80
PA_FS_X1 = PA_FS_X0 + PA_CUT_FS_W              # 374.80
PA_RPI_X0 = PA_FS_X1 + PA_GAP                # 392.05
PA_RPI_X1 = PA_RPI_X0 + PA_CUT_RPI_W           # 449.05

# Vertical cutout bottom >= 2.5*t + R (7.0 mm) from bend centerline (Y=1.80) -> Y=9.0 mm
PA_CUT_Y0 = 9.00
# 2nd RPi 5 stacked vertically above RPi #1 right at the front (14 mm steel web, full front port access)
PA_CUT_RPI2_Y0 = 47.00

# RPi 5 PCB hole pattern (58 x 49 mm, Ø2.75 mm for M2.5 standoffs)
RPI_HOLE_DIA = 2.75
RPI_DX = 49.0
RPI_DZ = 58.0
RPI_EDGE_OFFSET = 3.5
PA_RPI_XC = (PA_RPI_X0 + PA_RPI_X1) / 2.0
PA_RPI_HX = [PA_RPI_XC - RPI_DX / 2.0, PA_RPI_XC + RPI_DX / 2.0]  # 396.05, 445.05
PA_RPI1_Z0 = 7.0
PA_RPI1_HZ = [PA_RPI1_Z0 + RPI_EDGE_OFFSET, PA_RPI1_Z0 + RPI_EDGE_OFFSET + RPI_DZ]  # 10.5, 68.5

# Flat-pattern Y coordinates for Panel A (faceplate top = +88.10, ear bottom = 0.0)
PA_BEND1_Y = OSSB_90 - BA_90 / 2.0                            # +1.8009 mm
PA_TRAY_FLAT_LEN = PA_TRAY_D - 2.0 * OSSB_90                  # 177.00 mm
PA_BEND2_Y = PA_BEND1_Y - BA_90 - PA_TRAY_FLAT_LEN            # -179.5973 mm
PA_LIP_FLAT_END = PA_BEND2_Y - BA_90 / 2.0 - (PA_LIP_H - OSSB_90)  # -189.7965 mm

def pa_z_to_yflat(z_out: float) -> float:
    """Convert Panel A tray depth (mm from front outside face) to flat-pattern Y."""
    return BD_90 - z_out


# ==============================================================================
# 3. PANEL B (4U RECESSED DIN-RAIL U-CHANNEL) PARAMETERS
# ==============================================================================
# Left cheek outer face at X=23.00 (6.7 mm clear inside 450.0 opening);
# cheek inner face at X=25.00, so ear outer virtual corner is at X=25.00.
# Ear M6 slot inner edge is X=14.00 -> 7.00 mm to B1 tangent (21.00) and 9.20 mm to B1 CL (23.20).
PB_CHEEK_OUT_X = 23.00
PB_CHEEK_IN_X = PB_CHEEK_OUT_X + SHEET_T       # 25.00 mm
PB_BACK_OUT_W = PANEL_W - 2.0 * PB_CHEEK_OUT_X # 436.60 mm (inside clear = 432.60 mm)
PB_RECESS_D = 130.00                           # outside recess depth behind front face

# PLANET IGS-5225-8T2S2X reference envelope (left side of DIN rail)
PLANET_W_V1 = 76.8
PLANET_W_V4 = 86.0
PLANET_H = 152.0
PLANET_D = 107.3
DIN_RAIL_LEN = 420.0
DIN_HOLE_DIA = 5.5
DIN_PITCH = 25.0
DIN_Y = U4_H / 2.0  # 88.50 mm
PB_GND_X3D = 438.0
PB_GND_Y = 32.0     # Clear of bottom vent (Y=18) and cable pass-through (X<=405, Y>=36)

# Flat-pattern X coordinates for Panel B (left ear outer edge = 0.0)
PB_SEG1 = PB_CHEEK_IN_X - OSSB_90              # 21.00 mm (ear straight to B1 tangent)
PB_BEND1_X = PB_SEG1 + BA_90 / 2.0             # 23.1991 mm
PB_SEG2 = PB_RECESS_D - 2.0 * OSSB_90          # 122.00 mm (cheek straight)
PB_BEND2_X = PB_BEND1_X + BA_90 + PB_SEG2      # 149.5973 mm
PB_SEG3 = PB_BACK_OUT_W - 2.0 * OSSB_90        # 428.60 mm (backplate straight)
PB_BEND3_X = PB_BEND2_X + BA_90 + PB_SEG3      # 582.5956 mm
PB_SEG4 = PB_SEG2                              # 122.00 mm
PB_BEND4_X = PB_BEND3_X + BA_90 + PB_SEG4      # 708.9938 mm
PB_TOTAL_FLAT_W = PB_BEND4_X + BA_90 / 2.0 + PB_SEG1  # 732.1929 mm

def pb_x3d_to_xflat(x3d: float) -> float:
    """Convert Panel B backplate 3D X (0..482.6) to flat-pattern X."""
    return PB_TOTAL_FLAT_W / 2.0 + (x3d - PANEL_W / 2.0)

def pb_z_left_to_xflat(z_out: float) -> float:
    """Convert depth z_out (0=front, 130=back) on LEFT side cheek to flat X."""
    return PB_BEND1_X + BA_90 / 2.0 + (z_out - OSSB_90)

def pb_z_right_to_xflat(z_out: float) -> float:
    """Convert depth z_out (0=front, 130=back) on RIGHT side cheek to flat X."""
    return PB_BEND4_X - BA_90 / 2.0 - (z_out - OSSB_90)


# ==============================================================================
# 3B. PANEL C (1U UNIFI UCG-FIBER) PARAMETERS
# ==============================================================================
UCG_W, UCG_H, UCG_D = 212.8, 30.0, 127.6
PC_TRAY_OUT_W = 445.00
PC_TRAY_X0 = (PANEL_W - PC_TRAY_OUT_W) / 2.0   # 18.80 mm
PC_TRAY_X1 = PANEL_W - PC_TRAY_X0              # 463.80 mm
PC_TRAY_D = 145.00                             # outside depth behind front face
PC_LIP_H = 12.00                               # rear upturned stiffening lip

PC_CUT_W = 214.50                              # +1.7 mm width for laser + paint clearance
PC_CUT_H = 31.00                               # +1.0 mm height clearance
PC_CUT_R = 2.50                                # corner radius to prevent bend distortion/cracking
PC_CUT_X0 = (PANEL_W - PC_CUT_W) / 2.0         # 134.05 mm
PC_CUT_X1 = PC_CUT_X0 + PC_CUT_W               # 348.55 mm
PC_CUT_Y0 = 7.50                               # 5.70 mm to B1 CL (confirm with shop)
PC_CUT_Y1 = PC_CUT_Y0 + PC_CUT_H               # 38.50 mm (5.15 mm top bar)

# Flat-pattern Y coordinates for Panel C (faceplate top = +43.65, ear bottom = 0.0)
PC_BEND1_Y = OSSB_90 - BA_90 / 2.0                            # +1.8009 mm
PC_TRAY_FLAT_LEN = PC_TRAY_D - 2.0 * OSSB_90                  # 137.00 mm
PC_BEND2_Y = PC_BEND1_Y - BA_90 - PC_TRAY_FLAT_LEN            # -139.5973 mm
PC_LIP_FLAT_END = PC_BEND2_Y - BA_90 / 2.0 - (PC_LIP_H - OSSB_90)  # -149.7965 mm

def pc_z_to_yflat(z_out: float) -> float:
    """Convert Panel C tray depth (mm from front outside face) to flat-pattern Y."""
    return BD_90 - z_out


# ==============================================================================
# 3C. PANEL D (1U DATA DIODE: 2x RPI 5 + 2x TP-LINK MC210CS + 1x2 SPLITTER)
# ==============================================================================
MC210_W, MC210_H, MC210_D = 94.5, 27.0, 73.0
SPLITTER_W, SPLITTER_H, SPLITTER_D = 60.0, 16.0, 45.0

PD_TRAY_OUT_W = 445.00
PD_TRAY_X0 = (PANEL_W - PD_TRAY_OUT_W) / 2.0   # 18.80 mm
PD_TRAY_X1 = PANEL_W - PD_TRAY_X0              # 463.80 mm
PD_TRAY_D = 145.00                             # outside depth behind front face
PD_LIP_H = 12.00                               # rear upturned stiffening lip

# Front cutouts (+1.5 mm width, +1.0 mm height clearance) at Y=9.00 (>= 7.0 mm to B1 CL)
PD_CUT_RPI_W, PD_CUT_RPI_H = 57.50, 24.00
PD_CUT_MC_W, PD_CUT_MC_H = 96.00, 28.00
PD_CUT_R = 1.50
PD_CUT_Y0 = 9.00                               # 7.20 mm from Bend 1 CL (strict 2.5t+R rule)

PD_GAP = (RAIL_OPENING - (2.0 * PD_CUT_RPI_W + 2.0 * PD_CUT_MC_W)) / 5.0  # 28.60 mm
PD_RPI_TX_X0 = PA_OPEN_X0 + PD_GAP             # 44.90 mm (Sender / OT)
PD_RPI_TX_X1 = PD_RPI_TX_X0 + PD_CUT_RPI_W     # 102.40 mm
PD_MC_A_X0 = PD_RPI_TX_X1 + PD_GAP             # 131.00 mm (MC210CS A / Sender)
PD_MC_A_X1 = PD_MC_A_X0 + PD_CUT_MC_W          # 227.00 mm
PD_MC_B_X0 = PD_MC_A_X1 + PD_GAP               # 255.60 mm (MC210CS B / Receiver)
PD_MC_B_X1 = PD_MC_B_X0 + PD_CUT_MC_W          # 351.60 mm
PD_RPI_RX_X0 = PD_MC_B_X1 + PD_GAP             # 380.20 mm (Receiver / IT)
PD_RPI_RX_X1 = PD_RPI_RX_X0 + PD_CUT_RPI_W     # 437.70 mm

# RPi 5 M2.5 standoff hole coordinates (49 x 58 mm pattern, Ø2.75 mm)
PD_RPI_Z0 = 7.0
PD_RPI_HZ = [PD_RPI_Z0 + RPI_EDGE_OFFSET, PD_RPI_Z0 + RPI_EDGE_OFFSET + RPI_DZ]  # 10.5, 68.5
PD_RPI_TX_XC = (PD_RPI_TX_X0 + PD_RPI_TX_X1) / 2.0  # 73.65 mm
PD_RPI_RX_XC = (PD_RPI_RX_X0 + PD_RPI_RX_X1) / 2.0  # 408.95 mm
PD_RPI_TX_HX = [PD_RPI_TX_XC - RPI_DX / 2.0, PD_RPI_TX_XC + RPI_DX / 2.0]  # 49.15, 98.15
PD_RPI_RX_HX = [PD_RPI_RX_XC - RPI_DX / 2.0, PD_RPI_RX_XC + RPI_DX / 2.0]  # 384.45, 433.45

# Flat-pattern Y coordinates for Panel D (same 1U + 145D + 12L profile as Panel C)
PD_BEND1_Y = OSSB_90 - BA_90 / 2.0                            # +1.8009 mm
PD_TRAY_FLAT_LEN = PD_TRAY_D - 2.0 * OSSB_90                  # 137.00 mm
PD_BEND2_Y = PD_BEND1_Y - BA_90 - PD_TRAY_FLAT_LEN            # -139.5973 mm
PD_LIP_FLAT_END = PD_BEND2_Y - BA_90 / 2.0 - (PD_LIP_H - OSSB_90)  # -149.7965 mm

def pd_z_to_yflat(z_out: float) -> float:
    """Convert Panel D tray depth (mm from front outside face) to flat-pattern Y."""
    return BD_90 - z_out


# ==============================================================================
# 4. HELPER GEOMETRY FOR DXF & FREECAD
# ==============================================================================
def obround_points(cx: float, cy: float, length: float, height: float, segments: int = 16):
    """Return closed polygon points for an axis-aligned slot (SVG preview)."""
    if length >= height:
        r = height / 2.0
        dx = (length - height) / 2.0
        pts = []
        for i in range(segments + 1):
            a = -math.pi / 2 + math.pi * i / segments
            pts.append((cx + dx + r * math.cos(a), cy + r * math.sin(a)))
        for i in range(segments + 1):
            a = math.pi / 2 + math.pi * i / segments
            pts.append((cx - dx + r * math.cos(a), cy + r * math.sin(a)))
        return pts
    else:
        r = length / 2.0
        dy = (height - length) / 2.0
        pts = []
        for i in range(segments + 1):
            a = 0 + math.pi * i / segments
            pts.append((cx + r * math.cos(a), cy + dy + r * math.sin(a)))
        for i in range(segments + 1):
            a = math.pi + math.pi * i / segments
            pts.append((cx + r * math.cos(a), cy - dy + r * math.sin(a)))
        return pts


def rounded_rect_points(x0: float, y0: float, w: float, h: float, r: float, seg: int = 6):
    """Return polygon approximation for a rounded rectangle (SVG preview)."""
    r = min(r, w / 2.0, h / 2.0)
    if r <= 0:
        return [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)]
    corners = [
        (x0 + w - r, y0 + r, -math.pi / 2, 0),
        (x0 + w - r, y0 + h - r, 0, math.pi / 2),
        (x0 + r, y0 + h - r, math.pi / 2, math.pi),
        (x0 + r, y0 + r, math.pi, 3 * math.pi / 2),
    ]
    pts = []
    for cx, cy, a0, a1 in corners:
        for i in range(seg + 1):
            a = a0 + (a1 - a0) * i / seg
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def dxf_add_slot(msp, cx: float, cy: float, length: float, height: float, layer: str = "CUT"):
    """Add true lines+arcs slot to ezdxf modelspace for clean CNC laser cutting."""
    if length >= height:
        r = height / 2.0
        dx = (length - height) / 2.0
        msp.add_line((cx - dx, cy - r), (cx + dx, cy - r), dxfattribs={"layer": layer})
        msp.add_line((cx + dx, cy + r), (cx - dx, cy + r), dxfattribs={"layer": layer})
        msp.add_arc((cx + dx, cy), r, -90, 90, dxfattribs={"layer": layer})
        msp.add_arc((cx - dx, cy), r, 90, 270, dxfattribs={"layer": layer})
    else:
        r = length / 2.0
        dy = (height - length) / 2.0
        msp.add_line((cx + r, cy - dy), (cx + r, cy + dy), dxfattribs={"layer": layer})
        msp.add_line((cx - r, cy + dy), (cx - r, cy - dy), dxfattribs={"layer": layer})
        msp.add_arc((cx, cy + dy), r, 0, 180, dxfattribs={"layer": layer})
        msp.add_arc((cx, cy - dy), r, 180, 360, dxfattribs={"layer": layer})


def dxf_add_rounded_rect(msp, x0: float, y0: float, w: float, h: float, r: float, layer: str = "CUT"):
    """Add true lines+arcs rounded rectangle to ezdxf modelspace."""
    r = min(r, w / 2.0, h / 2.0)
    if r <= 0:
        msp.add_lwpolyline([(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)], close=True,
                           dxfattribs={"layer": layer})
        return
    msp.add_line((x0 + r, y0), (x0 + w - r, y0), dxfattribs={"layer": layer})
    msp.add_line((x0 + w, y0 + r), (x0 + w, y0 + h - r), dxfattribs={"layer": layer})
    msp.add_line((x0 + w - r, y0 + h), (x0 + r, y0 + h), dxfattribs={"layer": layer})
    msp.add_line((x0, y0 + h - r), (x0, y0 + r), dxfattribs={"layer": layer})
    msp.add_arc((x0 + w - r, y0 + r), r, 270, 360, dxfattribs={"layer": layer})
    msp.add_arc((x0 + w - r, y0 + h - r), r, 0, 90, dxfattribs={"layer": layer})
    msp.add_arc((x0 + r, y0 + h - r), r, 90, 180, dxfattribs={"layer": layer})
    msp.add_arc((x0 + r, y0 + r), r, 180, 270, dxfattribs={"layer": layer})


def make_slot_wire_xy(cx: float, cy: float, length: float, height: float, z: float = 0.0) -> Part.Wire:
    """Create a closed FreeCAD wire for an obround slot in XY plane."""
    if length >= height:
        r = height / 2.0
        dx = (length - height) / 2.0
        e1 = Part.makeLine(FreeCAD.Vector(cx - dx, cy - r, z), FreeCAD.Vector(cx + dx, cy - r, z))
        e2 = Part.Arc(
            FreeCAD.Vector(cx + dx, cy - r, z),
            FreeCAD.Vector(cx + dx + r, cy, z),
            FreeCAD.Vector(cx + dx, cy + r, z),
        ).toShape()
        e3 = Part.makeLine(FreeCAD.Vector(cx + dx, cy + r, z), FreeCAD.Vector(cx - dx, cy + r, z))
        e4 = Part.Arc(
            FreeCAD.Vector(cx - dx, cy + r, z),
            FreeCAD.Vector(cx - dx - r, cy, z),
            FreeCAD.Vector(cx - dx, cy - r, z),
        ).toShape()
    else:
        r = length / 2.0
        dy = (height - length) / 2.0
        e1 = Part.makeLine(FreeCAD.Vector(cx + r, cy - dy, z), FreeCAD.Vector(cx + r, cy + dy, z))
        e2 = Part.Arc(
            FreeCAD.Vector(cx + r, cy + dy, z),
            FreeCAD.Vector(cx, cy + dy + r, z),
            FreeCAD.Vector(cx - r, cy + dy, z),
        ).toShape()
        e3 = Part.makeLine(FreeCAD.Vector(cx - r, cy + dy, z), FreeCAD.Vector(cx - r, cy - dy, z))
        e4 = Part.Arc(
            FreeCAD.Vector(cx - r, cy - dy, z),
            FreeCAD.Vector(cx, cy - dy - r, z),
            FreeCAD.Vector(cx + r, cy - dy, z),
        ).toShape()
    return Part.Wire([e1, e2, e3, e4])


def make_rounded_rect_extrude_z(x0: float, y0: float, w: float, h: float, r: float, z0: float, depth: float) -> Part.Shape:
    """Create a true-arc rounded-rectangle prism extruded along +Z (matches DXF)."""
    r = min(r, w / 2.0, h / 2.0)
    if r <= 0:
        return Part.makeBox(w, h, depth, FreeCAD.Vector(x0, y0, z0))
    s2 = r * (1.0 - math.sqrt(0.5))
    V = FreeCAD.Vector
    e1 = Part.makeLine(V(x0 + r, y0, z0), V(x0 + w - r, y0, z0))
    e2 = Part.Arc(V(x0 + w - r, y0, z0), V(x0 + w - s2, y0 + s2, z0), V(x0 + w, y0 + r, z0)).toShape()
    e3 = Part.makeLine(V(x0 + w, y0 + r, z0), V(x0 + w, y0 + h - r, z0))
    e4 = Part.Arc(V(x0 + w, y0 + h - r, z0), V(x0 + w - s2, y0 + h - s2, z0), V(x0 + w - r, y0 + h, z0)).toShape()
    e5 = Part.makeLine(V(x0 + w - r, y0 + h, z0), V(x0 + r, y0 + h, z0))
    e6 = Part.Arc(V(x0 + r, y0 + h, z0), V(x0 + s2, y0 + h - s2, z0), V(x0, y0 + h - r, z0)).toShape()
    e7 = Part.makeLine(V(x0, y0 + h - r, z0), V(x0, y0 + r, z0))
    e8 = Part.Arc(V(x0, y0 + r, z0), V(x0 + s2, y0 + s2, z0), V(x0 + r, y0, z0)).toShape()
    wire = Part.Wire([e1, e2, e3, e4, e5, e6, e7, e8])
    return Part.Face(wire).extrude(V(0, 0, depth))


def make_box_hole(x0: float, y0: float, z0: float, dx: float, dy: float, dz: float) -> Part.Shape:
    return Part.makeBox(dx, dy, dz, FreeCAD.Vector(x0, y0, z0))


def make_cyl_z(cx: float, cy: float, z0: float, r: float, h: float) -> Part.Shape:
    return Part.makeCylinder(r, h, FreeCAD.Vector(cx, cy, z0), FreeCAD.Vector(0, 0, 1))


def make_cyl_y(cx: float, y0: float, cz: float, r: float, h: float) -> Part.Shape:
    return Part.makeCylinder(r, h, FreeCAD.Vector(cx, y0, cz), FreeCAD.Vector(0, 1, 0))


def make_slot_extrude_z(cx: float, cy: float, length: float, height: float, z0: float, depth: float) -> Part.Shape:
    w = make_slot_wire_xy(cx, cy, length, height, z0)
    return Part.Face(w).extrude(FreeCAD.Vector(0, 0, depth))


def make_slot_extrude_y(cx: float, cz: float, length_x: float, height_z: float, y0: float, depth_y: float) -> Part.Shape:
    s = make_slot_extrude_z(cx, cz, length_x, height_z, 0.0, depth_y)
    s.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(1, 0, 0), 90)
    s.translate(FreeCAD.Vector(0, y0 + depth_y, 0))
    return s


def make_slot_extrude_x(cy: float, cz: float, length_z: float, height_y: float, x0: float, depth_x: float) -> Part.Shape:
    s = make_slot_extrude_z(cz, cy, length_z, height_y, 0.0, depth_x)
    s.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 1, 0), -90)
    s.translate(FreeCAD.Vector(x0 + depth_x, 0, 0))
    return s


# ==============================================================================
# 5. SHARED FEATURE DEFINITIONS
# ==============================================================================
def pa_vent_slots():
    """Return list of (cx, z_out, length_x, height_z) tray floor vent slots."""
    slots = []
    for x in (60.0, 105.0, 150.0):
        for z in (35.0, 65.0, 95.0, 125.0):
            slots.append((x, z, 32.0, 6.0))
    for x in (225.0, 284.0, 343.0):
        for z in (35.0, 65.0, 95.0):
            slots.append((x, z, 36.0, 6.0))
    return slots


def pa_faceplate_vent_slots():
    """Upper faceplate ventilation slots (cx, cy, length, height) above FG-30G & FS-108F."""
    slots = []
    for x in (65.0, 105.0, 145.0, 224.0, 284.0, 344.0):
        for y in (62.0, 74.0):
            slots.append((x, y, 28.0, 5.0))
    return slots


def pa_ziptie_slots():
    """Zip-tie/Velcro retention slots (cx, z_out, w_x, h_z) flanking devices."""
    slots = []
    for x in (26.5, 184.0):
        for z in (45.0, 125.0):
            slots.append((x, z, 3.0, 8.0))
    for x in (189.0, 382.0):
        for z in (35.0, 95.0):
            slots.append((x, z, 3.0, 8.0))
    for x in (55.0, 130.0, 205.0, 280.0, 355.0, 425.0):
        slots.append((x, 172.0, 10.0, 3.5))
    return slots


def pb_din_holes_x3d():
    """EN 60715 DIN-rail M5 mounting hole X positions in 3D backplate."""
    center = PANEL_W / 2.0  # 241.30
    return [center + i * DIN_PITCH for i in range(-8, 9)]  # 41.30 .. 441.30 (17 holes)


def pb_back_vent_slots_3d():
    """Top/bottom convection slots (cx_3d, cy_3d, len_x, h_y) on Panel B backplate."""
    slots = []
    xs = [65.0, 118.0, 175.0, 241.3, 307.0, 365.0, 418.0]
    for x in xs:
        slots.append((x, 18.0, 34.0, 7.0))
        slots.append((x, 159.0, 34.0, 7.0))
    return slots


def pb_cable_pass_3d():
    """Rear cable pass-through rounded rectangles (x0, y0, w, h, r) on Panel B backplate."""
    return [
        (195.0, 36.0, 40.0, 25.0, 4.0),
        (365.0, 36.0, 40.0, 25.0, 4.0),
        (195.0, 116.0, 40.0, 25.0, 4.0),
        (365.0, 116.0, 40.0, 25.0, 4.0),
    ]


def pb_cheek_vent_slots():
    """Side cheek vent slots (cz_out, cy, len_z, h_y)."""
    return [(65.0, 44.0, 56.0, 10.0), (65.0, 88.5, 56.0, 10.0), (65.0, 133.0, 56.0, 10.0)]


def pc_faceplate_vent_slots():
    """Flanking ventilation slots (cx, cy, length, height) left/right of UCG-Fiber."""
    slots = []
    for x in (77.5, 405.1):
        for y in (15.0, 29.0):
            slots.append((x, y, 56.0, 6.0))
    return slots


def pc_vent_slots():
    """Tray floor vent slots (cx, z_out, length_x, height_z) under UCG-Fiber."""
    slots = []
    for x in (170.0, 241.3, 312.6):
        for z in (35.0, 68.0, 101.0):
            slots.append((x, z, 42.0, 6.0))
    return slots


def pc_ziptie_slots():
    """Zip-tie/Velcro retention slots (cx, z_out, w_x, h_z) on Panel C tray."""
    slots = []
    for x in (126.5, 356.0):
        for z in (35.0, 95.0):
            slots.append((x, z, 3.0, 8.0))
    for x in (60.0, 150.0, 241.3, 332.0, 422.0):
        slots.append((x, 133.5, 10.0, 3.5))
    return slots


def pd_vent_slots():
    """Tray floor vent slots (cx, z_out, length_x, height_z) under MC210CS units and rear RPi zone."""
    slots = []
    for x in (160.0, 198.0, 284.0, 322.0):
        for z in (24.0, 42.0, 60.0):
            slots.append((x, z, 24.0, 5.0))
    for x in (PD_RPI_TX_XC, PD_RPI_RX_XC):
        for z in (100.0, 115.0):
            slots.append((x, z, 30.0, 5.0))
    return slots


def pd_ziptie_slots():
    """Zip-tie retention slots on Panel D for 2x MC210CS, 1x2 Fiber Splitter, and rear fiber routing."""
    slots = []
    # Flanking retention slots for MC210CS A (Sender) and MC210CS B (Receiver)
    for x in (123.0, 235.0, 247.6, 359.6):
        for z in (25.0, 60.0):
            slots.append((x, z, 3.0, 8.0))
    # Retention slots flanking central 1x2 PLC Fiber Splitter (60x45 mm at Z=86..131)
    for x in (205.0, 277.6):
        for z in (98.0, 120.0):
            slots.append((x, z, 3.0, 8.0))
    # Rear cable & fiber loop tie-down slots
    for x in (60.0, 110.0, 160.0, 322.0, 372.0, 422.0):
        slots.append((x, 133.5, 8.0, 3.0))
    return slots


# ==============================================================================
# 6. FREECAD 3D SOLID BUILDERS (CONTINUOUS FILLETED SHEET-METAL PROFILES)
# ==============================================================================
def build_panel_a_3d() -> Part.Shape:
    """Build continuous 3D solid of Panel A with true R=2.0 mm bends."""
    # Center tray section in YZ plane (R_in=2.0, R_out=4.0), extruded along X across PA_TRAY_OUT_W
    V = FreeCAD.Vector
    t = SHEET_T
    ri = BEND_R
    ro = BEND_R + t  # 4.0
    s_in = ri * (1.0 - math.sqrt(0.5))
    s_out = ro * (1.0 - math.sqrt(0.5))
    D = PA_TRAY_D
    H = U2_H
    L = PA_LIP_H

    # Closed profile in YZ at X = PA_TRAY_X0
    x0 = PA_TRAY_X0
    edges = [
        Part.makeLine(V(x0, H, 0), V(x0, H, t)),
        Part.makeLine(V(x0, H, t), V(x0, ro, t)),
        Part.Arc(V(x0, ro, t), V(x0, t + s_in, t + s_in), V(x0, t, ro)).toShape(),
        Part.makeLine(V(x0, t, ro), V(x0, t, D - ro)),
        Part.Arc(V(x0, t, D - ro), V(x0, t + s_in, D - t - s_in), V(x0, ro, D - t)).toShape(),
        Part.makeLine(V(x0, ro, D - t), V(x0, L, D - t)),
        Part.makeLine(V(x0, L, D - t), V(x0, L, D)),
        Part.makeLine(V(x0, L, D), V(x0, ro, D)),
        Part.Arc(V(x0, ro, D), V(x0, s_out, D - s_out), V(x0, 0, D - ro)).toShape(),
        Part.makeLine(V(x0, 0, D - ro), V(x0, 0, ro)),
        Part.Arc(V(x0, 0, ro), V(x0, s_out, s_out), V(x0, ro, 0)).toShape(),
        Part.makeLine(V(x0, ro, 0), V(x0, H, 0)),
    ]
    tray_prof = Part.Face(Part.Wire(edges))
    tray_solid = tray_prof.extrude(V(PA_TRAY_OUT_W, 0, 0))

    # Left and right flat rack ears (including relief notch bridge above Y=RELIEF_D)
    ear_l = Part.makeBox(PA_TRAY_X0 - RELIEF_W, H, t, V(0, 0, 0))
    bridge_l = Part.makeBox(RELIEF_W, H - RELIEF_D, t, V(PA_TRAY_X0 - RELIEF_W, RELIEF_D, 0))
    ear_r = Part.makeBox(PA_TRAY_X0 - RELIEF_W, H, t, V(PA_TRAY_X1 + RELIEF_W, 0, 0))
    bridge_r = Part.makeBox(RELIEF_W, H - RELIEF_D, t, V(PA_TRAY_X1, RELIEF_D, 0))
    solid = tray_solid.fuse(ear_l).fuse(bridge_l).fuse(ear_r).fuse(bridge_r)

    cuts = []
    # EIA 2U M6 slots on ears
    for x in (X_HOLE_L, X_HOLE_R):
        for y in U2_SLOT_Y:
            cuts.append(make_slot_extrude_z(x, y, SLOT_L, SLOT_H, -1.0, t + 2.0))

    # Front device cutouts (R=1.0 mm matching DXF)
    cuts.append(make_rounded_rect_extrude_z(PA_FG_X0, PA_CUT_Y0, PA_CUT_FG_W, PA_CUT_FG_H, 1.0, -1.0, t + 2.0))
    cuts.append(make_rounded_rect_extrude_z(PA_FS_X0, PA_CUT_Y0, PA_CUT_FS_W, PA_CUT_FS_H, 1.0, -1.0, t + 2.0))
    cuts.append(make_rounded_rect_extrude_z(PA_RPI_X0, PA_CUT_Y0, PA_CUT_RPI_W, PA_CUT_RPI_H, 1.0, -1.0, t + 2.0))
    cuts.append(make_rounded_rect_extrude_z(PA_RPI_X0, PA_CUT_RPI2_Y0, PA_CUT_RPI_W, PA_CUT_RPI_H, 1.0, -1.0, t + 2.0))

    # Upper faceplate vent slots
    for cx, cy, l, h in pa_faceplate_vent_slots():
        cuts.append(make_slot_extrude_z(cx, cy, l, h, -1.0, t + 2.0))

    # RPi 5 M2.5 standoff holes at front (supports 2x vertically stacked RPi 5)
    for hz in PA_RPI1_HZ:
        for hx in PA_RPI_HX:
            cuts.append(make_cyl_y(hx, -1.0, hz, RPI_HOLE_DIA / 2.0, t + 2.0))

    # Tray floor ventilation & zip-tie slots
    for cx, cz, lx, hz in (pa_vent_slots() + pa_ziptie_slots()):
        cuts.append(make_slot_extrude_y(cx, cz, lx, hz, -1.0, t + 2.0))

    return solid.cut(Part.makeCompound(cuts)).removeSplitter()


def build_panel_b_3d() -> Part.Shape:
    """Build continuous 3D solid of Panel B hat-channel with true R=2.0 mm bends."""
    V = FreeCAD.Vector
    t = SHEET_T
    ri = BEND_R
    ro = BEND_R + t  # 4.0
    s_in = ri * (1.0 - math.sqrt(0.5))
    s_out = ro * (1.0 - math.sqrt(0.5))

    xl_out = PB_CHEEK_OUT_X          # 23.00
    xl_in = PB_CHEEK_IN_X            # 25.00
    xr_out = PANEL_W - PB_CHEEK_OUT_X # 459.60
    xr_in = PANEL_W - PB_CHEEK_IN_X   # 457.60
    D = PB_RECESS_D                   # 130.00
    W = PANEL_W                       # 482.60

    # Continuous closed hat-channel profile in XZ plane at Y = 0, extruded +Y by U4_H
    edges = [
        # Front face: left ear -> B1 outer arc -> left cheek inner face -> B2 inner arc -> backplate front -> B3 inner arc -> right cheek inner -> B4 outer arc -> right ear
        Part.makeLine(V(0, 0, 0), V(xl_in - ro, 0, 0)),
        Part.Arc(V(xl_in - ro, 0, 0), V(xl_in - s_out, 0, s_out), V(xl_in, 0, ro)).toShape(),
        Part.makeLine(V(xl_in, 0, ro), V(xl_in, 0, D - t - ri)),
        Part.Arc(V(xl_in, 0, D - t - ri), V(xl_in + s_in, 0, D - t - s_in), V(xl_in + ri, 0, D - t)).toShape(),
        Part.makeLine(V(xl_in + ri, 0, D - t), V(xr_in - ri, 0, D - t)),
        Part.Arc(V(xr_in - ri, 0, D - t), V(xr_in - s_in, 0, D - t - s_in), V(xr_in, 0, D - t - ri)).toShape(),
        Part.makeLine(V(xr_in, 0, D - t - ri), V(xr_in, 0, ro)),
        Part.Arc(V(xr_in, 0, ro), V(xr_in + s_out, 0, s_out), V(xr_in + ro, 0, 0)).toShape(),
        Part.makeLine(V(xr_in + ro, 0, 0), V(W, 0, 0)),
        # Right ear edge
        Part.makeLine(V(W, 0, 0), V(W, 0, t)),
        # Back face returning right -> left
        Part.makeLine(V(W, 0, t), V(xr_out + ri, 0, t)),
        Part.Arc(V(xr_out + ri, 0, t), V(xr_out + s_in, 0, t + s_in), V(xr_out, 0, ro)).toShape(),
        Part.makeLine(V(xr_out, 0, ro), V(xr_out, 0, D - ro)),
        Part.Arc(V(xr_out, 0, D - ro), V(xr_out - s_out, 0, D - s_out), V(xr_out - ro, 0, D)).toShape(),
        Part.makeLine(V(xr_out - ro, 0, D), V(xl_out + ro, 0, D)),
        Part.Arc(V(xl_out + ro, 0, D), V(xl_out + s_out, 0, D - s_out), V(xl_out, 0, D - ro)).toShape(),
        Part.makeLine(V(xl_out, 0, D - ro), V(xl_out, 0, ro)),
        Part.Arc(V(xl_out, 0, ro), V(xl_out - s_in, 0, t + s_in), V(xl_out - ri, 0, t)).toShape(),
        Part.makeLine(V(xl_out - ri, 0, t), V(0, 0, t)),
        Part.makeLine(V(0, 0, t), V(0, 0, 0)),
    ]
    solid = Part.Face(Part.Wire(edges)).extrude(V(0, U4_H, 0))

    cuts = []
    # EIA 4U M6 slots on ears
    for x in (X_HOLE_L, X_HOLE_R):
        for y in U4_SLOT_Y:
            cuts.append(make_slot_extrude_z(x, y, SLOT_L, SLOT_H, -1.0, t + 2.0))

    # EN 60715 DIN-rail M5 holes on backplate
    z_back = D - t - 1.0
    for hx in pb_din_holes_x3d():
        cuts.append(make_cyl_z(hx, DIN_Y, z_back, DIN_HOLE_DIA / 2.0, t + 2.0))

    # Grounding stud hole (M5)
    cuts.append(make_cyl_z(PB_GND_X3D, PB_GND_Y, z_back, DIN_HOLE_DIA / 2.0, t + 2.0))

    # Backplate convection vents
    for cx, cy, lx, hy in pb_back_vent_slots_3d():
        cuts.append(make_slot_extrude_z(cx, cy, lx, hy, z_back, t + 2.0))

    # Backplate cable pass-throughs (true R=4.0 arcs matching DXF)
    for x0, y0, w, h, r in pb_cable_pass_3d():
        cuts.append(make_rounded_rect_extrude_z(x0, y0, w, h, r, z_back, t + 2.0))

    # Side cheek vent slots
    for cz, cy, lz, hy in pb_cheek_vent_slots():
        cuts.append(make_slot_extrude_x(cy, cz, lz, hy, xl_out - 1.0, t + 2.0))
        cuts.append(make_slot_extrude_x(cy, cz, lz, hy, xr_out - 1.0, t + 2.0))

    return solid.cut(Part.makeCompound(cuts)).removeSplitter()


def build_panel_c_3d() -> Part.Shape:
    """Build continuous 3D solid of Panel C (1U UCG-Fiber) with true R=2.0 mm bends."""
    V = FreeCAD.Vector
    t = SHEET_T
    ri = BEND_R
    ro = BEND_R + t
    s_in = ri * (1.0 - math.sqrt(0.5))
    s_out = ro * (1.0 - math.sqrt(0.5))
    D = PC_TRAY_D
    H = U1_H
    L = PC_LIP_H

    x0 = PC_TRAY_X0
    edges = [
        Part.makeLine(V(x0, H, 0), V(x0, H, t)),
        Part.makeLine(V(x0, H, t), V(x0, ro, t)),
        Part.Arc(V(x0, ro, t), V(x0, t + s_in, t + s_in), V(x0, t, ro)).toShape(),
        Part.makeLine(V(x0, t, ro), V(x0, t, D - ro)),
        Part.Arc(V(x0, t, D - ro), V(x0, t + s_in, D - t - s_in), V(x0, ro, D - t)).toShape(),
        Part.makeLine(V(x0, ro, D - t), V(x0, L, D - t)),
        Part.makeLine(V(x0, L, D - t), V(x0, L, D)),
        Part.makeLine(V(x0, L, D), V(x0, ro, D)),
        Part.Arc(V(x0, ro, D), V(x0, s_out, D - s_out), V(x0, 0, D - ro)).toShape(),
        Part.makeLine(V(x0, 0, D - ro), V(x0, 0, ro)),
        Part.Arc(V(x0, 0, ro), V(x0, s_out, s_out), V(x0, ro, 0)).toShape(),
        Part.makeLine(V(x0, ro, 0), V(x0, H, 0)),
    ]
    tray_solid = Part.Face(Part.Wire(edges)).extrude(V(PC_TRAY_OUT_W, 0, 0))

    ear_l = Part.makeBox(PC_TRAY_X0 - RELIEF_W, H, t, V(0, 0, 0))
    bridge_l = Part.makeBox(RELIEF_W, H - RELIEF_D, t, V(PC_TRAY_X0 - RELIEF_W, RELIEF_D, 0))
    ear_r = Part.makeBox(PC_TRAY_X0 - RELIEF_W, H, t, V(PC_TRAY_X1 + RELIEF_W, 0, 0))
    bridge_r = Part.makeBox(RELIEF_W, H - RELIEF_D, t, V(PC_TRAY_X1, RELIEF_D, 0))
    solid = tray_solid.fuse(ear_l).fuse(bridge_l).fuse(ear_r).fuse(bridge_r)

    cuts = []
    for x in (X_HOLE_L, X_HOLE_R):
        for y in U1_SLOT_Y:
            cuts.append(make_slot_extrude_z(x, y, SLOT_L, SLOT_H, -1.0, t + 2.0))

    cuts.append(make_rounded_rect_extrude_z(PC_CUT_X0, PC_CUT_Y0, PC_CUT_W, PC_CUT_H, PC_CUT_R, -1.0, t + 2.0))

    for cx, cy, l, h in pc_faceplate_vent_slots():
        cuts.append(make_slot_extrude_z(cx, cy, l, h, -1.0, t + 2.0))

    for cx, cz, lx, hz in (pc_vent_slots() + pc_ziptie_slots()):
        cuts.append(make_slot_extrude_y(cx, cz, lx, hz, -1.0, t + 2.0))

    return solid.cut(Part.makeCompound(cuts)).removeSplitter()


def build_panel_d_3d() -> Part.Shape:
    """Build continuous 3D solid of Panel D (1U Data Diode) with true R=2.0 mm bends."""
    V = FreeCAD.Vector
    t = SHEET_T
    ri = BEND_R
    ro = BEND_R + t
    s_in = ri * (1.0 - math.sqrt(0.5))
    s_out = ro * (1.0 - math.sqrt(0.5))
    D = PD_TRAY_D
    H = U1_H
    L = PD_LIP_H

    x0 = PD_TRAY_X0
    edges = [
        Part.makeLine(V(x0, H, 0), V(x0, H, t)),
        Part.makeLine(V(x0, H, t), V(x0, ro, t)),
        Part.Arc(V(x0, ro, t), V(x0, t + s_in, t + s_in), V(x0, t, ro)).toShape(),
        Part.makeLine(V(x0, t, ro), V(x0, t, D - ro)),
        Part.Arc(V(x0, t, D - ro), V(x0, t + s_in, D - t - s_in), V(x0, ro, D - t)).toShape(),
        Part.makeLine(V(x0, ro, D - t), V(x0, L, D - t)),
        Part.makeLine(V(x0, L, D - t), V(x0, L, D)),
        Part.makeLine(V(x0, L, D), V(x0, ro, D)),
        Part.Arc(V(x0, ro, D), V(x0, s_out, D - s_out), V(x0, 0, D - ro)).toShape(),
        Part.makeLine(V(x0, 0, D - ro), V(x0, 0, ro)),
        Part.Arc(V(x0, 0, ro), V(x0, s_out, s_out), V(x0, ro, 0)).toShape(),
        Part.makeLine(V(x0, ro, 0), V(x0, H, 0)),
    ]
    tray_solid = Part.Face(Part.Wire(edges)).extrude(V(PD_TRAY_OUT_W, 0, 0))

    ear_l = Part.makeBox(PD_TRAY_X0 - RELIEF_W, H, t, V(0, 0, 0))
    bridge_l = Part.makeBox(RELIEF_W, H - RELIEF_D, t, V(PD_TRAY_X0 - RELIEF_W, RELIEF_D, 0))
    ear_r = Part.makeBox(PD_TRAY_X0 - RELIEF_W, H, t, V(PD_TRAY_X1 + RELIEF_W, 0, 0))
    bridge_r = Part.makeBox(RELIEF_W, H - RELIEF_D, t, V(PD_TRAY_X1, RELIEF_D, 0))
    solid = tray_solid.fuse(ear_l).fuse(bridge_l).fuse(ear_r).fuse(bridge_r)

    cuts = []
    for x in (X_HOLE_L, X_HOLE_R):
        for y in U1_SLOT_Y:
            cuts.append(make_slot_extrude_z(x, y, SLOT_L, SLOT_H, -1.0, t + 2.0))

    # 4 front cutouts: RPi TX | MC210CS A | MC210CS B | RPi RX
    cuts.append(make_rounded_rect_extrude_z(PD_RPI_TX_X0, PD_CUT_Y0, PD_CUT_RPI_W, PD_CUT_RPI_H, PD_CUT_R, -1.0, t + 2.0))
    cuts.append(make_rounded_rect_extrude_z(PD_MC_A_X0, PD_CUT_Y0, PD_CUT_MC_W, PD_CUT_MC_H, PD_CUT_R, -1.0, t + 2.0))
    cuts.append(make_rounded_rect_extrude_z(PD_MC_B_X0, PD_CUT_Y0, PD_CUT_MC_W, PD_CUT_MC_H, PD_CUT_R, -1.0, t + 2.0))
    cuts.append(make_rounded_rect_extrude_z(PD_RPI_RX_X0, PD_CUT_Y0, PD_CUT_RPI_W, PD_CUT_RPI_H, PD_CUT_R, -1.0, t + 2.0))

    # 8x M2.5 standoff holes for RPi 5 TX and RPi 5 RX
    for hx in (PD_RPI_TX_HX + PD_RPI_RX_HX):
        for hz in PD_RPI_HZ:
            cuts.append(make_cyl_y(hx, -1.0, hz, RPI_HOLE_DIA / 2.0, t + 2.0))

    # Tray ventilation and retention zip-tie slots
    for cx, cz, lx, hz in (pd_vent_slots() + pd_ziptie_slots()):
        cuts.append(make_slot_extrude_y(cx, cz, lx, hz, -1.0, t + 2.0))

    return solid.cut(Part.makeCompound(cuts)).removeSplitter()


def export_freecad(shape: Part.Shape, name: str):
    doc = FreeCAD.newDocument(name)
    obj = doc.addObject("Part::Feature", name)
    obj.Shape = shape
    doc.recompute()
    fcstd_path = OUT_DIR / f"{name}.FCStd"
    step_path = OUT_DIR / f"{name}.step"
    doc.saveAs(str(fcstd_path))
    Import.export([obj], str(step_path))
    bb = shape.BoundBox
    print(f"[FreeCAD] {name}: vol={shape.Volume:.1f} mm^3, "
          f"bbox=({bb.XLength:.2f} x {bb.YLength:.2f} x {bb.ZLength:.2f}) mm, "
          f"valid={shape.isValid()}")


# ==============================================================================
# 7. 1:1 CNC / LASER-CUTTING DXF GENERATORS
# ==============================================================================
def setup_dxf_doc():
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    doc.linetypes.add("DASHED", pattern=[0.6, 0.4, -0.2])
    doc.linetypes.add("CENTER", pattern=[1.4, 0.8, -0.2, 0.2, -0.2])
    layers = [
        ("CUT", 7, "Continuous"),
        ("BEND_UP", 1, "DASHED"),
        ("BEND_DOWN", 5, "DASHED"),
        ("CENTERLINES", 3, "CENTER"),
        ("DIMENSIONS", 2, "Continuous"),
        ("ANNOTATIONS", 4, "Continuous"),
        ("TITLE_BLOCK", 7, "Continuous"),
    ]
    for lname, color, ltype in layers:
        if lname not in doc.layers:
            doc.layers.add(lname, color=color, linetype=ltype)
    return doc


def write_panel_a_dxf():
    doc = setup_dxf_doc()
    msp = doc.modelspace()

    rx_l0 = PA_TRAY_X0 - RELIEF_W
    rx_l1 = PA_TRAY_X0
    rx_r0 = PA_TRAY_X1
    rx_r1 = PA_TRAY_X1 + RELIEF_W
    notch_top = RELIEF_D  # Y = 4.50 (> bend tangent Y = 4.00)

    perimeter = [
        (0.0, 0.0),
        (rx_l0, 0.0),
        (rx_l0, notch_top),
        (rx_l1, notch_top),
        (rx_l1, PA_LIP_FLAT_END),
        (rx_r0, PA_LIP_FLAT_END),
        (rx_r0, notch_top),
        (rx_r1, notch_top),
        (rx_r1, 0.0),
        (PANEL_W, 0.0),
        (PANEL_W, U2_H),
        (0.0, U2_H),
    ]
    msp.add_lwpolyline(perimeter, close=True, dxfattribs={"layer": "CUT"})

    for x in (X_HOLE_L, X_HOLE_R):
        for y in U2_SLOT_Y:
            dxf_add_slot(msp, x, y, SLOT_L, SLOT_H, "CUT")

    dxf_add_rounded_rect(msp, PA_FG_X0, PA_CUT_Y0, PA_CUT_FG_W, PA_CUT_FG_H, 1.0, "CUT")
    dxf_add_rounded_rect(msp, PA_FS_X0, PA_CUT_Y0, PA_CUT_FS_W, PA_CUT_FS_H, 1.0, "CUT")
    dxf_add_rounded_rect(msp, PA_RPI_X0, PA_CUT_Y0, PA_CUT_RPI_W, PA_CUT_RPI_H, 1.0, "CUT")
    dxf_add_rounded_rect(msp, PA_RPI_X0, PA_CUT_RPI2_Y0, PA_CUT_RPI_W, PA_CUT_RPI_H, 1.0, "CUT")

    for cx, cy, l, h in pa_faceplate_vent_slots():
        dxf_add_slot(msp, cx, cy, l, h, "CUT")

    for hz in PA_RPI1_HZ:
        yf = pa_z_to_yflat(hz)
        for hx in PA_RPI_HX:
            msp.add_circle((hx, yf), RPI_HOLE_DIA / 2.0, dxfattribs={"layer": "CUT"})

    for cx, cz, lx, hz in (pa_vent_slots() + pa_ziptie_slots()):
        dxf_add_slot(msp, cx, pa_z_to_yflat(cz), lx, hz, "CUT")

    msp.add_line((rx_l1, PA_BEND1_Y), (rx_r0, PA_BEND1_Y), dxfattribs={"layer": "BEND_UP"})
    msp.add_line((rx_l1, PA_BEND2_Y), (rx_r0, PA_BEND2_Y), dxfattribs={"layer": "BEND_UP"})

    msp.add_text("BEND 1: 90 DEG UP, R=2.0, K=0.40", height=3.5, dxfattribs={"layer": "ANNOTATIONS"}).set_placement(
        (241.3, PA_BEND1_Y + 2.5), align=TextEntityAlignment.BOTTOM_CENTER
    )
    msp.add_text("BEND 2: 90 DEG UP, R=2.0, K=0.40", height=3.5, dxfattribs={"layer": "ANNOTATIONS"}).set_placement(
        (241.3, PA_BEND2_Y + 2.5), align=TextEntityAlignment.BOTTOM_CENTER
    )
    msp.add_text("SYNERGYHUB PANEL A - 2U FLAT PATTERN 1:1 | 2.0MM DC01 STEEL | ISO 2768-m",
                 height=4.5, dxfattribs={"layer": "TITLE_BLOCK"}).set_placement((0.0, U2_H + 12.0))
    msp.add_text("FORTIGATE 30G (143x41.5) | FS-108F (181x31) | 2x RPI 5 STACKED FRONT (57x24, M2.5=2.75)",
                 height=3.5, dxfattribs={"layer": "ANNOTATIONS"}).set_placement((0.0, U2_H + 5.0))

    out = OUT_DIR / "panel_a_2u_flat_pattern.dxf"
    doc.saveas(str(out))
    print(f"[DXF] Saved {out.name}")


def write_panel_b_dxf():
    doc = setup_dxf_doc()
    msp = doc.modelspace()

    msp.add_lwpolyline(
        [(0.0, 0.0), (PB_TOTAL_FLAT_W, 0.0), (PB_TOTAL_FLAT_W, U4_H), (0.0, U4_H)],
        close=True,
        dxfattribs={"layer": "CUT"},
    )

    for x in (X_HOLE_L, PB_TOTAL_FLAT_W - X_HOLE_L):
        for y in U4_SLOT_Y:
            dxf_add_slot(msp, x, y, SLOT_L, SLOT_H, "CUT")

    for x3d in pb_din_holes_x3d():
        msp.add_circle((pb_x3d_to_xflat(x3d), DIN_Y), DIN_HOLE_DIA / 2.0, dxfattribs={"layer": "CUT"})

    msp.add_circle((pb_x3d_to_xflat(PB_GND_X3D), PB_GND_Y), DIN_HOLE_DIA / 2.0, dxfattribs={"layer": "CUT"})

    for cx, cy, lx, hy in pb_back_vent_slots_3d():
        dxf_add_slot(msp, pb_x3d_to_xflat(cx), cy, lx, hy, "CUT")

    for x0, y0, w, h, r in pb_cable_pass_3d():
        dxf_add_rounded_rect(msp, pb_x3d_to_xflat(x0), y0, w, h, r, "CUT")

    for cz, cy, lz, hy in pb_cheek_vent_slots():
        dxf_add_slot(msp, pb_z_left_to_xflat(cz), cy, lz, hy, "CUT")
        dxf_add_slot(msp, pb_z_right_to_xflat(cz), cy, lz, hy, "CUT")

    bends = [
        (PB_BEND1_X, "BEND_DOWN", "B1: 90 DEG DOWN"),
        (PB_BEND2_X, "BEND_UP", "B2: 90 DEG UP"),
        (PB_BEND3_X, "BEND_UP", "B3: 90 DEG UP"),
        (PB_BEND4_X, "BEND_DOWN", "B4: 90 DEG DOWN"),
    ]
    for bx, layer, label in bends:
        msp.add_line((bx, 0.0), (bx, U4_H), dxfattribs={"layer": layer})
        msp.add_text(label, height=3.2, dxfattribs={"layer": "ANNOTATIONS"}).set_placement(
            (bx, U4_H + 3.0), align=TextEntityAlignment.BOTTOM_CENTER
        )

    msp.add_line((pb_x3d_to_xflat(31.0), DIN_Y), (pb_x3d_to_xflat(451.0), DIN_Y),
                 dxfattribs={"layer": "CENTERLINES"})

    msp.add_text("SYNERGYHUB PANEL B - 4U RECESSED DIN-RAIL CHANNEL 1:1 | 2.0MM DC01 STEEL | ISO 2768-m",
                 height=4.5, dxfattribs={"layer": "TITLE_BLOCK"}).set_placement((0.0, U4_H + 14.0))
    msp.add_text("17x M5 (5.5MM) @ 25MM PITCH FOR EN 60715 TH35-7.5 | PLANET IGS-5225-8T2S2X VERTICAL + 24V PSU + NTP001",
                 height=3.5, dxfattribs={"layer": "ANNOTATIONS"}).set_placement((0.0, U4_H + 8.5))

    out = OUT_DIR / "panel_b_4u_din_flat_pattern.dxf"
    doc.saveas(str(out))
    print(f"[DXF] Saved {out.name}")


def write_panel_c_dxf():
    doc = setup_dxf_doc()
    msp = doc.modelspace()

    rx_l0 = PC_TRAY_X0 - RELIEF_W
    rx_l1 = PC_TRAY_X0
    rx_r0 = PC_TRAY_X1
    rx_r1 = PC_TRAY_X1 + RELIEF_W
    notch_top = RELIEF_D

    perimeter = [
        (0.0, 0.0),
        (rx_l0, 0.0),
        (rx_l0, notch_top),
        (rx_l1, notch_top),
        (rx_l1, PC_LIP_FLAT_END),
        (rx_r0, PC_LIP_FLAT_END),
        (rx_r0, notch_top),
        (rx_r1, notch_top),
        (rx_r1, 0.0),
        (PANEL_W, 0.0),
        (PANEL_W, U1_H),
        (0.0, U1_H),
    ]
    msp.add_lwpolyline(perimeter, close=True, dxfattribs={"layer": "CUT"})

    for x in (X_HOLE_L, X_HOLE_R):
        for y in U1_SLOT_Y:
            dxf_add_slot(msp, x, y, SLOT_L, SLOT_H, "CUT")

    dxf_add_rounded_rect(msp, PC_CUT_X0, PC_CUT_Y0, PC_CUT_W, PC_CUT_H, PC_CUT_R, "CUT")

    for cx, cy, l, h in pc_faceplate_vent_slots():
        dxf_add_slot(msp, cx, cy, l, h, "CUT")

    for cx, cz, lx, hz in (pc_vent_slots() + pc_ziptie_slots()):
        dxf_add_slot(msp, cx, pc_z_to_yflat(cz), lx, hz, "CUT")

    msp.add_line((rx_l1, PC_BEND1_Y), (rx_r0, PC_BEND1_Y), dxfattribs={"layer": "BEND_UP"})
    msp.add_line((rx_l1, PC_BEND2_Y), (rx_r0, PC_BEND2_Y), dxfattribs={"layer": "BEND_UP"})

    msp.add_text("BEND 1: 90 DEG UP, R=2.0, K=0.40", height=3.5, dxfattribs={"layer": "ANNOTATIONS"}).set_placement(
        (241.3, PC_BEND1_Y + 2.5), align=TextEntityAlignment.BOTTOM_CENTER
    )
    msp.add_text("BEND 2: 90 DEG UP, R=2.0, K=0.40", height=3.5, dxfattribs={"layer": "ANNOTATIONS"}).set_placement(
        (241.3, PC_BEND2_Y + 2.5), align=TextEntityAlignment.BOTTOM_CENTER
    )
    msp.add_text("SYNERGYHUB PANEL C - 1U FLAT PATTERN 1:1 | 2.0MM DC01 STEEL | ISO 2768-m",
                 height=4.5, dxfattribs={"layer": "TITLE_BLOCK"}).set_placement((0.0, U1_H + 12.0))
    msp.add_text("UNIFI CLOUD GATEWAY FIBER (UCG-FIBER: 214.5x31.0 CUTOUT, R2.5 CORNERS)",
                 height=3.5, dxfattribs={"layer": "ANNOTATIONS"}).set_placement((0.0, U1_H + 5.0))

    out = OUT_DIR / "panel_c_1u_flat_pattern.dxf"
    doc.saveas(str(out))
    print(f"[DXF] Saved {out.name}")


def write_panel_d_dxf():
    doc = setup_dxf_doc()
    msp = doc.modelspace()

    rx_l0 = PD_TRAY_X0 - RELIEF_W
    rx_l1 = PD_TRAY_X0
    rx_r0 = PD_TRAY_X1
    rx_r1 = PD_TRAY_X1 + RELIEF_W
    notch_top = RELIEF_D

    perimeter = [
        (0.0, 0.0),
        (rx_l0, 0.0),
        (rx_l0, notch_top),
        (rx_l1, notch_top),
        (rx_l1, PD_LIP_FLAT_END),
        (rx_r0, PD_LIP_FLAT_END),
        (rx_r0, notch_top),
        (rx_r1, notch_top),
        (rx_r1, 0.0),
        (PANEL_W, 0.0),
        (PANEL_W, U1_H),
        (0.0, U1_H),
    ]
    msp.add_lwpolyline(perimeter, close=True, dxfattribs={"layer": "CUT"})

    for x in (X_HOLE_L, X_HOLE_R):
        for y in U1_SLOT_Y:
            dxf_add_slot(msp, x, y, SLOT_L, SLOT_H, "CUT")

    dxf_add_rounded_rect(msp, PD_RPI_TX_X0, PD_CUT_Y0, PD_CUT_RPI_W, PD_CUT_RPI_H, PD_CUT_R, "CUT")
    dxf_add_rounded_rect(msp, PD_MC_A_X0, PD_CUT_Y0, PD_CUT_MC_W, PD_CUT_MC_H, PD_CUT_R, "CUT")
    dxf_add_rounded_rect(msp, PD_MC_B_X0, PD_CUT_Y0, PD_CUT_MC_W, PD_CUT_MC_H, PD_CUT_R, "CUT")
    dxf_add_rounded_rect(msp, PD_RPI_RX_X0, PD_CUT_Y0, PD_CUT_RPI_W, PD_CUT_RPI_H, PD_CUT_R, "CUT")

    for hx in (PD_RPI_TX_HX + PD_RPI_RX_HX):
        for hz in PD_RPI_HZ:
            msp.add_circle((hx, pd_z_to_yflat(hz)), RPI_HOLE_DIA / 2.0, dxfattribs={"layer": "CUT"})

    for cx, cz, lx, hz in (pd_vent_slots() + pd_ziptie_slots()):
        dxf_add_slot(msp, cx, pd_z_to_yflat(cz), lx, hz, "CUT")

    msp.add_line((rx_l1, PD_BEND1_Y), (rx_r0, PD_BEND1_Y), dxfattribs={"layer": "BEND_UP"})
    msp.add_line((rx_l1, PD_BEND2_Y), (rx_r0, PD_BEND2_Y), dxfattribs={"layer": "BEND_UP"})

    msp.add_text("BEND 1: 90 DEG UP, R=2.0, K=0.40", height=3.5, dxfattribs={"layer": "ANNOTATIONS"}).set_placement(
        (241.3, PD_BEND1_Y + 2.5), align=TextEntityAlignment.BOTTOM_CENTER
    )
    msp.add_text("BEND 2: 90 DEG UP, R=2.0, K=0.40", height=3.5, dxfattribs={"layer": "ANNOTATIONS"}).set_placement(
        (241.3, PD_BEND2_Y + 2.5), align=TextEntityAlignment.BOTTOM_CENTER
    )
    msp.add_text("SYNERGYHUB PANEL D - 1U DATA DIODE FLAT PATTERN 1:1 | 2.0MM DC01 STEEL | ISO 2768-m",
                 height=4.5, dxfattribs={"layer": "TITLE_BLOCK"}).set_placement((0.0, U1_H + 12.0))
    msp.add_text("2x RPI 5 (57.5x24, M2.5=2.75) | 2x TP-LINK MC210CS (96x28) | 1x2 FIBER SPLITTER (60x45)",
                 height=3.5, dxfattribs={"layer": "ANNOTATIONS"}).set_placement((0.0, U1_H + 5.0))

    out = OUT_DIR / "panel_d_1u_flat_pattern.dxf"
    doc.saveas(str(out))
    print(f"[DXF] Saved {out.name}")


# ==============================================================================
# 8. DIMENSIONED A3 2D ENGINEERING DRAWINGS (SVG -> PDF & PNG)
# ==============================================================================
def svg_dim_h(dwg, g, x0: float, x1: float, y_ref: float, y_line: float, label: str, fs: float = 3.2):
    """Draw clean horizontal CAD dimension with extension lines and ticks."""
    g.add(dwg.line((x0, y_ref), (x0, y_line + (1.5 if y_line > y_ref else -1.5)),
                   stroke="#1d4ed8", stroke_width=0.25))
    g.add(dwg.line((x1, y_ref), (x1, y_line + (1.5 if y_line > y_ref else -1.5)),
                   stroke="#1d4ed8", stroke_width=0.25))
    g.add(dwg.line((x0, y_line), (x1, y_line), stroke="#1d4ed8", stroke_width=0.35))
    for x in (x0, x1):
        g.add(dwg.line((x - 1.0, y_line - 1.0), (x + 1.0, y_line + 1.0), stroke="#1d4ed8", stroke_width=0.4))
    g.add(dwg.text(label, insert=((x0 + x1) / 2.0, y_line - 1.2), text_anchor="middle",
                   font_size=fs, font_family="sans-serif", fill="#1d4ed8", font_weight="bold"))


def svg_dim_v(dwg, g, y0: float, y1: float, x_ref: float, x_line: float, label: str, fs: float = 3.2, text_right: bool = False):
    """Draw clean vertical CAD dimension with extension lines and rotated text."""
    g.add(dwg.line((x_ref, y0), (x_line + (1.5 if x_line > x_ref else -1.5), y0),
                   stroke="#1d4ed8", stroke_width=0.25))
    g.add(dwg.line((x_ref, y1), (x_line + (1.5 if x_line > x_ref else -1.5), y1),
                   stroke="#1d4ed8", stroke_width=0.25))
    g.add(dwg.line((x_line, y0), (x_line, y1), stroke="#1d4ed8", stroke_width=0.35))
    for y in (y0, y1):
        g.add(dwg.line((x_line - 1.0, y - 1.0), (x_line + 1.0, y + 1.0), stroke="#1d4ed8", stroke_width=0.4))
    tx = x_line + (3.2 if text_right else -1.8)
    ty = (y0 + y1) / 2.0
    t = dwg.text(label, insert=(tx, ty), text_anchor="middle",
                 font_size=fs, font_family="sans-serif", fill="#1d4ed8", font_weight="bold",
                 transform=f"rotate(-90 {tx} {ty})")
    g.add(t)


def svg_draw_sheet_frame(dwg, title: str, doc_no: str, rev: str, scale_note: str, notes: list[str]):
    """Create A3 landscape (420 x 297 mm) engineering frame and ISO title block."""
    dwg.add(dwg.rect((0, 0), (420, 297), fill="#ffffff"))
    dwg.add(dwg.rect((8, 8), (404, 281), fill="none", stroke="#111827", stroke_width=0.6))
    dwg.add(dwg.rect((12, 12), (396, 273), fill="none", stroke="#111827", stroke_width=0.3))

    tb = dwg.g(id="title_block")
    tb.add(dwg.rect((258, 245), (150, 40), fill="#f8fafc", stroke="#111827", stroke_width=0.45))
    tb.add(dwg.line((258, 258), (408, 258), stroke="#111827", stroke_width=0.3))
    tb.add(dwg.line((258, 271), (408, 271), stroke="#111827", stroke_width=0.3))
    tb.add(dwg.line((348, 258), (348, 285), stroke="#111827", stroke_width=0.3))
    tb.add(dwg.text("AAMS SynergyHub OT-Rack (Lanberg FF01-6827-12BL)", insert=(261, 250.5),
                    font_size=3.2, font_family="sans-serif", fill="#475569", font_weight="bold"))
    tb.add(dwg.text(title, insert=(261, 255.8), font_size=4.0, font_family="sans-serif",
                    fill="#0f172a", font_weight="bold"))
    tb.add(dwg.text("Material: 2.0 mm DC01 / S235 Steel (Black RAL 9004)", insert=(261, 263.5),
                    font_size=2.8, font_family="sans-serif", fill="#1e293b"))
    tb.add(dwg.text("Bend: R2.0, K=0.40 | Gen. Tol: ISO 2768-m", insert=(261, 268.5),
                    font_size=2.8, font_family="sans-serif", fill="#1e293b"))
    tb.add(dwg.text(f"Doc: {doc_no}", insert=(261, 277.0), font_size=3.0, font_family="sans-serif",
                    fill="#0f172a", font_weight="bold"))
    tb.add(dwg.text(f"Units: mm | {scale_note}", insert=(261, 282.2), font_size=2.8,
                    font_family="sans-serif", fill="#334155"))
    tb.add(dwg.text(f"Rev: {rev}", insert=(352, 265.0), font_size=3.4, font_family="sans-serif",
                    fill="#0f172a", font_weight="bold"))
    tb.add(dwg.text("2026-12-02", insert=(352, 277.0), font_size=3.0, font_family="sans-serif", fill="#334155"))
    tb.add(dwg.text("Sheet 1 / 1", insert=(352, 282.2), font_size=2.8, font_family="sans-serif", fill="#334155"))
    dwg.add(tb)

    nb = dwg.g(id="notes")
    nb.add(dwg.rect((15, 245), (239, 40), fill="#f8fafc", stroke="#111827", stroke_width=0.35))
    nb.add(dwg.text("FABRICATION & ASSEMBLY NOTES:", insert=(18, 250.5), font_size=3.1,
                    font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    for idx, line in enumerate(notes[:6]):
        nb.add(dwg.text(line, insert=(18, 255.8 + idx * 4.8), font_size=2.7,
                        font_family="sans-serif", fill="#1e293b"))
    dwg.add(nb)


def render_svg_to_pdf_png(svg_path: Path):
    pdf_path = svg_path.with_suffix(".pdf")
    png_path = svg_path.with_suffix(".png")
    subprocess.run(["rsvg-convert", "-f", "pdf", "-o", str(pdf_path), str(svg_path)], check=True)
    subprocess.run(["rsvg-convert", "-f", "png", "-d", "200", "-p", "200", "-o", str(png_path), str(svg_path)], check=True)
    print(f"[2D] Exported {svg_path.name}, {pdf_path.name}, {png_path.name}")


def draw_panel_a_2d():
    """Generate dimensioned A3 2D engineering drawing for Panel A (2U)."""
    svg_path = OUT_DIR / "panel_a_2u_drawing.svg"
    dwg = svgwrite.Drawing(str(svg_path), size=("420mm", "297mm"), viewBox="0 0 420 297")
    notes = [
        "1. 1:1 laser-cutting DXF: panel_a_2u_flat_pattern.dxf (CUT / BEND_UP layers).",
        "2. Material: 2.0 mm DC01 steel (or 2.5 mm AlMg3 5052-H32). Deburr all edges.",
        "3. Bends: 2x 90 deg UP, inside R=2.0 mm, K=0.40 (BA=4.40 mm, BD=3.60 mm).",
        "4. Rack mounting: 8x EIA-310-D obround 10.5x7.0 mm slots for M6 cage nuts.",
        "5. 2x RPi 5 stacked at front: 7 mm base M2.5 standoffs + 36 mm stacking standoffs (15 mm airflow gap).",
        "6. Use 7 mm rubber feet/spacers under FG-30G & FS-108F (aligns ports with Y=9.0 mm cutouts).",
    ]
    svg_draw_sheet_frame(dwg, "PANEL A: 2U FORTIGATE 30G + FS-108F + 2x RPI 5", "SYNHUB-CAD-01", "1.2",
                         "Scale 1:2.5 (Views) / 1:3.5 (Flat)", notes)

    s1 = 0.40
    ox, oy = 30.0, 62.0
    def fx(x): return ox + x * s1
    def fy(y): return oy + (U2_H - y) * s1

    g1 = dwg.g(id="front_view")
    g1.add(dwg.text("VIEW A: FRONT ELEVATION (SCALE 1:2.5)", insert=(ox, oy - 16),
                    font_size=3.6, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    g1.add(dwg.rect((fx(0), fy(U2_H)), (PANEL_W * s1, U2_H * s1),
                    fill="#e2e8f0", stroke="#0f172a", stroke_width=0.45))
    for rx in (PA_OPEN_X0, PA_OPEN_X0 + RAIL_OPENING):
        g1.add(dwg.line((fx(rx), fy(U2_H)), (fx(rx), fy(0)),
                        stroke="#94a3b8", stroke_width=0.25, stroke_dasharray="1.5,1.0"))
    for x in (X_HOLE_L, X_HOLE_R):
        for y in U2_SLOT_Y:
            pts = [(fx(px), fy(py)) for px, py in obround_points(x, y, SLOT_L, SLOT_H, 8)]
            g1.add(dwg.polygon(pts, fill="#ffffff", stroke="#0f172a", stroke_width=0.25))
    cutouts = [
        (PA_FG_X0, PA_CUT_Y0, PA_CUT_FG_W, PA_CUT_FG_H, "FortiGate 30G\n142 x 40.5 x 160", "#dc2626"),
        (PA_FS_X0, PA_CUT_Y0, PA_CUT_FS_W, PA_CUT_FS_H, "FortiSwitch 108F\n180 x 30 x 120", "#0284c7"),
        (PA_RPI_X0, PA_CUT_Y0, PA_CUT_RPI_W, PA_CUT_RPI_H, "RPi 5 #1\n56 x 85", "#16a34a"),
        (PA_RPI_X0, PA_CUT_RPI2_Y0, PA_CUT_RPI_W, PA_CUT_RPI_H, "RPi 5 #2\n56 x 85", "#15803d"),
    ]
    for cx0, cy0, cw, ch, label, col in cutouts:
        g1.add(dwg.rect((fx(cx0), fy(cy0 + ch)), (cw * s1, ch * s1),
                        fill="#ffffff", stroke="#0f172a", stroke_width=0.4))
        for li, ln in enumerate(label.split("\n")):
            g1.add(dwg.text(ln, insert=(fx(cx0 + cw / 2.0), fy(cy0 + ch / 2.0) + li * 3.5 - 1.0),
                            text_anchor="middle", font_size=2.6, font_family="sans-serif",
                            fill=col, font_weight="bold"))
    for cx, cy, l, h in pa_faceplate_vent_slots():
        pts = [(fx(px), fy(py)) for px, py in obround_points(cx, cy, l, h, 6)]
        g1.add(dwg.polygon(pts, fill="#ffffff", stroke="#334155", stroke_width=0.25))
    svg_dim_h(dwg, g1, fx(0), fx(PANEL_W), fy(U2_H), oy - 8.0, "482.60 (19\")")
    svg_dim_h(dwg, g1, fx(X_HOLE_L), fx(X_HOLE_R), fy(U2_H), oy - 3.5, "465.10 (M6 CTRS)")
    svg_dim_v(dwg, g1, fy(U2_H), fy(0), fx(0), ox - 6.0, "88.10 (2U)")
    svg_dim_h(dwg, g1, fx(PA_FG_X0), fx(PA_FG_X1), fy(0), fy(0) + 5.0, "143.0")
    svg_dim_h(dwg, g1, fx(PA_FS_X0), fx(PA_FS_X1), fy(0), fy(0) + 5.0, "181.0")
    svg_dim_h(dwg, g1, fx(PA_RPI_X0), fx(PA_RPI_X1), fy(0), fy(0) + 5.0, "57.0")
    svg_dim_h(dwg, g1, fx(PA_FG_X1), fx(PA_FS_X0), fy(0), fy(0) + 10.5, "17.25 gap")
    dwg.add(g1)

    ty0 = 132.0
    def tz(z): return ty0 + z * s1
    g2 = dwg.g(id="top_view")
    g2.add(dwg.text("VIEW B: TOP PLAN VIEW - SUPPORT TRAY (SCALE 1:2.5)", insert=(ox, ty0 - 5),
                    font_size=3.6, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    g2.add(dwg.rect((fx(0), tz(0)), (PANEL_W * s1, SHEET_T * s1), fill="#94a3b8", stroke="#0f172a", stroke_width=0.35))
    g2.add(dwg.rect((fx(PA_TRAY_X0), tz(SHEET_T)), (PA_TRAY_OUT_W * s1, (PA_TRAY_D - SHEET_T) * s1),
                    fill="#f1f5f9", stroke="#0f172a", stroke_width=0.45))
    g2.add(dwg.rect((fx(PA_TRAY_X0), tz(PA_TRAY_D - SHEET_T)), (PA_TRAY_OUT_W * s1, SHEET_T * s1),
                    fill="#94a3b8", stroke="#0f172a", stroke_width=0.35))
    for cx, cz, lx, hz in (pa_vent_slots() + pa_ziptie_slots()):
        pts = [(fx(px), tz(pz)) for px, pz in obround_points(cx, cz, lx, hz, 6)]
        g2.add(dwg.polygon(pts, fill="#ffffff", stroke="#475569", stroke_width=0.2))
    footprints = [
        (PA_FG_X0 + 0.5, 5.0, FG30G_W, FG30G_D, "FortiGate 30G (160 D)", "#dc2626", 145.0),
        (PA_FS_X0 + 0.5, 5.0, FS108F_W, FS108F_D, "FortiSwitch 108F (120 D)", "#0284c7", 112.0),
        (PA_RPI_X0 + 0.5, PA_RPI1_Z0, RPI5_W, RPI5_D, "2x RPi 5 (Stacked)", "#16a34a", 42.0),
    ]
    for dx0, dz0, dw, dd, lbl, col, lbl_dz in footprints:
        g2.add(dwg.rect((fx(dx0), tz(dz0)), (dw * s1, dd * s1), fill="none",
                        stroke=col, stroke_width=0.35, stroke_dasharray="2.0,1.2"))
        g2.add(dwg.text(lbl, insert=(fx(dx0 + dw / 2.0), tz(dz0 + lbl_dz)), text_anchor="middle",
                        font_size=2.5, font_family="sans-serif", fill=col, font_weight="bold"))
    for hz in PA_RPI1_HZ:
        for hx in PA_RPI_HX:
            g2.add(dwg.circle((fx(hx), tz(hz)), (RPI_HOLE_DIA / 2.0) * s1 * 1.4,
                              fill="#16a34a", stroke="#0f172a", stroke_width=0.25))
    svg_dim_h(dwg, g2, fx(PA_TRAY_X0), fx(PA_TRAY_X1), tz(PA_TRAY_D), tz(PA_TRAY_D) + 6.0, "445.00 (TRAY WIDTH)")
    svg_dim_v(dwg, g2, tz(0), tz(PA_TRAY_D), fx(PA_TRAY_X0), ox - 6.0, "185.00 (TRAY DEPTH)")
    dwg.add(g2)

    sx0, sy0 = 248.0, 62.0
    g3 = dwg.g(id="side_section")
    g3.add(dwg.text("SECTION C-C: SIDE PROFILE (1:2.5)", insert=(sx0, sy0 - 16),
                    font_size=3.6, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    prof = [
        (sx0, sy0),
        (sx0 + SHEET_T * s1, sy0),
        (sx0 + SHEET_T * s1, sy0 + (U2_H - SHEET_T) * s1),
        (sx0 + (PA_TRAY_D - SHEET_T) * s1, sy0 + (U2_H - SHEET_T) * s1),
        (sx0 + (PA_TRAY_D - SHEET_T) * s1, sy0 + (U2_H - PA_LIP_H) * s1),
        (sx0 + PA_TRAY_D * s1, sy0 + (U2_H - PA_LIP_H) * s1),
        (sx0 + PA_TRAY_D * s1, sy0 + U2_H * s1),
        (sx0, sy0 + U2_H * s1),
    ]
    g3.add(dwg.polygon(prof, fill="#cbd5e1", stroke="#0f172a", stroke_width=0.45))
    g3.add(dwg.rect((sx0 + 5.0 * s1, sy0 + (U2_H - SHEET_T - 7.0 - FG30G_H) * s1),
                    (FG30G_D * s1, FG30G_H * s1), fill="none", stroke="#dc2626",
                    stroke_width=0.35, stroke_dasharray="2.0,1.0"))
    g3.add(dwg.rect((sx0 + PA_RPI1_Z0 * s1, sy0 + (U2_H - PA_CUT_RPI2_Y0 - RPI5_H) * s1),
                    (RPI5_D * s1, RPI5_H * s1), fill="none", stroke="#16a34a",
                    stroke_width=0.35, stroke_dasharray="1.8,1.0"))
    g3.add(dwg.text("FG-30G (160 D)", insert=(sx0 + 115 * s1, sy0 + (U2_H - 22) * s1),
                    text_anchor="middle", font_size=2.5, font_family="sans-serif", fill="#dc2626"))
    g3.add(dwg.text("RPi #2 (Stacked)", insert=(sx0 + 49 * s1, sy0 + (U2_H - 58) * s1),
                    text_anchor="middle", font_size=2.4, font_family="sans-serif", fill="#16a34a"))
    svg_dim_h(dwg, g3, sx0, sx0 + PA_TRAY_D * s1, sy0 + U2_H * s1, sy0 + U2_H * s1 + 7.0, "185.00")
    svg_dim_v(dwg, g3, sy0 + (U2_H - PA_LIP_H) * s1, sy0 + U2_H * s1,
              sx0 + PA_TRAY_D * s1, sx0 + PA_TRAY_D * s1 + 7.0, "12.0 LIP", text_right=True)
    dwg.add(g3)

    s4 = 0.28
    flx0, fly0 = 248.0, 146.0
    def flx(x): return flx0 + x * s4
    def fly(y): return fly0 + (U2_H - y) * s4
    g4 = dwg.g(id="flat_overview")
    g4.add(dwg.text("FLAT PATTERN OVERVIEW (SCALE 1:3.5) - SEE DXF 1:1", insert=(flx0, fly0 - 15),
                    font_size=3.5, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    rx_l0, rx_l1, rx_r0, rx_r1 = PA_TRAY_X0 - RELIEF_W, PA_TRAY_X0, PA_TRAY_X1, PA_TRAY_X1 + RELIEF_W
    perim = [
        (0, 0), (rx_l0, 0), (rx_l0, RELIEF_D), (rx_l1, RELIEF_D), (rx_l1, PA_LIP_FLAT_END),
        (rx_r0, PA_LIP_FLAT_END), (rx_r0, RELIEF_D), (rx_r1, RELIEF_D), (rx_r1, 0),
        (PANEL_W, 0), (PANEL_W, U2_H), (0, U2_H)
    ]
    g4.add(dwg.polygon([(flx(px), fly(py)) for px, py in perim],
                       fill="#f8fafc", stroke="#0f172a", stroke_width=0.4))
    for by, lbl in [(PA_BEND1_Y, "B1: 90° UP"), (PA_BEND2_Y, "B2: 90° UP")]:
        g4.add(dwg.line((flx(rx_l1), fly(by)), (flx(rx_r0), fly(by)),
                        stroke="#dc2626", stroke_width=0.35, stroke_dasharray="2.0,1.0"))
        g4.add(dwg.text(lbl, insert=(flx(241.3), fly(by) - 1.2), text_anchor="middle",
                        font_size=2.4, font_family="sans-serif", fill="#dc2626", font_weight="bold"))
    svg_dim_v(dwg, g4, fly(U2_H), fly(PA_LIP_FLAT_END), flx(PANEL_W), flx(PANEL_W) + 8.0, "277.90 FLAT", text_right=True)
    dwg.add(g4)

    dwg.save()
    render_svg_to_pdf_png(svg_path)


def draw_panel_b_2d():
    """Generate dimensioned A3 2D engineering drawing for Panel B (4U DIN-rail)."""
    svg_path = OUT_DIR / "panel_b_4u_drawing.svg"
    dwg = svgwrite.Drawing(str(svg_path), size=("420mm", "297mm"), viewBox="0 0 420 297")
    notes = [
        "1. 1:1 laser-cutting DXF: panel_b_4u_din_flat_pattern.dxf (CUT / BEND_UP / BEND_DOWN).",
        "2. Material: 2.0 mm DC01 steel. Deburr all edges. MASK M5 GND pad before powder coat.",
        "3. Bends: 4x 90 deg, R=2.0 mm, K=0.40 (BA=4.40 mm, BD=3.60 mm). Total flat width: 732.19 mm.",
        "4. DIN rail: EN 60715 TH35-7.5 (420 mm length) mounted with M5 bolts @ 25 mm pitch.",
        "5. Thermal: PLANET IGS-5225-8T2S2X MUST stay vertical for chimney convection. Leave 1U vented",
        "   space above/below in rack. Verify v1-v3 (76.8 W) vs v4 (86 W) width; open front fits both.",
    ]
    svg_draw_sheet_frame(dwg, "PANEL B: 4U RECESSED DIN-RAIL (PLANET + PSU + NTP001)", "SYNHUB-CAD-02", "1.1",
                         "Scale 1:2.8 (Views) / 1:5 (Flat)", notes)

    s1 = 0.36
    ox, oy = 28.0, 44.0
    def fx(x): return ox + x * s1
    def fy(y): return oy + (U4_H - y) * s1

    g1 = dwg.g(id="front_view")
    g1.add(dwg.text("VIEW A: FRONT ELEVATION (SCALE 1:2.8)", insert=(ox, oy - 14),
                    font_size=3.6, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    g1.add(dwg.rect((fx(PB_CHEEK_OUT_X), fy(U4_H)), (PB_BACK_OUT_W * s1, U4_H * s1),
                    fill="#f1f5f9", stroke="#0f172a", stroke_width=0.4))
    g1.add(dwg.rect((fx(0), fy(U4_H)), (PB_CHEEK_OUT_X * s1, U4_H * s1),
                    fill="#cbd5e1", stroke="#0f172a", stroke_width=0.45))
    g1.add(dwg.rect((fx(PANEL_W - PB_CHEEK_OUT_X), fy(U4_H)), (PB_CHEEK_OUT_X * s1, U4_H * s1),
                    fill="#cbd5e1", stroke="#0f172a", stroke_width=0.45))
    for x in (X_HOLE_L, X_HOLE_R):
        for y in U4_SLOT_Y:
            pts = [(fx(px), fy(py)) for px, py in obround_points(x, y, SLOT_L, SLOT_H, 8)]
            g1.add(dwg.polygon(pts, fill="#ffffff", stroke="#0f172a", stroke_width=0.25))
    for cx, cy, lx, hy in pb_back_vent_slots_3d():
        pts = [(fx(px), fy(py)) for px, py in obround_points(cx, cy, lx, hy, 6)]
        g1.add(dwg.polygon(pts, fill="#ffffff", stroke="#64748b", stroke_width=0.25))
    for x0, y0, w, h, r in pb_cable_pass_3d():
        pts = [(fx(px), fy(py)) for px, py in rounded_rect_points(x0, y0, w, h, r, 5)]
        g1.add(dwg.polygon(pts, fill="#ffffff", stroke="#475569", stroke_width=0.3))
    din_x0 = (PANEL_W - DIN_RAIL_LEN) / 2.0
    g1.add(dwg.rect((fx(din_x0), fy(DIN_Y + 17.5)), (DIN_RAIL_LEN * s1, 35.0 * s1),
                    fill="#e2e8f0", stroke="#334155", stroke_width=0.35))
    for hx in pb_din_holes_x3d():
        g1.add(dwg.circle((fx(hx), fy(DIN_Y)), (DIN_HOLE_DIA / 2.0) * s1 * 1.4,
                          fill="#ffffff", stroke="#0f172a", stroke_width=0.25))
    gear = [
        (38.0, (U4_H - PLANET_H) / 2.0, PLANET_W_V4, PLANET_H, "PLANET IGS-5225\n76.8-86 x 152", "#dc2626", 125.0),
        (165.0, (U4_H - 125.0) / 2.0, 55.0, 125.0, "Beckhoff\n24V PSU", "#d97706", 104.0),
        (250.0, (U4_H - 105.0) / 2.0, 85.0, 105.0, "Teltonika\nNTP001", "#0284c7", 86.0),
    ]
    for gx0, gy0, gw, gh, glbl, col, lbl_y in gear:
        g1.add(dwg.rect((fx(gx0), fy(gy0 + gh)), (gw * s1, gh * s1), fill="none",
                        stroke=col, stroke_width=0.45, stroke_dasharray="2.5,1.2"))
        for li, ln in enumerate(glbl.split("\n")):
            g1.add(dwg.text(ln, insert=(fx(gx0 + gw / 2.0), fy(gy0 + lbl_y) + li * 3.8),
                            text_anchor="middle", font_size=2.5, font_family="sans-serif",
                            fill=col, font_weight="bold"))
    g1.add(dwg.circle((fx(PB_GND_X3D), fy(PB_GND_Y)), 1.6, fill="#facc15", stroke="#0f172a", stroke_width=0.3))
    g1.add(dwg.text("GND M5", insert=(fx(PB_GND_X3D), fy(PB_GND_Y + 9.0)), text_anchor="middle",
                    font_size=2.4, font_family="sans-serif", fill="#854d0e", font_weight="bold"))

    svg_dim_h(dwg, g1, fx(0), fx(PANEL_W), fy(U4_H), oy - 8.5, "482.60 (19\")")
    svg_dim_h(dwg, g1, fx(PB_CHEEK_OUT_X), fx(PANEL_W - PB_CHEEK_OUT_X), fy(U4_H), oy - 3.8, "436.60 (CHANNEL)")
    svg_dim_v(dwg, g1, fy(U4_H), fy(0), fx(0), ox - 6.5, "177.00 (4U)")
    svg_dim_h(dwg, g1, fx(din_x0), fx(din_x0 + DIN_RAIL_LEN), fy(0), fy(0) + 5.5, "420.00 (EN 60715 TH35-7.5)")
    dwg.add(g1)

    ty0 = 128.0
    def tz(z): return ty0 + z * s1
    g2 = dwg.g(id="top_view")
    g2.add(dwg.text("VIEW B: TOP PLAN SECTION (SCALE 1:2.8) - 130MM RECESS DEPTH", insert=(ox, ty0 - 5),
                    font_size=3.6, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    u_poly = [
        (0, 0), (PB_CHEEK_IN_X, 0), (PB_CHEEK_IN_X, PB_RECESS_D - SHEET_T),
        (PANEL_W - PB_CHEEK_IN_X, PB_RECESS_D - SHEET_T), (PANEL_W - PB_CHEEK_IN_X, 0),
        (PANEL_W, 0), (PANEL_W, SHEET_T), (PANEL_W - PB_CHEEK_OUT_X, SHEET_T),
        (PANEL_W - PB_CHEEK_OUT_X, PB_RECESS_D), (PB_CHEEK_OUT_X, PB_RECESS_D),
        (PB_CHEEK_OUT_X, SHEET_T), (0, SHEET_T)
    ]
    g2.add(dwg.polygon([(fx(px), tz(pz)) for px, pz in u_poly],
                       fill="#cbd5e1", stroke="#0f172a", stroke_width=0.45))
    g2.add(dwg.rect((fx(din_x0), tz(PB_RECESS_D - SHEET_T - 7.5)), (DIN_RAIL_LEN * s1, 7.5 * s1),
                    fill="#94a3b8", stroke="#0f172a", stroke_width=0.3))
    planet_front_z = PB_RECESS_D - SHEET_T - 7.5 - PLANET_D
    g2.add(dwg.rect((fx(38.0), tz(planet_front_z)), (PLANET_W_V4 * s1, PLANET_D * s1),
                    fill="none", stroke="#dc2626", stroke_width=0.4, stroke_dasharray="2.5,1.2"))
    g2.add(dwg.text("PLANET 107.3 D", insert=(fx(38.0 + PLANET_W_V4 / 2.0), tz(planet_front_z + PLANET_D / 2.0)),
                    text_anchor="middle", font_size=2.4, font_family="sans-serif", fill="#dc2626", font_weight="bold"))
    g2.add(dwg.line((fx(0), tz(0)), (fx(PANEL_W), tz(0)), stroke="#64748b", stroke_width=0.25, stroke_dasharray="2,1"))
    svg_dim_v(dwg, g2, tz(0), tz(PB_RECESS_D), fx(0), ox - 6.5, "130.0 RECESS")
    dwg.add(g2)

    s3 = 0.22
    flx0, fly0 = 232.0, 62.0
    def flx(x): return flx0 + x * s3
    def fly(y): return fly0 + (U4_H - y) * s3
    g3 = dwg.g(id="flat_overview")
    g3.add(dwg.text("FLAT PATTERN OVERVIEW (SCALE 1:4.5) - SEE DXF 1:1", insert=(flx0, fly0 - 16),
                    font_size=3.5, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    g3.add(dwg.rect((flx(0), fly(U4_H)), (PB_TOTAL_FLAT_W * s3, U4_H * s3),
                    fill="#f8fafc", stroke="#0f172a", stroke_width=0.4))
    for bx, col, lbl in [
        (PB_BEND1_X, "#2563eb", "B1 DN"),
        (PB_BEND2_X, "#dc2626", "B2 UP"),
        (PB_BEND3_X, "#dc2626", "B3 UP"),
        (PB_BEND4_X, "#2563eb", "B4 DN"),
    ]:
        g3.add(dwg.line((flx(bx), fly(U4_H)), (flx(bx), fly(0)),
                        stroke=col, stroke_width=0.35, stroke_dasharray="2.0,1.0"))
        g3.add(dwg.text(lbl, insert=(flx(bx), fly(U4_H) - 1.5), text_anchor="middle",
                        font_size=2.3, font_family="sans-serif", fill=col, font_weight="bold"))
    for x3d in pb_din_holes_x3d():
        g3.add(dwg.circle((flx(pb_x3d_to_xflat(x3d)), fly(DIN_Y)), 0.7, fill="#0f172a"))
    svg_dim_h(dwg, g3, flx(0), flx(PB_TOTAL_FLAT_W), fly(U4_H), fly(U4_H) - 9.5, "732.19 TOTAL FLAT WIDTH")
    svg_dim_h(dwg, g3, flx(PB_BEND2_X), flx(PB_BEND3_X), fly(0), fly(0) + 5.5, "433.00 (B2-B3)")
    dwg.add(g3)

    g4 = dwg.g(id="bend_table")
    tx, ty = 232.0, 126.0
    g4.add(dwg.rect((tx, ty), (160, 52), fill="#f8fafc", stroke="#111827", stroke_width=0.35))
    g4.add(dwg.text("BEND & HOLE SCHEDULE (2.0 MM DC01 STEEL, R=2.0, K=0.40)",
                    insert=(tx + 3, ty + 6), font_size=3.0, font_family="sans-serif",
                    fill="#0f172a", font_weight="bold"))
    rows = [
        f"B1 (X={PB_BEND1_X:.2f} mm): 90 deg DOWN | Left ear -> 130 mm left cheek",
        f"B2 (X={PB_BEND2_X:.2f} mm): 90 deg UP  | Left cheek -> 436.6 mm backplate",
        f"B3 (X={PB_BEND3_X:.2f} mm): 90 deg UP  | Backplate -> 130 mm right cheek",
        f"B4 (X={PB_BEND4_X:.2f} mm): 90 deg DOWN | Right cheek -> Right ear",
        "Rack ears: 16x M6 obround 10.5x7.0 mm (7.0 mm clear of B1/B4 tangents)",
        "DIN rail: 17x dia 5.5 mm (M5) @ 25.0 mm pitch along Y=88.50 mm",
        "Clearance: 130 mm recess - 7.5 mm rail - 107.3 mm switch = 15.2 mm front margin",
    ]
    for i, rtxt in enumerate(rows):
        g4.add(dwg.text(rtxt, insert=(tx + 3, ty + 13 + i * 5.4), font_size=2.6,
                        font_family="sans-serif", fill="#1e293b"))
    dwg.add(g4)

    dwg.save()
    render_svg_to_pdf_png(svg_path)


def draw_panel_c_2d():
    """Generate dimensioned A3 2D engineering drawing for Panel C (1U UCG-Fiber)."""
    svg_path = OUT_DIR / "panel_c_1u_drawing.svg"
    dwg = svgwrite.Drawing(str(svg_path), size=("420mm", "297mm"), viewBox="0 0 420 297")
    notes = [
        "1. 1:1 laser-cutting DXF: panel_c_1u_flat_pattern.dxf (CUT / BEND_UP layers).",
        "2. Material: 2.0 mm DC01 steel (or 2.5 mm AlMg3 5052-H32). Deburr all edges.",
        "3. Bends: 2x 90 deg UP, inside R=2.0 mm, K=0.40 (BA=4.40 mm, BD=3.60 mm). Flat len: 193.45 mm.",
        "4. Rack mounting: 4x EIA-310-D obround 10.5x7.0 mm slots (Y=5.95 & 37.70 mm) for M6 cage nuts.",
        "5. Use 6 mm rubber feet/spacers under UCG-Fiber (centers 30 mm body inside Y=7.5..38.5 window).",
        "6. Cutout Y=7.50 mm is 5.70 mm from Bend 1 CL (R2.5 corners) - confirm minimum bend clearance with shop.",
    ]
    svg_draw_sheet_frame(dwg, "PANEL C: 1U UNIFI CLOUD GATEWAY FIBER (UCG-FIBER)", "SYNHUB-CAD-03", "1.0",
                         "Scale 1:2.5 (Views) / 1:3.0 (Flat)", notes)

    s1 = 0.40
    ox, oy = 30.0, 56.0
    def fx(x): return ox + x * s1
    def fy(y): return oy + (U1_H - y) * s1

    g1 = dwg.g(id="front_view")
    g1.add(dwg.text("VIEW A: FRONT ELEVATION (SCALE 1:2.5)", insert=(ox, oy - 16),
                    font_size=3.6, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    g1.add(dwg.rect((fx(0), fy(U1_H)), (PANEL_W * s1, U1_H * s1),
                    fill="#e2e8f0", stroke="#0f172a", stroke_width=0.45))
    for rx in (PA_OPEN_X0, PA_OPEN_X0 + RAIL_OPENING):
        g1.add(dwg.line((fx(rx), fy(U1_H)), (fx(rx), fy(0)),
                        stroke="#94a3b8", stroke_width=0.25, stroke_dasharray="1.5,1.0"))
    for x in (X_HOLE_L, X_HOLE_R):
        for y in U1_SLOT_Y:
            pts = [(fx(px), fy(py)) for px, py in obround_points(x, y, SLOT_L, SLOT_H, 8)]
            g1.add(dwg.polygon(pts, fill="#ffffff", stroke="#0f172a", stroke_width=0.25))
    cpts = [(fx(px), fy(py)) for px, py in rounded_rect_points(PC_CUT_X0, PC_CUT_Y0, PC_CUT_W, PC_CUT_H, PC_CUT_R, 5)]
    g1.add(dwg.polygon(cpts, fill="#ffffff", stroke="#0f172a", stroke_width=0.4))
    g1.add(dwg.text("UniFi UCG-Fiber (212.8 x 30.0 x 127.6)", insert=(fx(241.3), fy(22.0)),
                    text_anchor="middle", font_size=2.7, font_family="sans-serif",
                    fill="#0284c7", font_weight="bold"))
    for cx, cy, l, h in pc_faceplate_vent_slots():
        pts = [(fx(px), fy(py)) for px, py in obround_points(cx, cy, l, h, 6)]
        g1.add(dwg.polygon(pts, fill="#ffffff", stroke="#334155", stroke_width=0.25))
    svg_dim_h(dwg, g1, fx(0), fx(PANEL_W), fy(U1_H), oy - 8.5, "482.60 (19\")")
    svg_dim_h(dwg, g1, fx(X_HOLE_L), fx(X_HOLE_R), fy(U1_H), oy - 3.8, "465.10 (M6 CTRS)")
    svg_dim_v(dwg, g1, fy(U1_H), fy(0), fx(0), ox - 6.0, "43.65 (1U)")
    svg_dim_h(dwg, g1, fx(PC_CUT_X0), fx(PC_CUT_X1), fy(0), fy(0) + 5.5, "214.50 (R2.5)")
    dwg.add(g1)

    ty0 = 112.0
    def tz(z): return ty0 + z * s1
    g2 = dwg.g(id="top_view")
    g2.add(dwg.text("VIEW B: TOP PLAN VIEW - SUPPORT TRAY (SCALE 1:2.5)", insert=(ox, ty0 - 5),
                    font_size=3.6, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    g2.add(dwg.rect((fx(0), tz(0)), (PANEL_W * s1, SHEET_T * s1), fill="#94a3b8", stroke="#0f172a", stroke_width=0.35))
    g2.add(dwg.rect((fx(PC_TRAY_X0), tz(SHEET_T)), (PC_TRAY_OUT_W * s1, (PC_TRAY_D - SHEET_T) * s1),
                    fill="#f1f5f9", stroke="#0f172a", stroke_width=0.45))
    g2.add(dwg.rect((fx(PC_TRAY_X0), tz(PC_TRAY_D - SHEET_T)), (PC_TRAY_OUT_W * s1, SHEET_T * s1),
                    fill="#94a3b8", stroke="#0f172a", stroke_width=0.35))
    for cx, cz, lx, hz in (pc_vent_slots() + pc_ziptie_slots()):
        pts = [(fx(px), tz(pz)) for px, pz in obround_points(cx, cz, lx, hz, 6)]
        g2.add(dwg.polygon(pts, fill="#ffffff", stroke="#475569", stroke_width=0.2))
    ucg_x0 = (PANEL_W - UCG_W) / 2.0
    g2.add(dwg.rect((fx(ucg_x0), tz(2.0)), (UCG_W * s1, UCG_D * s1), fill="none",
                    stroke="#0284c7", stroke_width=0.4, stroke_dasharray="2.5,1.2"))
    g2.add(dwg.text("UniFi UCG-Fiber (127.6 D)", insert=(fx(241.3), tz(118.0)), text_anchor="middle",
                    font_size=2.6, font_family="sans-serif", fill="#0284c7", font_weight="bold"))
    svg_dim_h(dwg, g2, fx(PC_TRAY_X0), fx(PC_TRAY_X1), tz(PC_TRAY_D), tz(PC_TRAY_D) + 6.0, "445.00 (TRAY WIDTH)")
    svg_dim_v(dwg, g2, tz(0), tz(PC_TRAY_D), fx(PC_TRAY_X0), ox - 6.0, "145.00 (TRAY DEPTH)")
    dwg.add(g2)

    sx0, sy0 = 248.0, 56.0
    g3 = dwg.g(id="side_section")
    g3.add(dwg.text("SECTION C-C: SIDE PROFILE (1:2.5)", insert=(sx0, sy0 - 16),
                    font_size=3.6, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    prof = [
        (sx0, sy0),
        (sx0 + SHEET_T * s1, sy0),
        (sx0 + SHEET_T * s1, sy0 + (U1_H - SHEET_T) * s1),
        (sx0 + (PC_TRAY_D - SHEET_T) * s1, sy0 + (U1_H - SHEET_T) * s1),
        (sx0 + (PC_TRAY_D - SHEET_T) * s1, sy0 + (U1_H - PC_LIP_H) * s1),
        (sx0 + PC_TRAY_D * s1, sy0 + (U1_H - PC_LIP_H) * s1),
        (sx0 + PC_TRAY_D * s1, sy0 + U1_H * s1),
        (sx0, sy0 + U1_H * s1),
    ]
    g3.add(dwg.polygon(prof, fill="#cbd5e1", stroke="#0f172a", stroke_width=0.45))
    g3.add(dwg.rect((sx0 + 2.0 * s1, sy0 + (U1_H - SHEET_T - 6.0 - UCG_H) * s1),
                    (UCG_D * s1, UCG_H * s1), fill="none", stroke="#0284c7",
                    stroke_width=0.35, stroke_dasharray="2.0,1.0"))
    g3.add(dwg.text("UCG-Fiber (127.6 D)", insert=(sx0 + 68 * s1, sy0 + (U1_H - 22) * s1),
                    text_anchor="middle", font_size=2.6, font_family="sans-serif", fill="#0284c7"))
    svg_dim_h(dwg, g3, sx0, sx0 + PC_TRAY_D * s1, sy0 + U1_H * s1, sy0 + U1_H * s1 + 7.0, "145.00")
    svg_dim_v(dwg, g3, sy0 + (U1_H - PC_LIP_H) * s1, sy0 + U1_H * s1,
              sx0 + PC_TRAY_D * s1, sx0 + PC_TRAY_D * s1 + 7.0, "12.0 LIP", text_right=True)
    dwg.add(g3)

    s4 = 0.28
    flx0, fly0 = 248.0, 124.0
    def flx(x): return flx0 + x * s4
    def fly(y): return fly0 + (U1_H - y) * s4
    g4 = dwg.g(id="flat_overview")
    g4.add(dwg.text("FLAT PATTERN OVERVIEW (SCALE 1:3.5) - SEE DXF 1:1", insert=(flx0, fly0 - 15),
                    font_size=3.5, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    rx_l0, rx_l1, rx_r0, rx_r1 = PC_TRAY_X0 - RELIEF_W, PC_TRAY_X0, PC_TRAY_X1, PC_TRAY_X1 + RELIEF_W
    perim = [
        (0, 0), (rx_l0, 0), (rx_l0, RELIEF_D), (rx_l1, RELIEF_D), (rx_l1, PC_LIP_FLAT_END),
        (rx_r0, PC_LIP_FLAT_END), (rx_r0, RELIEF_D), (rx_r1, RELIEF_D), (rx_r1, 0),
        (PANEL_W, 0), (PANEL_W, U1_H), (0, U1_H)
    ]
    g4.add(dwg.polygon([(flx(px), fly(py)) for px, py in perim],
                       fill="#f8fafc", stroke="#0f172a", stroke_width=0.4))
    for by, lbl in [(PC_BEND1_Y, "B1: 90° UP"), (PC_BEND2_Y, "B2: 90° UP")]:
        g4.add(dwg.line((flx(rx_l1), fly(by)), (flx(rx_r0), fly(by)),
                        stroke="#dc2626", stroke_width=0.35, stroke_dasharray="2.0,1.0"))
        g4.add(dwg.text(lbl, insert=(flx(241.3), fly(by) - 1.2), text_anchor="middle",
                        font_size=2.4, font_family="sans-serif", fill="#dc2626", font_weight="bold"))
    svg_dim_v(dwg, g4, fly(U1_H), fly(PC_LIP_FLAT_END), flx(PANEL_W), flx(PANEL_W) + 8.0, "193.45 FLAT", text_right=True)
    dwg.add(g4)

    dwg.save()
    render_svg_to_pdf_png(svg_path)


def draw_panel_d_2d():
    """Generate dimensioned A3 2D engineering drawing for Panel D (1U Data Diode)."""
    svg_path = OUT_DIR / "panel_d_1u_drawing.svg"
    dwg = svgwrite.Drawing(str(svg_path), size=("420mm", "297mm"), viewBox="0 0 420 297")
    notes = [
        "1. 1:1 laser-cutting DXF: panel_d_1u_flat_pattern.dxf (CUT / BEND_UP layers).",
        "2. Material: 2.0 mm DC01 steel (or 2.5 mm AlMg3 5052-H32). Deburr all edges.",
        "3. Bends: 2x 90 deg UP, inside R=2.0 mm, K=0.40 (BA=4.40 mm, BD=3.60 mm). Flat len: 193.45 mm.",
        "4. Rack mounting: 4x EIA-310-D obround 10.5x7.0 mm slots (Y=5.95 & 37.70 mm) for M6 cage nuts.",
        "5. 2x RPi 5 (TX left, RX right): 4x dia 2.75 mm M2.5 holes each (58x49 mm) + 7 mm standoffs.",
        "6. 2x MC210CS on 7 mm feet + flanking zip-tie slots; 1x2 PLC fiber splitter secured at rear center.",
    ]
    svg_draw_sheet_frame(dwg, "PANEL D: 1U DATA DIODE (2x RPI 5 + 2x MC210CS + SPLITTER)", "SYNHUB-CAD-04", "1.0",
                         "Scale 1:2.5 (Views) / 1:3.5 (Flat)", notes)

    s1 = 0.40
    ox, oy = 30.0, 56.0
    def fx(x): return ox + x * s1
    def fy(y): return oy + (U1_H - y) * s1

    g1 = dwg.g(id="front_view")
    g1.add(dwg.text("VIEW A: FRONT ELEVATION (SCALE 1:2.5)", insert=(ox, oy - 16),
                    font_size=3.6, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    g1.add(dwg.rect((fx(0), fy(U1_H)), (PANEL_W * s1, U1_H * s1),
                    fill="#e2e8f0", stroke="#0f172a", stroke_width=0.45))
    for rx in (PA_OPEN_X0, PA_OPEN_X0 + RAIL_OPENING):
        g1.add(dwg.line((fx(rx), fy(U1_H)), (fx(rx), fy(0)),
                        stroke="#94a3b8", stroke_width=0.25, stroke_dasharray="1.5,1.0"))
    for x in (X_HOLE_L, X_HOLE_R):
        for y in U1_SLOT_Y:
            pts = [(fx(px), fy(py)) for px, py in obround_points(x, y, SLOT_L, SLOT_H, 8)]
            g1.add(dwg.polygon(pts, fill="#ffffff", stroke="#0f172a", stroke_width=0.25))

    cut_defs = [
        (PD_RPI_TX_X0, PD_CUT_Y0, PD_CUT_RPI_W, PD_CUT_RPI_H, "RPi 5 TX\n(57.5x24)", "#16a34a"),
        (PD_MC_A_X0, PD_CUT_Y0, PD_CUT_MC_W, PD_CUT_MC_H, "MC210CS A\n(96x28)", "#2563eb"),
        (PD_MC_B_X0, PD_CUT_Y0, PD_CUT_MC_W, PD_CUT_MC_H, "MC210CS B\n(96x28)", "#0284c7"),
        (PD_RPI_RX_X0, PD_CUT_Y0, PD_CUT_RPI_W, PD_CUT_RPI_H, "RPi 5 RX\n(57.5x24)", "#16a34a"),
    ]
    for cx0, cy0, cw, ch, lbl, col in cut_defs:
        cpts = [(fx(px), fy(py)) for px, py in rounded_rect_points(cx0, cy0, cw, ch, PD_CUT_R, 4)]
        g1.add(dwg.polygon(cpts, fill="#ffffff", stroke="#0f172a", stroke_width=0.38))
        lines = lbl.split("\n")
        for li, ln in enumerate(lines):
            g1.add(dwg.text(ln, insert=(fx(cx0 + cw / 2.0), fy(cy0 + ch / 2.0) + li * 3.1 - 0.8),
                            text_anchor="middle", font_size=2.3, font_family="sans-serif",
                            fill=col, font_weight="bold"))

    svg_dim_h(dwg, g1, fx(0), fx(PANEL_W), fy(U1_H), oy - 8.5, "482.60 (19\")")
    svg_dim_h(dwg, g1, fx(X_HOLE_L), fx(X_HOLE_R), fy(U1_H), oy - 3.8, "465.10 (M6 CTRS)")
    svg_dim_v(dwg, g1, fy(U1_H), fy(0), fx(0), ox - 6.0, "43.65 (1U)")
    svg_dim_h(dwg, g1, fx(PD_MC_A_X0), fx(PD_MC_A_X1), fy(0), fy(0) + 5.5, "96.00 (MC210CS)")
    svg_dim_h(dwg, g1, fx(PD_RPI_TX_X0), fx(PD_RPI_TX_X1), fy(0), fy(0) + 5.5, "57.50 (RPi)")
    dwg.add(g1)

    ty0 = 112.0
    def tz(z): return ty0 + z * s1
    g2 = dwg.g(id="top_view")
    g2.add(dwg.text("VIEW B: TOP PLAN VIEW - DATA DIODE TRAY (SCALE 1:2.5)", insert=(ox, ty0 - 5),
                    font_size=3.6, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    g2.add(dwg.rect((fx(0), tz(0)), (PANEL_W * s1, SHEET_T * s1), fill="#94a3b8", stroke="#0f172a", stroke_width=0.35))
    g2.add(dwg.rect((fx(PD_TRAY_X0), tz(SHEET_T)), (PD_TRAY_OUT_W * s1, (PD_TRAY_D - SHEET_T) * s1),
                    fill="#f1f5f9", stroke="#0f172a", stroke_width=0.45))
    g2.add(dwg.rect((fx(PD_TRAY_X0), tz(PD_TRAY_D - SHEET_T)), (PD_TRAY_OUT_W * s1, SHEET_T * s1),
                    fill="#94a3b8", stroke="#0f172a", stroke_width=0.35))

    for cx, cz, lx, hz in (pd_vent_slots() + pd_ziptie_slots()):
        pts = [(fx(px), tz(pz)) for px, pz in obround_points(cx, cz, lx, hz, 6)]
        g2.add(dwg.polygon(pts, fill="#ffffff", stroke="#475569", stroke_width=0.2))

    # M2.5 mounting holes for both RPis
    for hx in (PD_RPI_TX_HX + PD_RPI_RX_HX):
        for hz in PD_RPI_HZ:
            g2.add(dwg.circle((fx(hx), tz(hz)), (RPI_HOLE_DIA / 2.0) * s1 * 1.3, fill="#dc2626", stroke="#0f172a", stroke_width=0.15))

    # Device outlines (dashed) on tray
    foot_defs = [
        (PD_RPI_TX_X0 + 0.75, PD_RPI_Z0, RPI5_W, RPI5_D, "RPi 5 TX", "#16a34a"),
        (PD_MC_A_X0 + 0.75, 5.0, MC210_W, MC210_D, "MC210CS A", "#2563eb"),
        (PD_MC_B_X0 + 0.75, 5.0, MC210_W, MC210_D, "MC210CS B", "#0284c7"),
        (PD_RPI_RX_X0 + 0.75, PD_RPI_Z0, RPI5_W, RPI5_D, "RPi 5 RX", "#16a34a"),
        (PANEL_W / 2.0 - SPLITTER_W / 2.0, 86.0, SPLITTER_W, SPLITTER_D, "1x2 Splitter", "#b45309"),
    ]
    for dx0, dz0, dw, dd, dname, dcol in foot_defs:
        g2.add(dwg.rect((fx(dx0), tz(dz0)), (dw * s1, dd * s1), fill="none",
                        stroke=dcol, stroke_width=0.4, stroke_dasharray="2.2,1.1"))
        g2.add(dwg.text(dname, insert=(fx(dx0 + dw / 2.0), tz(dz0 + dd / 2.0) + 1.0), text_anchor="middle",
                        font_size=2.3, font_family="sans-serif", fill=dcol, font_weight="bold"))

    svg_dim_h(dwg, g2, fx(PD_TRAY_X0), fx(PD_TRAY_X1), tz(PD_TRAY_D), tz(PD_TRAY_D) + 6.0, "445.00 (TRAY WIDTH)")
    svg_dim_v(dwg, g2, tz(0), tz(PD_TRAY_D), fx(PD_TRAY_X0), ox - 6.0, "145.00 (TRAY DEPTH)")
    dwg.add(g2)

    sx0, sy0 = 248.0, 56.0
    g3 = dwg.g(id="side_section")
    g3.add(dwg.text("SECTION C-C: SIDE PROFILE (1:2.5)", insert=(sx0, sy0 - 16),
                    font_size=3.6, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    prof = [
        (sx0, sy0),
        (sx0 + SHEET_T * s1, sy0),
        (sx0 + SHEET_T * s1, sy0 + (U1_H - SHEET_T) * s1),
        (sx0 + (PD_TRAY_D - SHEET_T) * s1, sy0 + (U1_H - SHEET_T) * s1),
        (sx0 + (PD_TRAY_D - SHEET_T) * s1, sy0 + (U1_H - PD_LIP_H) * s1),
        (sx0 + PD_TRAY_D * s1, sy0 + (U1_H - PD_LIP_H) * s1),
        (sx0 + PD_TRAY_D * s1, sy0 + U1_H * s1),
        (sx0, sy0 + U1_H * s1),
    ]
    g3.add(dwg.polygon(prof, fill="#cbd5e1", stroke="#0f172a", stroke_width=0.45))
    g3.add(dwg.rect((sx0 + 5.0 * s1, sy0 + (U1_H - SHEET_T - 7.0 - MC210_H) * s1),
                    (MC210_D * s1, MC210_H * s1), fill="none", stroke="#2563eb",
                    stroke_width=0.35, stroke_dasharray="2.0,1.0"))
    g3.add(dwg.rect((sx0 + 86.0 * s1, sy0 + (U1_H - SHEET_T - 1.0 - SPLITTER_H) * s1),
                    (SPLITTER_D * s1, SPLITTER_H * s1), fill="none", stroke="#b45309",
                    stroke_width=0.35, stroke_dasharray="2.0,1.0"))
    g3.add(dwg.text("MC210CS (73 D)", insert=(sx0 + 42 * s1, sy0 + (U1_H - 22) * s1),
                    text_anchor="middle", font_size=2.4, font_family="sans-serif", fill="#2563eb"))
    g3.add(dwg.text("Splitter", insert=(sx0 + 108 * s1, sy0 + (U1_H - 22) * s1),
                    text_anchor="middle", font_size=2.3, font_family="sans-serif", fill="#b45309"))
    svg_dim_h(dwg, g3, sx0, sx0 + PD_TRAY_D * s1, sy0 + U1_H * s1, sy0 + U1_H * s1 + 7.0, "145.00")
    svg_dim_v(dwg, g3, sy0 + (U1_H - PD_LIP_H) * s1, sy0 + U1_H * s1,
              sx0 + PD_TRAY_D * s1, sx0 + PD_TRAY_D * s1 + 7.0, "12.0 LIP", text_right=True)
    dwg.add(g3)

    s4 = 0.28
    flx0, fly0 = 248.0, 124.0
    def flx(x): return flx0 + x * s4
    def fly(y): return fly0 + (U1_H - y) * s4
    g4 = dwg.g(id="flat_overview")
    g4.add(dwg.text("FLAT PATTERN OVERVIEW (SCALE 1:3.5) - SEE DXF 1:1", insert=(flx0, fly0 - 15),
                    font_size=3.5, font_family="sans-serif", fill="#0f172a", font_weight="bold"))
    rx_l0, rx_l1, rx_r0, rx_r1 = PD_TRAY_X0 - RELIEF_W, PD_TRAY_X0, PD_TRAY_X1, PD_TRAY_X1 + RELIEF_W
    perim = [
        (0, 0), (rx_l0, 0), (rx_l0, RELIEF_D), (rx_l1, RELIEF_D), (rx_l1, PD_LIP_FLAT_END),
        (rx_r0, PD_LIP_FLAT_END), (rx_r0, RELIEF_D), (rx_r1, RELIEF_D), (rx_r1, 0),
        (PANEL_W, 0), (PANEL_W, U1_H), (0, U1_H)
    ]
    g4.add(dwg.polygon([(flx(px), fly(py)) for px, py in perim],
                       fill="#f8fafc", stroke="#0f172a", stroke_width=0.4))
    for by, lbl in [(PD_BEND1_Y, "B1: 90° UP"), (PD_BEND2_Y, "B2: 90° UP")]:
        g4.add(dwg.line((flx(rx_l1), fly(by)), (flx(rx_r0), fly(by)),
                        stroke="#dc2626", stroke_width=0.35, stroke_dasharray="2.0,1.0"))
        g4.add(dwg.text(lbl, insert=(flx(241.3), fly(by) - 1.2), text_anchor="middle",
                        font_size=2.4, font_family="sans-serif", fill="#dc2626", font_weight="bold"))
    svg_dim_v(dwg, g4, fly(U1_H), fly(PD_LIP_FLAT_END), flx(PANEL_W), flx(PANEL_W) + 8.0, "193.45 FLAT", text_right=True)
    dwg.add(g4)

    dwg.save()
    render_svg_to_pdf_png(svg_path)


def main():
    os.chdir(OUT_DIR)
    print("=== SynergyHub Rack CAD Generator ===")
    solid_a = build_panel_a_3d()
    export_freecad(solid_a, "panel_a_2u_fortinet_rpi")

    solid_b = build_panel_b_3d()
    export_freecad(solid_b, "panel_b_4u_planet_din")

    solid_c = build_panel_c_3d()
    export_freecad(solid_c, "panel_c_1u_ucg_fiber")

    solid_d = build_panel_d_3d()
    export_freecad(solid_d, "panel_d_1u_data_diode")

    write_panel_a_dxf()
    write_panel_b_dxf()
    write_panel_c_dxf()
    write_panel_d_dxf()

    draw_panel_a_2d()
    draw_panel_b_2d()
    draw_panel_c_2d()
    draw_panel_d_2d()
    print("=== Done ===")


if __name__ == "__main__":
    main()
